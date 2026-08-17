"""A janela de amostras precisa ser igual entre venues.

Defeito encontrado em 16/08/2026, logo depois de a Fase 22A ir
para produção: a KuCoin chegava com 27 liquidações onde as demais
traziam 21, porque seu endpoint filtra por `from`/`to` e a folga
da janela virava dado real.

O painel exibia, com isso, uma divergência entre venues que não
existia — o INJ/USDT aparecia em +0,79% na KuCoin contra valores
fortemente negativos nas outras, e caía para −1,06% quando medido
sobre a mesma janela.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.funding.source import FundingSource


PAIR = build_pair("INJ", "USDT")

BASE = datetime(2026, 8, 8, tzinfo=timezone.utc)


def _payload(n: int) -> list[dict]:
    """`n` liquidações de 8 em 8 horas.

    As seis primeiras são positivas e maiores; as demais,
    negativas e pequenas. É a forma do INJ no dia do defeito, e
    a que faz a média das 27 dar positivo enquanto a das 21 mais
    recentes dá negativo.
    """

    entradas = []

    for i in range(n):
        positiva = i < 6
        entradas.append(
            {
                "fundingRate": (
                    Decimal("0.0001")
                    if positiva
                    else Decimal("-0.00001")
                ),
                "timepoint": int(
                    (
                        BASE + timedelta(hours=8 * i)
                    ).timestamp()
                    * 1000
                ),
            }
        )

    return entradas


class _FakeTransport:
    def __init__(self, entradas):
        self._entradas = entradas
        self.chamadas = 0

    async def get_json(self, url, params=None):
        self.chamadas += 1

        return {"code": "200000", "data": self._entradas}


def _source(entradas, samples=21):
    from app.crypto_arbitrage.funding.venues import (
        FUNDING_VENUES,
    )

    return FundingSource(
        "KUCOIN",
        FUNDING_VENUES["KUCOIN"],
        _FakeTransport(entradas),
        samples=samples,
    )


@pytest.mark.asyncio
async def test_series_is_truncated_to_the_requested_samples():
    serie = await _source(_payload(27)).fetch_series(PAIR)

    assert len(serie.rates) == 21


@pytest.mark.asyncio
async def test_truncation_keeps_the_most_recent_not_the_oldest():
    """Cortar pelo lado errado seria pior que não cortar: a
    média passaria a descrever o passado distante."""

    serie = await _source(_payload(27)).fetch_series(PAIR)

    momentos = [r.funding_time for r in serie.rates]

    assert momentos == sorted(momentos)
    # As seis mais antigas, positivas, ficaram de fora.
    assert all(r.rate < 0 for r in serie.rates)


@pytest.mark.asyncio
async def test_the_extra_window_was_flipping_the_sign():
    """Reproduz o defeito: 27 amostras davam positivo, 21 dão
    negativo, com exatamente os mesmos dados."""

    completa = await _source(
        _payload(27),
        samples=27,
    ).fetch_series(PAIR)

    truncada = await _source(_payload(27)).fetch_series(PAIR)

    assert completa.mean_rate > 0
    assert truncada.mean_rate < 0


@pytest.mark.asyncio
async def test_a_shorter_series_is_left_alone():
    """Venue que devolve menos que o pedido não é preenchida."""

    serie = await _source(_payload(9)).fetch_series(PAIR)

    assert len(serie.rates) == 9
