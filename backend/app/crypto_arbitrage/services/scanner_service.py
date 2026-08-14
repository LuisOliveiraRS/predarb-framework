"""Coletor periódico do scanner CEX-CEX.

Espelha a forma da Fase 17, que está validada em produção há um
dia: single-flight entre threads, snapshot em memória, estado
observável e configuração desligada por default.

Repetir uma forma provada é melhor do que inventar outra. As
diferenças em relação ao coletor da Fase 17 são de domínio, não
de arquitetura.

Fail-closed em todos os níveis: venue que falha não derruba o
ciclo, apenas some do conjunto e fica registrada; venue com book
stale é descartada pelo scanner; taxa desconhecida invalida a
rota. Um ciclo sem venue alguma produz relatório vazio com o
motivo, nunca um resultado otimista.
"""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
from datetime import datetime, timezone
from threading import Lock, RLock
from typing import Any, AsyncContextManager, Callable

from app.crypto_arbitrage.domain.errors import (
    CryptoArbitrageError,
    VenueBannedError,
)
from app.crypto_arbitrage.domain.models import (
    OrderBookSnapshot,
)
from app.crypto_arbitrage.domain.symbols import SymbolPair
from app.crypto_arbitrage.opportunities.cex_cex import (
    CexCexScanner,
    ScanReport,
)
from app.crypto_arbitrage.risk.circuit_breaker import (
    VenueCircuitBreaker,
)


SAFETY_FLAGS: dict[str, bool] = {
    "market_data_only": True,
    "read_only": True,
    "automatic_execution_authorized": False,
    "execution_authorized": False,
    "financial_execution": False,
    "order_submission_available": False,
    "wallet_signing": False,
    "private_key_access": False,
}


class CryptoScannerService:
    """Executa ciclos de varredura e guarda o último resultado."""

    def __init__(
        self,
        *,
        scanner: CexCexScanner,
        sources: dict[str, Any],
        pair: SymbolPair,
        quantity: str,
        enabled: bool = False,
        cycle_context: (
            Callable[[], AsyncContextManager[Any]] | None
        ) = None,
        circuit_breaker: VenueCircuitBreaker | None = None,
        recorder: Any | None = None,
    ) -> None:
        self.scanner = scanner
        self.sources = dict(sources)
        self.pair = pair
        self.quantity = quantity
        self.enabled = bool(enabled)

        # Venue que baniu o IP fica fora dos ciclos ate o prazo
        # passar. Insistir escala a punicao — ver o modulo.
        self.circuit_breaker = (
            circuit_breaker or VenueCircuitBreaker()
        )

        # Ausente por default. O servico nao conhece o formato de
        # gravacao — so entrega o que viu e o que concluiu.
        self.recorder = recorder

        # Recursos que nao podem atravessar event loops — hoje o
        # cliente httpx — sao abertos e fechados aqui, dentro do
        # `asyncio.run` de cada ciclo. O servico nao sabe o que
        # ha dentro; so garante o escopo.
        self._cycle_context = cycle_context

        self._cycle_lock = Lock()
        self._state_lock = RLock()

        self._snapshot: ScanReport | None = None
        self._snapshot_at: datetime | None = None

        self._state: dict[str, Any] = {
            "cycles": 0,
            "successes": 0,
            "failures": 0,
            "skipped": 0,
            "last_started_at": None,
            "last_completed_at": None,
            "last_error": None,
            "last_status": "IDLE",
            "last_venues_collected": 0,
            "last_opportunities": 0,
            "last_venue_errors": {},
            "last_recording_error": None,
        }

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    async def collect_books(
        self,
        *,
        now: datetime | None = None,
    ) -> tuple[dict[str, OrderBookSnapshot], dict[str, str]]:
        """Busca os books em paralelo, tolerando falha parcial.

        Uma venue fora do ar não pode impedir a comparação entre
        as demais. O erro é preservado por venue, porque "o
        scanner não achou nada" e "a OKX está fora" pedem ações
        diferentes.

        Venue com circuito aberto não é sequer consultada: ela
        baniu este IP, e insistir escala a punição.
        """

        reference = now or self._now()

        async def fetch(venue_id: str, source: Any):
            remaining = (
                self.circuit_breaker.seconds_until_close(
                    venue_id,
                )
            )

            if remaining > 0:
                return (
                    venue_id,
                    None,
                    (
                        "circuito aberto: a venue baniu este "
                        f"IP. Faltam {remaining}s."
                    ),
                )

            try:
                snapshot = await source.fetch_snapshot(
                    self.pair,
                    received_timestamp=reference,
                )
            except VenueBannedError as exc:
                block = self.circuit_breaker.record_ban(
                    venue_id,
                    retry_after_seconds=(
                        exc.retry_after_seconds
                    ),
                    reason=str(exc),
                )

                return (
                    venue_id,
                    None,
                    (
                        f"{exc} Circuito aberto por "
                        f"{int(round(block.cooldown_seconds))}s."
                    ),
                )
            except (
                CryptoArbitrageError,
                Exception,
            ) as exc:
                return (venue_id, None, str(exc))

            # So fecha o circuito depois de a venue provar que
            # voltou, nunca por decurso de prazo apenas.
            self.circuit_breaker.record_success(venue_id)

            return (venue_id, snapshot, None)

        results = await asyncio.gather(
            *(
                fetch(venue_id, source)
                for venue_id, source in (
                    self.sources.items()
                )
            )
        )

        books: dict[str, OrderBookSnapshot] = {}
        errors: dict[str, str] = {}

        for venue_id, snapshot, error in results:
            if snapshot is not None:
                books[venue_id] = snapshot
                continue

            errors[venue_id] = error or "erro desconhecido"

        return (books, errors)

    async def run_cycle_async(self) -> dict[str, Any]:
        """Um ciclo completo: coleta, varre e guarda."""

        started_at = self._now()

        with self._state_lock:
            self._state["cycles"] += 1
            self._state["last_started_at"] = (
                started_at.isoformat()
            )
            self._state["last_status"] = "RUNNING"

        try:
            context = (
                self._cycle_context()
                if self._cycle_context is not None
                else nullcontext()
            )

            # Dentro do try de proposito: falhar ao abrir o
            # recurso do ciclo conta como ciclo falho, nao como
            # excecao escapando para o scheduler.
            async with context:
                books, errors = await self.collect_books(
                    now=started_at,
                )

                report = self.scanner.scan(
                    pair=self.pair,
                    quantity=self.quantity,
                    books=books,
                    now=started_at,
                )
        except Exception as exc:
            with self._state_lock:
                self._state["failures"] += 1
                self._state["last_error"] = str(exc)
                self._state["last_status"] = "ERROR"
                self._state["last_completed_at"] = (
                    self._now().isoformat()
                )

            return self.status()

        # Gravar nunca pode derrubar um ciclo bem-sucedido: o
        # scanner e a funcao principal, a gravacao e apoio. Disco
        # cheio ou arquivo sem permissao viram erro registrado,
        # nao ciclo perdido.
        if self.recorder is not None:
            try:
                self.recorder.record(
                    pair=self.pair,
                    requested_quantity=self.quantity,
                    scanned_at=started_at,
                    books=books,
                    venue_errors=errors,
                    expected_report=report.to_dict(),
                )
            except Exception as exc:
                with self._state_lock:
                    self._state["last_recording_error"] = str(
                        exc
                    )

        with self._state_lock:
            self._snapshot = report
            self._snapshot_at = started_at

            self._state["successes"] += 1
            self._state["last_error"] = None
            self._state["last_venue_errors"] = errors
            self._state["last_venues_collected"] = len(
                books
            )
            self._state["last_opportunities"] = len(
                report.opportunities
            )
            self._state["last_completed_at"] = (
                self._now().isoformat()
            )
            self._state["last_status"] = (
                "READY" if books else "NO_BOOKS"
            )

        return self.status()

    def run_task(self) -> dict[str, Any]:
        """Adaptador síncrono para o APScheduler.

        O single-flight usa `Lock` de thread, não `asyncio.Lock`:
        o BackgroundScheduler roda o job em thread própria, e a
        seção 28 proíbe compartilhar lock de asyncio entre loops.
        """

        if not self.enabled:
            with self._state_lock:
                self._state["skipped"] += 1
                self._state["last_status"] = "DISABLED"

            return self.status()

        if not self._cycle_lock.acquire(blocking=False):
            with self._state_lock:
                self._state["skipped"] += 1
                self._state["last_status"] = (
                    "SKIPPED_OVERLAP"
                )

            return self.status()

        try:
            return asyncio.run(self.run_cycle_async())
        finally:
            self._cycle_lock.release()

    def snapshot(self) -> dict[str, Any]:
        """Último relatório, sem disparar coleta.

        Ler não coleta. Foi a lição da Fase 17: coleta por acesso
        deixa a carga upstream proporcional ao tráfego do
        dashboard, e não ao intervalo configurado.
        """

        with self._state_lock:
            report = self._snapshot
            snapshot_at = self._snapshot_at

        if report is None:
            return {
                "status": "WARMING_UP",
                "snapshot_available": False,
                "detail": (
                    "Nenhum ciclo concluído desde o "
                    "último reinício."
                ),
                **SAFETY_FLAGS,
            }

        payload = report.to_dict()
        payload["status"] = "READY"
        payload["snapshot_available"] = True
        payload["served_from_snapshot"] = True
        payload["snapshot_at"] = (
            snapshot_at.isoformat()
            if snapshot_at is not None
            else None
        )
        payload.update(SAFETY_FLAGS)

        return payload

    def status(self) -> dict[str, Any]:
        with self._state_lock:
            state = dict(self._state)

        state.update(
            {
                "enabled": self.enabled,
                "pair": self.pair.canonical,
                "quantity": str(self.quantity),
                "venues": sorted(self.sources),
                "snapshot_available": (
                    self._snapshot is not None
                ),
                "scanner": self.scanner.status(),
                "circuit_breaker": (
                    self.circuit_breaker.status()
                ),
                "recording": (
                    self.recorder.status()
                    if self.recorder is not None
                    else {"enabled": False}
                ),
            }
        )

        state.update(SAFETY_FLAGS)

        return state
