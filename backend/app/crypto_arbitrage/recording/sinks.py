"""Destinos de gravação.

O sink é um Protocol para que o formato não fique preso ao meio.
A Fase 21A entrega apenas arquivo e memória; um destino em
Postgres pode entrar depois sem tocar em `format.py`.

O arquivo é aberto em modo append e com `newline="\\n"` explícito.
No Windows, o padrão do Python traduziria `\\n` para `\\r\\n` na
escrita, e a gravação deixaria de ser idêntica à feita em Linux —
o que quebraria a comparação byte a byte que sustenta o replay
reproduzível.
"""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Any, Protocol, runtime_checkable

from app.crypto_arbitrage.domain.errors import (
    DomainValidationError,
)
from app.crypto_arbitrage.recording.format import (
    RecordedCycle,
    RecordingHeader,
    dumps_line,
)


@runtime_checkable
class RecordingSink(Protocol):
    """Para onde os registros vão."""

    def write_header(self, header: RecordingHeader) -> None: ...

    def write_cycle(self, cycle: RecordedCycle) -> None: ...

    def close(self) -> None: ...


class NullSink:
    """Descarta tudo. É o default quando a gravação está desligada.

    Existe para que o caminho sem gravação não precise de `if`
    espalhado pelo serviço.
    """

    def __init__(self) -> None:
        self.headers = 0
        self.cycles = 0

    def write_header(self, header: RecordingHeader) -> None:
        self.headers += 1

    def write_cycle(self, cycle: RecordedCycle) -> None:
        self.cycles += 1

    def close(self) -> None:
        return None


class InMemorySink:
    """Guarda as linhas serializadas. Usado por testes.

    Guarda **as linhas**, não os objetos: assim os testes exercem
    a serialização de verdade em vez de comparar dataclasses
    consigo mesmas.
    """

    def __init__(self) -> None:
        self.lines: list[str] = []

    def write_header(self, header: RecordingHeader) -> None:
        self.lines.append(dumps_line(header.to_dict()))

    def write_cycle(self, cycle: RecordedCycle) -> None:
        self.lines.append(dumps_line(cycle.to_dict()))

    def close(self) -> None:
        return None

    @property
    def text(self) -> str:
        return "\n".join(self.lines) + ("\n" if self.lines else "")


class JsonlFileSink:
    """Uma linha JSON por registro, em arquivo.

    O arquivo é aberto na primeira escrita, não na construção:
    uma sessão que nunca grava ciclo nenhum não deve deixar
    arquivo vazio para trás.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        append: bool = False,
    ) -> None:
        self.path = Path(path)

        if not str(self.path.name).strip():
            raise DomainValidationError(
                "O caminho da gravação precisa de um arquivo."
            )

        self._append = bool(append)
        self._handle: Any = None
        self._lock = Lock()

    def _ensure_open(self) -> Any:
        if self._handle is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)

            self._handle = self.path.open(
                "a" if self._append else "w",
                encoding="utf-8",
                newline="\n",
            )

        return self._handle

    def write_header(self, header: RecordingHeader) -> None:
        self._write(dumps_line(header.to_dict()))

    def write_cycle(self, cycle: RecordedCycle) -> None:
        self._write(dumps_line(cycle.to_dict()))

    def _write(self, line: str) -> None:
        with self._lock:
            handle = self._ensure_open()
            handle.write(line)
            handle.write("\n")
            # Um processo que hiberna ou reinicia nao pode perder
            # o buffer: a gravacao existe justamente para
            # sobreviver ao ciclo.
            handle.flush()

    def close(self) -> None:
        with self._lock:
            if self._handle is not None:
                self._handle.close()
                self._handle = None


def read_recording(
    path: str | Path,
) -> tuple[RecordingHeader, tuple[RecordedCycle, ...]]:
    """Lê um arquivo gravado de volta ao domínio.

    Vive aqui, junto do sink de arquivo, porque é a operação
    inversa dele. O motor de replay da 21B consome isto.
    """

    from app.crypto_arbitrage.recording.format import (
        loads_line,
    )

    lines = [
        line
        for line in (
            Path(path)
            .read_text(encoding="utf-8")
            .splitlines()
        )
        if line.strip()
    ]

    if not lines:
        raise DomainValidationError(
            "Gravação vazia: falta ao menos o cabeçalho."
        )

    header = RecordingHeader.from_dict(loads_line(lines[0]))

    cycles = tuple(
        RecordedCycle.from_dict(loads_line(line))
        for line in lines[1:]
    )

    return (header, cycles)
