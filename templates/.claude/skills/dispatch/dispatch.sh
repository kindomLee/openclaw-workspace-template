#!/bin/bash
# dispatch.sh — run a task inside another repo with `claude -p`, so that repo's
# own CLAUDE.md, skills and hooks apply. This workspace stays the coordinator:
# it gets back a session_id + result and verifies the work itself.
#
#   dispatch.sh --repo <dir> [options] "<task>"
#   dispatch.sh --status [<log or stream file>]
#
#   --repo <dir>      target repo; the session runs with cwd = <dir>      (required)
#   --resume <id>     continue that session (follow-ups, answering a stop point,
#                     running the repo's own /curate-memory on what it just did)
#   --worktree <name> run in a git worktree at <repo>-wt/<name> instead of the
#                     repo's own checkout. Reused if it already exists (pass the
#                     same name with --resume); otherwise created after a
#                     git fetch, on branch <name> (new, no upstream) from --base
#   --base <ref>      start point for a new --worktree (default: origin's default
#                     branch, e.g. origin/main); ignored when reusing
#   --branch <name>   branch for a new --worktree when it shouldn't match the
#                     directory name (e.g. --worktree 181-x --branch feat/181-x)
#   --write           allow Edit/Write inside the target (default: read-only)
#   --auto            let the auto-mode classifier approve calls outside the
#                     allow list instead of refusing them (see below)
#   --src <dir>       extra readable dir; Edit/Write on it stays denied (repeatable)
#   --allow <rule>    extra allow rule, e.g. 'Bash(pytest:*)' (repeatable)
#   --deny <rule>     extra deny rule (repeatable)
#   --user-settings   also load your user-level settings (default: project only)
#   --settings <json|file>
#                     passed to claude: extra settings for this run only, e.g. a
#                     PreToolUse hook, or {"includeCoAuthoredBy": false} — user
#                     settings aren't loaded, so a user-level value like that is
#                     lost otherwise. Merge everything into one JSON.
#   --append-system-prompt-file <file>
#                     passed to claude; reaches the main session only, not its
#                     subagents (a hook in --settings reaches both)
#   --status [file]   print the progress line and the last 5 calls of a run
#                     (default: the newest in the log dir), then exit. Works
#                     while it runs and afterwards, on any stream-json file.
#
# Progress: while a run is going, a "progress:" line is printed every
# $DISPATCH_HEARTBEAT seconds (default 60, 0 = off): elapsed time, tool calls
# (and how many came from subagents), calls refused so far, the last call, and
# how long the stream has been silent. A long silence with no new calls usually
# means one slow command or a stuck step — check it with --status.
#
# Defaults are deliberately narrow:
#   - read-only: Read/Grep/Glob + read-only git; Edit/Write/NotebookEdit denied
#   - --write adds Edit/Write; reset --hard and rm -rf stay
#     denied, git commit / push too unless you --allow them explicitly
#     (committing also needs --allow 'Bash(git add:*)')
#   - scoped writes without --write: --allow 'Edit(path/**)' 'Write(path/**)'
#   - --setting-sources project: allow rules merge across scopes and a project
#     can't narrow a broad user-level allow (e.g. Bash(python3:*)), so user
#     settings are left out unless --user-settings
#   - --permission-mode dontAsk: a call not on the list is refused at once and
#     shows up in permission_denials. Under -p, default and acceptEdits make
#     each such call wait ~115 s before refusing (observed on 2.1.322).
#   - --auto: --permission-mode auto. Deny rules still apply before the
#     classifier, and the target's .claude/settings*.json and .claude/hooks/
#     are denied so the session can't widen its own next run; reset --hard,
#     rm -rf, commit and push are denied as with --write, even without it.
#     --auto without --write is not read-only: Edit/Write stay denied, but a
#     shell command that writes a file goes to the classifier. The classifier
#     approves what the task text asks for (a force push or rm -rf written in
#     the task went through in testing), so keep irreversible steps on the deny
#     list. Auto mode drops broad allows such as Bash(*) and Agent. Use it for
#     jobs that must write the target's .claude/ (specs, notes), which
#     dontAsk always refuses.
#   - a worktree counts as trusted when its main checkout is (observed on
#     2.1.332: the main repo's project allow rules and hooks applied in a new
#     worktree). A worktree only has committed files: untracked local notes or
#     config in the main checkout aren't there.
#
# Every run writes its event stream and result JSON to $DISPATCH_LOG_DIR
# (default ~/.cache/dispatch).
# Exit 1 when claude fails, reports is_error, or returns no session_id.
# Needs: claude, jq (and git for --worktree).
set -uo pipefail
LOG="${DISPATCH_LOG_DIR:-$HOME/.cache/dispatch}"
die() { echo "dispatch: $*" >&2; exit 2; }
command -v jq >/dev/null || die "needs jq (macOS: brew install jq)"
abs() { (cd "$1" 2>/dev/null && pwd) || die "no such dir: $1"; }

# Shared by the progress line and --status: tool calls in order ($u, .sub = made
# by a subagent), refused calls ($d), the last result event ($r).
JQ_PRE='def fmt: "\(.name)(\((.input.command // .input.file_path // .input.pattern // .input.description // .input.skill // "") | tostring | gsub("\\s+"; " ") | .[:70]))";
  [inputs | fromjson?] as $e
  | [$e[] | select(.type == "assistant") | (.parent_tool_use_id != null) as $sub
     | .message.content[]? | select(.type == "tool_use") | {name, input, sub: $sub}] as $u
  | [$e[] | select(.type == "user") | .message.content[]? | select(.type == "tool_result" and .is_error == true)
     | (.content | if type == "array" then (.[0].text // "") else (. // "") end)
     | select(test("^Permission to use .* has been denied"))] as $d
  | ($e | map(select(.type == "result")) | last) as $r'
progress() {  # progress <stream>
  local s=$1 now start idle
  now=$(date +%s); start=$(cat "$s.start" 2>/dev/null || true)
  idle=$(( now - $(date -r "$s" +%s 2>/dev/null || echo "$now") ))
  jq -nrR --arg el "${start:+$(( now - start ))}" --argjson idle "$idle" "$JQ_PRE"'
    | (if $el == "" then "" else (($el | tonumber) - (if $r == null then 0 else $idle end)) as $t   # finished: stop the clock at the last event
       | "\($t / 60 | floor)m\($t % 60)s · " end)
    + "\([$u[] | select(.sub | not)] | length) calls (+\([$u[] | select(.sub)] | length) in subagents) · denied \($d | length)"
    + (if $u == [] then "" else " · last: " + ($u[-1] | fmt) end)
    + (if $r == null then " · silent \($idle)s" elif $r.is_error then " · FINISHED WITH ERROR" else " · finished" end)' < "$s"
}

if [ "${1:-}" = --status ]; then
  f=${2:-$(ls -t "$LOG"/*.stream 2>/dev/null | head -1)}
  case $f in *.stream) ;; ?*) f=$f.stream ;; esac   # the .json log path works too
  [ -f "$f" ] || die "no stream file${f:+ at $f} (log dir: $LOG)"
  echo "stream: $f"
  progress "$f"
  jq -nrR "$JQ_PRE"' | $u[-5:][] | "  \(if .sub then "[subagent] " else "" end)\(fmt)"' < "$f"
  exit 0
fi

repo=""; resume=(); write=0; sources=project; mode=dontAsk; wt_name=""; base=""; br=""
allow=(Read Grep Glob "Bash(git log:*)" "Bash(git show:*)" "Bash(git diff:*)" "Bash(git status:*)")
deny=()
while [ $# -gt 1 ]; do
  case $1 in
    --repo) repo=$(abs "$2") || exit 2; shift 2 ;;
    --resume) resume=(--resume "$2"); shift 2 ;;
    --worktree) wt_name=$2; shift 2 ;;
    --base) base=$2; shift 2 ;;
    --branch) br=$2; shift 2 ;;
    --write) write=1; shift ;;
    --auto) mode=auto; shift ;;
    --src) d=$(abs "$2") || exit 2
           # permission rules write absolute paths as //abs/path; $d already starts with /
           srcs+=(--add-dir "$d"); deny+=("Edit(/$d/**)" "Write(/$d/**)"); shift 2 ;;
    --allow) allow+=("$2"); shift 2 ;;
    --deny) deny+=("$2"); shift 2 ;;
    --user-settings) sources=user,project,local; shift ;;
    --settings|--append-system-prompt-file) extra+=("$1" "$2"); shift 2 ;;
    *) break ;;
  esac
done
task=${1:-}
[ -n "$repo" ] && [ -n "$task" ] || die 'usage: dispatch.sh --repo <dir> [--resume id] [--worktree name [--base ref] [--branch name]] [--write] [--auto] [--src dir]... [--allow rule]... [--deny rule]... [--settings json] [--append-system-prompt-file f] "<task>"   |   dispatch.sh --status [file]'

if [ -n "$wt_name" ]; then
  br=${br:-$wt_name}
  for n in "$wt_name" "$br"; do
    case $n in -*|*..*|*[!A-Za-z0-9._/-]*) die "bad worktree/branch name: $n (letters, digits, . _ - /)" ;; esac
  done
  git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 || die "--worktree needs a git repo: $repo"
  wt="$repo-wt/$wt_name"
  if [ -e "$wt" ]; then
    git -C "$wt" rev-parse --is-inside-work-tree >/dev/null 2>&1 || die "$wt exists but is not a git worktree"
    echo "worktree: $wt (reused, $(git -C "$wt" branch --show-current 2>/dev/null || true) @ $(git -C "$wt" rev-parse --short HEAD))"
  else
    git -C "$repo" fetch -q origin 2>/dev/null || echo "dispatch: warning — git fetch origin failed; branching from local refs" >&2
    if [ -z "$base" ]; then
      base=$(git -C "$repo" symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null) || base=""
      for b in origin/main origin/master; do
        [ -n "$base" ] && break
        git -C "$repo" rev-parse -q --verify "$b^{commit}" >/dev/null && base=$b
      done
      [ -n "$base" ] || die "can't tell origin's default branch; pass --base <ref>"
    fi
    if git -C "$repo" show-ref -q --verify "refs/heads/$br"; then
      git -C "$repo" worktree add -q "$wt" "$br" || die "git worktree add failed"
      echo "worktree: $wt (existing branch $br)"
    else
      git -C "$repo" worktree add -q --no-track -b "$br" "$wt" "$base" || die "git worktree add failed"
      echo "worktree: $wt (new branch $br from $base @ $(git -C "$wt" rev-parse --short HEAD))"
    fi
  fi
  repo=$(abs "$wt") || exit 2
fi

given=" ${allow[*]} "   # defaults + every --allow, for the checks below
if [ $write -eq 1 ] || [ "$mode" = auto ]; then
  # irreversible steps: under --auto the classifier would otherwise decide
  # these even in a read-only job, so they're denied whenever either is set
  deny+=("Bash(git reset --hard:*)" "Bash(rm -rf:*)")
  # commit / push stay denied unless explicitly --allow'ed
  case $given in *"Bash(git commit"*) ;; *) deny+=("Bash(git commit:*)") ;; esac
  case $given in *"Bash(git push"*) ;; *) deny+=("Bash(git push:*)") ;; esac
fi
if [ $write -eq 1 ]; then
  allow+=(Edit Write)
  n=$(git -C "$repo" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
  [ "$n" = 0 ] || echo "dispatch: warning — $repo has $n uncommitted change(s); the session's edits will mix with them" >&2
else
  # read-only, unless you scoped writes yourself (e.g. --allow 'Edit(docs/**)')
  case $given in *" Edit("*|*" Write("*) ;; *) deny+=(Edit Write NotebookEdit) ;; esac
fi
[ "$mode" = auto ] && deny+=("Edit(.claude/settings*.json)" "Write(.claude/settings*.json)" "Edit(.claude/hooks/**)" "Write(.claude/hooks/**)")
# Untrusted folders silently drop the project's own permissions.allow under -p.
# Trust is recorded for the main checkout; worktrees inherit it.
main=$(git -C "$repo" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')
jq -e --arg d "${main:-$repo}" '.projects[$d].hasTrustDialogAccepted == true' "$HOME/.claude.json" >/dev/null 2>&1 \
  || echo "dispatch: warning — ${main:-$repo} not marked trusted; run 'cd ${main:-$repo} && claude' once and accept, or its project allow rules are ignored" >&2

hb=${DISPATCH_HEARTBEAT:-60}
case $hb in ''|*[!0-9]*) hb=60 ;; esac
mkdir -p "$LOG"
J="$LOG/$(date +%Y%m%d-%H%M%S)-$$.json"
cd "$repo" || exit 2
# Events stream to $J.stream (--status reads it); $J is built from the
# result event(s) and has the same fields as --output-format json. If the
# session emits several result events (not observed yet; a precaution),
# denials are merged and turns summed.
echo "stream: $J.stream"
date +%s > "$J.stream.start"
claude -p "$task" ${resume[@]+"${resume[@]}"} ${srcs[@]+"${srcs[@]}"} ${extra[@]+"${extra[@]}"} \
  --allowedTools "${allow[@]}" ${deny[@]+--disallowedTools "${deny[@]}"} \
  --permission-mode "$mode" --setting-sources "$sources" \
  --output-format stream-json --verbose > "$J.stream" < /dev/null &
cpid=$!
trap 'kill "$cpid" 2>/dev/null' INT TERM
t=0
while kill -0 "$cpid" 2>/dev/null; do
  sleep 1; t=$((t + 1))
  if [ "$hb" -gt 0 ] && [ $((t % hb)) -eq 0 ]; then echo "progress: $(progress "$J.stream")"; fi
done
wait "$cpid"; rc=$?
trap - INT TERM
jq -cR 'fromjson? | select(.type == "result")' "$J.stream" | jq -s 'if length == 0 then empty else
  .[-1] + {permission_denials: (map(.permission_denials // []) | add), num_turns: (map(.num_turns // 0) | add), result_events: length} end' > "$J"
echo "log: $J"
if [ $rc -ne 0 ] || ! jq -e '.is_error == false and ((.session_id // "") | length > 0)' "$J" >/dev/null 2>&1; then
  echo "dispatch FAILED (rc=$rc)"; tail -c 2000 "$J.stream"; echo; exit 1
fi
[ -n "$wt_name" ] && echo "worktree: $repo"
jq -r '"session_id: \(.session_id)\nturns: \(.num_turns)  cost_usd (API-price estimate): \(.total_cost_usd)\npermission_denials: \(.permission_denials | map(.tool_input.command // .tool_name) | tostring)\n---\n\(.result)"' "$J"
