"""Modelos de funding e a aritmética de anualização.

Duas decisões moldam este módulo.

**O intervalo é derivado, nunca assumido.** Nem todo perpétuo paga
a cada oito horas — há pares em quatro e em uma. Supor oito onde
são quatro subestima o anualizado pela metade, e onde são uma,
por oito vezes. Como o erro é silencioso, o módulo prefere
levantar `FundingIntervalUnknownError` a chutar, na mesma lógica
de `FeeSchedule`, que nunca devolve taxa default.

**Média e mediana respondem perguntas diferentes, e as duas são
expostas.** Funding é aditivo: o total recebido num período é a
soma das taxas, então a **média** é o estimador correto de
rendimento. A **mediana** descreve o regime típico e é robusta a
picos — mas usá-la como estimador de rendimento apagaria
justamente os picos, que são o único momento em que a estratégia
compensa. Quem lê precisa das duas para não confundir "quanto
renderia" com "como costuma estar".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterable, Sequence

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
    FundingIntervalUnknownError,
)
from app.crypto_arbitrage.domain.money import (
    DecimalInput,
    to_decimal,
)


HOURS_PER_DAY = Decimal("24")
DAYS_PER_YEAR = Decimal("365")
MILLISECONDS_PER_HOUR = Decimal("3600000")

# Folga contra jitter da venue: a Binance devolve fundingTime em
# ...000003, tres milissegundos fora da hora cheia.
INTERVAL_QUANTUM = Decimal("0.01")


def _require_text(value: str, *, field_name: str) -> str:
    text = str(value or "").strip()

    if not text:
        raise DomainValidationError(
            f"{field_name} é obrigatório."
        )

    return text


def moment_from_milliseconds(raw: Any) -> datetime:
    """Converte epoch em milissegundos para instante com timezone."""

    try:
        milliseconds = int(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise DomainValidationError(
            f"Instante inválido: {raw!r}."
        ) from exc

    return datetime.fromtimestamp(
        milliseconds / 1000,
        tz=timezone.utc,
    )


def moment_from_seconds(raw: Any) -> datetime:
    """Converte epoch em segundos para instante com timezone.

    Existe porque a Gate.io publica `t` em segundos enquanto
    Binance, OKX, Bybit e KuCoin publicam em milissegundos.
    Alimentar `moment_from_milliseconds` com segundos devolve uma
    data de 1970 **sem erro nenhum**, e o intervalo derivado sai
    mil vezes menor — o que anualiza por 876.000 em vez de 1.095.
    Erro silencioso e plausível, então a unidade passou a ser
    declarada pela venue em vez de assumida.
    """

    try:
        seconds = int(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise DomainValidationError(
            f"Instante inválido: {raw!r}."
        ) from exc

    return datetime.fromtimestamp(
        seconds,
        tz=timezone.utc,
    )


@dataclass(frozen=True, slots=True)
class FundingRate:
    """Uma liquidação de funding, já ocorrida ou prevista."""

    venue_id: str
    instrument_id: str
    rate: Decimal
    funding_time: datetime
    interval_hours: Decimal | None = None
    mark_price: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "venue_id",
            _require_text(
                self.venue_id,
                field_name="venue_id",
            ).upper(),
        )

        object.__setattr__(
            self,
            "instrument_id",
            _require_text(
                self.instrument_id,
                field_name="instrument_id",
            ),
        )

        # Funding e legitimamente negativo quando o basis se
        # inverte: nada de ensure_non_negative aqui.
        object.__setattr__(
            self,
            "rate",
            to_decimal(self.rate, field_name="rate"),
        )

        if self.funding_time.tzinfo is None:
            raise DomainValidationError(
                "funding_time deve ter timezone."
            )

        if self.interval_hours is not None:
            interval = to_decimal(
                self.interval_hours,
                field_name="interval_hours",
            )

            if interval <= 0:
                raise DomainValidationError(
                    "interval_hours deve ser positivo."
                )

            object.__setattr__(self, "interval_hours", interval)

        if self.mark_price is not None:
            object.__setattr__(
                self,
                "mark_price",
                to_decimal(
                    self.mark_price,
                    field_name="mark_price",
                ),
            )

    def _require_interval(self) -> Decimal:
        if self.interval_hours is None:
            raise FundingIntervalUnknownError(
                f"Intervalo de funding desconhecido para "
                f"{self.venue_id}/{self.instrument_id}. O "
                "rendimento anualizado não pode ser calculado."
            )

        return self.interval_hours

    @property
    def per_day(self) -> Decimal:
        return (
            self.rate
            * HOURS_PER_DAY
            / self._require_interval()
        )

    @property
    def annualized(self) -> Decimal:
        return self.per_day * DAYS_PER_YEAR

    @property
    def annualized_percent(self) -> Decimal:
        return self.annualized * Decimal("100")

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "venue_id": self.venue_id,
            "instrument_id": self.instrument_id,
            "rate": str(self.rate),
            "funding_time": self.funding_time.isoformat(),
            "interval_hours": (
                str(self.interval_hours)
                if self.interval_hours is not None
                else None
            ),
            "mark_price": (
                str(self.mark_price)
                if self.mark_price is not None
                else None
            ),
        }

        if self.interval_hours is not None:
            payload["annualized_percent"] = str(
                self.annualized_percent
            )

        return payload


def derive_interval_hours(
    moments: Iterable[datetime],
) -> Decimal:
    """Deriva o intervalo a partir dos instantes de liquidação.

    Usa a mediana das diferenças, não a média: uma liquidação
    faltando no histórico produz um intervalo dobrado, e a média
    carregaria esse buraco para o resultado.

    Exige ao menos dois instantes. Com um só não há intervalo a
    derivar, e devolver um palpite seria pior que falhar.
    """

    ordered = sorted(
        moment for moment in moments if moment is not None
    )

    if len(ordered) < 2:
        raise FundingIntervalUnknownError(
            "São necessárias ao menos duas liquidações para "
            "derivar o intervalo de funding."
        )

    differences = sorted(
        Decimal(
            str(
                (later - earlier).total_seconds() * 1000
            )
        )
        / MILLISECONDS_PER_HOUR
        for earlier, later in zip(ordered, ordered[1:])
        if later > earlier
    )

    if not differences:
        raise FundingIntervalUnknownError(
            "Liquidações sem avanço de tempo: intervalo "
            "indeterminado."
        )

    middle = len(differences) // 2

    if len(differences) % 2:
        interval = differences[middle]
    else:
        interval = (
            differences[middle - 1] + differences[middle]
        ) / Decimal("2")

    # Absorve o jitter de milissegundos das venues.
    return interval.quantize(INTERVAL_QUANTUM)


@dataclass(frozen=True, slots=True)
class FundingSeries:
    """Histórico de funding de um instrumento numa venue."""

    venue_id: str
    instrument_id: str
    rates: tuple[FundingRate, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "venue_id",
            _require_text(
                self.venue_id,
                field_name="venue_id",
            ).upper(),
        )

        object.__setattr__(
            self,
            "instrument_id",
            _require_text(
                self.instrument_id,
                field_name="instrument_id",
            ),
        )

        # Ordem cronologica, sempre: as venues divergem entre si
        # sobre devolver do mais novo ou do mais antigo.
        object.__setattr__(
            self,
            "rates",
            tuple(
                sorted(
                    self.rates,
                    key=lambda item: item.funding_time,
                )
            ),
        )

    @property
    def sample_size(self) -> int:
        return len(self.rates)

    @property
    def interval_hours(self) -> Decimal:
        return derive_interval_hours(
            rate.funding_time for rate in self.rates
        )

    @property
    def latest(self) -> FundingRate | None:
        return self.rates[-1] if self.rates else None

    def _values(self) -> Sequence[Decimal]:
        return [rate.rate for rate in self.rates]

    @property
    def mean_rate(self) -> Decimal:
        """Estimador de rendimento: funding é aditivo."""

        values = self._values()

        if not values:
            raise DomainValidationError(
                "Série vazia não tem média."
            )

        return sum(values, Decimal("0")) / Decimal(
            len(values)
        )

    @property
    def median_rate(self) -> Decimal:
        """Descritor de regime, robusto a picos."""

        values = sorted(self._values())

        if not values:
            raise DomainValidationError(
                "Série vazia não tem mediana."
            )

        middle = len(values) // 2

        if len(values) % 2:
            return values[middle]

        return (
            values[middle - 1] + values[middle]
        ) / Decimal("2")

    def annualized_percent(
        self,
        *,
        use_median: bool = False,
    ) -> Decimal:
        """Anualiza a série. Por padrão pela média.

        `use_median=True` descreve o regime típico e **não** é
        estimador de rendimento: apagaria os picos, que são o
        único momento em que a estratégia compensa.
        """

        rate = (
            self.median_rate if use_median else self.mean_rate
        )

        per_day = rate * HOURS_PER_DAY / self.interval_hours

        return per_day * DAYS_PER_YEAR * Decimal("100")

    def days_to_recover(
        self,
        cost_ratio: DecimalInput,
    ) -> Decimal | None:
        """Dias para o funding pagar um custo de entrada e saída.

        `None` quando o funding médio não é positivo: a dívida
        nunca se paga, e devolver um número enorme sugeriria que
        bastaria esperar mais.
        """

        cost = to_decimal(cost_ratio, field_name="cost_ratio")

        if cost < 0:
            raise DomainValidationError(
                "cost_ratio não pode ser negativo."
            )

        per_day = (
            self.mean_rate
            * HOURS_PER_DAY
            / self.interval_hours
        )

        if per_day <= 0:
            return None

        return cost / per_day

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "venue_id": self.venue_id,
            "instrument_id": self.instrument_id,
            "sample_size": self.sample_size,
        }

        if not self.rates:
            return payload

        try:
            interval = self.interval_hours
        except FundingIntervalUnknownError as exc:
            payload["interval_error"] = str(exc)
            return payload

        payload.update(
            {
                "interval_hours": str(interval),
                "mean_rate": str(self.mean_rate),
                "median_rate": str(self.median_rate),
                "annualized_percent": str(
                    self.annualized_percent()
                ),
                "annualized_percent_median": str(
                    self.annualized_percent(use_median=True)
                ),
                "latest_rate": str(self.rates[-1].rate),
                "latest_funding_time": (
                    self.rates[-1].funding_time.isoformat()
                ),
            }
        )

        return payload
