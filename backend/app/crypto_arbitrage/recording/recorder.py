"""Gravador de ciclos, com política de amostragem.

A amostragem é **temporal**: escolhe quais ciclos gravar, nunca
quanto de cada ciclo. Truncar a profundidade do book pareceria uma
economia óbvia — cinquenta níveis por venue por minuto somam
rápido — mas quebraria em silêncio a própria coisa que a fase
existe para garantir. O VWAP consome tantos níveis quanto a
quantidade exigir; um book truncado em dez níveis reproduz o
relatório enquanto a quantidade couber em dez, e passa a divergir
exatamente nos ciclos mais interessantes, os de pouca liquidez.

Se um dia a economia de espaço for necessária, o caminho é gravar
menos ciclos, não ciclos menores.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from threading import Lock
from typing import Any, Callable, Mapping
from uuid import uuid4

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
)
from app.crypto_arbitrage.domain.fees import FeeSchedule
from app.crypto_arbitrage.domain.models import (
    OrderBookSnapshot,
)
from app.crypto_arbitrage.domain.symbols import SymbolPair
from app.crypto_arbitrage.recording.format import (
    RecordedCycle,
    RecordingHeader,
)
from app.crypto_arbitrage.recording.sinks import (
    NullSink,
    RecordingSink,
)


@dataclass(frozen=True, slots=True)
class SamplingPolicy:
    """Quais ciclos gravar.

    `every_n_cycles=1` grava todos. `maximum_cycles=0` significa
    sem limite — a sessão grava até ser fechada.
    """

    every_n_cycles: int = 1
    maximum_cycles: int = 0

    def __post_init__(self) -> None:
        if self.every_n_cycles < 1:
            raise DomainValidationError(
                "every_n_cycles deve ser ao menos 1."
            )

        if self.maximum_cycles < 0:
            raise DomainValidationError(
                "maximum_cycles não pode ser negativo."
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "every_n_cycles": self.every_n_cycles,
            "maximum_cycles": self.maximum_cycles,
        }


class CycleRecorder:
    """Recebe ciclos do scanner e os entrega ao sink.

    Conta os ciclos **observados** separadamente dos **gravados**:
    com amostragem, os dois divergem, e quem lê o arquivo depois
    precisa saber que há buracos deliberados.
    """

    def __init__(
        self,
        sink: RecordingSink | None = None,
        *,
        policy: SamplingPolicy | None = None,
        session_id: str | None = None,
        clock: Callable[[], datetime] | None = None,
        notes: str = "",
    ) -> None:
        self.sink = sink or NullSink()
        self.policy = policy or SamplingPolicy()
        self.session_id = str(
            session_id or uuid4().hex
        )
        self.notes = str(notes or "")

        self._clock = clock or _utc_now
        self._lock = Lock()

        self._started = False
        self._closed = False
        self._observed = 0
        self._recorded = 0

    def start(
        self,
        *,
        scanner_status: Mapping[str, Any] | None = None,
        fee_schedule: FeeSchedule | None = None,
    ) -> RecordingHeader:
        """Escreve o cabeçalho. Idempotente por sessão."""

        with self._lock:
            if self._started:
                raise DomainValidationError(
                    "A sessão de gravação já foi iniciada."
                )

            header = RecordingHeader(
                session_id=self.session_id,
                started_at=self._clock(),
                scanner={
                    **dict(scanner_status or {}),
                    "sampling": self.policy.to_dict(),
                },
                fees=tuple(
                    rate.to_dict()
                    for rate in (
                        fee_schedule.rates()
                        if fee_schedule is not None
                        else ()
                    )
                ),
                notes=self.notes,
            )

            self.sink.write_header(header)
            self._started = True

        return header

    def record(
        self,
        *,
        pair: SymbolPair,
        requested_quantity: Decimal | str,
        scanned_at: datetime,
        books: Mapping[str, OrderBookSnapshot],
        venue_errors: Mapping[str, str] | None = None,
        expected_report: Mapping[str, Any] | None = None,
    ) -> RecordedCycle | None:
        """Grava um ciclo, se a amostragem permitir.

        Devolve o ciclo gravado, ou `None` quando ele foi pulado.
        """

        with self._lock:
            if self._closed:
                raise DomainValidationError(
                    "A sessão de gravação já foi encerrada."
                )

            index = self._observed
            self._observed += 1

            if not self._should_record(index):
                return None

            cycle = RecordedCycle(
                cycle_index=index,
                scanned_at=scanned_at,
                pair=pair,
                requested_quantity=Decimal(
                    str(requested_quantity)
                ),
                # Ordem estavel: dois ciclos com as mesmas venues
                # precisam produzir as mesmas linhas.
                books=tuple(
                    books[venue_id]
                    for venue_id in sorted(books)
                ),
                venue_errors=dict(venue_errors or {}),
                expected_report=dict(expected_report or {}),
            )

            self.sink.write_cycle(cycle)
            self._recorded += 1

        return cycle

    def _should_record(self, index: int) -> bool:
        if not self._started:
            return False

        if (
            self.policy.maximum_cycles
            and self._recorded >= self.policy.maximum_cycles
        ):
            return False

        return index % self.policy.every_n_cycles == 0

    @property
    def is_complete(self) -> bool:
        """True quando o limite de ciclos foi atingido."""

        return bool(
            self.policy.maximum_cycles
            and self._recorded >= self.policy.maximum_cycles
        )

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return

            self._closed = True

        self.sink.close()

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "session_id": self.session_id,
                "started": self._started,
                "closed": self._closed,
                "cycles_observed": self._observed,
                "cycles_recorded": self._recorded,
                "sampling": self.policy.to_dict(),
            }


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)
