"""Busca de funding por venue, sobre o transporte REST.

Espelha `RestBookSource` da Fase 20B: o adaptador traduz, o
transporte fala rede, e a fonte junta os dois. O cliente httpx
vem do transporte e vive dentro de `cycle()`, pela mesma razão da
correção de 13/08/2026 — um `AsyncClient` não atravessa event
loops, e o coletor roda `asyncio.run` por ciclo.
"""

from __future__ import annotations

from typing import Any, Mapping

from app.crypto_arbitrage.domain.symbols import SymbolPair
from app.crypto_arbitrage.funding.models import FundingSeries
from app.crypto_arbitrage.funding.venues import (
    FundingParseResult,
)


class FundingSource:
    """Uma venue, um jeito de perguntar o histórico de funding."""

    def __init__(
        self,
        venue_id: str,
        spec: Mapping[str, Any],
        transport: Any,
        *,
        samples: int = 21,
    ) -> None:
        self.venue_id = str(venue_id).strip().upper()
        self._spec = spec
        self._transport = transport
        self.samples = int(samples)

    def instrument_id_for(self, pair: SymbolPair) -> str:
        return self._spec["symbol"](pair)

    async def fetch_parse_result(
        self,
        pair: SymbolPair,
    ) -> FundingParseResult:
        instrument_id = self.instrument_id_for(pair)

        url, params = self._spec["request"](
            instrument_id,
            limit=self.samples,
        )

        payload = await self._transport.get_json(
            url,
            params=params,
        )

        return self._spec["parse"](
            payload,
            instrument_id=instrument_id,
        )

    async def fetch_series(
        self,
        pair: SymbolPair,
    ) -> FundingSeries:
        return (
            await self.fetch_parse_result(pair)
        ).as_series()
