"""Gravação de ciclos do scanner, para replay e backtesting.

Fase 21A. Grava o que cada ciclo viu — os books de cada venue — e
o relatório que aquele ciclo produziu.

A redundância é deliberada: o relatório é derivável dos books, e é
justamente por isso que gravá-lo serve de verificação. O replay
recalcula a partir dos books e o resultado precisa bater com o
relatório gravado. Divergência significa que ou o motor mudou de
comportamento ou a gravação perdeu informação, e nos dois casos
queremos saber.

Nada aqui toca rede, banco ou execução.
"""
