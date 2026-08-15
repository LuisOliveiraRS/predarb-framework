"""Fricção de execução aplicada a books gravados.

Fase 21C. Este módulo **não** mede o que teria acontecido, e o
nome de tudo aqui evita a palavra "realized" de propósito.

A razão é o intervalo de amostragem. A gravação é de sessenta
segundos; latência de execução é da ordem de centenas de
milissegundos. O book de duzentos milissegundos após a decisão
não existe nos dados e nunca vai existir neste formato. Produzir
um número e chamá-lo de resultado realizado seria invenção com
aparência de medição — precisamente o mecanismo pelo qual um
backtest promete lucro que a execução não entrega.

O que este modelo faz é responder outra pergunta, essa
respondível: **quanta fricção é necessária para matar esta
rota?** Não mede o passado; mede a robustez da conclusão.

Duas fricções, ambas parametrizadas e explícitas:

- `adverse_move_ratio` — o preço se move contra nós entre a
  decisão e o fill. Asks sobem, bids descem;
- `depth_loss_ratio` — parte da profundidade exibida não está
  realmente disponível, seja porque sumiu, seja porque nunca foi
  real.

E `skipped_levels`, que remove os melhores níveis: modela o caso
em que atores mais rápidos consumiram o topo do livro antes de
nós.

**Invariante central: fricção nunca melhora uma rota.** Asks só
sobem, bids só descem, profundidade só diminui. Um modelo de
estresse capaz de criar oportunidade estaria errado por
construção, e há teste travando isso.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
)
from app.crypto_arbitrage.domain.models import (
    OrderBookLevel,
    OrderBookSnapshot,
)
from app.crypto_arbitrage.domain.money import (
    ZERO,
    DecimalInput,
    ensure_non_negative,
)


ONE = Decimal("1")
MAXIMUM_RATIO = Decimal("0.25")


def _ensure_bounded_ratio(
    value: DecimalInput,
    *,
    field_name: str,
) -> Decimal:
    ratio = ensure_non_negative(value, field_name=field_name)

    if ratio > MAXIMUM_RATIO:
        raise DomainValidationError(
            f"{field_name} deve ficar entre 0 e "
            f"{MAXIMUM_RATIO}."
        )

    return ratio


@dataclass(frozen=True, slots=True)
class FrictionModel:
    """Premissas de degradação, declaradas em vez de embutidas."""

    adverse_move_ratio: Decimal = ZERO
    depth_loss_ratio: Decimal = ZERO
    skipped_levels: int = 0

    @classmethod
    def create(
        cls,
        *,
        adverse_move_ratio: DecimalInput = "0",
        depth_loss_ratio: DecimalInput = "0",
        skipped_levels: int = 0,
    ) -> "FrictionModel":
        if skipped_levels < 0:
            raise DomainValidationError(
                "skipped_levels não pode ser negativo."
            )

        return cls(
            adverse_move_ratio=_ensure_bounded_ratio(
                adverse_move_ratio,
                field_name="adverse_move_ratio",
            ),
            depth_loss_ratio=_ensure_bounded_ratio(
                depth_loss_ratio,
                field_name="depth_loss_ratio",
            ),
            skipped_levels=int(skipped_levels),
        )

    @property
    def is_identity(self) -> bool:
        """True quando o modelo não degrada nada."""

        return (
            self.adverse_move_ratio == ZERO
            and self.depth_loss_ratio == ZERO
            and self.skipped_levels == 0
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "adverse_move_ratio": str(
                self.adverse_move_ratio
            ),
            "depth_loss_ratio": str(self.depth_loss_ratio),
            "skipped_levels": self.skipped_levels,
        }


def _degrade_levels(
    levels: tuple[OrderBookLevel, ...],
    *,
    price_multiplier: Decimal,
    quantity_multiplier: Decimal,
    skipped_levels: int,
) -> tuple[OrderBookLevel, ...]:
    survivors = levels[skipped_levels:]

    degraded: list[OrderBookLevel] = []

    for level in survivors:
        quantity = level.quantity * quantity_multiplier

        if quantity <= ZERO:
            # Nivel que sumiu por inteiro nao entra: um nivel de
            # quantidade zero seria recusado pelo dominio.
            continue

        degraded.append(
            OrderBookLevel(
                price=level.price * price_multiplier,
                quantity=quantity,
            )
        )

    return tuple(degraded)


def apply_friction(
    book: OrderBookSnapshot,
    model: FrictionModel,
) -> OrderBookSnapshot:
    """Devolve o mesmo book, degradado pelas premissas.

    Piora as duas pontas: quem compra consome asks, quem vende
    consome bids, e um book gravado é usado nos dois papéis por
    pares ordenados diferentes. Degradar só um lado tornaria a
    fricção dependente do papel e produziria assimetria sem
    justificativa.

    Como asks sobem e bids descem, o spread só alarga — o book
    degradado nunca cruza, e a validação do domínio continua
    valendo.
    """

    if model.is_identity:
        return book

    quantity_multiplier = ONE - model.depth_loss_ratio

    return OrderBookSnapshot(
        venue_id=book.venue_id,
        instrument_id=book.instrument_id,
        bids=_degrade_levels(
            book.bids,
            price_multiplier=ONE - model.adverse_move_ratio,
            quantity_multiplier=quantity_multiplier,
            skipped_levels=model.skipped_levels,
        ),
        asks=_degrade_levels(
            book.asks,
            price_multiplier=ONE + model.adverse_move_ratio,
            quantity_multiplier=quantity_multiplier,
            skipped_levels=model.skipped_levels,
        ),
        exchange_timestamp=book.exchange_timestamp,
        received_timestamp=book.received_timestamp,
        sequence=book.sequence,
        is_snapshot=book.is_snapshot,
        checksum=None,
    )


def apply_friction_to_books(
    books: dict[str, OrderBookSnapshot],
    model: FrictionModel,
) -> dict[str, OrderBookSnapshot]:
    return {
        venue_id: apply_friction(book, model)
        for venue_id, book in books.items()
    }
