# A Resolução CMN 5.298, e a pergunta que este repositório nunca fez

**Achado externo, trazido do QuantumEdge em 15/08/2026.**

Este documento não descreve nada que o PredArb tenha construído. Ele
traz uma restrição que um projeto irmão mediu, pagou para descobrir, e
que **este repositório não menciona uma única vez em 3.079 linhas de
`CLAUDE.md`** — conferido por grep em 15/08/2026, para
`5.298`, `5298`, `CMN`, `geo-bloqueio` e `restrição de país`: zero
ocorrências.

O roadmap daqui termina em `canary real explicitamente autorizado`. É
por isso que a nota existe agora e não depois.

---

## 1. A regra

A **Resolução CMN 5.298**, publicada em **24/04/2026**, veda no Brasil

> a oferta e negociação de contratos derivativos baseados em eventos
> reais de temática esportiva, evento virtual de jogos online e evento
> real ou virtual de natureza política, eleitoral, social, cultural ou
> de entretenimento.

Isso é a categoria inteira de mercado preditivo.

**Não é lista de bloqueio — é proibição por categoria de produto.** Não
adianta procurar plataforma fora da lista: qualquer uma que sirva
brasileiros cai na mesma vedação. O Ministério da Fazenda e o BCB
tratam essas plataformas como exploração ilegal de aposta de quota
fixa; o governo bloqueou ao menos 27 delas e a Anatel derrubou o acesso
aos sites.

## 2. O que isso faz com os alvos que ainda constam aqui

O `CLAUDE.md` deste repositório cita **Polymarket e Kalshi** como
praças de arbitragem. Ambas estão fora de alcance do Brasil, e por
motivos distintos:

- **Polymarket** — o bloqueio ao Brasil **não é escolha comercial
  dela**; é cumprimento de determinação do BCB.
- **Kalshi** — é regulada pela CFTC, só Estados Unidos.

O QuantumEdge mediu o acesso a 12 plataformas: **0 operáveis**. A ADI
Predictstreet responde `country BR is restricted` no próprio endpoint
`/api/compliance/geo`.

## 3. A caçada que não vale repetir

Antes de descobrir a causa regulatória, o QuantumEdge mediu a
arbitragem de ponta a ponta. Os números, de 03/08/2026, sobre 19.357
instantes de produção:

| Degrau do funil | Instantes | |
|---|---:|---:|
| com livro nas duas pontas | 2.111 | 28% |
| fecham abaixo de 1 | 602 | 29% |
| sobram positivos após taxas | 139 | 23% |
| passam do lucro mínimo | 126 | 91% |
| **passam do retorno anual (10%)** | **0** | **0%** |

Arbitragem bruta existe. **As taxas matam 77% dela, e o piso de retorno
anual mata os 126 restantes, todos.**

O único par que sobrevivia a tudo rende **4,8% ao ano** — e tem perna
na Polymarket. Baixar o piso para 3% liberaria exatamente 1 par, o
mesmo, com a mesma perna bloqueada. O ganho operacional de afrouxar o
piso é **zero**, não "pequeno".

**Como aplicar:** se a arbitragem de mercado preditivo voltar à mesa,
ela está fechada por lei, não por falta de medição. Não vale propor
caçar mais plataformas nem tratar o geo-bloqueio como obstáculo técnico
a contornar.

### 3.1. E o maker — este foi medido em CRIPTO, e vale direto aqui

Separado de tudo acima, e sem nenhuma relação com mercado preditivo: o
QuantumEdge mediu market making em **Binance e Bybit** em 06/08/2026,
20 minutos por corrida. O resultado importa para este repositório
porque são as mesmas venues.

**Binance, 12 pares, dois processos em paralelo:**

|  | taxa 0,1% | taxa zero |
|---|---:|---:|
| lucro por volta completa | +0,08% | +0,37% |
| **por cotação postada** | **−0,808%** | **−0,829%** |

**Zerar a taxa não muda o resultado.** Quem cobra não é a taxa, é a
ponta que fica solta: 17 voltas a +0,236% somam +4,0pp; as 10 pontas
abertas a −2,87% somam **−28,7pp**. Uma perna aberta custa **doze
vezes** o que uma operação inteira ganha.

**Bybit confirma com outra amostra:** 87.435 observações, 82% de
fechamento, +0,001% contando só as completas, **−0,151% por cotação
postada**.

O ponto que transfere: **medir só as voltas que fecharam responde outra
pergunta.** Os dois números positivos acima ("por volta completa") são
verdadeiros e inúteis — a conta que decide é por cotação postada, com o
inventário órfão dentro dela. Se a Fase 31 ou qualquer coisa depois
dela medir preenchimento sem carregar a ponta não fechada no mesmo
número, vai encontrar lucro que não existe.

---

## 4. A pergunta em aberto, e é ela que importa aqui

**A CMN 5.298 não fala de perpétuo de cripto.** Ela trata de contratos
derivativos de *evento*. Nada neste documento afirma que ela alcança a
Fase 31.

O ponto é outro, e é específico deste repositório:

> A Fase 31 — descrita aqui como **"a primeira mecânica medida que
> fecha a conta"** — embolsa funding ficando **vendido no perpétuo** e
> comprado à vista. O próprio texto lista "liquidação da perna vendida"
> entre os riscos.
>
> Isso é **operar derivativo**, não operar à vista.

O QuantumEdge parou exatamente nessa fronteira, de propósito, e
escreveu o motivo no topo do módulo que coleta a mesma taxa:

> Ler o perpétuo é leitura pública. **Operar o perpétuo é outro
> produto**, e este projeto não opera nada. O sinal é lido do
> derivativo e aplicado à vista.

A base regulatória que sustenta o QuantumEdge é estreita e declarada:
**cripto à vista não está na CMN 5.298.** A frase não se estende
sozinha a derivativo de cripto oferecido por venue offshore a residente
no Brasil — esse é um regime diferente, com autoridade diferente, e a
resposta pode muito bem ser favorável. Mas é uma resposta que **ainda
não foi procurada neste repositório.**

**O que se recomenda, e só isso:** responder a pergunta antes do
`canary real`, não depois. O custo de respondê-la agora é uma consulta;
o custo de respondê-la depois é ter construído, aprovado e financiado
uma mecânica sobre uma perna que talvez não se possa carregar daqui.

## 5. O que este documento NÃO é

- **Não é parecer jurídico.** Nada aqui foi escrito por advogado.
- **Não afirma que a Fase 31 é vedada.** Afirma que a pergunta não
  consta de 3.079 linhas de documentação, num projeto cuja escada
  termina em capital real.
- **Não transfere o resultado direcional do QuantumEdge.** Aquele
  projeto testou financiamento extremo como sinal de *reversão* — outro
  mecanismo, não o cash-and-carry daqui. Conferido antes de escrever:
  não se aplica.

## 6. Um detalhe de medição que vale, esse sim, para o código daqui

O QuantumEdge coletou financiamento dos 40 perpétuos USDT mais líquidos
da Binance com dois anos de histórico e achou duas armadilhas que não
dão erro em lugar nenhum:

1. **O período de cobrança não é o mesmo em todo contrato.** Dos 40,
   **9 cobram de 4 em 4 horas** e 31 de 8 em 8, e há contrato que trocou
   de intervalo no meio da série. Um contrato de 4h a 0,01% paga o
   **dobro** por dia de um de 8h a 0,01% — e os dois números são
   `0,0001`. Anualizar assumindo 8h uniformes subestima esses nove pela
   metade.

   *Conferido:* LINK, DOGE e INJ — os três que o `CLAUDE.md` daqui
   destaca — são **todos de 8h**. A conta de vocês nesses pares não é
   afetada. O risco é no parser genérico, quando ele varrer o resto.

2. **Estar na base não é estar acima dela.** `3 × 0,0001` dá
   `0,00030000000000000003` em ponto flutuante, maior que um limiar de
   `0,0003`. E parado na base é o estado mais comum do mercado: **380
   das 2.190 cobranças do BTC em dois anos são exatamente `0,0001`**.
   Sem folga na comparação, a contagem de eventos extremos do
   QuantumEdge subiu de 177 para 467 — o contrato mais calmo virou
   extremo em centenas de dias.

Uma observação de mercado que corrobora a de vocês, medida
independentemente: **INJ estava a −2,81% ao ano** na Binance na janela
de dois anos, o que bate com a nota daqui de que "o INJ está assim nas
três venues agora". Funding alto é prêmio por risco, e o sinal troca de
lado.

---

## Procedência

Tudo em §1 a §3 foi medido no QuantumEdge (`C:\Projetos\QuantumEdge`)
entre 02/08 e 04/08/2026, com `run.py --backtest`, `--acesso` e
`--relatorio`. §6 foi medido em 15/08/2026 com `run.py --financiamento`
sobre 108.517 cobranças de 40 contratos.

A ausência de menção a CMN 5.298 neste repositório foi verificada por
grep em 15/08/2026, contra `CLAUDE.md` na revisão `af9b3ac`.
