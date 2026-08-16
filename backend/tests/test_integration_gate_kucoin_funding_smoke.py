"""Fumaça de integração: Gate.io e KuCoin, funding público.

Fora da suíte padrão, por tocar rede. Somente endpoints públicos:
nenhuma credencial, nenhuma ordem.

    .venv\\Scripts\\python.exe -m pytest -m integration -v

Vale o mesmo espírito da 31A: o teste de intervalo exige 8 h e
**vai falhar** se alguma venue mudar o cronograma. É o ponto —
melhor falhar visível do que anualizar errado em silêncio.
"""

from __future__ import annotations

from decimal import Decimal

import httpx
import pytest

from app.crypto_arbitrage.connectors.http_transport import (
    HttpxRestTransport,
)
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.funding.venues import FUNDING_VENUES


pytestmark = pytest.mark.integration


async def _colhe(venue_id: str, base: str, quote: str):
    spec = FUNDING_VENUES[venue_id]
    simbolo = spec["symbol"](build_pair(base, quote))
    url, params = spec["request"](simbolo, limit=21)

    cliente = httpx.AsyncClient(
        timeout=20.0,
        headers={"User-Agent": "predarb-smoke/1.0"},
    )

    transporte = HttpxRestTransport(
        cliente,
        decimal_numbers=True,
    )

    try:
        payload = await transporte.get_json(url, params=params)
    finally:
        await cliente.aclose()

    return spec["parse"](payload, instrument_id=simbolo)


@pytest.mark.asyncio
@pytest.mark.parametrize("venue", ["GATE", "KUCOIN"])
async def test_venue_parses_without_skipping(venue):
    resultado = await _colhe(venue, "BTC", "USDT")

    assert resultado.rates, f"{venue} devolveu série vazia"
    assert not resultado.skipped, (
        f"{venue} descartou entradas: "
        f"{[s.reason for s in resultado.skipped]}"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("venue", ["GATE", "KUCOIN"])
async def test_venue_interval_is_eight_hours(venue):
    serie = (await _colhe(venue, "BTC", "USDT")).as_series()

    assert serie.interval_hours == Decimal("8.00")


@pytest.mark.asyncio
@pytest.mark.parametrize("venue", ["GATE", "KUCOIN"])
async def test_annualized_is_within_a_sane_band(venue):
    """Guarda contra erro de UNIDADE, não previsão de mercado.

    Funding de BTC fora de −200% a +200% ao ano indicaria que
    interpretamos a escala errado — percentual como fração, ou
    segundo como milissegundo.
    """

    serie = (await _colhe(venue, "BTC", "USDT")).as_series()
    anual = serie.annualized_percent()

    assert Decimal("-200") < anual < Decimal("200"), (
        f"{venue} anualizou em {anual}%, fora da faixa sã"
    )


@pytest.mark.asyncio
async def test_gate_instant_is_not_1970():
    """A Gate.io publica em segundos. Lido como milissegundo, o
    ano vira 1970 e o intervalo sai mil vezes menor."""

    resultado = await _colhe("GATE", "BTC", "USDT")
    momentos = [r.funding_time for r in resultado.rates]

    assert all(m.year >= 2025 for m in momentos)


@pytest.mark.asyncio
async def test_kucoin_symbol_actually_resolves():
    """XBT e sufixo M. Símbolo errado devolve lista vazia, que se
    disfarça de "a venue não lista esse par"."""

    resultado = await _colhe("KUCOIN", "BTC", "USDT")

    assert len(resultado.rates) >= 2
