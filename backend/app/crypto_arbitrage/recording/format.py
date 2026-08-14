"""Formato canônico de gravação de ciclos.

Um arquivo de gravação é JSONL: a primeira linha é o cabeçalho da
sessão, e cada linha seguinte é um ciclo.

Três exigências moldam este módulo.

**Determinismo byte a byte.** Duas execuções sobre a mesma entrada
precisam produzir arquivos idênticos, senão "relatórios
reproduzíveis" não é verificável. Daí chaves ordenadas,
separadores sem espaço e taxas em ordem estável.

**Nenhum `float` em valor financeiro.** A seção 28 do CLAUDE.md
proíbe. A proteção tem duas camadas, e são necessárias as duas:

- o `default` do `json` recusa `Decimal`, que de outro modo
  viraria `float` silenciosamente;
- `reject_floats` percorre a estrutura antes de serializar,
  porque o `default` **não** é chamado para `float` — é tipo
  nativo do codificador e passaria direto.

A segunda camada só existe porque a primeira foi escrita achando
que bastava, e o teste mostrou que não. Mesmo espírito de
`money.to_decimal`, que recusa `float` em vez de convertê-lo.

**Decodificação mora aqui, não no domínio.** Os modelos já sabem
`to_dict`; o caminho de volta é responsabilidade da gravação,
porque é ele que precisa lidar com esquemas antigos quando o
domínio ganhar um campo. Colocar `from_dict` no domínio faria a
compatibilidade retroativa virar problema do domínio.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
)
from app.crypto_arbitrage.domain.models import (
    OrderBookLevel,
    OrderBookSnapshot,
)
from app.crypto_arbitrage.domain.symbols import (
    SymbolPair,
    build_pair,
)


RECORDING_SCHEMA_VERSION = 1

HEADER_KIND = "header"
CYCLE_KIND = "cycle"


def _refuse_unserializable(value: Any) -> Any:
    """`default` do json que recusa em vez de degradar.

    `Decimal` chega aqui apenas quando alguém esqueceu de
    convertê-lo para `str`. Deixar o json resolver produziria um
    `float`, e o erro de representação viajaria para dentro do
    replay sem deixar rastro.
    """

    if isinstance(value, (Decimal, float)):
        raise DomainValidationError(
            "Valor numérico não-textual na gravação: "
            f"{value!r}. Converta para str antes de serializar."
        )

    raise DomainValidationError(
        f"Tipo não serializável na gravação: {type(value)!r}."
    )


def reject_floats(value: Any, *, path: str = "$") -> None:
    """Percorre a estrutura recusando qualquer `float`.

    O `default` do `json` **não** basta: ele só é chamado para
    tipos que o codificador desconhece, e `float` é nativo. Um
    `float` passaria direto e viraria número no arquivo, que é
    precisamente o que a seção 28 proíbe. `Decimal` cai no
    `default`; `float` só cai aqui.

    O custo é uma travessia de alguns milhares de nós por ciclo,
    uma vez por minuto. Irrelevante diante de gravar um número
    financeiro errado.
    """

    if isinstance(value, float):
        raise DomainValidationError(
            f"float em {path}: {value!r}. Valores financeiros "
            "devem ser gravados como str."
        )

    if isinstance(value, Mapping):
        for key, item in value.items():
            reject_floats(item, path=f"{path}.{key}")

        return

    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            reject_floats(item, path=f"{path}[{index}]")


def dumps_line(payload: Mapping[str, Any]) -> str:
    """Serializa um registro como uma única linha determinística."""

    reject_floats(payload)

    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
        default=_refuse_unserializable,
    )


def loads_line(line: str) -> dict[str, Any]:
    payload = json.loads(line)

    if not isinstance(payload, dict):
        raise DomainValidationError(
            "Cada linha da gravação deve ser um objeto."
        )

    return payload


def _require_aware(moment: datetime, *, field_name: str) -> datetime:
    if moment.tzinfo is None:
        raise DomainValidationError(
            f"{field_name} deve ter timezone."
        )

    return moment


def _parse_moment(raw: Any, *, field_name: str) -> datetime:
    try:
        moment = datetime.fromisoformat(str(raw))
    except (TypeError, ValueError) as exc:
        raise DomainValidationError(
            f"{field_name} não é um instante ISO válido: {raw!r}."
        ) from exc

    return _require_aware(moment, field_name=field_name)


def book_from_dict(payload: Mapping[str, Any]) -> OrderBookSnapshot:
    """Reconstrói o book gravado.

    A validação do próprio `OrderBookSnapshot` continua valendo:
    uma gravação corrompida — book cruzado, níveis fora de ordem —
    é recusada na leitura, e não silenciosamente varrida pelo
    replay.
    """

    def levels(key: str) -> tuple[OrderBookLevel, ...]:
        raw_levels = payload.get(key) or ()

        if not isinstance(raw_levels, (list, tuple)):
            raise DomainValidationError(
                f"{key} deve ser uma lista de níveis."
            )

        return tuple(
            OrderBookLevel(
                price=Decimal(str(level["price"])),
                quantity=Decimal(str(level["quantity"])),
            )
            for level in raw_levels
        )

    sequence = payload.get("sequence")

    return OrderBookSnapshot(
        venue_id=str(payload["venue_id"]),
        instrument_id=str(payload["instrument_id"]),
        bids=levels("bids"),
        asks=levels("asks"),
        exchange_timestamp=_parse_moment(
            payload["exchange_timestamp"],
            field_name="exchange_timestamp",
        ),
        received_timestamp=_parse_moment(
            payload["received_timestamp"],
            field_name="received_timestamp",
        ),
        sequence=(
            int(sequence) if sequence is not None else None
        ),
        is_snapshot=bool(payload.get("is_snapshot", True)),
        checksum=(
            str(payload["checksum"])
            if payload.get("checksum") is not None
            else None
        ),
    )


def fee_from_dict(payload: Mapping[str, Any]) -> "FeeRate":
    """Reconstrói uma taxa gravada no cabeçalho."""

    from app.crypto_arbitrage.domain.fees import FeeRate

    expires_at = payload.get("expires_at")

    return FeeRate(
        venue_id=str(payload["venue_id"]),
        instrument_id=str(payload["instrument_id"]),
        maker_rate=Decimal(str(payload["maker_rate"])),
        taker_rate=Decimal(str(payload["taker_rate"])),
        source=str(payload.get("source") or ""),
        effective_at=_parse_moment(
            payload["effective_at"],
            field_name="effective_at",
        ),
        expires_at=(
            _parse_moment(
                expires_at,
                field_name="expires_at",
            )
            if expires_at is not None
            else None
        ),
    )


@dataclass(frozen=True, slots=True)
class RecordingHeader:
    """Primeira linha do arquivo: o contexto da sessão.

    A configuração do scanner e a tabela de taxas ficam aqui
    porque o replay só reproduz um relatório se rodar sob as
    mesmas regras. Gravar apenas a contagem de taxas, como faz
    `CexCexScanner.status`, não bastaria: uma taxa diferente muda
    o resultado sem mudar a contagem.
    """

    session_id: str
    started_at: datetime
    scanner: Mapping[str, Any]
    fees: tuple[Mapping[str, Any], ...] = ()
    notes: str = ""
    schema_version: int = RECORDING_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not str(self.session_id).strip():
            raise DomainValidationError(
                "session_id é obrigatório."
            )

        _require_aware(self.started_at, field_name="started_at")

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": HEADER_KIND,
            "schema_version": int(self.schema_version),
            "session_id": str(self.session_id),
            "started_at": self.started_at.isoformat(),
            "scanner": dict(self.scanner),
            "fees": [dict(fee) for fee in self.fees],
            "notes": str(self.notes),
        }

    @classmethod
    def from_dict(
        cls,
        payload: Mapping[str, Any],
    ) -> "RecordingHeader":
        if payload.get("kind") != HEADER_KIND:
            raise DomainValidationError(
                "A primeira linha da gravação deve ser o "
                "cabeçalho."
            )

        version = int(payload.get("schema_version", 0))

        if version != RECORDING_SCHEMA_VERSION:
            raise DomainValidationError(
                "Gravação em esquema não suportado: "
                f"{version}. Esperado "
                f"{RECORDING_SCHEMA_VERSION}."
            )

        return cls(
            session_id=str(payload["session_id"]),
            started_at=_parse_moment(
                payload["started_at"],
                field_name="started_at",
            ),
            scanner=dict(payload.get("scanner") or {}),
            fees=tuple(
                dict(fee)
                for fee in (payload.get("fees") or ())
            ),
            notes=str(payload.get("notes") or ""),
            schema_version=version,
        )


@dataclass(frozen=True, slots=True)
class RecordedCycle:
    """Um ciclo gravado: o que se viu e o que se concluiu.

    `expected_report` é guardado como dicionário de propósito. Ele
    não precisa virar `ScanReport` de novo — seu papel é servir de
    expectativa contra a qual o replay compara o relatório
    recalculado.
    """

    cycle_index: int
    scanned_at: datetime
    pair: SymbolPair
    requested_quantity: Decimal
    books: tuple[OrderBookSnapshot, ...] = ()
    venue_errors: Mapping[str, str] = None  # type: ignore[assignment]
    expected_report: Mapping[str, Any] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.cycle_index < 0:
            raise DomainValidationError(
                "cycle_index não pode ser negativo."
            )

        _require_aware(self.scanned_at, field_name="scanned_at")

        if self.venue_errors is None:
            object.__setattr__(self, "venue_errors", {})

        if self.expected_report is None:
            object.__setattr__(self, "expected_report", {})

        object.__setattr__(self, "books", tuple(self.books))

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": CYCLE_KIND,
            "cycle_index": int(self.cycle_index),
            "scanned_at": self.scanned_at.isoformat(),
            "pair": self.pair.to_dict(),
            "requested_quantity": str(self.requested_quantity),
            "books": [book.to_dict() for book in self.books],
            "venue_errors": dict(self.venue_errors),
            "expected_report": dict(self.expected_report),
        }

    @classmethod
    def from_dict(
        cls,
        payload: Mapping[str, Any],
    ) -> "RecordedCycle":
        if payload.get("kind") != CYCLE_KIND:
            raise DomainValidationError(
                "Registro não é um ciclo gravado."
            )

        pair = payload.get("pair") or {}

        return cls(
            cycle_index=int(payload["cycle_index"]),
            scanned_at=_parse_moment(
                payload["scanned_at"],
                field_name="scanned_at",
            ),
            pair=build_pair(
                str(pair["base_asset"]),
                str(pair["quote_asset"]),
            ),
            requested_quantity=Decimal(
                str(payload["requested_quantity"])
            ),
            books=tuple(
                book_from_dict(book)
                for book in (payload.get("books") or ())
            ),
            venue_errors=dict(
                payload.get("venue_errors") or {}
            ),
            expected_report=dict(
                payload.get("expected_report") or {}
            ),
        )

    @property
    def venue_ids(self) -> tuple[str, ...]:
        return tuple(book.venue_id for book in self.books)
