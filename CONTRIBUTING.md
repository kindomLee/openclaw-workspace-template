# Contributing

Thanks for helping improve the template. Bug reports, fixes, docs corrections
and new patterns are all welcome.

## How this repo is laid out

This checkout is the template source, never a workspace. `bootstrap.sh` creates
a workspace in a separate directory, following the layout declared in
`templates/workspace.spec`. Bootstrap is skip-if-exists, so a change you make
here reaches existing workspaces only when their owners follow the upgrade
steps in `CHANGELOG.md` (see [guides/upgrading.md](guides/upgrading.md)).

| Path | What it holds |
|------|---------------|
| `templates/` | Files copied into a new workspace: `AGENTS.md`, `CLAUDE.md`, `SOUL.md`, `MEMORY.md`, `LEARNINGS.md`, … |
| `templates/.claude/` | Hooks, skills and settings shipped to workspaces. `settings.json` is generated from `settings.capabilities.toml` by `tools/build-settings.py` |
| `scripts/` | Memory search, archiving, checks and other helpers |
| `cron/` | launchd plists, the Linux installer, `runner.sh` and job prompts |
| `guides/` | Long-form docs linked from the README |
| `.codex/` | Interactive Codex CLI support |
| `tests/smoke_test.py` | End-to-end smoke test |
| `CLAUDE.md` (root) | Setup assistant for people who run `claude` in a fresh clone. It is not copied into workspaces |
| `.claude/skills/` (root) | Skills for working on the template itself |

A new top-level directory in a workspace needs a line in
`templates/workspace.spec`; otherwise bootstrap never creates it.

## Reporting a bug

Open an issue with:

- OS (macOS or Linux) and which agent runs the workspace: Claude Code, OpenClaw
  or Codex
- the command you ran and its full output
- the output of `bash scripts/health-check.sh` from your workspace, if the
  problem involves cron jobs, hooks or search

Remove tokens, chat IDs, hostnames and anything from your own memory files
before pasting.

## Making a change

1. Fork, then branch from `main`.
2. Set up the tools once:

   ```bash
   python3 -m pip install jieba rank_bm25 pre-commit
   pre-commit install            # gitleaks, whitespace, large-file checks
   brew install coreutils        # macOS only: bootstrap needs `timeout`
   ```

3. Make the change. If you change behaviour, update every doc that describes
   it: both `README.md` and `README.zh-TW.md`, the matching guide under
   `guides/`, and `cron/README.md` for cron jobs.
4. Run the smoke test:

   ```bash
   python3 tests/smoke_test.py          # exit 1 on any failure
   python3 tests/smoke_test.py --keep   # keep the temp workspace to inspect it
   ```

   It bootstraps a workspace into a temp directory and runs every job, hook and
   installer against recording shims for `claude`, `launchctl`, `crontab` and
   `osascript`. Nothing is installed on your machine and no model is called.
   When you add a script, hook or job, add a check for it here too.
5. Add an entry under `## [Unreleased]` in `CHANGELOG.md`, starting with
   **Added**, **Changed**, **Fixed** or **Removed**. If existing workspaces need
   manual steps, add an **Upgrading** note that lists the files to copy and
   the commands to re-run.
6. Open a pull request that says what changed and how you verified it. CI runs
   the smoke test on Ubuntu and macOS for every push and pull request.

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
`fix(cron): …`, `feat(search): …`, `docs(guides): …`.

Do not skip the git hooks (`--no-verify`, `git commit -n`). The workspace
template ships a hook that blocks this for agents too.

## Keep the template generic

Everything here is copied onto other people's machines. Before you push:

- no real names, hostnames, IPs, Telegram bot tokens or chat IDs, API keys, or
  absolute paths under a home directory; use placeholders such as those in
  `cron/config.env.example` and `templates/USER.md`
- no content from your own `memory/`, `notes/` or `LEARNINGS.md`
- if you work with Claude Code, the `migration-hardcode-sweep` skill in
  `.claude/skills/` scans a change for these

## License

By contributing, you agree that your contributions are licensed under the
[MIT License](LICENSE).
