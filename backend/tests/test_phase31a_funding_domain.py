"""Fase 31A — domínio de funding e parsers das três venues.

A fase existe por causa de uma medição. A 21C mostrou que
arbitragem espacial CEX-CEX é estruturalmente inviável — 2,19 bps
de edge contra 40 bps de custo — e uma medição seguinte mostrou
que pares menos líquidos são piores, não melhores. Funding é outra
mecânica: fluxo recorrente em vez de evento único.

Os testes protegem sobretudo duas coisas que erram em silêncio:
a anualização com intervalo errado, e a confusão entre média e
mediana como estimador de rendimento.

Formatos das venues confirmados contra as APIs reais em
14/08/2026. Nada aqui toca rede.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
    FundingDataError,
    FundingIntervalUnknownError,
    PrecisionError,
)
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.funding.models import (
    FundingRate,
    FundingSeries,
    derive_interval_hours,
    moment_from_milliseconds,
)
from app.crypto_arbitrage.funding.venues import (
    FUNDING_VENUES,
    binance_perpetual_symbol,
    bybit_perpetual_symbol,
    okx_perpetual_symbol,
    parse_binance_funding,
    parse_bybit_funding,
    parse_okx_funding,
)


BASE = datetime(2026, 8, 14, 0, 0, tzinfo=timezone.utc)
PAIR = build_pair("BTC", "USDT")


def rate(value, *, hours_ago=0, interval=None, venue="BINANCE"):
    return FundingRate(
        venue_id=venue,
        instrument_id="BTCUSDT",
        rate=value,
        funding_time=BASE + timedelta(hours=hours_ago),
        interval_hours=interval,
    )


def series(values, *, step_hours=8, venue="BINANCE"):
    return FundingSeries(
        venue_id=venue,
        instrument_id="BTCUSDT",
        rates=tuple(
            rate(value, hours_ago=index * step_hours)
            for index, value in enumerate(values)
        ),
    )


# --- Anualização ----------------------------------------------


def test_a_rate_without_an_interval_refuses_to_annualize():
    """Chutar oito horas seria errar em silencio."""
    with pytest.raises(FundingIntervalUnknownError):
        rate("0.0001").annualized_percent


def test_the_textbook_case_annualizes_correctly():
    """0,01% a cada 8h sao 3 liquidacoes por dia."""
    annual = rate("0.0001", interval="8").annualized_percent

    assert annual == Decimal("10.95")


def test_a_four_hour_interval_doubles_the_year():
    """O erro que a derivacao do intervalo existe para evitar."""
    eight = rate("0.0001", interval="8").annualized_percent
    four = rate("0.0001", interval="4").annualized_percent

    assert four == eight * 2


def test_negative_funding_annualizes_negative():
    """Basis invertido e caso real: o INJ estava assim."""
    annual = rate("-0.0001", interval="8").annualized_percent

    assert annual == Decimal("-10.95")


def test_a_float_rate_is_refused():
    with pytest.raises(PrecisionError):
        rate(0.0001)


def test_a_naive_funding_time_is_refused():
    with pytest.raises(DomainValidationError):
        FundingRate(
            venue_id="BINANCE",
            instrument_id="BTCUSDT",
            rate="0.0001",
            funding_time=datetime(2026, 8, 14),
        )


def test_a_non_positive_interval_is_refused():
    with pytest.raises(DomainValidationError):
        rate("0.0001", interval="0")


# --- Derivação do intervalo -----------------------------------


def test_the_interval_comes_from_the_timestamps():
    derived = derive_interval_hours(
        [
            BASE,
            BASE + timedelta(hours=8),
            BASE + timedelta(hours=16),
        ]
    )

    assert derived == Decimal("8.00")


def test_millisecond_jitter_is_absorbed():
    """A Binance devolve fundingTime em ...000003."""
    derived = derive_interval_hours(
        [
            BASE,
            BASE + timedelta(hours=8, milliseconds=3),
            BASE + timedelta(hours=16, milliseconds=1),
        ]
    )

    assert derived == Decimal("8.00")


def test_a_missing_settlement_does_not_shift_the_interval():
    """Mediana, nao media: um buraco dobraria a media."""
    derived = derive_interval_hours(
        [
            BASE,
            BASE + timedelta(hours=8),
            BASE + timedelta(hours=16),
            # Buraco: falta a de 24h.
            BASE + timedelta(hours=32),
            BASE + timedelta(hours=40),
        ]
    )

    assert derived == Decimal("8.00")


def test_a_single_settlement_cannot_derive_an_interval():
    with pytest.raises(FundingIntervalUnknownError):
        derive_interval_hours([BASE])


def test_repeated_timestamps_cannot_derive_an_interval():
    with pytest.raises(FundingIntervalUnknownError):
        derive_interval_hours([BASE, BASE])


def test_a_four_hour_venue_is_detected():
    derived = derive_interval_hours(
        [
            BASE,
            BASE + timedelta(hours=4),
            BASE + timedelta(hours=8),
        ]
    )

    assert derived == Decimal("4.00")


# --- Média versus mediana -------------------------------------


def test_the_mean_is_the_yield_estimator():
    """Funding e aditivo: o total recebido e a soma."""
    data = series(["0.0001", "0.0002", "0.0003"])

    assert data.mean_rate == Decimal("0.0002")


def test_the_median_describes_the_regime():
    data = series(["0.0001", "0.0001", "0.0100"])

    assert data.median_rate == Decimal("0.0001")


def test_a_spike_moves_the_mean_and_not_the_median():
    """E por isso que a media e o estimador de rendimento.

    O pico e exatamente o momento em que a estrategia compensa;
    usar a mediana como estimador o apagaria.
    """
    calm = series(["0.0001", "0.0001", "0.0001"])
    spiked = series(["0.0001", "0.0001", "0.0100"])

    assert spiked.median_rate == calm.median_rate
    assert spiked.mean_rate > calm.mean_rate
    assert (
        spiked.annualized_percent()
        > calm.annualized_percent()
    )
    assert (
        spiked.annualized_percent(use_median=True)
        == calm.annualized_percent(use_median=True)
    )


def test_the_series_annualizes_from_its_own_interval():
    data = series(["0.0001", "0.0001", "0.0001"])

    assert data.interval_hours == Decimal("8.00")
    assert data.annualized_percent() == Decimal("10.95")


def test_the_series_sorts_chronologically():
    """As venues divergem sobre a ordem que devolvem."""
    data = FundingSeries(
        venue_id="OKX",
        instrument_id="BTC-USDT-SWAP",
        rates=(
            rate("0.0003", hours_ago=16),
            rate("0.0001", hours_ago=0),
            rate("0.0002", hours_ago=8),
        ),
    )

    assert [item.rate for item in data.rates] == [
        Decimal("0.0001"),
        Decimal("0.0002"),
        Decimal("0.0003"),
    ]
    assert data.latest.rate == Decimal("0.0003")


def test_an_empty_series_has_no_mean():
    with pytest.raises(DomainValidationError):
        FundingSeries(
            venue_id="BINANCE",
            instrument_id="BTCUSDT",
        ).mean_rate


# --- Tempo para pagar a entrada -------------------------------


def test_the_entry_cost_pays_itself_in_days():
    """31 bps contra ~10,95% ao ano dao ~10 dias."""
    data = series(["0.0001", "0.0001", "0.0001"])

    days = data.days_to_recover("0.0031")

    assert Decimal("10") < days < Decimal("11")


def test_negative_funding_never_recovers():
    """Devolver um numero enorme sugeriria bastar esperar."""
    data = series(["-0.0001", "-0.0001", "-0.0001"])

    assert data.days_to_recover("0.0031") is None


def test_a_negative_cost_is_refused():
    data = series(["0.0001", "0.0001"])

    with pytest.raises(DomainValidationError):
        data.days_to_recover("-0.001")


def test_the_series_serializes_both_estimators():
    payload = series(["0.0001", "0.0001", "0.0100"]).to_dict()

    assert payload["sample_size"] == 3
    assert payload["interval_hours"] == "8.00"
    assert payload["annualized_percent"] != (
        payload["annualized_percent_median"]
    )


def test_a_series_that_cannot_derive_its_interval_says_so():
    payload = FundingSeries(
        venue_id="BINANCE",
        instrument_id="BTCUSDT",
        rates=(rate("0.0001"),),
    ).to_dict()

    assert "interval_error" in payload
    assert "annualized_percent" not in payload


# --- Símbolos por venue ---------------------------------------


def test_each_venue_names_the_perpetual_its_own_way():
    assert binance_perpetual_symbol(PAIR) == "BTCUSDT"
    assert okx_perpetual_symbol(PAIR) == "BTC-USDT-SWAP"
    assert bybit_perpetual_symbol(PAIR) == "BTCUSDT"


def test_every_venue_declares_symbol_request_and_parse():
    for venue_id, spec in FUNDING_VENUES.items():
        assert callable(spec["symbol"]), venue_id
        assert callable(spec["request"]), venue_id
        assert callable(spec["parse"]), venue_id


def test_the_requests_carry_the_symbol_and_honour_the_sample_count():
    """A quantidade pedida precisa chegar à venue — mas nem toda
    venue a expressa como `limit`.

    Até 16/08/2026 este teste exigia literalmente `5` entre os
    parâmetros, o que valia para as três primeiras venues e
    passou a ser falso com a KuCoin, cujo endpoint de funding não
    aceita `limit` e filtra por janela `from`/`to`. O teste foi
    reescrito para cobrar a **intenção** — a amostragem pedida
    chega de alguma forma — em vez do mecanismo de uma venue
    específica, que era o que ele acidentalmente travava.
    """

    for venue_id, spec in FUNDING_VENUES.items():
        simbolo = spec["symbol"](PAIR)
        url, params = spec["request"](simbolo, limit=5)

        assert url.startswith("https://"), venue_id
        assert simbolo in params.values(), venue_id

        if "limit" in params:
            assert params["limit"] == 5, venue_id
            continue

        # Sem `limit`, a venue precisa delimitar por janela.
        assert {"from", "to"} <= set(params), venue_id
        assert params["to"] > params["from"], venue_id


# --- Parsers, com as respostas reais --------------------------


BINANCE_PAYLOAD = [
    {
        "symbol": "BTCUSDT",
        "fundingTime": 1786723200003,
        "fundingRate": "0.00006801",
        "markPrice": "63015.07685507",
        "rateType": "Regular",
    },
    {
        "symbol": "BTCUSDT",
        "fundingTime": 1786752000003,
        "fundingRate": "0.00007886",
        "markPrice": "62980.64271014",
        "rateType": "Regular",
    },
]

OKX_PAYLOAD = {
    "code": "0",
    "msg": "",
    "data": [
        {
            "instId": "BTC-USDT-SWAP",
            "fundingRate": "0.0001",
            "realizedRate": "0.0000885927084285",
            "fundingTime": "1786752000000",
            "method": "current_period",
        },
    ],
}

BYBIT_PAYLOAD = {
    "retCode": 0,
    "retMsg": "OK",
    "result": {
        "category": "linear",
        "list": [
            {
                "symbol": "BTCUSDT",
                "fundingRate": "0.00006855",
                "fundingRateTimestamp": "1786752000000",
            },
        ],
    },
}


def test_binance_history_parses():
    result = parse_binance_funding(
        BINANCE_PAYLOAD,
        instrument_id="BTCUSDT",
    )

    assert len(result.rates) == 2
    assert result.skipped == ()
    assert result.rates[0].venue_id == "BINANCE"
    assert result.rates[0].mark_price is not None


def test_binance_jitter_still_yields_a_clean_interval():
    result = parse_binance_funding(
        BINANCE_PAYLOAD,
        instrument_id="BTCUSDT",
    )

    assert result.as_series().interval_hours == Decimal(
        "8.00"
    )


def test_okx_prefers_the_realized_rate():
    """Os dois campos divergem, e o liquidado e o que rendeu."""
    result = parse_okx_funding(
        OKX_PAYLOAD,
        instrument_id="BTC-USDT-SWAP",
    )

    assert result.rates[0].rate == Decimal(
        "0.0000885927084285"
    )


def test_okx_falls_back_when_the_realized_rate_is_absent():
    payload = {
        "code": "0",
        "data": [
            {
                "instId": "BTC-USDT-SWAP",
                "fundingRate": "0.0001",
                "realizedRate": "",
                "fundingTime": "1786752000000",
            },
        ],
    }

    result = parse_okx_funding(
        payload,
        instrument_id="BTC-USDT-SWAP",
    )

    assert result.rates[0].rate == Decimal("0.0001")


def test_bybit_uses_its_own_timestamp_field():
    result = parse_bybit_funding(
        BYBIT_PAYLOAD,
        instrument_id="BTCUSDT",
    )

    assert len(result.rates) == 1
    assert result.rates[0].funding_time == (
        moment_from_milliseconds("1786752000000")
    )


@pytest.mark.parametrize(
    ("parser", "payload"),
    [
        (parse_binance_funding, {"nao": "e lista"}),
        (parse_okx_funding, ["nao", "e objeto"]),
        (parse_bybit_funding, ["nao", "e objeto"]),
    ],
)
def test_a_wrong_shape_is_refused(parser, payload):
    with pytest.raises(FundingDataError):
        parser(payload, instrument_id="X")


def test_an_okx_error_code_is_refused():
    with pytest.raises(FundingDataError):
        parse_okx_funding(
            {"code": "51001", "msg": "nao existe", "data": []},
            instrument_id="X",
        )


def test_a_bybit_error_code_is_refused():
    with pytest.raises(FundingDataError):
        parse_bybit_funding(
            {"retCode": 10001, "retMsg": "ruim"},
            instrument_id="X",
        )


def test_a_malformed_entry_does_not_kill_the_batch():
    """Sumir em silencio viraria 'a venue nao tem esse par'."""
    payload = [
        {
            "fundingTime": 1786752000000,
            "fundingRate": "0.0001",
        },
        {"fundingTime": 1786780800000},
        {"fundingRate": "0.0002"},
    ]

    result = parse_binance_funding(
        payload,
        instrument_id="BTCUSDT",
    )

    assert len(result.rates) == 1
    assert len(result.skipped) == 2
    assert all(entry.reason for entry in result.skipped)


def test_the_parse_result_summarizes_itself():
    result = parse_binance_funding(
        BINANCE_PAYLOAD,
        instrument_id="BTCUSDT",
    )

    assert result.to_dict() == {
        "venue_id": "BINANCE",
        "instrument_id": "BTCUSDT",
        "accepted": 2,
        "skipped": [],
    }
