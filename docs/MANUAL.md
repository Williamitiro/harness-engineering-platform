# Manual do Harness Engineering

Este manual diz **o que você faz, em que ordem**. Ele não explica como o Harness funciona por dentro; isso está na
[SPEC](SPEC.md). Se um passo falhar, veja [Problemas comuns](#7-problemas-comuns).

> **O que já funciona** (a versão instalada e as pendências estão no [ESTADO](ESTADO.md))
>
> | Passo | Claude Code | Codex |
> |---|---|---|
> | 1. Instalar no computador (§2) | ✅ | ✅ |
> | 2. Preparar um repositório (§3) | ✅ `/setup-harness` | ✅ `$setup-harness` |
> | 3. Trabalhar (§4) | ✅ | ✅ |
> | 4. Ver o relatório do dia (§4.1) | ✅ | ✅ |
> | 5. Conferência de documentos ao gravar (§5) | ✅ | ⏳ falta o ensaio |
> | 6. Medir se ajuda (benchmark, §6) | ❄️ congelado | ❄️ congelado |

---

## 1. A ideia em 30 segundos

O Harness é um **kit pequeno de regras** (`AGENTS.md`) que deixa o Claude Code e o Codex mais disciplinados: fazer só
o que foi pedido, procurar antes de escrever, rodar os testes do projeto antes de dizer "pronto" e não apagar
trabalho dos outros. Metodologia genérica (TDD, verificação) os modelos já sabem; o kit só diz **quando** aplicar.

Ele tem **duas partes**, e cada uma é instalada **uma vez**:

| Parte | Onde fica | Quando você instala | O que contém |
|---|---|---|---|
| **No computador** | sua pasta de usuário (`C:\Users\itiro\.agents\skills`) | uma vez por computador | a skill `setup-harness`, que liga o Harness em cada projeto |
| **No repositório** | dentro de cada projeto | uma vez por projeto | as regras **daquele** projeto (`AGENTS.md`) e um recibo do que foi instalado |

### ❌ O que você NÃO faz

**Não copie a pasta `C:\dev\harness-engineering` para dentro dos seus projetos.** Nunca. Essa pasta é a
"fábrica": ela fica num lugar só e entrega a cada projeto apenas os 2 a 4 arquivos pequenos de que ele precisa. Quem
faz essa entrega é a skill **`setup-harness`**, e você só precisa chamá-la.

---

## 2. Instalar no computador (uma vez só)

O Harness é instalado a partir de uma **versão fixa** (uma tag, como `v1.5.2`), numa pasta só dele:

| Pasta | Para quê |
|---|---|
| `C:\dev\harness-engineering` | onde o Harness é **desenvolvido**. Trocar de branch aqui **não afeta** o que está instalado |
| `C:\Users\itiro\.harness-engineering\<versão>` | a versão **instalada**: cópia exata da versão marcada, sem Git, que ninguém edita |
| `C:\Users\itiro\.harness-engineering\current` | atalho para a versão em uso; é o caminho dos comandos deste manual |

É o mesmo padrão de `pipx`, `uv tool` e Homebrew: o que está instalado não muda até você instalar outra versão.

**2.1. Ter a pasta do Harness.** Neste computador ela já existe em `C:\dev\harness-engineering`. Num computador
novo, abra o PowerShell e rode:

```bash
git clone https://github.com/Williamitiro/harness-engineering-platform.git C:\dev\harness-engineering
```

**2.2. Ver o plano** (não grava nada). Use a versão mais recente: `git -C C:\dev\harness-engineering tag` lista as
que existem. Os exemplos usam `v1.5.2`; troque pela última que aparecer na lista.

```bash
python C:\dev\harness-engineering\scripts\harness_release.py install --tag v1.5.2
```

**2.3. Instalar:**

```bash
python C:\dev\harness-engineering\scripts\harness_release.py install --tag v1.5.2 --apply
```

Ele extrai a versão, instala a skill `setup-harness` para o Claude Code e o Codex, confere os arquivos e aponta o
atalho `current`. Se já havia uma instalação, ele a remove antes e, se a nova falhar, volta à anterior. Nunca
sobrescreve uma skill sua com o mesmo nome. Vindo da `v1.0.0`, ele tira do computador as skills `tdd-workflow` e
`verification-loop`, que saíram do pacote na `v1.1.0`. **Não as apague à mão antes:** o instalador antigo só remove o
que encontra intacto e para se faltar um arquivo (veja "managed file missing" em §7).

**2.4. Conferir:**

```bash
python C:\dev\harness-engineering\scripts\harness_release.py status
```

Deve mostrar a versão (`release.tag`) e `machine_verify: FILE_HASHES_OK_RUNTIME_NOT_VERIFIED` (arquivos íntegros).
Para ver que o Codex enxerga a skill, rode
`python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py machine-discover`: `setup-harness` deve
aparecer como `DISCOVERED`. No Claude Code, abra um chat novo, digite `/` e procure `setup-harness` na lista (não
precisa executá-la). `/setup-harness verificar` confere o **repositório** aberto, não o computador.

**Atualizar para uma versão nova**: `git -C C:\dev\harness-engineering fetch --tags` e repita
2.2 e 2.3 com a tag nova. A versão anterior continua na pasta dela, para voltar se precisar.

---

## 3. Preparar um repositório (uma vez por projeto)

O comando é o mesmo para projeto novo e projeto antigo. A skill descobre sozinha qual é o caso.

| Ferramenta | O que você digita no chat |
|---|---|
| Claude Code | `/setup-harness` |
| Codex | `$setup-harness` |

### 3.1. Projeto novo (pasta vazia)

1. Crie a pasta. Exemplo: `C:\dev\meu-projeto-novo`.
2. Abra o Claude Code (ou o Codex) **nessa pasta**.
3. Digite `/setup-harness` (ou `$setup-harness` no Codex).
4. O agente vai:
   - perguntar se pode iniciar o Git na pasta, caso ela ainda não seja um repositório;
   - mostrar a lista de arquivos que vai criar (`AGENTS.md`, `CLAUDE.md`, `.harness/manifest.json` e a planta de
     documentos `.harness/docs-policy.json`, que diz onde cada tipo de documento mora);
   - pedir o seu "sim";
   - criar os arquivos e conferir.
5. Pronto. Comece a programar normalmente.

### 3.2. Projeto que já existe (plataforma-metalurgica, Nexus Quant, Resiplac Core, Video Motion…)

1. Abra o Claude Code (ou o Codex) **na pasta do projeto**.
2. Digite `/setup-harness` (ou `$setup-harness`).
3. O agente vai:
   - **ler sem alterar nada** e mostrar o que encontrou: se já há `AGENTS.md`, `CLAUDE.md` ou skills próprias;
   - **preservar** as regras que já existem, sem apagar ou reescrever nada seu;
   - comparar o seu `AGENTS.md` com as 6 regras de trabalho do Harness, mostrar quais faltam e quais já estão
     cobertas, e propor acrescentar só as que faltam, no estilo do seu arquivo;
   - propor os arquivos novos e, se o projeto exigir, criar uma **branch** e um **PR** em vez de mexer na `main`;
   - pedir o seu "sim", aplicar e conferir;
   - **organizar a documentação**: sem planta de documentos, propor uma com as pastas que o projeto já usa (o "sim"
     é por pasta); com `AGENTS.md`, estado ou índice acima do teto, ou documento claramente superado, propor a
     limpeza (nada é apagado: o superado vai com `git mv` para a pasta de arquivo); com tudo em ordem, só conferir;
   - se o projeto já tem CI no GitHub, oferecer o job que confere os documentos em cada PR.
4. Revise o PR, como faria com qualquer outra mudança, e faça o merge.

> **Regra de ouro:** o setup nunca apaga nem reescreve um arquivo que não foi ele que criou. Se encontrar um
> conflito, ele **para e pergunta**.

**Os arquivos de regras são do projeto.** Depois de criados, o `AGENTS.md` e o `CLAUDE.md` são seus: edite à
vontade (por exemplo, a seção "Comandos do projeto"). Se um dia você remover o Harness, ele apaga só os que você
**não** editou.

### 3.3. Pelos comandos (funciona hoje, sem a skill)

Abra o PowerShell e rode, trocando o caminho pelo do seu projeto, um comando de cada vez:

```bash
python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py project-plan --repo C:\dev\meu-projeto
```

```bash
python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py project-attach --repo C:\dev\meu-projeto --apply
```

O primeiro só mostra o que faria (`PRESERVE` = mantém o seu arquivo; `WOULD_CREATE` = cria). O segundo aplica. Num
projeto que exige branch e PR, como a plataforma, rode numa branch nova e faça o PR dos arquivos criados.

---

## 4. Trabalhar no dia a dia

Depois do setup, **você não faz nada diferente.** Peça as tarefas como sempre. O agente segue as regras do
`AGENTS.md` do projeto. O modelo do Harness traz seis: pergunta não é pedido de mudança, só o que foi pedido,
procurar antes de escrever, teste que reproduz o bug antes da correção, testes do projeto rodados antes do "pronto" e,
só em mudança de risco (login, dinheiro, dado de cliente, migração, CI, deploy), revisão independente no final.

Em projeto que **já tinha** `AGENTS.md`, o arquivo é preservado e as regras não são copiadas: o `/setup-harness`
mostra as que faltam e propõe acrescentá-las, e só edita com o seu "sim" (§3.2). Num projeto já ligado, peça
`/setup-harness verificar` e aceite a conferência das regras.

**O que garante a qualidade** não é skill: são os testes, o CI e a **revisão independente** de cada PR com código
(outro agente ou outra sessão revisa o diff antes do merge; por exemplo, o Codex revisando no GitHub ou o
`/code-review` do Claude Code). A regra de risco do modelo é o mínimo, feito pelo próprio agente ao terminar; ela não
substitui a revisão do PR. No histórico da plataforma, a revisão achou cerca de 1 defeito por PR revisado.

**Quando algo deve virar regra, teste ou skill.** O sinal é você ter de explicar a mesma coisa ao agente pela
segunda vez:

| A explicação… | Vira |
|---|---|
| cabe em uma frase | uma linha no `AGENTS.md` do projeto |
| é um erro que dá para detectar automaticamente | um teste, um check de CI ou um script |
| é um procedimento de vários passos com comandos do seu ambiente (deploy, VPS, SSH, ferramenta própria) | uma skill **no repositório** (`.agents/skills/` e `.claude/skills/`) |
| é um procedimento seu usado em vários repositórios (ex.: `git-lane-checkpoint`) | uma skill na sua pasta de usuário, com a sua aprovação |

Skill que o relatório do dia (§4.1) não mostra em uso por 30 dias, remova. Não instale catálogos de skills de
metodologia genérica: os estudos de 2026 mostram efeito quase nulo nos modelos atuais.

**Lista de bloqueio do Claude Code (HE-R1-09).** Fica em `permissions.deny` do `~/.claude/settings.json` e, pela
documentação oficial, vale em todo modo de permissão (provada com permissões liberadas). Recusa envio forçado, `git reset --hard`, `git clean -f`, leitura de `.env` e chaves e edição das
próprias travas. Para atualizar uma pasta, use `git merge --ff-only`; para igualá-la à `main`, `git reset --keep`, que
recusa apagar arquivo não salvo, mas tira da branch os commits não enviados (veja antes `git log origin/main..HEAD`).
Protege contra acidente: `bash -c`, script Python e `source .env` escapam. Regras, casos e limites:
`docs/evidence/HE_R1_09_BLOQUEIOS_2026-12-26.json`. O instalador não a aplica; mudar a lista é ação sua.

### 4.1. Relatório do dia

No fim do dia, em qualquer pasta:

```powershell
python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py machine-verify
python C:\Users\itiro\.harness-engineering\current\scripts\daily_report.py
```

O primeiro confere se a skill do computador continua intacta. O segundo lê as sessões do dia do Claude Code e
do Codex no seu computador e mostra, por sessão: o repositório, se ele tem o Harness, quais skills o agente usou, se
rodou testes (se algum falhou e depois passou, e se o último passou) e os tokens. Os subagentes do Claude saem numa
linha à parte. Para outro dia, use `--date 2026-11-07`; para JSON, use `--json`. Nada sai do computador, e nenhum
texto das conversas entra no relatório.

**"Inconclusivo" não é aprovação.** Em `pytest | tail`, o código de saída é o do `tail`, não o do teste. O relatório
só diz "passou" quando o resumo do teste (`5 passed in 1.2s`) aparece na saída, e "falhou" quando o resumo ou o código
de saída do próprio teste mostra a falha.

**O que ele não diz:** se o trabalho ficou melhor (seção 6). Use o relatório para achar problemas de
funcionamento, como uma skill que nunca é usada ou uma sessão que termina com teste falhando.

### 4.2. Orçamento do computador (disco e memória)

Quando o disco estiver acabando, o PC estiver lento ou no fim do dia:

```powershell
python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py resource-check
```

Ele **só lê** e responde em uns segundos. Para cada regra (espaço livre, memória comprometida, pagefile, Chromes
escondidos dos servidores MCP, processos órfãos, sessões abertas, worktrees, histórico, plugin pesado ligado), mostra
`PASS` ou `FAIL`, o número medido, o limite, a causa e o que fazer. No fim, lista quem mantém os processos de
navegador vivos: cada sessão (`claude.exe` e o número do processo), "órfão", quando a sessão dona já fechou, ou
"sem sessão dona", quando quem abriu foi o próprio app. Os processos internos do app não contam como sessões. O que
não deu para medir sai `NOT_RUN`, e o veredito fica `INCONCLUSIVE`. Os limites ficam em `config/resource_budget.json`.

Ele não apaga nem fecha nada. Use `--json` para a saída completa e `--output _local\artifacts\recursos.json`
para guardar.

**Para liberar espaço, peça ao agente "limpar o disco".** A skill `limpeza-de-disco` faz, nesta ordem:

1. mede (`resource-check`) e lê, no app, as sessões e o arquivamento automático;
2. monta o plano (`resource-clean plan`), que só lê e separa tudo em três blocos:
   - **seguro**: o agente faz depois do seu "sim" (perfis de Chrome órfãos, `_local\tmp` parado, processos
     órfãos, cache do npm, sessões com PR mesclado e nada pendente);
   - **decisão sua**: sessões paradas sem PR, desligar o plugin pesado na conta e backups grandes que nenhum
     arquivo do repositório lê, que vão para `OneDrive\10-dev\<repo>\backups\` e ficam só na nuvem (a cópia é
     conferida antes de o original sair; os catálogos de fotos e de produtos nunca saem);
   - **manter**: trabalho não enviado, PR aberto, sessão rodando, worktree compartilhada. Ninguém mexe;
3. mostra os três blocos com os tamanhos e pergunta uma vez;
4. depois do "sim", aplica (`resource-clean apply`), arquiva as sessões pelo app e confere de novo.

Cada item é conferido outra vez na hora de aplicar: o que mudou (um perfil que voltou a ser usado, um processo
que já não é o mesmo) sai `SKIPPED`, e não é forçado. Sem o "sim", nada é apagado.

---

## 5. Conferir, atualizar e remover

| Quero… | O que digito no repositório | O que acontece |
|---|---|---|
| **Conferir** se está tudo certo | `/setup-harness verificar` | compara os arquivos com o recibo e confere os documentos contra a planta; diz OK ou o que corrigir. Sem planta, os documentos ficam "sem planta" (não é erro) e ele oferece fazer uma |
| **Atualizar** depois de uma versão nova do Harness | §2, "Atualizar para uma versão nova"; depois, em cada repositório: `/setup-harness verificar` | o computador recebe a versão nova; o repositório só muda se a versão nova pedir, e sempre com o seu "sim" |
| **Remover** do projeto | `/setup-harness remover` | mostra o que vai apagar (só o que ele criou) e pede confirmação |
| **Ligar a conferência de documentos** (hook, opcional; altera a configuração global) | `python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py docs-hook-plan` (prévia), depois o mesmo com `docs-hook-install --apply`; no Codex, aprove o hook em `/hooks`. Rode com o Python do sistema, fora de `.venv` (o hook guarda o caminho dele; `--python` escolhe outro) | o Claude Code e o Codex recusam `.md` no lugar errado e estado acima do teto, só em repositórios com `.harness/docs-policy.json`; `docs-hook-verify` diz se está nas duas ferramentas (código de saída 1 se faltar em alguma; rode com o mesmo Python da instalação) e `docs-hook-remove --apply` tira só a entrada do Harness |
| **Mudar a planta de documentos** (lugar novo, teto maior) | peça ao agente, num **PR só da planta** | o CI julga cada PR pela planta que já está na `main`; a nova vale depois do merge. Assim, um PR não afrouxa a regra que o julga |
| **Remover do computador** | `python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py machine-remove` (prévia) e depois o mesmo comando com `--apply` | apaga só o que o Harness instalou; se você editou algum arquivo, ele para e não apaga nada |

---

## 6. Saber se o Harness realmente ajuda

**Não está medido, e o Harness não afirma que melhora a engenharia.** Pesquisas de 2026 mostram que a maioria das
skills de metodologia genérica não muda o resultado dos modelos atuais. Com o volume de PRs revisados destes
repositórios, um ganho dessa ordem nem apareceria numa medição antes × depois. Por isso o benchmark (R2) está
**congelado**: o código (`scripts/harness_eval.py`) fica guardado para uma dúvida pontual, não para provar o kit.

O que você acompanha no dia a dia: o CI verde, a revisão independente de cada PR com código e o relatório do dia.

---

## 7. Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| O agente não conhece `/setup-harness` | o passo 2 não foi feito, ou o chat foi aberto antes dele | refaça o passo 2.3 e reabra o chat |
| "BLOCKED_COLLISION" | já existe um arquivo com o mesmo nome no projeto | normal: o setup para em vez de sobrescrever; leia a opção que ele propõe |
| "harnessctl não encontrado" | a pasta `C:\dev\harness-engineering` foi movida ou apagada | coloque-a de volta (passo 2.1) e refaça o passo 2.2 |
| "installed by another Harness checkout" | o Harness foi instalado a partir de outra pasta | rode os comandos a partir da pasta indicada na mensagem, ou remova de lá e reinstale a partir de `C:\dev\harness-engineering` |
| "UPGRADE_AVAILABLE" | há uma versão nova do Harness | refaça o passo 2.2: ele atualiza sozinho |
| "managed file missing or modified: …/tdd-workflow/SKILL.md" (ou `verification-loop`) ao atualizar | a skill foi apagada ou editada à mão antes da atualização | se editou e quer guardar, copie a sua versão para outro lugar. Depois copie `C:\Users\itiro\.harness-engineering\v1.0.0\vendor\ecc\skills\<nome>\SKILL.md` para `C:\Users\itiro\.agents\skills\<nome>\SKILL.md` e repita o passo 2.3: a atualização a remove |
| O agente não segue uma regra | a regra não está no `AGENTS.md` do projeto, ou está vaga | escreva-a numa frase no `AGENTS.md`; se o erro se repetir, vire um teste ou check de CI (§4) |
| "Harness (organização de documentos): … regra lugar" ao gravar um `.md` | o repositório tem `.harness/docs-policy.json` e o arquivo ia para fora dos caminhos dele | normal: o agente grava no caminho que a mensagem indica. Para conferir à mão: `python C:\Users\itiro\.harness-engineering\current\scripts\harnessctl.py docs-check --repo .` |
| "regra planta: a planta de documentos está inválida" | o `.harness/docs-policy.json` daquele projeto tem um erro (a mensagem diz qual; se for de sintaxe, também a linha) | o agente conserta esse arquivo, que é liberado; até lá, nenhum `.md` é gravado naquele repositório. Código e outros repositórios seguem normais |
| Quero ver o estado técnico | — | [ESTADO.md](ESTADO.md) |

---

## 8. Glossário rápido

- **Skill**: um arquivo de instruções (`SKILL.md`) que o agente lê quando o assunto aparece. É como um procedimento
  operacional padrão.
- **`AGENTS.md`**: as regras do projeto. Codex, Cursor e outros leem direto; o Claude Code lê através do
  `CLAUDE.md`.
- **Manifesto** (`.harness/manifest.json`): o recibo do que o Harness instalou no projeto. Permite conferir e
  remover sem apagar nada seu.
- **Harness** (no sentido amplo): a ferramenta onde o modelo trabalha (Claude Code, Codex, Cursor…). O nosso
  "Harness Engineering" é o kit que melhora o trabalho dentro delas.
