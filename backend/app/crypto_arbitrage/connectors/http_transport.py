"""Transporte REST somente de leitura, sobre httpx.

Duas formas de uso, e a diferença entre elas importa:

- **cliente injetado** — quem constrói decide timeout, proxy e
  limites de conexão, e é dono do ciclo de vida. O transporte
  jamais o fecha. É como os testes injetam `httpx.MockTransport`
  para exercitar o parsing sem tocar a rede;
- **fábrica de cliente** — o transporte cria um cliente por
  ciclo, dentro de `cycle()`, e o fecha ao sair.

A segunda forma existe porque um `httpx.AsyncClient` **não pode
atravessar event loops**. O pool guarda conexões keep-alive
presas ao loop que as abriu; num job de scheduler, onde cada
ciclo roda seu próprio `asyncio.run`, reutilizar o cliente faz a
requisição seguinte morrer com `RuntimeError: Event loop is
closed`. O efeito é intermitente — a falha descarta a conexão
morta e o ciclo seguinte reabre — o que o torna fácil de
confundir com instabilidade da venue. Foi o que aconteceu ao
ligar o scanner em produção em 12/08/2026.

Este transporte não conhece credencial. Conectores públicos não
devem ter como assinar requisição, conforme a invariante 8 da
seção 8 do CLAUDE.md.
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any, AsyncIterator, Callable, Mapping

import httpx

from app.crypto_arbitrage.domain.errors import (
    RateLimitExceededError,
    TransportError,
    VenueBannedError,
)
from app.crypto_arbitrage.market_data.metrics import (
    ConnectorMetrics,
)
from app.crypto_arbitrage.market_data.rate_limiter import (
    TokenBucketRateLimiter,
)


BAN_STATUS_CODES = frozenset({403, 418})


def parse_retry_after(raw: Any) -> int | None:
    """Lê o `Retry-After`, aceitando apenas a forma em segundos.

    O cabeçalho também admite data HTTP, mas nenhuma das venues
    suportadas usa essa forma, e interpretá-la exigiria confiar
    no relógio da resposta. Valor ausente ou ilegível devolve
    `None`, e quem chama aplica o próprio default — nunca zero,
    que significaria "pode tentar de novo agora".
    """

    if raw is None:
        return None

    try:
        seconds = int(str(raw).strip())
    except (TypeError, ValueError):
        return None

    if seconds <= 0:
        return None

    return seconds


class HttpxRestTransport:
    """Implementa `RestTransport` com httpx."""

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        *,
        client_factory: (
            Callable[[], httpx.AsyncClient] | None
        ) = None,
        rate_limiter: TokenBucketRateLimiter | None = None,
        metrics: ConnectorMetrics | None = None,
        wait_for_rate_limit: bool = False,
        maximum_wait_seconds: float = 5.0,
        decimal_numbers: bool = False,
    ) -> None:
        if client is None and client_factory is None:
            raise TransportError(
                "HttpxRestTransport exige um cliente injetado "
                "ou uma fábrica de cliente."
            )

        self._client = client
        self._client_factory = client_factory
        self._cycle_client: httpx.AsyncClient | None = None
        self._rate_limiter = rate_limiter
        self._metrics = metrics
        self._wait_for_rate_limit = bool(wait_for_rate_limit)
        self._decimal_numbers = bool(decimal_numbers)

        if maximum_wait_seconds <= 0:
            raise TransportError(
                "maximum_wait_seconds deve ser positivo."
            )

        self._maximum_wait_seconds = float(
            maximum_wait_seconds
        )

    @asynccontextmanager
    async def cycle(self) -> AsyncIterator["HttpxRestTransport"]:
        """Delimita a vida do cliente a um único event loop.

        Com cliente injetado é um no-op: fechar um cliente de
        que não somos donos quebraria quem o injetou.
        """

        if self._client is not None:
            yield self
            return

        assert self._client_factory is not None

        self._cycle_client = self._client_factory()

        try:
            yield self
        finally:
            client = self._cycle_client
            self._cycle_client = None

            if client is not None:
                await client.aclose()

    @property
    def _active_client(self) -> httpx.AsyncClient:
        client = self._client or self._cycle_client

        if client is None:
            # Falhar aqui e melhor que criar um cliente avulso:
            # ele nasceria fora do ciclo e ninguem o fecharia.
            raise TransportError(
                "Transporte usado fora de cycle(): não há "
                "cliente ativo."
            )

        return client

    async def get_json(
        self,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> Any:
        await self._acquire_rate_limit()

        try:
            response = await self._active_client.get(
                url,
                params=dict(params) if params else None,
            )
        except httpx.HTTPError as exc:
            self._record_error(str(exc))

            raise TransportError(
                f"Falha de rede em {url}: {exc}"
            ) from exc

        if response.status_code in BAN_STATUS_CODES:
            # Banimento nao e falha generica: insistir escala a
            # punicao. Ver VenueBannedError.
            self._record_rate_limit()

            retry_after = parse_retry_after(
                response.headers.get("Retry-After"),
            )

            raise VenueBannedError(
                f"A venue baniu este IP (HTTP "
                f"{response.status_code}) em {url}."
                + (
                    f" Retry-After: {retry_after}s."
                    if retry_after is not None
                    else " Sem Retry-After na resposta."
                ),
                retry_after_seconds=retry_after,
            )

        if response.status_code == 429:
            self._record_rate_limit()

            raise RateLimitExceededError(
                f"A venue recusou por rate limit em {url}. "
                "Reduza a frequência antes de tentar de novo."
            )

        if response.status_code >= 400:
            self._record_error(
                f"HTTP {response.status_code} em {url}"
            )

            raise TransportError(
                f"HTTP {response.status_code} em {url}."
            )

        try:
            if self._decimal_numbers:
                # A KuCoin publica `fundingRate` como NUMERO JSON,
                # e nao como string: `1.1e-05`. Com o decodificador
                # padrao isso vira `float` antes de qualquer codigo
                # nosso rodar, e a secao 28 proibe float em valor
                # financeiro. Decodificar com parse_float=Decimal
                # faz o float NUNCA existir -- diferente de
                # converter depois, que cumpriria a letra e
                # violaria o espirito, como a Fase 18 registrou.
                return json.loads(
                    response.text,
                    parse_float=Decimal,
                )

            return response.json()
        except ValueError as exc:
            self._record_error(
                f"Resposta não-JSON em {url}"
            )

            raise TransportError(
                f"Resposta ilegível em {url}."
            ) from exc

    async def _acquire_rate_limit(self) -> None:
        """Obtém permissão do limitador local.

        Em modo de espera, aguarda o balde repor em vez de
        recusar. Derrubar a **própria** requisição por causa do
        **próprio** limitador preventivo não protege a venue de
        nada — só abre buraco no dado. A seção 19C1 justifica o
        limitador dizendo que esperar localmente é mais barato
        que ser bloqueado pela venue; recusar não é esperar.

        A espera é limitada. Sem teto, uma configuração absurda
        travaria o ciclo inteiro em silêncio.

        Descoberto em 15/08/2026, ao ligar o monitor de funding:
        12 requisições em paralelo contra um balde de capacidade
        10 perdiam 2 séries **todo ciclo**, de forma
        determinística. O scanner de books nunca expôs isso
        porque faz três.
        """

        if self._rate_limiter is None:
            return

        if self._rate_limiter.try_acquire():
            return

        if not self._wait_for_rate_limit:
            self._record_rate_limit()

            wait = (
                self._rate_limiter.seconds_until_available()
            )

            raise RateLimitExceededError(
                "Limite local atingido. Aguarde "
                f"{wait}s antes da próxima requisição."
            )

        waited = 0.0

        while waited < self._maximum_wait_seconds:
            pending = float(
                self._rate_limiter.seconds_until_available()
            )

            # Piso pequeno para nao girar em falso quando o
            # balde reporta zero mas outra corrotina levou o
            # token antes de nos.
            delay = min(
                max(pending, 0.01),
                self._maximum_wait_seconds - waited,
            )

            await asyncio.sleep(delay)
            waited += delay

            if self._rate_limiter.try_acquire():
                return

        self._record_rate_limit()

        raise RateLimitExceededError(
            "Limite local atingido e a espera de "
            f"{self._maximum_wait_seconds}s se esgotou."
        )

    def _record_error(self, detail: str) -> None:
        if self._metrics is not None:
            self._metrics.record_error(detail)

    def _record_rate_limit(self) -> None:
        if self._metrics is not None:
            self._metrics.record_rate_limit()
