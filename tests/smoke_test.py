#!/usr/bin/env python3
"""End-to-end smoke test for the template.

Bootstraps a fresh workspace (into a path with a space on purpose), seeds it
with journals / notes / LEARNINGS, then runs every scheduled job, hook and
installer the way launchd, cron and Claude Code would. `claude`, `launchctl`,
`crontab` and `osascript` are recording shims, so nothing is installed on the
machine running the test and no model is called.

    python3 tests/smoke_test.py          # exit 1 on any failure
    python3 tests/smoke_test.py --keep   # keep the temp dir for inspection

Stdlib only. Runs on macOS (incl. /bin/bash 3.2) and Linux.
"""
import datetime as dt
import json
import os
import pathlib
import plistlib
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
TMP = pathlib.Path(tempfile.mkdtemp(prefix="owt-smoke-")).resolve()  # macOS /var → /private/var
WS = TMP / "my ws"            # the space is deliberate
HOME = TMP / "home"
SHIM = TMP / "shim"
CALLS = TMP / "calls.log"     # one line per shim call: name|cwd|args
TODAY = dt.date.today()
failures = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        failures.append(what)


def run(cmd, cwd=WS, env=None, stdin=""):
    e = {"HOME": str(HOME), "PATH": f"{SHIM}:{os.environ['PATH']}",
         "LLM_PROBE_URL": "file:///dev/null", "LANG": "en_US.UTF-8"}
    e.update(env or {})
    return subprocess.run(cmd, cwd=cwd, env=e, input=stdin, capture_output=True,
                          text=True, timeout=300)


def calls(name):
    if not CALLS.exists():
        return []
    return [l.split("|", 2) for l in CALLS.read_text().splitlines() if l.startswith(name + "|")]


def make_shims():
    SHIM.mkdir(parents=True)
    HOME.mkdir()
    for name, tail in {"claude": "cat >/dev/null", "launchctl": "", "osascript": "",
                       "crontab": '[ "$1" = "-l" ] && exit 1; cat >/dev/null'}.items():
        p = SHIM / name
        p.write_text(f'#!/bin/bash\necho "{name}|$(pwd)|$*" >> "{CALLS}"\n{tail}\nexit 0\n')
        p.chmod(0o755)


def seed():
    mem = WS / "memory"
    for ago in (0, 1, 2, 3, 9, 15, 40, 120):
        d = TODAY - dt.timedelta(days=ago)
        p = mem / f"{d}.md"
        p.write_text(f"# {d}\n\n## Auth migration  [hall_events]\n\n"
                     f"- [hall_events] moved auth to the new cluster (day {ago})\n"
                     "- [hall_facts] decided on Postgres 16\n", encoding="utf-8")
        ts = dt.datetime.combine(d, dt.time(21)).timestamp()
        os.utime(p, (ts, ts))
    links = " ".join(f"[[missing-{i}]]" for i in range(6))
    todos = "".join(f"- [ ] task {i}\n" for i in range(22))
    (WS / "notes/01-Projects/Active/auth.md").write_text(
        f"---\ntitle: Auth\ndate: {TODAY}\ntags: [auth]\nstatus: active\n---\n\n# Auth\n\n{links}\n\n{todos}",
        encoding="utf-8")
    ev = "".join(f"  - {TODAY - dt.timedelta(days=a)}: scripts/x.py:{a}\n" for a in (40, 20, 2))
    with open(WS / "LEARNINGS.md", "a", encoding="utf-8") as f:
        f.write(f"\n## [CORRECTION-{TODAY:%Y%m%d}-001] Hard-coded paths\n\n"
                "- **claim**: scripts keep hard-coding home paths\n- **type**: correction\n"
                "- **recurring_count**: 3\n- **status**: active\n- **evidence**:\n" + ev +
                "- **suggested_action**: grep for /home/ before pushing\n- **blast_radius**: one repo\n")
    # Alerts go to stdout (= the job's log) so we can see them arrive.
    (WS / "cron/config.env").write_text("NOTIFY_CHANNEL=stdout\n")
    # Pretend the user last curated 12 days ago: the 9-day-old journal gets
    # rotated into memory/archive-YYYY-MM/ but must stay in the backlog.
    (WS / "cron/state").mkdir(parents=True, exist_ok=True)
    (WS / "cron/state/curate-memory.json").write_text(
        json.dumps({"last_curated_date": str(TODAY - dt.timedelta(days=12))}))


def hook(name, event):
    cmd = ["python3" if name.endswith(".py") else "bash", str(WS / ".claude/hooks" / name)]
    payload = {"session_id": "smoke", "cwd": str(WS), "transcript_path": "", **event}
    return run(cmd, env={"CLAUDE_PROJECT_DIR": str(WS)}, stdin=json.dumps(payload))


def check_classify_enforce():
    """The LLM's enforce pick is kept for corrections, normalised otherwise (LLM stubbed)."""
    import importlib.util
    import types
    sys.modules.setdefault("httpx", types.ModuleType("httpx"))  # only call_llm uses it
    spec = importlib.util.spec_from_file_location("cc", WS / "scripts/classify-corrections.py")
    cc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cc)

    def classify(reply):
        cc.call_llm = lambda *a, **kw: reply
        return cc.classify({"prev_action": "rm notes/a.md", "user_msg": "use trash, not rm"}, "key")

    ok = classify('{"label":"correction","confidence":0.9,"enforce":"hook","enforce_hint":"block rm"}')
    check(ok["enforce"] == "hook" and ok["enforce_hint"] == "block rm"
          and classify('{"label":"correction","confidence":0.9,"enforce":"magic"}')["enforce"] == "doc"
          and classify('{"label":"new_request","confidence":0.9,"enforce":"hook"}')["enforce"] == "n/a",
          "classify-corrections tags corrections with an enforce mechanism")


def check_graphify_gate():
    """A re-extracted file that collapsed (192 -> 48 nodes) blocks the merge; a healthy one passes."""
    out = TMP / "gate/graphify-out"
    out.mkdir(parents=True)
    root = str(TMP / "gate/memory")
    nodes = lambda path, n: [{"source_file": path, "id": f"{path}#{i}"} for i in range(n)]
    (out / ".graphify_root").write_text(root)
    (out / "graph.json").write_text(json.dumps({"nodes": nodes("reflections.md", 192) + nodes("a.md", 10)}))
    (out / ".graphify_uncached.txt").write_text(f"{root}/reflections.md\n{root}/a.md\n")
    gate = ["python3", str(WS / "scripts/graphify-extract-gate.py")]
    (out / ".graphify_semantic_new.json").write_text(json.dumps(
        {"nodes": nodes(f"{root}/reflections.md", 48) + nodes(f"{root}/a.md", 12)}))
    bad = run(gate, cwd=out.parent)
    (out / ".graphify_semantic_new.json").write_text(json.dumps(
        {"nodes": nodes(f"{root}/reflections.md", 210) + nodes(f"{root}/a.md", 12)}))
    good = run(gate, cwd=out.parent)
    check(bad.returncode == 1 and "x reflections.md: 192 -> 48" in bad.stdout and good.returncode == 0,
          "graphify-extract-gate blocks a collapsed re-extract, passes a healthy one")


def plist_jobs():
    for p in sorted((WS / "cron/launchd").glob("*.plist")):
        d = plistlib.loads(p.read_bytes())
        sub = lambda s: s.replace("__PROJECT_DIR__", str(WS)).replace("__HOME__", str(HOME))
        env = {k: sub(v) for k, v in d.get("EnvironmentVariables", {}).items()}
        env["PATH"] = f"{SHIM}:{env.get('PATH', '/usr/bin:/bin')}"
        yield p.stem, [sub(a) for a in d["ProgramArguments"]], env, sub(d.get("WorkingDirectory") or "/")


def main():
    make_shims()
    print(f"workspace: {WS}")

    print("bootstrap")
    r = run(["bash", str(REPO / "bootstrap.sh"), "--path", str(WS), "--yes"], cwd=TMP)
    check(r.returncode == 0, "bootstrap exits 0")
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], sep="\n")
        return 1
    check((WS / ".claude/flags/welcome-profile-setup.flag").exists(), "fresh workspace gets the welcome flag")
    check((WS / "MEMORY_COMPACT.md").exists(), "MEMORY_COMPACT.md generated (CLAUDE.md wake-up reads it)")
    seed()

    print("hooks (UserPromptSubmit / PreToolUse / PostToolUse)")
    r = hook("memory-search-trigger.py", {"hook_event_name": "UserPromptSubmit",
                                          "prompt": "what did we decide about the auth migration last week?"})
    check(r.returncode == 0 and "additionalContext" in r.stdout, "memory-search-trigger injects recall")
    r = hook("correction-capture.py", {"hook_event_name": "UserPromptSubmit",
                                       "prompt": "no, that's wrong, I told you Postgres 16"})
    check(r.returncode == 0 and (WS / "cron/state/pending-corrections.jsonl").exists(),
          "correction-capture queues the correction")
    r = hook("runtime-friction-monitor.py", {"hook_event_name": "PostToolUse", "tool_name": "Bash",
                                             "tool_input": {"command": "ls"}, "tool_response": {"stdout": ""}})
    check(r.returncode == 0, "runtime-friction-monitor exits 0")
    state = HOME / ".claude/state/friction/big.json"
    state.write_text(json.dumps({"loops": {f"Bash|op{i}": 1 for i in range(401)}}))
    r = hook("runtime-friction-monitor.py", {"session_id": "big", "hook_event_name": "PostToolUse",
                                             "tool_name": "Bash", "tool_input": {"command": "new op"},
                                             "tool_response": {"stdout": ""}})
    check(r.returncode == 0 and len(json.loads(state.read_text())["loops"]) < 400,
          "runtime-friction-monitor prunes a 400+ op session without crashing")
    bash = lambda cmd: hook("bash-guard.py", {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                              "tool_input": {"command": cmd}})
    blocked, commit_msg = bash("git commit --no-verify -m wip"), bash("git commit -m 'drop -n and --no-verify'")
    check(blocked.returncode == 2 and "git hooks" in blocked.stderr and commit_msg.returncode == 0,
          "bash-guard blocks --no-verify, not a commit message that mentions it")

    print("scripts")
    check_classify_enforce()
    check_graphify_gate()

    print("scheduled jobs, as launchd runs them")
    names = []
    for name, args, env, cwd in plist_jobs():
        names.append(name)
        r = run(args, cwd=cwd, env=env)
        check(r.returncode == 0, f"{name} exits 0 {r.stdout.strip()[-160:] if r.returncode else ''}")
    check(len(names) == 17, f"17 plists shipped (found {len(names)})")
    llm = calls("claude")
    check(len(llm) == 5, f"5 prompt jobs reached claude -p (got {len(llm)})")
    check(all(c[1] == str(WS) for c in llm), "claude -p runs inside the workspace")

    print("runner.sh as POSIX cron runs it (cwd=$HOME, bare PATH, no coreutils on macOS)")
    CALLS.unlink(missing_ok=True)
    r = run([str(WS / "cron/runner.sh"), "memory-janitor"], cwd=HOME, env={"PATH": f"{SHIM}:/usr/bin:/bin"})
    llm = calls("claude")
    check(r.returncode == 0 and len(llm) == 1 and llm[0][1] == str(WS),
          f"runner reaches claude from $HOME and cds into the workspace ({r.stderr.strip()[-160:]})")

    print("flags and reports")
    flags = WS / ".claude/flags"
    for f in ("broken-links", "notes-todo", "curate-memory", "weekly-review"):
        check((flags / f"{f}.flag").exists(), f"{f}.flag written")
    log = WS / "cron/logs/broken-links-check-launchd.log"
    check(log.exists() and "[notify] broken wikilinks" in log.read_text(),
          "a job started straight from its plist picks up cron/config.env for alerts")
    run(["bash", "cron/bin/curate-memory.sh"])
    flag = flags / "curate-memory.flag"
    nine = str(TODAY - dt.timedelta(days=9))
    check(flag.exists() and nine in flag.read_text(), "curate backlog keeps a journal already rotated to archive")
    report = next((p.read_text() for p in (WS / "cron/state").glob("weekly-review-*.md")), "")
    check("Captured corrections not classified (1)" in report, "weekly review lists the unclassified correction")
    r = run(["python3", "scripts/learnings-promotion-check.py", "--json", "--gate", "0"])
    found = json.loads(r.stdout)["candidates"] if r.returncode == 0 else []
    check(len(found) == 1 and found[0]["evidence_count"] == 3, "promotion-check counts 3 evidence lines, not 5")
    r = hook("session-start-flags.sh", {"hook_event_name": "SessionStart", "source": "startup"})
    check(r.returncode == 0 and "curate-memory" in json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"],
          "SessionStart hook injects pending flags")
    for h in ("budget-flag-guard.py", "plan-resume-check.sh"):
        check(hook(h, {"hook_event_name": "SessionStart", "source": "startup"}).returncode == 0, f"{h} exits 0")

    print("installers (shimmed)")
    CALLS.unlink(missing_ok=True)
    r = run(["bash", "cron/install-linux.sh", "--help"])
    check(r.returncode == 0 and not calls("crontab"), "install-linux --help installs nothing")
    r = run(["bash", "cron/install-linux.sh", "--bogus"])
    check(r.returncode != 0 and not calls("crontab"), "install-linux rejects unknown options")
    r = run(["bash", "cron/install-linux.sh", "--dry-run"])
    check(r.returncode == 0 and "17 jobs" in r.stdout and f"'{WS}/cron/runner.sh'" in r.stdout,
          f"install-linux --dry-run: 17 jobs, workspace path quoted (rc={r.returncode} {r.stderr.strip()[-200:]})")
    r = run(["bash", "cron/install-mac.sh"])
    agents = list((HOME / "Library/LaunchAgents").glob("org.mklee.*.plist"))
    check(r.returncode == 0 and len(agents) == 17, f"install-mac installs 17 agents ({len(agents)})")
    check(not any("__PROJECT_DIR__" in a.read_text() for a in agents), "installed plists have no placeholders")
    r = run(["bash", "cron/install-mac.sh", "--uninstall"])
    check(r.returncode == 0 and not list((HOME / "Library/LaunchAgents").glob("org.mklee.*")), "install-mac --uninstall removes them")

    r = run(["bash", "scripts/health-check.sh"])
    check(r.returncode == 0, f"health-check reports no errors ({r.stdout.strip()[-300:] if r.returncode else ''})")

    print("dispatch (fake claude printing a stream)")
    fake = TMP / "fake-claude"
    fake.mkdir()
    (fake / "claude").write_text(
        '#!/bin/bash\necho "cwd=$PWD $*" > "$FAKE_ARGS"\n'
        """echo '{"type":"system","subtype":"init"}'\n"""
        """echo '{"type":"assistant","parent_tool_use_id":null,"message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"pytest -q"}}]}}'\n"""
        """echo '{"type":"user","message":{"content":[{"type":"tool_result","is_error":true,"content":"Permission to use Bash has been denied because Claude Code is running in dont ask mode."}]}}'\n"""
        '[ -n "${FAKE_SLEEP:-}" ] && sleep "$FAKE_SLEEP"\n'
        '[ "$FAKE" = none ] && exit 0\n'
        """echo '{"type":"result","is_error":false,"session_id":"s1","num_turns":40,"result":"x","permission_denials":[{"tool_name":"Bash","tool_input":{"command":"sed -i x"}}]}'\n"""
        """echo '{"type":"result","is_error":false,"session_id":"s1","num_turns":1,"result":"done","permission_denials":[]}'\n""")
    (fake / "claude").chmod(0o755)
    disp = ["bash", str(WS / ".claude/skills/dispatch/dispatch.sh"), "--repo", str(WS), "task"]
    env = {"PATH": f"{fake}:{os.environ['PATH']}", "FAKE_ARGS": str(TMP / "fake-args"),
           "DISPATCH_LOG_DIR": str(TMP / "dispatch-log")}
    r = run(disp, env=env)
    args = (TMP / "fake-args").read_text() if (TMP / "fake-args").exists() else ""
    check(r.returncode == 0 and "turns: 41" in r.stdout and "sed -i x" in r.stdout,
          "dispatch merges every result event: denials kept, turns summed"
          + ("" if r.returncode == 0 else f" (rc={r.returncode} {r.stderr.strip()[-200:]})"))
    check("--permission-mode dontAsk" in args and "stream-json" in args, "dispatch runs dontAsk and streams events")
    st = run(["bash", disp[1], "--status"], env=env)
    check(st.returncode == 0 and "1 calls" in st.stdout and "denied 1" in st.stdout
          and "last: Bash(pytest -q)" in st.stdout and "finished" in st.stdout,
          f"dispatch --status summarizes the newest run ({st.stdout.strip()[-200:]})")
    r = run(disp, env={**env, "FAKE_SLEEP": "3", "DISPATCH_HEARTBEAT": "1"})
    check(r.returncode == 0 and "progress: " in r.stdout and "silent" in r.stdout,
          "dispatch prints progress lines while the run is going")
    # --worktree: a repo whose origin is a local bare clone
    wr, origin = TMP / "wt-repo", TMP / "wt-origin.git"
    g = lambda *a, cwd=wr: run(["git", *a], cwd=cwd)
    wr.mkdir()
    g("init", "-q", "-b", "main"); (wr / "f").write_text("1\n")
    g("add", "f"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c1")
    run(["git", "clone", "-q", "--bare", str(wr), str(origin)], cwd=TMP)
    g("remote", "add", "origin", str(origin)); g("fetch", "-q", "origin"); g("remote", "set-head", "origin", "-a")
    wdisp = ["bash", disp[1], "--repo", str(wr), "--worktree", "t1", "task"]
    r = run(wdisp, env=env)
    wt = TMP / "wt-repo-wt" / "t1"
    args = (TMP / "fake-args").read_text() if r.returncode == 0 else ""
    check(r.returncode == 0 and f"cwd={wt} " in args and "from origin/main" in r.stdout
          and g("branch", "--show-current", cwd=wt).stdout.strip() == "t1",
          "dispatch --worktree creates <repo>-wt/<name> on a new branch from origin's default and runs there"
          + ("" if r.returncode == 0 else f" (rc={r.returncode} {r.stderr.strip()[-200:]})"))
    r = run(wdisp, env=env)
    check(r.returncode == 0 and "(reused" in r.stdout, "dispatch --worktree reuses an existing worktree")
    r = run(["bash", disp[1], "--repo", str(wr), "--worktree", "t2", "--branch", "feat/t2", "task"], env=env)
    check(r.returncode == 0 and g("branch", "--show-current", cwd=TMP / "wt-repo-wt" / "t2").stdout.strip() == "feat/t2",
          "dispatch --worktree --branch names the branch separately from the directory")
    r = run(disp[:-1] + ["--settings", '{"includeCoAuthoredBy": false}', "--append-system-prompt-file", "/x/map.txt", "task"], env=env)
    args = (TMP / "fake-args").read_text() if r.returncode == 0 else ""
    check('--settings {"includeCoAuthoredBy": false}' in args and "--append-system-prompt-file /x/map.txt" in args,
          "dispatch passes --settings and --append-system-prompt-file through to claude")
    r = run(["bash", disp[1], "--repo", str(wr), "--worktree", "../x", "task"], env=env)
    check(r.returncode == 2, "dispatch --worktree rejects names with ..")
    r = run(disp, env={**env, "FAKE": "none"})
    check(r.returncode == 1, "dispatch exits 1 when the stream has no result event")
    r = run(disp[:-1] + ["--auto", "--write", "task"], env=env)
    args = (TMP / "fake-args").read_text() if r.returncode == 0 else ""
    check("--permission-mode auto" in args and "Edit(.claude/settings*.json)" in args
          and "Write(.claude/hooks/**)" in args and "Bash(git push:*)" in args,
          "dispatch --auto runs auto mode and still denies .claude settings/hooks and push")
    r = run(disp[:-1] + ["--auto", "task"], env=env)
    args = (TMP / "fake-args").read_text() if r.returncode == 0 else ""
    check(all(d in args for d in ("Bash(git push:*)", "Bash(git commit:*)", "Bash(rm -rf:*)", "Bash(git reset --hard:*)")),
          "dispatch --auto without --write still denies push, commit, rm -rf, reset --hard")

    print("upgrade re-run")
    (flags / "welcome-profile-setup.flag").unlink()
    r = run(["bash", str(REPO / "bootstrap.sh"), "--path", str(WS), "--yes"], cwd=TMP)
    check(r.returncode == 0 and not (flags / "welcome-profile-setup.flag").exists(),
          "re-running bootstrap does not bring back a resolved welcome flag")

    print(f"\n{len(failures)} failure(s)")
    if "--keep" in sys.argv:
        print(f"kept: {TMP}")
    else:
        shutil.rmtree(TMP, ignore_errors=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
