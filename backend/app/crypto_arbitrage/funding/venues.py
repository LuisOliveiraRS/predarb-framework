"""Tradução dos formatos públicos de funding para o domínio.

Formatos confirmados contra as APIs reais em 14/08/2026, e não
contra documentação — foi assim que a Fase 19B evitou surpresa, e
aqui a confirmação empírica veio antes de uma linha de código:

```text
Binance  GET /fapi/v1/fundingRate
         [{symbol, fundingTime: int, fundingRate: str,
           markPrice: str, rateType}]

OKX      GET /api/v5/public/funding-rate-history
         {code, data: [{instId, fundingRate, realizedRate,
                        fundingTime: str, method, formulaType}]}

Bybit    GET /v5/market/funding/history
         {retCode, result: {list: [{symbol, fundingRate,
                                    fundingRateTimestamp: str}]}}
```

Três detalhes que só a resposta real mostrou:

- a Binance devolve `fundingTime` com jitter de milissegundos
  (`...000003`), então o intervalo derivado precisa ser
  quantizado;
- a OKX traz **dois** campos de taxa. `realizedRate` é o que de
  fato foi liquidado; `fundingRate` na rota de histórico é o do
  período. Nas amostras coincidiram, mas quando divergirem o que
  interessa a quem mede rendimento é o realizado;
- a Bybit nomeia o instante `fundingRateTimestamp`, não
  `fundingTime`, e o entrega como string.

Como na Fase 19B, entrada malformada não derruba a lista inteira:
vai para `skipped` com o motivo, porque sumir em silêncio vira
"a venue não tem esse par" na investigação seguinte.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.crypto_arbitrage.domain.errors import (
    FundingDataError,
)
from app.crypto_arbitrage.domain.symbols import SymbolPair
from app.crypto_arbitrage.funding.models import (
    FundingRate,
    FundingSeries,
    moment_from_milliseconds,
)


@dataclass(frozen=True, slots=True)
class SkippedFundingEntry:
    """Entrada descartada, com o motivo preservado."""

    raw: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"raw": self.raw, "reason": self.reason}


@dataclass(frozen=True, slots=True)
class FundingParseResult:
    """Aceitos e descartados, sempre separados."""

    venue_id: str
    instrument_id: str
    rates: tuple[FundingRate, ...] = ()
    skipped: tuple[SkippedFundingEntry, ...] = ()

    def as_series(self) -> FundingSeries:
        return FundingSeries(
            venue_id=self.venue_id,
            instrument_id=self.instrument_id,
            rates=self.rates,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "venue_id": self.venue_id,
            "instrument_id": self.instrument_id,
            "accepted": len(self.rates),
            "skipped": [
                entry.to_dict() for entry in self.skipped
            ],
        }


# --- Símbolos de perpétuo por venue ---------------------------


def binance_perpetual_symbol(pair: SymbolPair) -> str:
    return f"{pair.base_asset}{pair.quote_asset}"


def okx_perpetual_symbol(pair: SymbolPair) -> str:
    return (
        f"{pair.base_asset}-{pair.quote_asset}-SWAP"
    )


def bybit_perpetual_symbol(pair: SymbolPair) -> str:
    return f"{pair.base_asset}{pair.quote_asset}"


def binance_funding_request(
    symbol: str,
    *,
    limit: int = 21,
) -> tuple[str, dict[str, Any]]:
    return (
        "https://fapi.binance.com/fapi/v1/fundingRate",
        {"symbol": symbol, "limit": int(limit)},
    )


def okx_funding_request(
    symbol: str,
    *,
    limit: int = 21,
) -> tuple[str, dict[str, Any]]:
    return (
        "https://www.okx.com/api/v5/public/"
        "funding-rate-history",
        {"instId": symbol, "limit": int(limit)},
    )


def bybit_funding_request(
    symbol: str,
    *,
    limit: int = 21,
) -> tuple[str, dict[str, Any]]:
    return (
        "https://api.bybit.com/v5/market/funding/history",
        {
            "category": "linear",
            "symbol": symbol,
            "limit": int(limit),
        },
    )


# --- Parsers ---------------------------------------------------


def _build(
    venue_id: str,
    instrument_id: str,
    entries: list[Mapping[str, Any]],
    *,
    rate_keys: tuple[str, ...],
    time_key: str,
    mark_key: str | None = None,
) -> FundingParseResult:
    rates: list[FundingRate] = []
    skipped: list[SkippedFundingEntry] = []

    for entry in entries:
        if not isinstance(entry, Mapping):
            skipped.append(
                SkippedFundingEntry(
                    raw=str(entry)[:120],
                    reason="entrada não é objeto",
                )
            )
            continue

        raw_rate = None

        for key in rate_keys:
            candidate = entry.get(key)

            if candidate not in (None, ""):
                raw_rate = candidate
                break

        if raw_rate is None:
            skipped.append(
                SkippedFundingEntry(
                    raw=str(dict(entry))[:120],
                    reason="taxa ausente",
                )
            )
            continue

        try:
            rates.append(
                FundingRate(
                    venue_id=venue_id,
                    instrument_id=instrument_id,
                    rate=str(raw_rate),
                    funding_time=moment_from_milliseconds(
                        entry[time_key]
                    ),
                    mark_price=(
                        str(entry[mark_key])
                        if mark_key
                        and entry.get(mark_key)
                        not in (None, "")
                        else None
                    ),
                )
            )
        # Amplo de proposito: entrada malformada e caso previsto,
        # e nao pode derrubar as demais do mesmo lote.
        except Exception as exc:
            skipped.append(
                SkippedFundingEntry(
                    raw=str(dict(entry))[:120],
                    reason=f"{type(exc).__name__}: {exc}",
                )
            )

    return FundingParseResult(
        venue_id=venue_id,
        instrument_id=instrument_id,
        rates=tuple(rates),
        skipped=tuple(skipped),
    )


def parse_binance_funding(
    payload: Any,
    *,
    instrument_id: str,
) -> FundingParseResult:
    if not isinstance(payload, list):
        raise FundingDataError(
            "A Binance devolve uma lista em /fapi/v1/"
            "fundingRate."
        )

    return _build(
        "BINANCE",
        instrument_id,
        payload,
        rate_keys=("fundingRate",),
        time_key="fundingTime",
        mark_key="markPrice",
    )


def parse_okx_funding(
    payload: Any,
    *,
    instrument_id: str,
) -> FundingParseResult:
    if not isinstance(payload, Mapping):
        raise FundingDataError(
            "A OKX devolve um objeto com `data`."
        )

    if str(payload.get("code", "0")) != "0":
        raise FundingDataError(
            "A OKX recusou a consulta de funding: "
            f"code={payload.get('code')} "
            f"msg={payload.get('msg')}"
        )

    entries = payload.get("data")

    if not isinstance(entries, list):
        raise FundingDataError(
            "Campo `data` ausente na resposta da OKX."
        )

    # `realizedRate` primeiro: e o que de fato foi liquidado.
    return _build(
        "OKX",
        instrument_id,
        entries,
        rate_keys=("realizedRate", "fundingRate"),
        time_key="fundingTime",
    )


def parse_bybit_funding(
    payload: Any,
    *,
    instrument_id: str,
) -> FundingParseResult:
    if not isinstance(payload, Mapping):
        raise FundingDataError(
            "A Bybit devolve um objeto com `result.list`."
        )

    if int(payload.get("retCode", 0)) != 0:
        raise FundingDataError(
            "A Bybit recusou a consulta de funding: "
            f"retCode={payload.get('retCode')} "
            f"retMsg={payload.get('retMsg')}"
        )

    result = payload.get("result")

    if not isinstance(result, Mapping):
        raise FundingDataError(
            "Campo `result` ausente na resposta da Bybit."
        )

    entries = result.get("list")

    if not isinstance(entries, list):
        raise FundingDataError(
            "Campo `result.list` ausente na resposta da Bybit."
        )

    return _build(
        "BYBIT",
        instrument_id,
        entries,
        rate_keys=("fundingRate",),
        time_key="fundingRateTimestamp",
    )


FUNDING_VENUES: dict[str, dict[str, Any]] = {
    "BINANCE": {
        "symbol": binance_perpetual_symbol,
        "request": binance_funding_request,
        "parse": parse_binance_funding,
    },
    "OKX": {
        "symbol": okx_perpetual_symbol,
        "request": okx_funding_request,
        "parse": parse_okx_funding,
    },
    "BYBIT": {
        "symbol": bybit_perpetual_symbol,
        "request": bybit_funding_request,
        "parse": parse_bybit_funding,
    },
}
