"""Busca de funding por venue, sobre o transporte REST.

Espelha `RestBookSource` da Fase 20B: o adaptador traduz, o
transporte fala rede, e a fonte junta os dois. O cliente httpx
vem do transporte e vive dentro de `cycle()`, pela mesma razão da
correção de 13/08/2026 — um `AsyncClient` não atravessa event
loops, e o coletor roda `asyncio.run` por ciclo.
"""

from __future__ import annotations

from typing import Any, Mapping

from app.crypto_arbitrage.domain.symbols import SymbolPair
from app.crypto_arbitrage.funding.models import FundingSeries
from app.crypto_arbitrage.funding.venues import (
    FundingParseResult,
)


class FundingSource:
    """Uma venue, um jeito de perguntar o histórico de funding."""

    def __init__(
        self,
        venue_id: str,
        spec: Mapping[str, Any],
        transport: Any,
        *,
        samples: int = 21,
    ) -> None:
        self.venue_id = str(venue_id).strip().upper()
        self._spec = spec
        self._transport = transport
        self.samples = int(samples)

    def instrument_id_for(self, pair: SymbolPair) -> str:
        return self._spec["symbol"](pair)

    async def fetch_parse_result(
        self,
        pair: SymbolPair,
    ) -> FundingParseResult:
        instrument_id = self.instrument_id_for(pair)

        url, params = self._spec["request"](
            instrument_id,
            limit=self.samples,
        )

        payload = await self._transport.get_json(
            url,
            params=params,
        )

        return self._spec["parse"](
            payload,
            instrument_id=instrument_id,
        )

    async def fetch_series(
        self,
        pair: SymbolPair,
    ) -> FundingSeries:
        """Série com **no máximo** `samples` liquidações.

        O truncamento é invariante de comparabilidade, e não
        detalhe de uma venue. O painel existe para comparar
        venues lado a lado, e isso exige que todas sejam medidas
        sobre a **mesma janela**.

        Quem forçou a regra foi a KuCoin, cujo endpoint não
        aceita `limit` e filtra por `from`/`to`: a folga da
        janela virava dado real, e ela chegava com 27 liquidações
        onde as demais traziam 21 — 9 dias contra 7.

        O estrago não era teórico. Medido em 16/08/2026, com o
        INJ/USDT:

        ```text
        27 amostras  ->  +0,79%   (parecia divergir das outras)
        21 amostras  ->  -1,06%   (negativo, como as outras)
        ```

        As 6 liquidações extras eram anteriores à virada do
        funding e todas positivas. O painel exibia uma
        divergência entre venues que **não existia**.

        E o viés não tem direção fixa: no mesmo instante, o BTC
        ia de 8,08% para 6,95% com a janela maior. Não dá para
        corrigir de cabeça ao ler a tabela, o que torna a
        normalização obrigatória e não cosmética.

        Vale para toda venue: se alguma passar a devolver mais
        do que o pedido, entra normalizada em vez de contaminar a
        comparação em silêncio.
        """

        serie = (
            await self.fetch_parse_result(pair)
        ).as_series()

        if len(serie.rates) <= self.samples:
            return serie

        # `FundingSeries` já reordena cronologicamente, então as
        # mais recentes são o fim da tupla.
        return FundingSeries(
            venue_id=serie.venue_id,
            instrument_id=serie.instrument_id,
            rates=tuple(serie.rates[-self.samples :]),
        )
