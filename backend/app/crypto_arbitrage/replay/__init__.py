"""Replay determinístico de ciclos gravados.

Fase 21B. Reexecuta o `CexCexScanner` sobre os books gravados e
compara o resultado com o relatório que aquele ciclo produziu.

O valor não está em recalcular: está em **discordar**. Um replay
que reproduz tudo confirma que o motor é determinístico e que a
gravação é completa; um que diverge aponta exatamente onde o
comportamento mudou. É a rede de segurança que permite mexer no
cálculo de lucratividade sem apostar.

Nada aqui toca rede.
"""
