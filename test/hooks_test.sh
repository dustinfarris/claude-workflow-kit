#!/usr/bin/env bash
# hooks_test.sh — behavioral tests for workflow-kit hooks plus manifest/frontmatter lint.
# Run from anywhere; exits nonzero on any failure. Requires: bash, jq.

set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PASS=0
FAIL=0

check() { # check <description> <actual> <expected>
  if [ "$2" = "$3" ]; then
    PASS=$((PASS + 1))
    echo "  ok: $1"
  else
    FAIL=$((FAIL + 1))
    echo "  FAIL: $1 (got $2, want $3)"
  fi
}

hook_exit() { # hook_exit <script> <json>
  echo "$2" | "$ROOT/hooks/$1" >/dev/null 2>&1
  echo $?
}

echo "== prerequisites =="
command -v jq >/dev/null || { echo "FAIL: jq not on PATH"; exit 1; }
echo "  ok: jq present"

echo "== shell syntax =="
for s in "$ROOT"/hooks/*.sh; do
  if bash -n "$s"; then check "syntax $(basename "$s")" 0 0; else check "syntax $(basename "$s")" 1 0; fi
done

echo "== JSON validity =="
for j in "$ROOT/hooks/hooks.json" "$ROOT/.claude-plugin/plugin.json" "$ROOT/.claude-plugin/marketplace.json" "$ROOT/project-setup/copy-in-settings.json"; do
  if jq empty "$j" 2>/dev/null; then check "valid JSON $(basename "$j")" 0 0; else check "valid JSON $(basename "$j")" 1 0; fi
done

echo "== release: plugin version matches the newest CHANGELOG heading =="
plugin_version="$(jq -r .version "$ROOT/.claude-plugin/plugin.json")"
changelog_version="$(grep -m1 -E '^\* [0-9]+\.[0-9]+\.[0-9]+ ' "$ROOT/CHANGELOG.org" | sed -E 's/^\* ([0-9]+\.[0-9]+\.[0-9]+) .*/\1/')"
check "plugin.json version ($plugin_version) is the newest CHANGELOG heading ($changelog_version)" "$changelog_version" "$plugin_version"
n="$(grep -c -E "^\* $(printf '%s' "$plugin_version" | sed 's/\./\\./g') — \[[0-9]{4}-[0-9]{2}-[0-9]{2}\]\$" "$ROOT/CHANGELOG.org" | tr -d ' ')"
check "newest CHANGELOG heading has the form '* X.Y.Z — [YYYY-MM-DD]'" "$n" 1

echo "== prd-lock: file tools =="
check "Edit PRD.org blocked"        "$(hook_exit prd-lock.sh '{"tool_name":"Edit","tool_input":{"file_path":"/repo/PRD.org"}}')" 2
check "Write PRD.org blocked"       "$(hook_exit prd-lock.sh '{"tool_name":"Write","tool_input":{"file_path":"PRD.org"}}')" 2
check "MultiEdit PRD.org blocked"   "$(hook_exit prd-lock.sh '{"tool_name":"MultiEdit","tool_input":{"file_path":"docs/PRD.org"}}')" 2
check "Edit DESIGN.org allowed"     "$(hook_exit prd-lock.sh '{"tool_name":"Edit","tool_input":{"file_path":"/repo/DESIGN.org"}}')" 0
check "Edit story allowed"          "$(hook_exit prd-lock.sh '{"tool_name":"Edit","tool_input":{"file_path":"stories/story-01-setup.org"}}')" 0

echo "== prd-lock: block message =="
# The refusal teaches the way out, in the terms the chain uses now (0.11.1).
prd_msg="$(echo '{"tool_name":"Edit","tool_input":{"file_path":"/repo/PRD.org"}}' | "$ROOT/hooks/prd-lock.sh" 2>&1 >/dev/null)"
check "block message teaches the Amendment protocol" "$(echo "$prd_msg" | grep -c 'that is an Amendment decision (see the protocol in PRD.org)')" 1
check "block message sends design pivots to update-design" "$(echo "$prd_msg" | grep -c '/workflow-kit:update-design')" 1
check "block message names no Changelog entry" "$(echo "$prd_msg" | grep -c 'Changelog')" 0

echo "== prd-lock: bash write-shapes blocked =="
check "redirect >"    "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"echo hacked > PRD.org"}}')" 2
check "append >>"     "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"echo more >> PRD.org"}}')" 2
check "sed -i"        "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -i s/a/b/ PRD.org"}}')" 2
check "tee"           "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cat notes.txt | tee PRD.org"}}')" 2
check "rm"            "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"rm PRD.org"}}')" 2
check "mv onto"       "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"mv draft.org PRD.org"}}')" 2
check "truncate"      "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"truncate -s0 PRD.org"}}')" 2
check "rm by path"    "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"/bin/rm -f docs/x/PRD.org"}}')" 2
check "rm after &&"   "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cd docs/x && rm PRD.org"}}')" 2
# Every in-place sed the pattern caught before 0.10.6 narrowed it stays caught
# (\u0027 is a single quote, inside JSON inside a single-quoted argument).
check "sed -i after ;"        "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cat x; sed -n -i s/a/b/ PRD.org"}}')" 2
check "sed -i on a later line" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cd docs/x\nsed -i s/a/b/ PRD.org"}}')" 2
check "sed -i with a suffix"  "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -E -i.bak s/a/b/ docs/x/PRD.org"}}')" 2
check "sed --in-place"        "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed --in-place s/a/b/ PRD.org"}}')" 2
check "sed quoted -i"         "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed \"-i\" s/a/b/ PRD.org"}}')" 2
check "sed single-quoted ; before -i" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -e \u0027s/a/b/;s/c/d/\u0027 -i PRD.org"}}')" 2
check "sed double-quoted | before -i" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -E \"s/a|\\\"b/c/\" -i PRD.org"}}')" 2
check "sed escaped ; before -i"       "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -e s/a/b/\\;s/c/d/ -i PRD.org"}}')" 2
check "sed \$(a | b) before -i"       "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed s/a/$(date | cut -c1-4)/ -i PRD.org"}}')" 2
check "sed quoted \$(a | b) before -i" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed \"s/x/$(echo \"a|b\")/\" -i PRD.org"}}')" 2
check "sed \$'..;..' before -i"       "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed $\u0027s/a/\\\u0027/;s/c/d/\u0027 -i PRD.org"}}')" 2
check "sed &> before -i"              "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed s/a/b/ &>/dev/null -i PRD.org"}}')" 2
check "sed >| before -i"              "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed s/a/b/ >|/dev/null -i PRD.org"}}')" 2
check "sed 2>&1 before -i"            "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed s/a/b/ 2>&1 -i PRD.org"}}')" 2

echo "== prd-lock: prose containing a command word is not a command =="
check "\"from PRD.org\" allowed"  "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"echo \"the brainstorm starts from PRD.org and SKETCH.org\""}}')" 0
check "\"used -i PRD.org\" allowed" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"echo \"notes: I used -i on PRD.org once\""}}')" 0

echo "== prd-lock: bash reads allowed =="
check "cat"           "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cat PRD.org"}}')" 0
check "grep"          "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"grep -n Success PRD.org"}}')" 0
check "unrelated cmd" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"mix test"}}')" 0
# another command's -i, or a path holding "-i", is not sed's (0.10.6)
check "sed -n ; grep -i"        "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -n 1470,1500p lib/a.ex; grep -n -i \u0027SC-\u0027 docs/x/PRD.org | head -12"}}')" 0
check "sed -n | grep -i"        "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -n 5p a.ex | grep -i b - docs/x/PRD.org"}}')" 0
check "sed -n && grep -i"       "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -n 5p a.ex && grep -i b PRD.org"}}')" 0
check "sed on a path with -i"   "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -n 5p lib/story-implement.ex; cat PRD.org"}}')" 0

echo "== prd-lock: PRD-draft.org is unrestricted (create-prd's draft-then-rename flow) =="
check "Edit PRD-draft.org allowed"  "$(hook_exit prd-lock.sh '{"tool_name":"Edit","tool_input":{"file_path":"docs/2026-07-11-x/PRD-draft.org"}}')" 0
check "Write PRD-draft.org allowed" "$(hook_exit prd-lock.sh '{"tool_name":"Write","tool_input":{"file_path":"docs/2026-07-11-x/PRD-draft.org"}}')" 0
check "MultiEdit PRD-draft.org allowed" "$(hook_exit prd-lock.sh '{"tool_name":"MultiEdit","tool_input":{"file_path":"docs/2026-07-11-x/PRD-draft.org"}}')" 0
check "redirect > draft allowed"    "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"echo hi > docs/2026-07-11-x/PRD-draft.org"}}')" 0
check "sed -i draft allowed"        "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"sed -i s/a/b/ docs/2026-07-11-x/PRD-draft.org"}}')" 0
check "tee draft allowed"           "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cat notes.txt | tee docs/2026-07-11-x/PRD-draft.org"}}')" 0

echo "== prd-lock: rename/copy of a draft onto PRD.org still blocked =="
check "mv draft onto PRD.org blocked" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"mv docs/2026-07-11-x/PRD-draft.org docs/2026-07-11-x/PRD.org"}}')" 2
check "cp draft onto PRD.org blocked" "$(hook_exit prd-lock.sh '{"tool_name":"Bash","tool_input":{"command":"cp docs/2026-07-11-x/PRD-draft.org docs/2026-07-11-x/PRD.org"}}')" 2

echo "== post-edit-format =="
check "no mix.exs no-op" "$(echo '{"tool_name":"Edit","tool_input":{"file_path":"lib/foo.ex"}}' | CLAUDE_PROJECT_DIR=/tmp "$ROOT/hooks/post-edit-format.sh" >/dev/null 2>&1; echo $?)" 0
check "non-elixir no-op" "$(echo '{"tool_name":"Edit","tool_input":{"file_path":"README.md"}}' | CLAUDE_PROJECT_DIR=/tmp "$ROOT/hooks/post-edit-format.sh" >/dev/null 2>&1; echo $?)" 0

echo "== stop-test-gate =="
check "stop_hook_active passthrough" "$(echo '{"stop_hook_active":true}' | CLAUDE_PROJECT_DIR=/tmp "$ROOT/hooks/stop-test-gate.sh" >/dev/null 2>&1; echo $?)" 0
check "no mix.exs no-op"             "$(echo '{"stop_hook_active":false}' | CLAUDE_PROJECT_DIR=/tmp "$ROOT/hooks/stop-test-gate.sh" >/dev/null 2>&1; echo $?)" 0

echo "== tidewave-preflight =="
TWDIR="$(mktemp -d)"
TWHOME="$(mktemp -d)"
tw_out() { # tw_out <cwd> -> hook stdout
  echo "{\"cwd\":\"$1\",\"hook_event_name\":\"SessionStart\",\"source\":\"startup\"}" \
    | HOME="$TWHOME" "$ROOT/hooks/tidewave-preflight.sh" 2>/dev/null
}
tw_rc() { # tw_rc <cwd> -> exit status
  echo "{\"cwd\":\"$1\"}" | HOME="$TWHOME" "$ROOT/hooks/tidewave-preflight.sh" >/dev/null 2>&1
  echo $?
}
tw_ctx() { # tw_ctx <hook stdout> -> the injected context
  echo "$1" | jq -r '.hookSpecificOutput.additionalContext // empty' 2>/dev/null
}
tw_msg() { # tw_msg <hook stdout> -> the warning shown to the human
  echo "$1" | jq -r '.systemMessage // empty' 2>/dev/null
}

# Not applicable: no MCP config at all, and a project whose only server is not Tidewave.
check "no MCP config is silent"       "$(tw_out "$TWDIR")" ""
check "no MCP config exits 0"         "$(tw_rc "$TWDIR")" 0
echo '{"mcpServers":{"playwright":{"type":"stdio","command":"npx"}}}' > "$TWDIR/.mcp.json"
check "non-tidewave server is silent" "$(tw_out "$TWDIR")" ""

# Configured but nothing listening: port 1 refuses immediately.
echo '{"mcpServers":{"tidewave":{"type":"http","url":"http://127.0.0.1:1/tidewave/mcp"}}}' > "$TWDIR/.mcp.json"
tw_down="$(tw_out "$TWDIR")"
check "down server warns about dev server" "$(tw_ctx "$tw_down" | grep -c 'dev server')" 1
check "down server names the URL"          "$(tw_ctx "$tw_down" | grep -c '127.0.0.1:1/tidewave/mcp')" 1
check "down server still exits 0"          "$(tw_rc "$TWDIR")" 0
check "down server tells the agent to raise it first" "$(tw_ctx "$tw_down" | grep -c 'first reply')" 1
check "down server warns the human"        "$(tw_msg "$tw_down" | grep -c 'dev server')" 1
check "human warning names the URL"        "$(tw_msg "$tw_down" | grep -c '127.0.0.1:1/tidewave/mcp')" 1
check "human warning says to reconnect"    "$(tw_msg "$tw_down" | grep -c 'reconnect')" 1

# The URL also resolves from ~/.claude.json, which is where Claude Code keeps it.
rm -f "$TWDIR/.mcp.json"
jq -n --arg d "$TWDIR" '{projects:{($d):{mcpServers:{jump:{type:"http",url:"http://127.0.0.1:1/tidewave/mcp"}}}}}' > "$TWHOME/.claude.json"
tw_jump="$(tw_out "$TWDIR")"
check "URL found in ~/.claude.json"        "$(tw_ctx "$tw_jump" | grep -c 'dev server')" 1
check "warning names the registered server" "$(tw_msg "$tw_jump" | grep -c 'reconnect jump in /mcp')" 1
check "other project's server ignored"     "$(tw_out "$(mktemp -d)")" ""

# A stdio proxy carries the URL in its args (galileo's local-scope mcp-proxy entry).
jq -n --arg d "$TWDIR" '{projects:{($d):{mcpServers:{tidewave:{type:"stdio",command:"/Users/x/.local/bin/mcp-proxy",args:["http://127.0.0.1:1/tidewave/mcp"]}}}}}' > "$TWHOME/.claude.json"
tw_proxy="$(tw_out "$TWDIR")"
check "URL found in a stdio proxy's args"  "$(tw_msg "$tw_proxy" | grep -c '127.0.0.1:1/tidewave/mcp')" 1

# A proxy with no URL anywhere (galileo's .mcp.json: mix tidewave.proxy) has nothing to probe.
rm -f "$TWHOME/.claude.json"
echo '{"mcpServers":{"tidewave":{"type":"stdio","command":"elixir","args":["-S","mix","tidewave.proxy"]}}}' > "$TWDIR/.mcp.json"
check "URL-less proxy is silent"           "$(tw_out "$TWDIR")" ""
check "URL-less proxy exits 0"             "$(tw_rc "$TWDIR")" 0
rm -f "$TWDIR/.mcp.json"

# Server up: a stub that answers the ping with 200.
TWPORT="$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));p=s.getsockname()[1];s.close();print(p)')"
python3 "$ROOT/test/fixtures/tidewave-stub.py" "$TWPORT" &
TWPID=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do
  curl -s -m 1 -o /dev/null "http://127.0.0.1:$TWPORT/tidewave/mcp" && break
  sleep 0.2
done
jq -n --arg u "http://127.0.0.1:$TWPORT/tidewave/mcp" '{mcpServers:{tidewave:{type:"http",url:$u}}}' > "$TWDIR/.mcp.json"
check "live endpoint is silent"       "$(tw_out "$TWDIR")" ""
check "live endpoint exits 0"         "$(tw_rc "$TWDIR")" 0

# Local scope shadows .mcp.json, as in Claude Code: a live local entry over a dead project one.
echo '{"mcpServers":{"tidewave":{"type":"http","url":"http://127.0.0.1:1/tidewave/mcp"}}}' > "$TWDIR/.mcp.json"
jq -n --arg d "$TWDIR" --arg u "http://127.0.0.1:$TWPORT/tidewave/mcp" '{projects:{($d):{mcpServers:{tidewave:{type:"http",url:$u}}}}}' > "$TWHOME/.claude.json"
check "local scope wins over .mcp.json"    "$(tw_out "$TWDIR")" ""
rm -f "$TWHOME/.claude.json"

# Listening, but that path is not a Tidewave endpoint: wrong app on the port, or wrong transport.
jq -n --arg u "http://127.0.0.1:$TWPORT/wrong/tidewave/mcp" '{mcpServers:{tidewave:{type:"http",url:$u}}}' > "$TWDIR/.mcp.json"
tw_wrong="$(tw_out "$TWDIR")"
check "non-200 response is reported"  "$(tw_ctx "$tw_wrong" | grep -c 'HTTP 404')" 1
check "non-200 warns the human"       "$(tw_msg "$tw_wrong" | grep -c 'HTTP 404')" 1
check "non-200 response exits 0"      "$(tw_rc "$TWDIR")" 0

kill "$TWPID" 2>/dev/null
wait "$TWPID" 2>/dev/null
rm -rf "$TWDIR" "$TWHOME"

echo "== skill/agent frontmatter lint =="
for f in "$ROOT"/skills/*/SKILL.md "$ROOT"/agents/*.md; do
  rel="${f#"$ROOT"/}"
  if head -1 "$f" | grep -q '^---$' && grep -q '^name:' "$f" && grep -q '^description:' "$f"; then
    check "frontmatter $rel" 0 0
  else
    check "frontmatter $rel" 1 0
  fi
done

echo "== model routing pins =="
for pair in \
  "skills/story-closeout/SKILL.md=sonnet" \
  "skills/create-prd/SKILL.md=opus" \
  "skills/promote-design/SKILL.md=opus" \
  "skills/user-stories/SKILL.md=opus" \
  "skills/update-design/SKILL.md=opus" \
  "skills/phase-close/SKILL.md=opus" \
  "skills/claude-design-prompt/SKILL.md=opus" \
  "skills/backlog-review/SKILL.md=opus" \
  "skills/backlog-entry/SKILL.md=opus" \
  "agents/story-verifier.md=opus" \
  "agents/skeptic-reviewer.md=opus"; do
  rel="${pair%%=*}"; want="${pair##*=}"
  got="$(sed -n '2,/^---$/p' "$ROOT/$rel" | sed -n 's/^model: *//p')"
  check "model pin $rel is $want" "$got" "$want"
done
# The verifier's effort is pinned too: left unset it follows the dispatching
# session, and at low effort Opus ticked what Sonnet at medium ticked (0.9.19).
check "effort pin agents/story-verifier.md is medium" "$(sed -n '2,/^---$/p' "$ROOT/agents/story-verifier.md" | sed -n 's/^effort: *//p')" medium
# backlog-review drops entries on evidence it gathers itself, so its effort does
# not follow the session either (0.11.0).
br="$ROOT/skills/backlog-review/SKILL.md"
check "effort pin skills/backlog-review/SKILL.md is high" "$(sed -n '2,/^---$/p' "$br" | sed -n 's/^effort: *//p')" high
check "backlog-review drops only what evidence settles" "$(grep -c 'Drop an entry on your own only when evidence settles it' "$br")" 1
check "backlog-review never reverses a human ruling alone" "$(grep -c 'would reverse a ruling the human made' "$br")" 1
check "backlog-review ends with a STOP" "$(grep -c '^STOP\. ' "$br")" 1
# backlog-entry runs unattended too, where no session sets an effort, and its
# text result is read by a program (0.12.0).
be="$ROOT/skills/backlog-entry/SKILL.md"
check "effort pin skills/backlog-entry/SKILL.md is medium" "$(sed -n '2,/^---$/p' "$be" | sed -n 's/^effort: *//p')" medium
check "backlog-entry never asks the human" "$(grep -c 'Never ask the human anything' "$be")" 1
check "backlog-entry changes nothing but the backlog" "$(grep -c 'the backlog is the one thing this skill changes' "$be")" 1
check "backlog-entry leaves priority and size to triage" "$(grep -c 'No priority and no size tag' "$be")" 1
check "backlog-entry's text result opens with NEW or NOTE" "$(grep -c '^   - `NEW`\|^   - `NOTE <title>`' "$be")" 2
check "backlog-entry ends with a STOP" "$(grep -c '^STOP\. ' "$be")" 1
check "backlog-review points at backlog-entry for one entry" "$(sed -n 's/^description: //p' "$br" | grep -c 'Not for adding one entry (use backlog-entry)')" 1
# The verifier and close-out read a ruled run the same way, and the verifier
# never stashes the tree it audits (0.10.6, bear-cub standing-at-a-glance Batch 2).
check "story-verifier audits the report of a ruled run" "$(grep -c 'audit the report rather than repeating the run' "$ROOT/agents/story-verifier.md")" 1
check "story-closeout ticks on what a ruling names"  "$(grep -c 'what that ruling names is that evidence' "$ROOT/skills/story-closeout/SKILL.md")" 1
check "story-closeout's dispatch dates a ruled run"  "$(grep -c 'what was seen in each case and when it was run' "$ROOT/skills/story-closeout/SKILL.md")" 1
check "story-verifier never stashes"                 "$(grep -c 'never `git stash`' "$ROOT/agents/story-verifier.md")" 1
# The skeptic finds the chain where org-conventions puts it, and the Advisory
# example cites its decision the way the citation rule says (0.11.1).
sk="$ROOT/agents/skeptic-reviewer.md"
check "skeptic-reviewer resolves the initiative directory" "$(grep -c 'initiative directory named by the `Active initiative:` line' "$sk")" 1
check "skeptic-reviewer keeps the no-additions rule" "$(grep -c 'Do not suggest additions unless they fall under section 1' "$sk")" 1
check "skeptic-reviewer keeps the say-Nothing rule" "$(grep -c 'If a section has no findings, say "Nothing."' "$sk")" 1
check "the Advisory example cites its decision as a link" "$(grep -c 'adapter defaults\. Rationale: \[\[file:\.\./decisions\.org::#d24\]\[D24\]\]\.$' "$ROOT/skills/org-conventions/SKILL.md")" 1
# A LOGBOOK on a batch heading closes the batch, so an insertion is noted on the
# story, and the gate names a path for a divergence that needs code (0.11.2).
check "org-conventions puts an insertion note on the story" "$(grep -c "recorded on that story's own heading, never on the batch heading" "$ROOT/skills/org-conventions/SKILL.md")" 1
check "user-stories puts an insertion note on the story" "$(grep -c "LOGBOOK note on each inserted story's own heading" "$ROOT/skills/user-stories/SKILL.md")" 1
check "user-stories asks for no note on the batch heading" "$(grep -c 'LOGBOOK note on the batch heading' "$ROOT/skills/user-stories/SKILL.md")" 0
check "phase-close stops without a gate record for a fix" "$(grep -c 'stop here and write no gate record' "$ROOT/skills/phase-close/SKILL.md")" 1
# The gate puts the calls the stories made on the design's behalf to the human,
# before the verdict, and the record carries the rulings (0.11.4).
pcs="$ROOT/skills/phase-close/SKILL.md"
check "phase-close lists the builder's readings and STOPs for a ruling" "$(grep -c "^3\. .*chose one reading of DESIGN.*departed from it.*STOP for the human to accept or reverse each" "$pcs")" 1
check "phase-close passes a batch with no such note without a stop" "$(grep -c '^3\. .*When no note holds such a call, go on without stopping' "$pcs")" 1
check "phase-close writes the rulings into the gate record" "$(grep -c "^7\. .*builder's readings from step 3" "$pcs")" 1
check "org-conventions gate-record format names the builder's readings" "$(grep -c "^Gate record format:.*builder's readings" "$ROOT/skills/org-conventions/SKILL.md")" 1
# A batch went live with no review of the whole of it, and nothing said so (0.12.1).
check "phase-close says when no whole-branch review is found, before any Rollout step" "$(grep -c '^1\. .*Before presenting any manual check or Rollout step, .*no whole-branch review was found' "$pcs")" 1
check "phase-close reminds without running the review or holding the gate" "$(grep -c '^1\. .*do not run it, wait for an answer or hold the gate for it' "$pcs")" 1
check "phase-close repeats the reminder in its report" "$(grep -c '^9\. .*no whole-branch review was found' "$pcs")" 1
check "org-conventions gate-record format carries the missing review" "$(grep -c '^Gate record format:.*no whole-branch review was found' "$ROOT/skills/org-conventions/SKILL.md")" 1
# A re-verify covers the items that failed, and skips the verify command when
# only prose changed since a green run (0.11.5).
sc="$ROOT/skills/story-closeout/SKILL.md"; sv="$ROOT/agents/story-verifier.md"
check "story-closeout re-dispatches on the items the last pass found open" "$(grep -c '^2\. .*re-audits only those items' "$sc")" 1
check "story-closeout says whether code or tests changed since the green run" "$(grep -c '^2\. .*whether anything but prose changed since the last green' "$sc")" 1
check "story-closeout keeps an earlier pass's MET" "$(grep -c 'found met keeps that verdict' "$sc")" 1
check "story-closeout still ends with its STOP" "$(grep -c '^STOP\. You are done when these instructions are complete\. Do not modify PLAN\.org or the DESIGN document' "$sc")" 1
check "story-verifier skips the verify run only on prose after a green run" "$(grep -c 'Skip the run only when' "$sv")" 1
# A copied link keeps working, repo-level lessons leave the chain, and the
# backlog and decision log have one stated shape and lookup (0.11.5).
oc="$ROOT/skills/org-conventions/SKILL.md"; ud="$ROOT/skills/update-design/SKILL.md"
check "org-conventions rewrites a copied link's path" "$(grep -c '^- Citation form:.*from `stories/` it is `../../decisions.org`' "$oc")" 1
check "user-stories points at the citation form for links" "$(grep -c "path is the one thing rewritten, per org-conventions' citation form" "$ROOT/skills/user-stories/SKILL.md")" 1
check "update-design sends repo facts to learnings.org" "$(grep -c '^1\. .*goes to the repo-level `docs/learnings.org`' "$ud")" 1
check "update-design's STOP names the files it may write" "$(grep -c '^STOP\. .*other than PLAN.org, DESIGN.org, the unimplemented stories, `docs/decisions.org` and `docs/learnings.org`\.$' "$ud")" 1
check "org-conventions gives the backlog entry format" "$(grep -c '^\* TODO \[#B\] <title> :<size>:$' "$oc")" 1
# Two size tags in every repo, and the review puts one on every open entry (0.11.6).
check "org-conventions declares the two size tags" "$(grep -c '^#+TAGS: oneshot(o) promote(p)$' "$oc")" 1
check "backlog-review upserts the size tag" "$(grep -c 'Every entry leaves the review with exactly one size tag' "$br")" 1
check "backlog-review does not make size tags conditional" "$(grep -c 'if the file uses them' "$br")" 0
check "create-prd points at the backlog entry format" "$(grep -c "org-conventions' Backlog entries section" "$ROOT/skills/create-prd/SKILL.md")" 1
for f in skills/org-conventions/SKILL.md project-setup/CLAUDE.md.mvp project-setup/CLAUDE.md.workgrade; do
  # run the command the file gives, on a log of two entries
  cmd="$(grep -o "awk '/^\\\\\* /[^\`]*docs/decisions.org" "$ROOT/$f" | head -1)"
  LD="$(mktemp -d)"; mkdir "$LD/docs"; printf '* D2 (x) — two\nbody two\n* D27 (x) — it\nbody it\n* D28 (x) — next\n' > "$LD/docs/decisions.org"
  check "$f gives a command that prints one decision" "$(cd "$LD" && eval "${cmd:-false}")" "$(printf '* D27 (x) — it\nbody it')"
  rm -rf "$LD"
done
check "copy-in settings default model is sonnet" "$(jq -r '.model' "$ROOT/project-setup/copy-in-settings.json")" sonnet

echo "== story-metrics script =="
FIX="$ROOT/test/fixtures/story-metrics"
OUT="$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-01-widget 2>/dev/null)"
check "story-metrics exits 0"        "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-01-widget >/dev/null 2>&1; echo $?)" 0
check "story-metrics row present"    "$(echo "$OUT" | grep -c '^| story-01 ')" 1
check "story-metrics phase minutes"  "$(echo "$OUT" | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$3); gsub(/ /,"",$4); gsub(/ /,"",$5); print $3"/"$4"/"$5}')" "5/2/3"
check "story-metrics test runs"      "$(echo "$OUT" | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$6); print $6}')" 2
check "story-metrics verifier"       "$(echo "$OUT" | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$7); print $7}')" "1(2.0m)"
check "story-metrics output tokens"  "$(echo "$OUT" | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$8); print $8}')" "5.0k"
check "story-metrics ignores other cwd" "$(echo "$OUT" | grep -c '9999\|10.0k')" 0
check "story-metrics timeline has question" "$(echo "$OUT" | grep -c 'Defer AC-3')" 1
check "story-metrics prompt wins over tool refs" "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-02-gadget 2>/dev/null | grep '^| story-02 ' | awk -F'|' '{gsub(/ /,"",$8); print $8}')" "10.0k"
check "story-metrics story-01 unpolluted" "$(echo "$OUT" | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$8); print $8}')" "5.0k"
check "story-metrics slash-invoked skill in timeline" "$(echo "$OUT" | grep -c 'skill update-design (slash)')" 1
check "story-metrics same number, other initiative, not folded in" "$(echo "$OUT" | grep -c '7.8k\|12.8k')" 0
check "story-metrics other initiative's story-01 stands alone" "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-01-gizmo.org 2>/dev/null | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$8); print $8}')" "7.8k"
check "story-metrics verifier minutes: background by notification, foreground by tool_result" "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-01-gizmo.org 2>/dev/null | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$7); print $7}')" "2(7.0m)"
ASYNC="$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-01-sprocket 2>/dev/null)"
check "story-metrics async-launched verifier timed by its queued_command notification" "$(echo "$ASYNC" | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$7); print $7}')" "2(6.3m)"
check "story-metrics repeat notification and launch ack add no completion" "$(echo "$ASYNC" | grep -c 'done (')" 2
check "story-metrics missing story flagged" "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$FIX/projects" --no-git story-09-none 2>/dev/null | grep -c '^| story-09 .*no transcript')" 1
# Sessions run in a worktree of the repo are the repo's: the same fixture with
# its cwd moved, once into a claude --worktree path that no longer exists
# (removed after the batch), once into a live worktree outside the repo.
SMTMP="$(mktemp -d)"
sm_moved() { # sm_moved <new cwd> <repo> — story-01-widget's row, phase minutes
  rm -rf "$SMTMP/projects"; cp -R "$FIX/projects" "$SMTMP/projects"
  for f in "$SMTMP"/projects/*/*.jsonl; do sed -i.bak "s#\"cwd\": \"/fixture/repo\"#\"cwd\": \"$1\"#" "$f" && rm "$f.bak"; done
  python3 "$ROOT/tools/story-metrics.py" --repo "$2" --projects-dir "$SMTMP/projects" --no-git story-01-widget 2>/dev/null | grep '^| story-01 ' | awk -F'|' '{gsub(/ /,"",$3); gsub(/ /,"",$4); gsub(/ /,"",$5); print $3"/"$4"/"$5}'
}
check "story-metrics counts a removed claude --worktree session" "$(sm_moved /fixture/repo/.claude/worktrees/story-01 /fixture/repo)" "5/2/3"
check "story-metrics does not count a sibling directory" "$(sm_moved /fixture/repo-other /fixture/repo | grep -c '5/2/3')" 0
git -c init.defaultBranch=main init -q "$SMTMP/main" && git -C "$SMTMP/main" -c core.hooksPath=/dev/null -c user.name=f -c user.email=f@example.invalid commit -q --allow-empty -m fixture && git -C "$SMTMP/main" worktree add -q "$SMTMP/wt" 2>/dev/null
SMWT="$(cd "$SMTMP/wt" && pwd -P)"; SMMAIN="$(cd "$SMTMP/main" && pwd -P)"
check "story-metrics counts a live worktree outside the repo" "$(sm_moved "$SMWT" "$SMMAIN")" "5/2/3"
rm -rf "$SMTMP"
# A batch run in a sibling worktree that was removed after the merge (dotfiles
# rust-backends, batch 2). The worktree fixture's sessions ran in /fixture/wt,
# which does not exist; a session in another removed directory names one of the
# batch's stories by an absolute path outside its own cwd, and must not match.
WTFIX="$ROOT/test/fixtures/story-metrics/worktree"
WTS="docs/2026-12-04-demo/stories"
sm_col() { # sm_col <row label> <column> — one cell of the table on stdin
  grep "^| $1 |" | awk -F'|' -v c="$2" '{gsub(/^ +| +$/,"",$c); print $c}'
}
WTOUT="$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$WTFIX/projects" --no-git "$WTS/story-29c-writes.org" "$WTS/story-29b-claim.org" "$WTS/story-29a-settings.org" 2>/dev/null)"
check "story-metrics counts a removed sibling worktree whose sessions name the batch's stories" "$(echo "$WTOUT" | sm_col story-29a 3)/$(echo "$WTOUT" | sm_col story-29a 4)" "6/6"
check "story-metrics keeps lettered stories apart, in order" "$(echo "$WTOUT" | grep -o '^| story-29[a-c] ' | tr -d '| ' | tr '\n' ' ')" "story-29a story-29b story-29c "
check "story-metrics does not match a removed directory naming a story outside its cwd" "$(echo "$WTOUT" | sm_col story-29c 8)" "0.3k"
check "story-metrics counts cargo and make test runners, not build or lint" "$(echo "$WTOUT" | sm_col story-29a 6)" 2
check "story-metrics Note never lists the row's own story" "$(echo "$WTOUT" | sm_col story-29a 13)" ""
check "story-metrics leaves a TDD-only session that names no story out of the story's row" "$(echo "$WTOUT" | sm_col story-29a 8)" "1.0k"
check "story-metrics gives that session an outside-any-story row" "$(echo "$WTOUT" | sm_col 'outside any story' 3)/$(echo "$WTOUT" | sm_col 'outside any story' 8)" "20/4.0k"
check "story-metrics total includes the outside row" "$(echo "$WTOUT" | sm_col total 3)" 31
SMA="$(mktemp -d)"; cp -R "$WTFIX/projects" "$SMA/projects"
for f in $(find "$SMA/projects" -name '*.jsonl'); do sed -i.bak 's#@docs/#@/fixture/wt/docs/#g; s#: docs/#: /fixture/wt/docs/#g' "$f" && rm "$f.bak"; done
check "story-metrics matches a removed worktree named only by absolute paths under it" "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$SMA/projects" --no-git "$WTS/story-29a-settings.org" 2>/dev/null | sm_col story-29a 3)" 6
rm -rf "$SMA"
check "story-metrics needs the initiative path to match a removed worktree" "$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$WTFIX/projects" --no-git story-29a-settings 2>/dev/null | grep -c '^| story-29a .*no transcript')" 1
# Work from a gate on is no story's (dotfiles pr-prep-durable-handoff Batch 2,
# 2026-12-18: the gate ran update-design for a missed pivot, and a later run gave
# the whole gate session to Story 18 and took in the review before it).
GTFIX="$ROOT/test/fixtures/story-metrics/gate"
sm_gate() { # sm_gate <story>... — the table for those stories
  local a=(); for s in "$@"; do a+=("docs/2026-12-16-demo/stories/$s.org"); done
  python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$GTFIX/projects" --no-git "${a[@]}" 2>/dev/null
}
sm_cells() { # sm_cells <row label> — phase minutes and output tokens, table on stdin
  local t; t="$(cat)"; echo "$(echo "$t" | sm_col "$1" 3)/$(echo "$t" | sm_col "$1" 4)/$(echo "$t" | sm_col "$1" 5)/$(echo "$t" | sm_col "$1" 8)"
}
G18="$(sm_gate story-18-reports)"
check "story-metrics gives a gate's update-design, and a later pass, to no story" "$(echo "$G18" | sm_cells story-18)" "4/4/3/0.5k"
check "story-metrics gate does not stretch the batch over the review before it" "$(echo "$G18" | grep -c '^| outside any story ')" 0
G20="$(sm_gate story-20-tail)"
check "story-metrics stops a story's session at the gate it goes on to run" "$(echo "$G20" | sm_cells story-20)/$(echo "$G20" | sm_col story-20 6)" "4/4/3/0.5k/0"
check "story-metrics keeps a story built in a stopped gate's session" "$(sm_gate story-21-first story-22-inserted | sm_cells story-22)" "9/4/0/1.0k"
G24="$(sm_gate story-23-first story-24-inserted)"
check "story-metrics keeps a story inserted after a stopped gate" "$(echo "$G24" | sm_cells story-24)" "4/4/3/0.5k"
check "story-metrics counts a stopped gate as outside any story" "$(echo "$G24" | sm_cells 'outside any story')/$(echo "$G24" | sm_col 'outside any story' 13)" "6/0/0/6.0k/1 session"
# A verifier's minutes leave out its stalls and name the share its test runs
# took; waits on the human are their own column; a row says what it ran on. The
# transcript's shape is dotfiles Story 07's (2026-12-11), its stall stretched
# past the idle limit. The second dispatch has no transcript: wall clock.
V31="$(python3 "$ROOT/tools/story-metrics.py" --repo /fixture/repo --projects-dir "$ROOT/test/fixtures/story-metrics/verifier/projects" --no-git docs/2026-12-10-demo/stories/story-31-watch.org 2>/dev/null)"
check "story-metrics verifier minutes leave out a stall and name the test runs" "$(echo "$V31" | sm_col story-31 7)" "2(8.0m, 3.0m tests)"
check "story-metrics total carries the test share" "$(echo "$V31" | sm_col total 7)" "2(8.0m, 3.0m tests)"
check "story-metrics takes waits on the human out of the stage minutes" "$(echo "$V31" | sm_col story-31 3)/$(echo "$V31" | sm_col story-31 4)" "4/6"
check "story-metrics counts waits on the human, over the idle limit too" "$(echo "$V31" | sm_col story-31 11)/$(echo "$V31" | sm_col total 11)" "37/37"
check "story-metrics names what each stage ran on" "$(echo "$V31" | sm_col story-31 12)" "impl sonnet-5-5 medium; closeout sonnet-5-5 medium, opus-5-5 high"
# Commit deltas against a real git repo whose commits carry the fixture's times:
# each commit belongs to the session whose git commit call last preceded it
# (a subagent's call counts for its parent), merges count for nobody, and a
# commit no story's session made lands in the outside row.
SMG="$(mktemp -d)"; SMR="$SMG/repo"; mkdir -p "$SMR"; SMR="$(cd "$SMR" && pwd -P)"
smg() { git -C "$SMR" -c core.hooksPath=/dev/null -c user.name=f -c user.email=f@example.invalid "$@" >/dev/null; }
smc() { # smc <author time> <message> [committer date, when rebased later]
  smg add -A && GIT_AUTHOR_DATE="2026-12-07T$1Z" GIT_COMMITTER_DATE="${3:-2026-12-07T$1Z}" smg commit -q -m "$2"
}
lines() { mkdir -p "$(dirname "$SMR/$2")"; seq 1 "$1" > "$SMR/$2"; }
git -c init.defaultBranch=main init -q "$SMR" && git -C "$SMR" config user.email f@example.invalid
lines 30 pipelines/old.sh; smc 09:00:00 base
smg checkout -q -b side; lines 50 pipelines/side.rs; smc 09:30:00 side; smg checkout -q main
lines 10 pipelines/src/settings.rs; lines 4 pipelines/tests/settings.rs; lines 3 "$WTS/../PLAN.org"; smc 10:11:03 c1 2026-12-09T08:00:00Z
lines 10 pipelines/old.sh; lines 6 doom/lisp/pr-prep-test.el; smc 10:40:04 c2
lines 7 doom/lisp/pr-prep-claim.el; lines 5 tools/test_claim.py; smc 11:05:03 c3
GIT_AUTHOR_DATE=2026-12-07T11:05:30Z GIT_COMMITTER_DATE=2026-12-07T11:05:30Z smg merge -q --no-ff -m merge side
lines 1 README.md; smc 11:30:00 by-hand
lines 40 lib/teammate.ex; smg add -A && GIT_AUTHOR_DATE=2026-12-07T11:45:00Z GIT_COMMITTER_DATE=2026-12-07T11:45:00Z smg -c user.name=t -c user.email=teammate@example.invalid commit -q -m "a teammate's commit, pulled in"
printf 'Verify command: `./bin/check-all`\n' > "$SMR/CLAUDE.local.md"
cp -R "$WTFIX/projects" "$SMG/projects"
for f in $(find "$SMG/projects" -name '*.jsonl'); do sed -i.bak "s#/fixture/wt#$SMR-wt#g" "$f" && rm "$f.bak"; done
GOUT="$(python3 "$ROOT/tools/story-metrics.py" --repo "$SMR" --projects-dir "$SMG/projects" "$WTS/story-29a-settings.org" "$WTS/story-29b-claim.org" "$WTS/story-29c-writes.org" 2>/dev/null)"
check "story-metrics Δ counts the story session's own commit by author time (rebased since), docs excluded" "$(echo "$GOUT" | sm_col story-29a 9)/$(echo "$GOUT" | sm_col story-29a 10)" "10/4"
check "story-metrics Δ leaves a merge out and reads test_*.py as test" "$(echo "$GOUT" | sm_col story-29b 9)/$(echo "$GOUT" | sm_col story-29b 10)" "7/5"
check "story-metrics Δ nets deletions and gives unclaimed commits of the repo's user to the outside row" "$(echo "$GOUT" | sm_col 'outside any story' 9)/$(echo "$GOUT" | sm_col 'outside any story' 10)" "-19/6"
check "story-metrics Δ total is the sum of the rows" "$(echo "$GOUT" | sm_col total 9)/$(echo "$GOUT" | sm_col total 10)" "-2/15"
check "story-metrics counts the declared Verify command as a test run" "$(echo "$GOUT" | sm_col story-29a 6)" 3
check "story-metrics outside row names its sessions and commits" "$(echo "$GOUT" | sm_col 'outside any story' 13)" "1 session, 2 commits"
rm -rf "$SMG"

echo "== run-batch driver =="
# Fixtures are bear-cub's weather-indicator PLAN and stories at real commits;
# test/run_batch_test.py names them. Its cases run the driver against a temp
# git copy with the Claude invocation stubbed.
if python3 "$ROOT/test/run_batch_test.py" >/dev/null 2>&1; then check "run-batch unit cases" 0 0; else check "run-batch unit cases (python3 test/run_batch_test.py)" 1 0; fi
RBFIX="$ROOT/test/fixtures/run-batch"
RBHOME="$(mktemp -d)"
rb_dry() { HOME="$RBHOME" python3 "$ROOT/tools/run-batch.py" --repo "$1" --dry-run 2>&1; }
check "run-batch dry-run refuses a closed batch"   "$(rb_dry "$RBFIX/closed" | grep -c 'refusing: no open batch')" 1
check "run-batch dry-run closed batch exits 1"     "$(rb_dry "$RBFIX/closed" >/dev/null; echo $?)" 1
RBOUT="$(rb_dry "$RBFIX/open")"
check "run-batch dry-run lists TODO stories in order" "$(echo "$RBOUT" | grep -o '^story-0[0-9]-[a-z-]*\.org' | tr '\n' ' ')" "story-04-shows-weather-flag.org story-05-kiosk-weather-row.org "
check "run-batch dry-run skips a ticked story's closeout" "$(echo "$RBOUT" | sed -n '/^story-04/,/^$/p' | grep -c '^  closeout *skip')" 1
check "run-batch dry-run first stage is update-design"  "$(echo "$RBOUT" | grep -c '^first stage: update-design (story-04-shows-weather-flag)$')" 1
rm -rf "$RBHOME"

echo "== Claude Design handoff standing (org-conventions, promote-design, superseded September design) =="
vc_section="$(awk '/^## Document chain & version control/{f=1;next} /^## /{f=0} f' "$ROOT/skills/org-conventions/SKILL.md")"
n="$(printf '%s\n' "$vc_section" | grep -c 'Claude Design handoff bundle.*Artifact canvas.*scratch' | tr -d ' ')"
check "org-conventions version-control section states handoff bundles and canvases are scratch" "$n" 1
n="$(printf '%s\n' "$vc_section" | grep -c 'provenance.*never as a dependency' | tr -d ' ')"
check "org-conventions version-control section: provenance, never a dependency" "$n" 1
n="$(grep -c '^6\. .*claude\.ai/' "$ROOT/skills/promote-design/SKILL.md" | tr -d ' ')"
check "promote-design step 6 scrubs claude.ai/ URLs" "$n" 1
n="$(grep -c '^Status: superseded.*2026-10-11-claude-design-step/' "$ROOT/docs/2026-09-20-claude-design-in-brainstorm-design.org" | tr -d ' ')"
check "September Claude Design doc Status reads superseded and names the initiative directory" "$n" 1

echo "== design-system re-sync at the gate (phase-close step, org-conventions gate-record field) =="
pc="$ROOT/skills/phase-close/SKILL.md"
n="$(grep -c '^[0-9]*\. .*Design system:.*STOP' "$pc" | tr -d ' ')"
check "phase-close has one numbered step gated on the Design system: line that STOPs" "$n" 1
resync_step="$(grep '^[0-9]*\. .*Design system:.*STOP' "$pc")"
gate_step="$(grep '^[0-9]*\. .*gate record on the batch heading' "$pc")"
r="${resync_step%%.*}"; g="${gate_step%%.*}"
check "phase-close re-sync step precedes the gate-record step" "$(( ${r:-0} > 0 && ${r:-0} < ${g:-0} ))" 1
n="$(printf '%s\n' "$resync_step" | grep -c 'never edits' | tr -d ' ')"
check "phase-close re-sync step never edits the design-system text" "$n" 1
n="$(printf '%s\n' "$resync_step" | grep -c -i 'user-stories.*Screens.*styling' | tr -d ' ')"
check "phase-close re-sync step cites user-stories' visual test" "$n" 1
n="$(printf '%s\n' "$resync_step" | grep -c 'skips the step without mention' | tr -d ' ')"
check "phase-close re-sync step is skipped silently without a visual story" "$n" 1
n="$(grep -c 'Never record a re-sync that did not run' "$pc" | tr -d ' ')"
check "phase-close never records a re-sync that did not run" "$n" 1
bg_section="$(awk '/^## Batches and gates/{f=1;next} /^## /{f=0} f' "$ROOT/skills/org-conventions/SKILL.md")"
n="$(printf '%s\n' "$bg_section" | grep -c 'Gate record format:.*re-sync outcome' | tr -d ' ')"
check "org-conventions gate-record format names the re-sync outcome field" "$n" 1
n="$(printf '%s\n' "$bg_section" | grep -c 're-synced, or deferred' | tr -d ' ')"
check "org-conventions re-sync field values: re-synced, or deferred with the reason" "$n" 1
n="$(printf '%s\n' "$bg_section" | grep -c -i 'only when .*step ran\|absent when the step did not run' | tr -d ' ')"
check "org-conventions re-sync field is present only when the step ran" "$n" 1

echo "== bear-cub read-through: the decided list's sources and the text the re-sync sends =="
cdp="$ROOT/skills/claude-design-prompt/SKILL.md"
step3="$(grep '^3\. ' "$cdp")"
n="$(printf '%s\n' "$step3" | grep -c 'docs/decisions.org`, and any further record CLAUDE.md names as binding for what the UI shows' | tr -d ' ')"
check "claude-design-prompt step 3 draws the decided list from decisions.org and any record CLAUDE.md names as binding" "$n" 1
n="$(printf '%s\n' "$step3" | grep -c "or the ruling's own heading when it carries none" | tr -d ' ')"
check "claude-design-prompt step 3 lists a ruling without a D-number by its heading" "$n" 1
n="$(printf '%s\n' "$resync_step" | grep -c 'not operator notes kept beside it' | tr -d ' ')"
check "phase-close re-sync step audits the text the command sends, not operator notes" "$n" 1

echo "== CLAUDE.md templates: Design system line and Workflow sentence (both templates, together) =="
ds_expected='Design system: <claude.ai/design project> via <re-sync command> (optional — if this project will ship a UI, establish a design system by running /design-sync, or point at an existing claude.ai/design design-system project, and fill this line; omit it when the project has no UI. Skills read this line: it enables the Claude Design prompt at the start of a design session and the re-sync step at the batch gate.)'
for t in mvp workgrade; do
  tpl="$ROOT/project-setup/CLAUDE.md.$t"
  n="$(grep -c '^Design system: ' "$tpl" | tr -d ' ')"
  check "CLAUDE.md.$t carries exactly one Design system: line" "$n" 1
  lr="$(grep -n '^Local review: ' "$tpl" | cut -d: -f1)"
  ds="$(grep -n '^Design system: ' "$tpl" | cut -d: -f1)"
  check "CLAUDE.md.$t Design system: line is the paragraph directly after Local review:" "$(( ${ds:-0} == ${lr:-0} + 2 ))" 1
  check "CLAUDE.md.$t Design system: line reads as the design's example" "$(grep '^Design system: ' "$tpl")" "$ds_expected"
  wf="$(awk '/^## Workflow/{f=1;next} /^## /{f=0} f' "$tpl")"
  n="$(printf '%s\n' "$wf" | grep -o 'When the repo declares a `Design system:` line[^.]*/workflow-kit:claude-design-prompt`[^.]*handoff[^.]*Superpowers visual companion[^.]*Claude Design\.' | wc -l | tr -d ' ')"
  check "CLAUDE.md.$t Workflow section has one conditional sentence opening the design session with the prompt skill" "$n" 1
  n="$(grep -c 'claude-design-prompt' "$tpl" | tr -d ' ')"
  check "CLAUDE.md.$t names the prompt skill only in that sentence" "$n" 1
done
ds_sentence() { awk '/^## Workflow/{f=1;next} /^## /{f=0} f' "$1" | grep -o 'When the repo declares a `Design system:` line[^.]*Claude Design\.'; }
check "Design system: line is identical in both templates" "$(grep '^Design system: ' "$ROOT/project-setup/CLAUDE.md.mvp")" "$(grep '^Design system: ' "$ROOT/project-setup/CLAUDE.md.workgrade")"
check "Workflow sentence is identical in both templates" "$(ds_sentence "$ROOT/project-setup/CLAUDE.md.mvp")" "$(ds_sentence "$ROOT/project-setup/CLAUDE.md.workgrade")"

echo "== create-prd hand-off and README name the prompt skill =="
cp="$ROOT/skills/create-prd/SKILL.md"
handoff="$(grep '^[0-9]*\. .*let'"'"'s design <initiative>' "$cp")"
n="$(printf '%s\n' "$handoff" | wc -l | tr -d ' ')"
check "create-prd has one numbered hand-off step (the one naming the design session)" "$n" 1
n="$(printf '%s\n' "$handoff" | grep -o 'If the repo declares a `Design system:` line[^.]*/workflow-kit:claude-design-prompt`' | wc -l | tr -d ' ')"
check "create-prd hand-off names the prompt skill as the design session's first act, conditional on the Design system: line" "$n" 1
n="$(printf '%s\n' "$handoff" | grep -c 'Without such a line, say nothing about it' | tr -d ' ')"
check "create-prd hand-off reads as before when the line is absent" "$n" 1
n="$(grep -c 'claude-design-prompt' "$cp" | tr -d ' ')"
check "create-prd names the prompt skill only in the hand-off" "$n" 1
n="$(printf '%s\n' "$handoff" | grep -c 'promote-design` follows the brainstorm, and refuses to run until `PRD.org` exists' | tr -d ' ')"
check "create-prd hand-off still ends on promote-design following the brainstorm" "$n" 1
h="$(grep -n '^[0-9]*\. .*let'"'"'s design <initiative>' "$cp" | cut -d: -f1)"
st="$(grep -n '^STOP\. You are done when the rename instruction and the hand-off have been given' "$cp" | cut -d: -f1)"
check "create-prd STOP boundary is unchanged and follows the hand-off step" "$(( ${st:-0} > ${h:-0} ))" 1
rd="$ROOT/README.org"
rows="$(awk '/^\* The pipeline/{f=1;next} /^\* /{f=0} f' "$rd" | grep '^| ')"
n="$(printf '%s\n' "$rows" | grep -c '=/workflow-kit:claude-design-prompt=' | tr -d ' ')"
check "README pipeline table has one row for the prompt skill" "$n" 1
prd_row="$(printf '%s\n' "$rows" | grep -n 'workflow-kit:create-prd=' | cut -d: -f1)"
cd_row="$(printf '%s\n' "$rows" | grep -n 'claude-design-prompt=' | cut -d: -f1)"
bs_row="$(printf '%s\n' "$rows" | grep -n '^| Design brainstorm' | cut -d: -f1)"
check "README pipeline row for the prompt skill sits between Idea → PRD and Design brainstorm" "$(( ${prd_row:-0} < ${cd_row:-0} && ${cd_row:-0} < ${bs_row:-0} ))" 1
n="$(printf '%s\n' "$rows" | grep '=/workflow-kit:claude-design-prompt=' | grep -c '=Design system:=' | tr -d ' ')"
check "README pipeline row for the prompt skill names the Design system: line" "$n" 1
run3="$(awk '/^\* A run, end to end/{f=1;next} /^\* /{f=0} f' "$rd" | grep '^3\. ')"
n="$(printf '%s\n' "$run3" | grep -o '=Design system:=[^.]*=/workflow-kit:claude-design-prompt=' | wc -l | tr -d ' ')"
check "README run step 3 names the prompt skill, conditional on the Design system: line" "$n" 1
n="$(printf '%s\n' "$run3" | grep -c 'No slash command exists for this stage' | tr -d ' ')"
check "README run step 3 no longer claims the stage has no slash command" "$n" 0
di="$(grep '^Design iteration ' "$rd")"
n="$(printf '%s\n' "$di" | grep -c '=/workflow-kit:claude-design-prompt=' | tr -d ' ')"
check "README design-iteration paragraph points at the prompt skill" "$n" 1
inst3="$(awk '/^\* Install \(plugin, recommended\)/{f=1;next} /^\* /{f=0} f' "$rd" | grep '^3\. ')"
n="$(printf '%s\n' "$inst3" | grep -c '=Design system:=' | tr -d ' ')"
check "README install step 3 carries a clause naming the Design system: line" "$n" 1
n="$(grep -c 'claude-design-prompt' "$rd" | tr -d ' ')"
check "README names the prompt skill in exactly the table row, run step 3 and the design-iteration paragraph" "$n" 3

echo "== Design system: line is read like the other kit declarations (CLAUDE.local.md, else CLAUDE.md) =="
oc_decl="$(grep '^The `Verify command:` line' "$ROOT/skills/org-conventions/SKILL.md")"
n="$(printf '%s\n' "$oc_decl" | grep -c 'the `Local review:` line and the `Design system:` line are each read from the repo'"'"'s CLAUDE.local.md, else its CLAUDE.md' | tr -d ' ')"
check "org-conventions reads the Design system: line from CLAUDE.local.md, else CLAUDE.md" "$n" 1
n="$(printf '%s\n' "$oc_decl" | grep -c 'no `Design system:` means the repo has not declared a design system' | tr -d ' ')"
check "org-conventions: no Design system: line means no declared design system" "$n" 1
n="$(printf '%s\n' "$oc_decl" | grep -c 'these four declarations live in' | tr -d ' ')"
check "org-conventions counts four per-person declarations" "$n" 1
n="$(grep '^1\. ' "$cdp" | grep -c '`Design system:` line, read from its CLAUDE.local.md, else its CLAUDE.md (per org-conventions)' | tr -d ' ')"
check "claude-design-prompt step 1 reads the Design system: line from CLAUDE.local.md, else CLAUDE.md" "$n" 1
n="$(printf '%s\n' "$step3" | grep -c 'the `Local review:` line (CLAUDE.local.md, else CLAUDE.md)' | tr -d ' ')"
check "claude-design-prompt step 3 reads the Local review: line from CLAUDE.local.md, else CLAUDE.md" "$n" 1
n="$(printf '%s\n' "$resync_step" | grep -c '`Design system:` line, read from its CLAUDE.local.md, else its CLAUDE.md (per org-conventions)' | tr -d ' ')"
check "phase-close re-sync step reads the Design system: line from CLAUDE.local.md, else CLAUDE.md" "$n" 1
n="$(grep -rc "CLAUDE.md declares a .Design system:. line\|CLAUDE.md carries a .Design system:. line" "$ROOT/skills" "$ROOT/project-setup" "$ROOT/README.org" | awk -F: '{s+=$NF} END {print s+0}')"
check "no skill, template or README text reads the Design system: line from CLAUDE.md alone" "$n" 0
n="$(grep -c '=Verify command:=, =Local review:= and =Design system:= lines are read the same way' "$rd" | tr -d ' ')"
check "README reads the Design system: line the same way as Verify command: and Local review:" "$n" 1
n="$(printf '%s\n' "$inst3" | grep -c '=Local review:= and =Design system:= lines in an uncommitted =CLAUDE.local.md=' | tr -d ' ')"
check "README install step 3 puts the Design system: line in CLAUDE.local.md in a shared repo" "$n" 1
for t in mvp workgrade; do
  n="$(grep -c 'this section and the `Verify command:`, `Local review:` and `Design system:` lines below go in your uncommitted CLAUDE.local.md instead' "$ROOT/project-setup/CLAUDE.md.$t" | tr -d ' ')"
  check "CLAUDE.md.$t shared-repo sentence names the Design system: line" "$n" 1
done

echo "== no 'Changelog' stragglers in skills/templates/project-setup =="
strays="$(grep -rl -e Changelog -e changelog "$ROOT/skills" "$ROOT/templates" "$ROOT/project-setup" 2>/dev/null | wc -l | tr -d ' ')"
check "no Changelog/changelog strings" "$strays" 0

echo "== no '%Z' timestamp stragglers in skills/templates =="
strays="$(grep -rl -- '%Z' "$ROOT/skills" "$ROOT/templates" 2>/dev/null | wc -l | tr -d ' ')"
check "no %Z strings" "$strays" 0

echo
echo "passed: $PASS  failed: $FAIL"
[ "$FAIL" -eq 0 ] || exit 1
