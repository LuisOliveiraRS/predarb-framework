"""Motor de replay: recalcula e compara.

Três decisões moldam este módulo.

**O relógio vem da gravação.** `CexCexScanner.scan` recebe `now` e
rejeita book stale. No replay, `now` é o `scanned_at` gravado; usar
o presente rejeitaria todo book como velho de dias e o replay
produziria zero rotas sempre — falha que se pareceria com "o
mercado não tinha oportunidade". É o mesmo problema que
`rate_limiter.py` e `backoff.py` resolveram injetando relógio.

**O scanner é reconstruído do cabeçalho, não das settings.** Um
replay que lesse a configuração atual compararia o passado com as
regras de hoje, e qualquer mudança de taxa ou de limite de frescor
viraria falso positivo de divergência.

**Campos voláteis são uma lista fixa, não um diff tolerante.**
`opportunity_id` é `uuid4` por instância, então jamais coincide
entre gravação e replay. A tentação é comparar "ignorando o que
não bate", o que transformaria a verificação em teatro. Aqui a
lista é explícita, curta e documentada: qualquer outro campo que
passe a variar **quebra** a comparação, que é exatamente o aviso
que se quer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
)
from app.crypto_arbitrage.domain.fees import FeeSchedule
from app.crypto_arbitrage.market_data.freshness import (
    FreshnessPolicy,
)
from app.crypto_arbitrage.opportunities.cex_cex import (
    CexCexScanner,
)
from app.crypto_arbitrage.opportunities.profitability import (
    CostModel,
)
from app.crypto_arbitrage.recording.format import (
    RecordedCycle,
    RecordingHeader,
    fee_from_dict,
)


VOLATILE_FIELDS = frozenset({"opportunity_id"})
"""Campos que mudam a cada execução e não descrevem o cálculo.

Mantenha curto. Cada acréscimo aqui é um pedaço do relatório que
deixa de ser verificado.
"""

# Usado apenas ao ler gravacoes anteriores a 14/08/2026, quando
# o status do scanner passou a expor a folga de relogio.
DEFAULT_CLOCK_SKEW_MS = "500"


def strip_volatile(value: Any) -> Any:
    """Remove os campos voláteis, em qualquer profundidade."""

    if isinstance(value, Mapping):
        return {
            key: strip_volatile(item)
            for key, item in value.items()
            if key not in VOLATILE_FIELDS
        }

    if isinstance(value, (list, tuple)):
        return [strip_volatile(item) for item in value]

    return value


def diff_payloads(
    expected: Any,
    actual: Any,
    *,
    path: str = "$",
) -> tuple[str, ...]:
    """Diferenças entre gravado e recalculado, com o caminho.

    "Diverge" sem dizer onde é inútil quando se investiga por que
    o motor mudou. Cada diferença carrega o caminho até o campo.
    """

    if isinstance(expected, Mapping) and isinstance(
        actual,
        Mapping,
    ):
        differences: list[str] = []

        for key in sorted(set(expected) | set(actual)):
            if key not in expected:
                differences.append(
                    f"{path}.{key}: ausente na gravação, "
                    f"recalculado={actual[key]!r}"
                )
                continue

            if key not in actual:
                differences.append(
                    f"{path}.{key}: gravado="
                    f"{expected[key]!r}, ausente no replay"
                )
                continue

            differences.extend(
                diff_payloads(
                    expected[key],
                    actual[key],
                    path=f"{path}.{key}",
                )
            )

        return tuple(differences)

    if isinstance(expected, (list, tuple)) and isinstance(
        actual,
        (list, tuple),
    ):
        if len(expected) != len(actual):
            return (
                f"{path}: gravado tem {len(expected)} itens, "
                f"recalculado tem {len(actual)}",
            )

        differences = []

        for index, (left, right) in enumerate(
            zip(expected, actual)
        ):
            differences.extend(
                diff_payloads(
                    left,
                    right,
                    path=f"{path}[{index}]",
                )
            )

        return tuple(differences)

    if expected != actual:
        return (
            f"{path}: gravado={expected!r}, "
            f"recalculado={actual!r}",
        )

    return ()


def rebuild_scanner(header: RecordingHeader) -> CexCexScanner:
    """Reconstrói o scanner sob as regras da gravação."""

    scanner_payload = dict(header.scanner or {})

    cost_payload = scanner_payload.get("cost_model") or {}

    if not cost_payload:
        raise DomainValidationError(
            "O cabeçalho não traz cost_model: a gravação não "
            "descreve as regras sob as quais foi produzida."
        )

    schedule = FeeSchedule()

    for fee_payload in header.fees:
        schedule.register(fee_from_dict(fee_payload))

    freshness = FreshnessPolicy.create(
        max_age_ms=str(
            scanner_payload.get("freshness_limit_ms")
            or "1000"
        ),
        max_clock_skew_ms=str(
            scanner_payload.get("freshness_clock_skew_ms")
            or DEFAULT_CLOCK_SKEW_MS
        ),
    )

    return CexCexScanner(
        fee_schedule=schedule,
        cost_model=CostModel.create(
            slippage_ratio=str(
                cost_payload["slippage_ratio"]
            ),
            safety_buffer_ratio=str(
                cost_payload["safety_buffer_ratio"]
            ),
            minimum_net_profit=str(
                cost_payload["minimum_net_profit"]
            ),
            minimum_roi=str(cost_payload["minimum_roi"]),
        ),
        freshness=freshness,
    )


@dataclass(frozen=True, slots=True)
class CycleComparison:
    """Resultado do replay de um ciclo."""

    cycle_index: int
    matched: bool
    differences: tuple[str, ...] = ()
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "cycle_index": self.cycle_index,
            "matched": self.matched,
            "differences": list(self.differences),
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class ReplayReport:
    """Resultado do replay de uma gravação inteira."""

    session_id: str
    comparisons: tuple[CycleComparison, ...] = ()

    @property
    def cycles_replayed(self) -> int:
        return len(self.comparisons)

    @property
    def matched(self) -> int:
        return sum(
            1
            for comparison in self.comparisons
            if comparison.matched
        )

    @property
    def mismatched(self) -> int:
        return self.cycles_replayed - self.matched

    @property
    def is_reproducible(self) -> bool:
        """Todo ciclo bateu, e havia ao menos um ciclo.

        Gravação vazia não é reprodução bem-sucedida: é ausência
        de evidência, e tratá-la como sucesso deixaria um replay
        sobre nada passar despercebido.
        """

        return (
            self.cycles_replayed > 0
            and self.mismatched == 0
        )

    @property
    def first_mismatch(self) -> CycleComparison | None:
        for comparison in self.comparisons:
            if not comparison.matched:
                return comparison

        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "cycles_replayed": self.cycles_replayed,
            "matched": self.matched,
            "mismatched": self.mismatched,
            "is_reproducible": self.is_reproducible,
            "comparisons": [
                comparison.to_dict()
                for comparison in self.comparisons
            ],
        }


def replay_cycle(
    scanner: CexCexScanner,
    cycle: RecordedCycle,
) -> CycleComparison:
    """Recalcula um ciclo e compara com o gravado."""

    try:
        report = scanner.scan(
            pair=cycle.pair,
            quantity=cycle.requested_quantity,
            books={
                book.venue_id: book for book in cycle.books
            },
            # O instante gravado, nunca o presente.
            now=cycle.scanned_at,
        )
    except Exception as exc:
        return CycleComparison(
            cycle_index=cycle.cycle_index,
            matched=False,
            error=f"{type(exc).__name__}: {exc}",
        )

    differences = diff_payloads(
        strip_volatile(dict(cycle.expected_report)),
        strip_volatile(report.to_dict()),
    )

    return CycleComparison(
        cycle_index=cycle.cycle_index,
        matched=not differences,
        differences=differences,
    )


def replay_cycles(
    header: RecordingHeader,
    cycles: Iterable[RecordedCycle],
) -> ReplayReport:
    scanner = rebuild_scanner(header)

    return ReplayReport(
        session_id=header.session_id,
        comparisons=tuple(
            replay_cycle(scanner, cycle)
            for cycle in cycles
        ),
    )


def replay_file(path: Any) -> ReplayReport:
    """Lê uma gravação do disco e a reproduz."""

    from app.crypto_arbitrage.recording.sinks import (
        read_recording,
    )

    header, cycles = read_recording(path)

    return replay_cycles(header, cycles)
