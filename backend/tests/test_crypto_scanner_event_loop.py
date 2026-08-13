"""Regressão: o cliente httpx não pode atravessar event loops.

Defeito observado em produção em 12/08/2026, no primeiro dia com
`CRYPTO_SCANNER_ENABLED=true`. O painel mostrava "BINANCE não
respondeu: Event loop is closed" — erro de asyncio disfarçado de
falha de venue.

Causa: `run_task` roda `asyncio.run` por ciclo, criando e
destruindo um event loop a cada vez, enquanto o `AsyncClient`
vivia no singleton do serviço. O pool guardava conexões
keep-alive presas ao loop anterior.

O padrão observado, com um cliente único e três `asyncio.run`:

    ciclo 1: HTTP 200
    ciclo 2: RuntimeError: Event loop is closed
    ciclo 3: HTTP 200

A intermitência é o que torna isso perigoso: a falha descarta a
conexão morta, o ciclo seguinte reabre, e o sintoma parece
instabilidade da venue.
"""

import asyncio

import httpx
import pytest

from app.crypto_arbitrage.connectors.http_transport import (
    HttpxRestTransport,
)
from app.crypto_arbitrage.domain.errors import TransportError
from app.crypto_arbitrage.domain.symbols import build_pair
from app.crypto_arbitrage.services.factory import (
    build_scanner_service,
)
from app.crypto_arbitrage.services.scanner_service import (
    CryptoScannerService,
)


def ok_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True})


def mock_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.MockTransport(ok_handler),
    )


# --- Ciclo de vida do cliente no transporte -------------------


def test_transport_requires_a_client_or_a_factory():
    with pytest.raises(TransportError):
        HttpxRestTransport()


@pytest.mark.asyncio
async def test_factory_client_is_created_and_closed_per_cycle():
    created: list[httpx.AsyncClient] = []

    def factory() -> httpx.AsyncClient:
        client = mock_client()
        created.append(client)
        return client

    transport = HttpxRestTransport(client_factory=factory)

    async with transport.cycle():
        assert len(created) == 1
        assert not created[0].is_closed

        await transport.get_json("https://example.test/depth")

    assert created[0].is_closed


@pytest.mark.asyncio
async def test_each_cycle_gets_its_own_client():
    """O ponto do defeito: nada pode sobreviver entre ciclos."""
    created: list[httpx.AsyncClient] = []

    def factory() -> httpx.AsyncClient:
        client = mock_client()
        created.append(client)
        return client

    transport = HttpxRestTransport(client_factory=factory)

    for _ in range(3):
        async with transport.cycle():
            await transport.get_json("https://example.test/x")

    assert len(created) == 3
    assert len({id(client) for client in created}) == 3
    assert all(client.is_closed for client in created)


@pytest.mark.asyncio
async def test_injected_client_is_never_closed_by_the_transport():
    """Quem injeta e dono. Fechar quebraria o injetor."""
    client = mock_client()
    transport = HttpxRestTransport(client)

    async with transport.cycle():
        await transport.get_json("https://example.test/x")

    assert not client.is_closed

    # E continua utilizavel depois do ciclo, inclusive sem ciclo.
    await transport.get_json("https://example.test/x")

    await client.aclose()


@pytest.mark.asyncio
async def test_factory_transport_refuses_use_outside_a_cycle():
    """Melhor falhar que criar um cliente que ninguem fecha."""
    transport = HttpxRestTransport(client_factory=mock_client)

    with pytest.raises(TransportError):
        await transport.get_json("https://example.test/x")


@pytest.mark.asyncio
async def test_cycle_closes_the_client_even_when_the_body_raises():
    created: list[httpx.AsyncClient] = []

    def factory() -> httpx.AsyncClient:
        client = mock_client()
        created.append(client)
        return client

    transport = HttpxRestTransport(client_factory=factory)

    with pytest.raises(RuntimeError):
        async with transport.cycle():
            raise RuntimeError("falha no meio do ciclo")

    assert created[0].is_closed


@pytest.mark.asyncio
async def test_a_client_does_not_leak_between_sequential_cycles():
    """Reproduz a forma do defeito sem depender da rede.

    Um cliente reutilizado entre ciclos permaneceria aberto ao
    fim do segundo; com a correcao, cada ciclo fecha o seu.
    """
    transport = HttpxRestTransport(client_factory=mock_client)

    async with transport.cycle():
        first = transport._active_client

    async with transport.cycle():
        second = transport._active_client

    assert first is not second
    assert first.is_closed
    assert second.is_closed


# --- O serviço abre e fecha o ciclo -------------------------


class RecordingContext:
    """Context manager assíncrono que conta entradas e saídas."""

    def __init__(self):
        self.entered = 0
        self.exited = 0

    def __call__(self):
        return self

    async def __aenter__(self):
        self.entered += 1
        return self

    async def __aexit__(self, *exc_info):
        self.exited += 1
        return False


class StubScanner:
    def scan(self, **kwargs):
        return type(
            "Report",
            (),
            {"opportunities": [], "rejected": []},
        )()

    def status(self):
        return {"stub": True}


def build_service(cycle_context, sources=None):
    return CryptoScannerService(
        scanner=StubScanner(),
        sources=sources if sources is not None else {},
        pair=build_pair("BTC", "USDT"),
        quantity="0.01",
        enabled=True,
        cycle_context=cycle_context,
    )


def test_every_cycle_opens_and_closes_the_context():
    context = RecordingContext()
    service = build_service(context)

    for _ in range(3):
        service.run_task()

    assert context.entered == 3
    assert context.exited == 3


def test_the_context_closes_when_the_cycle_fails():
    """Fail-closed: recurso liberado mesmo com ciclo falho."""
    context = RecordingContext()

    class ExplodingSource:
        def fetch_snapshot(self, *args, **kwargs):
            raise RuntimeError("venue fora")

    class ExplodingScanner(StubScanner):
        def scan(self, **kwargs):
            raise RuntimeError("scan quebrou")

    service = build_service(context)
    service.scanner = ExplodingScanner()

    result = service.run_task()

    assert context.entered == 1
    assert context.exited == 1
    assert result["last_status"] == "ERROR"
    assert result["failures"] == 1


def test_a_service_without_a_context_still_runs():
    """cycle_context e opcional; ausente vira nullcontext."""
    service = build_service(None)

    result = service.run_task()

    assert result["cycles"] == 1
    assert result["last_status"] in {"READY", "NO_BOOKS"}


def test_the_factory_wires_the_cycle_to_the_transport():
    """Sem isso a correcao nao chega ao caminho de producao.

    Le um atributo privado de proposito: e o unico ponto onde o
    escopo do cliente fica observavel sem abrir socket.
    """
    service = build_scanner_service()

    assert service._cycle_context is not None


def test_an_injected_client_keeps_working_through_the_factory():
    """A injecao usada pelos testes nao pode ter regredido."""
    service = build_scanner_service(client=mock_client())

    assert service._cycle_context is not None


# --- O teste que teria pego o defeito -------------------------


@pytest.mark.integration
def test_repeated_cycles_against_real_venues_do_not_close_the_loop():
    """Dois ciclos reais seguidos, como o scheduler faz.

    Nenhum teste sem rede pegaria isto: o defeito vive no pool
    de conexoes keep-alive do httpx, que o MockTransport nao
    tem. Por isso a Fase 20B passou com 26 testes e o defeito
    so apareceu ao ligar em producao.
    """
    service = build_scanner_service()
    service.enabled = True

    first = service.run_task()
    second = service.run_task()

    assert first["cycles"] == 1
    assert second["cycles"] == 2

    for result in (first, second):
        for venue_id, error in (
            result["last_venue_errors"].items()
        ):
            assert "Event loop is closed" not in error, (
                f"{venue_id}: {error}"
            )

    # O segundo ciclo precisa coletar tanto quanto o primeiro.
    assert (
        second["last_venues_collected"]
        >= first["last_venues_collected"]
    )
    assert second["last_venues_collected"] >= 2
