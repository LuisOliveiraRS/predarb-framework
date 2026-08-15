"""A diferença sobreviveu até a observação seguinte?

Fase 21C. Diferente de `friction.py`, que estressa premissas, este
módulo usa **dado real**: pega uma rota avaliada no ciclo `n` e a
recalcula com os books do ciclo `n+1`.

Isso **não** é latência de execução, e o nome não finge que seja.
O intervalo entre ciclos é o intervalo de gravação — sessenta
segundos em produção —, ordens de grandeza acima de qualquer
latência realista. O que se mede aqui é **durabilidade**: uma
ineficiência que evapora em um minuto é diferente de uma que
persiste, mesmo que nenhuma das duas seja capturável.

A distinção importa para decidir o que fazer depois. Se as
margens forem estáveis entre ciclos, o gargalo é custo — taxas,
reservas — e a resposta é reduzir custo. Se oscilarem muito, o
gargalo é velocidade, e a resposta é o WebSocket que já está
implementado e parado desde a Fase 19C2.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable, Sequence

from app.crypto_arbitrage.domain.money import ZERO
from app.crypto_arbitrage.opportunities.cex_cex import (
    CexCexScanner,
)
from app.crypto_arbitrage.recording.format import RecordedCycle
from app.crypto_arbitrage.replay.friction import FrictionModel
from app.crypto_arbitrage.replay.margin import (
    RouteMargin,
    cycle_margin,
    route_margin,
)


@dataclass(frozen=True, slots=True)
class RoutePersistence:
    """A mesma rota, olhada em dois ciclos consecutivos."""

    buy_venue_id: str
    sell_venue_id: str
    from_cycle_index: int
    to_cycle_index: int
    before: RouteMargin
    after: RouteMargin | None = None

    @property
    def survived(self) -> bool:
        """Continuou viável na observação seguinte."""

        return (
            self.before.is_viable
            and self.after is not None
            and self.after.is_viable
        )

    @property
    def shortfall_change(self) -> Decimal | None:
        """Variação do déficit. Negativo significa aproximar-se.

        `None` quando qualquer das pontas não é calculável — a
        rota sumiu do ciclo seguinte, ou o book ficou raso. Zero
        significaria "não mudou", que é afirmação diferente.
        """

        if self.after is None:
            return None

        before = self.before.shortfall
        after = self.after.shortfall

        if before is None or after is None:
            return None

        return after - before

    def to_dict(self) -> dict[str, Any]:
        change = self.shortfall_change

        return {
            "buy_venue_id": self.buy_venue_id,
            "sell_venue_id": self.sell_venue_id,
            "from_cycle_index": self.from_cycle_index,
            "to_cycle_index": self.to_cycle_index,
            "was_viable": self.before.is_viable,
            "survived": self.survived,
            "shortfall_before": (
                str(self.before.shortfall)
                if self.before.shortfall is not None
                else None
            ),
            "shortfall_after": (
                str(self.after.shortfall)
                if self.after is not None
                and self.after.shortfall is not None
                else None
            ),
            "shortfall_change": (
                str(change) if change is not None else None
            ),
        }


@dataclass(frozen=True, slots=True)
class PersistenceReport:
    """Todas as transições entre ciclos consecutivos."""

    session_id: str
    transitions: tuple[RoutePersistence, ...] = ()

    @property
    def routes_compared(self) -> int:
        return len(self.transitions)

    @property
    def viable_before(self) -> int:
        return sum(
            1
            for transition in self.transitions
            if transition.before.is_viable
        )

    @property
    def survived(self) -> int:
        return sum(
            1
            for transition in self.transitions
            if transition.survived
        )

    @property
    def median_shortfall_change(self) -> Decimal | None:
        """Mediana, não média: um ciclo com book raso distorce.

        A média de uma amostra pequena com um valor extremo diz
        mais sobre o extremo do que sobre o conjunto.
        """

        changes = sorted(
            transition.shortfall_change
            for transition in self.transitions
            if transition.shortfall_change is not None
        )

        if not changes:
            return None

        middle = len(changes) // 2

        if len(changes) % 2:
            return changes[middle]

        return (
            changes[middle - 1] + changes[middle]
        ) / Decimal("2")

    def to_dict(self) -> dict[str, Any]:
        median = self.median_shortfall_change

        return {
            "session_id": self.session_id,
            "routes_compared": self.routes_compared,
            "viable_before": self.viable_before,
            "survived": self.survived,
            "median_shortfall_change": (
                str(median) if median is not None else None
            ),
            "transitions": [
                transition.to_dict()
                for transition in self.transitions
            ],
        }


def compare_consecutive_cycles(
    scanner: CexCexScanner,
    earlier: RecordedCycle,
    later: RecordedCycle,
    *,
    friction: FrictionModel | None = None,
) -> tuple[RoutePersistence, ...]:
    """Recalcula as rotas do ciclo anterior sobre o seguinte."""

    model = friction or FrictionModel()

    before = cycle_margin(scanner, earlier, friction=model)

    later_books = {
        book.venue_id: book for book in later.books
    }

    transitions: list[RoutePersistence] = []

    for route in before.routes:
        venues_present = (
            route.buy_venue_id in later_books
            and route.sell_venue_id in later_books
        )

        after = (
            route_margin(
                scanner,
                buy_venue_id=route.buy_venue_id,
                sell_venue_id=route.sell_venue_id,
                books=later_books,
                quantity=later.requested_quantity,
                moment=later.scanned_at,
            )
            if venues_present
            else None
        )

        transitions.append(
            RoutePersistence(
                buy_venue_id=route.buy_venue_id,
                sell_venue_id=route.sell_venue_id,
                from_cycle_index=earlier.cycle_index,
                to_cycle_index=later.cycle_index,
                before=route,
                after=after,
            )
        )

    return tuple(transitions)


def persistence_report(
    scanner: CexCexScanner,
    cycles: Sequence[RecordedCycle],
    *,
    session_id: str = "",
    friction: FrictionModel | None = None,
) -> PersistenceReport:
    """Compara cada ciclo com o imediatamente seguinte.

    Uma gravação amostrada tem buracos deliberados: com
    `every_n_cycles=3`, ciclos consecutivos no arquivo estão a
    três minutos um do outro, não a um. O relatório preserva os
    índices originais justamente para que essa distância não se
    perca na leitura.
    """

    transitions: list[RoutePersistence] = []

    for earlier, later in zip(cycles, cycles[1:]):
        transitions.extend(
            compare_consecutive_cycles(
                scanner,
                earlier,
                later,
                friction=friction,
            )
        )

    return PersistenceReport(
        session_id=str(session_id),
        transitions=tuple(transitions),
    )


def persistence_report_for_file(
    path: Any,
    *,
    friction: FrictionModel | None = None,
) -> PersistenceReport:
    from app.crypto_arbitrage.recording.sinks import (
        read_recording,
    )
    from app.crypto_arbitrage.replay.engine import (
        rebuild_scanner,
    )

    header, cycles = read_recording(path)

    return persistence_report(
        rebuild_scanner(header),
        cycles,
        session_id=header.session_id,
        friction=friction,
    )
