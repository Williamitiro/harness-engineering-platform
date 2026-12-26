# Harness Engineering

Kit pequeno de **regras e skills** para o Claude Code e o Codex trabalharem com mais disciplina em qualquer
repositório (teste antes, verificação antes do "pronto", sem apagar trabalho alheio), com um hook e um check de CI
que conferem a organização dos documentos.

Não é um agente novo: o Claude Code e o Codex continuam fazendo o trabalho. O Harness só instala, confere e relata o
uso. Ele **não afirma** que melhora a qualidade: o benchmark que mediria isso está congelado (SPEC §6).

## Onde ler

| Você quer… | Leia |
|---|---|
| **usar** (instalar no computador, preparar um repositório, trabalhar) | [docs/MANUAL.md](docs/MANUAL.md) |
| saber **o que funciona hoje** e o que falta | [docs/ESTADO.md](docs/ESTADO.md) |
| entender **as regras e o desenho** (para agentes e devs) | [docs/SPEC.md](docs/SPEC.md) |

O histórico (relatórios, auditorias, experimentos antigos) está em [docs/historico/](docs/historico/) apenas como
arquivo.

## Estrutura

```
docs/            MANUAL, SPEC, ESTADO (+ evidence/ com dados brutos, historico/ arquivado)
skills/          skills próprias do Harness (setup-harness)
vendor/          cópias pinadas de skills de terceiros (ECC, Superpowers, Karpathy): referência e legado, não instaladas
templates/       AGENTS.md / CLAUDE.md iniciais para repositórios novos
config/          catálogo de skills aprovadas (hashes), políticas
scripts/         harness_release.py (instala por tag), harnessctl.py (comandos), docs_gate.py (documentos),
                 daily_report.py (relatório do dia), harness_eval.py (benchmark, congelado), jev_http.py (JEV)
tests/           suíte offline (stdlib, sem rede, sem modelo)
```

## Testes

```bash
python -W error -m unittest discover -s tests
```
