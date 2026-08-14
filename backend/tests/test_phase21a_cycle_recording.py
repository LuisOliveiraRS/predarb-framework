"""Fase 21A — formato canônico e gravação de ciclos.

O objetivo da fase é replay verificável, e isso impõe duas
propriedades que os testes precisam travar:

**Determinismo byte a byte.** Duas gravações da mesma entrada têm
de produzir os mesmos bytes, senão "relatório reproduzível" não é
comparável.

**Ida e volta sem perda.** O que sai da gravação tem de reconstruir
exatamente o que entrou, incluindo `Decimal` e timezone. Um
`Decimal` que vira `float` no caminho carrega erro de
representação para dentro do replay sem deixar rastro.

Nada aqui toca rede.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.settings import Settings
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
from app.crypto_arbitrage.recording.format import (
    RECORDING_SCHEMA_VERSION,
    RecordedCycle,
    RecordingHeader,
    book_from_dict,
    dumps_line,
    loads_line,
)
from app.crypto_arbitrage.recording.recorder import (
    CycleRecorder,
    SamplingPolicy,
)
from app.crypto_arbitrage.recording.sinks import (
    InMemorySink,
    JsonlFileSink,
    NullSink,
    RecordingSink,
    read_recording,
)


MOMENT = datetime(2026, 8, 14, 12, 0, tzinfo=timezone.utc)
PAIR = build_pair("BTC", "USDT")


def make_book(venue_id="BINANCE", *, bid="60000.10", ask="60001.20"):
    return OrderBookSnapshot(
        venue_id=venue_id,
        instrument_id="BTCUSDT",
        bids=(
            OrderBookLevel(
                price=Decimal(bid),
                quantity=Decimal("1.5"),
            ),
            OrderBookLevel(
                price=Decimal("59999.00"),
                quantity=Decimal("2.25"),
            ),
        ),
        asks=(
            OrderBookLevel(
                price=Decimal(ask),
                quantity=Decimal("0.75"),
            ),
            OrderBookLevel(
                price=Decimal("60002.50"),
                quantity=Decimal("3.125"),
            ),
        ),
        exchange_timestamp=MOMENT,
        received_timestamp=MOMENT + timedelta(milliseconds=40),
        sequence=99,
    )


def make_cycle(index=0, books=None):
    return RecordedCycle(
        cycle_index=index,
        scanned_at=MOMENT,
        pair=PAIR,
        requested_quantity=Decimal("0.01"),
        books=books if books is not None else (make_book(),),
        venue_errors={"OKX": "timeout"},
        expected_report={"opportunities": [], "rejected": []},
    )


def make_fee_schedule():
    schedule = FeeSchedule()

    for venue_id in ("OKX", "BINANCE"):
        schedule.register(
            FeeRate(
                venue_id=venue_id,
                instrument_id="BTCUSDT",
                maker_rate=Decimal("0.001"),
                taker_rate=Decimal("0.001"),
                source="teste",
                effective_at=MOMENT,
            )
        )

    return schedule


# --- Determinismo e recusa de float ---------------------------

def test_serialization_is_byte_identical_across_runs():
    first = dumps_line(make_cycle().to_dict())
    second = dumps_line(make_cycle().to_dict())

    assert first == second


def test_keys_are_sorted_so_dict_order_cannot_leak():
    line = dumps_line({"b": "2", "a": "1", "c": "3"})

    assert line == '{"a":"1","b":"2","c":"3"}'


def test_a_decimal_that_escaped_stringification_is_refused():
    """Deixar o json resolver produziria float silenciosamente."""
    with pytest.raises(DomainValidationError) as raised:
        dumps_line({"price": Decimal("0.1")})

    assert "str" in str(raised.value)


def test_a_float_is_refused_too():
    """O `default` do json nao pega float: ele e tipo nativo.

    Este teste falhou na primeira execucao e por isso existe
    `reject_floats`. Sem ele, um float atravessaria a gravacao
    inteira sem tocar em guarda nenhuma.
    """
    with pytest.raises(DomainValidationError) as raised:
        dumps_line({"price": 0.1})

    assert "float" in str(raised.value)


def test_a_float_nested_deep_is_refused():
    payload = {
        "books": [
            {"bids": [{"price": "1", "quantity": 0.5}]},
        ],
    }

    with pytest.raises(DomainValidationError) as raised:
        dumps_line(payload)

    # O caminho ate o valor ruim aparece na mensagem.
    assert "quantity" in str(raised.value)


def test_integers_are_still_allowed():
    """cycle_index e sequence sao int e devem passar."""
    assert dumps_line({"n": 3}) == '{"n":3}'


def test_booleans_are_still_allowed():
    assert dumps_line({"ok": True}) == '{"ok":true}'


def test_prices_survive_as_text():
    line = dumps_line(make_book().to_dict())

    assert '"price":"60000.10"' in line
    assert "60000.1," not in line


def test_a_quantity_with_trailing_zeros_keeps_them():
    """Decimal('1.50') != Decimal('1.5') na apresentacao."""
    book = OrderBookSnapshot(
        venue_id="OKX",
        instrument_id="BTC-USDT",
        bids=(
            OrderBookLevel(
                price=Decimal("100.00"),
                quantity=Decimal("1.50"),
            ),
        ),
        asks=(
            OrderBookLevel(
                price=Decimal("101.00"),
                quantity=Decimal("2.0"),
            ),
        ),
        exchange_timestamp=MOMENT,
        received_timestamp=MOMENT,
    )

    restored = book_from_dict(book.to_dict())

    assert str(restored.bids[0].quantity) == "1.50"


# --- Ida e volta ----------------------------------------------


def test_a_book_survives_the_round_trip():
    original = make_book()
    restored = book_from_dict(original.to_dict())

    assert restored == original


def test_a_cycle_survives_the_round_trip():
    original = make_cycle()
    restored = RecordedCycle.from_dict(
        loads_line(dumps_line(original.to_dict()))
    )

    assert restored.cycle_index == original.cycle_index
    assert restored.scanned_at == original.scanned_at
    assert restored.pair == original.pair
    assert (
        restored.requested_quantity
        == original.requested_quantity
    )
    assert restored.books == original.books
    assert restored.venue_errors == original.venue_errors
    assert (
        restored.expected_report == original.expected_report
    )


def test_a_header_survives_the_round_trip():
    original = RecordingHeader(
        session_id="sessao-1",
        started_at=MOMENT,
        scanner={"freshness_limit_ms": "5000"},
        fees=tuple(
            rate.to_dict()
            for rate in make_fee_schedule().rates()
        ),
        notes="teste",
    )

    restored = RecordingHeader.from_dict(
        loads_line(dumps_line(original.to_dict()))
    )

    assert restored == original


def test_timezone_is_preserved():
    restored = book_from_dict(make_book().to_dict())

    assert restored.exchange_timestamp.tzinfo is not None
    assert restored.exchange_timestamp == MOMENT


def test_a_naive_timestamp_in_the_file_is_refused():
    payload = make_book().to_dict()
    payload["exchange_timestamp"] = "2026-08-14T12:00:00"

    with pytest.raises(DomainValidationError):
        book_from_dict(payload)


def test_a_corrupted_book_is_refused_on_read():
    """Gravacao corrompida nao pode virar dado bom no replay."""
    payload = make_book().to_dict()
    payload["bids"] = list(reversed(payload["bids"]))

    with pytest.raises(DomainValidationError):
        book_from_dict(payload)


def test_an_unknown_schema_version_is_refused():
    payload = RecordingHeader(
        session_id="s",
        started_at=MOMENT,
        scanner={},
    ).to_dict()

    payload["schema_version"] = RECORDING_SCHEMA_VERSION + 1

    with pytest.raises(DomainValidationError):
        RecordingHeader.from_dict(payload)


def test_a_cycle_where_the_header_belongs_is_refused():
    with pytest.raises(DomainValidationError):
        RecordingHeader.from_dict(make_cycle().to_dict())


# --- A tabela de taxas viaja junto ----------------------------


def test_fee_rates_come_out_in_a_stable_order():
    """Ordem de insercao nao pode vazar para o arquivo."""
    rates = make_fee_schedule().rates()

    assert [rate.venue_id for rate in rates] == [
        "BINANCE",
        "OKX",
    ]


def test_the_header_carries_the_actual_fees_not_a_count():
    """known_fee_entries nao bastaria: taxa diferente, mesma contagem."""
    recorder = CycleRecorder(InMemorySink())

    header = recorder.start(
        scanner_status={"known_fee_entries": 2},
        fee_schedule=make_fee_schedule(),
    )

    assert len(header.fees) == 2
    assert header.fees[0]["taker_rate"] == "0.001"


# --- Amostragem -----------------------------------------------


def test_every_cycle_is_recorded_by_default():
    sink = InMemorySink()
    recorder = CycleRecorder(sink)
    recorder.start()

    for index in range(4):
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={"BINANCE": make_book()},
        )

    # Cabecalho mais quatro ciclos.
    assert len(sink.lines) == 5


def test_sampling_keeps_every_nth_cycle():
    sink = InMemorySink()
    recorder = CycleRecorder(
        sink,
        policy=SamplingPolicy(every_n_cycles=3),
    )
    recorder.start()

    recorded = [
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={"BINANCE": make_book()},
        )
        for _ in range(7)
    ]

    kept = [cycle for cycle in recorded if cycle is not None]

    assert [cycle.cycle_index for cycle in kept] == [0, 3, 6]


def test_observed_and_recorded_are_counted_separately():
    """Com amostragem ha buracos deliberados, e isso e informacao."""
    recorder = CycleRecorder(
        InMemorySink(),
        policy=SamplingPolicy(every_n_cycles=2),
    )
    recorder.start()

    for _ in range(5):
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={},
        )

    status = recorder.status()

    assert status["cycles_observed"] == 5
    assert status["cycles_recorded"] == 3


def test_the_maximum_stops_the_recording():
    recorder = CycleRecorder(
        InMemorySink(),
        policy=SamplingPolicy(maximum_cycles=2),
    )
    recorder.start()

    for _ in range(5):
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={},
        )

    assert recorder.status()["cycles_recorded"] == 2
    assert recorder.is_complete


def test_nothing_is_recorded_before_start():
    """Ciclo sem cabecalho produziria arquivo ilegivel."""
    sink = InMemorySink()
    recorder = CycleRecorder(sink)

    assert (
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={},
        )
        is None
    )

    assert sink.lines == []


def test_starting_twice_is_refused():
    recorder = CycleRecorder(InMemorySink())
    recorder.start()

    with pytest.raises(DomainValidationError):
        recorder.start()


def test_recording_after_close_is_refused():
    recorder = CycleRecorder(InMemorySink())
    recorder.start()
    recorder.close()

    with pytest.raises(DomainValidationError):
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={},
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"every_n_cycles": 0},
        {"every_n_cycles": -1},
        {"maximum_cycles": -1},
    ],
)
def test_invalid_sampling_is_refused(kwargs):
    with pytest.raises(DomainValidationError):
        SamplingPolicy(**kwargs)


def test_books_are_written_in_a_stable_venue_order():
    """Dois ciclos com as mesmas venues, as mesmas linhas."""
    recorder = CycleRecorder(InMemorySink())
    recorder.start()

    cycle = recorder.record(
        pair=PAIR,
        requested_quantity="0.01",
        scanned_at=MOMENT,
        books={
            "OKX": make_book("OKX"),
            "BINANCE": make_book("BINANCE"),
            "BYBIT": make_book("BYBIT"),
        },
    )

    assert cycle.venue_ids == ("BINANCE", "BYBIT", "OKX")


# --- Sinks ----------------------------------------------------


def test_the_sinks_satisfy_the_protocol():
    for sink in (NullSink(), InMemorySink()):
        assert isinstance(sink, RecordingSink)


def test_the_null_sink_discards_without_failing():
    sink = NullSink()
    recorder = CycleRecorder(sink)
    recorder.start()

    recorder.record(
        pair=PAIR,
        requested_quantity="0.01",
        scanned_at=MOMENT,
        books={},
    )

    assert sink.cycles == 1


def test_a_file_recording_reads_back_intact(tmp_path):
    path = tmp_path / "sessao" / "ciclos.jsonl"

    recorder = CycleRecorder(
        JsonlFileSink(path),
        session_id="sessao-1",
    )
    recorder.start(
        scanner_status={"freshness_limit_ms": "5000"},
        fee_schedule=make_fee_schedule(),
    )

    for _ in range(3):
        recorder.record(
            pair=PAIR,
            requested_quantity="0.01",
            scanned_at=MOMENT,
            books={"BINANCE": make_book()},
            expected_report={"opportunities": []},
        )

    recorder.close()

    header, cycles = read_recording(path)

    assert header.session_id == "sessao-1"
    assert len(header.fees) == 2
    assert len(cycles) == 3
    assert cycles[0].books[0] == make_book()
    assert cycles[2].cycle_index == 2


def test_the_file_uses_unix_newlines(tmp_path):
    """No Windows o padrao gravaria \\r\\n e quebraria a comparacao."""
    path = tmp_path / "ciclos.jsonl"

    recorder = CycleRecorder(JsonlFileSink(path))
    recorder.start()
    recorder.record(
        pair=PAIR,
        requested_quantity="0.01",
        scanned_at=MOMENT,
        books={},
    )
    recorder.close()

    raw = path.read_bytes()

    assert b"\r\n" not in raw
    assert raw.count(b"\n") == 2


def test_two_recordings_of_the_same_input_match_byte_for_byte(
    tmp_path,
):
    """A propriedade que sustenta toda a fase."""
    paths = []

    for name in ("a.jsonl", "b.jsonl"):
        path = tmp_path / name

        recorder = CycleRecorder(
            JsonlFileSink(path),
            session_id="fixa",
            clock=lambda: MOMENT,
        )
        recorder.start(fee_schedule=make_fee_schedule())

        for _ in range(3):
            recorder.record(
                pair=PAIR,
                requested_quantity="0.01",
                scanned_at=MOMENT,
                books={
                    "OKX": make_book("OKX"),
                    "BINANCE": make_book("BINANCE"),
                },
            )

        recorder.close()
        paths.append(path)

    assert paths[0].read_bytes() == paths[1].read_bytes()


def test_no_file_is_left_behind_when_nothing_is_written(tmp_path):
    path = tmp_path / "vazio.jsonl"

    JsonlFileSink(path).close()

    assert not path.exists()


def test_an_empty_recording_is_refused_on_read(tmp_path):
    path = tmp_path / "vazio.jsonl"
    path.write_text("", encoding="utf-8")

    with pytest.raises(DomainValidationError):
        read_recording(path)


# --- Configuração ---------------------------------------------


def test_recording_is_off_by_default():
    field = type(Settings()).model_fields[
        "CRYPTO_SCANNER_RECORDING_ENABLED"
    ]

    assert field.default is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"CRYPTO_SCANNER_RECORDING_EVERY_N_CYCLES": 0},
        {"CRYPTO_SCANNER_RECORDING_MAX_CYCLES": -1},
        {
            "CRYPTO_SCANNER_RECORDING_ENABLED": True,
            "CRYPTO_SCANNER_RECORDING_PATH": "   ",
        },
    ],
)
def test_settings_refuse_incoherent_recording(overrides):
    with pytest.raises(ValueError):
        Settings(**overrides)
