"""Fase 21C — fricção, margem e persistência.

A fase substitui o "expected versus realized" do roadmap, que não
tem o que comparar: o scanner encontra zero rotas lucrativas, logo
não existe `expected` de lucro para confrontar.

E o intervalo de gravação, sessenta segundos, não suporta replay
de latência: o book de duzentos milissegundos após a decisão não
existe nos dados. Produzir um número e chamá-lo de resultado
realizado seria invenção com aparência de medição.

O que se testa aqui, então, são três perguntas respondíveis:
quanta fricção mata a rota, quão longe da viabilidade ela ficou, e
se a diferença sobreviveu à observação seguinte.

Nada aqui toca rede.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
    PrecisionError,
)
from app.crypto_arbitrage.domain.fees import (
    FeeRate,
    FeeSchedule,
)
from app.crypto_arbitrage.domain.models import (
    OrderBookLevel,
    OrderBookSnapshot,
)
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.market_data.freshness import (
    FreshnessPolicy,
)
from app.crypto_arbitrage.opportunities.cex_cex import (
    CexCexScanner,
)
from app.crypto_arbitrage.opportunities.profitability import (
    CostModel,
)
from app.crypto_arbitrage.recording.format import RecordedCycle
from app.crypto_arbitrage.recording.recorder import (
    CycleRecorder,
)
from app.crypto_arbitrage.recording.sinks import (
    JsonlFileSink,
)
from app.crypto_arbitrage.replay.friction import (
    FrictionModel,
    apply_friction,
    apply_friction_to_books,
)
from app.crypto_arbitrage.replay.margin import (
    CycleMargin,
    RouteMargin,
    cycle_margin,
    margin_report,
    margin_report_for_file,
    route_margin,
)
from app.crypto_arbitrage.replay.persistence import (
    PersistenceReport,
    RoutePersistence,
    persistence_report,
)


MOMENT = datetime(2026, 3, 10, 14, 0, tzinfo=timezone.utc)
PAIR = build_pair("BTC", "USDT")
QUANTITY = Decimal("1")


def book(venue_id, *, bid, ask, depth="10", moment=MOMENT):
    return OrderBookSnapshot(
        venue_id=venue_id,
        instrument_id="BTCUSDT",
        bids=(
            OrderBookLevel(
                price=Decimal(bid),
                quantity=Decimal(depth),
            ),
            OrderBookLevel(
                price=Decimal(bid) - Decimal("1"),
                quantity=Decimal(depth),
            ),
        ),
        asks=(
            OrderBookLevel(
                price=Decimal(ask),
                quantity=Decimal(depth),
            ),
            OrderBookLevel(
                price=Decimal(ask) + Decimal("1"),
                quantity=Decimal(depth),
            ),
        ),
        exchange_timestamp=moment,
        received_timestamp=moment,
    )


def scanner(rate="0.001"):
    schedule = FeeSchedule()

    for venue_id in ("VENUE_A", "VENUE_B"):
        schedule.register(
            FeeRate(
                venue_id=venue_id,
                instrument_id="BTCUSDT",
                maker_rate=Decimal(rate),
                taker_rate=Decimal(rate),
                source="teste",
                effective_at=MOMENT - timedelta(days=1),
            )
        )

    return CexCexScanner(
        fee_schedule=schedule,
        cost_model=CostModel.create(
            slippage_ratio="0",
            safety_buffer_ratio="0",
        ),
        freshness=FreshnessPolicy.create(max_age_ms="5000"),
    )


def profitable_books():
    """Spread largo o bastante para sobreviver às taxas."""

    return {
        "VENUE_A": book("VENUE_A", bid="99", ask="100"),
        "VENUE_B": book("VENUE_B", bid="130", ask="131"),
    }


def tight_books():
    """Venues alinhadas: nenhuma rota fecha."""

    return {
        "VENUE_A": book("VENUE_A", bid="99.99", ask="100.00"),
        "VENUE_B": book("VENUE_B", bid="100.00", ask="100.01"),
    }


def cycle(books, index=0, quantity=QUANTITY, moment=MOMENT):
    return RecordedCycle(
        cycle_index=index,
        scanned_at=moment,
        pair=PAIR,
        requested_quantity=quantity,
        books=tuple(books[key] for key in sorted(books)),
    )


# --- Fricção ---------------------------------------------------


def test_the_identity_model_changes_nothing():
    original = book("VENUE_A", bid="100", ask="101")

    assert apply_friction(original, FrictionModel()) is original


def test_adverse_movement_worsens_both_sides():
    """Um book gravado e usado como compra e como venda."""
    original = book("VENUE_A", bid="100", ask="200")

    degraded = apply_friction(
        original,
        FrictionModel.create(adverse_move_ratio="0.10"),
    )

    # Quem vende recebe menos.
    assert degraded.bids[0].price == Decimal("90.00")
    # Quem compra paga mais.
    assert degraded.asks[0].price == Decimal("220.00")


def test_depth_loss_shrinks_every_level():
    degraded = apply_friction(
        book("VENUE_A", bid="100", ask="101", depth="10"),
        FrictionModel.create(depth_loss_ratio="0.25"),
    )

    assert degraded.bids[0].quantity == Decimal("7.50")
    assert degraded.asks[0].quantity == Decimal("7.50")


def test_skipped_levels_remove_the_top_of_the_book():
    """Modela atores mais rapidos consumindo o topo."""
    original = book("VENUE_A", bid="100", ask="101")

    degraded = apply_friction(
        original,
        FrictionModel.create(skipped_levels=1),
    )

    assert len(degraded.bids) == 1
    assert degraded.bids[0].price == Decimal("99")
    assert degraded.asks[0].price == Decimal("102")


def test_a_level_emptied_by_depth_loss_disappears():
    """Nivel de quantidade zero seria recusado pelo dominio."""
    degraded = apply_friction(
        book("VENUE_A", bid="100", ask="101"),
        FrictionModel.create(depth_loss_ratio="0.25"),
    )

    assert all(
        level.quantity > 0
        for level in degraded.bids + degraded.asks
    )


def test_a_degraded_book_never_crosses():
    """Asks so sobem e bids so descem: o spread apenas alarga."""
    degraded = apply_friction(
        book("VENUE_A", bid="100.00", ask="100.01"),
        FrictionModel.create(adverse_move_ratio="0.25"),
    )

    assert degraded.bids[0].price < degraded.asks[0].price


def test_friction_never_improves_a_route():
    """A invariante central do modulo.

    Um modelo de estresse capaz de criar oportunidade estaria
    errado por construcao.
    """
    engine = scanner()
    books = profitable_books()

    baseline = cycle_margin(engine, cycle(books))

    for ratio in ("0.001", "0.01", "0.05"):
        stressed = cycle_margin(
            engine,
            cycle(books),
            friction=FrictionModel.create(
                adverse_move_ratio=ratio,
            ),
        )

        for before, after in zip(
            baseline.routes,
            stressed.routes,
        ):
            if (
                before.breakdown is None
                or after.breakdown is None
            ):
                continue

            assert (
                after.breakdown.expected_net_profit
                <= before.breakdown.expected_net_profit
            )


def test_more_friction_is_monotonically_worse():
    engine = scanner()
    books = profitable_books()

    profits = []

    for ratio in ("0", "0.01", "0.02", "0.05"):
        report = cycle_margin(
            engine,
            cycle(books),
            friction=FrictionModel.create(
                adverse_move_ratio=ratio,
            ),
        )

        profits.append(report.best_shortfall)

    # O deficit so cresce (ou o lucro so encolhe).
    assert profits == sorted(profits)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"adverse_move_ratio": "-0.01"},
        {"adverse_move_ratio": "0.5"},
        {"depth_loss_ratio": "-0.01"},
        {"depth_loss_ratio": "0.9"},
        {"skipped_levels": -1},
    ],
)
def test_invalid_friction_is_refused(kwargs):
    with pytest.raises(DomainValidationError):
        FrictionModel.create(**kwargs)


def test_a_float_ratio_is_refused():
    """Secao 28: nada de float em valor financeiro."""
    with pytest.raises(PrecisionError):
        FrictionModel.create(adverse_move_ratio=0.001)


def test_the_model_declares_itself():
    model = FrictionModel.create(
        adverse_move_ratio="0.001",
        depth_loss_ratio="0.2",
        skipped_levels=2,
    )

    assert model.to_dict() == {
        "adverse_move_ratio": "0.001",
        "depth_loss_ratio": "0.2",
        "skipped_levels": 2,
    }
    assert not model.is_identity


def test_friction_applies_to_every_venue():
    degraded = apply_friction_to_books(
        profitable_books(),
        FrictionModel.create(adverse_move_ratio="0.01"),
    )

    assert set(degraded) == {"VENUE_A", "VENUE_B"}
    assert degraded["VENUE_A"].asks[0].price > Decimal("100")


# --- Margem ----------------------------------------------------


def test_a_viable_route_has_no_shortfall():
    engine = scanner()
    books = profitable_books()

    margin = route_margin(
        engine,
        buy_venue_id="VENUE_A",
        sell_venue_id="VENUE_B",
        books=books,
        quantity=QUANTITY,
        moment=MOMENT,
    )

    assert margin.is_viable
    assert margin.shortfall == Decimal("0")


def test_a_losing_route_reports_how_much_was_missing():
    """O numero que o painel nunca mostrou."""
    engine = scanner()

    margin = route_margin(
        engine,
        buy_venue_id="VENUE_A",
        sell_venue_id="VENUE_B",
        books=tight_books(),
        quantity=QUANTITY,
        moment=MOMENT,
    )

    assert not margin.is_viable
    assert margin.shortfall > Decimal("0")
    assert margin.breakdown is not None


def test_an_uncalculable_route_reports_none_not_zero():
    """Zero seria indistinguivel de 'faltou exatamente nada'."""
    engine = scanner()

    margin = route_margin(
        engine,
        buy_venue_id="VENUE_A",
        sell_venue_id="VENUE_B",
        books=profitable_books(),
        # Profundidade total e 20 por lado.
        quantity=Decimal("500"),
        moment=MOMENT,
    )

    assert margin.shortfall is None
    assert margin.breakdown is None
    assert "InsufficientDepth" in margin.blocked_reason


def test_an_unknown_fee_blocks_the_route():
    engine = scanner()
    books = {
        "VENUE_A": book("VENUE_A", bid="99", ask="100"),
        "VENUE_C": book("VENUE_C", bid="130", ask="131"),
    }

    margin = route_margin(
        engine,
        buy_venue_id="VENUE_A",
        sell_venue_id="VENUE_C",
        books=books,
        quantity=QUANTITY,
        moment=MOMENT,
    )

    assert margin.shortfall is None
    assert "FeeUnknown" in margin.blocked_reason


def test_every_ordered_pair_is_evaluated():
    """Tres venues dao seis rotas, nao tres."""
    engine = scanner()
    books = dict(profitable_books())
    books["VENUE_A2"] = book("VENUE_A2", bid="99", ask="100")

    margin = cycle_margin(engine, cycle(books))

    assert len(margin.routes) == 6


def test_the_best_shortfall_is_the_closest_route():
    engine = scanner()
    margin = cycle_margin(engine, cycle(tight_books()))

    shortfalls = [
        route.shortfall
        for route in margin.routes
        if route.shortfall is not None
    ]

    assert margin.best_shortfall == min(shortfalls)


def test_a_cycle_with_no_calculable_route_reports_none():
    margin = CycleMargin(
        cycle_index=0,
        friction=FrictionModel(),
        routes=(
            RouteMargin(
                buy_venue_id="A",
                sell_venue_id="B",
                blocked_reason="sem profundidade",
            ),
        ),
    )

    assert margin.best_shortfall is None
    assert margin.viable_routes == ()


def test_the_report_aggregates_across_cycles():
    engine = scanner()

    report = margin_report(
        engine,
        [
            cycle(tight_books(), index=0),
            cycle(profitable_books(), index=1),
        ],
        session_id="s",
    )

    assert report.cycles_analysed == 2
    assert report.cycles_with_viable_route == 1
    assert report.best_shortfall == Decimal("0")


def test_the_report_serializes_for_a_human():
    engine = scanner()
    payload = margin_report(
        engine,
        [cycle(tight_books())],
        session_id="s",
    ).to_dict()

    assert payload["cycles_analysed"] == 1
    assert payload["cycles_with_viable_route"] == 0
    assert payload["best_shortfall"] is not None
    assert payload["friction"]["adverse_move_ratio"] == "0"


# --- Persistência ----------------------------------------------


def test_a_route_that_stays_viable_survived():
    engine = scanner()

    report = persistence_report(
        engine,
        [
            cycle(profitable_books(), index=0),
            cycle(profitable_books(), index=1),
        ],
    )

    assert report.viable_before > 0
    assert report.survived == report.viable_before


def test_a_route_that_stops_being_viable_did_not_survive():
    engine = scanner()

    report = persistence_report(
        engine,
        [
            cycle(profitable_books(), index=0),
            cycle(tight_books(), index=1),
        ],
    )

    assert report.viable_before > 0
    assert report.survived == 0


def test_a_venue_missing_later_yields_no_comparison():
    engine = scanner()

    later = cycle(
        {"VENUE_A": book("VENUE_A", bid="99", ask="100")},
        index=1,
    )

    report = persistence_report(
        engine,
        [cycle(profitable_books(), index=0), later],
    )

    assert all(
        transition.after is None
        and transition.shortfall_change is None
        for transition in report.transitions
    )


def test_the_shortfall_change_shows_the_direction():
    engine = scanner()

    report = persistence_report(
        engine,
        [
            cycle(tight_books(), index=0),
            cycle(profitable_books(), index=1),
        ],
    )

    changes = [
        transition.shortfall_change
        for transition in report.transitions
        if transition.shortfall_change is not None
    ]

    # Ficou viavel: o deficit caiu.
    assert min(changes) < Decimal("0")


def test_the_indices_of_the_original_cycles_are_preserved():
    """Amostragem cria buracos, e a distancia importa."""
    engine = scanner()

    report = persistence_report(
        engine,
        [
            cycle(tight_books(), index=0),
            cycle(tight_books(), index=3),
        ],
    )

    transition = report.transitions[0]

    assert transition.from_cycle_index == 0
    assert transition.to_cycle_index == 3


def test_consecutive_cycles_produce_n_minus_one_transitions():
    engine = scanner()

    report = persistence_report(
        engine,
        [cycle(tight_books(), index=i) for i in range(4)],
    )

    # Tres transicoes, duas rotas cada.
    assert report.routes_compared == 6


def test_the_median_ignores_uncomparable_transitions():
    report = PersistenceReport(
        session_id="s",
        transitions=(
            RoutePersistence(
                buy_venue_id="A",
                sell_venue_id="B",
                from_cycle_index=0,
                to_cycle_index=1,
                before=RouteMargin("A", "B", blocked_reason="x"),
                after=None,
            ),
        ),
    )

    assert report.median_shortfall_change is None


def test_an_empty_persistence_report_is_honest():
    report = PersistenceReport(session_id="s")

    assert report.routes_compared == 0
    assert report.survived == 0
    assert report.median_shortfall_change is None


def test_the_persistence_report_serializes():
    engine = scanner()

    payload = persistence_report(
        engine,
        [
            cycle(tight_books(), index=0),
            cycle(tight_books(), index=1),
        ],
        session_id="s",
    ).to_dict()

    assert payload["session_id"] == "s"
    assert payload["routes_compared"] == 2
    assert payload["transitions"][0]["was_viable"] is False


# --- 21A, 21B e 21C juntas -------------------------------------


def test_a_recorded_file_can_be_analysed_end_to_end(tmp_path):
    path = tmp_path / "sessao.jsonl"
    engine = scanner()

    recorder = CycleRecorder(
        JsonlFileSink(path),
        session_id="analise",
    )
    recorder.start(
        scanner_status=engine.status(),
        fee_schedule=engine.fee_schedule,
    )

    for index in range(3):
        books = tight_books()

        recorder.record(
            pair=PAIR,
            requested_quantity=QUANTITY,
            scanned_at=MOMENT + timedelta(minutes=index),
            books=books,
            expected_report=engine.scan(
                pair=PAIR,
                quantity=QUANTITY,
                books=books,
                now=MOMENT + timedelta(minutes=index),
            ).to_dict(),
        )

    recorder.close()

    report = margin_report_for_file(path)

    assert report.session_id == "analise"
    assert report.cycles_analysed == 3
    assert report.cycles_with_viable_route == 0
    # O numero que o painel nunca mostrou.
    assert report.best_shortfall > Decimal("0")


def test_friction_makes_a_recorded_session_strictly_worse(
    tmp_path,
):
    path = tmp_path / "sessao.jsonl"
    engine = scanner()

    recorder = CycleRecorder(JsonlFileSink(path))
    recorder.start(
        scanner_status=engine.status(),
        fee_schedule=engine.fee_schedule,
    )
    recorder.record(
        pair=PAIR,
        requested_quantity=QUANTITY,
        scanned_at=MOMENT,
        books=tight_books(),
    )
    recorder.close()

    baseline = margin_report_for_file(path)
    stressed = margin_report_for_file(
        path,
        friction=FrictionModel.create(
            adverse_move_ratio="0.001",
            depth_loss_ratio="0.2",
        ),
    )

    assert stressed.best_shortfall > baseline.best_shortfall
