"""Relatório diário de funcionamento: lê sessões locais do Claude Code e do Codex (formatos sintéticos)."""
import datetime as dt
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import daily_report as r  # noqa: E402

DAY = dt.date(2026, 11, 7)
TS = "2026-11-07T15:00:{:02d}.000Z"
OLD = "2026-11-05T15:00:00.000Z"


def write(path: Path, events):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(e) for e in events) + "\nnot json\n", encoding="utf-8")


def c_use(i, tid, name, **inp):
    return {"type": "assistant", "timestamp": TS.format(i), "sessionId": "cs1", "cwd": "REPO",
            "message": {"id": f"m{i}", "model": "claude-opus-5-5", "content": [
                {"type": "tool_use", "id": tid, "name": name, "input": inp}],
                "usage": {"input_tokens": 10, "cache_read_input_tokens": 100,
                          "cache_creation_input_tokens": 5, "output_tokens": 3}}}


def c_res(i, tid, text, err=False):
    return {"type": "user", "timestamp": TS.format(i), "sessionId": "cs1", "cwd": "REPO",
            "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}]}}


def x(i, typ, payload):
    return {"timestamp": TS.format(i), "type": typ, "payload": payload}


def x_cmd(i, cmd, code, out="..."):
    return x(i, "event_msg", {"type": "item_completed", "item": {
        "type": "CommandExecution", "command": ["pwsh.exe", "-Command", cmd], "parsed_cmd": [{"type": "unknown", "cmd": cmd}],
        "status": "completed", "exit_code": code, "aggregated_output": out}})


def x_tokens(i, total_in, total_out, ts=None):
    e = x(i, "event_msg", {"type": "token_count", "info": {"total_token_usage": {
        "input_tokens": total_in, "cached_input_tokens": total_in // 2, "output_tokens": total_out,
        "reasoning_output_tokens": 1}}})
    if ts:
        e["timestamp"] = ts
    return e


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "dev" / "proj"
        (self.repo / ".git").mkdir(parents=True)
        (self.repo / ".harness").mkdir()
        (self.repo / ".harness" / "manifest.json").write_text("{}", encoding="utf-8")
        (self.repo / "src").mkdir()
        self.plain = self.root / "dev" / "plain"
        (self.plain / ".git").mkdir(parents=True)
        self.claude = self.root / "claude"
        self.codex = self.root / "codex"
        rp = str(self.repo / "src")

        claude_events = [
            {"type": "custom-title", "sessionId": "cs1", "customTitle": "x"},
            c_use(1, "a", "Skill", skill="tdd-workflow"), c_res(2, "a", "Launching skill: tdd-workflow"),
            c_use(3, "b", "Bash", command="python -m pytest -q"), c_res(4, "b", "Exit code 1\n1 failed in 0.10s", True),
            c_use(5, "c", "Edit", file_path="x.py"), c_res(6, "c", "ok"),
            c_use(7, "d", "Bash", command="python -m pytest -q"), c_res(8, "d", "1 passed in 0.10s"),
            c_use(9, "e", "Read", file_path="C:/Users/u/.claude/skills/verification-loop/SKILL.md"), c_res(10, "e", "..."),
        ]
        # a mesma mensagem da API repetida em duas linhas não conta tokens duas vezes
        claude_events.append(dict(claude_events[-2]))
        claude_events.append({"type": "assistant", "timestamp": TS.format(11), "sessionId": "cs1", "cwd": "REPO",
                              "isApiErrorMessage": True, "message": {"id": "err", "content": []}})
        for e in claude_events:
            if e.get("cwd") == "REPO":
                e["cwd"] = rp
        write(self.claude / "C--dev-proj" / "cs1.jsonl", claude_events)
        write(self.claude / "C--dev-old" / "old.jsonl", [
            {"type": "assistant", "timestamp": OLD, "sessionId": "old", "cwd": str(self.plain),
             "message": {"id": "o", "content": []}}])

        write(self.codex / "2026" / "11" / "07" / "rollout-1.jsonl", [
            x(0, "session_meta", {"id": "xs1", "cwd": str(self.plain), "cli_version": "0.167.0"}),
            x_tokens(0, 1000, 10, ts=OLD),  # antes do dia: desconta do total
            x(1, "turn_context", {"cwd": str(self.plain), "model": "gpt-5.5-codex", "effort": "high"}),
            x_cmd(2, "Get-Content C:/Users/u/.agents/skills/tdd-workflow/SKILL.md", 0),
            x_cmd(3, "npm test", 1),
            x_cmd(4, "npm test", "0", "Tests:       4 passed, 4 total"),
            x(5, "event_msg", {"type": "turn_aborted", "reason": "interrupted"}),
            x_tokens(6, 1500, 25),
        ])
        self.report = r.build_report(DAY, claude_root=self.claude, codex_root=self.codex)


class ReportTests(Fixture):
    def session(self, client):
        return next(s for s in self.report["sessions"] if s["client"] == client)

    def test_only_sessions_of_the_day(self):
        self.assertEqual(sorted(s["client"] for s in self.report["sessions"]), ["claude", "codex"])

    def test_claude_session(self):
        s = self.session("claude")
        self.assertEqual(s["repo"], "proj")
        self.assertTrue(s["harness_attached"])
        self.assertEqual(s["skills_used"], ["tdd-workflow", "verification-loop"])
        self.assertEqual(s["tests"], {"runs": 2, "failed": 1, "inconclusive": 0, "red_then_green": True, "last_passed": True})
        self.assertEqual(s["tokens"], {"input_tokens": 115 * 5, "cached_input_tokens": 500, "output_tokens": 15,
                                       "reasoning_output_tokens": None})
        self.assertEqual(s["errors"], {"api_errors": 1, "tool_errors": 1, "aborted_turns": None})
        self.assertEqual(s["models"], ["claude-opus-5-5"])

    def test_codex_session(self):
        s = self.session("codex")
        self.assertEqual(s["repo"], "plain")
        self.assertFalse(s["harness_attached"])
        self.assertEqual(s["skills_used"], ["tdd-workflow"])
        self.assertEqual(s["tests"], {"runs": 2, "failed": 1, "inconclusive": 0, "red_then_green": True, "last_passed": True})
        self.assertEqual(s["tokens"]["input_tokens"], 500)  # 1500 no fim do dia - 1000 antes
        self.assertEqual(s["tokens"]["output_tokens"], 15)
        self.assertEqual(s["errors"]["aborted_turns"], 1)
        self.assertEqual(s["models"], ["gpt-5.5-codex"])
        self.assertEqual(s["client_version"], "0.167.0")

    def test_summary_and_honesty_label(self):
        sm = self.report["summary"]
        self.assertEqual(sm["sessions"], 2)
        self.assertEqual(sm["sessions_in_harness_repos"], 1)
        self.assertEqual(sm["sessions_with_skill_use"], 2)
        self.assertEqual(sm["sessions_with_tests"], 2)
        self.assertEqual(self.report["evidence_level"], "OPERATIONAL_LOG_ONLY_NOT_A_BENCHMARK")

    def test_markdown_has_no_conversation_content(self):
        md = r.render_markdown(self.report)
        self.assertIn("tdd-workflow", md)
        self.assertNotIn("1 failed", md)
        self.assertNotIn("Launching skill", md)
        self.assertIn("não é benchmark", md.lower())


class RepoOfTests(unittest.TestCase):
    def test_worktree_maps_to_main_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp) / "plataforma"
            (main / ".git" / "worktrees" / "b27").mkdir(parents=True)
            wt = Path(tmp) / "wts" / "b27-abc"
            (wt / ".harness").mkdir(parents=True)
            (wt / ".harness" / "manifest.json").write_text("{}", encoding="utf-8")
            (wt / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'b27'}\n", encoding="utf-8")
            self.assertEqual(r.repo_of(str(wt / "src")), ("plataforma", True))
            self.assertEqual(r.repo_of("file:///" + str(wt).replace("\\", "/")), ("plataforma", True))


class EmptyDayTests(unittest.TestCase):
    def test_no_sessions_is_null_not_zero_rates(self):
        with tempfile.TemporaryDirectory() as tmp:
            rep = r.build_report(DAY, claude_root=Path(tmp) / "c", codex_root=Path(tmp) / "x")
        self.assertEqual(rep["summary"]["sessions"], 0)
        self.assertIsNone(rep["summary"]["share_with_skill_use"])

    def test_session_without_tests_reports_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "c" / "p" / "s.jsonl", [c_use(1, "a", "Bash", command="ls")])
            rep = r.build_report(DAY, claude_root=root / "c", codex_root=root / "x")
        s = rep["sessions"][0]
        self.assertEqual(s["tests"], {"runs": 0, "failed": 0, "inconclusive": 0, "red_then_green": False, "last_passed": None})
        self.assertIsNone(s["repo"])  # cwd sem Git não vira repositório inventado


class OutcomeTests(unittest.TestCase):
    """HE-R1-08: the exit code of `pytest | tail` is the one of `tail`; it was counted as a green test."""
    RAN_OK = "Ran 414 tests in 122.3s\n\nOK (skipped=2)"
    RAN_BAD = "Ran 3 tests in 0.1s\n\nFAILED (failures=1)"

    def check(self, cases):
        for cmd, failed, text, want in cases:
            with self.subTest(cmd=cmd, text=text):
                self.assertIs(r.test_outcome(cmd, failed, text), want)

    def test_exit_code_counts_when_it_belongs_to_the_test(self):
        for cmd in ("python -m unittest x", "cd x && JEV=0 python -W error -m unittest discover -s tests 2>&1",
                    "cd x; python -m unittest", "set -o pipefail; python -m unittest x | tail -3",
                    '& "C:/Program Files/py/python.exe" -m unittest x', "python -m unittest -k 'a|b; c'",
                    "python -m unittest \\\n  tests.x"):
            self.check([(cmd, False, self.RAN_OK, True), (cmd, True, "", False),
                        (cmd, False, "", None)])  # exit 0 with no summary: maybe no test ran at all
        self.check([
            ("pytest -q && echo pronto", False, "5 passed in 0.12s", True),
            ("python -m unittest tests.x", False, self.RAN_BAD + "\n" + self.RAN_OK, True),  # a nested run, printed
            ("npm test", False, "\u2139 tests 9\n\u2139 pass 9\n\u2139 fail 0", True),  # node --test
            ("npm test | tail", False, "# pass 8\n# fail 1", False),
        ])

    def test_no_proof_no_result(self):
        self.check([
            ("python -m unittest x", False, "Ran 0 tests in 0.0s\n\nOK", None),
            ("npm test", False, "No tests found", None),
            ("! pytest -q", False, "", None),
            ("set +o pipefail; pytest -q | tail -1", True, "", None),
            ("pytest -q", True, "Exit code 127\npytest: command not found", None),
            ("pytest -q", None, "The user doesn't want to proceed with this tool use.", None),
            ("pytest -q", None, "1 failed in 0.1s", False),
            ("for t in a b; do pytest -q $t | tail -1; done", False, "3 passed in 0.1s\nERROR: file not found: b", None),
            ("for t in a b; do pytest -q $t | tail -1; done", False, "3 passed in 0.1s\n1 failed in 0.1s", False),
            ("foreach ($t in $a) { pytest $t | Select-Object -Last 1 }", False, "3 passed in 0.1s", None),
            # a loop that is not around the test does not hide anything
            ("for f in a b; do cat $f; done; pytest -q | tail -1", False, "3 passed in 0.1s", True),
            ("python - <<'E'\nfor x in y:\n  pass\nE\npytest -q | tail -1", False, "3 passed in 0.1s", True),
        ])

    def test_summary_search_is_not_quadratic_on_blank_lines(self):
        start = time.perf_counter()
        self.assertIsNone(r.test_outcome("pytest | tail", False, "\n" * 100_000))
        self.assertLess(time.perf_counter() - start, 5)

    def test_masked_exit_code_needs_the_summary_of_the_runner(self):
        for cmd in ("python -m unittest discover -s tests 2>&1 | tail -5", "python -m unittest x; echo fim",
                    "python -m unittest x || true", "python -m unittest x\necho fim", "python -m unittest x & wait",
                    'bash -lc "python -m unittest x | tail -5"'):
            self.check([(cmd, False, "", None), (cmd, False, self.RAN_OK, True), (cmd, False, self.RAN_BAD, False)])
        self.check([
            ("pytest -q | tail -1", False, "\x1b[31m=== 1 failed, 4 passed in 0.12s ===\x1b[0m", False),
            ("pytest -q | tail -1", False, "5 passed, 1 skipped in 0.12s", True),
            ("pytest -q | tail -1", False, "no tests ran in 0.01s", None),
            ("npm test | tail", False, "Tests:       1 failed, 4 passed, 5 total", False),
            ("npm test | tail", False, "Test Suites: 1 failed, 1 total\nTests:       4 passed, 4 total", False),
            ("npx vitest run | tail", False, " Test Files  2 passed (2)\n      Tests  9 passed (9)", True),
            ("pytest a | tail -1; pytest b >/dev/null", False, "5 passed in 0.12s", None),  # one of two is hidden
            ("pytest -q && ruff check .", True, "5 passed in 0.12s", True),  # the failure is ruff's
            ("pytest -q; ruff check .", True, "", None),
        ])

    def test_background_run_has_no_result_yet(self):
        self.check([
            ("python -m pytest", False, "Command running in background with ID: b1. Output is being written to: x", None),
            ("python -m pytest", False, "Command did not complete within its 60s timeout and was moved to the "
             "background (ID: b8). Output is being written to: x", None),
            # what had already been printed comes first
            ("pytest a && pytest b", False, "." * 450 + "\n5 passed in 1.0s\n5 passed in 1.0s\nCommand did not complete "
             "within its 60s timeout and was moved to the background (ID: b8). Output", None)])

    def test_mentioning_a_runner_is_not_running_it(self):
        for cmd in ("grep -rn unittest tests", "git commit -m 'corrige pytest; pytest ok'", "cat pytest.ini",
                    "pip install pytest", "rg pytest | head", "python - <<'E'\nimport unittest\nE",
                    "python -c 'import pytest'", "Get-Content tests/jest.config.js", "# pytest",
                    "python -m pip install pytest", "npm install -D vitest", "uv add --dev pytest", "poetry add pytest",
                    "pytest --version", "pytest --collect-only -q", "npx vitest --help", "rm pytest.ini",
                    "cd /tmp/pytest && ls", "sleep 5 # espera o pytest"):
            with self.subTest(cmd=cmd):
                self.assertFalse(r.runs_tests(cmd))
        for cmd in ("cd a && pytest", "npm run test", "uv run pytest -q", 'bash -lc "pytest"', "timeout 60 pytest",
                    "FOO=1 python -m pytest", "for t in a b; do python -m unittest $t; done",
                    "python - <<'E'\nprint(1)\nE\npython -m pytest"):
            with self.subTest(cmd=cmd):
                self.assertTrue(r.runs_tests(cmd))


class HonestReportTests(unittest.TestCase):
    def build(self, events, sub=None, codex=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        write(root / "c" / "p" / "cs1.jsonl", events)
        for name, evs in (sub or {}).items():
            write(root / "c" / "p" / "cs1" / "subagents" / name, evs)
        if codex:
            write(root / "x" / "rollout-1.jsonl", codex)
        return r.build_report(DAY, claude_root=root / "c", codex_root=root / "x")

    def test_claude_pipe_is_not_green(self):
        rep = self.build([c_use(1, "a", "Bash", command="pytest -q | tail -1"), c_res(2, "a", "...")])
        self.assertEqual(rep["sessions"][0]["tests"], {"runs": 1, "failed": 0, "inconclusive": 1,
                                                       "red_then_green": False, "last_passed": None})
        self.assertEqual(rep["summary"]["sessions_last_test_inconclusive"], 1)
        self.assertIn("inconclusivo", r.render_markdown(rep))

    def test_claude_result_in_blocks_is_read(self):
        res = c_res(2, "a", [{"type": "text", "text": "1 failed, 2 passed in 0.10s"}])
        rep = self.build([c_use(1, "a", "Bash", command="pytest -q | tail -1"), res])
        self.assertIs(rep["sessions"][0]["tests"]["last_passed"], False)

    def test_codex_pipe_is_not_green(self):
        rep = self.build([], codex=[x(1, "turn_context", {"cwd": "x"}), x_cmd(2, "npm test | tail -3", 0)])
        self.assertEqual(rep["sessions"][0]["tests"]["inconclusive"], 1)

    def test_subagents_are_reported_apart_and_never_counted_twice(self):
        shared = c_use(3, "s1", "Bash", command="python -m pytest")
        agent = [shared, c_res(4, "s1", "Exit code 1\n1 failed in 0.10s", True)]
        rep = self.build([c_use(1, "a", "Bash", command="ls")],
                         sub={"agent-1.jsonl": agent, "agent-2.jsonl": agent + [c_use(5, "k", "Skill", skill="tdd")],
                              "agent-3.jsonl": [dict(c_use(1, "z", "Bash", command="ls"), timestamp=OLD)]})
        sm = rep["summary"]
        self.assertEqual((sm["sessions"], sm["sessions_with_tests"]), (1, 0))  # the session series stays comparable
        self.assertEqual(rep["sessions"][0]["subagents"], 2)  # the third is from another day
        self.assertEqual(sm["subagents"]["runs"], 2)
        self.assertEqual(sm["subagents"]["with_tests"], 1)  # agent-2 repeats the messages of agent-1
        self.assertEqual(sm["subagents"]["last_test_failed"], 1)
        self.assertEqual(sm["subagents"]["with_skill_use"], 1)
        self.assertEqual(sm["subagents"]["tokens"]["output_tokens"], 3 * 2)
        self.assertIn("Subagentes", r.render_markdown(rep))

    def test_repeated_tool_error_counts_once(self):
        agent = [c_use(3, "s1", "Bash", command="ls"), c_res(4, "s1", "Exit code 1", True)]
        rep = self.build([], sub={"agent-1.jsonl": agent, "agent-2.jsonl": agent})
        self.assertEqual([s["errors"]["tool_errors"] for s in rep["subagents"]], [1, 0])

    def test_no_subagent_tokens_is_null(self):
        rep = self.build([c_use(1, "a", "Bash", command="ls")])
        self.assertEqual(rep["summary"]["subagents"]["runs"], 0)
        self.assertIsNone(rep["summary"]["subagents"]["tokens"])


if __name__ == "__main__":
    unittest.main()
