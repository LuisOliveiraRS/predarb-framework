"""Montagem do monitor de funding a partir das configurações.

Mesma disciplina da fábrica do scanner: um único lugar traduz
`settings` em objetos de domínio, e o serviço é construído sob
demanda — importar o módulo não pode abrir cliente HTTP nem ler
configuração, senão o boot passa a falhar por efeito colateral de
import em vez de por validação.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.settings import Settings, settings as default_settings
from app.crypto_arbitrage.connectors.http_transport import (
    HttpxRestTransport,
)
from app.crypto_arbitrage.domain.errors import (
    CryptoArbitrageError,
)
from app.crypto_arbitrage.domain.symbols import (
    SymbolPair,
    build_pair,
)
from app.crypto_arbitrage.funding.service import (
    FundingMonitorService,
)
from app.crypto_arbitrage.funding.source import FundingSource
from app.crypto_arbitrage.funding.venues import FUNDING_VENUES
from app.crypto_arbitrage.market_data.rate_limiter import (
    TokenBucketRateLimiter,
)


def parse_venues(raw: str) -> list[str]:
    return [
        item.strip().upper()
        for item in str(raw or "").split(",")
        if item.strip()
    ]


def parse_pairs(raw: str) -> list[SymbolPair]:
    """Lê `BTC/USDT,ETH/USDT` como pares canônicos."""

    pairs: list[SymbolPair] = []

    for item in str(raw or "").split(","):
        text = item.strip()

        if not text:
            continue

        if "/" not in text:
            raise CryptoArbitrageError(
                f"Par inválido em CRYPTO_FUNDING_PAIRS: "
                f"{text!r}. Use BASE/QUOTE."
            )

        base, _, quote = text.partition("/")
        pairs.append(build_pair(base, quote))

    return pairs


def build_funding_service(
    config: Settings | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> FundingMonitorService:
    config = config or default_settings

    venues = parse_venues(config.CRYPTO_FUNDING_VENUES)

    unknown = [
        venue for venue in venues if venue not in FUNDING_VENUES
    ]

    if unknown:
        raise CryptoArbitrageError(
            "Venues de funding sem suporte: "
            f"{', '.join(unknown)}."
        )

    pairs = parse_pairs(config.CRYPTO_FUNDING_PAIRS)

    if not pairs:
        raise CryptoArbitrageError(
            "CRYPTO_FUNDING_PAIRS não pode ficar vazio."
        )

    limiter = TokenBucketRateLimiter(
        capacity=str(
            config.CRYPTO_FUNDING_RATE_LIMIT_CAPACITY
        ),
        refill_per_second=(
            config.CRYPTO_FUNDING_RATE_LIMIT_REFILL_PER_SECOND
        ),
        label="crypto_funding",
    )

    # O monitor dispara venues x pares em paralelo, e o total
    # ultrapassa a capacidade do balde com facilidade. Esperar a
    # reposicao e o comportamento certo: recusar a propria
    # requisicao nao protege a venue, so perde a serie.
    #
    # decimal_numbers=True porque a KuCoin publica a taxa como
    # numero JSON, e o decodificador padrao a entregaria como
    # float -- proibido em valor financeiro pela secao 28. E
    # opt-in de proposito: o scanner de books em producao segue
    # com o comportamento anterior, sem mudanca de blast radius.
    if client is not None:
        transport = HttpxRestTransport(
            client,
            rate_limiter=limiter,
            wait_for_rate_limit=True,
            decimal_numbers=True,
        )
    else:
        timeout = float(
            config.CRYPTO_FUNDING_REQUEST_TIMEOUT_SECONDS
        )

        def client_factory() -> httpx.AsyncClient:
            return httpx.AsyncClient(
                timeout=timeout,
                headers={
                    "User-Agent": "predarb-funding/1.0",
                },
            )

        transport = HttpxRestTransport(
            client_factory=client_factory,
            rate_limiter=limiter,
            wait_for_rate_limit=True,
            decimal_numbers=True,
        )

    sources: dict[str, Any] = {
        venue_id: FundingSource(
            venue_id,
            FUNDING_VENUES[venue_id],
            transport,
            samples=config.CRYPTO_FUNDING_HISTORY_SAMPLES,
        )
        for venue_id in venues
    }

    return FundingMonitorService(
        sources=sources,
        pairs=tuple(pairs),
        cost_ratio=config.CRYPTO_FUNDING_ROUND_TRIP_COST_RATIO,
        enabled=config.CRYPTO_FUNDING_ENABLED,
        cycle_context=transport.cycle,
    )


_service: FundingMonitorService | None = None


def get_funding_service() -> FundingMonitorService:
    global _service

    if _service is None:
        _service = build_funding_service()

    return _service


def reset_funding_service() -> None:
    """Descarta a instância. Usado por testes."""

    global _service

    _service = None
