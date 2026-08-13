"""Circuit breaker por venue.

Primeiro módulo de `risk/`, previsto na seção 11 do CLAUDE.md.

Existe por causa de um episódio concreto: em 13/08/2026, com o
scanner recém-ligado em produção, a Binance passou a responder
`HTTP 418` — banimento de IP. O scanner fazia **uma** requisição
por minuto, cerca de 0,03% da cota, então não foi ele quem causou:
o IP de saída do Render Free é compartilhado e o banimento veio
de terceiros.

O problema não era o banimento em si, e sim o comportamento
diante dele: o coletor seguia batendo a cada 60 s. A documentação
da Binance registra que os banimentos escalam de 2 minutos a 3
dias, e que a escalada pune justamente quem **não recua**. Um
coletor que ignora o `418` transforma um bloqueio de 2 minutos em
um de dias.

Daí a assimetria que orienta este módulo, no espírito da seção 5
sobre a Bybit:

- **recuar demais** custa alguns ciclos sem aquela venue; é
  visível no painel e se resolve sozinho;
- **recuar de menos** escala um banimento que já estava lá, e o
  custo cresce sozinho.

O relógio é injetado, como em `rate_limiter.py` e `backoff.py`.
Um circuit breaker que só pode ser testado esperando de verdade
não é testado.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any, Callable

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
)


Clock = Callable[[], float]


def _default_clock() -> float:
    from time import monotonic

    return monotonic()


@dataclass(frozen=True, slots=True)
class VenueBlock:
    """Um bloqueio ativo, com o motivo preservado."""

    venue_id: str
    opened_at: float
    until: float
    reason: str
    retry_after_seconds: int | None

    @property
    def cooldown_seconds(self) -> float:
        return max(0.0, self.until - self.opened_at)


class VenueCircuitBreaker:
    """Mantém venues banidas fora dos ciclos até o prazo passar.

    Aberto significa bloqueado. O nome segue a convenção elétrica
    já usada na seção 21 do CLAUDE.md, onde "circuit breakers
    fechados" é pré-condição para executar.
    """

    def __init__(
        self,
        *,
        default_cooldown_seconds: int = 300,
        maximum_cooldown_seconds: int = 86_400,
        clock: Clock | None = None,
    ) -> None:
        if default_cooldown_seconds <= 0:
            raise DomainValidationError(
                "default_cooldown_seconds deve ser positivo."
            )

        if maximum_cooldown_seconds < default_cooldown_seconds:
            raise DomainValidationError(
                "maximum_cooldown_seconds nao pode ser menor "
                "que default_cooldown_seconds."
            )

        self.default_cooldown_seconds = int(
            default_cooldown_seconds
        )
        self.maximum_cooldown_seconds = int(
            maximum_cooldown_seconds
        )

        self._clock = clock or _default_clock
        self._lock = RLock()
        self._blocks: dict[str, VenueBlock] = {}

    def record_ban(
        self,
        venue_id: str,
        *,
        retry_after_seconds: int | None = None,
        reason: str = "",
    ) -> VenueBlock:
        """Abre o circuito para a venue.

        O `Retry-After` da venue tem prioridade sobre o default:
        ela sabe quanto falta e nós não. Ainda assim é limitado
        pelo teto, para que um cabeçalho absurdo não tire a venue
        do ar indefinidamente.
        """

        key = self._normalize(venue_id)
        now = self._clock()

        if retry_after_seconds is not None:
            cooldown = max(1, int(retry_after_seconds))
        else:
            cooldown = self.default_cooldown_seconds

        cooldown = min(cooldown, self.maximum_cooldown_seconds)

        block = VenueBlock(
            venue_id=key,
            opened_at=now,
            until=now + cooldown,
            reason=str(reason or "").strip()[:200],
            retry_after_seconds=retry_after_seconds,
        )

        with self._lock:
            current = self._blocks.get(key)

            # Nunca encurtar um bloqueio ja em vigor: dois 418
            # seguidos nao podem resultar numa espera menor.
            if current is not None and current.until > block.until:
                return current

            self._blocks[key] = block

        return block

    def record_success(self, venue_id: str) -> None:
        """Fecha o circuito. Só deve ser chamado após sucesso."""

        with self._lock:
            self._blocks.pop(self._normalize(venue_id), None)

    def is_open(self, venue_id: str) -> bool:
        """True quando a venue está bloqueada agora."""

        return self._active_block(venue_id) is not None

    def seconds_until_close(self, venue_id: str) -> int:
        block = self._active_block(venue_id)

        if block is None:
            return 0

        return max(
            0,
            int(round(block.until - self._clock())),
        )

    def block_for(self, venue_id: str) -> VenueBlock | None:
        return self._active_block(venue_id)

    def open_venues(self) -> list[str]:
        with self._lock:
            keys = list(self._blocks)

        return sorted(
            key for key in keys if self.is_open(key)
        )

    def status(self) -> dict[str, Any]:
        """Estado observável, para o painel e para o log."""

        blocked: dict[str, Any] = {}

        for venue_id in self.open_venues():
            block = self._active_block(venue_id)

            if block is None:
                continue

            blocked[venue_id] = {
                "seconds_remaining": (
                    self.seconds_until_close(venue_id)
                ),
                "cooldown_seconds": int(
                    round(block.cooldown_seconds)
                ),
                "retry_after_seconds": (
                    block.retry_after_seconds
                ),
                "reason": block.reason,
            }

        return {
            "blocked_venues": blocked,
            "default_cooldown_seconds": (
                self.default_cooldown_seconds
            ),
            "maximum_cooldown_seconds": (
                self.maximum_cooldown_seconds
            ),
        }

    def _active_block(self, venue_id: str) -> VenueBlock | None:
        key = self._normalize(venue_id)

        with self._lock:
            block = self._blocks.get(key)

            if block is None:
                return None

            if self._clock() >= block.until:
                # Expirou: some do mapa para nao vazar memoria
                # num processo de vida longa.
                self._blocks.pop(key, None)
                return None

            return block

    @staticmethod
    def _normalize(venue_id: str) -> str:
        key = str(venue_id or "").strip().upper()

        if not key:
            raise DomainValidationError(
                "venue_id nao pode ser vazio."
            )

        return key
