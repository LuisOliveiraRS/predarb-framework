"""Espera no limitador local em vez de recusa.

Descoberto em 15/08/2026, no pré-voo de ligar o monitor de
funding em produção: doze requisições disparadas em paralelo
contra um balde de capacidade dez perdiam **duas séries todo
ciclo**, de forma determinística. O scanner de books nunca expôs
isso porque faz três requisições.

O erro não era o limitador — era a reação a ele. Recusar a
**própria** requisição por causa do **próprio** limitador
preventivo não protege a venue de nada: só abre buraco no dado. A
seção 19C1 justifica o limitador dizendo que esperar localmente é
mais barato que ser bloqueado pela venue, e recusar não é
esperar.

A espera é limitada de propósito. Sem teto, uma configuração
absurda travaria o ciclo inteiro em silêncio.
"""

import asyncio
from decimal import Decimal

import httpx
import pytest

from app.crypto_arbitrage.connectors.http_transport import (
    HttpxRestTransport,
)
from app.crypto_arbitrage.domain.errors import (
    RateLimitExceededError,
    TransportError,
)
from app.crypto_arbitrage.market_data.rate_limiter import (
    TokenBucketRateLimiter,
)


def ok_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True})


def mock_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.MockTransport(ok_handler),
    )


class FakeClock:
    """Relógio controlado, em segundos."""

    def __init__(self, start="0"):
        self.now = Decimal(start)

    def __call__(self) -> Decimal:
        return self.now

    def advance(self, seconds):
        self.now += Decimal(str(seconds))


def limiter(clock, *, capacity="2", refill="5"):
    return TokenBucketRateLimiter(
        capacity=capacity,
        refill_per_second=refill,
        clock=clock,
        label="teste",
    )


def transport(clock, **kwargs):
    return HttpxRestTransport(
        mock_client(),
        rate_limiter=limiter(clock),
        **kwargs,
    )


# --- Comportamento default: recusa ----------------------------


@pytest.mark.asyncio
async def test_by_default_the_limiter_still_refuses():
    """O scanner de books depende disto: nada mudou para ele."""
    clock = FakeClock()
    rest = transport(clock)

    for _ in range(2):
        await rest.get_json("https://venue.test/a")

    with pytest.raises(RateLimitExceededError):
        await rest.get_json("https://venue.test/a")


# --- Modo de espera --------------------------------------------


@pytest.mark.asyncio
async def test_waiting_mode_lets_the_request_through(
    monkeypatch,
):
    """O balde repoe e a requisicao passa, em vez de sumir."""
    clock = FakeClock()
    rest = transport(clock, wait_for_rate_limit=True)

    # asyncio.sleep avanca o relogio do balde, sem esperar de
    # verdade: limitador testado por espera real nao e testado.
    async def fake_sleep(seconds):
        clock.advance(seconds)

    monkeypatch.setattr(
        "app.crypto_arbitrage.connectors.http_transport."
        "asyncio.sleep",
        fake_sleep,
    )

    for _ in range(2):
        await rest.get_json("https://venue.test/a")

    payload = await rest.get_json("https://venue.test/a")

    assert payload == {"ok": True}


@pytest.mark.asyncio
async def test_the_wait_is_bounded(monkeypatch):
    """Sem teto, configuracao absurda travaria o ciclo."""
    clock = FakeClock()

    rest = HttpxRestTransport(
        mock_client(),
        rate_limiter=limiter(clock, capacity="1"),
        wait_for_rate_limit=True,
        maximum_wait_seconds=0.5,
    )

    slept = []

    async def fake_sleep(seconds):
        # Relogio parado: o balde nunca repoe.
        slept.append(seconds)

    monkeypatch.setattr(
        "app.crypto_arbitrage.connectors.http_transport."
        "asyncio.sleep",
        fake_sleep,
    )

    await rest.get_json("https://venue.test/a")

    with pytest.raises(RateLimitExceededError) as raised:
        await rest.get_json("https://venue.test/a")

    assert "espera" in str(raised.value)
    assert sum(slept) <= 0.5 + 1e-9


@pytest.mark.asyncio
async def test_a_non_positive_wait_ceiling_is_refused():
    with pytest.raises(TransportError):
        HttpxRestTransport(
            mock_client(),
            maximum_wait_seconds=0,
        )


@pytest.mark.asyncio
async def test_concurrent_requests_all_get_through(
    monkeypatch,
):
    """Reproduz a forma exata do defeito.

    Doze corrotinas em paralelo contra um balde de dez: antes,
    duas morriam. Agora todas passam.
    """
    clock = FakeClock()

    rest = HttpxRestTransport(
        mock_client(),
        rate_limiter=limiter(
            clock,
            capacity="10",
            refill="5",
        ),
        wait_for_rate_limit=True,
    )

    async def fake_sleep(seconds):
        clock.advance(seconds)

    monkeypatch.setattr(
        "app.crypto_arbitrage.connectors.http_transport."
        "asyncio.sleep",
        fake_sleep,
    )

    results = await asyncio.gather(
        *(
            rest.get_json("https://venue.test/a")
            for _ in range(12)
        )
    )

    assert len(results) == 12
    assert all(item == {"ok": True} for item in results)


@pytest.mark.asyncio
async def test_waiting_does_not_swallow_a_venue_ban(
    monkeypatch,
):
    """Espera local nao pode mascarar recusa da venue."""

    def banned(request: httpx.Request) -> httpx.Response:
        return httpx.Response(418, json={})

    clock = FakeClock()

    rest = HttpxRestTransport(
        httpx.AsyncClient(
            transport=httpx.MockTransport(banned),
        ),
        rate_limiter=limiter(clock, capacity="10"),
        wait_for_rate_limit=True,
    )

    from app.crypto_arbitrage.domain.errors import (
        VenueBannedError,
    )

    with pytest.raises(VenueBannedError):
        await rest.get_json("https://venue.test/a")


# --- A fábrica do funding liga a espera ------------------------


def test_the_funding_factory_enables_waiting():
    """Sem isto o defeito volta na proxima mudanca de pares."""
    from app.core.settings import Settings
    from app.crypto_arbitrage.funding.factory import (
        build_funding_service,
    )

    service = build_funding_service(Settings())
    source = next(iter(service.sources.values()))

    assert source._transport._wait_for_rate_limit is True


def test_the_scanner_factory_keeps_refusing():
    """A mudanca e opt-in: o scanner segue como estava."""
    from app.crypto_arbitrage.services.factory import (
        build_scanner_service,
    )

    service = build_scanner_service()
    source = next(iter(service.sources.values()))

    assert source.transport._wait_for_rate_limit is False
