"""Funding de perpétuos e base spot-perp.

Fase 31. Existe por causa de uma medição, não de um palpite.

A Fase 21C mostrou que arbitragem espacial CEX-CEX é
estruturalmente inviável na configuração atual: o melhor edge
bruto medido em dezoito pares foi de 2,19 bps contra 40 bps de
custo — um vão de dezoito vezes que nenhum ajuste de parâmetro
fecha. Uma medição seguinte mostrou que pares menos líquidos são
**piores**, não melhores, porque a estratégia paga o spread nas
duas pernas.

Funding é outra mecânica. O edge espacial é um evento único; o
funding é um fluxo recorrente, e a diferença de unidade é o ponto:
1 bps a cada oito horas são cerca de 11% ao ano. Medido nas três
venues, o funding ficou entre −4,6% e +10,7% anualizados, e o
custo de entrada e saída se paga em dez a vinte e cinco dias.

Isto **não** é um endosso da estratégia. Sete por cento ao ano
está na faixa de aplicações sem risco de liquidação e sem capital
preso em corretora, e o excesso sobre elas é fino. O valor de
monitorar está nos **picos**: uma média de 7% não justifica montar
operação, um pico de 40% em euforia justifica, e picos duram
dias. Sem monitoração contínua eles passam despercebidos.

Nada aqui executa ordem, e nada aqui exige credencial: todos os
endpoints de funding usados são públicos.
"""
