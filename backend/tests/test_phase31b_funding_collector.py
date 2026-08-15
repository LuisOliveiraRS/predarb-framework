"""Fase 31B — coletor de funding e API.

Repete a forma provada desde a Fase 17, e os testes protegem as
mesmas lições que custaram caro antes: ler não coleta, falha
parcial não derruba o ciclo, venue banida não é reconsultada, e os
endpoints nascem exigindo autenticação.

Duas diferenças em relação ao scanner de books, ambas testadas
aqui porque copiar a regra errada seria fácil:

- o intervalo default é de quinze minutos, não sessenta segundos:
  funding liquida a cada oito horas;
- **uma** venue basta, ao contrário da arbitragem espacial, que
  compara venues e por isso exige duas.

Nada aqui toca rede.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.application import create_app
from app.core.settings import Settings, settings
from app.crypto_arbitrage.domain.errors import (
    CryptoArbitrageError,
    VenueBannedError,
)
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.funding.factory import (
    build_funding_service,
    parse_pairs,
    parse_venues,
    reset_funding_service,
)
from app.crypto_arbitrage.funding.models import (
    FundingRate,
    FundingSeries,
)
from app.crypto_arbitrage.funding.service import (
    FundingMonitorService,
)
from app.crypto_arbitrage.risk.circuit_breaker import (
    VenueCircuitBreaker,
)


BASE = datetime(2026, 8, 15, 0, 0, tzinfo=timezone.utc)
PAIR = build_pair("BTC", "USDT")

SNAPSHOT_PATH = "/crypto/funding/snapshot"
STATUS_PATH = "/crypto/funding/status"


def series(venue_id="BINANCE", values=("0.0001",) * 3):
    return FundingSeries(
        venue_id=venue_id,
        instrument_id="BTCUSDT",
        rates=tuple(
            FundingRate(
                venue_id=venue_id,
                instrument_id="BTCUSDT",
                rate=value,
                funding_time=BASE
                + timedelta(hours=8 * index),
            )
            for index, value in enumerate(values)
        ),
    )


class FakeSource:
    """Fonte que conta chamadas e pode falhar sob demanda."""

    def __init__(
        self,
        venue_id="BINANCE",
        *,
        values=("0.0001",) * 3,
        error=None,
    ):
        self.venue_id = venue_id
        self.values = values
        self.error = error
        self.calls = 0

    def instrument_id_for(self, pair):
        return "BTCUSDT"

    async def fetch_series(self, pair):
        self.calls += 1

        if self.error is not None:
            raise self.error

        return series(self.venue_id, self.values)


def build_service(sources=None, **kwargs):
    kwargs.setdefault("pairs", (PAIR,))
    kwargs.setdefault("enabled", True)

    return FundingMonitorService(
        sources=sources or {"BINANCE": FakeSource()},
        **kwargs,
    )


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = float(start)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += float(seconds)


# --- Ciclo -----------------------------------------------------


def test_a_cycle_collects_every_venue_and_pair():
    sources = {
        "BINANCE": FakeSource("BINANCE"),
        "OKX": FakeSource("OKX"),
    }

    service = build_service(
        sources,
        pairs=(PAIR, build_pair("ETH", "USDT")),
    )

    result = service.run_task()

    assert result["last_series_collected"] == 4
    assert result["last_status"] == "READY"
    assert sources["BINANCE"].calls == 2


def test_a_failing_venue_does_not_kill_the_cycle():
    """'O scanner nao achou nada' e 'a OKX caiu' pedem acoes
    diferentes."""
    sources = {
        "BINANCE": FakeSource("BINANCE"),
        "OKX": FakeSource(
            "OKX",
            error=CryptoArbitrageError("fora do ar"),
        ),
    }

    result = build_service(sources).run_task()

    assert result["last_series_collected"] == 1
    assert result["last_status"] == "READY"
    assert result["failures"] == 0
    assert "OKX:BTC/USDT" in result["last_venue_errors"]


def test_a_cycle_with_nothing_collected_says_no_data():
    sources = {
        "BINANCE": FakeSource(
            error=CryptoArbitrageError("fora"),
        ),
    }

    result = build_service(sources).run_task()

    assert result["last_status"] == "NO_DATA"


def test_a_disabled_service_does_not_collect():
    source = FakeSource()

    result = build_service(
        {"BINANCE": source},
        enabled=False,
    ).run_task()

    assert result["last_status"] == "DISABLED"
    assert result["skipped"] == 1
    assert source.calls == 0


def test_reading_the_snapshot_never_collects():
    """A licao da Fase 17: coleta por acesso liga a carga
    upstream ao trafego do painel."""
    source = FakeSource()
    service = build_service({"BINANCE": source})

    service.run_task()
    assert source.calls == 1

    for _ in range(5):
        service.snapshot()
        service.status()

    assert source.calls == 1


# --- Circuit breaker -------------------------------------------


def test_a_banned_venue_is_not_asked_again():
    clock = FakeClock()
    breaker = VenueCircuitBreaker(
        default_cooldown_seconds=300,
        clock=clock,
    )

    source = FakeSource(
        error=VenueBannedError(
            "HTTP 418",
            retry_after_seconds=600,
        ),
    )

    service = build_service(
        {"BINANCE": source},
        circuit_breaker=breaker,
    )

    service.run_task()
    assert source.calls == 1

    for _ in range(4):
        service.run_task()

    assert source.calls == 1
    assert breaker.seconds_until_close("BINANCE") == 600


def test_the_open_circuit_appears_in_the_error():
    breaker = VenueCircuitBreaker(clock=FakeClock())

    service = build_service(
        {
            "BINANCE": FakeSource(
                error=VenueBannedError("HTTP 418"),
            ),
        },
        circuit_breaker=breaker,
    )

    service.run_task()
    result = service.run_task()

    assert "circuito aberto" in (
        result["last_venue_errors"]["BINANCE:BTC/USDT"]
    )


def test_the_breaker_state_is_visible_in_status():
    service = build_service(
        {
            "BINANCE": FakeSource(
                error=VenueBannedError("HTTP 418"),
            ),
        },
        circuit_breaker=VenueCircuitBreaker(
            clock=FakeClock(),
        ),
    )

    result = service.run_task()

    assert "BINANCE" in (
        result["circuit_breaker"]["blocked_venues"]
    )


# --- Retrato ---------------------------------------------------


def test_the_snapshot_summarizes_each_series():
    service = build_service()
    service.run_task()

    entry = service.snapshot()["entries"][0]

    assert entry["venue_id"] == "BINANCE"
    assert entry["pair"] == "BTC/USDT"
    assert entry["interval_hours"] == "8.00"
    # Comparacao numerica: o intervalo quantizado propaga casas,
    # e "10.9500" e o mesmo numero que "10.95".
    assert Decimal(
        entry["annualized_percent"]
    ) == Decimal("10.95")
    assert entry["days_to_recover"] is not None


def test_a_series_too_short_to_annualize_says_why():
    """Anualizar com intervalo chutado e o erro que a 31A recusa."""
    service = build_service(
        {"BINANCE": FakeSource(values=("0.0001",))},
    )

    service.run_task()
    entry = service.snapshot()["entries"][0]

    assert "interval_error" in entry
    assert "annualized_percent" not in entry


def test_the_ranking_puts_the_best_yield_first():
    sources = {
        "BINANCE": FakeSource(
            "BINANCE",
            values=("0.0001",) * 3,
        ),
        "OKX": FakeSource("OKX", values=("0.0005",) * 3),
    }

    service = build_service(sources)
    service.run_task()

    ranking = service.snapshot()["ranking"]

    assert ranking[0]["venue_id"] == "OKX"
    assert Decimal(
        ranking[0]["annualized_percent"]
    ) > Decimal(ranking[1]["annualized_percent"])


def test_negative_funding_ranks_last_and_recovers_never():
    sources = {
        "BINANCE": FakeSource(
            "BINANCE",
            values=("0.0001",) * 3,
        ),
        "OKX": FakeSource("OKX", values=("-0.0002",) * 3),
    }

    service = build_service(sources)
    service.run_task()

    snapshot = service.snapshot()
    worst = snapshot["ranking"][-1]

    assert worst["venue_id"] == "OKX"
    assert worst["days_to_recover"] is None


def test_entries_keep_a_stable_order():
    """A ordem de chegada da rede nao pode reordenar o painel."""
    sources = {
        "OKX": FakeSource("OKX"),
        "BINANCE": FakeSource("BINANCE"),
    }

    service = build_service(
        sources,
        pairs=(build_pair("ETH", "USDT"), PAIR),
    )
    service.run_task()

    entries = service.snapshot()["entries"]

    assert [
        (item["pair"], item["venue_id"]) for item in entries
    ] == [
        ("BTC/USDT", "BINANCE"),
        ("BTC/USDT", "OKX"),
        ("ETH/USDT", "BINANCE"),
        ("ETH/USDT", "OKX"),
    ]


def test_the_snapshot_warms_up_before_the_first_cycle():
    snapshot = build_service().snapshot()

    assert snapshot["status"] == "WARMING_UP"
    assert snapshot["snapshot_available"] is False


def test_every_payload_declares_the_safety_flags():
    service = build_service()
    service.run_task()

    for payload in (service.snapshot(), service.status()):
        assert payload["read_only"] is True
        assert payload["market_data_only"] is True
        assert payload["execution_authorized"] is False
        assert payload["financial_execution"] is False
        assert payload["order_submission_available"] is False


# --- Configuração ----------------------------------------------


def test_the_default_interval_matches_the_settlement_rhythm():
    """Copiar os 60s do scanner coletaria 480x mais rapido do
    que o dado muda."""
    config = Settings()

    assert config.CRYPTO_FUNDING_INTERVAL_SECONDS == 900
    assert config.CRYPTO_FUNDING_ENABLED is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"CRYPTO_FUNDING_INTERVAL_SECONDS": 59},
        {"CRYPTO_FUNDING_INTERVAL_SECONDS": 86_401},
        {"CRYPTO_FUNDING_HISTORY_SAMPLES": 1},
        {"CRYPTO_FUNDING_HISTORY_SAMPLES": 201},
        {"CRYPTO_FUNDING_REQUEST_TIMEOUT_SECONDS": 0},
        {"CRYPTO_FUNDING_RATE_LIMIT_CAPACITY": 0},
        {"CRYPTO_FUNDING_ROUND_TRIP_COST_RATIO": "0.5"},
        {"CRYPTO_FUNDING_ROUND_TRIP_COST_RATIO": "-0.01"},
        {"CRYPTO_FUNDING_ROUND_TRIP_COST_RATIO": "abc"},
        {
            "CRYPTO_FUNDING_ENABLED": True,
            "CRYPTO_FUNDING_VENUES": "",
        },
        {
            "CRYPTO_FUNDING_ENABLED": True,
            "CRYPTO_FUNDING_PAIRS": "   ",
        },
    ],
)
def test_incoherent_configuration_is_refused(overrides):
    with pytest.raises(ValueError):
        Settings(**overrides)


def test_one_venue_is_enough_unlike_the_spatial_scanner():
    """Funding e observacao por venue, nao comparacao entre elas."""
    config = Settings(
        CRYPTO_FUNDING_ENABLED=True,
        CRYPTO_FUNDING_VENUES="BINANCE",
    )

    assert config.CRYPTO_FUNDING_VENUES == "BINANCE"


def test_pairs_are_parsed_from_the_configured_text():
    pairs = parse_pairs("BTC/USDT, ETH/USDT ,SOL/USDT")

    assert [pair.canonical for pair in pairs] == [
        "BTC/USDT",
        "ETH/USDT",
        "SOL/USDT",
    ]


def test_a_pair_without_a_slash_is_refused():
    with pytest.raises(CryptoArbitrageError):
        parse_pairs("BTCUSDT")


def test_an_unsupported_venue_is_refused():
    with pytest.raises(CryptoArbitrageError):
        build_funding_service(
            Settings(CRYPTO_FUNDING_VENUES="KRAKEN"),
        )


def test_venues_are_normalized():
    assert parse_venues(" binance , okx ") == [
        "BINANCE",
        "OKX",
    ]


def test_the_factory_wires_the_cycle_context():
    """Sem isto o cliente httpx atravessaria event loops."""
    service = build_funding_service(Settings())

    assert service._cycle_context is not None


def test_the_factory_accepts_an_injected_client():
    service = build_funding_service(
        Settings(),
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=[]),
            ),
        ),
    )

    assert service.sources


# --- API -------------------------------------------------------


@pytest.fixture(autouse=True)
def _reset_singleton():
    reset_funding_service()
    yield
    reset_funding_service()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        settings,
        "AUTH_REQUIRED_FOR_DASHBOARD",
        False,
    )

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def enforcing_client(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    monkeypatch.setattr(
        settings,
        "AUTH_REQUIRED_FOR_DASHBOARD",
        True,
    )

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.mark.parametrize(
    "path",
    [SNAPSHOT_PATH, STATUS_PATH],
)
def test_the_endpoints_require_authentication(
    enforcing_client,
    path,
):
    assert enforcing_client.get(path).status_code == 401


@pytest.mark.parametrize(
    "path",
    [SNAPSHOT_PATH, STATUS_PATH],
)
def test_authentication_is_required_even_when_disabled(
    enforcing_client,
    monkeypatch,
    path,
):
    """Nao vazar estado de configuracao para quem nao entrou."""
    monkeypatch.setattr(
        settings,
        "CRYPTO_FUNDING_ENABLED",
        False,
    )

    assert enforcing_client.get(path).status_code == 401


@pytest.mark.parametrize(
    "path",
    [SNAPSHOT_PATH, STATUS_PATH],
)
def test_disabled_answers_200_with_an_explicit_state(
    client,
    monkeypatch,
    path,
):
    """Desligado e configuracao valida, nao erro."""
    monkeypatch.setattr(
        settings,
        "CRYPTO_FUNDING_ENABLED",
        False,
    )

    response = client.get(path)

    assert response.status_code == 200
    assert response.json()["status"] == "DISABLED"
    assert response.json()["read_only"] is True


def test_a_disabled_collector_never_builds_the_service(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "CRYPTO_FUNDING_ENABLED",
        False,
    )

    def explode():
        raise AssertionError(
            "o servico nao deveria ser construido"
        )

    monkeypatch.setattr(
        "app.crypto_arbitrage.funding.factory."
        "get_funding_service",
        explode,
    )

    assert client.get(SNAPSHOT_PATH).status_code == 200


def test_the_responses_are_not_cached(client, monkeypatch):
    monkeypatch.setattr(
        settings,
        "CRYPTO_FUNDING_ENABLED",
        False,
    )

    response = client.get(STATUS_PATH)

    assert response.headers["Cache-Control"] == "no-store"


def test_the_routes_are_registered(client):
    """FastAPI 0.139 embrulha roteadores: varrer app.routes nao
    encontra o caminho mesmo com a rota funcionando."""
    assert client.get(SNAPSHOT_PATH).status_code != 404
    assert client.get(STATUS_PATH).status_code != 404
