"""Erros do domínio de arbitragem cripto.

Toda condição de incerteza deve virar erro explícito. O domínio é
fail-closed: na dúvida, a oportunidade não é executável.
"""


class CryptoArbitrageError(Exception):
    """Erro base do bounded context cripto."""


class DomainValidationError(CryptoArbitrageError):
    """Valor inválido para um modelo do domínio."""


class PrecisionError(DomainValidationError):
    """Uso de float onde apenas Decimal é aceito."""


class SymbolNormalizationError(CryptoArbitrageError):
    """Símbolo impossível de normalizar entre venues."""


class FeeUnknownError(CryptoArbitrageError):
    """Taxa efetiva desconhecida para o par consultado.

    Invariante 15 da seção 8 do CLAUDE.md: taxa desconhecida
    invalida a oportunidade.
    """


class FundingDataError(CryptoArbitrageError):
    """Dado de funding ausente, malformado ou incoerente."""


class FundingIntervalUnknownError(FundingDataError):
    """Não foi possível derivar o intervalo de funding.

    Mesma lógica de `FeeUnknownError`: nunca assumir um default.
    Nem todo perpétuo paga a cada oito horas, e supor oito onde
    são quatro subestima o rendimento anualizado pela metade —
    silenciosamente, que é o pior modo de errar.
    """


class StaleMarketDataError(CryptoArbitrageError):
    """Book além da idade máxima tolerada.

    Invariante 14 da seção 8 do CLAUDE.md: book stale não pode
    gerar ordem.
    """


class InsufficientDepthError(CryptoArbitrageError):
    """Profundidade insuficiente para a quantidade solicitada."""


class BookNotReadyError(CryptoArbitrageError):
    """Delta recebido antes do snapshot inicial.

    Aplicar delta sobre book vazio produziria um livro
    incompleto que parece válido.
    """


class SequenceGapError(CryptoArbitrageError):
    """Descontinuidade na sequência de updates do book.

    Um gap significa que ao menos um delta se perdeu. O book
    local deixa de refletir a venue e precisa de resync.
    """


class CorruptedBookError(CryptoArbitrageError):
    """Book local em estado impossível, como mercado cruzado.

    Indica que a aplicação de deltas divergiu da venue. Exige
    resync, nunca correção local.
    """


class ConnectorError(CryptoArbitrageError):
    """Falha genérica de conector."""


class TransportError(ConnectorError):
    """Falha de rede, timeout ou resposta ilegível."""


class RateLimitExceededError(ConnectorError):
    """Limite local de requisições atingido.

    Preventivo: evita chegar ao limite da venue, cuja punição
    costuma ser banimento temporário de IP.
    """


class VenueBannedError(ConnectorError):
    """A venue baniu o IP de origem.

    Distinto de `RateLimitExceededError`, que é local e
    preventivo, e de `TransportError`, que é falha genérica.
    Aqui a venue está respondendo normalmente e recusando por
    política — insistir piora.

    A Binance devolve `418` depois de ignorar `429`, e a
    documentação registra que os banimentos escalam de 2 minutos
    a 3 dias para reincidentes. `403` cobre a violação de WAF.
    Quando a resposta traz `Retry-After`, ele é o prazo até o
    banimento terminar, e é autoridade sobre qualquer default
    nosso.

    Observado em produção em 13/08/2026: o IP de saída do Render
    Free é compartilhado, e o banimento foi herdado sem que este
    projeto tivesse chegado perto de qualquer limite.
    """

    def __init__(
        self,
        message: str,
        *,
        venue_id: str = "",
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(message)

        self.venue_id = str(venue_id or "")
        self.retry_after_seconds = retry_after_seconds


class SynchronizationError(ConnectorError):
    """Não foi possível sincronizar o livro com a venue."""


class ConnectorAlreadyRegisteredError(ConnectorError):
    """Já existe conector registrado com o mesmo identificador."""


class ConnectorNotFoundError(ConnectorError):
    """Nenhum conector registrado para o identificador pedido."""


class ExecutionNotAuthorizedError(CryptoArbitrageError):
    """Tentativa de registrar ou usar capacidade de execução.

    A Fase 18 é read-only. Nenhum adapter de execução pode ser
    registrado, e nenhuma ordem pode ser submetida.
    """
