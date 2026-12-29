#!/usr/bin/env python3
"""story-metrics — per-story session metrics from Claude Code transcripts.

Reads the JSONL session transcripts Claude Code keeps under
~/.claude/projects/, keeps the sessions whose recorded working directory is
this repo or a worktree of it, attributes each to the story its prompts name,
and prints an org table (one row per story, a row for work outside any story,
a totals row) followed by a per-story event timeline for the phase-close
session to write observations from.

Usage:
  story-metrics.py [--repo PATH] [--projects-dir DIR] [--no-git] STORY...

STORY is a story file path or basename (story-03-archive-replaces-delete.org).
Sessions are matched on the full story stem — number and slug — so a repo with
several initiatives does not fold same-numbered stories from earlier chains into
this batch's rows. Attribution is heuristic: a session belongs to the
story named in its user prompts (first one wins); a session whose prompts name
no story falls back to the first story its tool calls reference, but only if it
ran story-closeout, whose subject is one story. A session that only read a
story file, a TDD run among them (a whole-branch review that reads every story
it fixes), a user-stories run, or a design-time update-design pass is
attributed to none of them; between the batch's first and last story session
it goes to the outside-any-story row. Sessions that touch several stories are
flagged in the Note column.

A session's work from the gate on belongs to no story. The gate starts at the
session's first phase-close invocation after its last story-closeout, so a story
built and closed out in the session of a gate that stopped keeps its row. An
update-design pass in a later session is likewise no story's when a gate ran
this script between it and the last close-out. A gate that stopped, and was
followed by another story of the batch, counts as outside any story.

Minutes leave out waits on the human, which have their own column: from a
session's last output to the human's next prompt, and from a question dialog to
its answer. A wait counts there whole, a night included. Verifier minutes are
read from each dispatch's own transcript, without its idle gaps, and name the
share spent running tests; a dispatch with no transcript on this machine counts
its wall time and no test share.

Commits are given to the session whose `git commit` call (its own or a
subagent's) last preceded the commit's author time, within 15 minutes; merges
are skipped, so each commit is counted once and a merge's whole-branch diff
not at all. A commit in the batch's range that no story's session made goes
to the outside row.

A session whose working directory no longer exists (a worktree removed after
the merge) counts as the repo's when one of its sessions names a batch story
by its initiative path, relative or under that directory; pass story file
paths, not bare stems, for this to apply.
Python 3 standard library only.
"""
import argparse
import bisect
import datetime as dt
import functools
import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

IDLE_GAP = 600  # seconds; gaps longer than this are not active time
COMMIT_LAG = 900  # seconds; a commit this long after a git commit call is not its
# a test runner at command position: line start or after ; & | ( or a backtick,
# past any VAR=value prefixes
TEST_RE = re.compile(
    r"(?:^|[\n;&|(`])\s*(?:\w+=\S*\s+)*(?:"
    r"mix\s+(?:test|precommit|check)|cargo\s+(?:test|nextest)|(?:python3?\s+-m\s+)?pytest|python3?\s+-m\s+unittest"
    r"|go\s+test|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test|bats|\S*emacs\b[^\n;&|]*ert-run-tests"
    r"|make\b[^\n;&|]*?\s(?:test|check)[\w-]*)\b")
GIT_COMMIT_RE = re.compile(r"\bgit\b(?:\s+-[cC]\s+\S+)*\s+commit\b")
# the stem stops before any extension, so "story-16-x.org." is story-16-x
STORY_RE = re.compile(r"stories/(story-(\d+[a-z]?)-[a-z][\w-]*)")
OUTSIDE = "outside any story"
GATE = "#gate"  # suffix of the session part that starts at its phase-close
PHASE_SKILLS = {
    "superpowers:test-driven-development": "implement",
    "workflow-kit:story-closeout": "closeout",
    "story-closeout": "closeout",
    "workflow-kit:update-design": "update-design",
    "update-design": "update-design",
}
PHASES = ("implement", "closeout", "update-design")


def parse_ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


@functools.lru_cache(maxsize=None)
def main_checkout(path):
    """The main checkout of the git worktree at path, or None when path is not
    a worktree (a removed one included)."""
    if not os.path.isdir(path):
        return None
    r = subprocess.run(["git", "-C", path, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"],
                       capture_output=True, text=True)
    if r.returncode:
        return None
    git_dir, common = r.stdout.split("\n")[:2]
    if os.path.realpath(git_dir) == os.path.realpath(common):
        return None
    return os.path.dirname(common)


def same_repo(cwd, repo):
    """True when a session ran in repo or in a worktree of it. A claude
    --worktree worktree sits under repo/.claude/worktrees/, which still matches
    after it is removed; any other worktree matches while it exists (a removed
    one is found by names_story_under)."""
    def eq(x, y):
        x, y = os.path.realpath(x), os.path.realpath(y)
        return x == y or x.lower() == y.lower()
    if eq(cwd, repo):
        return True
    parent, name = os.path.split(os.path.normpath(cwd))
    if name and eq(parent, os.path.join(repo, ".claude", "worktrees")):
        return True
    main = main_checkout(cwd)
    return bool(main) and eq(main, repo)


def initiative_path(arg):
    """<initiative>/stories/<stem> for a story file path, or None for a bare
    stem: the needle a removed worktree's sessions are searched for."""
    m = re.search(r"([^/]+/stories/story-[^/]+?)(?:\.org)?$", arg)
    return m.group(1) if m else None


PATH_STOP = set(" \t\n\"'`@[(<>=,;:")


def names_story_under(path, cwd, needles):
    """True when the session at path names one of needles relative to its
    working directory or by an absolute path under it. An absolute path
    elsewhere (another repo's session reading this repo's stories) does not
    count."""
    with open(path) as f:
        raw = f.read()
    if not any(n in raw for n in needles):
        return False
    root = cwd.rstrip("/") + "/"
    for e in load_session(path):
        for text in strings(e):
            for n in needles:
                for m in re.finditer(re.escape(n), text):
                    i = m.start()
                    while i and text[i - 1] not in PATH_STOP:
                        i -= 1
                    prefix = text[i:m.start()]
                    if not prefix.startswith(("/", "~")) or os.path.expanduser(prefix).startswith(root):
                        return True
    return False


def strings(e):
    """The prompt text and tool-call input strings of an event."""
    m = e.get("message") or {}
    if e["type"] == "user" and isinstance(m.get("content"), str):
        yield m["content"]
    for tu in tool_uses(e):
        stack = [tu.get("input", {})]
        while stack:
            v = stack.pop()
            if isinstance(v, str):
                yield v
            elif isinstance(v, dict):
                stack.extend(v.values())
            elif isinstance(v, list):
                stack.extend(v)


def verify_command(repo):
    """The repo's declared Verify command: CLAUDE.local.md, else CLAUDE.md, in
    the main checkout. A backticked command is taken from its backticks."""
    for root in filter(None, (main_checkout(repo), repo)):
        for name in ("CLAUDE.local.md", "CLAUDE.md"):
            try:
                with open(os.path.join(root, name)) as f:
                    for line in f:
                        if line.startswith("Verify command:"):
                            rest = line.split(":", 1)[1].strip()
                            tick = re.match(r"`([^`]+)`", rest)
                            return " ".join((tick.group(1) if tick else rest).split()) or None
            except OSError:
                continue
    return None


def session_cwd(path):
    with open(path) as f:
        for _ in range(20):
            line = f.readline()
            if not line:
                break
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("cwd"):
                return e["cwd"]
    return None


def load_session(path):
    events = []
    with open(path) as f:
        for line in f:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("timestamp"):
                # every timestamped entry counts toward activity gaps; only
                # user/assistant entries carry content the analysis reads
                e["_t"] = parse_ts(e["timestamp"])
                e.setdefault("type", "other")
                events.append(e)
    return events


def story_key(name):
    """story-NN-slug: the file stem, which is unique per initiative."""
    base = os.path.basename(name)
    return base[:-4] if base.endswith(".org") else base


def short(key):
    """story-NN or story-NNa, the table label; the full stem stays the
    attribution key."""
    m = re.match(r"(story-\d+[a-z]?)(?=-)", key)
    return m.group(1) if m else key


def story_order(key):
    """Sort key: number, then letter, so 29a, 29b, 29c precede 30."""
    m = re.match(r"story-(\d+)([a-z]?)", key)
    return (int(m.group(1)), m.group(2), key) if m else (float("inf"), "", key)


def stories_in(e):
    """(prompt_refs, tool_refs) story keys named by this event."""
    m = e.get("message") or {}
    prompt, tool = [], []
    if e["type"] == "user" and isinstance(m.get("content"), str) and not m["content"].startswith("<"):
        prompt = [n for n, _ in STORY_RE.findall(m["content"])]
    if e["type"] == "assistant":
        for c in m.get("content") or []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                tool += [n for n, _ in STORY_RE.findall(json.dumps(c.get("input", {})))]
    return prompt, tool


SLASH_RE = re.compile(r"Base directory for this skill: \S*/skills/([\w-]+)")
CMD_RE = re.compile(r"<command-name>/(?:[\w-]+:)?([\w-]+)</command-name>")


def slash_skill(e):
    """Skill name when the user invoked a skill directly, else None."""
    m = e.get("message") or {}
    if e["type"] != "user":
        return None
    c = m.get("content")
    if isinstance(c, list):
        for blk in c:
            if isinstance(blk, dict) and blk.get("type") == "text":
                hit = SLASH_RE.match(blk.get("text", ""))
                if hit:
                    return hit.group(1)
    elif isinstance(c, str):
        hit = CMD_RE.search(c)
        if hit:
            return hit.group(1)
    return None


def invoked(e):
    """Names of the skills this event invokes, by slash command or Skill call."""
    sk = slash_skill(e)
    return [sk] if sk else [tu.get("input", {}).get("skill") or "" for tu in tool_uses(e) if tu["name"] == "Skill"]


def gate_index(events):
    """Index of the event the session's gate starts at: its first phase-close
    after its last story-closeout. None when it ran no such gate."""
    at = None
    for i, e in enumerate(events):
        for name in invoked(e):
            if phase_of(name) == "closeout":
                at = None
            elif name.split(":")[-1] == "phase-close" and at is None:
                at = i
    return at


def metrics_runs(events):
    """Times these events ran this script, which a gate does once it has written
    its record."""
    return [e["_t"] for e in events for tu in tool_uses(e)
            if tu["name"] == "Bash" and "story-metrics.py" in tu.get("input", {}).get("command", "")]


def is_prompt(e):
    """True for a message the human (or the batch driver) sent, not a tool
    result, a notification, or text the harness put in."""
    if e["type"] != "user" or e.get("isMeta"):
        return False
    c = (e.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return False
        c = next((b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"), "")
    return isinstance(c, str) and not c.startswith(
        ("<task-notification>", "<local-command-", "<system-reminder>", "[Request interrupted", "Base directory for this skill:"))


def mark_waits(events):
    """Mark one session's waits on the human: each event inside a wait gets
    _wait, the wait's start, and the event that ends it _waited, its seconds.
    Done per session, since a row's events mix sessions that may overlap."""
    last = None   # index of the session's last output
    asked = {}    # AskUserQuestion id -> index of the call
    for i, e in enumerate(events):
        start = None
        if is_prompt(e):
            start = last
        elif e["type"] == "user" and isinstance((e.get("message") or {}).get("content"), list):
            for b in e["message"]["content"]:
                if isinstance(b, dict) and b.get("tool_use_id") in asked:
                    start = asked.pop(b["tool_use_id"])
        if start is not None:
            t0 = events[start]["_t"]
            e["_waited"] = max(0, (e["_t"] - t0).total_seconds())
            for x in events[start + 1:i + 1]:
                x["_wait"] = t0
        for tu in tool_uses(e):
            if tu["name"] == "AskUserQuestion":
                asked[tu["id"]] = i
        if e["type"] in ("assistant", "user"):
            last = i


def is_test_run(cmd, verify):
    return bool(TEST_RE.search(cmd) or (verify and verify in " ".join(cmd.split())))


def verifier_times(path, verify):
    """{dispatch's tool_use id: (minutes in ms, test-run ms)} from the
    transcripts of a session's subagents. An idle gap is left out unless a tool
    call was running through it."""
    times = {}
    for meta in glob.glob(os.path.join(glob.escape(path[:-len(".jsonl")]), "subagents", "*.meta.json")):
        try:
            with open(meta) as f:
                tid = json.load(f).get("toolUseId")
            events = load_session(meta[:-len(".meta.json")] + ".jsonl")
        except (OSError, ValueError, AttributeError):
            continue
        if not tid or not events:
            continue
        active = tests = 0.0
        running = {}  # tool_use id -> is a test run
        prev = events[0]["_t"]
        for e in sorted(events, key=lambda e: e["_t"]):
            gap = (e["_t"] - prev).total_seconds()
            if gap < IDLE_GAP or running:
                active += gap
                tests += gap if any(running.values()) else 0
            prev = e["_t"]
            for tu in tool_uses(e):
                running[tu["id"]] = tu["name"] == "Bash" and is_test_run(tu.get("input", {}).get("command", ""), verify)
            content = (e.get("message") or {}).get("content")
            for b in content if e["type"] == "user" and isinstance(content, list) else []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    running.pop(b.get("tool_use_id"), None)
        times[tid] = (active * 1000, tests * 1000)
    return times


def phase_of(skill):
    return PHASE_SKILLS.get(skill) or PHASE_SKILLS.get((skill or "").split(":")[-1])


def tool_uses(e):
    m = e.get("message") or {}
    if e["type"] != "assistant":
        return
    for c in m.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "tool_use":
            yield c


def analyse(events, verify=None, audits=None):
    """Return metrics and timeline for one story from its (sorted) events.
    audits maps a dispatch to its verifier_times."""
    phase = "implement"
    starts = {}
    active = defaultdict(float)
    out_tokens = 0
    tests = 0
    verifier = {"count": 0, "ms": 0, "tests": 0}
    human = 0.0
    models = defaultdict(list)  # phase -> "model effort" of its replies, in order
    pending = {}  # tool_use id -> (description, dispatch time), for completions
    timeline = []
    prev_t = None
    for e in events:
        t = e["_t"]
        m = e.get("message") or {}
        sk = slash_skill(e)
        if sk:
            p = phase_of(sk)
            if p and p not in starts:
                phase = p
                starts[p] = t
            # the skill text also follows a model-invoked Skill call, and a
            # slash command yields both a <command-name> marker and the text:
            # record one timeline entry per skill per two minutes
            recent = [l for tt, l in timeline if l.startswith("skill ") and sk in l and (t - tt).total_seconds() < 120]
            if not recent:
                timeline.append((t, f"skill {sk} (slash)"))
        for tu in tool_uses(e):
            name, inp = tu["name"], tu.get("input", {})
            if name == "Skill":
                p = phase_of(inp.get("skill"))
                if p and p not in starts:
                    phase = p
                    starts[p] = t
                    timeline.append((t, f"skill {inp.get('skill')}"))
            elif name == "Agent":
                desc = inp.get("description") or ""
                st = inp.get("subagent_type") or ""
                pending[tu["id"]] = (desc, t, bool(inp.get("run_in_background")))
                if "verifier" in st or "verif" in desc.lower():
                    verifier["count"] += 1
                timeline.append((t, f"agent {st}: {desc}"))
            elif name == "AskUserQuestion":
                q = (inp.get("questions") or [{}])[0].get("question", "")
                timeline.append((t, f"question: {q[:100]}"))
            elif name == "Bash":
                cmd = inp.get("command", "")
                if is_test_run(cmd, verify):
                    tests += 1
                if "git commit" in cmd:
                    timeline.append((t, "commit"))
        if e["type"] == "assistant":
            out_tokens += (m.get("usage") or {}).get("output_tokens", 0) or 0
            model = m.get("model") or ""
            if model and model != "<synthetic>":
                ran = f"{model.split('claude-')[-1]} {e.get('effort') or ''}".strip()
                if ran not in models[phase]:
                    models[phase].append(ran)
        def finish(tid, ms):
            if tid not in pending:
                return  # a repeat notification for a dispatch already completed
            desc, t0, _ = pending.pop(tid)
            if ms is None:
                ms = int((t - t0).total_seconds() * 1000)  # wall time since dispatch
            if "verif" in desc.lower():
                ms, tests_ms = (audits or {}).get(tid, (ms, 0))
                verifier["ms"] += ms
                verifier["tests"] += tests_ms
            timeline.append((t, f"done ({ms/60000:.1f} min): {desc}"))

        def notified(c):
            tid = re.search(r"<tool-use-id>([^<]+)", c)
            d = re.search(r"<duration_ms>(\d+)", c)
            finish(tid.group(1) if tid else "", int(d.group(1)) if d else None)

        if e["type"] == "user" and isinstance(m.get("content"), list):
            # a foreground agent returns as a tool_result, timed by the entry's
            # toolUseResult when it carries one and by wall time otherwise; a
            # background dispatch's tool_result is only the launch
            # acknowledgement, and its task-notification completes it. A
            # dispatch is background when its input asks for it or when the
            # acknowledgement says it was launched async — the harness can
            # background an agent whose input carries no flag
            for blk in m["content"]:
                if isinstance(blk, dict) and blk.get("type") == "tool_result" and blk.get("tool_use_id") in pending:
                    tur = e.get("toolUseResult")
                    tur = tur if isinstance(tur, dict) else {}
                    if pending[blk["tool_use_id"]][2] or tur.get("isAsync") or tur.get("status") == "async_launched":
                        continue
                    ms = tur.get("totalDurationMs")
                    finish(blk["tool_use_id"], int(ms) if ms is not None else None)
        if e["type"] == "user" and isinstance(m.get("content"), str) and not e.get("isMeta"):
            c = m["content"]
            if c.startswith("<task-notification>"):
                notified(c)
            elif not c.startswith("<"):
                timeline.append((t, f"user: {c[:90]!r}"))
        # a task-notification can instead arrive as a queued_command attachment
        # (the queue-operation entries carrying the same text are skipped: a
        # dequeue can land minutes after the completion)
        att = e.get("attachment") if e["type"] == "attachment" else None
        if isinstance(att, dict) and att.get("type") == "queued_command" and str(att.get("prompt", "")).startswith("<task-notification>"):
            notified(att["prompt"])
        if prev_t is not None:
            gap = (t - prev_t).total_seconds()
            if 0 <= gap < IDLE_GAP:
                # the part of the gap that was a wait on the human is not work
                waited = (t - max(prev_t, e["_wait"])).total_seconds() if "_wait" in e else 0
                active[phase] += gap - waited
        human += e.get("_waited", 0)
        prev_t = t
    return {
        "active": {p: active[p] / 60 for p in PHASES},
        "tests": tests,
        "verifier": verifier,
        "out_tokens": out_tokens,
        "human": human / 60,
        "ran_on": ran_on(models),
        "timeline": timeline,
    }


def ran_on(models):
    """What the stages ran on, one entry when every stage agrees."""
    label = {"implement": "impl"}
    each = [(label.get(p, p), ", ".join(models[p])) for p in PHASES if models.get(p)]
    groups = {}  # what ran -> the stages it ran, in stage order
    for p, m in each:
        groups.setdefault(m, []).append(p)
    if len(groups) == 1:
        return each[0][1]
    return "; ".join(f"{', '.join(ps)} {m}" for m, ps in groups.items())


def fmt_verifier(count, ms, tests):
    return f"{count:.0f}({ms/60000:.1f}m" + (f", {tests/60000:.1f}m tests)" if tests else ")")


TEST_DIRS = {"test", "tests", "spec", "__tests__"}
TEST_FILE_RE = re.compile(r"^test_.*\.py$|[-_.](?:test|spec)\.[^/]+$")


def is_test_path(path):
    """test/, tests/ or spec/ anywhere in the path, or a test-named file:
    *_test.*, *-test.*, *.test.*, *_spec.*, test_*.py."""
    parts = path.replace("{", "/").replace("}", "/").split("/")
    return bool(TEST_DIRS & set(parts[:-1]) or TEST_FILE_RE.search(parts[-1]))


def commit_calls(path):
    """Times of the git commit Bash calls a session made, its subagents'
    included (they sit in <session>/subagents/)."""
    files = [path] + sorted(glob.glob(os.path.join(path[:-6], "subagents", "*.jsonl")))
    times = []
    for fp in files:
        with open(fp) as f:
            for line in f:
                if "commit" not in line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not e.get("timestamp"):
                    continue
                e.setdefault("type", "other")
                if any(tu["name"] == "Bash" and GIT_COMMIT_RE.search(tu.get("input", {}).get("command", ""))
                       for tu in tool_uses(e)):
                    times.append(parse_ts(e["timestamp"]).timestamp())
    return times


def git_delta(repo, span, calls, owner_of):
    """{row: (code, test)} net lines for the non-merge commits authored inside
    span. A commit belongs to the session whose git commit call last preceded
    it (a call stamped up to 10 s after the author time included, since an
    entry is stamped once its message is written), within COMMIT_LAG; its row
    is owner_of(session). A commit no session claims is the outside row's when
    the repo's user.email authored it, so a teammate's commit pulled into a
    shared repo is not counted. None when git fails."""
    a, b = (t.timestamp() for t in span)
    me = subprocess.run(["git", "-C", repo, "config", "user.email"], capture_output=True, text=True).stdout.strip()
    try:
        out = subprocess.run(
            ["git", "-C", repo, "log", "--no-merges", "--numstat", "--format=@%H %at %ae",
             f"--since={dt.datetime.fromtimestamp(a - 86400, dt.timezone.utc).isoformat()}"],
            capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    calls = sorted(calls)  # (time, session path)
    times = [t for t, _ in calls]
    delta = defaultdict(lambda: [0, 0, 0])  # row -> [code, test, commits]
    row = None
    for line in out.splitlines():
        if line.startswith("@"):
            _, at, email = (line.split() + [""])[:3]
            at = int(at)
            row = None
            if a <= at <= b:
                i = bisect.bisect_right(times, at + 10) - 1
                if i >= 0 and at - times[i] <= COMMIT_LAG:
                    row = owner_of(calls[i][1])
                elif not me or email.lower() == me.lower():
                    row = OUTSIDE
                if row is not None:
                    delta[row][2] += 1
            continue
        parts = line.split("\t")
        if row is None or len(parts) != 3 or parts[0] == "-":
            continue
        add, rm, path = int(parts[0]), int(parts[1]), parts[2]
        if path.startswith("docs/"):
            continue
        delta[row][1 if is_test_path(path) else 0] += add - rm
    return delta


def fmt_k(n):
    return f"{n/1000:.1f}k"


def find_sessions(projects_dir, repo, needles):
    """Transcripts of sessions that ran in repo or a worktree of it, a removed
    worktree included when one of its sessions names a batch story under it."""
    by_cwd = defaultdict(list)
    for d in sorted(os.listdir(projects_dir)) if os.path.isdir(projects_dir) else []:
        dd = os.path.join(projects_dir, d)
        if not os.path.isdir(dd):
            continue
        for fn in sorted(os.listdir(dd)):
            if fn.endswith(".jsonl"):
                path = os.path.join(dd, fn)
                cwd = session_cwd(path)
                if cwd:
                    by_cwd[cwd].append(path)
    sessions = []
    for cwd, paths in by_cwd.items():
        if same_repo(cwd, repo) or (needles and not os.path.isdir(cwd)
                                    and any(names_story_under(p, cwd, needles) for p in paths)):
            sessions += paths
    return sorted(sessions)


FOOTNOTE = (
    "Minutes are active time (idle gaps over 10 min and waits on the human excluded). Test runs count the repo's declared Verify command and common"
    " test runners in the sessions' own Bash calls, not a verifier's. Verifier is dispatch count (total minutes, and how many of them were test runs), idle gaps excluded where the"
    " verifier's own transcript is on this machine. Human wait is from a session's last output or question to the human's reply,"
    " nights included. Ran on is the model and effort of the sessions' own replies, per stage where stages differ; the commit turn counts as update-design."
    " Δ is net lines (added minus deleted) in the non-merge commits the row's sessions made, each commit counted once:"
    " a commit is the session's whose git commit call last preceded it. docs/ is excluded, and test/, tests/, spec/,"
    " *_test.*, *-test.*, *.test.* and test_*.py count as Δtest. The outside-any-story row holds the sessions that"
    " named no story and the commits no story's session made, between the batch's first and last story session; the"
    " total includes it. A session's work from its phase-close on is in no story's row. Note lists other story files the sessions referenced — reads count, so it is not evidence of edits.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stories", nargs="+")
    ap.add_argument("--repo", default=os.getcwd())
    ap.add_argument("--projects-dir", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--no-git", action="store_true", help="skip commit line deltas")
    ap.add_argument("--list-sessions", action="store_true", help="print session -> story attribution and exit")
    args = ap.parse_args()

    keys = sorted({story_key(s) for s in args.stories}, key=story_order)
    needles = sorted(filter(None, (initiative_path(s) for s in args.stories)))
    sessions = find_sessions(args.projects_dir, args.repo, needles)

    # a session is split where its gate starts: the part before keeps the
    # session's path as its key, the part from there on gets GATE appended
    events_of = {}                 # session part -> events
    owner = {}                     # session part -> story key, or None
    gate_start = {}                # session path -> time its gate starts
    gated = []                     # times a gate ran this script
    flagged = defaultdict(set)     # key -> other stories seen in the same session
    orphan_updates = []            # (start, path) of update-design-only sessions
    for path in sessions:
        events = load_session(path)
        if not events:
            continue
        mark_waits(events)
        cut = gate_index(events)
        if cut is not None:
            gate_start[path] = events[cut]["_t"]
            gated += metrics_runs(events[cut:])
            events_of[path + GATE], owner[path + GATE] = events[cut:], None
            events = events[:cut]
            if not events:
                continue
        events_of[path] = events
        prompt_refs, tool_refs = [], []
        phases_run = set()
        for e in events:
            pr, tr = stories_in(e)
            prompt_refs += [k for k in pr if k not in prompt_refs]
            tool_refs += [k for k in tr if k not in tool_refs]
            phases_run |= {phase_of(n) for n in invoked(e)} - {None}
        # a story-closeout run is about one story, so the story it reads is its
        # own; a TDD run that only read a story file (a whole-branch review
        # reading what it fixes) is not that story's work
        refs = prompt_refs or (tool_refs if "closeout" in phases_run else [])
        owner[path] = refs[0] if refs else None
        if not refs:
            if "update-design" in phases_run:
                # standalone update-design pass: scope is the most recently
                # closed-out story, per the skill's own definition
                orphan_updates.append((events[0]["_t"], path))
            continue
        if args.list_sessions:
            print(f"{os.path.basename(path)[:8]}  {events[0]['_t']:%m-%d %H:%M}→{events[-1]['_t']:%H:%M}  {len(events):5} events  owner {owner[path]}  prompts {prompt_refs}  tools {tool_refs[:6]}")
        for other in prompt_refs[1:] + tool_refs:
            if other != owner[path]:
                flagged[owner[path]].add(other)

    closeouts = {}  # key -> time of the latest closeout invocation
    for path, k in owner.items():
        if k is None:
            continue
        for e in events_of[path]:
            if any(phase_of(n) == "closeout" for n in invoked(e)):
                closeouts[k] = max(closeouts.get(k, e["_t"]), e["_t"])
    for start, path in orphan_updates:
        prior = [(t, k) for k, t in closeouts.items() if t <= start]
        if prior and not any(max(prior)[0] < g < start for g in gated):
            owner[path] = max(prior)[1]
            if args.list_sessions:
                print(f"{'':8}  standalone update-design {start:%m-%d %H:%M} attributed to {owner[path]} (most recent close-out)")

    batch = [p for p, k in owner.items() if k in keys]
    span = (min(events_of[p][0]["_t"] for p in batch), max(events_of[p][-1]["_t"] for p in batch)) if batch else None
    outside = [p for p, k in owner.items() if k is None and span and span[0] <= events_of[p][0]["_t"] <= span[1]]
    if args.list_sessions:
        for p in outside:
            evs = events_of[p]
            print(f"{os.path.basename(p)[:8]}  {evs[0]['_t']:%m-%d %H:%M}→{evs[-1]['_t']:%H:%M}  {len(evs):5} events  owner none ({OUTSIDE})")
        return 0

    delta = None
    if span and not args.no_git:
        calls = [(t, p + GATE if p in gate_start and t >= gate_start[p].timestamp() else p)
                 for p in sessions for t in commit_calls(p)]
        delta = git_delta(args.repo, span, calls,
                          lambda p: owner[p] if owner.get(p) in keys else (OUTSIDE if owner.get(p) is None else None))
    verify = verify_command(args.repo)

    rows = []
    totals = defaultdict(float)
    timelines = {}

    def row(label, k, paths, note):
        events = sorted((e for p in paths for e in events_of[p]), key=lambda e: e["_t"])
        audits = {}
        for p in {p.removesuffix(GATE) for p in paths}:
            audits.update(verifier_times(p, verify))
        r = analyse(events, verify, audits)
        code, test = (delta[k][0], delta[k][1]) if delta is not None else ("-", "-")
        v = r["verifier"]
        rows.append(
            f"| {label} | {r['active']['implement']:.0f} | {r['active']['closeout']:.0f} | {r['active']['update-design']:.0f}"
            f" | {r['tests']} | {fmt_verifier(v['count'], v['ms'], v['tests'])} | {fmt_k(r['out_tokens'])} | {code} | {test}"
            f" | {r['human']:.0f} | {r['ran_on']} | {note} |")
        for p in PHASES:
            totals[p] += r["active"][p]
        totals["tests"] += r["tests"]
        totals["vcount"] += v["count"]
        totals["vms"] += v["ms"]
        totals["vtests"] += v["tests"]
        totals["human"] += r["human"]
        totals["tok"] += r["out_tokens"]
        if delta is not None:
            totals["code"] += code
            totals["test"] += test
        return r["timeline"]

    for k in keys:
        paths = [p for p in batch if owner[p] == k]
        if not paths:
            rows.append(f"| {short(k)} | - | - | - | - | - | - | - | - | - | - | no transcript on this machine |")
            continue
        others = sorted({short(o) for o in flagged[k]}, key=story_order)
        timelines[k] = row(short(k), k, paths, f"also read {', '.join(others)}" if others else "")
    commits = delta[OUTSIDE][2] if delta is not None and OUTSIDE in delta else 0
    if outside or commits:
        n = len({p.removesuffix(GATE) for p in outside})
        note = f"{n} session{'s' if n != 1 else ''}" + (f", {commits} commit{'s' if commits != 1 else ''}" if delta is not None else "")
        tl = row(OUTSIDE, OUTSIDE, outside, note)
        tl += [(events_of[p][0]["_t"], f"session {os.path.basename(p)[:8]} starts") for p in outside]
        timelines[OUTSIDE] = sorted(tl, key=lambda x: x[0])

    print("| Story | Impl min | Closeout min | Update-design min | Test runs | Verifier | Out tokens | Δcode | Δtest | Human wait min | Ran on | Note |")
    print("|-------+----------+--------------+-------------------+-----------+----------+------------+-------+-------+----------------+--------+------|")
    for r in rows:
        print(r)
    print(f"| total | {totals['implement']:.0f} | {totals['closeout']:.0f} | {totals['update-design']:.0f} | {totals['tests']:.0f}"
          f" | {fmt_verifier(totals['vcount'], totals['vms'], totals['vtests'])} | {fmt_k(totals['tok'])}"
          f" | {'-' if delta is None else int(totals['code'])} | {'-' if delta is None else int(totals['test'])} | {totals['human']:.0f} | | |")
    print()
    print(FOOTNOTE)
    print()
    print("Timeline (for writing observations — not for pasting into retro.org):")
    for k in keys + [OUTSIDE]:
        if k not in timelines:
            continue
        print(f"\n{k}")
        for t, line in timelines[k]:
            print(f"  {t:%m-%d %H:%M}  {line}")


if __name__ == "__main__":
    sys.exit(main())
