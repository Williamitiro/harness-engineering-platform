# Harness Engineering — SPEC canônica (V2)

**Vigente desde 03/11/2026.** Substitui `HARNESS_SPEC_CANONICA_USO_DIARIO_E_BENCHMARK_V1.md` e os demais documentos,
agora em [`historico/`](historico/). Uso para pessoas: [MANUAL](MANUAL.md). O que existe hoje: [ESTADO](ESTADO.md).

Regra de leitura: esta SPEC diz **o que deve existir e como aceitar**. Ela não afirma que algo já funciona. O que
funciona está no ESTADO, com evidência. Em caso de conflito, **código e testes executados prevalecem sobre texto**, e
o ESTADO deve ser corrigido.

---

## 1. Missão e limites

**Missão:** programar em 10–20 repositórios com Claude Code e Codex usando um kit pequeno de **regras** no
`AGENTS.md`. Quem garante a qualidade são os testes, o CI e a revisão independente de cada PR, não as skills. O
Harness **não afirma** que o kit melhora qualidade, tempo ou custo: isso não está medido (§6).

**O MVP (V1) tem duas capacidades, nesta ordem:**
1. instalar, verificar e remover o kit no computador e em cada repositório, sem apagar nada alheio;
2. trabalhar com os agentes **nativos** (Claude Code primeiro, depois Codex).

O benchmark A/B e o registro de qualidade, que eram as capacidades 3 e 4, estão **congelados** desde HE-R1-06
(07/11/2026): o efeito esperado de skills genéricas (≈0 nos estudos de 2026) fica abaixo do que o volume de PRs
revisados destes repositórios consegue detectar.

**Não é objetivo:** criar um runtime ou agente próprio, um servidor MCP ou daemon, hooks globais (exceção opt-in: o hook de documentos do §11), instalar os 12
upstreams do dossiê, ou tratar classificação JEV como benchmark de programação.

## 2. Princípios (valem para qualquer mudança)

1. **Reuso primeiro:** recurso nativo → padrão aberto → API/CLI oficial → código novo mínimo. Usar MCP só se o agente
   precisar invocar a ferramenta durante o trabalho.
2. **Evidência tem nível:** documentação < teste offline < ensaio real < benchmark. Status sempre explícito:
   `PASS`, `FAIL`, `BLOCKED_*`, `NOT_RUN`, `INCONCLUSIVE`. Para skills, a cadeia é
   `FILE_PRESENT → DISCOVERED → INVOKED → BEHAVIOR_OBSERVED → OUTCOME_VERIFIED`, com prova própria em cada nível.
   Arquivo copiado **não** prova que a skill foi usada. Dado sintético é rotulado `SYNTHETIC_*` e nunca vira
   benchmark. Hash local prova integridade, não autenticidade.
3. **Ausente é `null`, nunca `0`.** Custo parcial nunca é apresentado como total.
4. **Uma hipótese por falha.** Se um teste falha, classificar (contrato, integração ou infraestrutura) e corrigir a
   menor peça. Não trocar de abordagem por tentativa e erro (lição JEV/Node, ver `historico/ESTADO_ATE_2026-11-21.md` §4).
5. **Escopo fechado:** uma entrega por vez, com testes positivos e negativos e suíte offline verde.
6. **Autorização explícita** para: escrever fora deste repositório, push, merge, deploy, chamadas pagas, instalar
   dependências, alterar configurações globais.
7. **Regra antes de skill (HE-R1-06).** Uma lacuna observada vira, nesta ordem: uma linha no `AGENTS.md` do projeto
   (cabe numa frase); um teste, check de CI ou script (dá para detectar automaticamente); uma skill **do
   repositório** (procedimento de vários passos com comandos daquele ambiente). Uma skill só entra no pacote da
   máquina se for um procedimento do operador usado em vários repositórios, com a aprovação dele. Skills de
   metodologia genérica (TDD, verificação, debugging, planejamento) não entram: os modelos já as conhecem, e o
   `AGENTS.md` diz quando aplicar.

## 3. Arquitetura: duas camadas e uma tabela de adaptadores

```
FONTE (versionada)          C:\dev\harness-engineering
  skills/<nome>/SKILL.md      skills próprias do Harness (setup-harness)
  vendor/ecc/                 cópia byte a byte do ECC pinado: 2 SKILL.md + LICENSE + SOURCE.json; só para o pacote 1 legado e para remover a v1.0.0
  templates/repo/             AGENTS.md e CLAUDE.md (pacote 2) criados nos repositórios que não os têm
  templates/AGENTS.md|CLAUDE.md   versões antigas: pacote 1 legado e condição C do benchmark (hash congelado)
  config/adapters.json        onde cada ferramenta procura skills e regras
  scripts/harness_release.py  instala uma versão marcada (tag) no computador; é a entrada normal
  scripts/harnessctl.py       aplica e confere as duas camadas (chamado pelo harness_release e pela skill)

CAMADA 1 — MÁQUINA           uma vez por computador; vale para todos os repositórios
  ~/.agents/skills/<nome>/            pasta canônica (padrão Agent Skills): setup-harness (até v1.0.0: + tdd-workflow, verification-loop)
  ~/.agents/skills/.harness-machine.json   versão, hashes e origem
  setup-harness/harness-location.json      só o caminho do harnessctl de quem instalou: ~/.harness-engineering/<tag> (harness_release.py)
  apontadores, conforme adapters.json:
    Claude Code → ~/.claude/skills/<nome>   (link por skill; cópia se o link não for detectado)
    Antigravity → ~/.gemini/config/skills/<nome>   (R3+)

CAMADA 2 — REPOSITÓRIO       uma vez por projeto; só o que é do projeto
  AGENTS.md                  regras do projeto: criado se ausente, PRESERVADO se existe
  CLAUDE.md                  criado com "@AGENTS.md" se ausente; se existe, propor a linha "@AGENTS.md" (com aprovação)
  .agents/skills/<proj>/     somente skills específicas do projeto (opcional)
  .claude/skills/<proj>/     espelho dessas skills, se o projeto usa Claude Code
  .harness/manifest.json     recibo: arquivos e hashes do Harness, política de contrato, versão
```

**O que fica na máquina:** só a `setup-harness` e, com aprovação do operador, um procedimento dele usado em vários
repositórios (§2.7). O padrão Agent Skills carrega cerca de 100 tokens por skill até que ela seja usada, então uma
skill global custa pouco parada, mas carrega o corpo inteiro quando dispara. Skills de um ambiente específico ficam
no repositório. **Exceção:** copiar uma skill para dentro do repositório (*vendoring*) apenas quando o projeto
precisar dela congelada ou compartilhada só pelo clone. A decisão é tomada no plano, nunca por padrão.

**Tabela de adaptadores** (`config/adapters.json`, verificada em 03/11/2026 na documentação oficial):

| Ferramenta | Skills (máquina) | Skills (repositório) | Regras | Release |
|---|---|---|---|---|
| Claude Code | `~/.claude/skills` | `.claude/skills` | `CLAUDE.md` (com `@AGENTS.md`) | **R1** |
| Codex | `~/.agents/skills` | `.agents/skills` | `AGENTS.md` | **R1** |
| Cursor, OpenCode, Copilot | `~/.agents/skills` | `.agents/skills` | `AGENTS.md` | sem trabalho extra; verificar ao adotar |
| Gemini CLI | `~/.agents/skills` (alias) | `.agents/skills` | `GEMINI.md` ou `AGENTS.md` configurado | idem |
| Antigravity | `~/.gemini/config/skills` | `.agents/skills` | `AGENTS.md` | R3+ (precisa de apontador) |
| Outras | conforme a documentação delas | | `AGENTS.md` | uma entrada nova na tabela |

Adicionar uma ferramenta = **uma entrada na tabela + teste de descoberta**, sem código novo por ferramenta. Plugins e
hooks de cada ferramenta não são portáveis e não fazem parte do núcleo. Exceção planejada: o hook de documentos do
§11, que usa só o que Claude Code e Codex têm em comum (`PreToolUse` e `Stop`).

## 4. Sequência canônica (igual para toda ferramenta e todo repositório)

Toda operação do `harnessctl` e da skill `setup-harness` segue estes passos e só avança se o anterior passou:

| # | Passo | Escreve? | Saída obrigatória |
|---|---|---|---|
| 1 | **Diagnosticar** (`doctor`) | não | caso detectado (`NEW_REPO`, `EXISTING_REPO`, `ATTACHED`), contratos, skills e colisões |
| 2 | **Planejar** (`plan`) | não | lista exata de arquivos a criar e a preservar |
| 3 | **Aprovar** | — | "sim" do operador para **esse** plano e **esse** destino |
| 4 | **Aplicar** (`attach`/`install --apply`) | sim | criação exclusiva; falha parcial desfaz só o que criou |
| 5 | **Verificar arquivos e documentos** (`verify`) | não | hashes conferem com o manifesto; com `.harness/docs-policy.json`, documentos `PASS`/`FAIL`; sem ela, `null` (`SEM_PLANTA`), nunca 0 nem erro (HE-DOC-04) |
| 6 | **Verificar descoberta** | não | cada ferramenta-alvo lista as skills (comando nativo, sem turno de modelo quando possível) |
| 7 | **Registrar** | sim | manifesto + recibo com versão, hashes e resultado da descoberta |
| ↩ | **Remover** (`remove`) | sim | prévia sem `--apply`; remove só o que o manifesto prova e que está inalterado |

**Repositório existente:** respeitar as regras locais de branch e cópia isolada e entregar por PR. O instalador
nunca lê, concatena, sobrescreve ou reivindica o contrato existente: preservar é sempre o padrão. **Exceção, pelo
agente e com aprovação (HE-R1-07):** a skill `setup-harness` compara o `AGENTS.md` do projeto com a seção "Como
trabalhar" do modelo, mostra as regras que faltam e as já cobertas e só acrescenta as que faltam, no estilo do
arquivo, com o "sim" do operador. O arquivo continua sendo do projeto. Skills de terceiros
em `.agents/skills` ou `.claude/skills` não são tocadas e não bloqueiam. Bloqueiam: link ou junction nos destinos
(`AGENTS.md`, `CLAUDE.md`, `.harness`), diretório no lugar de um arquivo de regras e `.harness` alheio
(`BLOCKED_PATH` / `BLOCKED_COLLISION`).

**Propriedade dos arquivos de regras:** criados a partir de `templates/repo/`, passam a ser do projeto. `verify`
informa `UNCHANGED` ou `EDITED_BY_PROJECT` (editar não é erro). `remove` apaga só o que o Harness criou **e** que
continua byte a byte igual ao template aprovado; o restante fica. O Harness controla de fato apenas
`.harness/manifest.json`.

**Repositório novo:** `git init` só com a confirmação do operador; depois, mesma sequência. Ele já nasce com a planta de documentos (`templates/repo/docs-policy.json`) e a seção "Onde gravar" do `AGENTS.md`. Em repositório existente, a planta nunca vem do modelo: o `project-plan` mostra `PROPOSE_WITH_DOCS_PLAN` e a skill propõe uma com as pastas que o repositório já usa (§11.6). Uma pasta `.harness` que só tem arquivos do Harness (`docs-policy.json`, `manifest.json`) não é alheia.

## 5. Releases e gates

| Release | Entrega | Gate de saída |
|---|---|---|
| **R0** Fundação | docs canônicos (este conjunto), CI offline | README → MANUAL/SPEC/ESTADO; CI verde |
| **R1** Uso diário | camada 1 + camada 2 para **Claude Code e Codex**; fonte ECC versionada no repo; `setup-harness` multi-ferramenta | repo novo e repo existente: passos 1–7 e remoção exata; descoberta observada nas duas ferramentas; 1 tarefa real com QA externo em cada uma |
| **R2** Benchmark ❄️ congelado (HE-R1-06) | runner A/B, telemetria, relatório; decisão sobre o Harbor | ≥2 tarefas reais, k=3 por braço, braço A isolado; relatório GANHO/EMPATE/REGRESSÃO/INCONCLUSIVO |
| **R3** Mais ferramentas | Antigravity e outras via tabela; comparação Claude × Codex | descoberta + tarefa real por ferramenta, ou `BLOCKED_*` factual |
| **R4** JEV | triagem opt-in no supervisor | ganho medido contra gabarito **humano**; desligado por padrão |
| **R5–R6** Extras | Cloudflare, EGM, Warp, Superpowers, GStack… | um módulo por PR, só para uma lacuna concreta (§2.7), com a aprovação do operador |

**"Harness V1 pronto" = R1 com o gate acima.** O R2 está congelado; sem ele, o Harness não declara ganho de
qualidade, só que instala, verifica, remove e funciona nos dois agentes.

## 6. Benchmark (R2) — congelado

**Congelado desde 07/11/2026 (HE-R1-06).** Não é pré-requisito da V1 nem roda por rotina. Retomar só para uma dúvida
pontual que justifique o custo, com autorização do operador; nesse caso, o desenho abaixo continua normativo.

**Pergunta 1:** o kit melhora o mesmo agente? (A = sem kit, B = com kit). **Pergunta 2:** qual agente resolve melhor
as mesmas tarefas? Essa vem depois e é relatada separadamente.

**Desenho mínimo:**
- **Tarefas:** 2 para o ensaio de ponta a ponta, depois 8–12 pré-registradas (bug, feature pequena, teste,
  refatoração, segurança). Escolher tarefas que o baseline **erra às vezes** (cerca de 30–70%); tarefa que os dois
  braços sempre acertam não mede nada.
- **Cópias idênticas e descartáveis**, sem `.git` nem histórico que contenha a solução, sem gabarito, sem tokens.
  Verificador fora do sandbox. Gabarito e tarefas cegas em pastas separadas; o agente nunca vê o gabarito.
- **Isolamento (gate G1):** contenção real de arquivos, credenciais, Git pai, gabarito e rede, comprovada por
  **canários negativos** por execução. Canário intacto prova só que o canário está intacto. Host Windows direto foi
  reprovado (vazou); o melhor resultado observado até agora é o MXC nativo do Codex, sem atestação externa.
- **Braço A isolado (obrigatório):** sem as skills da camada 1 (perfil limpo: `CODEX_HOME` / `CLAUDE_CONFIG_DIR`
  vazios ou `claude --bare`). Registrar a lista de skills carregadas em cada execução como prova.
- **Repetição:** k=3 por tarefa por braço; ordem alternada; modelo e esforço fixados e registrados.
- **Métricas primárias:** aceite pelo verificador, regressões, tempo por tarefa aceita.
- **Métricas das skills:** a skill disparou? O teste foi escrito antes do código? A verificação rodou antes do
  "pronto"? Skill que não dispara é uma falha à parte, não "efeito zero".
- **Secundárias:** tokens (entrada, cache, saída, raciocínio), chamadas de ferramenta, retrabalho.
- **Custo:** `cost_source` (`api_billed` | `subscription_estimate` | `unknown`), `cost_usd` (`null` se não
  observado), `observed` (bool). Assinatura não vira preço por chamada.
- **Veredito:** adotar só se não piorar nenhum critério funcional e melhorar uma métrica pré-registrada. Se os dois
  braços passam em tudo ou os custos são desconhecidos: **INCONCLUSIVO**.

**Telemetria nativa a usar:** Claude Code `-p --output-format stream-json --verbose` (eventos, `usage`,
`total_cost_usd` estimado); Codex `exec --json` (`turn.completed.usage` com `input_tokens`, `cached_input_tokens`,
`output_tokens`, `reasoning_output_tokens`; sem custo). OpenTelemetry é opcional.

**Harbor (spike de no máximo 1 dia):** já integra Claude Code e Codex e injeta skills por tarefa; exige Docker. Nesta
máquina (Windows Home), só via Docker Desktop + WSL2, mediante autorização. Ordem: 1 tarefa com o agente `oracle`
(custo zero), depois Codex A/B. Funcionou → `HARBOR_USE`; senão → `DEFER_HARBOR` e usar o runner próprio
(`scripts/harness_eval.py`).

**Expectativa honesta:** estudos de 2026 com repositórios reais mostram efeito zero para a maioria das skills, e
algumas pioram o resultado. "Empate com menos retrabalho" é um resultado plausível e válido.

## 7. JEV e modelos de decisão (R4)

- **O que é:** um modelo remoto (OpenRouter Decisions API, alfa) que responde perguntas fechadas com probabilidades.
  Não escreve código e não escolhe sozinho o modelo de programação.
- **Caminho único:** `scripts/jev_http.py`, HTTPS direto, executado no supervisor. MCP/Node (`jev-code`) é legado e
  não deve ser retomado.
- **Onde pode valer:** decisões estreitas, frequentes e com plano B (tipo e risco da tarefa → skill ou esforço;
  "precisa de revisão humana?"). Sempre consultivo.
- **Evidência atual:** só do fabricante, com gabarito gerado por LLM; roteadores em geral não superam de forma
  confiável o melhor modelo único. **Desligado até R2 existir.** Ao retomar: gabarito humano e fallback abaixo do
  limiar de confiança.
- **Regras herdadas do piloto (continuam valendo):** limiares de autoaceite com confiança ≥ 0,85 e margem ≥ 0,50;
  abaixo disso, cai no mesmo modelo nativo da condição A. Piloto pago: no máximo 3 casos, 0 retries, 180 s, saída
  fora do checkout. Chave: uma variável por provedor (`OPENROUTER_API_KEY`). Veredito: `APPROVE_ADVISORY_ONLY`,
  `REJECT` ou `INCONCLUSIVE`; quem decide a adoção é o usuário.

## 8. Catálogo de upstreams (destino de cada um)

| Upstream | Uso | Release |
|---|---|---|
| [ECC](https://github.com/affaan-m/ECC) | `tdd-workflow`, `verification-loop`, pinados por SHA `b38be6a7…` e hash, licença MIT; fora do pacote desde HE-R1-06 (só legado) | R1 (até v1.0.0) |
| [Harbor](https://github.com/harbor-framework/harbor) | motor de benchmark, se o spike passar | R2 |
| [jev-code](https://github.com/FrancoisChastel/jev-code) | só referência; usamos HTTP direto | R4 |
| Cloudflare security-audit, Google EGM, Warp cloud-factory | um módulo por lacuna | R5 |
| Superpowers, GStack, wshobson/agents, Impeccable, claude-mem, Skills Manager | uma skill por déficit medido | R6 |

Antes de usar qualquer upstream: SHA, licença dos arquivos usados, conteúdo revisado (skills podem conter comandos e
downloads). Não instalar catálogos inteiros. Dossiê original: `historico/reference/`.

## 9. Segurança

- Segredos ficam no supervisor (Infisical); nunca entram em agentes, sandboxes, logs ou no Git.
- Processos de agente não herdam `OPENROUTER_API_KEY`, `TYPESAFE_API_KEY`, `NODE_OPTIONS` ou tokens.
- O instalador não lê o conteúdo de arquivos do projeto-alvo, não executa hooks ou filtros do Git e recusa links,
  junctions e hardlinks no destino.
- Sem hook global, MCP ou alteração de configuração global sem opt-in explícito.
- Limite conhecido: o manifesto não é assinatura criptográfica, e não há proteção contra escritor hostil concorrente
  nem garantia de transação após queda de energia.

## 10. Backlog (próximas entregas, em ordem)

| ID | Release | Entrega | Teste de aceite |
|---|---|---|---|
| HE-DOC-01 | R0 | este conjunto de docs; histórico arquivado | links válidos, CI verde |
| HE-R1-01 | R1 | versionar as 2 skills ECC + LICENSE em `skills/`, com hash; sem depender de `.poc/`; conferir dependências de bash/POSIX e `$CLAUDE_PLUGIN_ROOT` no Windows | instalação numa máquina sem `.poc`; skill legível e utilizável no Windows |
| HE-R1-02 | R1 | `config/adapters.json` + `machine-plan/install/verify/remove/discover` (Claude Code + Codex), com as 2 skills ECC; só ferramentas detectadas; link de uma raiz só se apontar para outra raiz do Harness | instalar/verificar/remover em home sintética; descoberta real nas duas ferramentas |
| HE-R1-03 | R1 | camada 2 (pacote 2) multi-ferramenta: preservar contrato por padrão, `CLAUDE.md` com `@AGENTS.md`, sem copiar skills genéricas; pacote 1 continua verificável e removível | repo novo e repo existente; remoção exata |
| HE-R1-04 | R1 | `setup-harness` reescrita: detecta a ferramenta (sem `client` fixo), subcomandos verificar/remover; passa a fazer parte do pacote da máquina, com migração do bootstrap antigo (`setup-skill-*`) | descoberta + uso em chat novo no Claude Code e no Codex; a instalação antiga é removida exatamente |
| HE-R1-05 | R1 | instalação permanente na plataforma metalúrgica (via PR) | tarefa real com QA externo |
| HE-R1-06 | R1 | simplificar o kit: pacote da máquina só com `setup-harness` (a v1.0.0 é atualizada e as 2 skills ECC saem, se intactas); modelo `AGENTS.md` com regras curtas no lugar de "use a skill X"; R2 congelado; V1 = R1 | testes offline: pacote só com `setup-harness`; atualização da v1.0.0 remove as 2 skills; skill antiga editada ou de versão desconhecida bloqueia sem escrever; skill do usuário com o mesmo nome fica intacta |
| HE-R1-07 | R1 | a `setup-harness` oferece as regras do modelo que faltam num `AGENTS.md` já existente (passo 6; também ao "verificar"), sem o instalador ler o projeto | teste offline do texto da skill (modelo, cobertura, só com "sim"); setup real num repositório com `AGENTS.md` próprio |
| HE-R2-01 | R2 | corrigir o runner: `stream-json` no Claude, todos os campos no Codex, `null` ≠ 0, versão e modelo registrados | testes offline do parser |
| HE-R2-02 | R2 ❄️ | braço A isolado + k=3 + métricas das skills | 2 tarefas, relatório |
| HE-R2-H | R2 ❄️ | spike Harbor (com autorização para Docker) | `HARBOR_USE` ou `DEFER_HARBOR` |
| HE-R2-03 | R2 ❄️ | lote 8–12 tarefas | veredito auditável |
| HE-DOC-02 | R1 | na `v1.3.0`, hook instalado; falta o ensaio do Codex (ESTADO). Motor de organização de documentos (§11): política por repositório, três conferências (lugar, orçamento, índice), hook `PreToolUse` e `Stop` no computador para Claude Code e Codex, action de CI; aplicado primeiro neste repositório; nova tag | testes offline positivos e negativos de cada conferência e do hook (entrada simulada das duas ferramentas); repositório sem política: hook inerte; instalar e remover o hook em home sintética sem tocar hook alheio; ensaio real: `.md` no lugar errado recusado com o caminho certo, no Claude Code e no Codex (ou `BLOCKED_*` factual no Codex) |
| HE-DOC-03 | R1 | limpeza dos repositórios (§11.4), um PR por repositório, depois do HE-DOC-02 instalado; piloto `williamitiro-web`, depois `plataforma-metalurgica` | por repositório: `docs-check` verde; `AGENTS.md`, estado e índice dentro do teto; nenhum arquivo apagado (só movido); links do índice válidos; suíte do repositório verde |
| HE-DOC-04 | R1 | **caminho único** (§11.6), tag `v1.4.0`: a `setup-harness` faz a etapa de documentos depois do attach e do verify (sem planta: `docs-plan` e proposta; acima do teto ou superado: limpeza pelas regras da skill; dentro do teto: só confere); `project-verify` inclui os documentos; `project-plan` mostra a planta; repositório novo nasce com planta; recusa do porteiro por orçamento diz os bytes que sobram e a linha de gatilho; job de CI oferecido onde já há CI. Fora: mais de um índice, frontmatter, busca, perfis | testes offline positivos e negativos (verify `null` sem planta, `FAIL` com legado, `NOT_ATTACHED`; `.harness` só com a planta; modelo; mensagem; texto da skill com todas as regras); CI verde com `windows-latest`; `project-verify` só leitura nos repositórios já organizados, `PASS` sem mudar nada neles |
| HE-DOC-05 | R1 | o `Stop` compara com o `HEAD` do início da sessão (`HEAD@{data}` no reflog), não com o `HEAD` atual: commit e merge feitos na sessão deixam de esconder o crescimento, e o que só veio da `origin/HEAD` não é cobrado da sessão (regressão do `videos-motions`, 27/11 por merge e 03/12 por script com commit no mesmo turno); nova tag. Fora: hook de git no commit, CI onde não há | testes offline: crescimento commitado e trazido por merge barrados; commit de antes da sessão e legado acima do teto não prendem; sem reflog volta ao `HEAD`; mutação (sem a correção os testes falham); caso real da sessão de 03/12 barrado só leitura |
| HE-R1-08 | R1 | **travas que falhavam em silêncio**, tag `v1.5.2`: planta inválida recusa `.md` naquele repositório (antes desligava o hook); `docs-check --base` julga pela planta da base (antes, pela do próprio PR); `docs-hook-verify` sai com 1 se faltar hook; relatório diário só diz "passou" com prova e mostra os subagentes à parte; CI só no PR e na `main`, sem disparo manual, para cada check ter um resultado por commit (o legado do MCP foi para `legacy-mcp.yml`); `main` protegida (PR e CI verde), com o "sim" do operador. Fora: `onFailure: "block"` (um caminho de Python quebrado pararia toda edição em todos os repositórios; `Stop` e CI cobrem) | cada defeito com teste que falha antes e passa depois; relatório antigo × novo em registros reais; PR com teste vermelho não pode ser mesclado |
| HE-R1-09 | R1 | **travas para o que causa dano**: lista de bloqueio do Claude Code no computador do dono (`permissions.deny`, fora do instalador); regra de revisão independente no modelo `AGENTS.md`, só para mudança de risco (a skill a oferece aos projetos no passo 6); próxima tag. Fora: `rm -rf` (uso legítimo diário) e Codex | cada bloqueio e cada liberação provados no Claude Code real, com e sem a lista; teste offline do texto do modelo |
| HE-OPS-01 | R1 | `harnessctl resource-check`: orçamento de recursos do computador para sessões de agente, **só leitura** (disco, memória comprometida, pagefile, servidores MCP de navegador e seus Chromes, árvores órfãs, processos `claude`, worktrees, histórico, plugin pesado e MCP no escopo do usuário), limites em `config/resource_budget.json` iguais aos da skill `limpeza-de-disco`; diz a causa, o que fazer e quem mantém os processos. Nunca apaga nem fecha nada. Fora: limpeza automática, sessão pelo nome, PR mesclado por worktree | testes offline positivos e negativos de cada limite, `NOT_RUN` com `null`, orçamento inválido `BLOCKED`, coleta só leitura; medição real nesta máquina |
| HE-OPS-02 | R1 | `harnessctl resource-clean plan` (só leitura) e `apply`: plano de liberação com tamanho e classe (**seguro**, **decisão**, **manter**) e executor (`harness`, `app` ou `dono`). O Harness aplica só o regenerável sem uso (árvore órfã de navegador/MCP, perfil órfão no Temp, `_local/tmp` parado há 48 h, cache do npm), escolhido por id ou `--safe`; backup grande de `<repo>/_local/backups` que nenhum arquivo versionado lê vai, só por id e com o sim do dono, para `OneDrive/10-dev/<repo>/backups/` (cópia conferida por SHA-256, "só online", original apagado por último; `offload_keep` protege os catálogos); conferindo cada item de novo antes de agir, nunca entrando em junction, com plano de até 2 h; sessões (lidas do `list_sessions` do app) e configurações ficam para o agente pelas ferramentas do app; a skill `limpeza-de-disco` conduz o fluxo. Fora: apagar worktree por fora do app, histórico de conversas, Lixeira | testes offline positivos e negativos: classes de sessão (PR aberto, trabalho não enviado, worktree compartilhada, sessão filha que o app arquiva junto), estado do Git sem tocar o índice, arquivo em uso ou recente fica, alvo adulterado fora do lugar é pulado, processo com PID reaproveitado não é morto, plano velho/ids desconhecidos/sem escolha bloqueiam, simulação não apaga, alvo de junction sobrevive; mutações nas travas; plano real nesta máquina |

## 11. Organização de documentos nos repositórios (HE-DOC-02 e HE-DOC-03)

**Decidido em 21/11/2026. Construído no HE-DOC-02:** `scripts/docs_gate.py` (também `harnessctl docs-*`),
`action.yml` e a política deste repositório; hook instalado na `v1.3.0` (ensaio: ESTADO). **HE-DOC-04** liga tudo
à skill `setup-harness` (§11.6). Medição que motivou:
[`evidence/HE_DOC_02_MEDICAO_2026-11-21.json`](evidence/HE_DOC_02_MEDICAO_2026-11-21.json).

**Objetivo:** o agente guarda cada documento no lugar certo sem o operador dizer onde, e começa cada sessão lendo
pouco. Tetos padrão, em bytes: `AGENTS.md` 8 KB, estado 5 KB, índice 10 KB (a política do repositório pode mudar).

**Ordem fixa: primeiro o gate, depois a limpeza.** Limpar antes não se sustenta: os repositórios ganham dezenas de
`.md` por mês, a maioria relatório de execução, evidência e pesquisa (um arquivo por tarefa).

### 11.1. Peças

| Peça | Onde | Conteúdo |
|---|---|---|
| Política | cada repositório: `.harness/docs-policy.json` (~20 linhas) | para cada tipo de documento (estado, índice, vigente, pesquisa, execução/evidência, arquivo), os caminhos **que o repositório já usa**; tetos; pastas fora do escopo (`vendor/`, `tests/`, skills). Nada é renomeado para caber num padrão |
| Motor | este repositório, Python stdlib, comandos `docs-plan` e `docs-check` no `harnessctl` | as três conferências abaixo. Nunca copiado para os projetos |
| Hook | computador, instalado junto com a tag (opt-in, §9) | chama o motor em `~/.harness-engineering/current`; **inerte em repositório sem política** |
| CI | action neste repositório (público), fixada por tag | roda `docs-check` no PR dos repositórios com GitHub |

Formato da política (v1): `entry`, `state`, `index` (caminho ou `null`), `limits` (bytes), `places` (tipo → lista de
caminhos com `*` e `**`), `indexed` (tipos que precisam de link no índice) e `ignore`. Exemplo:
[`.harness/docs-policy.json`](../.harness/docs-policy.json).

### 11.2. As três conferências

1. **Lugar:** `.md` novo só nos caminhos da política. A recusa diz o caminho certo para aquele tipo.
2. **Orçamento:** entrada, estado e índice dentro do teto. Arquivo já acima do teto não pode crescer.
3. **Índice:** documento vigente novo aparece no índice; os links do índice existem. Arquivo morto e documentos
   datados de execução não são indexados um a um.

As conferências olham só arquivo novo e crescimento, então o legado não bloqueia e não há arquivo de baseline.
Mensagem de erro sempre com arquivo, regra e correção.

**Planta inválida (HE-R1-08):** JSON quebrado ou formato errado não desliga a conferência. No `PreToolUse`, todo
`.md` daquele repositório é recusado, com o motivo, até o conserto; a própria planta e o código passam. O `Stop`
avisa se a planta mudou na sessão (sem a hora de início, no Linux: se há mudança dela sem commit). `docs-check` sai com 2. Outros repositórios não são afetados.

### 11.3. Onde a conferência roda

| Momento | Mecanismo | Limite conhecido |
|---|---|---|
| Ao gravar | hook `PreToolUse` (nega com o motivo) | não vê escrita feita por comando de shell |
| Ao dizer "pronto" | hook `Stop` (devolve o que corrigir; nunca prende a sessão mais de uma vez), comparando com o commit em que a sessão começou (reflog), então vê o que a sessão commitou ou mesclou (HE-DOC-05); o que só veio da branch padrão do remoto (`origin/HEAD`) não conta | sem reflog ou sem a hora de início (Linux), compara com o `HEAD`; trabalho da sessão que já entrou na branch padrão e foi buscado deixa de contar (o PR é a barreira) |
| No PR | action de CI (`docs-check --base`), com a **planta da base** (a `main` com que o GitHub mesclou o PR; fora dele, o merge-base): mudar ou apagar a planta no PR não muda o julgamento dele. Mudança de planta vai num PR próprio, aparece como `policy_changed` e vale depois do merge. Base sem planta, ou com planta quebrada: vale a do PR | só impede o merge com proteção de branch (gratuita em repositório público; em privado exige plano pago, não verificado). Neste repositório a action roda o código do próprio PR; nos outros, é fixada por tag |

O hook não é barreira de segurança (as duas ferramentas dizem isso); é o que faz o agente se corrigir sozinho.
Instalar o hook altera configuração global (`~/.claude/settings.json`, `~/.codex/hooks.json`): segue a sequência do
§4, com plano e "sim", e a remoção tira só a entrada do Harness. Não toca hooks do usuário nem dos projetos
(`resiplac-core`, `williamitiro-web` e `nexus-quant` já têm os seus).

**A provar no HE-DOC-02:** se o hook executa no Codex em Windows (o sandbox já negou o Python do perfil, ESTADO §3)
e a aprovação em `/hooks`. Se não executar: `BLOCKED_*` factual, e o Codex fica com o CI e uma linha no `AGENTS.md`.

### 11.4. Limpeza de um repositório (HE-DOC-03)

Um PR por repositório, respeitando as regras locais de branch. **Nada é apagado: o que sai é movido para a pasta de
arquivo.**

1. Inventário sem escrita: cada `.md` classificado (vigente, pesquisa, execução/evidência, arquivo, duplicado).
2. "Sim" do operador **por pasta**, não por arquivo.
3. Mover (`git mv`) o que não é vigente para a pasta de arquivo.
4. Cortar `AGENTS.md`, estado e índice até o teto; o texto retirado vai para o arquivo.
5. Refazer o índice e corrigir os links.
6. `docs-check` verde, suíte do repositório verde, PR.

Ordem: `williamitiro-web` (piloto), `plataforma-metalurgica` (maior ganho), `videos-motions`, `resiplac-core`,
`modelo-de-negocio-resiplac`, os menores e `nexus-quant` por último (já tem o acervo arquivado e validadores
próprios; recebe só a política mapeada sobre o que existe).

### 11.5. Fora da primeira versão

Frontmatter obrigatório, perfis por porte, busca indexada (SQLite FTS5), referências entre repositórios, aviso de
documento desatualizado e sessão periódica de jardinagem. Cada um só entra por uma lacuna observada (§2.7).

### 11.6. Caminho único (HE-DOC-04)

O operador só pede `/setup-harness` (ou "verificar"). A skill prepara o repositório, organiza a documentação e
confere tudo; as regras de limpeza moram na própria skill (`skills/setup-harness/SKILL.md`, "Regras de limpeza").

| Peça | Comportamento |
|---|---|
| `project-plan` | campo `docs_policy`: `WOULD_CREATE` (repositório novo), `PRESERVE` (já tem planta) ou `PROPOSE_WITH_DOCS_PLAN` (existente sem planta), mesmo quando já ligado |
| `project-attach` | cria a planta do modelo só em repositório novo; preserva a que existe |
| Modelos antigos | arquivo criado de um modelo aprovado anterior (`PAST_TEMPLATE_SHA`) e igual ao recibo continua `UNCHANGED`, e a remoção continua exata |
| `project-verify` | campo `docs` (`docs-verify`): papéis dentro do teto, todo `.md` versionado num tipo ou no `ignore`, links do índice vivos e nenhuma mudança pendente que quebre uma regra. `PASS`, `FAIL` com `problems`, `null` com `SEM_PLANTA`, ou `NOT_RUN` com o motivo (por exemplo, o git falhou). Status `OK`, `DOCS_FAIL` (código 1), `DOCS_NOT_RUN` (código 1) ou `NOT_ATTACHED` (sem manifesto, código 1). Só lê documentos com a planta, que é o opt-in do projeto; o `project-attach` nunca os lê |
| Porteiro (orçamento) | diz quantos bytes sobram, quantos faltam e como abrir espaço: no `AGENTS.md`, a linha de gatilho "Vai mexer em X? Leia antes, obrigatório: <link>"; no estado, `git mv` para a pasta de arquivo da planta |
| CI | `templates/ci/harness-docs-check.yml` chama a action fixada por tag; a skill oferece só onde já há `.github/workflows/`, com o "sim" |

**v1.4.1** (revisão independente da v1.4.0): vale o padrão mais específico da planta, o que tem mais pastas e
nomes escritos sem curinga (`docs/historico/**` ganha de `docs/**`, em qualquer ordem; `**/` não conta; empate, o
primeiro tipo); link com `%20`, com sufixo de linha num arquivo (`SPEC.md:12`) ou dentro de bloco (regra CommonMark)
ou trecho de código não é "quebrado"; planta que não é objeto dá `PLANTA_INVALIDA`; arquivo que não é `.md`
nem papel nunca é lido; `docs.status` `NOT_RUN` dá status `DOCS_NOT_RUN` (código 1), nunca `OK`.

A diferença entre `docs-check` e `docs-verify`: o primeiro olha só arquivo novo e crescimento (o legado não
bloqueia o trabalho); o segundo olha o repositório inteiro, e é dele que a limpeza parte.
