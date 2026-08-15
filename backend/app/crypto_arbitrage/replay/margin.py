"""Distância até a viabilidade, por rota e por ciclo.

Fase 21C. Substitui o "expected versus realized" previsto no
roadmap, que não tem o que comparar: o scanner encontra **zero**
rotas lucrativas em produção, então não existe `expected` de lucro
para confrontar com nada.

A pergunta que os dados respondem é outra e é mais útil: **quão
longe da viabilidade cada rota ficou?** Um déficit de dois
centavos e um de duzentos dólares são a mesma linha "Nenhuma
ineficiência líquida" no painel, e significam coisas
completamente diferentes sobre o que precisaria mudar.

`RejectedRoute` guarda apenas venues, motivo e estágio — não o
`ProfitBreakdown`. Os números das rotas descartadas não existem
na gravação. Mas os **books** existem, e é deles que este módulo
recalcula tudo, para todos os pares ordenados, independentemente
do que o scanner tenha decidido guardar.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from itertools import permutations
from typing import Any, Iterable, Mapping

from app.crypto_arbitrage.domain.enums import Side
from app.crypto_arbitrage.domain.errors import (
    CryptoArbitrageError,
)
from app.crypto_arbitrage.domain.models import (
    OrderBookSnapshot,
)
from app.crypto_arbitrage.domain.money import ZERO
from app.crypto_arbitrage.opportunities.cex_cex import (
    CexCexScanner,
)
from app.crypto_arbitrage.opportunities.profitability import (
    ProfitBreakdown,
    compute_breakdown,
    resolve_taker_rates,
)
from app.crypto_arbitrage.recording.format import RecordedCycle
from app.crypto_arbitrage.replay.friction import (
    FrictionModel,
    apply_friction_to_books,
)


@dataclass(frozen=True, slots=True)
class RouteMargin:
    """Quanto faltou para uma rota fechar a conta."""

    buy_venue_id: str
    sell_venue_id: str
    breakdown: ProfitBreakdown | None = None
    blocked_reason: str | None = None

    @property
    def is_viable(self) -> bool:
        return (
            self.breakdown is not None
            and self.breakdown.expected_net_profit > ZERO
        )

    @property
    def shortfall(self) -> Decimal | None:
        """Quanto de lucro falta para o líquido virar positivo.

        `None` quando a rota nem chegou a ser calculável — book
        raso demais, taxa desconhecida. Zero não serviria: seria
        indistinguível de "faltou exatamente nada".
        """

        if self.breakdown is None:
            return None

        if self.breakdown.expected_net_profit > ZERO:
            return ZERO

        return -self.breakdown.expected_net_profit

    def to_dict(self) -> dict[str, Any]:
        shortfall = self.shortfall

        return {
            "buy_venue_id": self.buy_venue_id,
            "sell_venue_id": self.sell_venue_id,
            "is_viable": self.is_viable,
            "shortfall": (
                str(shortfall)
                if shortfall is not None
                else None
            ),
            "blocked_reason": self.blocked_reason,
            "breakdown": (
                self.breakdown.to_dict()
                if self.breakdown is not None
                else None
            ),
        }


@dataclass(frozen=True, slots=True)
class CycleMargin:
    """Todas as rotas de um ciclo, sob um modelo de fricção."""

    cycle_index: int
    friction: FrictionModel
    routes: tuple[RouteMargin, ...] = ()

    @property
    def viable_routes(self) -> tuple[RouteMargin, ...]:
        return tuple(
            route for route in self.routes if route.is_viable
        )

    @property
    def best_shortfall(self) -> Decimal | None:
        """O menor déficit entre as rotas calculáveis.

        É a resposta a "quão perto chegamos": o melhor caso do
        ciclo, e não a média, porque basta uma rota fechar.
        """

        candidates = [
            route.shortfall
            for route in self.routes
            if route.shortfall is not None
        ]

        return min(candidates) if candidates else None

    def to_dict(self) -> dict[str, Any]:
        best = self.best_shortfall

        return {
            "cycle_index": self.cycle_index,
            "friction": self.friction.to_dict(),
            "routes_evaluated": len(self.routes),
            "viable_routes": len(self.viable_routes),
            "best_shortfall": (
                str(best) if best is not None else None
            ),
            "routes": [
                route.to_dict() for route in self.routes
            ],
        }


@dataclass(frozen=True, slots=True)
class MarginReport:
    """Resultado sobre uma gravação inteira."""

    session_id: str
    friction: FrictionModel
    cycles: tuple[CycleMargin, ...] = ()

    @property
    def cycles_analysed(self) -> int:
        return len(self.cycles)

    @property
    def cycles_with_viable_route(self) -> int:
        return sum(
            1
            for cycle in self.cycles
            if cycle.viable_routes
        )

    @property
    def best_shortfall(self) -> Decimal | None:
        candidates = [
            cycle.best_shortfall
            for cycle in self.cycles
            if cycle.best_shortfall is not None
        ]

        return min(candidates) if candidates else None

    def to_dict(self) -> dict[str, Any]:
        best = self.best_shortfall

        return {
            "session_id": self.session_id,
            "friction": self.friction.to_dict(),
            "cycles_analysed": self.cycles_analysed,
            "cycles_with_viable_route": (
                self.cycles_with_viable_route
            ),
            "best_shortfall": (
                str(best) if best is not None else None
            ),
            "cycles": [
                cycle.to_dict() for cycle in self.cycles
            ],
        }


def route_margin(
    scanner: CexCexScanner,
    *,
    buy_venue_id: str,
    sell_venue_id: str,
    books: Mapping[str, OrderBookSnapshot],
    quantity: Decimal,
    moment: Any,
) -> RouteMargin:
    """Recalcula uma rota, mesmo quando ela não fecha.

    O scanner descarta cedo e guarda só o motivo. Aqui o cálculo
    vai até o fim sempre que for possível, porque um número
    negativo é informação e "descartada" não é.
    """

    buy_book = books[buy_venue_id]
    sell_book = books[sell_venue_id]

    try:
        buy_side = buy_book.vwap_for_quantity(
            Side.BUY,
            quantity,
        )
        sell_side = sell_book.vwap_for_quantity(
            Side.SELL,
            quantity,
        )

        buy_rate, sell_rate = resolve_taker_rates(
            scanner.fee_schedule,
            buy_venue_id=buy_venue_id,
            buy_instrument_id=buy_book.instrument_id,
            sell_venue_id=sell_venue_id,
            sell_instrument_id=sell_book.instrument_id,
            moment=moment,
        )

        breakdown = compute_breakdown(
            quantity=quantity,
            buy_vwap=buy_side.vwap,
            sell_vwap=sell_side.vwap,
            buy_fee_rate=buy_rate,
            sell_fee_rate=sell_rate,
            cost_model=scanner.cost_model,
        )
    except CryptoArbitrageError as exc:
        # Profundidade insuficiente ou taxa desconhecida: a rota
        # nao e calculavel, e isso e diferente de nao ser
        # lucrativa.
        return RouteMargin(
            buy_venue_id=buy_venue_id,
            sell_venue_id=sell_venue_id,
            blocked_reason=f"{type(exc).__name__}: {exc}",
        )

    return RouteMargin(
        buy_venue_id=buy_venue_id,
        sell_venue_id=sell_venue_id,
        breakdown=breakdown,
    )


def cycle_margin(
    scanner: CexCexScanner,
    cycle: RecordedCycle,
    *,
    friction: FrictionModel | None = None,
) -> CycleMargin:
    model = friction or FrictionModel()

    books = apply_friction_to_books(
        {book.venue_id: book for book in cycle.books},
        model,
    )

    routes = tuple(
        route_margin(
            scanner,
            buy_venue_id=buy_venue_id,
            sell_venue_id=sell_venue_id,
            books=books,
            quantity=cycle.requested_quantity,
            moment=cycle.scanned_at,
        )
        # Pares ordenados: comprar em A e vender em B e rota
        # distinta de comprar em B e vender em A.
        for buy_venue_id, sell_venue_id in permutations(
            sorted(books),
            2,
        )
    )

    return CycleMargin(
        cycle_index=cycle.cycle_index,
        friction=model,
        routes=routes,
    )


def margin_report(
    scanner: CexCexScanner,
    cycles: Iterable[RecordedCycle],
    *,
    session_id: str = "",
    friction: FrictionModel | None = None,
) -> MarginReport:
    model = friction or FrictionModel()

    return MarginReport(
        session_id=str(session_id),
        friction=model,
        cycles=tuple(
            cycle_margin(scanner, cycle, friction=model)
            for cycle in cycles
        ),
    )


def margin_report_for_file(
    path: Any,
    *,
    friction: FrictionModel | None = None,
) -> MarginReport:
    """Lê a gravação, reconstrói o scanner e analisa."""

    from app.crypto_arbitrage.recording.sinks import (
        read_recording,
    )
    from app.crypto_arbitrage.replay.engine import (
        rebuild_scanner,
    )

    header, cycles = read_recording(path)

    return margin_report(
        rebuild_scanner(header),
        cycles,
        session_id=header.session_id,
        friction=friction,
    )
