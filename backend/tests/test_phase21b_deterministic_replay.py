"""Fase 21B — replay determinístico.

O valor do replay não está em recalcular, está em **discordar**.
Um replay que reproduz tudo confirma que o motor é determinístico
e que a gravação é completa; um que diverge aponta onde o
comportamento mudou.

Por isso os testes que mais importam aqui são os que **provocam**
divergência: taxa alterada no cabeçalho, relatório adulterado,
relógio errado. Um replay que só sabe concordar não serviria de
rede de segurança para nada.

Nada aqui toca rede.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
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
from app.crypto_arbitrage.recording.format import (
    RecordedCycle,
    RecordingHeader,
)
from app.crypto_arbitrage.recording.recorder import (
    CycleRecorder,
)
from app.crypto_arbitrage.recording.sinks import (
    JsonlFileSink,
)
from app.crypto_arbitrage.replay.engine import (
    VOLATILE_FIELDS,
    CycleComparison,
    ReplayReport,
    diff_payloads,
    rebuild_scanner,
    replay_cycle,
    replay_cycles,
    replay_file,
    strip_volatile,
)


# Deliberadamente no passado: se o replay usar o relogio do
# presente, todo book vira stale e o teste denuncia.
PAST = datetime(2026, 1, 15, 9, 30, tzinfo=timezone.utc)
PAIR = build_pair("BTC", "USDT")
QUANTITY = Decimal("0.01")


def book(venue_id, *, bid, ask, moment=PAST):
    return OrderBookSnapshot(
        venue_id=venue_id,
        instrument_id="BTCUSDT",
        bids=(
            OrderBookLevel(
                price=Decimal(bid),
                quantity=Decimal("5"),
            ),
        ),
        asks=(
            OrderBookLevel(
                price=Decimal(ask),
                quantity=Decimal("5"),
            ),
        ),
        exchange_timestamp=moment,
        received_timestamp=moment,
    )


def profitable_books(moment=PAST):
    """Comprar barato na A, vender caro na B."""

    return {
        "VENUE_A": book(
            "VENUE_A",
            bid="99.00",
            ask="100.00",
            moment=moment,
        ),
        "VENUE_B": book(
            "VENUE_B",
            bid="120.00",
            ask="121.00",
            moment=moment,
        ),
    }


def fee_schedule(rate="0.001"):
    schedule = FeeSchedule()

    for venue_id in ("VENUE_A", "VENUE_B"):
        schedule.register(
            FeeRate(
                venue_id=venue_id,
                instrument_id="BTCUSDT",
                maker_rate=Decimal(rate),
                taker_rate=Decimal(rate),
                source="teste",
                effective_at=PAST - timedelta(days=1),
            )
        )

    return schedule


def make_scanner(rate="0.001"):
    return CexCexScanner(
        fee_schedule=fee_schedule(rate),
        cost_model=CostModel.create(
            slippage_ratio="0.0005",
            safety_buffer_ratio="0.0005",
        ),
        freshness=FreshnessPolicy.create(
            max_age_ms="5000",
            max_clock_skew_ms="500",
        ),
    )


def make_header(scanner=None, session_id="sessao"):
    scanner = scanner or make_scanner()

    return RecordingHeader(
        session_id=session_id,
        started_at=PAST,
        scanner=scanner.status(),
        fees=tuple(
            rate.to_dict()
            for rate in scanner.fee_schedule.rates()
        ),
    )


def make_cycle(scanner=None, index=0, books=None):
    """Um ciclo gravado com um relatório de verdade."""

    scanner = scanner or make_scanner()
    books = books if books is not None else profitable_books()

    report = scanner.scan(
        pair=PAIR,
        quantity=QUANTITY,
        books=books,
        now=PAST,
    )

    return RecordedCycle(
        cycle_index=index,
        scanned_at=PAST,
        pair=PAIR,
        requested_quantity=QUANTITY,
        books=tuple(books[key] for key in sorted(books)),
        expected_report=report.to_dict(),
    )


# --- A premissa: o cenário produz oportunidade ----------------


def test_the_fixture_actually_finds_an_opportunity():
    """Sem isto, os demais testes comparariam listas vazias."""
    cycle = make_cycle()

    assert cycle.expected_report["opportunities"]


# --- Campos voláteis ------------------------------------------


def test_opportunity_id_is_the_only_volatile_field():
    """Cada acrescimo aqui e um pedaco que deixa de ser verificado."""
    assert VOLATILE_FIELDS == {"opportunity_id"}


def test_opportunity_ids_really_do_change_between_runs():
    """A razao de existir strip_volatile."""
    first = make_cycle().expected_report["opportunities"][0]
    second = make_cycle().expected_report["opportunities"][0]

    assert (
        first["opportunity_id"] != second["opportunity_id"]
    )


def test_volatile_fields_are_stripped_at_any_depth():
    payload = {
        "opportunity_id": "a",
        "nested": {
            "opportunity_id": "b",
            "keep": "1",
        },
        "items": [{"opportunity_id": "c", "keep": "2"}],
    }

    assert strip_volatile(payload) == {
        "nested": {"keep": "1"},
        "items": [{"keep": "2"}],
    }


def test_stripping_leaves_everything_else_alone():
    cycle = make_cycle()
    stripped = strip_volatile(cycle.expected_report)

    opportunity = stripped["opportunities"][0]

    assert "opportunity_id" not in opportunity
    assert opportunity["buy_venue_id"] == "VENUE_A"
    assert opportunity["sell_venue_id"] == "VENUE_B"


# --- O diff precisa dizer onde ---------------------------------


def test_identical_payloads_have_no_differences():
    assert diff_payloads({"a": "1"}, {"a": "1"}) == ()


def test_a_changed_scalar_is_reported_with_its_path():
    differences = diff_payloads(
        {"outer": {"inner": "1"}},
        {"outer": {"inner": "2"}},
    )

    assert len(differences) == 1
    assert "$.outer.inner" in differences[0]
    assert "'1'" in differences[0]
    assert "'2'" in differences[0]


def test_a_missing_key_is_reported():
    differences = diff_payloads({"a": "1"}, {})

    assert "ausente no replay" in differences[0]


def test_an_extra_key_is_reported():
    differences = diff_payloads({}, {"a": "1"})

    assert "ausente na gravação" in differences[0]


def test_a_length_mismatch_is_reported_once():
    differences = diff_payloads(["a"], ["a", "b"])

    assert len(differences) == 1
    assert "1 itens" in differences[0]


def test_list_positions_appear_in_the_path():
    differences = diff_payloads(
        [{"v": "1"}],
        [{"v": "2"}],
    )

    assert "$[0].v" in differences[0]


# --- Reconstrução do scanner ----------------------------------


def test_the_scanner_is_rebuilt_from_the_header():
    scanner = make_scanner()
    rebuilt = rebuild_scanner(make_header(scanner))

    assert (
        rebuilt.cost_model.to_dict()
        == scanner.cost_model.to_dict()
    )
    assert (
        rebuilt.freshness.max_age_ms
        == scanner.freshness.max_age_ms
    )
    assert len(rebuilt.fee_schedule) == 2


def test_the_clock_skew_survives_the_header():
    """Faz parte da politica e muda o veredito de frescor."""
    scanner = CexCexScanner(
        fee_schedule=fee_schedule(),
        freshness=FreshnessPolicy.create(
            max_age_ms="5000",
            max_clock_skew_ms="1234",
        ),
    )

    rebuilt = rebuild_scanner(make_header(scanner))

    assert rebuilt.freshness.max_clock_skew_ms == Decimal(
        "1234"
    )


def test_an_older_recording_falls_back_to_the_default_skew():
    """Gravacoes anteriores a 14/08/2026 nao trazem o campo."""
    header = make_header()
    scanner_payload = dict(header.scanner)
    scanner_payload.pop("freshness_clock_skew_ms")

    rebuilt = rebuild_scanner(
        RecordingHeader(
            session_id=header.session_id,
            started_at=header.started_at,
            scanner=scanner_payload,
            fees=header.fees,
        )
    )

    assert rebuilt.freshness.max_clock_skew_ms == Decimal(
        "500"
    )


def test_a_header_without_the_cost_model_is_refused():
    """Sem as regras, o replay compararia com outra coisa."""
    header = RecordingHeader(
        session_id="s",
        started_at=PAST,
        scanner={"freshness_limit_ms": "5000"},
    )

    with pytest.raises(DomainValidationError):
        rebuild_scanner(header)


# --- O replay concorda quando deve ----------------------------


def test_a_recorded_cycle_reproduces_exactly():
    scanner = make_scanner()
    cycle = make_cycle(scanner)

    comparison = replay_cycle(rebuild_scanner(
        make_header(scanner)
    ), cycle)

    assert comparison.matched
    assert comparison.differences == ()
    assert comparison.error is None


def test_the_recorded_clock_is_used_not_the_present():
    """A armadilha central da fase.

    Os books estao datados de janeiro. Com o relogio do presente,
    a idade seria de meses e tudo cairia por frescor — o replay
    devolveria zero rotas e pareceria "o mercado nao tinha
    oportunidade".
    """
    scanner = make_scanner()
    cycle = make_cycle(scanner)

    comparison = replay_cycle(
        rebuild_scanner(make_header(scanner)),
        cycle,
    )

    assert comparison.matched

    # E a prova de que nao foi tudo rejeitado por stale.
    assert cycle.expected_report["opportunities"]


def test_replaying_the_same_cycle_twice_gives_the_same_answer():
    scanner = make_scanner()
    cycle = make_cycle(scanner)
    rebuilt = rebuild_scanner(make_header(scanner))

    first = replay_cycle(rebuilt, cycle)
    second = replay_cycle(rebuilt, cycle)

    assert first == second


# --- O replay discorda quando deve ----------------------------


def test_a_tampered_report_is_caught_and_located():
    scanner = make_scanner()
    cycle = make_cycle(scanner)

    tampered = dict(cycle.expected_report)
    opportunities = [
        dict(item) for item in tampered["opportunities"]
    ]
    opportunities[0]["buy_vwap"] = "999.99"
    tampered["opportunities"] = opportunities

    comparison = replay_cycle(
        rebuild_scanner(make_header(scanner)),
        RecordedCycle(
            cycle_index=0,
            scanned_at=PAST,
            pair=PAIR,
            requested_quantity=QUANTITY,
            books=cycle.books,
            expected_report=tampered,
        ),
    )

    assert not comparison.matched
    assert any(
        "buy_vwap" in difference
        for difference in comparison.differences
    )


def test_a_different_fee_in_the_header_changes_the_result():
    """Prova que a tabela de taxas viaja e e usada de verdade.

    Se o replay lesse as taxas de outro lugar, trocar o cabecalho
    nao mudaria nada e a gravacao estaria descrevendo regras que
    nao governam o recalculo.
    """
    recorded_with = make_scanner(rate="0.001")
    cycle = make_cycle(recorded_with)

    replayed_with = make_scanner(rate="0.02")

    comparison = replay_cycle(
        rebuild_scanner(make_header(replayed_with)),
        cycle,
    )

    assert not comparison.matched
    assert comparison.differences


def test_a_scan_that_raises_becomes_a_recorded_error():
    scanner = make_scanner()

    class Exploding:
        def scan(self, **kwargs):
            raise RuntimeError("motor quebrou")

    comparison = replay_cycle(Exploding(), make_cycle(scanner))

    assert not comparison.matched
    assert "motor quebrou" in comparison.error


# --- Relatório da sessão --------------------------------------


def test_a_full_recording_reports_every_cycle():
    scanner = make_scanner()
    header = make_header(scanner)
    cycles = [make_cycle(scanner, index=i) for i in range(3)]

    report = replay_cycles(header, cycles)

    assert report.cycles_replayed == 3
    assert report.matched == 3
    assert report.mismatched == 0
    assert report.is_reproducible
    assert report.first_mismatch is None


def test_an_empty_recording_is_not_reproducible():
    """Ausencia de evidencia nao e evidencia de reproducao."""
    report = ReplayReport(session_id="s")

    assert report.cycles_replayed == 0
    assert not report.is_reproducible


def test_the_first_mismatch_is_easy_to_find():
    report = ReplayReport(
        session_id="s",
        comparisons=(
            CycleComparison(cycle_index=0, matched=True),
            CycleComparison(
                cycle_index=1,
                matched=False,
                differences=("$.x: gravado='1'",),
            ),
            CycleComparison(cycle_index=2, matched=False),
        ),
    )

    assert report.mismatched == 2
    assert report.first_mismatch.cycle_index == 1
    assert not report.is_reproducible


def test_the_report_serializes_for_a_human():
    scanner = make_scanner()
    report = replay_cycles(
        make_header(scanner),
        [make_cycle(scanner)],
    )

    payload = report.to_dict()

    assert payload["cycles_replayed"] == 1
    assert payload["is_reproducible"] is True
    assert payload["comparisons"][0]["matched"] is True


# --- 21A e 21B juntas -----------------------------------------


def test_a_file_recorded_by_21a_replays_clean(tmp_path):
    """O encaixe entre os dois incrementos, ponta a ponta."""
    path = tmp_path / "sessao.jsonl"
    scanner = make_scanner()

    recorder = CycleRecorder(
        JsonlFileSink(path),
        session_id="ponta-a-ponta",
    )
    recorder.start(
        scanner_status=scanner.status(),
        fee_schedule=scanner.fee_schedule,
    )

    for _ in range(3):
        books = profitable_books()

        recorder.record(
            pair=PAIR,
            requested_quantity=QUANTITY,
            scanned_at=PAST,
            books=books,
            expected_report=scanner.scan(
                pair=PAIR,
                quantity=QUANTITY,
                books=books,
                now=PAST,
            ).to_dict(),
        )

    recorder.close()

    report = replay_file(path)

    assert report.session_id == "ponta-a-ponta"
    assert report.cycles_replayed == 3
    assert report.is_reproducible


def test_a_recording_with_no_opportunities_also_replays(
    tmp_path,
):
    """O caso comum em producao: nenhuma rota lucrativa."""
    path = tmp_path / "vazia.jsonl"
    scanner = make_scanner()

    # Spreads que nao cobrem os custos.
    books = {
        "VENUE_A": book("VENUE_A", bid="99.99", ask="100.00"),
        "VENUE_B": book("VENUE_B", bid="100.00", ask="100.01"),
    }

    recorder = CycleRecorder(JsonlFileSink(path))
    recorder.start(
        scanner_status=scanner.status(),
        fee_schedule=scanner.fee_schedule,
    )
    recorder.record(
        pair=PAIR,
        requested_quantity=QUANTITY,
        scanned_at=PAST,
        books=books,
        expected_report=scanner.scan(
            pair=PAIR,
            quantity=QUANTITY,
            books=books,
            now=PAST,
        ).to_dict(),
    )
    recorder.close()

    report = replay_file(path)

    assert report.is_reproducible
