# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [3.1.0] - 2026-12-15

### Added (2026-12-15 — contributing guide)

- **Added** `CONTRIBUTING.md`: repo layout, bug-report checklist, the smoke
  test and pre-commit setup, changelog and **Upgrading** note conventions, and
  the rule that nothing personal goes into the template.

### Changed (2026-11-24 — backports: hook crash, graphify collapse, corrections → mechanisms)

- **Fixed** `runtime-friction-monitor.py` raised `KeyError` on every
  `PostToolUse` once a session passed 400 distinct operations: it pruned
  one-off keys after counting the current call, which dropped that call's own
  key before the lookup. It now prunes before counting.
- **Added** `scripts/graphify-extract-gate.py`. Re-extracting a large file with
  one subagent collapses it (a 3,000-line `reflections.md` went 192 → 48
  nodes), and `/graphify --update` deletes the old nodes before merging. The
  gate compares old and new node counts per re-extracted file and exits 1 below
  70 %; both graphify flags now tell the agent to run it before the merge step.
  It does not run on its own: graphify's `/graphify` skill is a separate
  package, so nothing in this template hooks into its steps, and a written
  reminder alone has let a collapsed extraction through before. To make it
  stick, add the gate (and "slice files over ~800 lines at `## ` headings")
  to your installed graphify `SKILL.md` before its cache-save step.
- **Removed** `scripts/graphify-warm-cache.sh` and the monthly flag's hint to
  run it. graphify keys its extraction cache by prompt, so the cache the CLI
  fills is not the one the `/graphify` skill reads (every file missed in a
  291-file test): it spent a full extraction for nothing.
- **Added** an `enforce` field to `classify-corrections.py`: for each
  correction the LLM names the cheapest mechanism that would stop it next time
  (`structure` > `hook` > `test` > `lint` > `doc`) plus a short hint. The
  review flag asks for that mechanism before a written rule, and
  `templates/CLAUDE.md` says the second correction of a kind must become one.
- **Fixed** the `smart-wikilinks` Telegram step still used plain `-d text=`
  (missed by the 2026-11-10 sweep); it now uses `--data-urlencode`.
- **Added** `.claude/hooks/bash-guard.py`, a `PreToolUse` hook on Bash that
  blocks skipping git hooks: `--no-verify`, `git commit -n`,
  `-c core.hooksPath=…`, `git config core.hooksPath <value>`, and `HUSKY=0` /
  `SKIP=` in front of git (exit 2 with the reason). Heredoc bodies and quoted
  strings are not parsed, so a commit message that mentions `--no-verify`
  passes. It also applies to cron `claude -p` runs. `templates/AGENTS.md`
  names it under Safety. Existing workspaces: copy the hook and merge the
  `PreToolUse` block from `templates/.claude/settings.json`.
- **Added** four smoke-test checks (400+ op session, enforce field with a
  stubbed LLM, extract gate, bash-guard).

### Fixed (2026-11-10 — dispatch no longer stalls on refused calls)

- **Fixed** `dispatch.sh` ran read-only jobs in `default` mode and `--write`
  jobs in `acceptEdits`. Under `-p`, each call outside the allow list then
  waited about 115 seconds before being refused (observed on Claude Code
  2.1.322: one refusal took 119 s; with `dontAsk`, 4 s). Both now run with
  `--permission-mode dontAsk`; the allow and deny lists are unchanged.
  `guides/dispatch.md` said such calls were refused at once; corrected.
- **Added** the event stream: `dispatch.sh` runs with
  `--output-format stream-json --verbose`, writes `<log>.stream` (tail it to
  watch a long job) and builds the result JSON from the `result` event. If a
  session ever emits several `result` events, denials are merged and turns
  summed. Stdin is now `/dev/null`, which skips the 3-second stdin wait.
- **Added** `dispatch.sh --auto`: runs `--permission-mode auto` so the
  classifier can approve calls outside the allow list, which lets a job write
  the target's `.claude/` (e.g. `.claude/specs/`). The deny lists still apply,
  and `.claude/settings*.json` and `.claude/hooks/**` are denied on top, as
  are `git commit`, `git push`, `git reset --hard` and `rm -rf` even without
  `--write` (a read-only `--auto` job would otherwise leave them to the
  classifier). The
  classifier approves what the task text spells out, so irreversible steps
  belong on the deny list; see `guides/dispatch.md`.
- **Added** five smoke-test checks with a fake `claude` that prints a stream.

### Fixed (2026-11-10 — Telegram notifications in prompt jobs)

- **Fixed** the Telegram step in five prompt jobs (`memory-dream`,
  `memory-janitor`, `memory-reflect`, `self-improvement`, `monthly-review`)
  posted `text` with plain `-d`, which sends it unencoded: the message was cut
  at the first `&` and every `+` became a space. `monthly-review` also put
  `\n` inside the double quotes, which arrives as a literal backslash-n. They
  now build `$MESSAGE` with real newlines and send it with `--data-urlencode`.
- **Clarified** `templates/AGENTS.md` said "`trash` > `rm`" while the flag
  docs say to `rm` a resolved flag; the safety rule now names
  `.claude/flags/*.flag` as the exception.

### Fixed (2026-11-10 — found by running every job end to end)

- **Added** `tests/smoke_test.py` and a GitHub Actions workflow (Ubuntu + macOS)
  that bootstrap a fresh workspace into a path with a space, seed it, and run
  all 17 jobs, the 6 hooks and both installers with `claude` / `launchctl` /
  `crontab` / `osascript` shimmed. Against the previous `main` it reports 23
  failures; every fix below has a check there.
- **Fixed** `cron/runner.sh`'s documented "no timeout available" fallback died
  on `TIMEOUT_CMD[@]: unbound variable` under macOS `/bin/bash` 3.2 and exited
  0, so the prompt jobs silently never ran whenever the job's fixed PATH can't
  see `timeout` / `gtimeout` (bootstrap requires coreutils, but e.g. a MacPorts
  `/opt/local/bin` isn't on the plist PATH). It also passed `-d "$PROJECT_DIR"` to `claude`, which is
  `--debug <filter>`, not a directory; under Linux cron (cwd = `$HOME`) the
  prompt jobs ran in the home directory. The runner now `cd`s into the workspace.
- **Fixed** the 11 `bash -lc` plists left `__PROJECT_DIR__` unquoted, so every
  one of them failed when the workspace path contains a space;
  `install-linux.sh` quotes the runner and log paths too.
- **Fixed** `install-linux.sh` ignored unknown arguments, so
  `install-linux.sh --help` installed the crontab. It now prints usage, rejects
  unknown options, and no longer counts the `PATH=` line as a job.
- **Fixed** jobs started straight from their plist (broken-links, notes-todo,
  external-links, graphify, …) never read `cron/config.env`, so their Telegram /
  Slack alerts went nowhere. `scripts/lib/notify.sh` loads it.
- **Fixed** the daily rotation moves journals older than 5 days into
  `memory/archive-YYYY-MM/`, but several readers only looked in `memory/`:
  the curate-memory backlog dropped days that had been rotated away (and the
  skill then marked them curated), the monthly review saw ~5 of 30 days, and
  the janitor / self-improvement "last 7 days" missed two. The weekly reflect
  job read only today and yesterday. All now include the archive and pick
  journals by file-name date rather than mtime, which later edits refresh.
- **Fixed** the memory-dream prompt matched `2026-*.md` and would have found no
  journals from 2027-01-01.
- **Fixed** `MEMORY_COMPACT.md` is read at every wake-up but nothing created it:
  bootstrap generates it, and the janitor regenerates it with
  `scripts/compact-update.py` instead of hand-editing the generated file.
- **Fixed** re-running bootstrap to upgrade (as `guides/upgrading.md` says)
  re-created the welcome flag the user had already resolved, restarting the
  profile interview. It is now written only into a fresh workspace.
- **Fixed** without `LLM_API_KEY`, captured corrections queued forever while the
  weekly review reported "0". The digest now lists unclassified ones.
- **Fixed** `learnings-promotion-check.py` counted the next top-level field as
  evidence (3 lines read as 5) and labelled the distinct-date count `span`.
- **Fixed** the self-improvement prompt promoted everything to a non-existent
  "Agent Cases" section; it now follows the AGENTS.md routing (`## Learnings`,
  `## Agent Patterns`, `## Cases`).
- **Fixed** `memory-retire-candidates.sh` only counted five LEARNINGS types;
  graphify checks skipped forever after `uv tool install graphifyy` (they now
  read the interpreter from the `graphify` CLI); the `classify-corrections.py`
  line in `crontab.example` lacked `python3` (the file isn't executable);
  `config.env.example` shipped live placeholder Telegram values.
- **Fixed** `health-check.sh` counted only `runner.sh` crontab lines (6 of 17
  jobs) and any `org.mklee.*` agent on the Mac; it now counts the jobs that
  point at this workspace.
- **Docs**: `guides/upgrading.md` now points at these **Upgrading** notes and
  explains that removed/renamed files stay behind; the curate-memory skill's
  token caps match the budget hook; `flag-system.md` lists every flag that is
  actually written and the Claude Code install path; `cron/README.md` counts,
  both READMEs, `multi-instance.md`, `post-install-checklist.md`,
  `.codex/README.md` and `SETTINGS_GUIDE.md` corrected where they contradicted
  the code.
- **Changed** `BUDGET_TOKENS` 12000 → 16000 (9b5aca1, previously unlisted) so
  the total stays ≥ the sum of the per-file caps and per-file breaches fire first.
  **Upgrading**: these are all template-owned files (`cron/`, `scripts/`,
  `bootstrap.sh`); copy them over unless you customized them, then re-run the
  cron installer so the re-quoted plists are loaded.

### Fixed (2026-11-09 — LEARNINGS.md location and format)

- **Fixed** `LEARNINGS.md` shipped under `.learnings/` in a free-form layout,
  while every consumer (`learnings-promotion-check.py`, `learnings-archive.py`,
  `weekly-review-digest.py`, `skill_genesis_mine.py`, `memory-retire-candidates.sh`,
  the self-improvement prompt, the recall hook) reads `LEARNINGS.md` at the
  workspace root and parses `**claim**` / `**type**` / `**recurring_count**` /
  `**status**` / `**evidence**` fields. Learnings the agent wrote were never
  promoted, archived or reviewed. It now ships as `templates/LEARNINGS.md` with
  that field format in its header (the example heading keeps
  `TYPE-YYYYMMDD-NNN` so it isn't parsed as an entry; the old file's two
  examples were). `AGENTS.md`, `CLAUDE.md`, `MEMORY.md`, the curate-memory
  skill, `guides/self-improvement.md` and both READMEs point at the root file.
  `.learnings/` keeps `ERRORS.md` and `FEATURE_REQUESTS.md`, which no script
  parses. `health-check.sh` warns while `.learnings/LEARNINGS.md` still exists.
  **Upgrading**: copy `templates/LEARNINGS.md` to the workspace root, rewrite
  any real entries from `.learnings/LEARNINGS.md` into the new fields, then
  delete the old file. Bootstrap keeps your existing `AGENTS.md`, `CLAUDE.md`,
  `.claude/skills/curate-memory/SKILL.md` and `cron/prompts/self-improvement.md`,
  which still say `.learnings/LEARNINGS.md`; update those references too, or the
  agent recreates the old file.

### Changed (2026-11-09 — launchd label prefix; guided setup covers search deps and cron)

- **Changed** launchd labels `org.oracle.*` → `org.mklee.*` (plist filenames and
  `Label`), the Linux crontab marker `# >>> Oracle Cron BEGIN >>>` →
  `# >>> mklee cron BEGIN >>>`, and the macOS notification title.
  **Upgrading an existing workspace**: copy `cron/launchd/`, `cron/install-mac.sh`
  / `cron/install-linux.sh` and `scripts/health-check.sh` from the template,
  delete the old `cron/launchd/org.oracle.*.plist`, then re-run the installer.
  `install-mac.sh` now removes installed `org.oracle.*` / `org.mklee.*` agents
  whose plist points at this workspace's `cron/` but which it no longer ships.
  This replaces the hard-coded retired-jobs list, which matched by label alone
  and could remove another workspace's jobs. If an old `org.oracle.X.plist` still
  sits next to `org.mklee.X.plist`, only the new one is installed. Agents from
  `cron/optional/` (embed-server) are left running under their old label.
  `install-linux.sh` drops the old marker block only when it points at this
  workspace.
- **Added** `health-check.sh` checks `jieba` + `rank_bm25` in both the `python3`
  the hooks use and the one on the cron PATH. When they're missing it prints the
  install command, adding `--break-system-packages` for PEP 668 interpreters
  such as Homebrew Python. `bootstrap.sh` lists them as recommended.
- **Added** `memory-search-hybrid.py` writes `.claude/flags/search-deps-missing.flag`
  the first time it falls back to keyword mode, so a Python upgrade that
  strands the packages (Homebrew moving `python3` to a new minor version)
  surfaces at the next session instead of degrading recall silently.
- **Changed** welcome flag: after the profile files, steps 5–6 offer the search
  dependencies and the scheduled jobs (plus Telegram alerts). Bootstrap's "Next
  steps" leads with that guided setup and lists the manual commands below it.
- **Added** root `CLAUDE.md` for the template checkout: running `claude` → `hi`
  in a fresh clone asks where to create the workspace and runs bootstrap there.
- **Changed** `bootstrap.sh` run from inside the clone defaults to
  `~/my-workspace` instead of `.`, and warns when the target is the clone itself.
- **Docs** `guides/multi-instance.md`: `scripts/install-cron.sh --install`
  appends without a marker block (the guide said it used one).
- **Changed** `curate-memory` no longer starts `claude -p` every hour. The new
  `cron/bin/curate-memory.sh` (pure bash, still hourly :02) flags closed-day
  journals that haven't been curated (`curate-memory.flag`, with an identity so
  the same backlog isn't re-flagged or re-notified, auto-cleared when there's
  none), and the next session runs `/curate-memory` on them. The skill gained a
  step 5 wrap-up that advances `cron/state/curate-memory.json` before removing
  the flag. Upstream measured the old pattern at about $2 per empty run
  (cache write + start-up), roughly half of all cron spend. `cron/prompts/curate-memory.md`
  is removed. **Upgrading**: copy `cron/bin/curate-memory.sh`,
  `cron/launchd/org.mklee.curate-memory.plist` and
  `.claude/skills/curate-memory/SKILL.md` from the template, delete
  `cron/prompts/curate-memory.md`, re-run the installer. The first run starts
  from yesterday, so older journals aren't flagged.
- **Added** launchd plists for the Monday flag checks that only existed in
  `templates/crontab.example`: `broken-links-check` (11:30),
  `notes-todo-check` (11:32), `external-links-check` (11:34). In Claude Code
  mode their flags never fired before. `check-schedule-drift.py` is now
  warning-free.

### Fixed (2026-11-09 — first-run onboarding)

- **Fixed** a fresh workspace tripping `sessionstart-budget.flag` on its very
  first session: the shipped `AGENTS.md` / `CLAUDE.md` / `SOUL.md` were over
  `budget-flag-guard.py`'s caps. Caps now sit ~10% above the shipped files.
- **Fixed** the welcome flag always asking in 繁體中文: it now follows the
  user's language, and asks which language first when the opener is just "hi".
- **Docs** README Quick Start (both languages): bootstrap into a separate
  `--path` instead of the clone itself, and point to the guided `claude` →
  `hi` setup in step 5.
- **Fixed** `scripts/lib/cron-state.sh` committed without the exec bit, so
  bootstrapping into the clone left a tracked file modified.

### Added (2026-11-09 — upstream backport: cross-repo dispatch)

- **Added** `dispatch` skill (`templates/.claude/skills/dispatch/`) +
  `guides/dispatch.md` — the workspace hands a task to another repo with
  `claude -p` (cwd = target, so its own CLAUDE.md / skills / hooks apply) and
  verifies the result itself. `dispatch.sh --repo <dir>` is read-only by
  default; `--write` allows Edit/Write but keeps `git commit` / `push` (unless
  `--allow`ed), `reset --hard` and `rm -rf` denied; `--allow 'Edit(dir/**)'`
  scopes writes; `--src` adds a read-only dir; `--resume` continues the same
  session. Only the target's project settings load unless `--user-settings`.
  Warns on untrusted folders and on uncommitted changes in write mode; keeps
  every run's JSON log; exits 1 on failure.

### Added (2026-11-09 — upstream backport: optional dense search)

- **Added** `scripts/embed-server.py` + `scripts/requirements-dense.txt` +
  `cron/optional/org.oracle.embed-server.plist` — optional resident
  EmbeddingGemma 2 server (127.0.0.1:8766) with an optional
  `BAAI/bge-reranker-v2-m3` cross-encoder (`EMBED_RERANK=1`). The plist sits
  outside `cron/launchd/`, so `install-mac.sh` never installs it. See
  `guides/dense-search.md`.
- **Changed** `memory-search-hybrid.py` — when a server for *this* workspace
  answers, its ranking is fused in by weighted RRF (dense ×3, reorder only,
  scores keep their distribution) and the top 10 can be cross-encoder
  reranked (1:1 RRF). A dominant BM25 hit that dense misses is pinned to
  rank 0. New flags `--no-dense`, `--no-rerank`, `--budget`; `mode=` shows
  `bm25+dense[+rerank]`. The server reports its corpus `root` and the client
  ignores a server for another workspace, so several workspaces on one
  machine never mix corpora. No server → unchanged BM25 behaviour.
- **Changed** `memory-search-trigger.py` hook passes `--budget 5` (its
  subprocess timeout is 6 s) so a slow rerank degrades to the fused order
  instead of a hook timeout. **Upgrade the hook and `memory-search-hybrid.py`
  together** — the old script rejects `--budget`, and the hook then silently
  injects nothing.

### Added (2026-11-09 — upstream backport: review & graph jobs)

- **Added** `cron/bin/weekly-review.sh` + `scripts/weekly-review-digest.py`
  (launchd `weekly-review`, Sun 09:30) — classifies the correction queue,
  archives resolved LEARNINGS entries, and merges correction candidates,
  unreviewed `memory/reflections.md` sections and LEARNINGS promote/archive
  candidates into `cron/state/weekly-review-<YYYY-Www>.md` +
  `weekly-review.flag`. A reflection drops off the list once its heading
  carries `✅ 已覆審 YYYY-MM-DD`.
- **Added** `scripts/learnings-archive.py` — moves resolved / superseded /
  wontfix (or `--ids`, or `--ids stale`) LEARNINGS entries into
  `memory/archive/learnings-archive.md`; dry-run by default, `--restore`
  moves them back.
- **Added** `cron/bin/memory-retire-candidates.sh` (launchd, 1st 09:20) —
  zero-LLM monthly report on the Claude Code auto-memory dir: inventory,
  merge hints (token Jaccard), demote hints (overlap with CLAUDE.md / SOUL.md
  / AGENTS.md / USER.md), dead evidence paths, LEARNINGS growth. Writes
  `retire-review.flag` once per month; never edits memory.
- **Added** optional graphify maintenance — `scripts/cron-graphify-check.sh`
  (weekly change flag, auto-clears; monthly refresh flag),
  `scripts/cron-graphify-version-check.sh` (flags a newer `graphifyy`,
  self-clears), `scripts/graphify-warm-cache.sh` (pre-fills the extraction
  cache through `claude -p`). All three are silent no-ops until graphify is
  installed.

### Added / Fixed (2026-10-29 — upstream backport)

- **Changed** `memory-search-hybrid.py` — entry-level journal index: a daily
  journal mixes several `[hall_*]` entries, so an entry-level BM25 now picks
  *which entry* of each file matched. That entry decides the snippet / `hit_line`
  and the age weighting; ranking itself stays file-level (scoring entries as
  documents lets short entries dominate through length normalization).
  Code fences are not split points.
- **Changed** `memory-search-hybrid.py` — durable halls: when the matched entry is
  `discoveries` / `advice` / `preferences` (needs >= 2 distinct query terms),
  past the `--days` window it gets x0.7 instead of x0.3. Events/facts still decay.
- **Fixed** `memory-search-hybrid.py` — only files with an event date (a
  `YYYY-MM-DD` filename or an `archive-YYYY-MM/` parent) get the recency boost.
  Digests such as `reflections.md` / `dreams.md` fall back to mtime, which cron
  rewrites often, so they always looked "recent".
- **Added** `memory-search-hybrid.py` — jieba token cache keyed on content md5 plus
  a tokenizer-rule fingerprint (`~/.cache/memory-search/`, override with
  `MEMORY_CACHE_DIR`). Only changed files are re-tokenized; a tokenizer change
  invalidates everything.
- **Fixed** graph label matching (hybrid `--graph-expand` and
  `memory-search-trigger.py`): ASCII labels need a word boundary (`home` no longer
  matches `homekit`); CJK stays substring.
- **Fixed** `memory-search-trigger.py`: a search timeout no longer poses as "no
  results"; it injects an explicit warning with the manual command, so the model
  doesn't conclude memory has nothing.
- **Fixed** `correction-capture.py`: harness-injected prompts (subagent
  notifications, slash-command echoes, context-continuation summaries) are skipped.
- **Added** `plan-resume-check.sh`: optional `expires:` field; plans past it, or
  idle for 14 days without one, are marked EXPIRED / STALE with an
  "extend or close out" prompt. Tracked, unmodified plans use the last commit time
  (checkout resets mtime). Also fixed the literal `\n\n` in the injected message.
- **Added** `scripts/check-external-links.py` (flag `broken-external-links`):
  only 404/410 count as broken; timeouts/403/429/5xx are "unverified"; skips when
  more than half the URLs are unreachable. Extra skip hosts via
  `EXTERNAL_LINKS_SKIP_HOSTS`. Wired in `crontab.example`.
- **Fixed** `smart-wikilinks-bare.sh`: an existing Related section at any heading
  level (or `相關…`) is recognized.

Not ported: the dense-embedding / cross-encoder rerank path (needs local model
servers), the `claude -p` backend switch for the evolve/classify scripts (the
template keeps the `LLM_API_URL` convention), and the weekly-review digest /
LEARNINGS archive / journal-supersede pipelines, which have no consumer here yet.

### Added / Fixed (2026-10-02 — upstream backport)

- **Added** `memory-search-hybrid.py --graph-expand` (+ `--graph-weight`, default 8):
  when the query hits a graphify god-node (degree >= 4), its 1-hop neighbor labels
  are appended to the BM25 query to cover "same thing, different name" misses.
  No-op when `graphify-out/graph.json` is absent. `memory-search-trigger.py` now
  passes it by default; `memory-recall-bench.py --search-args` lets you A/B it.
- **Fixed** `memory-archive.py --mode archive-timeline`: already-archived
  `### YYYY-MM _[archived …]_` tombstones are skipped instead of being re-archived
  every month (which overwrote the line count and appended empty shells).
- **Fixed** `runtime-friction-monitor.py`: long tool inputs sharing a 200-char
  prefix no longer collapse into one signature (false `tool_loop`); keys keep the
  readable head plus a short sha1 of the full input.

### Added (2026-07-09 — generalizable asset backfill)

- **Fixed**: `workspace.spec` now `copy_tree guides guides` — root `guides/*.md` (referenced throughout AGENTS.md/CLAUDE.md) previously never shipped to bootstrapped workspaces; plan-file-policy.md and all sibling guides now ship.

Three net-new generalizable assets ported from the upstream Oracle Memory
workspace. All personal data was stripped; the recall-bench golden set ships
only as a synthetic schema example (users supply their own).

- **`scripts/memory-recall-bench.py`** + **`scripts/recall-bench-golden-example.jsonl`**:
  objective retrieval benchmark that runs a golden set through
  `memory-search-hybrid.py` and reports MRR / recall@k / mean-rank / misses
  (read-only). The golden set is your data, not shipped — the example file
  documents the `{id, query, answers[]}` schema inline with synthetic rows to
  copy and replace. Point `--golden` at your own copy.
- **`guides/plan-file-policy.md`** + **`templates/.claude/hooks/plan-resume-check.sh`**:
  a hard-trigger policy for when to create a `.claude/plans/<date>-<slug>.md`
  plan file (turns "should I plan?" from a judgment call into a pattern match),
  plus a SessionStart hook that detects unfinished plan files (top-level
  unchecked stages) and injects a resume/archive reminder. Wired into
  `templates/.claude/settings.json` SessionStart; jq-optional (python3 fallback).
- **`scripts/skill_fail_capture.py`**: the failure-triggered entry point the RSI
  chain was missing. Deterministic, zero-LLM, sha256-deduped; appends a real
  skill failure to a per-skill regression corpus
  (`.claude/skills/<skill>/regression/eval_cases.json`, schema-compatible with
  `evolve_skill.py --eval-cases --reuse-cases`) so evolution pins to observed
  failures instead of drifting synthetic evals.

### Added (2026-07-07 — machine migration guide)

- **`guides/machine-migration.md`**: migrating a live workspace to a new
  machine, distilled from a real cutover where eight missing dependencies
  surfaced over five days. Covers the four blind-spot layers (packages/
  binaries incl. the PATH-ghost trap; secrets & plugin-state hand-carry;
  machine behavior settings; verification), the three silent-failure
  structures (`set -e` + `2>/dev/null` + command substitution, alerting
  wired after the failure point, sleep-killed long calls), fail-informative
  error capture, a verify-behavior acceptance checklist, and a tmux probe
  recipe for debugging headless TUI daemons. Linked from the README guides
  list.

### Added (2026-07-09 — adversarial-review + subagent protocol + anti-drift tables)

Three agent-behaviour patterns distilled from the upstream Oracle Memory
workspace (learning from TencentDB-Agent-Memory + obra/superpowers), folded
into existing `templates/AGENTS.md` sections rather than added as parallel ones:

- **Sub-agent report protocol (4 states)** + **model tiering** — under `## Sub-agent Delegation`.
- **Core-logic changes -> adversarial review** — scoring/ranking/dedup/threshold changes get a separate refuting reviewer + the repo's existing benchmark before merge.
- **Rationalization red-flag tables** — pair every hard rule with an enumerated "you'll think / why it's invalid" table; under Reply Principles.

### Added (2026-06-24 — runtime feedback hooks)

Three project-level hooks that turn passive runtime signals into reviewable
flags, following the existing **hard trigger, soft action** pattern (cheap/zero
detection → `.claude/flags/*.flag` → you review → `rm`). Ported from the
upstream Oracle Memory workspace after a design review; nothing auto-applies to
memory and nothing aborts a turn.

- **`budget-flag-guard.py`** (SessionStart): measures the spec files
  (SOUL/AGENTS/USER/MEMORY/CLAUDE) and writes `sessionstart-budget.flag` when a
  file exceeds its role cap; auto-removes the flag once back under cap.
  Self-contained caps — tune `PER_FILE_CAPS` for your workspace.
- **`runtime-friction-monitor.py`** (PostToolUse): observe-only, pure-count
  signals — `tool_loop` / `file_thrash` / `tool_volume` / `bash_errors` — written
  to `runtime-friction.flag`. No token-window introspection, no LLM, never aborts.
- **`correction-capture.py`** (UserPromptSubmit) + **`scripts/classify-corrections.py`**:
  a bilingual (EN/CJK) regex gate queues messages that look like corrections to
  `cron/state/pending-corrections.jsonl` with zero latency; the out-of-band
  classifier (opt-in LLM, skips cleanly if `MINIMAX_API_KEY` is unset) promotes
  only high-confidence corrections into `cron/state/observations.jsonl` for review.
- Registered all three in `templates/.claude/settings.json`
  (UserPromptSubmit / PostToolUse / SessionStart).

### Removed (2026-06-12 review sweep)

- **`memory-expire` cron job**（plist + prompt）：每日 memory-archive rotate（5 天窗）
  使其每月 60 天掃描永遠零命中，卻仍每月燒一次 LLM session。Journal 歸檔由 rotate
  承擔；notes 歸檔建議與超舊 archive 清理候選併入 `monthly-review`（只列清單、不再讓
  無人值守 LLM 做不可逆刪除）。OpenClaw 版 `scripts/memory-expire.sh` 標 deprecated
  並退出 `crontab.example`。
- **`weekly-memory-hygiene` cron job**（plist + prompt）：職責為 memory-janitor /
  smart-wikilinks / 週一 broken-links flag check 的全集複製，且造成週一 21:00–21:07
  三個 job 併發寫 `memory/`。

### Fixed (2026-06-12 review sweep)

- **Linux cron 全滅修復**：`install-linux.sh` 產生的 crontab 先前完全遺失 PATH
  （Vixie cron 預設 `/usr/bin:/bin` 找不到 `claude` → 全部 job exit 127）。現在
  輸出完整展開的 PATH 行 + 安裝時偵測 `claude` 實際位置；`install-mac.sh` 同步
  處理 nvm/volta/asdf 安裝情境；另補 Day+Weekday 同設警告與 per-job log 重導。
- **macOS dream job 修復**：`scripts/memory-dream.sh` 的 `shuf`（GNU-only）改
  `sort -R`；`memory-reflect.sh` / `memory-expire.sh` 的 GNU-only grep 寫法改可攜。
- **`runner.sh` 可靠性三件套**：mkdir-based per-job lock（stock macOS 無 flock）、
  接上 `scripts/lib/cron-state.sh` missed-run 偵測（先前 0 採用）、失敗通知統一走
  `scripts/lib/notify.sh`（先前 Linux 上一般失敗完全靜默）；持久 append-only log
  改 size-truncate（`-mtime +30` 永遠清不到它們）。
- **文件統一 notes PARA 命名**：舊 `notes/areas/`、`notes/resources/` 寫法會讓
  hourly curate job 寫入的內容脫離自動化檢索循環；README「Cron never wakes the
  LLM directly」措辭與 `claude -p` 主路徑矛盾已修正；`.codex/README.md` 不存在的
  `--format context` flag 改為實際用法；Claude Code docs URL 更新為
  code.claude.com/docs；`workspace.spec` 補 `copy_tree .codex`（bootstrap 的 Codex
  next-steps 指向該檔但先前不會複製）。
- **`check-schedule-drift.py`**：direct-shell plist 改由檔名導出 job 名（先前兩個
  memory-archive plist 落在檢查盲區）；排程表收斂為 HEARTBEAT 單一 source。

### Changed (2026-06-12 review sweep)

- **LLM backend 共用化（第一步）**：skill-evolve / skill-genesis 腳本群改讀
  `LLM_API_URL` / `LLM_MODEL` / `LLM_API_KEY`（`MINIMAX_API_KEY` 保留為 legacy
  fallback）；清除 miniforge3 個人路徑、維護者個人額度註解與本名等模板污染。

### Changed

- **`scripts/memory-search-hybrid.py`**：升級成 BM25 + jieba 中文分詞為主排序，保留
  `temporal × hall` 為乘數。新增 `--no-bm25` 強制 legacy 模式；`jieba` / `rank_bm25`
  未安裝時自動降級成 keyword-overlap（既有行為）→ 無依賴的環境零破壞。靈感來自 Rein
  (lyr1cs/rein) 的 Tantivy BM25 + jieba 三通道檢索。本機驗證：中文同義詞召回打通
  （「萃取不均」匹中「通道效應」「channeling」），meta noise files (timeline /
  reflections / dreams) 從 top 5 擠掉，實際相關 notes 排上來。Bench 2.2s（hook 6s
  subprocess 預算內）。輸出 schema 加 `mode` / `bm25_raw` 欄位，向下相容（既有
  `score` / `kw_overlap` 仍存在）。
- **`templates/.claude/hooks/memory-search-trigger.py`**：升級成 LMM-style proactive
  recall（靈感：Engramme/Memorious 2026 哈佛 spinout 的 Large Memory Model 三特性）。
  三層注入：(1) keyword hard-trigger（保留原行為）(2) **always-on fallback**：沒命中
  關鍵字但 prompt 實質（≥ `MIN_PROMPT_CHARS`、非 slash command、非 `TRIVIAL_REPLIES`）
  → 跑嚴格 search（`days=30 / top=3 / min_score=0.7`），無高分靜默退出 (3) **Graph
  1-hop traversal**：載入 `graphify-out/graph.json`，對 `degree ≥ MIN_NODE_DEGREE` 的
  god-node 建 label index — 同時索引完整 label / norm_label + 拆字後 distinctive
  token（過 `TOKEN_STOPWORDS`），命中即列 1-hop neighbors 標 `[relation w=…] source_file`；
  graph 檔不存在則 graceful no-op。新增 `is_substantive_prompt` / `load_graph` /
  `detect_graph_nodes` / `graph_traversal_section` / `log_access` 五個 helper，全部
  pure-function 段過 `--self-test`。`MIN_PROMPT_CHARS` 設 8 以容納 dense CJK。
- **`templates/.claude/hooks/memory-search-trigger.py`**：`format_context()` 加
  `⚠️ MEMORY_RECALL — non-authoritative` banner，每筆 search 結果尾巴附
  `verify: Read <path>` hint，避免 agent 把 snippet 當事實。對齊許多 SOUL.md 採用的
  Source-First decision prior。靈感來自 OpenClaw 2026.4.14 active-memory hidden
  untrusted prompt-prefix pattern。
- **`templates/.claude/skills/curate-memory/SKILL.md`**：在「Workflow §3 → Key
  Principles」後加新段 `LEARNINGS Dedup Pass (mandatory before writing to
  LEARNINGS.md)`：3 步驟（hybrid search 限 LEARNINGS / promotion-check `--cluster` /
  Jaccard ≥ 0.3 視為同 family）+ 三選一決策表（+1 evidence / 加進 family / 新建）。
  動機：避免同 meta-pattern 碎成多 rc=1 entries 跨不過 promotion gate。

### Added

- **Skill 自我改進雙軸（`scripts/evolve_skill.py` / `scripts/skill_evolve_apply.py` /
  `scripts/skill_genesis_mine.py` + `cron/bin/skill-evolve-mm.sh` /
  `cron/bin/skill-genesis-mm.sh`）**：靈感來自 Anthropic「When AI builds itself」(2026-06)
  的 RSI 方法論。兩軸互補——**evolve**（精煉既有 skill：MiniMax-M3 產 evolved 候選 + eval，
  經 keep/revert 閘決定是否套回）+ **genesis**（從 `LEARNINGS.md` 的 `manual_repeat` /
  `best_practice` 萃取「新 skill 候選」，草擬 skeleton 等人覆審，無 `LEARNINGS.md` 則
  graceful no-op）。安全設計：keep/revert 三層閘 = deterministic content-loss guard（防刪 +
  防新增危險指令，硬擋）+ delta 門檻（須在 judge 噪音 ±12 之上）+ M3 信度；genesis 用強制
  三分類 SKILL/PRINCIPLE/ONE_OFF + 三問擋掉「原則型」誤判（無約束 LLM judge 傾向一律放行）。
  **絕不自動建/改檔**：M3 信度不足或候選不確定 → 寫 `.claude/flags/` flag 等互動式覆審。
  全程走 MiniMax-M3，零 `claude -p`。需 `cron/config.env` 設 `MINIMAX_API_KEY`。
- **`.claude/skills/migration-hardcode-sweep/SKILL.md`**：外流前清毒 skill——把腳本/config
  推上遠端/template/跨主機前，grep 硬編碼絕對路徑 + 個人 ID/token + 明文 secret → 命中即
  fail → env 化 → 重掃歸零。由 `skill_genesis_mine.py` 從一條重複手動操作紀錄自動萃取、
  人工覆審後 scaffold（dogfood）。`PERSONAL_PATTERNS` 留給使用者填自己環境的真實值。
- **`scripts/learnings-promotion-check.py`**：分析 `LEARNINGS.md` 條目的 confidence
  + promotion_score、列出可 promote 到 `MEMORY.md` 的候選；提供 `--cluster
  --cluster-threshold N` 模式偵測同主題分散的 family（greedy union-find on keyword
  Jaccard）。動機是避免「同 pattern 重複發生時開新 entry 而非 +1 既有」造成 promotion
  gate 永遠跨不過。靈感來自 OpenClaw 2026.4.12 dreaming light-sleep confidence + promotion
  threshold。LEARNINGS schema 沒這個檔的話顯式報錯，當作 opt-in 工具。
- **`scripts/lib/cron-state.sh`**：bash helper 提供 `cron_state_record` /
  `cron_state_disable_oneshot` / `cron_state_check_oneshot_blocked` /
  `cron_state_summary` 四個 function，記錄 cron job 執行紀錄、偵測 missed run（針對
  Mac launchd 深度睡眠不觸發的盲點，亦適用 Linux cron 重啟漏跑）。State 寫到
  `<project>/.claude/state/cron/<job>.json` + `<job>.runs.jsonl`，超過
  expected_interval × multiplier 視為 missed → 寫 interrupted log + 可選 TG 告警。
  靈感來自 OpenClaw 2026.4.25 cron interrupted-job pattern。
- **`scripts/log-janitor.py`**：規則式壓縮老 cron log，保 ERROR/WARN/ALERT/Traceback
  /timeout 等行 + 邊界前後 N 行（時間錨）+ 統計 buckets，丟其他 INFO 細節，寫
  `<orig_dir>/archive/YYYY-MM/<name>.summary.md`、原檔刪。預設 `--age-days 90` 極保守，
  `--edge-lines 10` 保 forensic 時間錨。靈感來自 OpenClaw 2026.4.22 Tokenjuice。
- **`scripts/memory-archive.py`** + **`scripts/cron-memory-archive.sh`**：Mac/Linux
  通用的 Python janitor，取代 OpenClaw 專屬的 `memory-tools janitor` rust binary。
  兩個 mode：(1) `rotate-journal` 搬超齡 `memory/YYYY-MM-DD*.md` 進
  `archive-YYYY-MM/` (2) `archive-timeline` 把 MEMORY.md 中早於本月的
  `### YYYY-MM` section 整段搬到 `memory/timeline-archive.md`（自動 catch up，不只
  上個月）。Use-aware pinning：`--respect-access-log <jsonl>` 讀 hook 寫的
  `~/.claude/state/mem-access.jsonl`，過去 30 天命中 ≥ 3 次的 file 自動 pin 不歸檔
  （Engramme/LMM 啟發的 use-dependent consolidation）。`--dry-run` / `--rotate-days`
  / `--access-window-days` / `--access-threshold` 都可調。系統檔
  （`reflections.md` / `dreams.md` / `monthly-*.md` / `MEMORY*.md` /
  `timeline-archive.md`）永不被 rotate。
- **`cron/launchd/org.oracle.memory-archive-rotate.plist`** + **`org.oracle.memory-archive-timeline.plist`**：
  上述兩個 mode 的 launchd 排程（rotate 每日 09:05 / timeline 每月 1 日 09:10），
  pure shell 不走 `cron/runner.sh`（不需要 LLM）。`cron/install-mac.sh` 自動發現
  載入；`cron/install-linux.sh` 也升級成同時支援 runner.sh-style 和 direct-shell
  plist 兩種 ProgramArguments（`/bin/bash -lc "<cmd>"`），含 `__PROJECT_DIR__` /
  `__HOME__` placeholder 解析。`templates/crontab.example` 同步加 OpenClaw-mode 兩
  行對應 cron 條目。

### Changed

- **`scripts/memory-search-hybrid.py`**：新增 `--preview-chars N` flag（預設 200，cap
  每筆 snippet）+ output 加 `snippet_truncated` / `hit_line` / `more_lines` /
  `full_lines` continuation metadata。非 JSON 模式對截斷或 hit 後 >5 行的結果額外
  印 `… (line N of M; K lines after hit); full: Read <path>` 提示 caller 怎麼接續看
  完整內容。靈感來自 OpenClaw 2026.4.15 bounded excerpts pattern。Hybrid 結構不變，
  Backward-compatible（沒指定 `--preview-chars` 行為跟舊版同）。

## [3.0.0] - 2026-04-16

Major release: **Claude Code-first pivot**, declarative workspace spec,
capability-grouped permissions, and guided first-run onboarding.

Themes: the template shifts from "OpenClaw-only" to "Claude Code default,
OpenClaw optional", bootstrap moves from imperative bash to a declarative
spec, and the first-run experience goes from "read the README and edit
files yourself" to "type `hi` and the agent walks you through it".

### Added

- **First-run profile setup flag** (`welcome-profile-setup.flag`):
  `bootstrap.sh` writes a flag that the SessionStart hook surfaces on
  the first `claude` session. Claude uses `AskUserQuestion` to walk the
  user through personalizing `USER.md` / `IDENTITY.md` / `SOUL.md` /
  `TOOLS.md` one field at a time, in 繁體中文 by default. Skippable
  fields become `<!-- TODO: fill in -->` markers. (#6)
- **Declarative workspace spec** (`templates/workspace.spec`): 44-line
  DSL file (`dir`, `copy_tree` verbs) that replaces the imperative
  `mkdir`/`copy_tree` block in `bootstrap.sh`. Single source of truth
  for the workspace shape, diffable, parseable by pure bash. Unknown
  verbs fail loudly with `workspace.spec:<line>:` error messages. (#7)
- **Capability-grouped permissions** (`settings.capabilities.toml` +
  `tools/build-settings.py`): `settings.json`'s flat allow list is now
  generated from a TOML spec grouped into 6 capability buckets
  (`run_scripts`, `inspect_git`, `inspect_shell`, `read_files`,
  `write_memory`, `write_notes`). Build script uses stdlib `tomllib`,
  preserves hooks verbatim, idempotent. Permission set unchanged
  (25 entries). (#7)
- **`templates/.claude/SETTINGS_GUIDE.md`**: documents capability
  buckets, add/remove workflow, and why we generate instead of hand-edit.
- **Claude Code-first README** + **繁體中文 README** (`README.zh-TW.md`):
  rewrote Quick Start to default to `claude` CLI, with OpenClaw as an
  alternative. Added Features at a Glance table.
- **`templates/CLAUDE.md`**: new priming file with wake-up protocol,
  core truths (condensed from SOUL.md), hall classification cheat sheet,
  correction routing matrix, pending flags priority instruction, and
  reply principles. This is the first file Claude reads on session start.
- **Dual-mode guides** (`guides/multi-instance.md`, `guides/post-install-checklist.md`,
  `guides/routine-checks.md`): rewrites covering both Claude Code and
  OpenClaw usage.

### Changed

- **`bootstrap.sh`**: refactored to read `workspace.spec` via
  `process_workspace_spec()`. CLI parsing, DRY_RUN, confirmation,
  welcome flag, permissions, and next-steps banner stay in bash. "Next
  steps" now says "type `hi`" instead of "edit files manually". (#6, #7, #8)
- **`templates/.claude/settings.json`**: now a generated artifact from
  `settings.capabilities.toml`. Same 25 permission entries, reordered
  by capability group. Hooks preserved verbatim.
- **`templates/CLAUDE.md` § Pending flags**: rewritten from passive
  "need triage" to **"PRIORITY — act before anything else"**, ensuring
  flags (especially the welcome flag) are addressed immediately on the
  user's first message. (#8)
- **Scripts**: removed hardcoded paths, unified naming, dual-mode health
  check (`scripts/health-check.sh`).
- **Cron system**: job timeout, 9-job schedule, per-job `allowed_tools`,
  macOS + Linux installer hardening.
- **`.claude/hooks`**: hardened and promoted to workspace-local.

### Backported (from cc-memory-project production)

- **`cron/runner.sh`**: active vs wall elapsed metric (avoids false-hang
  reports from host sleep), network readiness gate raised to 120s with
  soft skip, prompt delivery via stdin, error-handling fix.
- **`memory-search-trigger.py`**: upgraded from reminder-only to
  auto-search + rerank with 3 layers (query classification, domain
  routing, category dedup) + 60s TTL cache.
- **`skills/memory/` → `skills/curate-memory/`**: renamed to avoid
  global-skill name collision with `save-memory`.

### Technical details (cron runner + memory-search hook)

- **`cron/bin/mono_seconds.py`**: prints `CLOCK_UPTIME_RAW` seconds via
  `ctypes`. On macOS this clock does NOT advance while the host is
  asleep (the opposite of Darwin's `CLOCK_MONOTONIC`, which does). Linux
  falls back to `CLOCK_MONOTONIC`. The runner uses this to measure
  actual execution time rather than wall-clock time that gets inflated
  by host sleep.
- **Per-job `allowed_tools` parsing in `cron/runner.sh`**: prompt files
  may declare their tool scope in a first-line HTML comment
  (`<!-- allowed_tools: Bash,Read -->`). Jobs without a declaration fall
  back to the safe default. Shrinks the blast radius of a misbehaving
  prompt without adding config surface. Inspired by OpenClaw's per-job
  tool allowlists.

### Changed

- **`cron/runner.sh` elapsed metric**: was reporting `date +%s` delta as
  `elapsed`, which on a laptop that slept mid-job inflated the number
  by the sleep duration. Jobs that ran in 40 seconds were logged as
  taking 39 hours because they happened to flush their "finished" line
  after a weekend of host sleep. The runner now prints `active: Xs`
  from `mono_seconds.py` by default, and only shows `(active: Xs, wall:
  Ys (host sleep included))` when wall noticeably exceeds active.
  No more false-positive hang investigations.
- **`cron/runner.sh` network readiness gate**: raised the timeout from
  60s to 120s, and changed the timeout behavior from `exit 1 + Basso
  failure sound` to a soft **skip** (`exit 0`) logged as
  `Skipped: network not ready after 120s (offline/sleeping)`. A laptop
  being offline or waking from sleep is expected operating state, not
  an incident, and a weekly `memory-sync` run shouldn't light up 24
  false-alarm notifications over a single weekend.
- **`cron/runner.sh` prompt delivery**: the prompt is now piped into
  `claude -p` via `<<<"$PROMPT"` instead of passed as a positional
  argument. On Linux, `claude-cli` 2.1.85+ treats `-p` as a pure
  `--print` flag and silently ignores positional prompt args, so the
  previous form sent an empty prompt and the job died with
  `no stdin data received`. Stdin works on both macOS and Linux.
- **`cron/runner.sh` error handling**: the `claude -p` call is now
  wrapped in an `if/else` so a non-zero exit is captured into
  `EXIT_CODE` before the "finished" log line runs. Previously `set -e`
  killed the script on a failed claude invocation before the elapsed
  log line could be written.
- **`templates/.claude/hooks/memory-search-trigger.py`** — upgraded from a
  reminder-only hook (89 lines) to an auto-search hook (~520 lines). The
  hook still detects the same set of hard-trigger keywords, but now also
  shells out to `scripts/memory-search-hybrid.py` itself and injects the
  top-N reranked results directly into `additionalContext`. Claude opens
  the next turn with the search output in front of it instead of having
  to remember to run the script.

  Three reranking layers on top of the raw hybrid score:
    1. **Query classification** — temporal hints in the prompt
       (`HISTORICAL_HINTS` / `RECENT_HINTS`, English + Chinese) pick a
       different `MODE_PARAMS` row (historical = 365d/top 8, recent =
       7d/top 5, default = 90d/top 5).
    2. **Domain routing** — `DOMAIN_MAP` maps each fired keyword to one
       or more expected file-path prefixes. Results matching a prefix get
       a small score bonus, results missing all of them get a small
       penalty. Empty by default — the hook still injects results, just
       without the path-aware scoring.
    3. **Category dedup** — `category_of()` classifies each result file
       into a coarse bucket (memory-index, memory-system, journal,
       journal-archive, or top-level dir) and keeps only the highest-
       scoring entry per bucket. Stops one chatty file (e.g. a long
       `reflections.md`) from crowding out other hits.

  60-second TTL cache (`/tmp/mem-search-<hash>.json`) so repeated prompts
  don't re-spawn the search subprocess. Self-test built into the file —
  run `python3 templates/.claude/hooks/memory-search-trigger.py --self-test`
  to validate the framework's pure functions without making a real
  search call.

  All customization points (KEYWORDS, WORD_BOUNDARY_KEYWORDS,
  HISTORICAL_HINTS, RECENT_HINTS, DOMAIN_MAP, MODE_PARAMS, scoring
  knobs) live under a clearly-marked `# CUSTOMIZE THIS SECTION FOR YOUR
  WORKSPACE` block at the top. The framework code below is generic and
  doesn't need editing for typical workspaces. KEYWORDS ships with
  bilingual (English + Chinese) example phrases, DOMAIN_MAP ships
  empty.

### Renamed

- **`skills/memory/` → `skills/curate-memory/`**: the skill's
  frontmatter `name:` collided with the global `save-memory` skill
  that ships with Claude Code. When both are present in a session,
  the global one shadows the workspace one and the workspace curator
  stops getting invoked. The rename frees the `name:` slot. The new
  description makes the distinction explicit: `save-memory` is a
  fast single-line append, `curate-memory` is the full classify-and-
  merge workflow. Existing workspaces that already copied the skill
  keep their local copy — bootstrap's skip-if-exists behavior means
  no in-place migration is needed.

### Docs

- **`cron/README.md`**: new "Runtime Details" section documenting the
  `active` vs `wall` elapsed metric, the network readiness gate, the
  stdin prompt delivery, and the per-job `allowed_tools` parser.
  Directory tree updated to show `cron/bin/mono_seconds.py`.

## [2.4.0] - 2026-04-10

Backported from 2+ weeks of production use on a Claude Code workspace
(`cc-memory-project`). The theme is **determinism around the LLM**: push
as much detection and scoring as possible into deterministic scripts, and
only wake the LLM when something actually needs judgment.

### Added

- **Hybrid memory search** (`scripts/memory-search-hybrid.py`): scores
  `memory/` and `notes/` files by keyword overlap × temporal recency ×
  hall-type boost. Designed to replace plain grep as the default memory
  lookup. Portable — derives the workspace root from its own location.
- **Hall tagger** (`scripts/hall-tagger.sh`): backfills `[hall_facts]` /
  `[hall_events]` / `[hall_discoveries]` / `[hall_preferences]` /
  `[hall_advice]` prefixes on journal bullets, driven by keyword rules.
  Idempotent, safe to run repeatedly. Inspired by MemPalace's hall
  taxonomy. Hybrid search uses the prefixes as a scoring signal.
- **Compact memory updater** (`scripts/compact-update.py`): generates
  `MEMORY_COMPACT.md` from a `<!-- compact:start --> ... <!-- compact:end -->`
  block inside `MEMORY.md`. Optionally mirrors the block into `CLAUDE.md`
  if the same markers are present. No hard-coded section names — each
  workspace decides its own compact format.
- **Flag system** (`guides/flag-system.md`) — the **cron → flag →
  SessionStart hook** pattern:
  - `scripts/lib/workspace.sh`, `scripts/lib/notify.sh`, `scripts/lib/flag.sh`
    — three tiny helper libs shared by every cron script. `notify.sh`
    supports telegram / slack / stdout / none out of the box.
  - `scripts/cron-broken-links-check.sh` — scan `notes/` for unresolved
    `[[wikilinks]]`, write a flag when count exceeds
    `BROKEN_LINKS_THRESHOLD`.
  - `scripts/cron-notes-todo-check.sh` — count unresolved TODOs in
    active notes (configurable via `NOTES_TODO_GLOBS`), flag when over
    `NOTES_TODO_THRESHOLD`.
  - `templates/.claude/hooks/session-start-flags.sh` — reads every
    `.claude/flags/*.flag` and injects them as SessionStart
    `additionalContext`. No code changes needed to add new flag types.
  - `templates/.claude/hooks/memory-search-trigger.py` — UserPromptSubmit
    hook that forces a memory search when hard-trigger keywords hit
    (tracked proper nouns, cross-host intents, temporal references,
    credential questions). Keyword lists are documented and editable.
  - `templates/.claude/settings.json` — wires both hooks into the
    permission model.
  - `templates/.claude/flags/README.md` — file-format and
    add-a-new-flag-type documentation.
  - `templates/crontab.example` — environment-variable driven schedule,
    no hard-coded paths.
  - `scripts/install-cron.sh` — prints the crontab snippet with the
    detected `OPENCLAW_WORKSPACE` substituted in. Confirms before
    writing anything with `--install`.
- **Broken wikilink detector** (`scripts/check-broken-wikilinks.py`):
  standalone pure-regex scanner for manual triage. Works on a single
  file or the whole `notes/` tree, supports `--json` for tool chaining.
- **Smart-wikilinks guide** (`guides/smart-wikilinks.md`): recipe for
  optional embedding-based "related notes" suggestions. Documents the
  shape of an implementation without shipping one — embedding providers
  and auth differ too much across workspaces to ship a useful default.

### Changed

- `templates/AGENTS.md`: added **Hall Classification**, **Hybrid search**,
  **Memory-search hard triggers**, and **Pending Flags** sections. The
  hard-trigger list is the behavior change that matters most — it takes
  "should I search memory?" off the LLM's plate.

### Notes

- The flag system embodies **"hard trigger, soft action"**: cron detects
  deterministically on a schedule, the LLM reacts when the user is
  already in a session. Cron never wakes the LLM directly.
- Hybrid search replaces grep as the default memory lookup in all new
  guidance. It's ~2× more accurate for noun-queries and handles Chinese
  tokenization without extra config.

---

## [2.3.0] - 2026-03-28

### Added
- **Context Tree Guide** (`guides/context-tree.md`): Comprehensive documentation on the two-layer memory architecture — journal (memory/) for temporal events vs knowledge (notes/) for semantic topic organization. Includes cleanup strategy, merge-first principle, memorySearch.extraPaths configuration, and background references to ByteRover Context Tree and NLAH paper (arXiv:2603.25723)
- **Knowledge Base** (`templates/notes/`): New optional directory structure for topic-organized knowledge (areas/, resources/) with .gitkeep files for git tracking
- **Memory Skill Update** (`skills/memory/SKILL.md`): Added two-layer classification tree — journal (memory/YYYY-MM-DD.md) vs knowledge (notes/). Classification logic: "what happened" → journal, "what was learned" → merge into notes/ first

### Changed
- **AGENTS.md** (templates/): Rewrote Memory Extraction section with two-layer architecture — Layer 1: Journal (5-day rolling, then archive), Layer 2: Knowledge (merge-first, optional notes/). Added classification decision tree
- **README.md**: Added "Knowledge Base" to What You Get section. Updated Architecture diagram with notes/ directory. Added knowledge layer to Three-Layer Architecture section with memorySearch.extraPaths setup

### Notes
- Fully backward compatible — journal-only mode still works, knowledge layer is optional enhancement
- Two-layer approach inspired by Harness Engineering's Entropy Management concept
- Lightweight file-based implementation — no external dependencies (ByteRover/NLAH are references, not requirements)

### Added
- **Post-Install Checklist** (`guides/post-install-checklist.md`): Step-by-step verification guide to ensure memory system is actually working after bootstrap. Includes real-world case study from CramClaw where scripts existed but none of the automated parts functioned (wrong CLI flags, missing cron entries, root ownership, hardcoded paths, missing notification targets)
- **Health Check Script** (`scripts/health-check.sh`): Automated workspace health verification — checks directory structure, core files, script permissions, cron entries, memory status, file ownership, and skill symlinks. Run after bootstrap or anytime to catch "installed but not activated" problems
- **Memory Sync Script** (`scripts/cron-memory-sync.sh`): Self-contained hourly conversation extraction that reads session JSONL directly (no external dependencies). Supports multi-instance via `OPENCLAW_PROFILE`, `OPENCLAW_STATE_DIR`, and configurable notification delivery via `NOTIFY_CHANNEL`/`NOTIFY_TARGET`
- Quick Start now includes health check step and cron setup reminder

### Fixed
- Post-install checklist now warns about hardcoded `~/.openclaw/` paths in helper scripts — the #1 cause of "memory-sync runs but never finds conversations" in multi-instance setups
- Notification delivery section added — `--announce` without `--channel`/`--to` may go nowhere

### Notes
- Case study: CramClaw had `memory-janitor` failing silently for weeks due to non-existent `--workspace` CLI flag; `memory-sync` called an external script with hardcoded paths that always read the wrong instance; reflect/dream had `--announce` but no target channel. All looked "installed" but none worked for 2+ weeks.

## [2.1.0] - 2026-03-24

### Added
- **Source-First Principle** (SOUL.md + BOOTSTRAP.md): Factual claims must be verified via search/read before answering. Model memory only for reasoning, never for facts. "Unverified" label required when sources unavailable
- **Source-First Checkpoint** (BOOTSTRAP.md): Decision gate between task classification and reply generation — blocks unverified factual claims
- **Context Curator Pattern** (AGENTS.md): Main session injects precise context excerpts into sub-agent task prompts (preferences → SOUL.md, infrastructure → MEMORY.md, history → memory/)
- **Unverified Facts row** in Friction Check table (AGENTS.md): Catches replies containing names/numbers/features without sources
- **Information Density prior** (SOUL.md): Dense output (tables, bullets) preferred; conclusion-first structure
- **Interaction Rhythm prior** (SOUL.md): Progress report restraint (5+ tool calls) and mandatory sub-agent review

### Changed
- **BOOTSTRAP.md**: Added model hint column to classification matrix; added Evaluate (🧪) and Writing (📝) categories; Source-First checkpoint as mandatory gate; expanded decision tree with factual claim branch
- **AGENTS.md**: Added Context Curator section under Sub-agent Delegation; expanded config change protocol (prefer `openclaw config set`); memory query tips with concrete examples; compaction guide adds proactive trimming advice
- **SOUL.md**: Expanded Decision Priors with Information Density, Source-First Principle, and Interaction Rhythm sections

### Notes
- All changes extracted from 5+ months of production usage patterns
- Source-First principle alone prevented ~15 hallucination incidents in testing
- Context Curator pattern reduced sub-agent fact errors by providing relevant workspace context

---

## [2.0.0] - 2026-03-17

### Added
- **Memory Dream Script** (`memory-dream.sh`): Weekly cold memory association ("dreaming") that randomly pairs unrelated memories for cross-domain insights
- **Memory Reflect Script** (`memory-reflect.sh`): Daily rumination with contradiction detection between recent and long-term memory
- **Memory Expire Script** (`memory-expire.sh`): Monthly auto-archive of >30 day old daily files
- **Bootstrap Script**: Now copies scripts/ directory during setup
- **4 Starter Skills**: Pre-configured skills for immediate productivity
- **'What You Get' Section**: Documentation of included components

### Changed
- **AGENTS.md**: Streamlined from 181→107 lines. Added SOUL evolution mechanism, friction check matrix, config change protocol. Removed verbose self-improvement (moved to guides/). Added compaction survival guide
- **SOUL.md**: Added Decision Priors section (action bias, risk tolerance)
- **BOOTSTRAP.md**: Added IF-THEN decision tree for task classification
- **HEARTBEAT.md**: Rewritten with design principles and crontab examples
- **MEMORY.md**: Cleaner template with P0/P1/P2 priority system
- **TOOLS.md**: Stripped to generic template with examples
- **IDENTITY.md**: Now a fill-in-the-blank template
- **Bootstrap Behavior**: Now preserves existing files (skip-if-exists)

### Fixed
- Memory scripts now model-agnostic
- Removed non-existent openclaw cron run-now command references

### Removed
- **obsidian-markdown skill**: Too personal/specific for general use

### Dependencies
- **Kept**: memory, telegram-html-reply, write-tmp (universal applicability)

---

## [1.0.0] - 2026-03-02

### Added
- **Three-layer Memory Storage**: Session / Daily / Long-term hierarchy
- **P0/P1/P2 Priority System**: Task and memory classification
- **Progressive Retrieval Strategy**: Context-aware memory access
- **Automated Maintenance**: Janitor script for memory management
- **Project Templates**:
  - AGENTS.md: Agent workspace configuration
  - MEMORY.md: Long-term memory store
  - SOUL.md: Agent identity and behavior guide
  - USER.md: User profile and preferences
  - daily-log.md: Daily activity logging
- **Documentation**:
  - Architecture.md: System design and principles
  - Comparisons.md: Analysis vs memU, Claude Code, mem0, Letta
- **License**: MIT License

### Technical
- Initial project structure generated via multi-model debate (MM + Gemini + Opus)

---

[Unreleased]: https://github.com/kindomLee/openclaw-workspace-template/compare/v3.1.0...HEAD
[3.1.0]: https://github.com/kindomLee/openclaw-workspace-template/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/kindomLee/openclaw-workspace-template/compare/v2.2.0...v3.0.0
[2.4.0]: #240---2026-04-10
[2.3.0]: #230---2026-03-28
[2.1.0]: https://github.com/kindomLee/openclaw-workspace-template/compare/v2.0.0...v2.1.0
[2.0.0]: #200---2026-03-17
[1.0.0]: #100---2026-03-02
