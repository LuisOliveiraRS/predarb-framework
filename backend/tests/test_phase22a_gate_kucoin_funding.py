"""Fase 22A — funding público de Gate.io e KuCoin.

As fixtures reproduzem a resposta **real** das duas venues,
capturada em 16/08/2026, e não o que a documentação promete. Foi
assim na 19B e na 31A, e foi o que fez as duas armadilhas desta
fase aparecerem antes do código: a Gate.io publica o instante em
segundos, e a KuCoin publica a taxa como número JSON.
"""

from __future__ import annotations

import json
from decimal import Decimal

import httpx
import pytest

from app.crypto_arbitrage.connectors.http_transport import (
    HttpxRestTransport,
)
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.funding.models import (
    moment_from_milliseconds,
    moment_from_seconds,
)
from app.crypto_arbitrage.funding.venues import (
    FUNDING_VENUES,
    gate_perpetual_symbol,
    kucoin_perpetual_symbol,
    parse_gate_funding,
    parse_kucoin_funding,
)


# Resposta real da Gate.io, 16/08/2026. `t` em SEGUNDOS.
GATE_PAYLOAD = [
    {"r": "0.000015", "t": 1786838401},
    {"r": "0.000076", "t": 1786809601},
    {"r": "0.000027", "t": 1786780801},
    {"r": "0.0001", "t": 1786752001},
    {"r": "0.000043", "t": 1786723201},
]

# Resposta real da KuCoin, 16/08/2026. Taxa como NUMERO JSON.
KUCOIN_TEXT = json.dumps(
    {
        "code": "200000",
        "data": [
            {
                "symbol": "XBTUSDTM",
                "fundingRate": 1.1e-05,
                "timepoint": 1786838400000,
            },
            {
                "symbol": "XBTUSDTM",
                "fundingRate": 6.9e-05,
                "timepoint": 1786809600000,
            },
            {
                "symbol": "XBTUSDTM",
                "fundingRate": 9e-05,
                "timepoint": 1786780800000,
            },
        ],
    }
)


# --- Simbolos --------------------------------------------------


def test_gate_uses_underscore():
    par = build_pair("BTC", "USDT")

    assert gate_perpetual_symbol(par) == "BTC_USDT"


def test_kucoin_renames_bitcoin_to_xbt_and_suffixes_m():
    """Simbolo errado devolve lista vazia, que se disfarca de
    "a venue nao lista esse par"."""

    assert (
        kucoin_perpetual_symbol(build_pair("BTC", "USDT"))
        == "XBTUSDTM"
    )


def test_kucoin_keeps_other_assets_untouched():
    assert (
        kucoin_perpetual_symbol(build_pair("LINK", "USDT"))
        == "LINKUSDTM"
    )


# --- A armadilha da Gate.io: segundos --------------------------


def test_gate_reads_the_instant_as_seconds():
    resultado = parse_gate_funding(
        GATE_PAYLOAD,
        instrument_id="BTC_USDT",
    )

    assert len(resultado.rates) == 5
    assert not resultado.skipped

    momentos = sorted(r.funding_time for r in resultado.rates)

    # 2026, nao 1970.
    assert momentos[0].year == 2026


def test_gate_interval_derives_to_eight_hours():
    """Com segundos lidos como milissegundos o intervalo sairia
    em 0,01h, e o anualizado inflaria por 876.000."""

    serie = parse_gate_funding(
        GATE_PAYLOAD,
        instrument_id="BTC_USDT",
    ).as_series()

    assert serie.interval_hours == Decimal("8.00")


def test_moment_from_seconds_and_milliseconds_agree():
    assert moment_from_seconds(1786838400) == (
        moment_from_milliseconds(1786838400000)
    )


# --- A armadilha da KuCoin: float ------------------------------


def test_kucoin_rate_as_float_is_refused_not_converted():
    """A conversao silenciosa cumpriria a letra e violaria o
    espirito, como a Fase 18 registrou em `to_decimal`."""

    cru = json.loads(KUCOIN_TEXT)  # decodificador PADRAO

    assert isinstance(cru["data"][0]["fundingRate"], float)

    resultado = parse_kucoin_funding(cru, instrument_id="XBTUSDTM")

    assert not resultado.rates
    assert len(resultado.skipped) == 3
    assert "float" in resultado.skipped[0].reason


def test_kucoin_rate_parses_when_decoded_as_decimal():
    decodificado = json.loads(
        KUCOIN_TEXT,
        parse_float=Decimal,
    )

    resultado = parse_kucoin_funding(
        decodificado,
        instrument_id="XBTUSDTM",
    )

    assert len(resultado.rates) == 3
    assert not resultado.skipped
    assert resultado.rates[0].rate == Decimal("0.000011")


@pytest.mark.asyncio
async def test_transport_decimal_mode_keeps_float_from_existing():
    """A correcao de verdade e no transporte: o float nao pode
    chegar a existir."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text=KUCOIN_TEXT,
            headers={"content-type": "application/json"},
        )

    cliente = httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )

    transporte = HttpxRestTransport(
        cliente,
        decimal_numbers=True,
    )

    payload = await transporte.get_json(
        "https://api-futures.kucoin.com/api/v1/contract/"
        "funding-rates",
    )

    await cliente.aclose()

    taxa = payload["data"][0]["fundingRate"]

    assert isinstance(taxa, Decimal)
    assert not isinstance(taxa, float)


@pytest.mark.asyncio
async def test_transport_default_mode_is_unchanged():
    """Opt-in: o scanner de books em producao nao muda."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text=KUCOIN_TEXT,
            headers={"content-type": "application/json"},
        )

    cliente = httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )

    transporte = HttpxRestTransport(cliente)

    payload = await transporte.get_json(
        "https://exemplo.invalido/qualquer",
    )

    await cliente.aclose()

    assert isinstance(
        payload["data"][0]["fundingRate"],
        float,
    )


# --- Registro --------------------------------------------------


def test_both_venues_are_registered():
    assert "GATE" in FUNDING_VENUES
    assert "KUCOIN" in FUNDING_VENUES

    for venue in ("GATE", "KUCOIN"):
        spec = FUNDING_VENUES[venue]

        assert callable(spec["symbol"])
        assert callable(spec["request"])
        assert callable(spec["parse"])


def test_gate_request_is_public_and_has_no_credential():
    url, params = FUNDING_VENUES["GATE"]["request"](
        "BTC_USDT",
        limit=21,
    )

    assert url.startswith("https://")
    assert params["contract"] == "BTC_USDT"
    assert not any(
        chave in params
        for chave in ("key", "sign", "signature", "apiKey")
    )


def test_kucoin_request_uses_a_time_window_not_a_limit():
    """A KuCoin nao aceita `limit` nesse endpoint."""

    url, params = FUNDING_VENUES["KUCOIN"]["request"](
        "XBTUSDTM",
        limit=21,
    )

    assert url.startswith("https://")
    assert "limit" not in params
    assert params["to"] > params["from"]
    assert not any(
        chave in params
        for chave in ("key", "sign", "signature", "apiKey")
    )


def test_kucoin_rejects_an_error_code():
    with pytest.raises(Exception) as erro:
        parse_kucoin_funding(
            {"code": "400100", "msg": "parametro invalido"},
            instrument_id="XBTUSDTM",
        )

    assert "KuCoin" in str(erro.value)


def test_gate_rejects_a_non_list_payload():
    with pytest.raises(Exception):
        parse_gate_funding(
            {"nao": "e lista"},
            instrument_id="BTC_USDT",
        )
