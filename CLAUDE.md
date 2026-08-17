# CLAUDE.md — Contexto Mestre do PredArb Framework

> Coloque este arquivo na raiz de `C:\predarb-framework` para servir como contexto principal do Claude Code no VSCode.
>
> Data do contexto: 15/08/2026.
>
> Estado: a Fase 20 está **inteira em produção**, nos quatro incrementos. As Fases 18 a 20C chegaram lá em **03/08/2026**, no push que sincronizou `main` com `origin/main`; a 20D foi merjada na `main` em **04/08/2026** pelo commit `b6b5002` e o push subsequente a implantou. O coletor cripto tem job de scheduler e API, **desligados por default e ligados em produção desde 12/08/2026**. Continua Paper e somente leitura: nenhuma flag de execução foi tocada.
>
> A pendência de segurança da seção 4 foi **fechada em 02/08/2026**: a autenticação passou a ser exigida em produção.
>
> Em **12/08/2026** foram fechadas as três pendências sem fase: os dois defeitos de experiência de login da seção 4 e a exposição pública de `/docs`, `/redoc` e `/openapi.json`. Merjadas na `main` pelo commit `2ccfa3f` e implantadas no push seguinte.
>
> Em **13/08/2026** foi corrigido o defeito de event loop que a ativação do scanner cripto revelou, merjado pelo commit `54fd4e2`. Em seguida, o mesmo dia trouxe um segundo achado — a Binance baniu o IP compartilhado do Render com `HTTP 418` — e a resposta foi o **circuit breaker por venue**, merjado pelo commit `f3dc549`.
>
> Em **14/08/2026** a Fase 21 foi feita inteira e está **toda merjada**: **21A** (formato e gravação) e **21B** (replay determinístico) pelo commit `3f19507`, e **21C** (fricção, margem e persistência) pelo `27b38d0`. São **1184 testes aprovados**, mais 11 de integração.
>
> Em seguida, duas medições feitas com a 21C recém-pronta **redirecionaram o roadmap**, e estão registradas na seção 5. A arbitragem espacial CEX-CEX é estruturalmente inviável — 2,19 bps de edge no melhor de dezoito pares contra 40 bps de custo — e pares menos líquidos são piores, não melhores. Funding é a primeira mecânica medida que fecha a conta.
>
> Daí a **Fase 31**, acrescentada fora da ordem: monitor de funding e base. Os três incrementos — **31A** domínio e parsers, **31B** coletor e API, **31C** painel — foram merjados juntos na `main` pelo commit `a2bb55f`. O monitor vem **desligado por default** e foi **ligado em produção em 15/08/2026**, com cinco pares e somente leitura — ver a validação na seção 5.
>
> Em **15/08/2026**, o pré-voo de ligar o funding revelou o defeito do limitador de taxa local, corrigido e merjado pelo commit `8ba6ff5`.
>
> Em **16/08/2026** veio a **Fase 22A**, fora da ordem: funding público de Gate.io e KuCoin, para o carrego que o usuário escolheu operar. Ela revelou uma conversão silenciosa de `float` que estava latente no parser desde a 31A. São **1305 testes aprovados**, mais 34 de integração. Merjada na `main` pelo commit `726a219`.
>
> **Tudo acima está em produção desde 15/08/2026**, quando `main` foi empurrada com autorização explícita e voltou a ficar sincronizada com `origin/main`. Até esse push, a correção do limitador estava merjada localmente mas **não implantada** — ver a seção 3, porque a lição vale mais que o incidente.

---

## 1. Regras obrigatórias para o Claude Code

Antes de alterar qualquer arquivo:

1. Leia este documento inteiro.
2. Execute `git status --short --branch` e revise o diff atual.
3. Preserve integralmente as alterações não commitadas da Fase 17.
4. Não execute `git commit`, `push`, `merge`, `tag`, `deploy`, `stash`, `reset` ou descarte sem autorização explícita do usuário.
5. Não sobrescreva arquivos completos sem comparar a versão atual.
6. Faça uma alteração útil por vez e rode testes focados.
7. Rode a suíte completa somente em marcos relevantes, evitando repetições.
8. Nunca solicite, imprima ou registre senhas, API secrets, private keys, seed phrases, códigos TOTP, JWTs, service-role keys ou URLs de banco com senha.
9. Não habilite execução financeira automaticamente.
10. Todo erro, timeout, dado stale, divergência ou incerteza deve impedir execução: o sistema é fail-closed.
11. O ambiente principal é Windows PowerShell.
12. Use o Python da virtualenv explicitamente:

```powershell
C:\predarb-framework\backend\.venv\Scripts\python.exe
```

---

## 2. Resumo executivo

O PredArb Framework é uma plataforma FastAPI modular para detectar, acompanhar e futuramente executar estratégias de arbitragem.

A base atual já possui:

- arquitetura de conectores;
- event bus;
- scheduler APScheduler;
- persistência SQLAlchemy/Supabase;
- simulador Paper;
- Shadow Runtime;
- APIs REST;
- dashboard web autenticado;
- autenticação Supabase com MFA/TOTP;
- dados reais públicos de Polymarket e Kalshi;
- radar de oportunidades;
- tendências e histórico;
- cache, single-flight e persistência de observações;
- coletor automático em segundo plano implementado localmente na Fase 17;
- proteções contra execução financeira acidental.

A nova missão é acrescentar um domínio separado de arbitragem de criptoativos entre CEX, DEX e Web3. A evolução deve seguir esta ordem:

```text
dados públicos
-> normalização
-> livros em tempo real
-> cálculo líquido
-> Paper
-> replay/backtest
-> contas privadas read-only
-> testnet
-> canary real explicitamente autorizado
-> expansão gradual
```

O sistema não deve prometer lucro. Diferenças aparentes podem desaparecer por taxas, slippage, profundidade insuficiente, latência, gas, MEV, fills parciais, falhas de API, risco de contraparte e movimentos de mercado.

---

## 3. Repositório e estado atual

### Caminhos

```text
Raiz:     C:\predarb-framework
Backend:  C:\predarb-framework\backend
Venv:     C:\predarb-framework\backend\.venv
Python:   C:\predarb-framework\backend\.venv\Scripts\python.exe
```

### Branch atual

```text
main
```

Todas as branches de feature já foram merjadas. Merges recentes, **todos implantados e verificados em produção**:

- `feature/auth-ux-and-docs-hardening`, das três pendências sem fase — merge `2ccfa3f` em 12/08/2026;
- `fix/crypto-scanner-event-loop`, da correção do event loop do coletor cripto — merge `54fd4e2` em 13/08/2026;
- `feature/venue-circuit-breaker`, do recuo diante do banimento de IP da Binance — merge `f3dc549` em 13/08/2026;
- `feature/phase-21b-deterministic-replay`, com as Fases 21A e 21B juntas — merge `3f19507` em 14/08/2026;
- `feature/phase-21c-friction-and-margin`, que fecha a Fase 21 — merge `27b38d0` em 14/08/2026;
- `feature/phase-31c-funding-panel`, com a Fase 31 inteira — merge `a2bb55f` em 15/08/2026;
- `fix/funding-rate-limit-wait`, do defeito achado no pré-voo do funding — merge `8ba6ff5` em 15/08/2026;
- `feature/phase-22a-gate-kucoin-funding`, com o funding público de Gate.io e KuCoin — merge `726a219` em 16/08/2026.

Atenção ao ler esta lista: os dois últimos itens **não** foram implantados pelo push imediatamente seguinte. Ficaram cinco commits parados na `main` local até 15/08/2026, e a redação anterior desta seção — "todos implantados pelo push seguinte" — afirmava o contrário. Merjar e implantar são eventos distintos, e esta lista só registra o primeiro.

As três fases 31A, 31B e 31C foram seguradas fora da `main` até estarem as três prontas, pelo mesmo motivo das 21A/21B: o payload do snapshot só foi exercitado de verdade quando o painel o consumiu.

As 21A e 21B foram seguradas fora da `main` até estarem as duas prontas, de propósito: o formato da 21A só passou por um consumidor de verdade quando a 21B o reproduziu, e merjar antes seria congelar um formato ainda não exercido.

Confira sempre com `git status --short --branch` antes de confiar neste campo: ele já ficou defasado **cinco** vezes. A penúltima foi descoberta em 05/08/2026, quando o documento ainda apontava `feature/phase-20d-crypto-dashboard` como branch atual e afirmava que a 20D não tinha merge nem deploy, um dia depois de ambos terem acontecido.

**`main` e `origin/main` estão sincronizados desde 15/08/2026.**

Ficaram divergentes duas vezes, e a segunda foi pior que a primeira:

- entre **05/08 e 12/08**, por dois commits de documentação, `6a8dc6a` e `f794706` — justamente os que corrigiam o total de testes e registravam a 20D. Quem clonasse `origin/main` naquela semana lia a versão anterior, com o total errado e a 20D descrita como não merjada. Empurrados em 12/08/2026 com autorização explícita;
- em **15/08**, por **cinco** commits, e desta vez não era só documentação. O merge `8ba6ff5`, da correção do limitador de taxa, ficou parado na `main` local enquanto este documento já afirmava — no cabeçalho, na lista de merges e na seção 5 — que a correção estava pronta. Produção seguia com o `HttpxRestTransport` que *recusa* a requisição quando o balde local nega, ou seja, com o defeito que perderia duas séries por ciclo em silêncio. Descoberto e empurrado em 15/08/2026 com autorização explícita.

A diferença entre as duas ocorrências é a que interessa. Documentação defasada engana quem lê; **código não empurrado engana quem mede**. O documento descrevia um comportamento que produção não tinha, e a única razão de isso não ter causado dano é que o monitor de funding estava desligado — se o pré-voo tivesse seguido para a ativação sem conferir o `git status`, o defeito teria sido reproduzido em produção **depois** de já constar como corrigido aqui.

Lição que já se repetiu, agora nos dois sentidos e nos dois tipos de conteúdo: **um merge na `main` só está terminado quando este documento é atualizado no mesmo movimento — e nem o merge nem o commit que atualiza o documento estão terminados enquanto não sobem.** Como o push é deploy, o intervalo entre merjar e empurrar é uma janela em que produção e documentação discordam, e quem abrir a próxima sessão parte da versão errada. Corrigir o documento localmente e não empurrar produz exatamente o mesmo efeito.

Corolário prático, que é o que de fato pegou o problema desta vez: **`git status --short --branch` responde `ahead N`, e esse número é a primeira coisa a olhar numa sessão nova** — antes de confiar em qualquer afirmação deste documento sobre o que está em produção.

### Base conhecida

```text
574d383
```

Esse commit corresponde ao merge da correção de isolamento do banco de observações da Fase 16.

### Commits da Fase 17

A Fase 17 foi merjada na `main` pelo PR #16 e tagueada.

```text
823d84f Merge pull request #16
        tag phase-17-background-radar-collector

0b649a3 chore: version the env template and document phase 16/17 settings
f65d2ba docs: sync CLAUDE.md with real phase 17 state
a556744 feat: throttle external radar force refresh and require auth
78d0fef feat: collect real opportunity radar in background
```

Total do PR: 16 arquivos, +3945/−94.

O arquivo `CLAUDE_CODE_PROMPT_INICIAL.txt` permanece fora do versionamento: duplica a seção 30 deste documento e tende a divergir dela.

### Última validação completa

```text
1290 passed, 20 deselected, 2 warnings in 164.41s   (15/08/2026, antes do push)
git diff --check: aprovado
node --check auth.js: sintaxe aprovada
node --check dashboard.js: sintaxe aprovada
auditoria de flags financeiras: nenhuma ocorrência True em app/
varredura de segredos no diff: nenhum indício
integração: 20 disponíveis (10 de venue smoke, 1 de event loop, 9 de funding)
```

O teste instável de `test_paper_certification_assurance_gate_history_runtime.py` passou nesta execução.

#### Verificação em produção logo após o push de 15/08/2026

```text
GET /health                     200  {"status":"healthy","version":"0.1.0"}
GET /auth/config                200  enabled=true  dashboard_required=true
GET /rota-inexistente-controle  404  (controle)
GET /crypto/scanner/status      401
GET /crypto/funding/status      401
GET /crypto/funding/snapshot    401
GET /docs                       404  (API_DOCS_ENABLED=false)

coletor da Fase 17   cycles 1 -> 15 em 14 min, 0 falhas, READY
flags                read_only=true; execution_authorized,
                     financial_execution e order_submission_available false
```

O par **`404` no controle e `401` nos endpoints cripto** é a evidência que importa, pela razão registrada no bloco da Fase 20C: prova que as rotas existem **e** que a autenticação do roteador não virou no-op. Um `401` isolado não prova nada sem o controle ao lado.

Os endpoints de funding devolverem `401`, e não `404`, é a confirmação de que a Fase 31B subiu — as rotas passaram a existir em produção neste push.

A progressão `cycles 1 -> 15` em catorze minutos, com o intervalo de 60 s, é o que prova que o processo novo subiu e ficou estável. O contador em `1` logo após o push é o reinício do deploy, não hibernação: o `/health` respondeu `200` imediatamente antes, então o serviço já estava acordado.

Evolução: 688 antes da Fase 18, 752 depois dela, 799 com a 19A, 840 com a 19B, 880 com a 19C1, 912 com a 19C2, 939 com a 20A, 965 com a 20B, 981 com a 20C, 996 com o painel da 20D, 997 com o teste de cache-busting que veio logo atrás no commit `5c4e89d`, 1027 com os 30 testes das pendências sem fase de 12/08/2026, 1039 com os 12 da correção do event loop, 1080 com os 41 do circuit breaker por venue, ambos em 13/08/2026, 1121 com os 41 da Fase 21A, 1148 com os 27 da 21B, 1184 com os 36 da 21C 1223 com os 39 da Fase 31A, em 14/08/2026, 1266 com os 43 da 31B, 1282 com os 16 da 31C e **1290** com os 8 da espera no limitador local, todas em 15/08/2026. Mais **20** de integracao, fora da suite padrao: 10 de venue smoke, 1 de event loop e 9 de funding.

Se a suíte completa abortar com `MemoryError` durante a coleta, o problema é a máquina, não o código. Rodar em lotes contorna:

```powershell
# 107 arquivos divididos em 4 lotes evitam importar tudo de uma vez
Get-ChildItem tests\test_*.py | Sort-Object Name
```

O total esperado é **1290**, com 20 deselected.

Esse número já esteve errado duas vezes, das duas por motivos diferentes. Até 05/08/2026 este parágrafo dizia 981, contradizendo o bloco de validação três parágrafos acima, que dizia 996. E o próprio 996 estava defasado: a suíte rodada em 05/08/2026 devolveu 997, porque o commit `5c4e89d` acrescentou um teste ao arquivo da 20D **depois** de o total ter sido registrado.

Daí a regra: quem fecha uma fase anota o total; quem faz o commit de correção seguinte precisa anotar de novo.

### Teste instável conhecido

```text
tests/test_paper_certification_assurance_gate_history_runtime.py
    ::test_runtime_processes_periodic_cycles
```

Falha intermitentemente na suíte completa e passa isolado. A causa está no próprio teste, não no código: ele inicia um runtime com `interval_seconds=0.02`, dorme `0.08` e exige ao menos dois ciclos. Sob carga da suíte inteira, o event loop nem sempre entrega quatro janelas de 20 ms.

Observado em 02/08/2026 durante a Fase 19C1, com nova execução passando em seguida. **Não é regressão** — nenhum arquivo de `paper/` foi tocado pelas fases 18 e 19. Se falhar, reexecute antes de investigar. A correção adequada seria substituir o tempo de parede por relógio controlado, como fizeram `rate_limiter.py` e `backoff.py`.

Warnings conhecidos:

1. StarletteDeprecationWarning no TestClient/httpx.
2. InsecureKeyLengthWarning em teste negativo de JWT da Fase 13B.

Não são regressões da Fase 17.

Ao atualizar este documento, confira o estado real com `git status --short --branch`, `git log --oneline` e a contagem de testes antes de reescrever esta seção. Ela já ficou defasada uma vez.

---

## 4. Produção atual

### Backend e dashboard

```text
https://predarb-framework.onrender.com
https://predarb-framework.onrender.com/dashboard
```

Hospedagem: Render Free.

#### Auto-deploy: `push` em `main` é deploy

O serviço está com **Auto-Deploy ligado, on commit, no branch `main`**. Confirmado em 03/08/2026.

Consequência que não se enxerga pelo repositório: **não existe `render.yaml` versionado**, a configuração vive só no painel do Render, e portanto nada no código revela esse acoplamento. `git push origin main` **é** um deploy de produção. A regra 4 da seção 1 trata `push` e `deploy` como autorizações separadas — com essa configuração, autorizar um autoriza o outro, e isso precisa ser dito na hora de pedir autorização.

Para salvar commits sem deployar, empurre para uma branch de feature.

#### Deploy das Fases 18 a 20C — 03/08/2026

O push que sincronizou `main` levou todo o domínio cripto a produção. Validação logo após:

```text
GET /health                  200  {"status":"healthy","version":"0.1.0"}
GET /auth/config             200  enabled=true  dashboard_required=true
GET /crypto/scanner/status   404 antes -> 401 depois
GET /rota-inexistente        404  (controle)
coletor da Fase 17           29 cycles / 29 successes / 0 failures / READY
flags financeiras            todas false
```

O par **`404` na rota inexistente e `401` no endpoint cripto** é a evidência que importa: prova que a rota existe **e** que a autenticação do roteador não virou no-op — exatamente a falha da Fase 14/17 que a 20C se propôs a evitar. Um `401` isolado não provaria nada sem o controle ao lado.

O coletor da Fase 17 atravessou o deploy sem falha. O scanner cripto permanece desligado: `CRYPTO_SCANNER_ENABLED` não está definido no ambiente, e o default é `false`.

Armadilha de diagnóstico: contadores como `cycles` são de memória e zeram no restart, então servem para estimar o uptime do processo — mas o `WebFetch` **cacheia por URL durante 15 minutos**, e reconsultar a mesma URL devolve a resposta antiga. Varie a query string ao comparar antes e depois de um deploy.

Consequências:

- o processo pode dormir ou reiniciar;
- memória e cache são locais ao processo;
- persistência Supabase deve sobreviver aos reinícios;
- não assumir coordenação distribuída entre múltiplos workers.

Um reinício zera a memória: `history_points` volta a `0` e o snapshot volta a `WARMING_UP` até o primeiro ciclo do coletor. Isso é esperado. O histórico persistente é reidratado do banco dedicado.

#### Deploy da Fase 20D — 04/08/2026

O merge `b6b5002` entrou na `main` em 04/08/2026 às 18:08 e o push seguinte implantou o painel do scanner cripto. Verificado em produção em 05/08/2026:

```text
GET /health                    200  {"status":"healthy","version":"0.1.0"}
GET /auth/config               200  enabled=true  dashboard_required=true
GET /crypto/scanner/status     401  (autenticacao do roteador ativa)
GET /rota-inexistente          404  (controle)
GET /dashboard                 200  HTML com crypto-scanner e
                                    crypto-scanner-alerts
GET /static/js/dashboard.js    200  44 KB, contem cryptoScannerState
                                    e /crypto/scanner/snapshot
flags financeiras              todas false, read_only=true
```

O scanner cripto estava desligado nessa data. Foi **ligado em 12/08/2026** com `CRYPTO_SCANNER_ENABLED=true` definido no painel do Render — ver o bloco da Fase 20B na seção 5, incluindo o defeito de event loop que a ativação revelou.

#### O serviço hiberna, e o primeiro acesso falha com `503`

Descoberto em 05/08/2026. Depois de um período ocioso, o Render Free derruba o processo, e as primeiras requisições devolvem **`503` com `Retry-After: 5`** — não `502`, não timeout. É o cold start, não indisponibilidade real: uma segunda chamada, alguns segundos depois, responde `200`.

Duas consequências práticas:

- **`503` sozinho não é evidência de deploy quebrado.** Antes de investigar, acorde o serviço com uma chamada a `/health` e repita.
- **Logo após o cold start o coletor mostra `cycles=0` e `last_status=IDLE`.** Isso não contradiz a seção 25, que exige `cycles >= 1`: o critério vale para processo já aquecido. O primeiro ciclo entra dentro do intervalo configurado, 60 s.

O `WebFetch` não serve para acordar o serviço — ele devolve o corpo vazio no `503` e ainda **cacheia a resposta por 15 minutos por URL**, então a repetição imediata devolve o mesmo erro. Use `Invoke-WebRequest` com timeout folgado, ou varie a query string a cada tentativa.

##### O processo é reciclado sempre que o tráfego para — medido em 16/08/2026

A frase acima, "depois de um período ocioso", ficou vaga por um ano de uso e custou um falso alarme. O comportamento foi medido:

```text
02:13 UTC   cycles=0  last_started_at=null   (processo recem-nascido)
03:01 UTC   cycles=3  READY                  (outro processo, iniciado ~02:58)
```

Entre as duas observações não houve tráfego, e o contador não avançou de 0 para 45 como um processo contínuo faria. **Job interno não segura o serviço acordado**: a hibernação do Render Free olha tráfego HTTP de entrada, e o APScheduler rodando lá dentro não conta.

Com tráfego contínuo, a cada 20 s, o coletor se comporta perfeitamente:

```text
03:01:24  cycles=3  READY   last_started_at 03:01:02
03:02:06  cycles=4  READY                   03:02:02
03:03:16  cycles=5  READY                   03:03:02
03:04:21  cycles=6  READY                   03:04:02
03:05:21  cycles=7  READY                   03:05:02
03:06:06  cycles=8  RUNNING                 03:06:02
```

Um ciclo por minuto, no segundo `:02` cravado, zero falhas. **`cycles=0` com `last_started_at=null` não é defeito e não é regressão** — é processo com menos de um intervalo de vida. Antes de investigar scheduler, sustente tráfego por três minutos e reamostre; foi o que descartou a hipótese de regressão em 16/08/2026.

A consequência séria disso está na Fase 31B, na seção 5: um coletor cujo intervalo se aproxima da janela de hibernação quase nunca chega a rodar.

##### Sonda isolada não vale como evidência neste host

Na mesma medição, **2 de 10 requisições falharam na conexão** — sem resposta alguma, nem `503` —, com o serviço comprovadamente de pé nas amostras vizinhas, um minuto antes e um minuto depois.

Vinte por cento de falha transitória. Isso amplia a regra do `503`: qualquer diagnóstico em produção precisa de **amostra repetida**, porque aqui nem chegar a haver resposta é evento comum. Uma sonda solitária que falha não significa nada.

### Autenticação em produção — ATIVA desde 02/08/2026

A autenticação da Fase 13B passou a ser **exigida** no ambiente do Render. Estado verificado em 02/08/2026:

```text
GET /auth/config          -> enabled=true  dashboard_required=true

exigem credencial (401 sem sessao valida):
    /dashboard/api/*                     inclui /status e /health do dashboard
    /router/*
    /real-markets/radar/opportunities
    /auth/me

publicos por projeto (200):
    /dashboard   /login   /health
    /real-markets/radar/snapshot
    /real-markets/radar/collector/status
    /docs   /openapi.json
```

Variáveis que ativam o comportamento, ambas necessárias:

```text
AUTH_ENABLED=true
AUTH_REQUIRED_FOR_DASHBOARD=true
```

Rollback de qualquer etapa: `AUTH_REQUIRED_FOR_DASHBOARD=false` reabre o acesso preservando o resto; `AUTH_ENABLED=false` desliga o subsistema inteiro. Nenhum dos dois afeta o coletor da Fase 17, confirmado em produção.

#### Como verificar — e como NÃO verificar

Use `GET /auth/config`. Ele é público, não expõe segredo nenhum e devolve `enabled` e `dashboard_required` lidos direto do `settings`. Foi a ferramenta que resolveu o diagnóstico de 02/08/2026 e deve ser o primeiro comando de qualquer investigação de autenticação.

**Não use `GET /dashboard` como evidência.** A rota HTML em `dashboard/router.py:39` não tem dependência de autenticação por projeto — serve apenas o shell, e os dados vêm de `/dashboard/api/*`, esses sim protegidos. `/dashboard` responde 200 com ou sem autenticação exigida. A versão anterior desta seção tratava esse 200 como sintoma do problema, o que é incorreto e induz a concluir erradamente que a ativação falhou.

O teste válido de fechamento é `/dashboard/api/status` responder 401 sem credencial.

#### Pré-requisitos de boot

Validados em `settings.py:272-329`. Qualquer um faltando impede a aplicação de subir:

- `SUPABASE_URL` preenchida e começando com `https://` fora de DEBUG;
- `SUPABASE_PUBLISHABLE_KEY` preenchida (é a chave pública; a service-role nunca entra aqui);
- `SUPABASE_JWT_AUDIENCE` não vazia, default `authenticated`;
- `AUTH_COOKIE_SECURE=true` fora de DEBUG;
- `SUPABASE_JWKS_CACHE_TTL_SECONDS` entre 60 e 600.

Detalhe que custou tempo: esse bloco inteiro está dentro de `if self.AUTH_ENABLED:`. Com a flag falsa, `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` **nunca são checadas**. Um boot bem-sucedido com `AUTH_ENABLED=false` não diz absolutamente nada sobre a validade dessas variáveis.

Um boot recusado por erro de validação **não derruba produção**: o Render mantém o deploy anterior servindo. Confirmado em 02/08/2026.

#### Armadilha do prefixo NEXT_PUBLIC_

O painel do Supabase exibe os snippets de configuração no formato do Next.js, com prefixo `NEXT_PUBLIC_`. Este backend é FastAPI e **não** usa prefixo: `settings.py:138-143` declara `SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)`.

Consequências:

- `case_sensitive=False` — maiúsculas/minúsculas não importam;
- não há `env_prefix` — o nome é literal;
- **`extra="ignore"` descarta em silêncio** qualquer variável cujo nome não corresponda a um campo declarado.

Variáveis nomeadas `NEXT_PUBLIC_SUPABASE_URL` e `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` aparecem corretamente configuradas no painel do Render e chegam vazias ao processo, sem aviso algum. Os nomes corretos são `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY`. O mesmo vale para qualquer espaço invisível no nome da chave.

Sintoma correspondente no boot:

```text
ValidationError: AUTH_ENABLED exige SUPABASE_URL.
```

#### Sobre o MFA

`require_dashboard_user` chama `user.require_mfa()`, e `has_mfa` é `aal == "aal2"` (`auth/models.py:45`) — propriedade **da sessão**, não do cadastro. Ter o fator TOTP inscrito não basta: o login precisa efetivamente elevar a sessão a `aal2`.

Não há risco de deadlock de inscrição. `mfa_router.py:18` usa `require_authenticated_user`, que apenas autentica e **não** exige MFA (`dependencies.py:139-148`). Uma sessão em `aal1` consegue acessar `/auth/mfa/*` para inscrever e verificar o fator, e `mfa_router.py:35` reemite os cookies já elevados.

O frontend também cobre o caso: `session.js:196` detecta sessão sem MFA e redireciona para `/mfa` em vez de morrer num 403.

### Defeitos conhecidos da experiência de autenticação — CORRIGIDOS em 12/08/2026

Levantados em 02/08/2026 durante a ativação. Ambos eram de código, não de configuração, e ficaram sete dias em aberto sem fase atribuída. Corrigidos em 12/08/2026 na branch `feature/auth-ux-and-docs-hardening`, junto do fechamento de `/docs`.

O diagnóstico original fica registrado abaixo, com a correção anotada em cada um: o raciocínio que levou ao defeito é mais útil que o commit que o apagou.

#### 1. A Etapa 1 do rollout em duas etapas é inexecutável

`auth.js:79-88`:

```javascript
async function checkExistingSession(config) {
    if (
        !config.enabled ||
        !config.dashboard_required
    ) {
        window.location.replace(
            config.after_login_path || "/dashboard"
        );
        return true;
    }
```

Com `enabled=true` e `dashboard_required=false` — exatamente o estado intermediário que a ativação em duas etapas propunha — a página de login expulsa o usuário para o dashboard antes de renderizar o formulário. É o único estado em que **não se consegue fazer login pela interface**.

Isso invalida o propósito da Etapa 1, que era validar credenciais e MFA antes de fechar o acesso. Na prática o rollout precisa ir direto ao estado final, porque é `dashboard_required=true` que destrava o formulário. O risco disso é baixo e reversível: o rollback é uma variável de ambiente.

**Corrigido em 12/08/2026.** A guarda passou a testar apenas `!config.enabled`; `dashboard_required` saiu da condição. Com `enabled=true` e `dashboard_required=false` a página segue para `/auth/me`: sessão válida ainda redireciona (e ainda desvia para `/mfa` quando falta AAL2), sessão ausente renderiza o formulário. A Etapa 1 passou a ser executável, e o rollout em duas etapas voltou a fazer sentido.

O teste que trava isso compara **código com código**: a asserção `"dashboard_required" not in guard` roda sobre o bloco com as linhas de comentário removidas, porque o comentário que explica a correção cita justamente o termo proibido. Sem esse filtro o teste falha por causa da própria documentação — foi o que aconteceu na primeira execução.

#### 2. Uma única mensagem para causas distintas

`session_client.py:62-65` colapsa **400, 401 e 403** do Supabase em `InvalidCredentialsError`:

```python
if response.status_code in {400, 401, 403}:
    raise InvalidCredentialsError("E-mail ou senha invalidos.")
```

E `router.py:144-160` mapeia `InvalidCredentialsError`, `InvalidAccessTokenError` e `SessionRefreshError` todos para `Credenciais ou sessao invalidas.`

Ou seja, a mesma frase na tela pode significar:

- senha ou e-mail errados;
- chave de API rejeitada pelo Supabase;
- e-mail não confirmado;
- token válido na emissão mas reprovado na verificação (issuer, audience, algoritmo, JWKS).

O login tem duas etapas internas (`router.py:190-200`): `password_login` e, em seguida, `authenticate(access_token)`. As duas falham com texto idêntico, o que torna impossível distinguir "senha errada" de "token rejeitado" pela interface.

**Corrigido em 12/08/2026**, pelo caminho previsto: a mensagem ao usuário continua idêntica — deliberadamente, porque distinguir "senha errada" de "e-mail inexistente" na tela ajuda quem enumera contas — e a causa real passou a ir para o log.

O que ficou registrado:

- `session_client.py` loga o `status_code` e os rótulos de erro do próprio Supabase (`error`, `error_code`, `error_description`, `msg`), truncados em 120 caracteres. `_provider_error_context` lê uma **lista fixa** de campos, então um corpo de resposta que traga `password` ou `access_token` não é copiado para o log por acidente. Há teste com esses dois campos no payload provando que não aparecem;
- o e-mail entra mascarado por `mask_email`, no formato `o***@predarb.com`. Identifica a tentativa sem publicar o endereço;
- `_translate_auth_error` passou a receber `stage` e a logar o **tipo** da exceção. As três que colapsavam na mesma resposta — `InvalidCredentialsError`, `InvalidAccessTokenError` e `SessionRefreshError` — continuam devolvendo `401` com o mesmo texto, mas agora saem separadas no log;
- `login()` foi partido em dois `try`, com os estágios `password_login` e `access_token_verification`. É a divisão que a técnica do `last_sign_in_at` fazia manualmente: agora o log responde direto qual das duas etapas falhou, sem consultar o banco.

Os estágios em uso são `password_login`, `access_token_verification` e `refresh_session`.

Isso não torna a técnica do `last_sign_in_at` obsoleta — ela continua útil quando não se tem acesso ao log do Render, e continua com a ressalva de que magic link e link de recuperação também avançam o campo.

Técnica de diagnóstico que funcionou, para reuso futuro: comparar `auth.users.last_sign_in_at` antes e depois da tentativa de login. Esse campo só avança quando a **primeira** etapa tem sucesso, o que divide o problema exatamente ao meio. Atenção, porém: login por magic link ou por link de recuperação também atualiza o campo, então a comparação precisa ser antes/depois da tentativa específica que se quer investigar.

#### Limite de e-mail do Supabase

O serviço de e-mail embutido tem limite de taxa baixo no plano gratuito. Recuperação de senha e magic link param de funcionar com `limite de taxa de e-mail ultrapassado`. Alternativas: aguardar a janela reiniciar, configurar SMTP próprio, ou definir a senha direto no SQL Editor com `crypt(...)`/`gen_salt('bf')`.

### Supabase

```text
Projeto: predarb-production
Project ref: ikzqwpyyggluueculhuh
URL pública: https://ikzqwpyyggluueculhuh.supabase.co
```

Nunca versionar senha, Session Pooler URI completa, service-role key, JWT secret, chave de carteira ou credencial de corretora.

### Observações persistentes

Tabela:

```text
public.real_market_observations
```

Características:

- RLS habilitado;
- sem políticas públicas;
- `anon` e `authenticated` sem leitura/escrita;
- acesso pelo backend via conexão Postgres dedicada;
- unique por conector, mercado e instante observado;
- histórico persistente validado em produção.

### Banco dedicado

Nunca usar o `DATABASE_URL` principal para observações do Radar. O banco dedicado usa:

```text
REAL_OPPORTUNITY_DATABASE_URL
```

Módulo:

```text
backend/app/real_markets/opportunity_database.py
```

Ele possui metadata, engine e session factory próprios.

---

## 5. Fases concluídas

### 9E — baseline

- 443 testes;
- commit `0969fd1`;
- tag `phase-9e-baseline`.

### 9F — Shadow Runtime

- simulação Shadow;
- scheduler opt-in;
- execução financeira desativada;
- 455 testes;
- feature `898d74d`;
- merge `54e0ed5`;
- tag `phase-9f-shadow-runtime`.

### 9G — soak/observabilidade Shadow

- script de soak;
- métricas;
- nove testes;
- 464 testes;
- merge `8769400`;
- tag `phase-9g-shadow-soak-observability`.

### 10A — Hyperliquid account read-only

Endpoint:

```text
GET /connectors/hyperliquid/account/{user}
```

Leituras por `/info`:

- role;
- clearinghouse state;
- spot state;
- open orders;
- fills;
- portfolio.

Sem signing, private key, `/exchange` ou envio de ordens.

Tag: `phase-10a-hyperliquid-account-readonly`.

### 10B — Hyperliquid testnet guardrails

- fail-closed;
- sem adapter real;
- sem signing;
- sem chave privada;
- tag `phase-10b-hyperliquid-testnet-guardrails`.

### 11 — Web MVP

- Dockerfile;
- `.dockerignore`;
- `railway.json`;
- deploy Render;
- health online;
- execução real desativada.

### 12A — hardening público

- `/health` público reduzido;
- health interno apenas em DEBUG;
- CORS fail-closed;
- 521 testes;
- tag `phase-12a-public-api-hardening`.

### 12B — dashboard

- dashboard online;
- portfólio Paper;
- navegação;
- oportunidades;
- correções visuais.

### 13A — Supabase foundation

Migration:

```text
supabase/migrations/20260730015700_phase13a_auth_foundation.sql
```

Criados: `profiles`, `audit_events`, RLS, policies, funções, triggers e primeiro admin com MFA obrigatório.

### 13B — autenticação/MFA

Implementado:

- JWT/JWKS Supabase;
- cookies HttpOnly;
- login, refresh, `/me`, logout;
- roles viewer/operator/admin;
- usuário ativo;
- recuperação e atualização de senha;
- TOTP/MFA/AAL2;
- WebSocket auth;
- frontend de login/reset/MFA.

Validação: 622 testes.

```text
d950a5d feat: secure dashboard with Supabase auth and MFA
b27efff
phase-13b-dashboard-auth
```

### 14 — radar real

- Kalshi read-only;
- Polymarket público;
- comparação YES+NO;
- filtro de similaridade;
- endpoint `/real-markets/radar/opportunities`;
- dashboard Radar Real;
- nenhuma arbitragem lucrativa confirmada após custos.

```text
merge 4c5f215
tag phase-14-results-mvp
```

### 15 — monitoramento

- histórico em memória;
- tendências NEW/IMPROVING/WORSENING/STABLE;
- endpoint `/real-markets/radar/history`;
- Top 30 no dashboard.

```text
merge 9f2bcd9
tag phase-15-opportunity-monitoring
```

### 16 — cache e persistência

Implementado:

- TTL configurável;
- cache por configuração;
- single-flight;
- `force_refresh`;
- persistência Supabase;
- hidratação após reinício;
- histórico priorizando fonte persistente;
- banco dedicado de observações;
- fail-safe.

Migration:

```text
supabase/migrations/20260731003000_phase16_real_market_observations.sql
```

Commits/tags:

```text
cb16f53
84c8119
phase-16-persistent-monitoring

62a1b63
574d383
phase-16-observation-db-isolation-fix
```

Produção aprovada: Session Pooler, persistência, cache, histórico e banco principal preservados.

### 17 — coletor automático, implantada e validada em produção

Merge `823d84f`, tag `phase-17-background-radar-collector`, deploy automático no Render em 01/08/2026.

Implementado:

- coletor periódico;
- APScheduler;
- single-flight entre threads/event loops;
- snapshot em memória;
- endpoint de snapshot;
- endpoint de status;
- dashboard lendo snapshot;
- coleta por acesso removida do dashboard;
- configuração desativada por default;
- cooldown de `force_refresh` externo;
- autenticação no único endpoint que atinge upstream;
- 688 testes aprovados.

Endpoints:

```text
GET /real-markets/radar/snapshot            # público, lê memória
GET /real-markets/radar/collector/status    # público, lê memória
GET /real-markets/radar/opportunities       # exige require_dashboard_user
```

#### Guardrails de carga upstream

`/opportunities` é o único endpoint capaz de atingir Polymarket e Kalshi, então recebeu duas proteções:

1. **Autenticação.** Passou a exigir `require_dashboard_user`. É uma mudança de contrato: o endpoint era público desde a Fase 14. `/snapshot` e `/collector/status` seguem públicos porque apenas leem memória.

2. **Cooldown de `force_refresh`.** `RealOpportunityScanService` mantém `_last_forced_at` por `ConfigurationKey`. Um `force_refresh` externo dentro da janela é rebaixado para leitura de cache em vez de gerar coleta. O coletor automático chama `scan(..., bypass_cooldown=True)`, pois já é limitado pelo intervalo do scheduler.

O payload de `monitoring` ganhou três campos: `force_refresh_requested`, `force_refresh_applied` e `force_refresh_retry_after_seconds`.

A janela é consumida no momento da requisição, antes da coleta executar. Se o scan falhar, o cooldown já foi gasto. É deliberado e coerente com a regra fail-closed da seção 1.

Detalhe não óbvio pela leitura do código: `bypass_cooldown=True` pula a **verificação** do cooldown, mas ainda **grava** `_last_forced_at`. Como o coletor automático usa esse caminho a cada ciclo, um `force_refresh` externo logo após um ciclo é recusado. É o comportamento desejado — o dado acabou de ser atualizado de qualquer forma — e foi confirmado em produção.

#### Resultado da validação em produção (01/08/2026)

```text
coletor    enabled=true cycles=11 successes=11 failures=0 skipped=0
           last_status=READY  last_markets_priced=20
           ciclo leva ~16s num intervalo de 60s

snapshot   status=READY  served_from_snapshot=true
           snapshot_is_stale=false
           snapshot_configuration_match=true
           snapshot_max_age_seconds=180.0  (intervalo 60 x multiplicador 3)
           duas chamadas seguidas: cycles 11 -> 11, delta 0

historico  source=persistent  persistence_available=true  error=null
           pontos atravessaram os reinicios do dia

guardrail  force_refresh externo rebaixado para cache,
           retry_after decrescendo, cache_hit=true

flags      read_only e market_data_only true; execution_authorized,
           financial_execution, automatic_execution_authorized e
           order_submission_available false nos tres endpoints
```

Quando o snapshot reporta `CONFIGURATION_MISMATCH`, compare `snapshot_configuration` com `requested_configuration` antes de suspeitar de defeito: em geral significa que alguém chamou `/opportunities` com os defaults daquele endpoint (`limit=40`, `near=0.04`), que diferem dos do coletor. Resolve-se sozinho no ciclo seguinte.

### 18 — domínio cripto read-only

Implementada em 02/08/2026. Bounded context novo em `backend/app/crypto_arbitrage/`, sem tocar em nenhum módulo existente. A adição é puramente aditiva: 688 testes antes, 752 depois, nenhuma regressão.

Estrutura entregue:

```text
backend/app/crypto_arbitrage/
├── domain/
│   ├── enums.py       VenueKind, MarketType, InstrumentStatus, Side,
│   │                  OrderType, TimeInForce, StrategyType, RiskStatus,
│   │                  ExecutionMode, ConnectorState
│   ├── errors.py      hierarquia sob CryptoArbitrageError
│   ├── money.py       aritmetica Decimal
│   ├── symbols.py     normalizacao entre venues
│   ├── fees.py        FeeRate e FeeSchedule
│   └── models.py      Instrument, OrderBookSnapshot, Opportunity,
│                      ExecutionPlan, OrderIntent, Fill, RiskDecision,
│                      Balance, ConnectorHealth, VwapResult
├── connectors/
│   ├── base.py        Protocols read-only + TradingAdapter declarado
│   └── registry.py    registro fail-closed
└── mocks/
    └── public_cex.py  conector deterministico, sem rede
```

#### Decisões que valem conhecer

**`money.to_decimal` recusa `float` em vez de convertê-lo.** A seção 28 proíbe float em valores financeiros, mas uma conversão silenciosa cumpriria a letra e violaria o espírito: `Decimal(0.1)` carrega o erro de representação para dentro do domínio, e ele se propaga por VWAP, taxas e PnL sem deixar rastro. Passar float levanta `PrecisionError`.

**`FeeSchedule` nunca devolve default.** Taxa ausente ou expirada levanta `FeeUnknownError`. É a invariante 15 da seção 8 aplicada na estrutura de dados, não na chamada — não existe caminho em que uma taxa desconhecida vire zero.

**O registry recusa por capacidade, não por tipo.** `assert_no_execution_capability` inspeciona o objeto em busca de `submit_order`, `cancel_order`, `withdraw`, `sign_transaction` e afins. Qualquer objeto que apenas *pareça* capaz de executar é recusado, mesmo sem declarar o Protocol. `register_trading_adapter` existe e sempre levanta `ExecutionNotAuthorizedError`, para que quem procure o caminho da execução encontre a recusa explícita em vez de improvisar.

**Defaults fail-closed nos modelos.** `InstrumentStatus.UNKNOWN`, `RiskStatus.BLOCKED` e `RiskDecision(approved=False)` são os valores iniciais. `Opportunity.is_executable` e `ExecutionPlan.is_authorized` retornam `False` incondicionalmente nesta fase. `ExecutionPlan` recusa `ExecutionMode.LIVE` na própria validação do modelo.

**O book valida o que normalmente se assume.** Ordenação de bids e asks, mercado cruzado, timestamps com timezone e profundidade suficiente. Um book desordenado produziria VWAP incorreto em silêncio; aqui levanta `DomainValidationError`.

Verificações da fase:

```text
752 passed, 2 warnings
nenhum import de rede em crypto_arbitrage/
float presente apenas em docstrings e na guarda que o recusa
nenhuma flag financeira True em app/
```

### 19A — fundação de market data

Implementada em 02/08/2026. Primeiro incremento da Fase 19, em `backend/app/crypto_arbitrage/market_data/`. Lógica pura, sem rede: 752 testes antes, 799 depois.

```text
local_book.py   BookLevelChange, BookUpdate, SequenceMode,
                BookStats, LocalOrderBook
freshness.py    FreshnessPolicy, FreshnessVerdict,
                is_usable_for_pricing, milliseconds_between
latency.py      LatencyTracker
```

#### Decisões que valem conhecer

**`SequenceMode` em vez de um parser por venue.** Cada venue numera updates de um jeito, mas a lógica de livro é a mesma. `BookUpdate` é neutro e carrega `first_update_id`, `final_update_id` e `previous_update_id`; o modo descreve *como* validar a continuidade:

```text
STRICT_INCREMENT   final == ultimo + 1
RANGE              first <= ultimo + 1 <= final
PREVIOUS_MATCH     previous == ultimo
NONE               sem validacao, evitar
```

Os conectores da 19B traduzem seus payloads para esse formato. A escolha evita espalhar regra de sequência dentro da manutenção do book, e permitiu escrever a lógica antes de confirmar os formatos reais das três venues.

**Ignorado é diferente de rejeitado.** Update anterior ao snapshot é descartado com `False` e contado em `ignored_stale_updates`: durante a sincronização inicial isso é esperado, não é defeito. Já um buraco na sequência levanta `SequenceGapError` e marca o livro para resync. Confundir os dois casos geraria alarme falso na largada ou, pior, silêncio diante de perda real de mensagem.

**Book cruzado é corrupção, não oportunidade.** Se o melhor bid alcançar o melhor ask, `CorruptedBookError` é levantado e o livro exige resync. Um book local cruzado significa que a aplicação de deltas divergiu da venue — jamais que apareceu arbitragem. Corrigir localmente esconderia a divergência.

**`is_ready` exige snapshot presente *e* ausência de resync pendente.** `to_snapshot` recusa livro não pronto, então nenhum book degradado alimenta cálculo de oportunidade por descuido.

**O veredito de frescor carrega o motivo.** `FreshnessVerdict` devolve `is_fresh`, idade, limite e texto. "Por que esta oportunidade foi descartada" é a pergunta que se faz depois, e reconstruir isso a partir de um booleano é impossível.

**Idade negativa não é dado novo.** Timestamp adiantado além de `max_clock_skew_ms` invalida o dado: não se sabe mais qual relógio mentiu. O `LatencyTracker` preserva amostras negativas em vez de zerá-las, porque skew de relógio é sintoma real e escondê-lo com `max(0, x)` apagaria a evidência.

**Conector degradado bloqueia mesmo com book recente.** `is_usable_for_pricing` combina estado e frescor: idade baixa só prova que a última mensagem chegou há pouco, não que o livro reflete a venue.

### 19B — adaptadores Binance, OKX e Bybit

Implementada em 02/08/2026. Tradução dos formatos públicos das três venues para o domínio, em `backend/app/crypto_arbitrage/connectors/`. Sem rede: os adaptadores recebem `dict` já decodificado. 799 testes antes, 840 depois.

```text
connectors/venue_adapter.py   tipos comuns: SnapshotPayload, StreamMessage,
                              StreamMessageKind, InstrumentParseResult,
                              SkippedInstrument, VenueAdapter, parse_levels
connectors/binance/           BinanceSpotAdapter
connectors/okx/               OkxSpotAdapter
connectors/bybit/             BybitSpotAdapter
```

#### Formatos confirmados na documentação oficial em 02/08/2026

| Venue | Instrumentos | Book | Modo |
|---|---|---|---|
| Binance | `/api/v3/exchangeInfo` | `/api/v3/depth`, stream `depthUpdate` | `RANGE` |
| OKX | `/api/v5/public/instruments` | canal `books` | `PREVIOUS_MATCH` |
| Bybit | `/v5/market/instruments-info` | tópico `orderbook.<depth>.<symbol>` | `MONOTONIC` |

#### A Bybit tem garantia de integridade mais fraca

Isto é achado de pesquisa, não limitação da implementação, e deve pesar no buffer de segurança do scanner da Fase 20.

A documentação da Bybit **não afirma** que `u` incrementa de um em um entre deltas, **não descreve** método para detectar mensagem perdida, e diz que `seq` serve para comparar níveis de profundidade entre si — não para achar buraco. Pior: em nível 1, o snapshot é reenviado com o **mesmo** `u` quando nada muda por três segundos.

Presumir `STRICT_INCREMENT` inventaria uma garantia inexistente e produziria alarme falso de gap em operação normal. Daí o modo `MONOTONIC`, acrescentado ao 19A: exige apenas que a sequência avance, sem alegar detecção de gap. A integridade da Bybit fica por conta do que ela de fato documenta — `type == "snapshot"` obriga reset, `u == 1` indica reinício de serviço e também obriga reset, e o livro levanta erro se cruzar.

Binance e OKX detectam gap de verdade. Bybit não.

#### O checksum da OKX foi depreciado

Em **23/06/2026** a OKX depreciou o campo `checksum` dos canais `books`, `books-l2-tbt` e `books50-l2-tbt`. O campo continua presente, mas com valor **fixo em `0`**, e a documentação diz explicitamente que não deve mais ser usado para verificar integridade. A orientação oficial passou a ser `seqId`/`prevSeqId`.

Consequência prática: não há trabalho de CRC32 a fazer. Versões anteriores do planejamento previam esse esforço; ele deixou de existir.

#### Outras decisões

**`parse_levels` lê por posição fixa.** A OKX publica quatro elementos por nível; os dois últimos não interessam ao livro. Ignorar o excedente mantém um parser único válido para as três venues.

**Descarte de instrumento carrega o motivo.** `InstrumentParseResult` separa aceitos de descartados, e cada descarte traz `raw_symbol` e razão. Um símbolo malformado não derruba a lista inteira, mas também não some em silêncio — sumir viraria "a venue não lista esse par" na investigação seguinte.

**`StreamMessageKind.IGNORED` é explícito.** Confirmação de inscrição, ping e mensagens de controle devolvem um tipo próprio em vez de `None`, obrigando quem consome a decidir o que fazer em vez de tratar ausência como sucesso.

**Cuidado documentado da Binance:** o campo `pu` existe na API de **futuros** USDS-M, não no spot. Validar contra ele no spot compararia com campo inexistente. `is_snapshot_usable` implementa o passo 4 do procedimento oficial: snapshot com `lastUpdateId` menor que o `U` do primeiro evento bufferizado é velho demais e outro precisa ser buscado.

### 19C1 — orquestração de stream

Implementada em 02/08/2026. Terceiro incremento da Fase 19, ainda sem rede: contratos de transporte, política de reconexão, rate limit, métricas e o orquestrador que junta tudo. 840 testes antes, 880 depois.

```text
connectors/transport.py         RestTransport, WebSocketTransport (Protocols)
market_data/backoff.py          BackoffPolicy, ReconnectTracker
market_data/rate_limiter.py     TokenBucketRateLimiter
market_data/metrics.py          ConnectorMetrics
market_data/stream_manager.py   BookStreamManager, StreamOutcome, StreamResult
```

O 19C foi dividido porque transporte concreto e orquestração são riscos diferentes. A orquestração é onde erros custam caro e é totalmente testável sem rede; o cliente HTTP e o WebSocket são encanamento. O 19C2 entrega os clientes concretos com `httpx` e `websockets`, ambos já presentes no `requirements.txt` — a fase não acrescenta dependência.

#### Decisões que valem conhecer

**Gap e corrupção viram resultado, não exceção.** `handle_message` devolve `StreamResult` com `StreamOutcome`, e `RESYNC_REQUIRED` cobre gap de sequência, book cruzado e delta antes do snapshot. São estados operacionais previstos, não bugs. Deixá-los escapar como exceção obrigaria cada chamador a reimplementar o mesmo `try/except`, e bastaria um esquecimento para uma perda de mensagem virar crash — ou, pior, ser engolida.

**A aleatoriedade do jitter é parâmetro, não chamada interna.** `delay_for(attempt, random_value=...)` recebe o sorteio de fora. Uma política de reconexão que não pode ser reproduzida num teste é uma política que ninguém consegue auditar depois de um incidente.

**O jitter só reduz o atraso.** Nunca ultrapassa o teto configurado. Estourar o máximo por causa de sorteio seria surpresa desnecessária justamente durante uma queda.

**`ReconnectTracker.reset()` é explícito.** Só deve ser chamado depois de a conexão provar que funciona — tipicamente após o primeiro snapshot aplicado. Zerar já na conexão faria uma queda em laço parecer eternamente a primeira tentativa, e o backoff nunca escalaria.

**O relógio do rate limiter é injetado.** Um limitador que só pode ser testado esperando de verdade não é testado. O balde também tolera relógio andando para trás: realinha a referência em vez de repor tokens indevidamente.

**Rate limit local é preventivo, não substituto.** Ser bloqueado pela venue custa muito mais do que esperar localmente — costuma vir com banimento temporário de IP, e nesse intervalo o book inteiro para de atualizar.

**Saúde olha o estado atual, não o histórico.** `ConnectorMetrics.is_healthy` depende de `ConnectorState`, não dos contadores. Um gap resolvido por resync há uma hora não deve manter o conector marcado como doente para sempre.

**`snapshot_for_pricing` devolve snapshot e veredito juntos.** Livro não pronto ou velho demais devolve `None` com o motivo. Quem chama não reimplementa a decisão e não tem como esquecer de checá-la.

**Reconexão obriga resync.** `mark_disconnected` invalida o livro: mensagens perdidas enquanto o socket esteve fora não têm como ser recuperadas, e o livro local deixou de refletir a venue.

### 19C2 — transportes concretos e sincronização inicial

Implementada em 02/08/2026. Quarto incremento da Fase 19. 880 testes antes, 912 depois. Nenhuma dependência nova: `httpx` e `websockets` já estavam no `requirements.txt`.

```text
connectors/http_transport.py       HttpxRestTransport
connectors/websocket_transport.py  WebsocketsTransport
market_data/synchronizer.py        BookSynchronizer, SyncState, SyncStats
pytest.ini                         marcador integration, desligado por default
```

#### O procedimento de sincronização é o núcleo deste incremento

É aqui que books locais divergem em silêncio, e a causa é quase sempre a mesma: buscar o snapshot **antes** de abrir o stream perde tudo o que acontece entre as duas coisas, e o livro nasce errado sem emitir sinal algum.

A ordem correta é o inverso:

```text
1. abrir o stream e BUFFERIZAR os deltas
2. so entao buscar o snapshot REST
3. conferir se o snapshot alcanca o primeiro delta bufferizado
4. aplicar o snapshot
5. reproduzir o buffer, descartando o que ja estava contido
6. passar para modo ao vivo
```

**O passo 3 é o que a maioria das implementações esquece.** Snapshot antigo demais deixa um vão entre ele e o buffer, e esse vão nunca é preenchido. `apply_rest_snapshot` recusa em vez de aplicar: livro que nasce com vão é pior do que livro que ainda não existe, porque parece pronto.

`BookSynchronizer` implementa isso como máquina de estados — `BUFFERING`, `SYNCED`, `FAILED` — e usa `is_snapshot_usable` quando o adaptador oferece, caindo numa comparação genérica de sequência quando não.

**A fila é limitada.** Buffer sem teto em processo de vida longa é vazamento de memória disfarçado, e buffer gigante já é sinal de que a sincronização travou. Estourar leva a `FAILED` e exige recomeço — melhor do que acumular.

**Venue que empurra snapshot dispensa o REST.** A Bybit envia `type: "snapshot"` logo na inscrição; nesse caso o sincronizador aplica direto e passa a `SYNCED` sem nunca chamar o endpoint REST.

#### Decisões dos transportes

**O cliente httpx é injetado, nunca criado internamente.** Quem constrói decide timeout, proxy e limites de conexão. Nos testes entra `httpx.MockTransport`, que percorre o caminho real de parsing sem abrir socket.

**Rate limit local recusa antes de gastar a cota da venue.** Há teste específico provando que a requisição bloqueada **não chega** ao handler. E `429` vindo da venue vira `RateLimitExceededError`, contabilizado como rate limit e não como erro genérico — são causas diferentes e levam a ações diferentes.

**A conexão WebSocket é injetável e o import de `websockets` é tardio.** A API pública da biblioteca mudou de lugar entre versões; isolar o import num único ponto evita que uma atualização quebre a importação do pacote inteiro.

**`ping_interval` e `ping_timeout` são explícitos.** Conexão de market data que morre em silêncio é pior do que conexão que cai: sem heartbeat, o livro local continua parecendo saudável enquanto para de receber atualização.

**`float` aparece apenas em timeouts.** `ping_interval`, `ping_timeout` e `open_timeout` são parâmetros de tempo exigidos pela biblioteca. A proibição da seção 28 é sobre valor financeiro — preço, quantidade, taxa, PnL, saldo —, e nenhum deles usa float em lugar nenhum do domínio.

#### Testes de integração

`pytest.ini` passou a registrar o marcador `integration` e a desligá-lo por padrão via `addopts = -ra -m "not integration"`. Testes que toquem rede devem ser marcados e só rodam sob pedido explícito:

```powershell
.venv\Scripts\python.exe -m pytest -m integration
```

Assim eles existem e ficam documentados sem violar a regra da seção 28, que exige que a suíte padrão não dependa de internet.

### 20A — scanner CEX-CEX Paper

Implementada em 02/08/2026. Motor de lucratividade e scanner espacial entre venues, em `backend/app/crypto_arbitrage/opportunities/`. Lógica pura. 912 testes antes, 939 depois.

```text
opportunities/profitability.py   CostModel, ProfitBreakdown,
                                 compute_breakdown, meets_thresholds,
                                 resolve_taker_rates
opportunities/cex_cex.py         CexCexScanner, ScanReport,
                                 ScoredOpportunity, RejectedRoute
```

#### Decisões que valem conhecer

**Pares ordenados, não combinações.** Comprar na A e vender na B é uma oportunidade diferente de comprar na B e vender na A — profundidades e custos são próprios de cada direção. O scanner avalia as duas e rejeita a que não fecha, registrando o motivo.

**Toda rejeição carrega motivo e estágio.** `RejectedRoute` marca `freshness`, `depth`, `fees`, `profitability` ou `modelling`. "Não achei nada" é resposta inútil quando se investiga por que o sistema ficou parado a manhã inteira; "book da OKX stale há 4s" e "taxa da Bybit desconhecida" levam a ações diferentes.

**Frescor é filtrado antes de qualquer cálculo.** Não adianta calcular VWAP de book que seria rejeitado no fim, e a ordem deixa a invariante 14 evidente no código.

**Reservas incidem sobre o notional, não sobre o lucro.** `slippage_ratio` e `safety_buffer_ratio` multiplicam o valor negociado. O risco de execução acompanha o tamanho da posição, não o do ganho projetado — amarrar reserva ao lucro esperado faria a proteção encolher justamente quando a margem é fina.

**Taker nas duas pontas por padrão.** `resolve_taker_rates` não considera maker: contar com maker exige repousar ordem no livro, e o preço pode sumir antes do fill. É a hipótese conservadora.

**`ProfitBreakdown` guarda cada parcela.** VWAPs, taxas por perna, reserva de slippage, buffer, lucro e ROI. Guardar só o total impediria responder depois por que uma oportunidade foi descartada, ou por que o realizado divergiu do esperado.

Nota sobre o encaixe com a Fase 18: `Opportunity` tem uma única reserva (`safety_buffer`). O scanner soma slippage e buffer operacional ali, e a separação detalhada fica no `ProfitBreakdown` anexo ao `ScoredOpportunity`. Se um dia a separação precisar viajar junto do modelo, é o `Opportunity` que muda.

**Nada disso executa.** As oportunidades nascem com `RiskStatus.BLOCKED`, `is_executable` falso, e o payload declara todas as flags financeiras como falsas.

#### O que a 20A ainda não faz

Falta o **20B**: expor o scanner por API e no dashboard, e alimentá-lo com books reais vindos do `BookSynchronizer`. Até lá o `crypto_arbitrage` segue biblioteca pura, sem roteador, job ou endpoint.

Também ficam para depois, por dependerem de conta privada ou de execução: taxas efetivas por conta em vez de tabela configurada (Fase 25), reserva de saldo e inventário (seção 16), e qualquer forma de execução (Fases 26 e 27).

### Fumaça de integração contra as venues reais

Adicionada em 02/08/2026, em `backend/tests/test_integration_venue_smoke.py`.

Motivo: as Fases 18 a 20A foram construídas sobre fixtures escritas a partir da documentação. Nenhuma linha daquele código tinha visto resposta real de venue. Documentação e realidade divergem em detalhes que quebram parser, e o custo de descobrir isso cresce a cada camada empilhada em cima.

Todos os testes estão marcados com `integration` e ficam **fora da suíte padrão**. Somente endpoints públicos: nenhuma credencial, nenhuma chave, nenhuma ordem.

```powershell
.venv\Scripts\python.exe -m pytest -m integration -v
```

Resultado da primeira execução, **10/10 em ~32s, sem exigir nenhum ajuste nos adaptadores**:

```text
REST        Binance, OKX e Bybit: instrumentos e book parseiam,
            livro monta, VWAP calcula, bid < ask.
            Nenhum instrumento descartado por filtro ausente.

WebSocket   Binance: depthUpdate reconhecido; sincronizador segue
                     em BUFFERING, correto, porque a Binance nao
                     empurra snapshot e depende do REST.
            OKX:     empurra snapshot na inscricao -> SYNCED.
            Bybit:   empurra snapshot na inscricao -> SYNCED,
                     deltas aplicados, livro nao cruzado.
```

#### Medição pendente: o `u` da Bybit incrementa de 1

Um diagnóstico à parte, sobre 39 mensagens de `orderbook.50.BTCUSDT`, mediu os saltos do campo `u`:

```text
saltos de u:   [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
todos == 1:    True
algum == 0:    False
algum > 1:     False
```

Isso contradiz parcialmente a conclusão da 19B, que escolheu `MONOTONIC` por a documentação não prometer incremento de 1. Na prática ela incrementa.

Mais relevante: as duas exceções que a documentação descreve **já são tratadas antes da validação de sequência**.

| Exceção documentada | Onde já é tratada |
|---|---|
| `u == 1` (reinício de serviço) | O adaptador converte em `SNAPSHOT` |
| Mesmo `u` reenviado (nível 1 sem mudança) | `final <= last` → ignorado como replay |

Ou seja, `STRICT_INCREMENT` provavelmente daria à Bybit detecção real de gap — que hoje ela não tem — sem os alarmes falsos que motivaram `MONOTONIC`.

**Decisão em 02/08/2026: manter `MONOTONIC` por ora.** A amostra é pequena (39 mensagens, um par, trinta segundos), e a Bybit funciona hoje com as demais proteções: snapshot novo obriga reset, `u == 1` obriga reset, e book cruzado levanta `CorruptedBookError`.

Ao revisitar, pesar a assimetria dos erros:

- **falso positivo** (resync desnecessário) custa uma busca de snapshot; é visível e recuperável;
- **falso negativo** (gap não detectado) corrompe o livro em silêncio e faz o scanner produzir oportunidade fantasma.

A filosofia fail-closed do projeto prefere a falha visível, o que favorece a troca. Falta evidência de produção sobre regimes de mercado com mais volume. A mudança é uma linha em `connectors/bybit/spot_adapter.py`.

### 20B — coletor do scanner cripto

Implementada em 02/08/2026. 939 testes antes, 965 depois. **É aqui que o `crypto_arbitrage` deixa de ser biblioteca pura**: passa a ter job de scheduler e configuração própria.

```text
services/book_source.py       RestBookSource
services/scanner_service.py   CryptoScannerService
services/factory.py           build_scanner_service, get_scanner_service
connectors/*/spot_adapter.py  +instrument_id_for, +depth_request
core/settings.py              14 variaveis CRYPTO_SCANNER_*
scheduler/tasks.py            +crypto_scanner_background_task
core/application.py           registro condicional do job
```

#### A decisão mais importante: REST, não WebSocket, em produção

O WebSocket está implementado, testado e validado contra as venues reais. Mesmo assim o coletor usa **REST periódico**.

O motivo é a hospedagem. A seção 4 registra que o processo no Render Free dorme e reinicia. Socket persistente em processo que hiberna significa reconexão constante, e cada reconexão obriga resync completo — o livro nunca alcança estado estável, e o custo é maior que o benefício.

A seção 14 afirma que REST periódico não serve como hot path de arbitragem, e **isso continua verdade para execução**. A Fase 20 é Paper: o objetivo é descobrir se existe ineficiência líquida, não capturá-la. Latência de polling não impede essa resposta, e nenhuma decisão de execução depende dela.

Quando houver hospedagem que não hiberne, `BookSynchronizer` e `WebsocketsTransport` já estão prontos para assumir sem mudança de domínio.

#### Outras decisões

**Falha parcial não derruba o ciclo.** Uma venue fora do ar some do conjunto e fica registrada em `last_venue_errors`; as demais continuam sendo comparadas. "O scanner não achou nada" e "a OKX está fora" pedem ações diferentes.

**Ler não coleta.** `snapshot()` devolve o último relatório sem disparar coleta, com teste específico provando que chamadas repetidas não tocam as venues. É a lição da Fase 17: coleta por acesso deixa a carga upstream proporcional ao tráfego do dashboard, não ao intervalo configurado.

**Single-flight com `Lock` de thread, não `asyncio.Lock`.** O BackgroundScheduler roda o job em thread própria, e a seção 28 proíbe compartilhar lock de asyncio entre loops.

**O book de REST passa pelo `LocalOrderBook`.** Em vez de montar o snapshot direto, `RestBookSource` aplica o payload num livro local. Assim o dado de REST recebe as mesmas validações do dado de stream — ordenação, mercado cruzado, níveis positivos. Um book cruzado vindo da venue levanta erro em vez de virar oportunidade.

**Taxas vêm de configuração versionada.** `CRYPTO_SCANNER_TAKER_FEES` no formato `VENUE:taxa`. A seção 9 proíbe hardcode, e a Fase 25 é que traz taxa efetiva por conta. Com o scanner ligado, **venue sem taxa configurada impede o boot** — é a invariante 15 aplicada na validação de settings.

**A fábrica constrói sob demanda.** Importar o módulo não abre cliente HTTP nem lê configuração. O boot deve falhar por validação de `settings`, não por efeito colateral de import.

#### Configuração da Fase 20B

Defaults, todos seguros:

```text
CRYPTO_SCANNER_ENABLED=false
CRYPTO_SCANNER_INTERVAL_SECONDS=60
CRYPTO_SCANNER_VENUES=BINANCE,OKX,BYBIT
CRYPTO_SCANNER_BASE_ASSET=BTC
CRYPTO_SCANNER_QUOTE_ASSET=USDT
CRYPTO_SCANNER_QUANTITY=0.01
CRYPTO_SCANNER_DEPTH=50
CRYPTO_SCANNER_MAX_BOOK_AGE_MS=5000
CRYPTO_SCANNER_SLIPPAGE_RATIO=0.0005
CRYPTO_SCANNER_SAFETY_BUFFER_RATIO=0.0005
CRYPTO_SCANNER_MINIMUM_NET_PROFIT=0
CRYPTO_SCANNER_MINIMUM_ROI=0
CRYPTO_SCANNER_TAKER_FEES=BINANCE:0.001,OKX:0.001,BYBIT:0.001
CRYPTO_SCANNER_REQUEST_TIMEOUT_SECONDS=10
CRYPTO_SCANNER_RATE_LIMIT_CAPACITY=10
CRYPTO_SCANNER_RATE_LIMIT_REFILL_PER_SECOND=5
CRYPTO_SCANNER_BAN_COOLDOWN_SECONDS=300
CRYPTO_SCANNER_BAN_MAX_COOLDOWN_SECONDS=86400
CRYPTO_SCANNER_RECORDING_ENABLED=false
CRYPTO_SCANNER_RECORDING_PATH=recordings/crypto_scanner.jsonl
CRYPTO_SCANNER_RECORDING_EVERY_N_CYCLES=1
CRYPTO_SCANNER_RECORDING_MAX_CYCLES=0
```

As de banimento chegaram em 13/08/2026 com o circuit breaker por venue, e as de gravação em 14/08/2026 com a Fase 21A. `CRYPTO_SCANNER_RECORDING_MAX_CYCLES=0` significa sem limite.

Valores decimais ficam como `str` de propósito: o domínio cripto recusa `float` em valor financeiro.

Validações fail-closed no boot: intervalo 30–3600; profundidade 1–500; idade de book 100–600000 ms; ratios 0–0.25; ROI 0–1; taxas 0–0.25; base e quote diferentes; e, com o scanner ligado, ao menos **duas** venues (arbitragem espacial compara venues) e taxa configurada para **todas** elas.

O job só é registrado quando `SCHEDULER_ENABLED` e `CRYPTO_SCANNER_ENABLED` são verdadeiros.

#### Defeito encontrado ao ligar em produção — corrigido em 13/08/2026

O scanner foi ligado em produção em 12/08/2026 e o painel mostrou, já no terceiro ciclo:

```text
Ciclos 3   Falhas 0   Venues coletadas 2   Último estado READY
⚠ BINANCE não respondeu: Event loop is closed
```

`Event loop is closed` é erro de asyncio, não resposta de venue. Não era bloqueio geográfico — a hipótese principal antes de ligar, já que Render Free roda nos EUA e a Binance recusa IP norte-americano com `451`.

**Causa.** `run_task` executa `asyncio.run(...)` por ciclo, criando e destruindo um event loop a cada vez. O `httpx.AsyncClient`, porém, era criado uma única vez em `build_scanner_service` e vivia no singleton `_service`. O pool do httpx guarda conexões keep-alive **presas ao loop que as abriu**, e a requisição do ciclo seguinte morria ao reutilizá-las.

O padrão medido, com um cliente único e três `asyncio.run` sucessivos:

```text
ciclo 1: HTTP 200
ciclo 2: RuntimeError: Event loop is closed
ciclo 3: HTTP 200
```

A intermitência é o que torna isso perigoso: a falha descarta a conexão morta, o ciclo seguinte reabre, e o sintoma se parece com instabilidade da venue. Só uma venue aparecia errada por ciclo porque cada host tem seu próprio ritmo de keep-alive — não havia nada de especial na Binance.

**Correção.** O cliente passou a nascer e morrer dentro de cada ciclo:

- `HttpxRestTransport` aceita `client` **ou** `client_factory`. Com fábrica, `cycle()` cria o cliente ao entrar e o fecha ao sair, inclusive quando o corpo levanta exceção. Com cliente injetado, `cycle()` é no-op — fechar um cliente de que não se é dono quebraria quem injetou, e é assim que os testes usam `MockTransport`;
- usar o transporte fora de `cycle()`, em modo fábrica, levanta `TransportError`. Criar um cliente avulso ali seria pior: ninguém o fecharia;
- `CryptoScannerService` recebe um `cycle_context` opcional e o abre dentro do `try` do ciclo. O serviço não sabe o que há dentro — só garante o escopo — então continua ignorante de `httpx`. Falha ao abrir o recurso conta como ciclo falho, não como exceção escapando para o scheduler.

**Por que a Fase 20B não pegou.** Os 26 testes daquela fase usam `httpx.MockTransport`, que não tem pool de conexões keep-alive. Nenhum teste sem rede pegaria isto. O teste de regressão que pega está marcado `integration`: roda dois ciclos reais seguidos e exige que nenhum erro de venue contenha `Event loop is closed`.

Lição generalizável, e que vale para as fases 26 e 27: **objeto de rede assíncrono guardado em singleton é suspeito sempre que o consumidor for job de scheduler.** A seção 28 já proibia compartilhar `asyncio.Lock` entre loops; o cliente HTTP tem exatamente o mesmo problema e não estava escrito em lugar nenhum. Agora está.

Verificação após a correção, quatro ciclos reais consecutivos:

```text
ciclo 1..4: venues=3  status=READY  erros=nenhum
```

#### Segundo achado: a Binance baniu o IP do Render — 13/08/2026

Com a correção acima em produção, o erro da Binance **mudou de natureza**, o que já é a prova de que o defeito anterior estava resolvido — a requisição passou a chegar à venue:

```text
⚠ BINANCE não respondeu: HTTP 418 em
  https://api.binance.com/api/v3/depth
```

`418` não é rate limit. A [documentação oficial](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/limits) é explícita:

> HTTP 418 return code is used when an IP has been auto-banned for continuing to send requests after receiving 429 codes.
>
> IP bans are tracked and scale in duration for repeat offenders, **from 2 minutes to 3 days**.
>
> A `Retry-After` header is sent with a 418 or 429 response [...] in the case of a 418, until the ban is over.

**Não fomos nós.** O scanner faz uma requisição por minuto; um `depth` com `limit=50` pesa 2 num orçamento de 6000 por minuto — cerca de 0,03% da cota. É impossível ter disparado sequer um `429`, quanto mais o `418` que só vem depois de ignorá-los.

**Também não é bloqueio geográfico**, que era a hipótese principal antes de ligar. Geo-restrição da Binance devolve `451`. O `418` prova que o IP alcança a venue e foi banido — o IP de saída do Render Free é compartilhado entre clientes, e o banimento foi herdado de terceiros.

O defeito, então, não era o banimento: era o comportamento diante dele. O `418` caía no `TransportError` genérico e o coletor seguia batendo a cada 60 s — exatamente o "failing to back off" que a documentação diz que escala a punição até três dias.

Vale registrar que a seção 19C1 previu isto textualmente: *"Ser bloqueado pela venue custa muito mais do que esperar localmente — costuma vir com banimento temporário de IP."* A previsão estava certa; o que faltava era o código honrar o recuo.

**Correção: circuit breaker por venue**, em `crypto_arbitrage/risk/circuit_breaker.py` — primeiro módulo de `risk/`, previsto na seção 11.

- `418` e `403` viram `VenueBannedError`, distinto de `RateLimitExceededError` (local e preventivo) e de `TransportError` (falha genérica). São três causas com três ações diferentes, e colapsá-las foi o que produziu o problema;
- o `Retry-After` da resposta é lido e tem **prioridade sobre o default**: a venue sabe quanto falta e nós não. Só a forma em segundos é aceita — a forma com data HTTP exigiria confiar no relógio da resposta, e nenhuma venue suportada a usa;
- venue com circuito aberto **não é sequer consultada** no ciclo seguinte;
- um segundo banimento nunca **encurta** um bloqueio em vigor, só o estende;
- o circuito fecha por sucesso comprovado, nunca por mero decurso de prazo;
- bloqueio expirado some do mapa, para não vazar memória num processo de vida longa.

A assimetria que orienta o módulo é a mesma da discussão sobre a Bybit: recuar demais custa alguns ciclos sem aquela venue, é visível no painel e se resolve sozinho; recuar de menos escala um banimento cujo custo cresce sozinho.

Configuração acrescentada, ambas com validação fail-closed:

```text
CRYPTO_SCANNER_BAN_COOLDOWN_SECONDS=300        # faixa 30 a 86400
CRYPTO_SCANNER_BAN_MAX_COOLDOWN_SECONDS=86400  # teto 259200 (3 dias)
```

O teto de 259200 é o próprio máximo que a Binance documenta para banimento de IP.

**Consequência estratégica, que não se resolve em código.** Se o IP de saída do Render Free é compartilhado, ele pode ser banido de novo por terceiros a qualquer momento, e a Binance pode simplesmente não ser utilizável nessa hospedagem. O circuit breaker torna isso inofensivo em vez de destrutivo — mas não devolve a Binance. Reforça o que esta seção já registra sobre a hospedagem: quando houver instância que não hiberne e com IP dedicado, dois problemas somem juntos.

**A Binance continua em `CRYPTO_SCANNER_VENUES` em produção.** Chegou a ser cogitado removê-la enquanto o banimento não expirasse, e uma versão anterior desta seção chegou a afirmar que isso havia sido feito — não foi. Corrigido em 14/08/2026.

A remoção deixou de ser recomendável assim que o circuit breaker entrou em produção, e é útil entender por quê. Sem o breaker, o coletor batia na Binance a cada 60 s e a remoção era a única forma de parar. Com o breaker, a venue é sondada no máximo uma vez por janela de cooldown — e, quando a resposta traz `Retry-After`, exatamente no instante em que a própria Binance autoriza. Isso é o comportamento que a documentação dela pede.

A diferença decisiva é a recuperação: com a Binance na lista, o circuito fecha sozinho no primeiro sucesso e a venue volta sem intervenção. Removê-la da variável trocaria um problema que se resolve sozinho por um que exige alguém lembrar de desfazer.

#### O ciclo completo, observado em produção — 14/08/2026

Vale registrar porque é a única forma de provar a auto-recuperação: nenhum teste offline consegue, e mesmo o de integração só cobre o caminho feliz. O painel foi acompanhado em três momentos:

```text
ciclo  1   BINANCE: HTTP 418. Retry-After: 414s.
           Circuito aberto por 414s.        venues=2  rotas=2

ciclo  6   BINANCE: circuito aberto.
           Faltam 115s.                     venues=2  rotas=2

ciclo 18   sem alerta                       venues=3  rotas=6
```

Três coisas que só a produção mostrou:

**A Binance envia o `Retry-After`.** O código trata a ausência dele, e há teste para esse caso, mas não havia garantia de que ela mandaria. Manda.

**A prioridade dada ao `Retry-After` pagou na primeira ocorrência real.** O default configurado é 300 s; a venue pediu 414 s. Com o default, a sondagem cairia quase dois minutos cedo demais — dentro do banimento, que é exatamente o comportamento punido pela escalada.

**O recuo é real, e a aritmética confere.** Entre os ciclos 1 e 6 passaram-se cinco intervalos de 60 s; `414 − 300 = 114`, e o painel mostrou 115. Nesses cinco ciclos a Binance não recebeu **nenhuma** requisição. O código anterior teria feito cinco.

No ciclo 18 o circuito havia fechado sozinho, sem intervenção alguma. As seis rotas são três venues em pares ordenados.

Resultado do scanner com as três venues e books íntegros: **zero rotas lucrativas**. É a resposta que a Fase 20 se propôs a obter — não há ineficiência líquida em BTC/USDT entre Binance, OKX e Bybit depois de VWAP por profundidade, taxas taker nas duas pontas, reserva de slippage e buffer. Desfecho esperado, e resultado válido: a fase não entregou lucro, entregou a capacidade de responder isso com dado confiável em vez de comparação de preço de tela.

**Propriedade aceita conscientemente:** o estado do breaker é em memória, como os contadores da Fase 17. Um restart o zera, e a Binance é sondada uma vez a cada reinício, independentemente do cooldown em curso. Persistir no banco trocaria uma sondagem esporádica por dependência de I/O num caminho que precisa continuar funcionando quando o banco falha.

#### O que falta

Nada: o **20C** (API) e o **20D** (painel) foram entregues em seguida.

### 20C — API do scanner cripto

Implementada em 02/08/2026. 965 testes antes, 981 depois.

```text
api/routers/crypto_scanner.py   GET /crypto/scanner/snapshot
                                GET /crypto/scanner/status
core/application.py             registro do roteador
```

**Os endpoints nascem exigindo `require_dashboard_user`**, e a dependência fica **no roteador**, não rota a rota — assim endpoints futuros nascem protegidos por construção, sem depender de alguém lembrar.

A razão está registrada porque custou caro aprender: o `/real-markets/radar/opportunities` da Fase 14 nasceu público, e quando a proteção veio na Fase 17 ela virou um no-op em produção, porque a flag que a ativava estava desligada. Fechar depois consumiu uma manhã inteira; abrir depois é trivial.

**Coletor desligado devolve 200 com `status: DISABLED`, não erro.** Desligado é configuração válida, e quem consome precisa distinguir "não configurado" de "configurado e sem oportunidade". Há teste garantindo que, nesse estado, o serviço **nem chega a ser construído** — e outro garantindo que a autenticação continua exigida mesmo desligado, para não vazar estado de configuração.

Nenhum endpoint dispara coleta: todos leem o snapshot em memória.

#### Duas armadilhas de teste encontradas aqui

Valem registro porque vão reaparecer.

**O `.env` local liga a autenticação.** `AUTH_ENABLED` e `AUTH_REQUIRED_FOR_DASHBOARD` estão verdadeiros no `.env` de desenvolvimento, então testes que esperam 200 falham se não desligarem a exigência explicitamente. Teste que depende de configuração de ambiente passa ou falha conforme a máquina. Cada teste deve declarar o que precisa, e os fixtures `client` e `enforcing_client` fazem isso.

**`app.routes` não achata mais rotas incluídas.** O FastAPI 0.139 embrulha roteadores num `_IncludedRouter`, então varrer `app.routes` procurando caminho não encontra nada — mesmo com a rota funcionando. Para verificar registro, inspecione `router.routes` ou faça uma requisição e confira que não é 404.

### 20D — painel do scanner cripto no dashboard

Implementada em 03/08/2026, merjada na `main` pelo commit `b6b5002` em 04/08/2026 e implantada em produção pelo push seguinte. Fecha a Fase 20. 981 testes antes, 996 com o painel e 997 depois do commit `5c4e89d`, que corrigiu os cache-busters e trouxe um teste junto.

```text
dashboard/templates/dashboard.html          +142  painel e navegação
dashboard/static/js/dashboard.js            +468  render, fetch, estados
dashboard/static/css/dashboard.css           +55  alertas, rejeições
tests/test_phase20d_crypto_dashboard.py      +15 testes
```

Um décimo sexto teste entrou depois, no commit `5c4e89d`: `test_static_assets_were_cache_busted_for_this_phase`. O template versiona JS e CSS por query string, e publicar código novo sem bumpar a versão entrega o arquivo antigo a quem já visitou o dashboard — o painel aparece sem estilo e sem comportamento, enquanto o servidor parece correto, porque de fato serve o conteúdo novo e ninguém o pede. Foi pego na validação local da 20D, com o template ainda apontando para `v=17-background-2`.

O painel consome `/crypto/scanner/snapshot` e `/crypto/scanner/status`, e exibe métricas do coletor, tabela de rotas com a decomposição de custos do `ProfitBreakdown`, rotas rejeitadas com motivo e estágio, e erros por venue.

#### Decisões que valem conhecer

**O painel nunca dispara coleta.** Só lê os dois endpoints de memória, e há teste travando isso — `force_refresh`, `POST` e qualquer rota de scan são proibidos no bloco cripto do script. É a lição da Fase 17 aplicada ao front: coleta por acesso liga a carga upstream ao tráfego do dashboard, e não ao intervalo configurado.

**`401` e `403` têm mensagem própria, separada de falha do scanner.** Os endpoints cripto exigem `require_dashboard_user`, ao contrário de `/real-markets/radar/snapshot`, que é público. Uma sessão sem MFA recebe "sessão expirada ou sem MFA", não "não foi possível atualizar". Colapsar as duas causas reproduziria no painel o defeito de mensagem única já registrado para o login na seção 4 — o mesmo erro, na mesma base de código, duas vezes.

**Alertas de venue não reutilizam `.real-radar-alerts`.** Aquela classe é verde porque sinaliza oportunidade encontrada. Usá-la para "a OKX não respondeu" pintaria um erro de verde e comunicaria o oposto do que aconteceu. Daí `.crypto-scanner-alerts`, em âmbar. A reutilização de CSS é barata; a inversão de significado, não.

**Scanner desligado renderiza como configuração, não como erro.** `status: "DISABLED"` mostra "Scanner desligado" e o `detail` do backend. É o estado atual em produção, então é o primeiro que qualquer pessoa vê — um painel que parece quebrado nesse estado geraria investigação inútil.

**A falha do `/status` não apaga o painel.** O snapshot é a informação principal; o status é complementar. Se o segundo falhar, o painel mostra `STATUS_INDISPONÍVEL` nos contadores e preserva a tabela de rotas.

#### Regressão de encoding corrigida junto

`DASHBOARD_VIEWS` continha literalmente `"Vis?o Geral"` e `"Posi??es"` — mojibake antigo, anterior a esta fase. Como `dashboard.js:727` usa esse valor como título visível da página, o defeito estava na tela. Corrigido, com teste de regressão; nenhum teste dependia das strings quebradas.

Cuidado para o futuro: `dashboard.js` **é UTF-8 válido e sem BOM**, e acentos diretos funcionam — boa parte do arquivo já os usa. Os escapes `ç` do bloco do Radar são hábito, não exigência. Antes de assumir que o arquivo não aceita acento, verifique com `[System.IO.File]::ReadAllText` e um `UTF8Encoding` estrito.

#### Como validar sem executar JavaScript

A suíte não roda JS, então o contrato do front é verificado sobre o próprio fonte, como nas fases 12B, 14, 15 e 17. É rasteiro de propósito: pega remoção acidental de `id`, troca de endpoint e regressão de encoding, que são os defeitos que de fato ocorreram aqui. Para sintaxe, `node --check` cobre o que os testes não cobrem.

As asserções negativas são escopadas ao bloco cripto (`JS.split("const cryptoScannerState")[-1]`) para que um `POST` legítimo em outro painel não quebre esta fase.

### 21A — formato canônico e gravação de ciclos

Implementada em 14/08/2026. Primeiro incremento da Fase 21, em `backend/app/crypto_arbitrage/recording/`. Lógica pura, sem rede e sem banco: 1080 testes antes, 1121 depois.

```text
recording/format.py     RECORDING_SCHEMA_VERSION, RecordingHeader,
                        RecordedCycle, book_from_dict, dumps_line,
                        loads_line, reject_floats
recording/sinks.py      RecordingSink (Protocol), NullSink,
                        InMemorySink, JsonlFileSink, read_recording
recording/recorder.py   SamplingPolicy, CycleRecorder
domain/fees.py          +FeeSchedule.rates()
services/scanner_service.py  +recorder opcional
core/settings.py        4 variaveis CRYPTO_SCANNER_RECORDING_*
```

#### A decisão que sustenta a fase

**Gravar books e relatório juntos**, embora o relatório seja derivável dos books.

A redundância é o mecanismo de verificação: o replay recalcula a partir dos books e o resultado precisa bater com o `expected_report` gravado. Divergir significa que ou o motor mudou de comportamento ou a gravação perdeu informação, e nos dois casos queremos saber. É o que transforma "relatórios reproduzíveis" de intenção em teste executável, e dá rede de segurança para refatorar o motor de lucratividade depois.

Por isso `expected_report` fica como dicionário e não é reconstruído em `ScanReport`: seu papel não é ser usado, é ser comparado.

#### O cabeçalho carrega as regras, não um resumo delas

`CexCexScanner.status()` expõe `known_fee_entries`, uma contagem. Isso não serve: uma taxa diferente muda o resultado sem mudar a contagem. O cabeçalho grava a **tabela inteira**, via `FeeSchedule.rates()`, acrescentado nesta fase e ordenado por venue e instrumento — ordem de inserção vazando para o arquivo quebraria a comparação byte a byte.

#### Amostragem é temporal, nunca de profundidade

Truncar o book pareceria a economia óbvia: cinquenta níveis por venue por minuto somam rápido. Foi recusado.

O VWAP consome tantos níveis quanto a quantidade exigir. Um book truncado em dez níveis reproduz o relatório enquanto a quantidade couber em dez, e passa a divergir **exatamente nos ciclos mais interessantes**, os de pouca liquidez. Seria uma perda silenciosa, e concentrada onde mais importa. Se a economia de espaço for necessária um dia, o caminho é gravar menos ciclos, não ciclos menores.

Medição real: **16 KB por ciclo** com três venues e cinquenta níveis, o que dá cerca de 23 MB por dia a 60 s.

#### Duas camadas para recusar `float`, e por que a segunda existe

A primeira versão instalou um `default` no `json.dumps` que levanta diante de `Decimal` — sem ele, um `Decimal` esquecido viraria `float` em silêncio.

O teste `test_a_float_is_refused_too` falhou na primeira execução e mostrou o buraco: **o `default` nunca é chamado para `float`**, porque `float` é tipo nativo do codificador. Um `float` cru atravessaria a gravação inteira sem tocar em guarda nenhuma.

Daí `reject_floats`, que percorre a estrutura antes de serializar e recusa `float` em qualquer profundidade, informando o caminho até o valor. `int` e `bool` seguem permitidos — `cycle_index` e `sequence` são inteiros de verdade.

Vale como lição geral: **`default=` do `json` não é guarda contra `float`.** Quem escrever outro serializador neste projeto vai tropeçar no mesmo lugar.

#### Outras decisões

**`newline="\n"` explícito no arquivo.** No Windows o padrão do Python traduziria `\n` para `\r\n` na escrita, e a mesma gravação feita em Linux e em Windows deixaria de ser byte a byte idêntica — quebrando justamente a propriedade que a fase existe para garantir. Há teste conferindo os bytes.

**Decodificação mora na gravação, não no domínio.** Os modelos já sabem `to_dict`; o caminho de volta é responsabilidade de `recording/`, porque é ele que precisará lidar com esquemas antigos quando o domínio ganhar um campo. Pôr `from_dict` no domínio faria compatibilidade retroativa virar problema do domínio.

**A validação do domínio vale na leitura.** `book_from_dict` constrói um `OrderBookSnapshot` de verdade, então gravação corrompida — níveis fora de ordem, mercado cruzado, timestamp sem timezone — é recusada ao ler, em vez de virar dado bom dentro do replay.

**Gravar não derruba ciclo.** Falha de gravação vira `last_recording_error` no estado e o ciclo segue. O scanner é a função principal; a gravação é apoio.

**O arquivo só é aberto na primeira escrita.** Sessão que não grava nada não deixa arquivo vazio para trás.

**Desligada por default**, e o disco do Render Free é efêmero — a gravação útil é a feita localmente, que foi como os três ciclos reais de validação foram produzidos.

### 21B — replay determinístico

Implementada em 14/08/2026, em `backend/app/crypto_arbitrage/replay/`. Lógica pura, sem rede: 1121 testes antes, 1148 depois.

```text
replay/engine.py          VOLATILE_FIELDS, strip_volatile,
                          diff_payloads, rebuild_scanner,
                          CycleComparison, ReplayReport,
                          replay_cycle, replay_cycles, replay_file
recording/format.py       +fee_from_dict
opportunities/cex_cex.py  status() +freshness_clock_skew_ms
```

#### O achado que decidiu o desenho: o relatório não era determinístico

`Opportunity.opportunity_id` é `default_factory=lambda: str(uuid4())` — **aleatório por instância**. Duas varreduras sobre exatamente os mesmos books produzem relatórios diferentes. Sem tratar isso, o replay nunca reproduziria nada, e a Fase 21 inteira seria impossível como concebida.

Duas saídas existiam: tornar o `opportunity_id` derivável do conteúdo, ou excluí-lo da comparação.

Ficou a segunda, porque o que se quer verificar é o **cálculo**, não a identidade atribuída na construção. Mudar o `id` para um hash mexeria em modelo que já roda em produção desde a Fase 20, para benefício nenhum nesta fase.

Mas a exclusão é perigosa se for frouxa. "Comparar ignorando o que não bate" transformaria a verificação em teatro. Daí `VOLATILE_FIELDS`, uma lista **fixa, curta e documentada**, hoje com um único nome. Qualquer outro campo que passe a variar **quebra** a comparação — que é precisamente o aviso desejado. Há teste travando o conteúdo do conjunto, para que crescê-lo seja uma decisão consciente e não um reflexo diante de um teste vermelho.

#### A armadilha central: o relógio

`CexCexScanner.scan` recebe `now` e rejeita book stale. No replay, `now` precisa ser o `scanned_at` gravado.

Se fosse o presente, todo book teria idade de dias e cairia por frescor. O replay devolveria zero rotas — e, pior, o resultado **se pareceria com uma resposta legítima**: "o mercado não tinha oportunidade nessa janela". Um defeito que se disfarça de conclusão é o pior tipo, e é por isso que os books do teste são datados de janeiro: com o relógio errado, ele falha.

#### O que os testes provocam de propósito

Um replay que só sabe concordar não serve de rede de segurança. Os testes que mais importam forçam divergência:

- **relatório adulterado** — muda-se um `buy_vwap` gravado e a comparação precisa apontar o campo, com caminho;
- **taxa diferente no cabeçalho** — reproduz-se uma gravação feita a 0,1% sob um cabeçalho de 2%, e o resultado precisa divergir. É o que prova que a tabela de taxas do cabeçalho **governa de fato** o recálculo; se o replay lesse taxa de outro lugar, trocar o cabeçalho não mudaria nada;
- **motor que levanta** — vira `error` registrado no ciclo, não exceção escapando.

#### Lacuna da 21A corrigida aqui

O cabeçalho gravava `freshness_limit_ms` mas não `max_clock_skew_ms`, embora a folga de relógio faça parte da política e mude o veredito de frescor. Uma gravação não descrevia por inteiro as regras sob as quais foi produzida.

`CexCexScanner.status()` passou a expor `freshness_clock_skew_ms`. Gravações anteriores a 14/08/2026 não trazem o campo, e o replay cai no default de 500 ms — que era o valor efetivo, porque a fábrica nunca configurou outro. É a primeira vez que a decisão de pôr a decodificação em `recording/`, e não no domínio, paga: a compatibilidade retroativa ficou onde devia.

#### Verificação

Além dos 27 testes, o encaixe foi exercido contra as venues reais: quatro ciclos coletados de Binance, OKX e Bybit, gravados pela 21A e reproduzidos pela 21B.

```text
ciclos reais gravados e reproduzidos: 4
bateram: 4  |  divergiram: 0
reproduzivel: True
```

**`ReplayReport.is_reproducible` exige ao menos um ciclo.** Gravação vazia devolve `False`: ausência de evidência não é evidência de reprodução, e tratá-la como sucesso deixaria um replay sobre nada passar despercebido.

### 21C — fricção, margem e persistência

Implementada em 14/08/2026, em `backend/app/crypto_arbitrage/replay/`. Lógica pura, sem rede: 1148 testes antes, 1184 depois.

```text
replay/friction.py     FrictionModel, apply_friction,
                       apply_friction_to_books
replay/margin.py       RouteMargin, CycleMargin, MarginReport,
                       route_margin, cycle_margin, margin_report,
                       margin_report_for_file
replay/persistence.py  RoutePersistence, PersistenceReport,
                       compare_consecutive_cycles,
                       persistence_report,
                       persistence_report_for_file
```

#### Por que o alvo mudou

O roadmap pedia "latência/fills parciais" e "expected versus realized". Nenhum dos dois é entregável como escrito, e vale registrar por quê antes que alguém tente de novo.

**Latência não é replayável com estes dados.** A gravação é de sessenta segundos; latência de execução é de centenas de milissegundos. O book de duzentos milissegundos após a decisão não existe no arquivo e não vai existir neste formato. Qualquer número apresentado como "o que teria acontecido" seria invenção com aparência de medição — o mecanismo exato pelo qual backtests prometem lucro que a execução não entrega.

**"Expected versus realized" não tem o que comparar.** O scanner encontra **zero** rotas lucrativas em produção, então não existe `expected` de lucro para confrontar com nada.

O que os dados suportam são três perguntas, e os módulos têm o nome delas. Nenhum se chama `realized`.

#### `friction.py` — quanta fricção mata a rota

Modelo paramétrico com três premissas declaradas: `adverse_move_ratio` (o preço move contra nós), `depth_loss_ratio` (parte da profundidade exibida não é real) e `skipped_levels` (atores mais rápidos consumiram o topo).

Não mede o passado; mede a robustez da conclusão.

**Invariante central: fricção nunca melhora uma rota.** Asks só sobem, bids só descem, profundidade só diminui. Um modelo de estresse capaz de criar oportunidade estaria errado por construção, e há teste percorrendo vários níveis de fricção exigindo lucro monotonicamente não-crescente.

Efeito colateral útil dessa escolha: como asks sobem e bids descem, o spread só alarga e **o book degradado nunca cruza**, então a validação do domínio continua valendo sobre ele.

A fricção degrada **as duas pontas** do book. Um book gravado é usado tanto como compra quanto como venda por pares ordenados diferentes; degradar só um lado tornaria a fricção dependente do papel.

#### `margin.py` — quão longe da viabilidade

A pergunta que substitui o expected-versus-realized, e que é mais útil: um déficit de dois centavos e um de duzentos dólares são a mesma linha "Nenhuma ineficiência líquida" no painel, e significam coisas completamente diferentes.

`RejectedRoute` guarda apenas venues, motivo e estágio — **não** o `ProfitBreakdown`. Os números das rotas descartadas não existem na gravação. Mas os books existem, e é deles que o módulo recalcula tudo, para todos os pares ordenados, independentemente do que o scanner decidiu guardar.

`shortfall` devolve `None`, não zero, quando a rota nem é calculável — book raso, taxa desconhecida. Zero seria indistinguível de "faltou exatamente nada".

#### `persistence.py` — a diferença sobreviveu ao ciclo seguinte

Único dos três que usa **dado real** em vez de premissa: recalcula a rota do ciclo `n` com os books do ciclo `n+1`.

Não é latência, e o módulo diz isso na primeira linha. Sessenta segundos é ordens de grandeza acima de qualquer latência realista. O que se mede é durabilidade.

Usa **mediana**, não média: amostra pequena com um ciclo de book raso teria a média dominada pelo extremo.

Preserva os índices originais dos ciclos, porque gravação amostrada tem buracos deliberados — com `every_n_cycles=3`, ciclos consecutivos no arquivo estão a três minutos, não a um.

#### O que a análise disse sobre os dados reais

Rodada sobre quatro ciclos gravados de Binance, OKX e Bybit, `BTC/USDT`, quantidade `0.01`:

```text
sem friccao          4 ciclos, 0 com rota viavel
                     melhor deficit: 2.49 USDT
                     BINANCE->OKX   2.4902
                     BYBIT->OKX     2.4910
                     BINANCE->BYBIT 2.5161

friccao 10bps + 20%  melhor deficit: 3.75 USDT
perda de profundidade

persistencia         18 rotas comparadas, 0 viaveis
                     mediana da variacao do deficit: 0
```

Duas leituras que só a 21C tornou possíveis:

**O déficit é de ~2,49 USDT sobre um notional de ~600 USDT, ou cerca de 41 bps.** Os custos configurados somam 30 bps — 0,1% de taxa taker em cada perna, mais 5 bps de slippage e 5 bps de buffer. Ou seja, as venues estão alinhadas dentro de poucos bps, e **o custo domina o resultado**. As três melhores rotas ficam a menos de três centavos umas das outras, o que reforça que não há uma venue descolada; há um piso de custo.

**A mediana da variação do déficit entre ciclos consecutivos é zero.** A margem é estável ao longo do tempo, não oscilante.

Isso responde uma pergunta que estava em aberto desde a Fase 20B: **o gargalo é custo, não velocidade.** Trocar REST por WebSocket — que está implementado e parado desde a 19C2 — reduziria latência, e a latência não é o que separa estas rotas da viabilidade. Só taxa efetiva menor mudaria o resultado, o que aponta para a Fase 25, de contas privadas com taxa por conta, e não para mudança de transporte.

A amostra é de quatro ciclos e um par. Não sustenta conclusão sobre outros regimes de mercado, e o caminho para ampliar é gravação contínua — que exige persistência em banco, deixada de fora da 21A por decisão registrada.

### Duas medições que redirecionaram o roadmap — 14/08/2026

Feitas com a 21C recém-pronta, antes de escolher a fase seguinte. Custaram cerca de uma hora e pouparam uma fase inteira construída na direção errada. Ficam registradas porque o **método** vale mais que os números: medir antes de construir, com o instrumento que a fase anterior deixou pronto.

#### 1. Edge bruto por par — a hipótese foi refutada

Rodada sobre 18 pares nas três venues, notional normalizado em ~500 USDT para que a comparação fizesse sentido:

```text
LINK/USDT   +2,19 bps      DOGE/USDT   -1,37      ARB/USDT   -3,91
AVAX/USDT   +1,54          ETH/BTC     -1,00      PEPE/USDT  -3,93
XRP/USDT    +1,00          SOL/BTC     -0,84      APT/USDT   -3,96
BTC/USDT    +0,60          DOT/USDT    -2,24      SHIB/USDT  -4,66
ETH/USDT    +0,32          LTC/USDT    -2,29      ADA/USDT   -5,56
SOL/USDT     0,00          OP/USDT     -2,31
                           INJ/USDT    -2,99      custo: 40 bps
```

A hipótese era que pares menos líquidos teriam **mais** ineficiência. Os dados dizem o contrário, de forma sistemática: quanto menor a liquidez, pior o edge, e ele fica negativo.

A razão é estrutural. Arbitragem espacial consome liquidez nas **duas** pernas — compra no ask de uma venue, vende no bid de outra. Par ilíquido tem spread largo, e o spread largo é pago duas vezes. A ineficiência que se esperaria encontrar em mercado fino é consumida pelo próprio spread que o torna fino.

**Iliquidez não ajuda esta estratégia; atrapalha.** Isso enfraquece a Fase 22 como próximo passo: acrescentar venues não fecha um vão de dezoito vezes. Sobra para a 22 um argumento que esta medição **não** testou — Kraken e Coinbase atendem público e trilhos fiduciários diferentes dos três asiáticos medidos, e podem divergir por razão estrutural em vez de por iliquidez.

Armadilha encontrada no caminho: o alvo de notional foi aplicado em unidades de *quote*, o que para `ETH/BTC` virou 500 BTC e derrubou o par por profundidade. Era bug do script, não do mercado. Ao medir pares com quote não-USDT, o alvo precisa ser convertido.

#### 2. Funding — a primeira mecânica que fecha

Média de ~7 dias, anualizada, intervalo derivado dos timestamps:

```text
LINK  OKX      +10,69%        INJ   BINANCE   -4,64%
LINK  BINANCE   +9,50%        INJ   OKX       -3,64%
DOGE  OKX       +9,38%        INJ   BYBIT     -3,17%
OP    BINANCE   +8,90%        ARB   BINANCE   -2,36%
BTC   OKX       +7,68%        APT   OKX       -1,32%

custo de entrada e saida ~31 bps, pago em 10 a 25 dias
```

A diferença em relação ao espacial é de **unidade**, e é o ponto central: o edge espacial é evento único, o funding é fluxo recorrente. Comparar 2,19 bps com 7% ao ano diretamente seria erro grosseiro.

Ressalvas que precisam viajar junto do número, sob risco de o registro virar promessa:

- 7% ao ano está na faixa de aplicações **sem** risco de liquidação e **sem** capital preso em corretora. O excesso sobre elas é fino;
- os riscos são reais: liquidação da perna vendida, funding virando negativo (o INJ está assim nas três venues agora), risco de base na saída, risco de contraparte;
- é média móvel de sete dias, um regime só, não taxa futura;
- os maiores funding não estão nos pares mais líquidos — LINK, DOGE, OP. Funding alto costuma ser prêmio por risco.

### 31A — domínio de funding e parsers

Implementada em 14/08/2026, em `backend/app/crypto_arbitrage/funding/`. Lógica pura, sem rede: 1184 testes antes, 1223 depois, mais 9 de integração.

```text
funding/models.py   FundingRate, FundingSeries,
                    derive_interval_hours,
                    moment_from_milliseconds
funding/venues.py   FUNDING_VENUES, simbolos e requests por venue,
                    parse_binance_funding, parse_okx_funding,
                    parse_bybit_funding, FundingParseResult
domain/errors.py    +FundingDataError,
                    +FundingIntervalUnknownError
```

#### O intervalo é derivado, nunca assumido

Nem todo perpétuo liquida a cada oito horas — há pares em quatro e em uma. Supor oito onde são quatro **subestima o anualizado pela metade**, e onde são uma, por oito vezes. Como o erro é silencioso e plausível, o módulo levanta `FundingIntervalUnknownError` em vez de chutar, na mesma lógica de `FeeSchedule`, que nunca devolve taxa default.

A derivação usa **mediana** das diferenças, não média: uma liquidação faltando no histórico produz um intervalo dobrado, e a média carregaria esse buraco. Há teste com buraco proposital.

E quantiza o resultado, porque a Binance devolve `fundingTime` com jitter de milissegundos — `...000003`, três milésimos fora da hora cheia. Sem quantizar, o intervalo sairia `8.0000008`.

#### Média e mediana respondem perguntas diferentes

As duas são expostas, e a distinção está documentada porque confundi-las é fácil e caro:

- **média** é o estimador de **rendimento**. Funding é aditivo: o total recebido é a soma das taxas;
- **mediana** descreve o **regime típico** e é robusta a picos.

Usar a mediana como estimador de rendimento apagaria justamente os picos — e os picos são o único momento em que a estratégia compensa. Há teste provando que um pico move a média e não a mediana.

#### Detalhes que só a resposta real mostrou

Os formatos foram confirmados contra as APIs em 14/08/2026, antes de uma linha de código, e três coisas apareceram:

- a **OKX** traz **dois** campos de taxa no histórico, `fundingRate` e `realizedRate`. O realizado é o que de fato foi liquidado, e é o que interessa a quem mede rendimento. Nas amostras coincidiram; o parser prefere o realizado e cai no outro quando ausente;
- a **Bybit** nomeia o instante `fundingRateTimestamp`, não `fundingTime`, e o entrega como string;
- as venues divergem sobre devolver do mais novo ou do mais antigo, então `FundingSeries` **sempre** reordena cronologicamente.

`days_to_recover` devolve `None` quando o funding médio não é positivo, em vez de um número enorme — que sugeriria bastar esperar mais.

Funding é legitimamente negativo, então nada de `ensure_non_negative` sobre a taxa. O INJ estava negativo nas três venues no dia da medição.

#### Fumaça de integração

`tests/test_integration_funding_smoke.py`, marcado `integration`, 9 testes fora da suíte padrão. Confere que as três venues parseiam, que o intervalo é derivável e que o anualizado cai em faixa sã.

Esse último é guarda contra **erro de unidade**, não previsão de mercado: funding de BTC fora de −200% a +200% ao ano indicaria que interpretamos a escala errado, tratando percentual como fração.

O teste de intervalo exige 8h e vai falhar se alguma venue mudar — que é exatamente o ponto. Melhor falhar visível do que anualizar errado em silêncio.

### 31B — coletor de funding e API

Implementada em 15/08/2026. 1223 testes antes, 1266 depois.

```text
funding/source.py        FundingSource
funding/service.py       FundingMonitorService
funding/factory.py       build_funding_service,
                         get_funding_service, parse_pairs
api/routers/crypto_funding.py  GET /crypto/funding/snapshot
                               GET /crypto/funding/status
core/settings.py         8 variaveis CRYPTO_FUNDING_*
scheduler/tasks.py       +crypto_funding_background_task
core/application.py      registro condicional do job e do roteador
```

A forma é a da Fase 17, repetida de propósito: single-flight com `Lock` de thread, snapshot em memória, ler não coleta, desligado por default, autenticação no roteador e não rota a rota. As diferenças são de domínio, não de arquitetura — com duas exceções que valem registro justamente porque copiar a regra do scanner seria o caminho fácil e errado.

#### O intervalo acompanha o dado, não o hábito — e depois esbarrou na hospedagem

Default de **900 segundos**, não 60.

Funding liquida a cada oito horas. Copiar o intervalo do scanner de books coletaria 480 vezes mais rápido do que o dado muda, e o único efeito seria carga upstream — contra a mesma venue que já baniu o IP compartilhado do Render uma vez. O intervalo de um coletor deve sair da taxa de mudança do dado, não de outro coletor que por acaso existia antes.

**O raciocínio estava certo e ainda assim o número estava errado.** Em produção, `900` foi baixado para **300** em 16/08/2026, e o motivo não é o dado — é a hospedagem.

O Render Free recicla o processo assim que o tráfego de entrada para, e a janela é da ordem de quinze minutos. Medição na seção 4. Com intervalo de 900 s, o primeiro ciclo de funding dispara **exatamente na fronteira** em que o processo tende a cair, então só coleta se alguém estiver navegando no dashboard por quinze minutos seguidos. Foi por isso que a primeira ativação mostrou `Ciclos 1` e o painel aparecia vazio nas visitas seguintes.

O coletor da Fase 17 nunca sofreu disso porque cicla a cada 60 s: qualquer janela acordada de um minuto já produz dado.

A 300 s caem três ciclos por janela de quinze minutos em vez de um na borda. O custo upstream continua desprezível — 5 pares × 3 venues a cada 5 minutos dá **1 requisição por minuto por venue**, exatamente o que o scanner de books já faz desde 12/08/2026 sem incidente.

**A lição generalizável, que vale para qualquer coletor futuro:** o intervalo tem **dois** tetos, não um. O de cima é a taxa de mudança do dado — passar dele é desperdício e carga upstream. O de baixo é a janela de vida do processo — passar dele é um coletor que quase nunca roda. A 31B enxergou o primeiro e não o segundo. Enquanto a hospedagem hibernar, nenhum intervalo deve chegar perto de quinze minutos, por mais lento que o dado seja.

#### Uma venue basta

O scanner de books exige **duas**, porque arbitragem espacial compara venues. Funding é observação **por** venue: com uma só já há o que monitorar.

A validação de configuração reflete a diferença em vez de copiar a regra. É o tipo de detalhe que passa despercebido e depois impede alguém de monitorar uma venue isolada sem motivo nenhum.

#### Outras decisões

**Série curta demais não anualiza.** Entra no retrato com `interval_error` e sem `annualized_percent`. Anualizar com intervalo chutado é exatamente o que a 31A recusa, e o coletor não podia reintroduzir isso pela porta dos fundos.

**Ordem estável das entradas**, por par e depois por venue. Sem isso o painel se reordenaria a cada ciclo conforme a ordem de chegada da rede.

**Chave de erro por venue *e* par** (`OKX:BTC/USDT`), diferente do scanner, que erra por venue apenas. Aqui a mesma venue pode falhar num par e responder noutro — tipicamente quando o par não existe como perpétuo.

**Circuit breaker reaproveitado** da Fase 31 anterior, com os defaults da biblioteca em vez de settings próprios. Menos botões; se um dia precisar de ajuste separado do scanner, acrescenta-se.

#### Validação contra as venues reais

```text
ciclo READY, 9 series (3 venues x 3 pares), 0 falhas, 0 erros

BTC/USDT   BINANCE  8.00h   6.84%   16.5 dias
BTC/USDT   OKX      8.00h   7.68%   14.7
BTC/USDT   BYBIT    8.00h   4.52%   25.0
LINK/USDT  OKX      8.00h  10.69%   10.6
LINK/USDT  BINANCE  8.00h   9.50%   11.9
```

Os números **batem exatamente** com os do script avulso de 14/08/2026, o que é a evidência que interessa: o caminho produtivo calcula o mesmo que a medição que motivou a fase. Se divergissem, um dos dois estaria errado e não haveria como saber qual.

#### Ligado em produção — 15/08/2026

`CRYPTO_FUNDING_ENABLED=true` definido no painel do Render, com cinco pares:

```text
CRYPTO_FUNDING_PAIRS=BTC/USDT,LINK/USDT,DOGE/USDT,OP/USDT,INJ/USDT
CRYPTO_FUNDING_INTERVAL_SECONDS=300     # baixado de 900 em 16/08/2026
```

Primeiro ciclo: **15 séries de 15 esperadas, 0 falhas, READY**.

O intervalo foi corrigido no dia seguinte, quando ficou claro que 900 s cai na fronteira da hibernação do Render Free — a decisão está logo acima, e a medição na seção 4.

Esse 15 de 15 é a prova em produção da correção do limitador. Cinco pares em três venues disparam quinze requisições paralelas contra um balde de capacidade dez; com o código anterior, **cinco teriam sido recusadas em silêncio** e o painel mostraria dez linhas com cara de completo. O monitor foi ligado no primeiro dia em que isso era seguro.

A aritmética foi conferida por fora, e fecha sozinha:

- `0,0100%` por 8 h × 3 por dia × 365 = **10,95%**, exatamente o "Anual (mediana)" que se repete em vários pares. Esse valor é a **taxa-base** dos perpétuos, e serve de âncora: erro de unidade não cairia num número derivável a mão;
- dias para pagar a entrada, LINK/OKX: 31 bps ÷ (10,73%/365) = 10,5, painel mostra 10,6. OP/Bybit: 0,0031 ÷ (4,00%/365) = 28,3, painel mostra 28,3;
- BTC contra 14/08: Binance 6,87% (era 6,84), OKX 8,10% (era 7,68), Bybit 4,64% (era 4,52). Deriva de um dia numa média móvel de sete;
- LINK/OKX em 10,69%, idêntico à medição que motivou a fase;
- intervalo derivado em 8,00 h nas quinze séries.

##### O caso do OP: a distinção média/mediana deixou de ser teórica

| OP/USDT | Média a.a. | Mediana a.a. |
|---|---:|---:|
| BINANCE | 7,53% | 10,95% |
| BYBIT | **4,00%** | **10,95%** |
| OKX | 5,63% | 10,95% |

A mediana diz 10,95% nas três venues; a média, entre 4% e 7,5%. **Ler a mediana como rendimento superestimaria o OP na Bybit em 2,7 vezes.**

É a primeira ocorrência em produção do caso que a 31A antecipou ao expor as duas medidas com a distinção documentada. O OP fica *tipicamente* na base e leva quedas negativas que a mediana apaga — e são exatamente essas quedas que corroem o carrego. A decisão de expor as duas, em vez de escolher uma, se pagou aqui.

O INJ mostra o mesmo invertido: média −9,57% contra mediana −1,40% na Binance, negativo nas três venues. E a última taxa, −0,0429%, é cinco vezes a média — o regime negativo estava **acelerando no instante da coleta**, não é resíduo do histórico. O `nunca` na coluna de dias é a 31C funcionando: número grande sugeriria bastar esperar mais.

##### Duas perguntas que a primeira coleta abriu

**A Bybit é sistematicamente menor em 5 de 5 pares** — BTC 4,64 contra 6,87/8,10; LINK 4,85 contra 9,50/10,69; OP 4,00 contra 7,53/5,63; DOGE 5,46 contra 7,13/9,34. Cinco de cinco não é ruído.

Pode ser real, porque venues divergem em funding. Mas atenção ao raciocínio: a consistência com a medição de 14/08 **não distingue as hipóteses**, já que as duas atravessaram o mesmo parser. Confirmar uma série da Bybit contra a página pública dela é a checagem que ainda não foi feita, e ela precisa vir antes de qualquer decisão que use esse número.

**Respondida em 16/08/2026: a Bybit paga menos mesmo, e o parser está certo.**

A verificação foi escrita **sem usar nada de `funding/venues.py`** — aritmética do zero, em `Decimal`, direto do JSON cru das três venues. Esse era o ponto: reaproveitar nosso parser faria um eventual defeito se confirmar sozinho, que é precisamente a armadilha que a pergunta apontava.

```text
BTC/USDT, 21 amostras, calculo independente

BYBIT     8h   anual(media)=4,83%   anual(mediana)=4,51%
BINANCE   8h   anual(media)=6,69%   anual(mediana)=7,30%
OKX       8h   anual(media)=8,12%   anual(mediana)=9,04%
```

A **mediana da Bybit bate exatamente** com a do painel — 4,51% nos dois. A média deu 4,64% no painel e 4,83% na conferência, e a diferença tem causa identificada: uma liquidação nova entrou na janela entre uma coleta e outra, então as 21 amostras não são as mesmas. Que a mediana coincida é a confirmação mais forte, justamente por ser robusta a esse deslocamento.

As taxas cruas mostram que também não é teto artificial: variam de 0,0003% a 0,0098%, com média genuinamente menor. **As cinco linhas da Bybit no painel são confiáveis.**

Método que vale reter: quando a dúvida é "o número está errado ou o mundo é assim?", a checagem só serve se **não compartilhar código** com o que se quer verificar. Repetir a medição com o mesmo parser teria dado o mesmo resultado nas duas hipóteses.

**O spread entre venues é maior que o próprio carrego.** LINK a 10,69% na OKX e 4,85% na Bybit são 5,8 pontos no mesmo par e no mesmo instante. Isso sugere uma mecânica não medida: vendido no perpétuo de uma venue e comprado no de outra coleta a diferença sem tocar em spot.

Fica registrado como **candidato, não recomendação** — são derivativos nas duas pernas, então a pergunta regulatória da seção 23 não só continua como dobra.

### 22A — funding público de Gate.io e KuCoin

Implementada em 16/08/2026, fora da ordem original da Fase 22 e com alvo diferente do que ela previa. 1290 testes antes, **1305** depois, mais 34 de integração — sendo que 6 desses 34 apareceram sozinhos, porque `test_integration_funding_smoke.py` parametriza sobre `FUNDING_VENUES` e passou a cobrir as duas venues novas sem uma linha a mais.

```text
funding/models.py             +moment_from_seconds
funding/venues.py             +GATE, +KUCOIN, unidade de tempo por venue,
                              recusa explicita de float em _build
funding/factory.py            decimal_numbers=True no transporte
connectors/http_transport.py  +decimal_numbers (opt-in)
tests/test_phase22a_gate_kucoin_funding.py            +15
tests/test_integration_gate_kucoin_funding_smoke.py   +8 (integration)
```

Por que 22A e não 22: a Fase 22 do roadmap é sobre **books públicos** de Kraken, Coinbase e KuCoin, para arbitragem espacial. Esta entrega é de **funding**, nas venues que o usuário escolheu em 16/08/2026, e serve ao carrego — não à arbitragem espacial, que a medição de 14/08 já mostrou inviável. Reaproveita o número da fase para não inventar outro, com o escopo dito.

Somente dados públicos: nenhuma credencial, nenhuma conta privada, nenhuma execução.

#### As duas venues quebraram premissas que as três primeiras deixaram passar

Formatos confirmados contra as APIs reais **antes de uma linha de código**, como a seção 29 exige. Foi o que fez as duas armadilhas aparecerem cedo.

**A Gate.io publica o instante em segundos.** As outras quatro usam milissegundos, e `moment_from_milliseconds` alimentado com segundos devolve uma data de **1970 sem erro nenhum** — o intervalo derivado sai mil vezes menor e o anualizado infla por 876.000, transformando 0,0015% em 1.314% ao ano. A faixa de sanidade da 31A pegaria, mas melhor não criar o erro do que confiar em pegá-lo. A unidade passou a ser **declarada pela venue**, via o parâmetro `moment` de `_build`, em vez de assumida por todos.

**A KuCoin publica a taxa como número JSON**, `1.1e-05`, e não como string. Com o decodificador padrão isso vira `float` antes de qualquer código nosso rodar.

#### O laundering que já existia, e que só uma venue nova revelaria

Aqui está o achado que vale mais que a fase. A primeira suposição foi que o domínio recusaria o float, porque `to_decimal` levanta `PrecisionError`. **Errado.** O `_build` fazia `rate=str(raw_rate)`, e o teste mostrou o que isso produz:

```text
aceitos: 1   descartados: 0
rate = Decimal('0.000011')
```

Não é fail-closed: é conversão silenciosa. Exatamente a que a Fase 18 recusou ao proibir `float` em `to_decimal` — *"uma conversão silenciosa cumpriria a letra e violaria o espírito"* — reintroduzida por um `str()` no caminho do parser, e latente desde a 31A porque Binance, OKX e Bybit publicam string.

A correção tem duas camadas, e as duas são necessárias:

- **`decimal_numbers` no transporte**, decodificando com `json.loads(..., parse_float=Decimal)`. Assim o float **nunca existe**, em vez de ser convertido depois;
- **`_build` recusa `float` explicitamente**, mandando a entrada para `skipped` com o motivo. É a guarda que faz esquecer a primeira camada falhar alto.

A segunda camada provou seu valor no mesmo dia: os testes de fumaça da 31A, que decodificavam com `response.json()`, passaram a falhar para a KuCoin com série vazia. Falha barulhenta, causa óbvia no motivo do `skipped`. Sem ela, aqueles testes teriam passado com taxas laundered e ninguém saberia.

Lição irmã da que a 21A registrou sobre `default=` do `json` não ser guarda contra float: **`str()` também não é**. As duas conversões parecem inofensivas e as duas apagam a fronteira que a seção 28 existe para manter.

**`decimal_numbers` é opt-in de propósito.** O scanner de books em produção segue com o comportamento anterior, sem mudança de alcance — a mesma disciplina do `wait_for_rate_limit`.

#### Outros detalhes que só a resposta real mostrou

- a **KuCoin** herdou do BitMEX o ticker `XBT` para o bitcoin, e perpétuo leva sufixo `M`: `XBTUSDTM`. Símbolo errado devolve **lista vazia**, que se disfarça de "a venue não lista esse par" — o pior desfecho, porque parece resposta;
- o endpoint de funding da KuCoin **não aceita `limit`**: filtra por janela `from`/`to` em milissegundos. A quantidade pedida é convertida em janela com folga de dois dias, para que um par de 4 h também devolva amostras suficientes;
- a **Gate.io declara** `funding_interval: 28800` no endpoint de contrato. Não passamos a usá-lo — derivar continua certo —, mas serve de conferência cruzada.

Um teste da 31A precisou ser reescrito: ele exigia literalmente `5` entre os parâmetros de toda venue, o que era verdade para as três primeiras e virou falso com a KuCoin. Passou a cobrar a **intenção** — a amostragem pedida chega de alguma forma, por `limit` ou por janela — em vez do mecanismo de uma venue específica.

#### Ciclo real com as cinco venues

```text
10 series (5 venues x 2 pares), 0 erros, intervalo 8.00h em todas

BTC/USDT   BINANCE   6,690%      LINK/USDT  OKX       10,693%
BTC/USDT   BYBIT     4,833%      LINK/USDT  BINANCE    9,609%
BTC/USDT   GATE      6,017%      LINK/USDT  KUCOIN     7,527%
BTC/USDT   KUCOIN    6,753%      LINK/USDT  GATE       6,867%
BTC/USDT   OKX       8,121%      LINK/USDT  BYBIT      4,440%
```

Os três valores de BTC que já tinham conferência independente batem na terceira casa: Bybit 4,833 contra 4,83, Binance 6,690 contra 6,69, OKX 8,121 contra 8,12. Mesma evidência que a 31B buscou — o caminho produtivo calcula o mesmo que a verificação externa.

**Resultado que interessa à estratégia, e é negativo:** Gate.io e KuCoin ficam no **meio do pelotão**, não acima. Nenhuma das duas paga mais que a OKX, que segue liderando nos dois pares. Acrescentar essas venues **não revelou funding melhor** — revelou que o que já monitorávamos cobria bem o espectro.

O que as cinco venues fazem é alargar o spread entre a maior e a menor: em LINK, 10,69% na OKX contra 4,44% na Bybit são **6,25 pontos**. Isso reforça o candidato já registrado no bloco da 31B — perpétuo contra perpétuo — sem torná-lo recomendação.

#### Defeito encontrado ao ligar em produção — corrigido em 16/08/2026

As cinco venues foram ligadas em produção no mesmo dia, e o painel entregou as 25 séries sem falha. O defeito não estava nos erros: estava numa coluna que passa despercebida.

```text
Par        Venue     ...  Amostras
BTC/USDT   BINANCE   ...  21
BTC/USDT   BYBIT     ...  21
BTC/USDT   GATE      ...  21
BTC/USDT   KUCOIN    ...  27     <-
BTC/USDT   OKX       ...  21
```

**A KuCoin era medida sobre 9 dias e as demais sobre 7.** Causa direta da 22A: como o endpoint dela não aceita `limit` e filtra por `from`/`to`, a janela foi calculada com folga de dois dias para cobrir pares de 4 h — e a folga virou **dado real** em vez de margem.

O estrago não é acadêmico, porque o painel existe para comparar venues lado a lado, e a comparação deixou de ser entre iguais.

Medição do mesmo instante, `INJ/USDT` na KuCoin:

```text
27 amostras  ->  +0,79%     parecia divergir das outras quatro
21 amostras  ->  -1,06%     negativo, como as outras
```

As seis liquidações extras eram de 8 e 9 de agosto, **anteriores à virada do funding, e todas positivas**. O painel exibia uma divergência entre venues que **não existia** — e ela chegou a ser registrada aqui como achado digno de nota, com a hipótese de a KuCoin ter mecânica de contrato diferente. Era artefato nosso.

**E o viés não tem direção fixa.** No mesmo instante, o BTC ia de 8,08% para 6,95% com a janela maior — para baixo, ao contrário do INJ. Isso é pior que um viés constante: não dá para corrigir de cabeça ao ler a tabela, o que torna a normalização obrigatória e não cosmética.

**Correção:** `FundingSource.fetch_series` passou a truncar em `samples`, mantendo as **mais recentes**. Ficou como invariante de toda venue, e não remendo na KuCoin — se alguma outra passar a devolver mais do que o pedido, entra normalizada em vez de contaminar a comparação em silêncio.

Verificação, mesmo ciclo, depois da correção: `INJ/USDT` na KuCoin em **−0,93%**, e o BTC subindo de 6,95% para 8,63%.

Três lições que valem para os próximos coletores:

1. **Contar não basta; é preciso contar a mesma coisa.** O pré-voo de 15/08 ensinou a conferir o número de séries, e ele passou — 25 de 25. O que ninguém conferia era se as séries eram **comparáveis entre si**;
2. **Folga de parâmetro vira dado.** Pedir com margem é hábito saudável em requisição, e traiçoeiro quando o excedente entra na estatística. Quem pede com folga precisa cortar na volta;
3. **O sintoma foi uma coluna secundária.** Não houve erro, alerta nem contagem errada — só `27` onde as vizinhas diziam `21`. Painel que mostra o tamanho da amostra permitiu enxergar; sem essa coluna, o artefato teria virado conclusão sobre o mercado.

### 31C — painel do monitor de funding

Implementada em 15/08/2026. Fecha a Fase 31. 1266 testes antes, 1282 depois.

```text
dashboard/templates/dashboard.html   painel, navegacao, cache-buster
dashboard/static/js/dashboard.js     bloco cryptoFundingState
dashboard/static/css/dashboard.css   alertas, funding negativo
tests/test_phase31c_funding_panel.py +16 testes
```

Mesma forma da 20D, incluindo as lições que ela registrou: o painel só lê `/snapshot` e `/status`, `401` e `403` têm mensagem própria separada de falha do monitor, desligado renderiza como configuração e não como erro, e a falha do `/status` não apaga o painel.

#### Decisões próprias desta fase

**Atualiza a cada 5 minutos, não 60 segundos.** O coletor roda a cada 15 minutos e o funding liquida a cada 8 horas. Atualizar no ritmo do scanner de books só redesenharia o mesmo retrato — e há teste proibindo `60000` no bloco, para que copiar o painel vizinho não traga o número junto.

**Funding negativo é marcado em vermelho.** Basis invertido significa que quem está comprado no perpétuo **paga** em vez de receber, e um sinal de menos passa batido numa tabela cheia de percentuais. Foi o caso real do INJ nas três venues no dia da medição.

**Série sem intervalo derivável ocupa a linha com o motivo**, não com um número. É a recusa da 31A propagada até a tela: anualizar com intervalo chutado erraria em silêncio, e o painel seria o último lugar onde alguém notaria.

**`days_to_recover` nulo mostra "nunca"**, não um número grande. Um número grande sugeriria que bastaria esperar mais; quando o funding médio é negativo, a entrada jamais se paga.

#### O teste de cache-busting deixou de fixar a versão

O teste da 20D exigia literalmente `v=20d-crypto-1`, então esta fase o quebrou ao bumpar. Foi reescrito para ser agnóstico de fase: extrai a versão do JS e do CSS, exige que sejam **iguais** — bumpar só uma entrega metade do painel antigo — e que não estejam na lista de versões já aposentadas.

A troca importa. Fixar a versão obriga a editar o teste a cada fase, e editar uma igualdade é gesto automático; acrescentar à lista de aposentadas é registrar o que saiu. A proteção sobrevive ao hábito.

#### Validação

```text
node --check dashboard.js       sintaxe aprovada
dashboard.js                    UTF-8 estrito, sem BOM

painel renderizado com o monitor ligado, ciclo real:
  BTC/USDT   OKX      8.00h   7,89%   14,3 dias
  BTC/USDT   BINANCE  8.00h   6,90%   16,4
  BTC/USDT   BYBIT    8.00h   4,57%   24,8
  LINK/USDT  OKX      8.00h  10,69%   10,6
  LINK/USDT  BINANCE  8.00h   9,50%   11,9
  LINK/USDT  BYBIT    8.00h   5,62%   20,1

snapshot 200 READY, 6 series, 0 erros, flags de execucao falsas
```

### Defeito encontrado no pré-voo de ligar o funding — 15/08/2026

Corrigido antes de ligar em produção, e o modo de descoberta é a lição: a checagem de pré-voo era conferir se os pares recomendados existiam como perpétuo nas três venues. Existiam — mas o ciclo devolveu **10 séries de 12 esperadas**, e os dois erros não eram da venue:

```text
BYBIT:OP/USDT   -> Limite local atingido. Aguarde 0.169s
BYBIT:BTC/USDT  -> Limite local atingido. Aguarde 0.169s
```

Doze requisições disparadas em paralelo contra um balde de capacidade dez. **Determinístico, não intermitente**: perderíamos duas séries todo ciclo, em silêncio, e o painel mostraria dez linhas como se fosse o esperado.

O scanner de books nunca expôs isso porque faz três requisições por ciclo. O monitor de funding multiplica venues por pares, e quatro pares já estouram o balde.

**O defeito não era o limitador — era a reação a ele.** `HttpxRestTransport` recusava a própria requisição quando o próprio limitador preventivo negava. Isso não protege a venue de coisa alguma: só abre buraco no dado. A seção 19C1 justifica o limitador dizendo que *esperar localmente* é mais barato que ser bloqueado pela venue, e recusar não é esperar.

Correção: `wait_for_rate_limit`, opt-in no transporte. Em modo de espera, aguarda o balde repor e segue; fora dele, o comportamento anterior é preservado, então o scanner de books não mudou. A espera é **limitada** por `maximum_wait_seconds` — sem teto, uma configuração absurda travaria o ciclo inteiro em silêncio, trocando um defeito visível por um pior.

Verificação: 12 de 12 séries, zero erros, 1,36 s de ciclo. Confirmada em produção em 15/08/2026 com 15 de 15, ao ligar o monitor com cinco pares.

**A espera limitada cria um teto que nenhuma validação de boot avisa.** Com o balde de capacidade 10, reposição de 5/s e `maximum_wait_seconds=5.0`, a última requisição de um ciclo de `N` espera cerca de `(N − 10) / 5` segundos:

```text
 4 pares x 3 venues = 12 req   ~0,4 s
 6 pares x 3 venues = 18 req   ~1,6 s
11 pares x 3 venues = 33 req   ~4,6 s   <- teto pratico
12 pares x 3 venues = 36 req   estoura
```

Passando daí o ciclo volta a perder séries — mas agora **de forma visível**, com o erro dizendo que a espera se esgotou, e não em silêncio como antes da correção. Quem ampliar `CRYPTO_FUNDING_PAIRS` além de onze pares precisa subir a capacidade do balde junto.

Há teste reproduzindo a forma exata do defeito — doze corrotinas em paralelo contra um balde de dez — e outro garantindo que a espera local **não** mascara `418` da venue. Os dois lados importam: esperar por conta própria é certo, engolir recusa da venue não.

O relógio do balde é injetado nos testes, e `asyncio.sleep` é substituído por um avanço do relógio. Limitador testado esperando de verdade não é testado.

### Pendências sem fase — UX de login e exposição da API

Implementada em 12/08/2026 na branch `feature/auth-ux-and-docs-hardening`, merjada na `main` pelo commit `2ccfa3f` no mesmo dia e implantada no push seguinte. 997 testes antes, 1027 depois. Fecha as três pendências que a seção 23 listava sem fase atribuída e que já duravam dez dias.

```text
dashboard/static/js/auth.js       guarda de checkExistingSession
auth/session_client.py            +mask_email, +_provider_error_context, logs
auth/router.py                    +stage no _translate_auth_error, login em 2 try
core/settings.py                  +API_DOCS_ENABLED
core/application.py               docs_url/redoc_url/openapi_url condicionais
dashboard/router.py               +api_docs_enabled no contexto do template
dashboard/templates/dashboard.html  link "API Docs" sob {% if %}
tests/test_auth_ux_and_docs_hardening.py   +30 testes
```

Os dois defeitos de login estão detalhados na seção 4, onde o diagnóstico original já morava. O que vale registrar aqui é a decisão sobre `/docs`.

#### `/docs` não foi protegido — foi retirado do registro

A alternativa óbvia era exigir `require_dashboard_user` nas três rotas, como fez a 20C. Foi descartada: uma rota protegida responde `401`, e `401` confirma que ela existe. O `/openapi.json` descreve a superfície inteira da API — os 169 KB incluem as rotas cripto que exigem autenticação para serem *chamadas*, mas não para serem *descobertas*. Fechar a chamada e deixar o catálogo aberto resolve metade do problema.

Com `API_DOCS_ENABLED=false`, `docs_url`, `redoc_url` e `openapi_url` recebem `None` no construtor do `FastAPI` e as três rotas **não chegam a ser registradas**. A resposta é `404`, indistinguível de rota inexistente. Há teste exigindo `404` e não `401`, justamente para que ninguém "melhore" isso trocando por autenticação depois.

**O default é `false`, inclusive em DEBUG.** Não há gate por `DEBUG` como no health interno da 12A: quem quiser `/docs` no ambiente local precisa pôr `API_DOCS_ENABLED=true` no `.env`. Duas razões — o default de um campo é o que protege quem esquece de configurar, e separar a flag de `DEBUG` permite abrir a documentação num ambiente de homologação sem ligar `DEBUG` junto, que afrouxaria HTTPS e health interno.

#### Duas pontas que a mudança arrastou

Fechar a rota deixaria dois lugares apontando para um `404`:

- `GET /` anunciava `"documentation": "/docs"` incondicionalmente. Agora devolve `None` quando a flag está desligada;
- o dashboard tinha um link fixo "API Docs" na navegação lateral. O template recebeu `api_docs_enabled` no contexto e o link vive sob `{% if %}`.

São o tipo de ponta solta que só aparece clicando. Cada uma tem teste nos dois estados da flag.

#### `app.openapi()` continua funcionando

Só a **rota HTTP** foi removida; o método que monta o esquema em memória não foi tocado. `test_shadow_execution_runtime.py` chama `app.openapi()` para inspecionar rotas e continua passando. Há teste específico fixando isso, porque a confusão entre as duas coisas é o erro provável de quem revisitar o assunto.

---

## 6. Configurações da Fase 17

Defaults:

```text
REAL_OPPORTUNITY_BACKGROUND_COLLECTOR_ENABLED=false
REAL_OPPORTUNITY_BACKGROUND_INTERVAL_SECONDS=60
REAL_OPPORTUNITY_BACKGROUND_LIMIT_PER_CONNECTOR=20
REAL_OPPORTUNITY_BACKGROUND_FEE_BUFFER=0.02
REAL_OPPORTUNITY_BACKGROUND_NEAR_THRESHOLD=0.05
REAL_OPPORTUNITY_BACKGROUND_CONCURRENCY=8
REAL_OPPORTUNITY_SNAPSHOT_MAX_AGE_MULTIPLIER=3
REAL_OPPORTUNITY_FORCE_REFRESH_COOLDOWN_SECONDS=30
```

Validações:

- intervalo: 30–3600;
- limite: 1–100;
- fee/near threshold: 0–0.25;
- concorrência: 1–20;
- multiplicador de idade do snapshot: 1–10;
- cooldown de force refresh: 0–3600, sendo `0` desativação total;
- coletor exige `SCHEDULER_ENABLED=true`.

Ativação futura no Render, somente depois de commit/merge/deploy autorizados:

```text
REAL_OPPORTUNITY_BACKGROUND_COLLECTOR_ENABLED=true
REAL_OPPORTUNITY_BACKGROUND_INTERVAL_SECONDS=60
REAL_OPPORTUNITY_BACKGROUND_LIMIT_PER_CONNECTOR=20
REAL_OPPORTUNITY_BACKGROUND_FEE_BUFFER=0.02
REAL_OPPORTUNITY_BACKGROUND_NEAR_THRESHOLD=0.05
REAL_OPPORTUNITY_BACKGROUND_CONCURRENCY=8
REAL_OPPORTUNITY_SNAPSHOT_MAX_AGE_MULTIPLIER=3
REAL_OPPORTUNITY_FORCE_REFRESH_COOLDOWN_SECONDS=30
```

Persistência existente:

```text
REAL_OPPORTUNITY_PERSISTENCE_ENABLED=true
REAL_OPPORTUNITY_DATABASE_URL=<SESSION POOLER SECRET>
REAL_OPPORTUNITY_PERSISTENCE_HISTORY_LIMIT=60
REAL_OPPORTUNITY_CACHE_TTL_SECONDS=45
```

---

## 7. Arquitetura atual

### API

```text
backend/app/core/application.py
backend/app/main.py
backend/app/api/routers/
```

### Configurações

```text
backend/app/core/settings.py
```

Toda configuração nova deve ter default seguro e validação fail-closed.

### Scheduler

```text
backend/app/scheduler/scheduler.py
backend/app/scheduler/tasks.py
```

APScheduler:

```text
coalesce=true
max_instances=1
misfire_grace_time=30
```

Jobs conhecidos:

```text
market_update_task
shadow_runtime_task
real_opportunity_background_task
```

### Event bus

```text
backend/app/events/event.py
backend/app/events/event_bus.py
backend/app/events/listener.py
```

Evento conhecido: `market.updated`.

### Conectores

```text
backend/app/connectors/
backend/app/real_markets/
```

Existentes: Mock, Hyperliquid read-only, Polymarket e Kalshi.

### Paper/Shadow

```text
backend/app/paper/
```

Objetivos: simular, auditar e validar sem modificar saldo real.

### Dashboard

```text
backend/app/dashboard/templates/dashboard.html
backend/app/dashboard/static/js/dashboard.js
```

Exibe autenticação, status, portfólio Paper, oportunidades, Radar Real, tendências e snapshot.

---

## 8. Invariantes de segurança

Estas flags devem permanecer falsas fora de uma futura execução explicitamente autorizada:

```text
paper_execution_authorized
live_authorization
execution_authorized
live_execution
financial_execution
next_step_authorized
automatic_execution_authorized
order_submission_available
wallet_signing
private_key_access
credential_access
exchange_endpoint_available
```

Regras:

1. Dados reais podem ser usados em modo read-only.
2. Shadow não modifica Paper.
3. Paper não modifica conta real.
4. Testnet não autoriza mainnet.
5. API key não implica permissão de trade.
6. Permissão de trade não implica saque.
7. Saque deve permanecer desativado para robôs.
8. Chaves de leitura e execução devem ser separadas.
9. Browser nunca recebe secrets.
10. Erro parcial entre pernas exige contenção/reconciliação.
11. IA não autoriza sozinha uma ordem.
12. Toda ordem precisa de `client_order_id` idempotente.
13. Quote DEX expirada não pode ser executada.
14. Book stale não pode gerar ordem.
15. Taxa desconhecida invalida a oportunidade.
16. Saldo não reservado invalida o plano.

---

## 9. Nova missão: arbitragem cripto CEX/DEX/Web3

### Objetivo

Criar um novo domínio capaz de:

- receber livros e trades em tempo real;
- normalizar mercados de diferentes venues;
- calcular preços executáveis por profundidade;
- considerar todos os custos;
- detectar ineficiências;
- simular execução;
- acompanhar resultados;
- operar em testnet;
- futuramente executar operações reais pequenas e controladas.

### Critérios de seleção de venues

Avaliar:

- liquidez e profundidade;
- estabilidade/latência de API;
- WebSocket;
- sequence/checksum;
- rate limits;
- maker/taker efetivos;
- testnet;
- disponibilidade regional;
- precisões, mínimos e status de instrumentos;
- depósitos/saques;
- subcontas;
- escopos de API;
- capacidade de desativar saque;
- eventos privados de ordem/fill.

### CEXs solicitadas

| CEX | Liquidez de planejamento | Taxa de referência fornecida | Uso pretendido | Estado em 16/08/2026 |
|---|---:|---:|---|---|
| Binance | máxima | 0,1% ou menos | alto volume e pares | books + funding, em produção |
| OKX | alta | 0,08% / 0,1% | API V5 | books + funding, em produção |
| Bybit | alta | 0,1% | spot/derivativos | books + funding, em produção |
| Gate.io | média | — | funding, escolha do usuário | **funding, em produção** |
| KuCoin | média | 0,1% | altcoins | **funding, em produção** |
| Kraken | média/alta | 0,16% / 0,26% | estabilidade | não implementada |
| Coinbase | alta | variável | mercado institucional | não implementada |

A Gate.io não constava da lista original: entrou em 16/08/2026 por escolha do usuário, junto com Bybit e KuCoin, como praça para o carrego de funding. Kraken e Coinbase continuam sem implementação, e a razão mudou — ver a nota da prioridade adiante.

Esses valores são apenas entradas de planejamento. Não hardcode taxas. Elas variam por conta, tier, produto, par, região, maker/taker e descontos. Consultar a taxa efetiva da conta ou usar configuração versionada e conservadora.

#### Taxas observadas, não configuradas — 16/08/2026

A sondagem da Fase 22A trouxe as taxas publicadas pela **Gate.io** no próprio endpoint de contrato, `/api/v4/futures/usdt/contracts/BTC_USDT`:

```text
taker_fee_rate   0.00075     7,5 bps
maker_fee_rate  -0.0001      rebate de 1 bp
funding_interval 28800       8h, declarado
```

Ficam aqui como **observação datada**, e deliberadamente **não** viraram configuração: são as taxas públicas de tabela, não as efetivas da conta, e a regra logo acima proíbe exatamente essa promoção. O `maker_fee_rate` negativo é rebate, o que importa saber antes de modelar qualquer estratégia que repouse ordem no livro — mas contar com maker exige que a ordem seja preenchida, e a Fase 20A já registra por que a hipótese conservadora é taker nas duas pontas.

A taxa efetiva por conta é a **Fase 25**, e é ela que muda o quadro: a 21C mostrou que o custo domina o resultado, com 41 bps de déficit contra 30 bps de custo configurado.

### Web3 solicitada

| Ecossistema | Protocolos | Papel |
|---|---|---|
| Ethereum/L2 | Uniswap, Curve, 1inch | DEX/agregação |
| Solana | Jupiter, Raydium | agregação/DEX |
| BNB Smart Chain | PancakeSwap | DEX/roteamento |
| Multi-chain | LayerZero, Stargate | mensageria/transporte |

### Prioridade recomendada

**A lista abaixo é a original, de 30/07/2026, e está registrada como foi escrita.** Os dois primeiros itens foram cumpridos e o terceiro só em parte; do quarto em diante ela deixou de descrever o caminho, e a substituição vem logo depois.

1. Binance, OKX e Bybit — dados públicos. **Feito**, Fase 19.
2. Scanner CEX-CEX Paper. **Feito**, Fase 20 — e o resultado foi negativo.
3. Kraken, Coinbase e KuCoin. **Parcial**: a KuCoin entrou por outro caminho, funding e não books.
4. Jupiter e 1inch read-only. **Não feito** — Fase 23, sem data.
5. CEX-DEX Paper.
6. Integrações diretas Uniswap, Curve, Raydium e PancakeSwap.
7. Cross-chain por último.

Cross-chain não deve entrar inicialmente no hot path. Preferir inventário pré-financiado e rebalanceamento separado.

#### Por que a lista original perdeu validade

Ela foi escrita antes de existir qualquer medição, e presume que **arbitragem espacial** é a mecânica alvo — os itens 2, 5 e 6 são todos variações disso. Duas medições derrubaram a premissa:

- **14/08/2026** — 2,19 bps de edge bruto no melhor de dezoito pares, contra 40 bps de custo. Vão de dezoito vezes que nenhum ajuste de parâmetro fecha;
- **mesma data** — pares menos líquidos são **piores**, não melhores, porque a estratégia paga o spread nas duas pernas. Isso enfraquece "acrescentar venues" como caminho, que é o item 3.

O que sobrou de pé para Kraken e Coinbase é um argumento que **nenhuma medição testou**: atendem público e trilhos fiduciários diferentes das venues asiáticas, e podem divergir por razão estrutural em vez de por iliquidez. É hipótese, não resultado, e o jeito de resolvê-la é medir antes de construir — como se fez em 14/08.

#### Prioridade em vigor desde 16/08/2026

A mecânica alvo passou a ser **carrego de funding**, escolhida pelo usuário, em Bybit, Gate.io e KuCoin.

1. **Feito** — funding público das cinco venues. Fases 31 e 22A, em produção.
2. **Taxa efetiva por conta — Fase 25.** É o próximo passo de maior impacto, e a razão é a 21C: o custo domina o resultado. Continua somente leitura, com chaves sem permissão de trade nem saque.
3. Coleta contínua e persistida do funding, para enxergar **picos** em vez de retratos. Hoje o histórico morre no restart, e o valor de monitorar está justamente nos picos, que duram dias.
4. Medir o **spread de funding entre venues**, candidato registrado na seção 5 e nunca medido — LINK a 10,69% na OKX contra 4,44% na Bybit. Note que são derivativos nas duas pernas.
5. Kraken e Coinbase, **se e quando** houver razão medida para elas.
6. DEX e cross-chain seguem depois, sem mudança.

**Ressalva que precisa viajar junto:** os itens 2 a 4 são de medição e monitoramento. Embolsar funding exige **manter posição vendida em perpétuo**, o que é execução — Fases 26 e 27, atrás do checklist da seção 26, cujo item regulatório o usuário decidiu dispensar em 16/08/2026. Nada nesta lista autoriza execução.

---

## 10. Estratégias alvo

### CEX-CEX espacial

```text
Comprar BTC/USDT na CEX A
Vender BTC/USDT na CEX B
```

Requisitos:

- saldo pré-posicionado;
- execução sem esperar transferência;
- VWAP por profundidade;
- leg risk;
- fills parciais;
- reconciliação.

### Triangular em uma CEX

```text
USDT -> BTC -> ETH -> USDT
```

Requisitos: três books sincronizados, taxas por perna, mínimos, rounding conservador e plano de compensação.

### CEX-DEX

```text
Comprar na CEX
Vender via Jupiter ou 1inch
```

Considerar inventário, quote válida, gas/priority fee, slippage, MEV, tempo de inclusão, falha e hedge.

### DEX-DEX mesma chain

Idealmente atômica:

- rotas na mesma transação;
- revert se lucro mínimo não for atingido;
- simulação RPC;
- quote/deadline;
- gas;
- proteção MEV.

Pode exigir contrato próprio, auditoria e fork tests.

### Spot-perp / cash-and-carry

Módulo separado:

```text
long spot
short perpetual
captura de basis/funding
```

Modelar funding, margem, liquidação, borrow e hedge ratio.

### Cross-chain

Inicialmente apenas rebalanceamento. Só avaliar arbitragem direta após medir tempo, taxa, finalização, risco de bridge e capital preso.

---

## 11. Bounded context recomendado

Não misturar arbitragem cripto com entidades de mercados preditivos.

Estado real da árvore em 13/08/2026: `domain/`, `connectors/`, `market_data/`, `opportunities/` e `services/` estão implementados. De `risk/` existe apenas `circuit_breaker.py`, criado em resposta ao banimento de IP da Binance — ver seção 5. `execution/`, `dex/` e `persistence/` seguem sendo planejamento.

```text
backend/app/crypto_arbitrage/
├── domain/
│   ├── enums.py
│   ├── models.py
│   ├── money.py
│   ├── symbols.py
│   ├── fees.py
│   └── errors.py
├── connectors/
│   ├── base.py
│   ├── registry.py
│   ├── binance/
│   ├── okx/
│   ├── bybit/
│   ├── kraken/
│   ├── coinbase/
│   ├── kucoin/
│   ├── jupiter/
│   ├── oneinch/
│   ├── uniswap/
│   ├── curve/
│   ├── raydium/
│   └── pancakeswap/
├── market_data/
│   ├── local_book.py
│   ├── stream_manager.py
│   ├── freshness.py
│   ├── clock_sync.py
│   └── latency.py
├── opportunities/
│   ├── scanner.py
│   ├── cex_cex.py
│   ├── triangular.py
│   ├── cex_dex.py
│   ├── dex_dex.py
│   └── profitability.py
├── execution/
│   ├── policy.py
│   ├── planner.py
│   ├── coordinator.py
│   ├── oms.py
│   ├── reconciliation.py
│   ├── compensation.py
│   └── idempotency.py
├── risk/
│   ├── engine.py
│   ├── limits.py
│   ├── circuit_breaker.py
│   ├── inventory.py
│   ├── exposure.py
│   └── kill_switch.py
├── dex/
│   ├── quote_validation.py
│   ├── gas.py
│   ├── simulation.py
│   ├── mev.py
│   └── signing_gateway.py
├── persistence/
│   ├── models.py
│   ├── repositories.py
│   └── database.py
├── services/
│   ├── scanner_service.py
│   ├── collector.py
│   ├── account_reader.py
│   └── health.py
└── api/
    ├── market_data.py
    ├── opportunities.py
    ├── accounts.py
    ├── risk.py
    └── execution.py
```

---

## 12. Interfaces mínimas

### CEX pública

```python
from typing import AsyncIterator, Protocol

class PublicCexConnector(Protocol):
    venue_id: str

    async def list_instruments(self) -> list["Instrument"]: ...
    async def get_order_book(self, instrument_id: str, depth: int) -> "OrderBookSnapshot": ...
    async def stream_order_books(self, instruments: list[str]) -> AsyncIterator["OrderBookEvent"]: ...
    async def get_server_time(self) -> int: ...
    async def health(self) -> "ConnectorHealth": ...
```

### Conta privada read-only

```python
class PrivateAccountReader(Protocol):
    async def balances(self) -> list["Balance"]: ...
    async def open_orders(self) -> list["OrderRecord"]: ...
    async def fills(self) -> list["Fill"]: ...
    async def fee_schedule(self) -> list["FeeRate"]: ...
    async def permissions(self) -> "ApiPermissions": ...
```

### Execução futura

Não registrar adapter real antes das fases read-only/testnet.

```python
class TradingAdapter(Protocol):
    async def validate_order(self, intent: "OrderIntent") -> "OrderValidation": ...
    async def submit_order(
        self,
        intent: "OrderIntent",
        authorization: "ExecutionAuthorization",
    ) -> "OrderRecord": ...
    async def cancel_order(self, order_id: str) -> "OrderRecord": ...
```

`submit_order` deve exigir autorização explícita, auditável e limitada.

### DEX quote

```python
class DexQuoteConnector(Protocol):
    chain_id: str
    venue_id: str

    async def quote(
        self,
        token_in: str,
        token_out: str,
        amount_in: int,
        slippage_bps: int,
    ) -> "DexQuote": ...

    async def simulate(self, quote: "DexQuote") -> "TransactionSimulation": ...
```

---

## 13. Modelos mínimos

Usar `Decimal`, nunca `float`, para valores financeiros.

### Instrument

```text
venue_id, instrument_id, base_asset, quote_asset, market_type,
chain_id opcional, token addresses opcionais, price_tick,
quantity_step, min_quantity, min_notional, status
```

### OrderBookSnapshot

```text
venue_id, instrument_id, bids, asks, sequence,
exchange_timestamp, received_timestamp, normalized_timestamp,
is_snapshot, is_stale, checksum opcional
```

### FeeRate

```text
venue_id, instrument/product_type, maker_rate, taker_rate,
source, effective_at, expires_at
```

### Opportunity

```text
opportunity_id, strategy_type, buy_venue, sell_venue,
instrument, requested_quantity, executable_quantity,
buy_vwap, sell_vwap, gross_edge, gross_profit, total_fees,
slippage_cost, gas_cost, network_cost, hedge_cost,
safety_buffer, expected_net_profit, expected_roi,
data_age_ms, latency_ms, expires_at, risk_status
```

### ExecutionPlan

```text
plan_id, opportunity_id, legs, maximum_total_notional,
minimum_expected_profit, maximum_slippage_bps, deadline,
execution_mode, risk_decision_id, authorization_id opcional
```

### OrderIntent

```text
client_order_id, venue_id, instrument_id, side, order_type,
quantity, limit_price, time_in_force, reduce_only,
deadline, idempotency_key
```

### Fill

```text
venue_id, order_id, trade_id, price, quantity,
fee, fee_asset, timestamp
```

### RiskDecision

```text
approved, reasons, limits_snapshot, market_data_age,
inventory_check, balance_check, fee_check, latency_check,
circuit_breaker_state
```

---

## 14. Dados em tempo real

REST periódico não serve como hot path de arbitragem.

Cada conector CEX deve:

1. obter snapshot inicial;
2. abrir WebSocket;
3. aplicar deltas em ordem;
4. validar sequence/checksum;
5. detectar gaps;
6. refazer snapshot;
7. medir timestamp da exchange e recebimento;
8. calcular idade do book;
9. marcar stale;
10. bloquear oportunidades stale;
11. reconectar com backoff/jitter;
12. respeitar rate limits;
13. expor métricas.

Métricas:

```text
market_data_messages_total
market_data_gap_total
market_data_reconnect_total
orderbook_age_ms
exchange_to_receive_latency_ms
local_processing_latency_ms
connector_error_total
connector_rate_limit_total
```

---

## 15. Lucratividade

Não comparar last price. Calcular VWAP pela profundidade.

```text
buy_vwap  = custo total / quantidade preenchida
sell_vwap = receita total / quantidade preenchida
```

Fórmula mínima:

```text
gross_profit = sell_proceeds - buy_cost

expected_net_profit =
    gross_profit
    - buy_trading_fee
    - sell_trading_fee
    - slippage_reserve
    - gas_cost
    - priority_fee
    - bridge_cost
    - withdrawal_cost
    - funding_cost
    - borrow_cost
    - hedge_cost
    - failure_risk_buffer
    - operational_safety_buffer
```

Uma oportunidade só pode ser executável quando:

- todas as taxas são conhecidas;
- books estão recentes;
- profundidade cobre a quantidade;
- saldos estão disponíveis/reservados;
- precisões/mínimos são respeitados;
- expected net profit e ROI superam limites;
- latência está aceitável;
- circuit breakers estão fechados;
- não depende de saque/transferência no hot path;
- há prazo curto e plano de compensação.

---

## 16. Inventário e capital

Arbitragem CEX-CEX deve usar capital pré-posicionado.

```text
CEX A: USDT para comprar BTC
CEX B: BTC para vender por USDT
```

Separar execução da oportunidade e rebalanceamento.

Acompanhar:

```text
available
reserved
pending_order
pending_withdrawal
pending_deposit
on_chain_pending
target_allocation
deviation
```

Nunca aguardar depósito/saque entre as duas pernas.

---

## 17. Execução de duas pernas

Não há atomicidade entre CEXs.

Políticas possíveis:

- simultânea;
- leg-first;
- maker-taker.

O `ExecutionCoordinator` futuro deve:

1. reservar saldo;
2. revalidar oportunidade;
3. gerar IDs idempotentes;
4. submeter conforme política;
5. acompanhar eventos privados;
6. reconciliar REST/WS;
7. detectar fill parcial;
8. cancelar restante;
9. executar hedge emergencial dentro do limite;
10. registrar resultado;
11. liberar reservas;
12. atualizar risco.

---

## 18. DEX/Web3

### Quote mínima

```text
chain_id, block_number/slot, token_in, token_out, amount_in,
expected_amount_out, minimum_amount_out, price_impact, route,
estimated_gas, priority_fee, quote_timestamp, expires_at,
spender, transaction_payload_hash
```

### Antes de assinar

Validar:

- chain;
- token addresses/decimals;
- allowance;
- estado atual;
- simulation;
- minimum amount out;
- gas/priority fee;
- nonce/blockhash;
- saldo;
- deadline;
- router/contrato allowlisted;
- ausência de chamadas inesperadas.

### SigningGateway

- signer isolado;
- nenhuma private key no frontend ou Git;
- preferir KMS/HSM/serviço externo;
- limites por chain/contrato/transação;
- kill switch próprio;
- logs sem segredo.

### MEV

Considerar sandwich, frontrun, backrun, private relay, Jito bundles, prioridade e falha de inclusão.

### Solana

Slot freshness, blockhash, compute units, priority fee, account locks, simulation, ALT, confirmação e retry idempotente.

### EVM

Chain ID, nonce, EIP-1559, allowance, Permit2 quando aplicável, deadline, minOut, reorg, receipt e gas.

---

## 19. Cross-chain

LayerZero é mensageria omnichain; Stargate transporta liquidez cross-chain. Não tratar como operação instantânea/atômica.

Modelo futuro:

```text
transfer_id, source_chain, destination_chain, source_tx,
destination_tx, asset, amount_sent, amount_received,
quoted_fee, actual_fee, timestamps, status, recovery_action
```

Estados:

```text
QUOTED
SUBMITTED
SOURCE_CONFIRMED
IN_TRANSIT
DELIVERED
FAILED
MANUAL_REVIEW
```

---

## 20. Persistência futura

Entidades sugeridas:

```text
crypto_venues
crypto_instruments
crypto_fee_schedules
crypto_market_data_health
crypto_opportunities
crypto_opportunity_legs
crypto_execution_plans
crypto_orders
crypto_fills
crypto_balances
crypto_inventory_reservations
crypto_risk_decisions
crypto_circuit_breakers
crypto_dex_quotes
crypto_transactions
crypto_cross_chain_transfers
crypto_reconciliation_events
crypto_audit_events
```

Não persistir todo delta bruto no banco transacional. Para alta frequência considerar futuramente ClickHouse, TimescaleDB, Parquet ou object storage.

---

## 21. Observabilidade

Dashboard futuro deve exibir:

- status por conector;
- WebSocket conectado;
- último evento;
- idade do book;
- latência;
- gaps/reconnects;
- rate limits;
- instrumentos;
- oportunidades brutas e líquidas;
- motivos de rejeição;
- inventário/exposição;
- circuit breakers;
- ordens/fills;
- reconciliação;
- PnL esperado versus realizado;
- gas/slippage;
- kill switch.

Alertas:

```text
book stale
sequence gap
API privada desconectada
saldo insuficiente
fill unilateral
divergência de ordem
perda acima do limite
latência alta
gas anormal
nonce preso
transação revertida
bridge atrasada
erro de autenticação
rate limit
mudança de permissão da API
```

---

## 22. Segurança de credenciais

### CEX

Separar chaves:

```text
market-data-public: sem segredo
account-read-only: somente leitura
trading-testnet: trade apenas em testnet
trading-live: trade sem saque
```

Aplicar:

- IP whitelist;
- saque desativado;
- subconta dedicada;
- capital limitado;
- rotação;
- permissões mínimas;
- monitoramento/revogação.

### Web3

- carteira dedicada por chain;
- capital limitado;
- contratos allowlisted;
- approvals limitadas;
- signer isolado;
- saldo de gas limitado;
- seed phrase nunca em `.env`;
- secrets fora do Git.

---

## 23. Roadmap recomendado

### Fase 17 — CONCLUÍDA

Merge `823d84f`, tag `phase-17-background-radar-collector`, implantada e validada em produção em 01/08/2026. Todos os critérios da seção 25 aprovados. Resultado registrado na seção 5.

Ficou de fora, por ser independente desta fase:

- ligar a exigência de autenticação em produção (seção 4) — **feito em 02/08/2026**;
- `/docs` e `/openapi.json` respondiam publicamente — **fechado em 12/08/2026**. Não era coberto pelas flags de autenticação: até 05/08/2026 ambos devolviam `200` sem credencial, e o `/openapi.json` tinha 169 KB, o esquema inteiro, incluindo as rotas cripto que exigem autenticação para serem chamadas. Agora as três rotas de documentação só são registradas com `API_DOCS_ENABLED=true`; o default é `false`. Detalhes na seção 5.

Os dois defeitos de experiência de login registrados na seção 4 **foram corrigidos em 12/08/2026**, na mesma branch. Nenhuma das três pendências tinha fase atribuída; foram tratadas juntas por serem pequenas, independentes entre si e todas de superfície pública.

Continua em aberto, sem fase: a decisão sobre trocar `MONOTONIC` por `STRICT_INCREMENT` na Bybit, discutida no fim da seção 5.

### Fase 18 — domínio cripto read-only — CONCLUÍDA

Implementada em 02/08/2026. Detalhes na seção 5.

- bounded context;
- modelos `Decimal`;
- enums/interfaces/registry;
- mocks;
- nenhum segredo;
- nenhum endpoint de ordem.

Aceitação: testes unitários e flags financeiras falsas. **Aprovada** com 752 testes no total.

### Fase 19 — Binance, OKX e Bybit públicos

Dividida em três incrementos, porque a fase inteira num único PR não é revisável e contraria a regra 6 da seção 1.

**19A — fundação de market data. CONCLUÍDA em 02/08/2026.**

Lógica pura em `backend/app/crypto_arbitrage/market_data/`, sem rede: `local_book.py`, `freshness.py` e `latency.py`. Detalhes na seção 5.

**19B — adaptadores das três venues. CONCLUÍDA em 02/08/2026.**

Tradução dos formatos públicos para o domínio, em `backend/app/crypto_arbitrage/connectors/`, sem rede. Formatos revalidados na documentação oficial conforme a seção 29. Detalhes na seção 5, incluindo dois achados que alteraram o planejamento: a Bybit não documenta continuidade de sequência, e o checksum da OKX foi depreciado em 23/06/2026.

**19C1 — orquestração de stream. CONCLUÍDA em 02/08/2026.**

Contratos de transporte, backoff com jitter, rate limit, métricas e o `BookStreamManager` que junta tudo. Ainda sem rede. Detalhes na seção 5.

**19C2 — transporte concreto.** Cliente REST com `httpx` e WebSocket com `websockets`, ambos já no `requirements.txt`: a fase não acrescenta dependência. Inclui ping/pong, laço de reconexão e o fluxo documentado de sincronização inicial de cada venue. É o incremento que finalmente toca a rede, e onde entram testes de integração `opt-in`, marcados para não rodar por padrão — a seção 28 exige que os testes padrão não dependam de internet.

Aceitação da fase completa: três books normalizados, stale bloqueado e testes por fixtures. Os três critérios já estão satisfeitos; o 19C2 acrescenta o transporte real.

### Fase 20 — scanner CEX-CEX Paper — CONCLUÍDA

Dividida em quatro incrementos, todos implementados. Detalhes na seção 5.

- **20A** motor de lucratividade e scanner espacial — VWAP, taxas, slippage/buffer, ranking;
- **20B** coletor com job de scheduler, por REST e não WebSocket;
- **20C** API autenticada;
- **20D** painel no dashboard.

Nenhuma ordem real. As Fases 20A a 20C estão em produção desde 03/08/2026 e a 20D desde 04/08/2026. O coletor cripto ficou desligado até **12/08/2026**, quando `CRYPTO_SCANNER_ENABLED=true` foi definido no Render. Continua Paper e somente leitura: ligar o coletor não habilita execução nenhuma.

### Fase 21 — replay/backtesting

Dividida em três incrementos, pelo mesmo motivo das fases 19 e 20: fase inteira num PR só não é revisável.

**21A — formato canônico e gravação. CONCLUÍDA em 14/08/2026.** Lógica pura, sem rede. Detalhes na seção 5.

**21B — replay determinístico. CONCLUÍDA em 14/08/2026.** Detalhes na seção 5.

**21C — fricção, margem e persistência. CONCLUÍDA em 14/08/2026.** Entregue com alvo diferente do planejado, e a mudança está justificada na seção 5: o roadmap pedia "expected versus realized", que não tem o que comparar, e replay de latência que os dados não suportam.

Objetivo acordado em 14/08/2026: **verificar o motor**, não pesquisar o mercado. Ou seja, provar determinismo e ganhar rede de segurança para refatorar o cálculo de lucratividade. Varredura de semanas para procurar janelas lucrativas exigiria gravação contínua em produção e persistência em banco, e ficou fora por ora.

### Fase 22 — Kraken, Coinbase e KuCoin públicos

Mesmas exigências da Fase 19.

**22A — funding público de Gate.io e KuCoin. CONCLUÍDA em 16/08/2026.** Detalhes na seção 5.

Entrou fora da ordem e com alvo diferente do que esta fase previa: o usuário escolheu, em 16/08/2026, carrego de funding em Bybit, Gate.io e KuCoin, com escopo de **dados públicos** nesta rodada. Como a Bybit já estava coberta, a 22A acrescentou as outras duas ao monitor de funding.

Note que isso **não** é o que o título desta fase descreve. A Fase 22 original é sobre **books** públicos para arbitragem espacial — e a medição de 14/08 mostrou aquela estratégia inviável, então os books de Kraken e Coinbase deixaram de ter urgência. O que sobrou de pé para eles é o argumento não testado: atendem público e trilhos fiduciários diferentes das venues asiáticas, e podem divergir por razão estrutural em vez de por iliquidez.

Resultado da 22A que interessa ao planejamento: **Gate.io e KuCoin não pagam mais funding que as três já monitoradas** — ficam no meio do pelotão, com a OKX seguindo à frente. Acrescentar venues alargou o spread entre extremos, não o topo.

### Fase 23 — Jupiter e 1inch read-only

- quotes/rotas;
- impact/gas/priority fee;
- expiração;
- simulation;
- nenhuma assinatura/transmissão.

### Fase 24 — scanner CEX-DEX Paper

- token normalization;
- inventário por venue/chain;
- gas/slippage/MEV buffer;
- oportunidade líquida Paper.

### Fase 25 — contas privadas read-only

- balances;
- fees;
- open orders;
- fills;
- permissions;
- subaccounts;
- chaves sem trade;
- logs sanitizados.

### Fase 26 — execução testnet

- OMS;
- idempotência;
- reservas;
- reconciliação;
- fills parciais;
- circuit breakers;
- kill switch;
- nenhum endpoint mainnet registrado.

### Fase 27 — canary live controlado

Somente após autorização explícita e checklist completo.

Pré-condições:

- **base regulatória respondida** — ver abaixo;
- auditoria;
- subconta dedicada;
- saque desativado;
- limites diários/ordem/ativo;
- kill switch;
- monitoramento;
- reconciliação;
- alertas;
- capital mínimo;
- rollback;
- aprovação manual inicial.

#### Pré-requisito regulatório das Fases 26 e 27 — CMN 5.298

Levantado em 15/08/2026 por um achado externo, trazido do QuantumEdge, projeto irmão. Não descreve nada construído aqui, e **não é parecer jurídico** — o que ele afirma é que a pergunta não constava deste documento, e recomenda respondê-la antes do canary e não depois.

A pergunta: **a Fase 31 embolsa funding ficando vendido no perpétuo, e isso é operar derivativo.** A seção 5 já lista "liquidação da perna vendida" entre os riscos, o que é a mesma constatação por outro caminho. A base regulatória que sustenta o projeto irmão é estreita e declarada — cripto **à vista** não está na Resolução CMN 5.298 — e não se estende sozinha a derivativo offshore para residente no Brasil.

**A distinção que decide o que fica bloqueado:** a Fase 31 entregou um **monitor read-only**, que lê taxa pública e desenha num painel. Não abre posição, não fica vendido em nada e não opera derivativo. Ligar `CRYPTO_FUNDING_ENABLED` é decisão de coleta de dados. O que o achado acrescenta é pré-requisito às **Fases 26 e 27**, que é onde a posição existiria — e cai dentro do checklist da seção 26, que já barra execução por outros motivos.

O achado veio com dois pontos de medição, e **os dois foram conferidos contra este código em 15/08/2026, sem exigir correção**:

- **9 dos 40 perpétuos USDT mais líquidos da Binance cobram de 4 em 4 horas, não de 8 em 8.** Anualizar assumindo 8h uniformes subestimaria esses nove pela metade. Não nos atinge: `derive_interval_hours` deriva o intervalo dos próprios timestamps por mediana e levanta `FundingIntervalUnknownError` em vez de chutar. Não há `8` assumido em `funding/models.py`. É a decisão da 31A pagando exatamente o cenário para o qual foi tomada — o achado **confirma** a escolha em vez de expor defeito. LINK, DOGE e INJ, os três destacados na seção 5, são todos de 8h, então nenhum número já registrado muda;
- **`3 × 0,0001` dá `0,00030000000000000003` em ponto flutuante**, e comparar sem folga inflou uma contagem de eventos de 177 para 467 no projeto irmão. Não nos atinge: o domínio é `Decimal` inteiro e a seção 28 recusa `float` em valor financeiro. O único `float` no caminho é o `total_seconds()` do `timedelta`, atravessado por `Decimal(str(...))` — a forma segura, não `Decimal(float)` — e o `quantize(INTERVAL_QUANTUM)` ainda absorve o jitter de milissegundos da Binance.

Dois achados externos independentes bateram nas duas decisões estruturais da 31A e as duas seguraram. É o argumento mais forte que temos a favor de derivar em vez de assumir, e de recusar `float` em vez de convertê-lo.

Não transfere do projeto irmão: o resultado direcional dele testou financiamento extremo como **sinal de reversão**, mecanismo diferente do carrego de funding medido aqui.

O documento completo do achado é `REGULATORIO-BR-CMN-5298.md`, hoje na branch **`docs/restricao-regulatoria-br`** — ainda **não merjada** na `main`. Quem procurar o arquivo na `main` não vai encontrá-lo; é decisão em aberto se ele deve ser merjado.

### Fase 28 — DEX devnet/testnet/fork

- Jupiter/Raydium Devnet quando disponível;
- EVM fork/testnet;
- signer isolado;
- simulation/allowlist;
- faucet assets.

### Fase 29 — DEX live canary

Somente após auditoria de smart contracts, signing e MEV.

### Fase 30 — cross-chain/rebalanceamento

- Stargate/LayerZero;
- estados persistentes;
- recuperação/manual review;
- fora do hot path.

### Fase 31 — monitor de funding e base

Acrescentada em 14/08/2026, **fora da ordem original**, e por medição e não por palpite. Ver a justificativa completa na seção 5.

Resumo: a 21C mediu arbitragem espacial CEX-CEX e encontrou 2,19 bps de edge bruto no melhor de dezoito pares, contra 40 bps de custo — vão de dezoito vezes que nenhum ajuste de parâmetro fecha. Uma medição seguinte mostrou que pares menos líquidos são **piores**, porque a estratégia paga o spread nas duas pernas. Funding, medido em seguida, ficou entre −4,6% e +10,7% anualizados, com o custo de entrada e saída se pagando em dez a vinte e cinco dias. É a primeira mecânica medida que não é estruturalmente impossível.

Não recebeu o número 22B de propósito: a Fase 22 é sobre acrescentar venues públicas, e um monitor de funding não é sub-parte disso.

Dividida em três incrementos, como as fases 19, 20 e 21:

**31A — domínio e parsers. CONCLUÍDA em 14/08/2026.** Lógica pura, sem rede.

**31B — coletor e API. CONCLUÍDA em 15/08/2026.** Detalhes na seção 5.

**31C — painel. CONCLUÍDA em 15/08/2026.** Detalhes na seção 5.

**Isto não é endosso da estratégia.** O basis só rende segurando posição, o que é execução — Fases 26 e 27, atrás do checklist da seção 26. E 7% ao ano está na faixa de aplicações sem risco de liquidação e sem capital preso em corretora; o excesso é fino. O valor de monitorar está nos **picos**, que duram dias e passam despercebidos sem coleta contínua.

Desde 15/08/2026 há mais um pré-requisito antes daquelas fases, e ele não é técnico: **segurar essa posição é ficar vendido em perpétuo, ou seja, operar derivativo**, e a base regulatória para derivativo offshore de residente no Brasil não consta deste documento. Ver a Fase 27, adiante nesta seção. Não afeta o monitor, que é read-only.

---

## 24. Primeira ação do Claude Code

Executar somente:

```powershell
Set-Location C:\predarb-framework

git status --short --branch
git log --oneline -6
git rev-list --left-right --count origin/main...HEAD
git diff --stat
```

Depois:

1. comparar o estado real com a seção 3 e apontar divergências antes de qualquer outra coisa;
2. confirmar ausência de segredo;
3. confirmar flags financeiras desativadas;
4. não commitar, empurrar, merjar ou taguear sem autorização;
5. não iniciar a Fase 18 até o usuário autorizar.

Se o working tree estiver limpo, não invente diffs a revisar: relate o estado e pergunte qual o próximo passo.

---

## 25. Validação de produção da Fase 17

### Status

```text
GET /real-markets/radar/collector/status
```

Esperado:

```text
enabled=true
cycles >= 1
successes >= 1
failures=0
read_only=true
execution_authorized=false
financial_execution=false
order_submission_available=false
```

### Snapshot

```text
GET /real-markets/radar/snapshot
```

Esperado:

```text
status=READY
monitoring.snapshot_available=true
monitoring.served_from_snapshot=true
read_only=true
financial_execution=false
```

Duas chamadas ao snapshot não devem criar coleta.

### Persistência

Depois de dois ciclos:

- histórico `source=persistent`;
- pelo menos dois pontos em mercado estável;
- banco disponível;
- coleta inserida;
- sem erro.

### Reinício

Após restart:

- histórico continua;
- coletor volta;
- snapshot aquece no primeiro ciclo;
- banco principal permanece preservado.

---

## 26. Definition of Done para execução real

```text
[ ] WebSocket confiável
[ ] book local com sequence
[ ] stale detection
[ ] clock synchronization
[ ] taxas efetivas
[ ] precisões/mínimos
[ ] saldo/reserva
[ ] VWAP
[ ] slippage
[ ] latência
[ ] idempotência
[ ] OMS
[ ] eventos privados
[ ] reconciliação REST/WS
[ ] fills parciais
[ ] compensação
[ ] circuit breakers
[ ] kill switch
[ ] limites por ordem/dia/ativo/venue
[ ] logs/auditoria
[ ] alertas
[ ] testnet aprovada
[ ] soak/chaos tests
[ ] mínimo privilégio
[ ] saque desativado
[ ] subconta dedicada
[ ] autorização explícita
[ ] canary limitado
[ ] rollback operacional
[~] base regulatória respondida (CMN 5.298, derivativo offshore)
    -> 16/08/2026: decisao explicita do usuario de seguir SEM
       responder. Nao foi respondida; foi dispensada.
```

O último item entrou em 15/08/2026 e é o único do checklist que **não se resolve escrevendo código**. Vale para qualquer estratégia que fique vendida em perpétuo, o que inclui o carrego de funding da Fase 31. Detalhes e o que já foi conferido estão na seção 23, sob a Fase 27.

**Em 16/08/2026 o usuário decidiu seguir sem respondê-lo**, e a decisão fica registrada em vez de a análise ser apagada — as duas coisas são diferentes, e daqui a alguns meses ninguém lembra qual foi o caso. O item continua no checklist, marcado como dispensado e não como cumprido.

Registro factual que acompanha a decisão, e que não a contradiz: a escolha de operar em Bybit, Gate.io e KuCoin **não altera a pergunta**, porque ela era sobre o instrumento — perpétuo offshore para residente no Brasil — e não sobre a venue. As três são offshore, e a Bybit já era uma das monitoradas.

---

## 27. Não objetivos imediatos

Não implementar agora:

- HFT em microssegundos/co-location;
- market making institucional;
- flash loans mainnet;
- contrato sem auditoria;
- bridge dentro da perna crítica;
- saque automático;
- seed phrase no sistema;
- IA autorizando ordem;
- alta alavancagem;
- múltiplos workers sem coordenação;
- live simultâneo em todas as venues.

---

## 28. Decisões técnicas

### Python/FastAPI

Manter no backend principal.

### Decimal

```python
from decimal import Decimal
```

Nunca usar `float` para preço, quantidade, taxa, PnL ou saldo.

### Concorrência

- async para rede;
- locks compatíveis;
- não compartilhar `asyncio.Lock` entre loops;
- **nem cliente HTTP assíncrono.** `httpx.AsyncClient` guarda conexões keep-alive presas ao loop que as abriu. Em job de scheduler, onde cada ciclo roda seu próprio `asyncio.run`, um cliente de vida longa falha intermitentemente com `RuntimeError: Event loop is closed`. Vale para qualquer objeto de rede assíncrono guardado em singleton. Ver o defeito da Fase 20B na seção 5;
- single-flight protegido;
- filas bounded/backpressure;
- timeout/cancelamento seguro.

### WebSocket

Exigir reconexão, ping/pong, timeout, TLS, observabilidade e rate limiting.

Não adotar CCXT como abstração cega do hot path. Pode servir em protótipos, mas conectores críticos devem preservar sequence, canais privados e regras específicas.

### Testes

```text
unit
contract
fixture/replay
integration opt-in
testnet
soak
production read-only smoke
```

Testes padrão não dependem da internet.

---

## 29. Referências oficiais

Revalidar endpoints, domínios, rate limits, formatos e políticas antes de cada implementação.

```text
Binance
https://developers.binance.com/en/docs/introduction
https://developers.binance.com/en/docs/products/spot/rest-api

OKX
https://www.okx.com/docs-v5/

Bybit
https://bybit-exchange.github.io/docs/v5/intro
https://bybit-exchange.github.io/docs/v5/ws/connect
https://bybit-exchange.github.io/docs/v5/websocket/public/orderbook

Kraken
https://docs.kraken.com/

Coinbase Advanced Trade
https://docs.cdp.coinbase.com/api-reference/advanced-trade-api/rest-api/introduction
https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-overview
https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-channels

KuCoin
https://www.kucoin.com/docs-new

1inch
https://portal.1inch.dev/

Jupiter
https://dev.jup.ag/

Uniswap
https://docs.uniswap.org/

Curve
https://docs.curve.finance/

Raydium
https://docs.raydium.io/
https://docs.raydium.io/sdk-api

PancakeSwap
https://developer.pancakeswap.finance/

LayerZero
https://docs.layerzero.network/

Stargate
https://docs.stargate.finance/
```

---

## 30. Prompt inicial para o Claude Code

```text
Leia integralmente o arquivo CLAUDE.md na raiz do projeto antes de agir.

Estamos em C:\predarb-framework, branch main, sincronizada com origin/main.

A Fase 20 está concluída em todos os quatro incrementos e inteira em
produção: as Fases 18 a 20C desde 03/08/2026 e a 20D desde 04/08/2026.
O scanner cripto foi ligado em produção em 12/08/2026 e continua Paper e
somente leitura.

Em 12/08/2026, fora de qualquer fase, foram corrigidos os dois defeitos
de experiência de login da seção 4 e fechada a exposição pública de
/docs, /redoc e /openapi.json, merjados na main pelo commit 2ccfa3f.

Em 13/08/2026 foi corrigido o defeito de event loop do coletor cripto,
que a ativação revelou, merjado na main pelo commit 54fd4e2. No mesmo
dia a Binance baniu o IP compartilhado do Render (HTTP 418) e a resposta
foi o circuit breaker por venue, merjado pelo commit f3dc549.

Em 15/08/2026 o pré-voo de ligar o funding revelou o defeito do limitador
de taxa local, corrigido pelo commit 8ba6ff5. São 1290 testes aprovados,
mais 20 de integração fora da suíte padrão.

Tudo isso está em produção desde 15/08/2026, quando main foi empurrada e
voltou a ficar sincronizada com origin/main. Antes desse push havia cinco
commits parados na main local, incluindo a correção do limitador — este
documento já a descrevia como pronta enquanto produção não a tinha. Por
isso o passo 1 abaixo importa: olhe o "ahead N" antes de confiar em
qualquer afirmação daqui sobre o que está implantado.

A Binance segue em CRYPTO_SCANNER_VENUES em produção, junto com OKX e
Bybit. O circuit breaker cuida do banimento sozinho: sonda a venue no
fim de cada cooldown e fecha o circuito no primeiro sucesso. Se o painel
mostrar "circuito aberto" para a Binance, é o comportamento correto, não
um defeito.

ATENÇÃO: o Render está com auto-deploy on commit no branch main. Um push
para main é um deploy de produção. Não faça commit, push, merge, tag,
deploy, stash, reset ou descarte sem minha autorização.

Primeiro:
1. execute git status --short --branch e git log --oneline -6;
2. compare o estado real com a seção 3 e aponte divergências;
3. confirme que as proteções financeiras continuam desativadas;
4. informe qualquer risco ou inconsistência real.

Não altere arquivos ainda.

A Fase 21 está inteira feita, merjada e em produção, com a gravação
desligada por default.

Duas medições depois dela redirecionaram o roadmap: arbitragem espacial
CEX-CEX é estruturalmente inviável, e funding é a primeira mecânica que
fecha a conta. Daí a Fase 31, acrescentada fora da ordem, agora completa
nos três incrementos, merjada e em produção.

O monitor de funding vem desligado por default e foi LIGADO em producao
em 15/08/2026, com CRYPTO_FUNDING_ENABLED=true e cinco pares:
BTC/USDT,LINK/USDT,DOGE/USDT,OP/USDT,INJ/USDT. Primeiro ciclo entregou
15 series de 15, sem falhas. Continua somente leitura: coletar taxa
publica nao abre posicao nenhuma.

CRYPTO_FUNDING_INTERVAL_SECONDS foi baixado de 900 para 300 em
16/08/2026. O motivo nao e o dado -- funding liquida a cada 8h -- e sim
a hospedagem: o Render Free recicla o processo quando o trafego para, e
um intervalo de 900 s dispara na fronteira da hibernacao, entao quase
nunca chega a rodar. Ver a secao 4 para a medicao e a 31B para a licao.

Cuidado ao ampliar CRYPTO_FUNDING_PAIRS. Cada serie e uma requisicao, o
ciclo dispara venues x pares em paralelo, e a espera local e limitada em
5 s. Com 3 venues, o teto pratico e 11 pares (33 requisicoes, ~4,6 s de
espera); a partir de 12 o ciclo volta a perder series -- agora de forma
visivel, nao silenciosa. Nenhuma validacao de boot avisa disso.
Nenhuma execução real deverá ser habilitada sem autorização explícita e sem
cumprir o checklist definido no CLAUDE.md.

Segue em aberto, sem fase atribuída: a decisão sobre trocar MONOTONIC por
STRICT_INCREMENT na Bybit.

Nota: desde 12/08/2026 /docs, /redoc e /openapi.json respondem 404 em
produção. É o default de API_DOCS_ENABLED. Se algum consumidor externo
precisar do esquema, defina API_DOCS_ENABLED=true no Render.
```

---

## 31. Conclusão

O PredArb já possui uma base sólida de modularidade, scheduler, persistência, autenticação, observabilidade, simulação, dados reais read-only, dashboard e guardrails.

A expansão cripto deve aproveitar essa base, mas permanecer em domínio separado. Nunca inverter a sequência de segurança:

```text
read-only -> Paper -> replay -> testnet -> autorização -> canary -> expansão
```
