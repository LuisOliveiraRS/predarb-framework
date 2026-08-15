"""Coletor periódico de funding, somente leitura.

Repete a forma provada desde a Fase 17 — single-flight com `Lock`
de thread, snapshot em memória, estado observável, desligado por
default — porque repetir forma validada é melhor que inventar
outra. As diferenças em relação ao scanner de books são de
domínio, não de arquitetura, com duas exceções que valem
registro.

**O intervalo default é de quinze minutos, não sessenta segundos.**
Funding liquida a cada oito horas. Copiar o intervalo do scanner
de books coletaria 480 vezes mais rápido do que o dado muda, e o
único efeito seria carga upstream — a mesma venue que já baniu o
IP compartilhado do Render uma vez. O intervalo deve acompanhar a
taxa de mudança do dado, não o hábito herdado de outro coletor.

**Uma venue basta.** O scanner de books exige duas, porque
arbitragem espacial compara venues. Funding é observação por
venue: com uma só já há o que monitorar. A validação de
configuração reflete essa diferença em vez de copiar a regra.

Fail-closed em todos os níveis: venue que falha some do conjunto e
fica registrada; série sem amostras suficientes não anualiza;
venue banida nem chega a ser consultada.
"""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
from datetime import datetime, timezone
from decimal import Decimal
from threading import Lock, RLock
from typing import Any, AsyncContextManager, Callable, Mapping

from app.crypto_arbitrage.domain.errors import (
    CryptoArbitrageError,
    FundingIntervalUnknownError,
    VenueBannedError,
)
from app.crypto_arbitrage.domain.symbols import SymbolPair
from app.crypto_arbitrage.funding.models import FundingSeries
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


class FundingMonitorService:
    """Coleta funding de várias venues e guarda o último retrato."""

    def __init__(
        self,
        *,
        sources: Mapping[str, Any],
        pairs: tuple[SymbolPair, ...],
        cost_ratio: Decimal | str = "0.0031",
        enabled: bool = False,
        cycle_context: (
            Callable[[], AsyncContextManager[Any]] | None
        ) = None,
        circuit_breaker: VenueCircuitBreaker | None = None,
    ) -> None:
        self.sources = dict(sources)
        self.pairs = tuple(pairs)
        self.cost_ratio = Decimal(str(cost_ratio))
        self.enabled = bool(enabled)

        self._cycle_context = cycle_context
        self.circuit_breaker = (
            circuit_breaker or VenueCircuitBreaker()
        )

        self._cycle_lock = Lock()
        self._state_lock = RLock()

        self._entries: tuple[dict[str, Any], ...] = ()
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
            "last_series_collected": 0,
            "last_venue_errors": {},
        }

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def _summarize(
        self,
        series: FundingSeries,
        pair: SymbolPair,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "venue_id": series.venue_id,
            "pair": pair.canonical,
            "instrument_id": series.instrument_id,
            "sample_size": series.sample_size,
        }

        try:
            payload.update(
                {
                    "interval_hours": str(
                        series.interval_hours
                    ),
                    "mean_rate": str(series.mean_rate),
                    "median_rate": str(series.median_rate),
                    "annualized_percent": str(
                        series.annualized_percent()
                    ),
                    "annualized_percent_median": str(
                        series.annualized_percent(
                            use_median=True,
                        )
                    ),
                }
            )

            days = series.days_to_recover(self.cost_ratio)

            payload["days_to_recover"] = (
                str(days) if days is not None else None
            )
        except FundingIntervalUnknownError as exc:
            # Serie curta demais para derivar intervalo: entra no
            # retrato com o motivo, nao anualizada. Anualizar com
            # intervalo chutado seria o erro que a 31A recusa.
            payload["interval_error"] = str(exc)

        latest = series.latest

        if latest is not None:
            payload["latest_rate"] = str(latest.rate)
            payload["latest_funding_time"] = (
                latest.funding_time.isoformat()
            )

        return payload

    async def collect(self) -> tuple[
        tuple[dict[str, Any], ...],
        dict[str, str],
    ]:
        """Busca todas as séries, tolerando falha parcial."""

        async def fetch(venue_id: str, source: Any, pair):
            remaining = (
                self.circuit_breaker.seconds_until_close(
                    venue_id,
                )
            )

            if remaining > 0:
                return (
                    venue_id,
                    pair,
                    None,
                    (
                        "circuito aberto: a venue baniu este "
                        f"IP. Faltam {remaining}s."
                    ),
                )

            try:
                series = await source.fetch_series(pair)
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
                    pair,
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
                return (venue_id, pair, None, str(exc))

            self.circuit_breaker.record_success(venue_id)

            return (venue_id, pair, series, None)

        tasks = [
            fetch(venue_id, source, pair)
            for venue_id, source in self.sources.items()
            for pair in self.pairs
        ]

        entries: list[dict[str, Any]] = []
        errors: dict[str, str] = {}

        for venue_id, pair, series, error in (
            await asyncio.gather(*tasks)
        ):
            if series is None:
                errors[f"{venue_id}:{pair.canonical}"] = (
                    error or "erro desconhecido"
                )
                continue

            entries.append(self._summarize(series, pair))

        # Ordem estavel: o painel nao pode reordenar sozinho a
        # cada ciclo por causa de ordem de chegada da rede.
        entries.sort(
            key=lambda item: (
                item["pair"],
                item["venue_id"],
            )
        )

        return (tuple(entries), errors)

    async def run_cycle_async(self) -> dict[str, Any]:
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

            async with context:
                entries, errors = await self.collect()
        except Exception as exc:
            with self._state_lock:
                self._state["failures"] += 1
                self._state["last_error"] = str(exc)
                self._state["last_status"] = "ERROR"
                self._state["last_completed_at"] = (
                    self._now().isoformat()
                )

            return self.status()

        with self._state_lock:
            self._entries = entries
            self._snapshot_at = started_at

            self._state["successes"] += 1
            self._state["last_error"] = None
            self._state["last_venue_errors"] = errors
            self._state["last_series_collected"] = len(
                entries
            )
            self._state["last_completed_at"] = (
                self._now().isoformat()
            )
            self._state["last_status"] = (
                "READY" if entries else "NO_DATA"
            )

        return self.status()

    def run_task(self) -> dict[str, Any]:
        """Adaptador síncrono para o APScheduler."""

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
        """Último retrato, sem disparar coleta.

        Ler não coleta, pela mesma razão da Fase 17: coleta por
        acesso liga a carga upstream ao tráfego do painel, e não
        ao intervalo configurado.
        """

        with self._state_lock:
            entries = self._entries
            snapshot_at = self._snapshot_at
            errors = dict(self._state["last_venue_errors"])

        if not self.enabled:
            status = "DISABLED"
        elif snapshot_at is None:
            status = "WARMING_UP"
        elif entries:
            status = "READY"
        else:
            status = "NO_DATA"

        rankable = [
            entry
            for entry in entries
            if entry.get("annualized_percent") is not None
        ]

        rankable.sort(
            key=lambda item: Decimal(
                item["annualized_percent"]
            ),
            reverse=True,
        )

        payload: dict[str, Any] = {
            "status": status,
            "snapshot_available": snapshot_at is not None,
            "snapshot_at": (
                snapshot_at.isoformat()
                if snapshot_at is not None
                else None
            ),
            "cost_ratio": str(self.cost_ratio),
            "pairs": [pair.canonical for pair in self.pairs],
            "venues": sorted(self.sources),
            "series_count": len(entries),
            "entries": list(entries),
            "ranking": rankable[:10],
            "venue_errors": errors,
        }

        payload.update(SAFETY_FLAGS)

        return payload

    def status(self) -> dict[str, Any]:
        with self._state_lock:
            state = dict(self._state)

        state.update(
            {
                "enabled": self.enabled,
                "pairs": [
                    pair.canonical for pair in self.pairs
                ],
                "venues": sorted(self.sources),
                "cost_ratio": str(self.cost_ratio),
                "snapshot_available": (
                    self._snapshot_at is not None
                ),
                "circuit_breaker": (
                    self.circuit_breaker.status()
                ),
            }
        )

        state.update(SAFETY_FLAGS)

        return state
