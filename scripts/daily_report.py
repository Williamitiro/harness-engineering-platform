#!/usr/bin/env python3
"""Relatório diário de funcionamento do Harness, lido das sessões locais do Claude Code e do Codex.

Responde, por sessão do dia: em que repositório, se ele tem o Harness, quais skills o agente usou,
se rodou testes (falhou e depois passou? o último passou?), tokens e erros; os subagentes saem à parte. Só
contagens e nomes: nenhum texto de conversa, comando ou saída entra no relatório.

Teste só conta como "passou" com o resumo do executor na saída (`5 passed in 1.2s`), e como "falhou" com o resumo
ou com o código de saída do próprio teste. Em `pytest | tail` o código de saída é o do `tail`; sem o resumo, ou em
segundo plano, o resultado é inconclusivo.

**Não é benchmark.** Mostra o que os agentes fizeram, não se a qualidade melhorou; para isso existe o R2
(SPEC §6). Ausente é null, nunca 0.

Fontes (somente leitura):
- Claude Code: ~/.claude/projects/<projeto>/<sessão>.jsonl e <sessão>/subagents/**/agent-*.jsonl (eventos
  assistant/user, tool_use/tool_result, usage por mensagem da API, deduplicado pelo id da mensagem).
- Codex: ~/.codex/sessions/AAAA/MM/DD/rollout-*.jsonl (session_meta, turn_context, item_completed com
  CommandExecution e exit_code, token_count com o total acumulado da sessão).

Uso:
  python scripts/daily_report.py                 # hoje, em Markdown
  python scripts/daily_report.py --date 2026-11-07 --json
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterator

EVIDENCE = "OPERATIONAL_LOG_ONLY_NOT_A_BENCHMARK"
SKILL_PATH = re.compile(r"skills/([A-Za-z0-9_.:-]+)/skill\.md", re.I)
TEST_CMD = re.compile(
    r"\b(pytest|unittest|(?:npm|pnpm|yarn|bun)(?:\s+run)?\s+test|vitest|jest|go\s+test|cargo\s+test|"
    r"dotnet\s+test|mvn\s+test|gradle\w*\s+test)\b", re.I)
SHELL_TOOLS = {"Bash", "PowerShell"}
# Comandos que só citam o nome do executor de testes (grep unittest, pip install pytest).
NOT_A_RUN = re.compile(
    r"^\s*(?:#|(?:\S*[/\\])?(?:grep|egrep|rg|git|gh|cat|bat|sed|awk|head|tail|less|ls|find|echo|printf|which|where|type|"
    r"cd|rm|mv|cp|mkdir|touch|pip3?|import|from|select-string|sls|get-content|gc|get-childitem|gci|get-command|"
    r"write-output|write-host|remove-item)\b|(?:uv|poetry|npm|pnpm|yarn|bun)\s+(?:add|install|i|ci|pip|remove)\b|"
    r"\S*python[\d.]*(?:\.exe)?\s+(?:-\S+\s+)*(?:-c|-m\s+pip)\b)|^.*\s--(?:version|help|collect-only|co)\b", re.I)
COMMENT = re.compile(r"(?:^|(?<=\s))#[^\n]*", re.M)
LOOP = re.compile(r"^[\s({]*(?:for|while|until|foreach)\b", re.I)
LOOP_END = re.compile(r"^\s*(?:done\b|\})")
LOOP_INSIDE = re.compile(r"[\"']\s*(?:for|while|until)\b|\bxargs\b|\s-exec\b|\bforeach(?:-object)?\b", re.I)
PIPEFAIL = re.compile(r"\bset\s+-\w*o\s+pipefail\b")
NOT_STARTED = re.compile(r"command not found|is not recognized as|No module named '?(?:pytest|unittest|vitest|jest)\b")
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n).*?^\s*\3\b", re.S | re.M)
QUOTED = re.compile(r"\"(?:\\.|[^\"\\])*\"|'[^']*'", re.S)
SEPARATOR = re.compile(r"&&|\|\||[;&|\n]")
BACKGROUND = re.compile(r"^Command .*\b(?:running in|moved to the) background \(?(?:with )?ID: ", re.M)
ANSI = re.compile(r"\x1b\[[0-9;]*m")
# unittest | pytest | jest e vitest | node --test. `[ \t]*`, não `\s*`: este atravessa linhas e fica quadrático.
RED = re.compile(r"^FAILED \((?:failures|errors|unexpected)|"
                 r"^=*[ \t]*(?:\d+ \w+, )*[1-9]\d* (?:failed|errors?)\b.* in [\d.]+m?s|"
                 r"^[ \t]*(?:Tests|Test Suites|Test Files):?[ \t].*\b[1-9]\d* failed|"
                 r"^[ \t]*[#ℹ] fail [1-9]", re.M)
GREEN = re.compile(r"^Ran [1-9]\d* tests? in [\d.]+s\s+OK\b|"
                   r"^=*[ \t]*(?:\d+ \w+, )*[1-9]\d* passed\b.* in [\d.]+m?s|"
                   r"^[ \t]*Tests:?[ \t].*\b[1-9]\d* passed|^[ \t]*[#ℹ] pass [1-9]", re.M)


# --- utilidades -----------------------------------------------------------------------------------------------

def local_date(ts: Any) -> dt.date | None:
    if not isinstance(ts, str):
        return None
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().date()
    except ValueError:
        return None


def events(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event


def touched_since(path: Path, day: dt.date) -> bool:
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime).date() >= day
    except OSError:
        return False


def repo_of(cwd: Any) -> tuple[str | None, bool]:
    """(nome do repositório Git que contém cwd, tem .harness/manifest.json?). Sem Git: (None, False)."""
    if not isinstance(cwd, str) or not cwd:
        return None, False
    if cwd.startswith("file:///"):
        cwd = cwd[len("file:///"):]
    path = Path(cwd)
    if not path.is_absolute():  # relativo seria resolvido contra a pasta de quem roda o relatório
        return None, False
    for candidate in (path, *path.parents):
        git = candidate / ".git"
        try:
            if not git.exists():
                continue
            name = candidate.name
            if git.is_file():  # cópia de trabalho (git worktree): "gitdir: <repo>/.git/worktrees/<cópia>"
                text = git.read_text(encoding="utf-8", errors="replace").strip().replace("\\", "/")
                marker = "/.git/worktrees/"
                if text.startswith("gitdir:") and marker in text:
                    name = Path(text[len("gitdir:"):].strip().split(marker)[0]).name
            # o Harness vale para o que está na cópia aberta, não no checkout principal
            return name, (candidate / ".harness" / "manifest.json").is_file()
        except OSError:
            return None, False
    return None, False


def skills_in(text: str) -> set[str]:
    return {m.group(1) for m in SKILL_PATH.finditer(text.replace("\\", "/"))}


def test_steps(cmd: str) -> list[tuple[bool, str, str]]:
    """[(roda testes?, separador que vem depois, texto)] de cada comando da linha, sem abrir aspas nem heredoc."""
    cmd = HEREDOC.sub(r"\1", cmd.replace("\r\n", "\n"))
    cmd = re.sub(r"[\\`]\n", "  ", cmd)
    flat = QUOTED.sub(lambda m: "Q" * len(m.group()), cmd)
    flat = re.sub(r"\d?>&\d|&>>?", lambda m: "R" * len(m.group()), flat)  # 2>&1 não separa comandos
    for note in reversed(list(COMMENT.finditer(flat))):  # `sleep 5 # espera o pytest`
        blank = " " * len(note.group())
        flat, cmd = (t[:note.start()] + blank + t[note.end():] for t in (flat, cmd))
    steps, start = [], 0
    for sep in [*SEPARATOR.finditer(flat), None]:
        text = cmd[start:sep.start() if sep else None]
        if text.strip():
            # `do`, `then` e variáveis na frente não mudam qual é o comando
            head = re.sub(r"^\s*(?:(?:do|then|else|time|\(|\{|\w+=\S*)\s*)+", "", text)
            steps.append((bool(TEST_CMD.search(text)) and not NOT_A_RUN.match(head), sep.group() if sep else "", text))
        elif steps and sep and not steps[-1][1].strip():
            steps[-1] = (*steps[-1][:1], sep.group(), steps[-1][2])
        start = sep.end() if sep else len(cmd)
    return steps


def tests_in_loop(steps: list[tuple[bool, str, str]]) -> bool:
    """Algum teste está dentro de um laço? Então o texto do comando não diz quantas rodadas houve."""
    depth = 0
    for is_test, _, text in steps:
        if LOOP.match(text):
            depth += 1
        elif LOOP_END.match(text):
            depth = max(0, depth - 1)
        if is_test and (depth or LOOP_INSIDE.search(text)):
            return True
    return False


def runs_tests(cmd: str) -> bool:
    return any(step[0] for step in test_steps(cmd))


def test_outcome(cmd: str, failed: bool | None, output: str) -> bool | None:
    """True só com o resumo do executor na saída; False com o resumo ou com o código de saída do próprio teste;
    None sem prova. failed: None quando a ferramenta deu erro sem código de saída (chamada recusada)."""
    if BACKGROUND.search(output):
        return None  # ainda rodando quando a ferramenta respondeu
    steps = test_steps(cmd)
    first = next((i for i, step in enumerate(steps) if step[0]), None)
    if first is None:
        return None
    tail = steps[first:]
    pipefail = bool(PIPEFAIL.search(cmd))
    # Dentro de `bash -lc "pytest | tail"` o separador está entre aspas: ele esconde o código do mesmo jeito.
    inner = any(TEST_CMD.search(q) and SEPARATOR.search(q.replace("&&", "")) for step in tail if step[0]
                for q in QUOTED.findall(step[2]))
    joined = all(sep == "&&" or (sep == "|" and pipefail) for _, sep, _ in tail[:-1]) and tail[-1][1] != "&"
    text = ANSI.sub("", output)
    own_exit = joined and not inner
    # o erro só é do teste se nada além dele (ou do filtro de um pipe) rodou
    test_failed = own_exit and failed and all(s[0] or tail[i - 1][1] == "|" for i, s in enumerate(tail))
    green = not tests_in_loop(steps) and len(GREEN.findall(text)) >= sum(step[0] for step in tail)
    if own_exit and failed is False and green:
        return True  # mesmo com um "FAILED" no meio: é de uma rodada interna, impressa por uma suíte que passou
    if RED.search(text):
        return False
    if test_failed:
        return None if NOT_STARTED.search(text) else False
    return True if green else None


def test_summary(results: list[bool | None]) -> dict:
    """results: True/False/None (inconclusivo) por execução de teste, em ordem."""
    red_green = any(a is False and b is True for i, a in enumerate(results) for b in results[i + 1:])
    return {"runs": len(results), "failed": results.count(False), "inconclusive": results.count(None),
            "red_then_green": red_green, "last_passed": results[-1] if results else None}


def result_text(content: Any) -> str:
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def new_session(client: str, path: Path) -> dict:
    return {"client": client, "session_id": None, "file": path.name, "client_version": None, "cwd": None,
            "repo": None, "harness_attached": False, "models": [], "skills_used": [],
            "tests": test_summary([]), "tokens": None, "errors": None}


# --- Claude Code ----------------------------------------------------------------------------------------------

def claude_session(path: Path, day: dt.date, seen: set[str] | None = None) -> dict | None:
    """seen: ids já contados em outro arquivo (subagentes da mesma sessão podem repetir mensagens)."""
    s = new_session("claude", path)
    before, own = frozenset(seen or ()), set()
    seen_today = False
    pending: dict[str, str] = {}
    tests: list[bool | None] = []
    skills: set[str] = set()
    models: list[str] = []
    usage_by_msg: dict[str, dict] = {}
    api_errors = tool_errors = 0
    for e in events(path):
        if local_date(e.get("timestamp")) != day:
            continue
        seen_today = True
        s["session_id"] = s["session_id"] or e.get("sessionId")
        s["cwd"] = e.get("cwd") or s["cwd"]
        s["client_version"] = e.get("version") or s["client_version"]
        msg = e.get("message") if isinstance(e.get("message"), dict) else {}
        if e.get("type") == "assistant":
            if msg.get("id") in before:
                continue
            if e.get("isApiErrorMessage"):
                api_errors += 1
            model = msg.get("model")
            if isinstance(model, str) and model not in models and not model.startswith("<"):
                models.append(model)
            if isinstance(msg.get("usage"), dict) and msg.get("id"):
                usage_by_msg[msg["id"]] = msg["usage"]
                own.add(msg["id"])
            for block in msg.get("content") or []:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                name, inp = block.get("name"), block.get("input") if isinstance(block.get("input"), dict) else {}
                if name == "Skill" and isinstance(inp.get("skill"), str):
                    skills.add(inp["skill"])
                elif name == "Read":
                    skills |= skills_in(str(inp.get("file_path", "")))
                elif name in SHELL_TOOLS:
                    cmd = str(inp.get("command", ""))
                    skills |= skills_in(cmd)
                    if block.get("id") and runs_tests(cmd):
                        pending[block["id"]] = cmd
        elif e.get("type") == "user":
            for block in msg.get("content") if isinstance(msg.get("content"), list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    if block.get("tool_use_id") in before:
                        continue
                    own.add(block.get("tool_use_id"))
                    if block.get("is_error"):
                        tool_errors += 1
                    cmd = pending.pop(block.get("tool_use_id"), None)
                    if cmd:
                        text = result_text(block.get("content"))
                        failed = bool(block.get("is_error"))
                        if failed and not re.match(r"\s*Exit code \d", text):
                            failed = None  # recusada ou interrompida: o erro não é do teste
                        tests.append(test_outcome(cmd, failed, text))
    if not seen_today:
        return None
    if seen is not None:
        seen |= own
    s["repo"], s["harness_attached"] = repo_of(s["cwd"])
    s["models"], s["skills_used"], s["tests"] = models, sorted(skills), test_summary(tests)
    if usage_by_msg:
        def total(key: str) -> int:
            return sum(u.get(key) or 0 for u in usage_by_msg.values() if isinstance(u.get(key) or 0, int))
        cached = total("cache_read_input_tokens")
        s["tokens"] = {"input_tokens": total("input_tokens") + cached + total("cache_creation_input_tokens"),
                       "cached_input_tokens": cached, "output_tokens": total("output_tokens"),
                       "reasoning_output_tokens": None}
    s["errors"] = {"api_errors": api_errors, "tool_errors": tool_errors, "aborted_turns": None}
    return s


# --- Codex ----------------------------------------------------------------------------------------------------

def _command_text(item: dict) -> str:
    parsed = item.get("parsed_cmd")
    if isinstance(parsed, list):
        cmds = [str(p.get("cmd", "")) for p in parsed if isinstance(p, dict)]
        if any(cmds):
            return " ; ".join(cmds)
    cmd = item.get("command")
    return " ".join(map(str, cmd)) if isinstance(cmd, list) else str(cmd or "")


def _shell_script(item: dict) -> str:
    """O comando como foi digitado: `parsed_cmd` separa as partes e perde o `|`, que decide de quem é o exit code."""
    cmd = item.get("command")
    if not isinstance(cmd, list):
        return str(cmd or "")
    words = [str(c) for c in cmd]
    for i, word in enumerate(words[:-1]):
        if word.lower() in ("-command", "-c", "-lc", "/c"):
            return " ".join(words[i + 1:])
    return " ".join(words)


def codex_session(path: Path, day: dt.date) -> dict | None:
    s = new_session("codex", path)
    seen_today = False
    tests: list[bool | None] = []
    skills: set[str] = set()
    models: list[str] = []
    before: dict | None = None
    last_today: dict | None = None
    aborted = task_errors = tool_errors = 0
    for e in events(path):
        typ = e.get("type")
        p = e.get("payload") if isinstance(e.get("payload"), dict) else {}
        when = local_date(e.get("timestamp"))
        if typ == "session_meta":
            s["session_id"] = p.get("id") or p.get("session_id")
            s["client_version"] = p.get("cli_version")
            s["cwd"] = p.get("cwd") or s["cwd"]
        if typ == "event_msg" and p.get("type") == "token_count":
            total = (p.get("info") or {}).get("total_token_usage")
            if isinstance(total, dict):
                if when is not None and when < day:
                    before = total
                elif when == day:
                    last_today = total
        if when != day:
            continue
        seen_today = True
        if typ == "turn_context":
            s["cwd"] = p.get("cwd") or s["cwd"]
            model = p.get("model")
            if isinstance(model, str) and model not in models:
                models.append(model)
        elif typ == "event_msg":
            kind = p.get("type")
            if kind == "turn_aborted":
                aborted += 1
            elif kind == "task_complete" and p.get("error"):
                task_errors += 1
            elif kind == "item_completed":
                item = p.get("item") if isinstance(p.get("item"), dict) else {}
                if item.get("type") in ("CommandExecution", "command_execution"):
                    text = _command_text(item)
                    skills |= skills_in(text)
                    try:
                        code = int(item.get("exit_code"))
                    except (TypeError, ValueError):
                        code = None
                    if code not in (0, None):
                        tool_errors += 1
                    script = _shell_script(item) or text
                    if code is not None and runs_tests(script):
                        tests.append(test_outcome(script, code != 0, str(item.get("aggregated_output") or "")))
    if not seen_today:
        return None
    s["repo"], s["harness_attached"] = repo_of(s["cwd"])
    s["models"], s["skills_used"], s["tests"] = models, sorted(skills), test_summary(tests)
    if last_today is not None:  # total acumulado: o dia é o último do dia menos o último de antes
        def delta(key: str) -> int | None:
            end = last_today.get(key)
            if not isinstance(end, int):
                return None
            start = (before or {}).get(key)
            return end - (start if isinstance(start, int) else 0)
        s["tokens"] = {k: delta(k) for k in
                       ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")}
    s["errors"] = {"api_errors": task_errors, "tool_errors": tool_errors, "aborted_turns": aborted}
    return s


# --- relatório ------------------------------------------------------------------------------------------------

def build_report(day: dt.date, claude_root: Path | None = None, codex_root: Path | None = None) -> dict:
    claude_root = claude_root or Path.home() / ".claude" / "projects"
    codex_root = codex_root or Path.home() / ".codex" / "sessions"
    sessions: list[dict] = []
    subagents: list[dict] = []
    for path in sorted(claude_root.glob("*/*.jsonl")) if claude_root.is_dir() else []:
        if touched_since(path, day) and (s := claude_session(path, day)):
            sessions.append(s)
    seen: dict[str, set[str]] = {}
    for path in sorted(claude_root.glob("*/*/subagents/**/agent-*.jsonl")) if claude_root.is_dir() else []:
        parent = path.relative_to(claude_root).parts[1]
        if touched_since(path, day) and (s := claude_session(path, day, seen.setdefault(parent, set()))):
            subagents.append({**s, "session_id": parent})
    for path in sorted(codex_root.rglob("rollout-*.jsonl")) if codex_root.is_dir() else []:
        if touched_since(path, day) and (s := codex_session(path, day)):
            sessions.append(s)
    runs = collections.Counter(s["session_id"] for s in subagents)
    for s in sessions + subagents:
        s.pop("cwd", None)  # caminho completo fica fora do relatório; o nome do repositório basta
    for s in sessions:
        # o Codex não separa subagentes neste formato: ausente é null
        s["subagents"] = runs[Path(s["file"]).stem] if s["client"] == "claude" else None

    n = len(sessions)

    def share(count: int) -> float | None:
        return round(count / n, 3) if n else None

    with_skill = sum(1 for s in sessions if s["skills_used"])
    with_tests = sum(1 for s in sessions if s["tests"]["runs"])
    skill_counts = collections.Counter(k for s in sessions for k in s["skills_used"])
    tokens = [s["tokens"] for s in subagents if s["tokens"]]
    return {
        "date": day.isoformat(),
        "evidence_level": EVIDENCE,
        "summary": {
            "sessions": n,
            "by_client": dict(collections.Counter(s["client"] for s in sessions)),
            "sessions_in_harness_repos": sum(1 for s in sessions if s["harness_attached"]),
            "sessions_with_skill_use": with_skill,
            "share_with_skill_use": share(with_skill),
            "skill_counts": dict(skill_counts.most_common()),
            "sessions_with_tests": with_tests,
            "share_with_tests": share(with_tests),
            "sessions_red_then_green": sum(1 for s in sessions if s["tests"]["red_then_green"]),
            "sessions_last_test_failed": sum(1 for s in sessions if s["tests"]["last_passed"] is False),
            "sessions_last_test_inconclusive": sum(
                1 for s in sessions if s["tests"]["runs"] and s["tests"]["last_passed"] is None),
            "subagents": {
                "runs": len(subagents),
                "with_skill_use": sum(1 for s in subagents if s["skills_used"]),
                "with_tests": sum(1 for s in subagents if s["tests"]["runs"]),
                "last_test_failed": sum(1 for s in subagents if s["tests"]["last_passed"] is False),
                "last_test_inconclusive": sum(
                    1 for s in subagents if s["tests"]["runs"] and s["tests"]["last_passed"] is None),
                "tokens": {k: sum(t[k] for t in tokens) for k in
                           ("input_tokens", "cached_input_tokens", "output_tokens")} if tokens else None,
            },
        },
        "sessions": sessions,
        "subagents": subagents,
        "limits": [
            "Mostra comportamento observado nos registros locais, não ganho de qualidade (isso é o benchmark R2).",
            "Skill 'usada' = invocada pela ferramenta Skill ou SKILL.md lido; não prova que o procedimento foi seguido.",
            "Teste = comando reconhecido (pytest, npm test...); suítes com outro nome não são contadas.",
            "Passou = o resumo do executor (unittest, pytest, jest, vitest, node) está na saída. Inconclusivo = sem "
            "resumo e sem código de saída do próprio teste (ex.: pytest | tail, segundo plano); não é aprovação.",
            "Subagentes do Claude saem à parte: não entram nas contagens nem nos tokens das sessões.",
            "Tokens do Claude somam as mensagens da API do dia; os do Codex são a diferença do total acumulado.",
        ],
    }


def _fmt(value: Any) -> str:
    return "—" if value is None else str(value)


def render_markdown(rep: dict) -> str:
    sm, sub = rep["summary"], rep["summary"]["subagents"]
    pct = lambda v: "—" if v is None else f"{v:.0%}"  # noqa: E731
    lines = [
        f"# Relatório diário do Harness — {rep['date']}",
        "",
        "> Relatório de funcionamento: o que os agentes fizeram hoje. **Não é benchmark** e não diz se a "
        "qualidade melhorou.",
        "",
        f"- Sessões: **{sm['sessions']}** ({', '.join(f'{k}: {v}' for k, v in sm['by_client'].items()) or '—'})",
        f"- Em repositórios com o Harness: **{sm['sessions_in_harness_repos']}**",
        f"- Com uso de skill: **{sm['sessions_with_skill_use']}** ({pct(sm['share_with_skill_use'])})"
        + (f" — {', '.join(f'{k} ×{v}' for k, v in sm['skill_counts'].items())}" if sm["skill_counts"] else ""),
        f"- Com testes: **{sm['sessions_with_tests']}** ({pct(sm['share_with_tests'])}); "
        f"falhou e depois passou: {sm['sessions_red_then_green']}; terminou com teste falhando: "
        f"{sm['sessions_last_test_failed']}; com o último teste inconclusivo: {sm['sessions_last_test_inconclusive']}",
        f"- Subagentes: **{sub['runs']}**; com skill: {sub['with_skill_use']}; com testes: {sub['with_tests']} "
        f"(último falhou: {sub['last_test_failed']}, inconclusivo: {sub['last_test_inconclusive']}); tokens "
        f"entrada / saída: {_fmt((sub['tokens'] or {}).get('input_tokens'))} / "
        f"{_fmt((sub['tokens'] or {}).get('output_tokens'))}",
        "",
    ]
    if rep["sessions"]:
        lines += ["| Agente | Repositório | Harness | Skills | Testes (rodadas/falhas/inconclusivos) | "
                  "Vermelho→verde | Último teste | Tokens entrada / saída | Erros | Subagentes |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for s in sorted(rep["sessions"], key=lambda x: (x["repo"] or "~", x["client"])):
            t, tok, err = s["tests"], s["tokens"] or {}, s["errors"] or {}
            last = {True: "passou", False: "**falhou**", None: "inconclusivo" if t["runs"] else "—"}[t["last_passed"]]
            errs = ", ".join(f"{k}={v}" for k, v in err.items() if v)
            lines.append(
                f"| {s['client']} | {_fmt(s['repo'])} | {'sim' if s['harness_attached'] else 'não'} | "
                f"{', '.join(s['skills_used']) or '—'} | {t['runs']}/{t['failed']}/{t['inconclusive']} | "
                f"{'sim' if t['red_then_green'] else '—'} | {last} | "
                f"{_fmt(tok.get('input_tokens'))} / {_fmt(tok.get('output_tokens'))} | {errs or '—'} | "
                f"{_fmt(s['subagents'])} |")
        lines.append("")
    lines += ["**Limites**", ""] + [f"- {x}" for x in rep["limits"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today(),
                        help="dia (AAAA-MM-DD, fuso local); padrão: hoje")
    parser.add_argument("--json", action="store_true", help="saída JSON em vez de Markdown")
    parser.add_argument("--output", type=Path, help="gravar também neste arquivo")
    parser.add_argument("--claude-root", type=Path, help="padrão: ~/.claude/projects")
    parser.add_argument("--codex-root", type=Path, help="padrão: ~/.codex/sessions")
    args = parser.parse_args(argv)
    rep = build_report(args.date, args.claude_root, args.codex_root)
    text = json.dumps(rep, indent=2, ensure_ascii=False) if args.json else render_markdown(rep)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
