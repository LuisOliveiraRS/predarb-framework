"""Fumaça de funding contra Binance, OKX e Bybit reais.

Marcado `integration`: fora da suíte padrão, que a seção 28 exige
que não dependa de internet.

```powershell
.venv\\Scripts\\python.exe -m pytest -m integration -v
```

Existe pela lição da Fase 19B: fixture escrita a partir de
documentação diverge do mundo, e o custo de descobrir isso cresce
a cada camada empilhada em cima. Os fixtures da 31A foram
extraídos de respostas reais, mas nada impede a venue de mudar o
formato amanhã — este teste é a guarda contínua.

Somente endpoints públicos. Nenhuma credencial, nenhuma ordem.
"""

import json
from decimal import Decimal

import httpx
import pytest

from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.funding.venues import FUNDING_VENUES


PAIR = build_pair("BTC", "USDT")

pytestmark = pytest.mark.integration


def decode(response: httpx.Response):
    """Decodifica como a produção decodifica.

    `response.json()` usa o decodificador padrão, que entrega
    `float` — e a KuCoin publica a taxa como número JSON, então
    o parser recusaria tudo e a série viria vazia. A fábrica de
    funding liga `decimal_numbers=True` no transporte desde
    16/08/2026, e este teste precisa espelhar isso, sob pena de
    exercitar uma configuração que ninguém roda.
    """

    return json.loads(response.text, parse_float=Decimal)


@pytest.fixture(scope="module")
def client():
    with httpx.Client(
        timeout=20.0,
        headers={"User-Agent": "predarb-scanner/1.0"},
    ) as http_client:
        yield http_client


@pytest.mark.parametrize("venue_id", sorted(FUNDING_VENUES))
def test_funding_history_parses_from_the_real_venue(
    client,
    venue_id,
):
    spec = FUNDING_VENUES[venue_id]
    symbol = spec["symbol"](PAIR)
    url, params = spec["request"](symbol, limit=10)

    response = client.get(url, params=params)

    assert response.status_code == 200, (
        f"{venue_id} devolveu {response.status_code}"
    )

    result = spec["parse"](
        decode(response),
        instrument_id=symbol,
    )

    assert result.rates, f"{venue_id} sem taxas"
    assert not result.skipped, (
        f"{venue_id} descartou entradas: {result.skipped}"
    )


@pytest.mark.parametrize("venue_id", sorted(FUNDING_VENUES))
def test_the_interval_is_derivable_from_the_real_venue(
    client,
    venue_id,
):
    """O numero que a anualizacao inteira depende."""
    spec = FUNDING_VENUES[venue_id]
    symbol = spec["symbol"](PAIR)
    url, params = spec["request"](symbol, limit=10)

    series = spec["parse"](
        decode(client.get(url, params=params)),
        instrument_id=symbol,
    ).as_series()

    interval = series.interval_hours

    # BTC paga a cada 8h nas tres venues hoje. Se isto falhar, a
    # venue mudou o intervalo — e e exatamente o que a derivacao
    # existe para pegar, em vez de anualizar errado em silencio.
    assert interval == Decimal("8.00"), (
        f"{venue_id} passou a liquidar a cada {interval}h"
    )


@pytest.mark.parametrize("venue_id", sorted(FUNDING_VENUES))
def test_the_annualized_rate_is_within_sane_bounds(
    client,
    venue_id,
):
    """Guarda contra erro de unidade, nao previsao de mercado.

    Funding de BTC fora de -200% a +200% ao ano indicaria que
    interpretamos a escala errado — por exemplo, tratando
    percentual como fracao.
    """
    spec = FUNDING_VENUES[venue_id]
    symbol = spec["symbol"](PAIR)
    url, params = spec["request"](symbol, limit=10)

    series = spec["parse"](
        decode(client.get(url, params=params)),
        instrument_id=symbol,
    ).as_series()

    annual = series.annualized_percent()

    assert Decimal("-200") < annual < Decimal("200"), (
        f"{venue_id}: {annual}% ao ano"
    )
