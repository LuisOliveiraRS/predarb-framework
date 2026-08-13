"""Controles de risco do domínio cripto.

Módulo previsto na seção 11 do CLAUDE.md. Começa pelo circuit
breaker por venue, criado quando a Binance baniu o IP de saída em
produção e o coletor continuou insistindo — recuar diante de um
bloqueio é a primeira responsabilidade de risco que este domínio
precisou de fato.

Nada aqui autoriza execução. Estes controles só sabem negar.
"""
