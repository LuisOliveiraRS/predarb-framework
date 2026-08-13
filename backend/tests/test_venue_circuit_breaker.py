"""Circuit breaker por venue, e o recuo diante de banimento.

Origem concreta: em 13/08/2026, com o scanner cripto recém-ligado
em produção, a Binance passou a responder `HTTP 418` — banimento
de IP. O scanner fazia uma requisição por minuto, cerca de 0,03%
da cota, então não foi ele que causou: o IP de saída do Render
Free é compartilhado e o banimento veio de terceiros.

O defeito não era o banimento, era o comportamento diante dele. O
código tratava `418` como falha genérica e seguia batendo a cada
60 s. A documentação da Binance registra que banimentos escalam
de 2 minutos a 3 dias e que a escalada pune quem não recua.
"""

import httpx
import pytest

from app.core.settings import Settings
from app.crypto_arbitrage.connectors.http_transport import (
    BAN_STATUS_CODES,
    HttpxRestTransport,
    parse_retry_after,
)
from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
    RateLimitExceededError,
    TransportError,
    VenueBannedError,
)
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.risk.circuit_breaker import (
    VenueCircuitBreaker,
)
from app.crypto_arbitrage.services.scanner_service import (
    CryptoScannerService,
)


class FakeClock:
    def __init__(self, start: float = 1000.0):
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += float(seconds)


def make_breaker(clock=None, **kwargs):
    return VenueCircuitBreaker(
        clock=clock or FakeClock(),
        **kwargs,
    )


# --- O breaker isolado ----------------------------------------


def test_a_ban_opens_the_circuit():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    assert not breaker.is_open("BINANCE")

    breaker.record_ban("BINANCE", reason="HTTP 418")

    assert breaker.is_open("BINANCE")
    assert breaker.seconds_until_close("BINANCE") == 300


def test_the_circuit_closes_when_the_cooldown_expires():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=120)

    breaker.record_ban("BINANCE")

    clock.advance(119)
    assert breaker.is_open("BINANCE")

    clock.advance(2)
    assert not breaker.is_open("BINANCE")
    assert breaker.seconds_until_close("BINANCE") == 0


def test_retry_after_wins_over_the_default():
    """A venue sabe quanto falta; nos nao."""
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    breaker.record_ban("BINANCE", retry_after_seconds=42)

    assert breaker.seconds_until_close("BINANCE") == 42


def test_retry_after_is_capped_by_the_maximum():
    """Cabecalho absurdo nao tira a venue do ar para sempre."""
    clock = FakeClock()
    breaker = make_breaker(
        clock,
        default_cooldown_seconds=300,
        maximum_cooldown_seconds=3_600,
    )

    breaker.record_ban(
        "BINANCE",
        retry_after_seconds=999_999,
    )

    assert breaker.seconds_until_close("BINANCE") == 3_600


def test_a_second_ban_never_shortens_an_active_block():
    """Dois 418 seguidos nao podem virar espera menor."""
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    breaker.record_ban("BINANCE", retry_after_seconds=600)
    breaker.record_ban("BINANCE", retry_after_seconds=10)

    assert breaker.seconds_until_close("BINANCE") == 600


def test_a_longer_ban_does_extend_an_active_block():
    clock = FakeClock()
    breaker = make_breaker(clock)

    breaker.record_ban("BINANCE", retry_after_seconds=60)
    breaker.record_ban("BINANCE", retry_after_seconds=900)

    assert breaker.seconds_until_close("BINANCE") == 900


def test_success_closes_the_circuit():
    breaker = make_breaker()

    breaker.record_ban("BINANCE")
    assert breaker.is_open("BINANCE")

    breaker.record_success("BINANCE")
    assert not breaker.is_open("BINANCE")


def test_a_block_on_one_venue_does_not_touch_the_others():
    breaker = make_breaker()

    breaker.record_ban("BINANCE")

    assert breaker.is_open("BINANCE")
    assert not breaker.is_open("OKX")
    assert not breaker.is_open("BYBIT")
    assert breaker.open_venues() == ["BINANCE"]


def test_venue_ids_are_normalized():
    breaker = make_breaker()

    breaker.record_ban(" binance ")

    assert breaker.is_open("BINANCE")
    assert breaker.is_open("binance")


def test_an_empty_venue_id_is_refused():
    breaker = make_breaker()

    with pytest.raises(DomainValidationError):
        breaker.record_ban("   ")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"default_cooldown_seconds": 0},
        {"default_cooldown_seconds": -1},
        {
            "default_cooldown_seconds": 600,
            "maximum_cooldown_seconds": 300,
        },
    ],
)
def test_invalid_cooldowns_are_refused(kwargs):
    with pytest.raises(DomainValidationError):
        VenueCircuitBreaker(**kwargs)


def test_an_expired_block_is_dropped_from_memory():
    """Processo de vida longa nao pode acumular bloqueios."""
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=60)

    breaker.record_ban("BINANCE")
    clock.advance(61)

    assert not breaker.is_open("BINANCE")
    assert breaker._blocks == {}


def test_status_reports_what_is_blocked_and_for_how_long():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    breaker.record_ban(
        "BINANCE",
        retry_after_seconds=120,
        reason="HTTP 418 em /api/v3/depth",
    )

    status = breaker.status()
    entry = status["blocked_venues"]["BINANCE"]

    assert entry["seconds_remaining"] == 120
    assert entry["retry_after_seconds"] == 120
    assert "418" in entry["reason"]
    assert status["default_cooldown_seconds"] == 300


# --- O transporte reconhece o banimento -----------------------


def transport_answering(status_code, headers=None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code,
            headers=headers or {},
            json={"code": -1003},
        )

    return HttpxRestTransport(
        httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", sorted(BAN_STATUS_CODES))
async def test_ban_codes_raise_their_own_error(status_code):
    transport = transport_answering(status_code)

    with pytest.raises(VenueBannedError) as raised:
        await transport.get_json("https://venue.test/depth")

    assert str(status_code) in str(raised.value)


@pytest.mark.asyncio
async def test_retry_after_is_read_from_the_response():
    transport = transport_answering(
        418,
        headers={"Retry-After": "137"},
    )

    with pytest.raises(VenueBannedError) as raised:
        await transport.get_json("https://venue.test/depth")

    assert raised.value.retry_after_seconds == 137


@pytest.mark.asyncio
async def test_a_ban_without_retry_after_says_so():
    transport = transport_answering(418)

    with pytest.raises(VenueBannedError) as raised:
        await transport.get_json("https://venue.test/depth")

    assert raised.value.retry_after_seconds is None
    assert "Sem Retry-After" in str(raised.value)


@pytest.mark.asyncio
async def test_rate_limit_is_not_a_ban():
    """429 e aviso; 418 e punicao. Nao podem colapsar."""
    transport = transport_answering(429)

    with pytest.raises(RateLimitExceededError):
        await transport.get_json("https://venue.test/depth")


@pytest.mark.asyncio
async def test_other_failures_remain_transport_errors():
    transport = transport_answering(500)

    with pytest.raises(TransportError):
        await transport.get_json("https://venue.test/depth")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("120", 120),
        ("  120  ", 120),
        (None, None),
        ("", None),
        ("0", None),
        ("-5", None),
        ("nao-numerico", None),
        ("Wed, 21 Oct 2026 07:28:00 GMT", None),
    ],
)
def test_parse_retry_after(raw, expected):
    assert parse_retry_after(raw) == expected


# --- O ciclo recua de verdade ---------------------------------


class StubScanner:
    def scan(self, **kwargs):
        return type(
            "Report",
            (),
            {"opportunities": [], "rejected": []},
        )()

    def status(self):
        return {"stub": True}


class CountingSource:
    """Fonte que conta chamadas e pode banir sob demanda."""

    def __init__(self, *, ban=False, retry_after=None):
        self.calls = 0
        self.ban = ban
        self.retry_after = retry_after

    async def fetch_snapshot(self, pair, **kwargs):
        self.calls += 1

        if self.ban:
            raise VenueBannedError(
                "A venue baniu este IP (HTTP 418).",
                retry_after_seconds=self.retry_after,
            )

        return object()


def build_service(sources, breaker):
    return CryptoScannerService(
        scanner=StubScanner(),
        sources=sources,
        pair=build_pair("BTC", "USDT"),
        quantity="0.01",
        enabled=True,
        circuit_breaker=breaker,
    )


def test_a_banned_venue_is_not_called_again_next_cycle():
    """O ponto do defeito: parar de bater."""
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    banned = CountingSource(ban=True)
    healthy = CountingSource()

    service = build_service(
        {"BINANCE": banned, "OKX": healthy},
        breaker,
    )

    service.run_task()
    assert banned.calls == 1

    for _ in range(5):
        service.run_task()

    # A venue banida foi consultada uma unica vez.
    assert banned.calls == 1

    # E as demais seguiram normalmente.
    assert healthy.calls == 6


def test_the_error_says_the_circuit_is_open():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    service = build_service(
        {"BINANCE": CountingSource(ban=True)},
        breaker,
    )

    service.run_task()
    result = service.run_task()

    message = result["last_venue_errors"]["BINANCE"]

    assert "circuito aberto" in message
    assert "Faltam" in message


def test_the_venue_is_retried_once_the_cooldown_expires():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    source = CountingSource(ban=True)
    service = build_service({"BINANCE": source}, breaker)

    service.run_task()
    assert source.calls == 1

    clock.advance(301)

    # Curada antes da nova tentativa.
    source.ban = False
    service.run_task()

    assert source.calls == 2
    assert not breaker.is_open("BINANCE")


def test_the_retry_after_of_the_venue_drives_the_cooldown():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    source = CountingSource(ban=True, retry_after=60)
    service = build_service({"BINANCE": source}, breaker)

    service.run_task()

    assert breaker.seconds_until_close("BINANCE") == 60

    clock.advance(61)
    source.ban = False
    service.run_task()

    assert source.calls == 2


def test_a_successful_cycle_keeps_the_circuit_closed():
    breaker = make_breaker()
    source = CountingSource()

    service = build_service({"OKX": source}, breaker)

    service.run_task()

    assert not breaker.is_open("OKX")
    assert breaker.open_venues() == []


def test_status_exposes_the_breaker_to_the_panel():
    clock = FakeClock()
    breaker = make_breaker(clock, default_cooldown_seconds=300)

    service = build_service(
        {"BINANCE": CountingSource(ban=True)},
        breaker,
    )

    result = service.run_task()

    blocked = result["circuit_breaker"]["blocked_venues"]

    assert "BINANCE" in blocked
    assert blocked["BINANCE"]["seconds_remaining"] == 300


def test_a_service_built_without_a_breaker_still_has_one():
    """Fail-closed: nao existe caminho sem breaker."""
    service = CryptoScannerService(
        scanner=StubScanner(),
        sources={},
        pair=build_pair("BTC", "USDT"),
        quantity="0.01",
    )

    assert service.circuit_breaker is not None


# --- Configuração ---------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"CRYPTO_SCANNER_BAN_COOLDOWN_SECONDS": 29},
        {"CRYPTO_SCANNER_BAN_COOLDOWN_SECONDS": 86_401},
        {
            "CRYPTO_SCANNER_BAN_COOLDOWN_SECONDS": 600,
            "CRYPTO_SCANNER_BAN_MAX_COOLDOWN_SECONDS": 300,
        },
        {"CRYPTO_SCANNER_BAN_MAX_COOLDOWN_SECONDS": 259_201},
    ],
)
def test_settings_refuse_incoherent_cooldowns(overrides):
    with pytest.raises(ValueError):
        Settings(**overrides)


def test_settings_defaults_are_sane():
    config = Settings()

    assert config.CRYPTO_SCANNER_BAN_COOLDOWN_SECONDS == 300
    assert (
        config.CRYPTO_SCANNER_BAN_MAX_COOLDOWN_SECONDS
        == 86_400
    )
