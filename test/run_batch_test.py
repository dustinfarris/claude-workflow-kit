#!/usr/bin/env python3
"""Tests for tools/run-batch.py, run by test/hooks_test.sh.

Fixtures under test/fixtures/run-batch/ are copied from bear-cub's
weather-indicator chain, never hand-built:
  closed/…/PLAN.org            355a69b  (Batch 1 with its gate record)
  open/…/PLAN.org              fb02740  (Stories 01–03 DONE, 04–05 TODO)
  open/…/story-04-….org        9bb9999  (ticked by its close-out)
  open/…/story-05-….org        354a999  (as written, nothing ticked)
  */CLAUDE.md                  the first line of bear-cub's CLAUDE.md
  */CLAUDE.local.md            its Active initiative: line, moved there (0.9.7)
Story 04 ticked while its PLAN heading still reads TODO is the state an
implementer that self-triggers story-closeout leaves behind.

Each test copies a fixture into a temp git repo. The Claude invocation is
the module's invoke() function, replaced here by a scripted stub.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "test", "fixtures", "run-batch")
INIT = "docs/2026-10-07-weather-indicator"
S04 = f"{INIT}/stories/story-04-shows-weather-flag.org"
S05 = f"{INIT}/stories/story-05-kiosk-weather-row.org"

spec = importlib.util.spec_from_file_location("run_batch", os.path.join(ROOT, "tools", "run-batch.py"))
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)

# Test-side git only: the machine's global commit-msg linter and signing
# have no business in a throwaway fixture repo.
# maintenance.auto off: a commit starts git's maintenance detached, and its
# objects/maintenance.lock came and went under tearDown's rmtree, failing about
# one run in ten with FileNotFoundError (0.10.4)
GIT = ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
       "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
       "-c", "maintenance.auto=false", "-c", "gc.auto=0"]


def git(repo, *args):
    subprocess.run(GIT + ["-C", repo] + list(args), check=True, capture_output=True)


def tick(repo, rel):
    p = os.path.join(repo, rel)
    with open(p) as f:
        text = f.read()
    with open(p, "w") as f:
        f.write(text.replace("** [ ]", "** [X]"))


def mark_done(repo, story_rel):
    p = os.path.join(repo, INIT, "PLAN.org")
    name = os.path.basename(story_rel)
    with open(p) as f:
        text = f.read()
    with open(p, "w") as f:
        f.write(re.sub(r"^\*\* TODO (\[\[file:stories/" + re.escape(name) + ")", r"** DONE \1", text, flags=re.M))


def reply(result, sid="sess-1", **extra):
    d = {"type": "result", "subtype": "success", "is_error": False, "session_id": sid, "result": result}
    d.update(extra)
    return json.dumps(d)


class Stub:
    """Scripted stand-in for rb.invoke: each step is (effect, stdout)."""

    def __init__(self, repo, steps):
        self.repo, self.steps, self.calls = repo, list(steps), []

    def __call__(self, argv, cwd, timeout=None, on_line=None):
        self.calls.append(argv)
        effect, out = self.steps.pop(0)
        if effect:
            effect(self.repo)
        for line in out.splitlines(keepends=True):
            if on_line:
                on_line(line)
        return 0, out, ""

    def prompts(self):
        return [a[a.index("-p") + 1] for a in self.calls]


class Base(unittest.TestCase):
    fixture = "open"

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(os.path.join(self.home, ".claude"))
        with open(os.path.join(self.home, ".claude", "settings.json"), "w") as f:
            json.dump({"permissions": {"defaultMode": "auto"}}, f)
        self.repo = os.path.join(self.tmp, "repo")
        shutil.copytree(os.path.join(FIX, self.fixture), self.repo)
        # as project-setup/.gitignore does; kept out of the fixture so the kit
        # repo still tracks the fixture's CLAUDE.local.md
        with open(os.path.join(self.repo, ".gitignore"), "w") as f:
            f.write("CLAUDE.local.md\n")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "fixture")
        self._home, os.environ["HOME"] = os.environ.get("HOME"), self.home
        self._state = os.environ.get("XDG_STATE_HOME")
        self.state = os.environ["XDG_STATE_HOME"] = os.path.join(self.tmp, "state")
        self._invoke = rb.invoke

    def tearDown(self):
        rb.invoke = self._invoke
        os.environ["HOME"] = self._home
        if self._state is None:
            os.environ.pop("XDG_STATE_HOME", None)
        else:
            os.environ["XDG_STATE_HOME"] = self._state
        shutil.rmtree(self.tmp)

    def run_driver(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rb.main(["--repo", self.repo] + list(flags))
        return rc, out.getvalue() + err.getvalue()

    def stub(self, steps):
        s = Stub(self.repo, steps)
        rb.invoke = s
        return s

    def commit_all(self, repo):
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "story")


class OpenBatch(Base):
    def test_open_batch_found_and_stories_ordered(self):
        batch = rb.open_batch(rb.read(os.path.join(self.repo, INIT, "PLAN.org")))
        self.assertEqual(batch.title, "Batch 1 — Weather indicator")
        self.assertEqual([s.path for s in batch.todo(INIT)], [S04, S05])

    def test_insertion_note_closes_the_batch_only_on_the_batch_heading(self):
        plan = rb.read(os.path.join(self.repo, INIT, "PLAN.org"))
        note = ("\n:LOGBOOK:\n- Note taken on [2026-12-16 Wed 20:13] \\\\\n"
                "  Inserted into this open batch before its gate.\n:END:")
        story = next(l for l in plan.splitlines() if l.startswith("** TODO") and "story-05" in l)
        batch = rb.open_batch(plan.replace(story, story + note))
        self.assertEqual([s.path for s in batch.todo(INIT)], [S04, S05])
        heading = "* Batch 1 — Weather indicator"
        with self.assertRaises(rb.Refusal):
            rb.open_batch(plan.replace(heading, heading + note, 1))

    def test_story_heading_it_cannot_read_is_refused(self):
        plan = rb.read(os.path.join(self.repo, INIT, "PLAN.org"))
        story = next(l for l in plan.splitlines() if l.startswith("** TODO") and "story-05" in l)
        for bad in (story.replace("** TODO", "** TODO [#A]"), story.replace("[[file:", "[file:"),
                    story.replace("** TODO", "** NEXT")):
            with self.assertRaises(rb.Refusal) as r:
                rb.open_batch(plan.replace(story, bad))
            self.assertIn(bad, str(r.exception))
        # the batch's only story: without the check the batch itself disappears
        with self.assertRaises(rb.Refusal) as r:
            rb.open_batch("* Batch 1\n** TODO [file:stories/story-01-a.org][Story 01]]\n")
        self.assertIn("story-01-a", str(r.exception))

    def test_deferred_and_gated_headings_are_not_refused(self):
        plan = rb.read(os.path.join(self.repo, INIT, "PLAN.org"))
        story = next(l for l in plan.splitlines() if l.startswith("** TODO") and "story-05" in l)
        batch = rb.open_batch(plan.replace(story, story.replace("** TODO", "** DEFERRED")))
        self.assertEqual([s.path for s in batch.todo(INIT)], [S04])
        swept = plan + "\n** From [[file:stories/story-04-shows-weather-flag.org][Story 04]]: a second flag\n"
        self.assertEqual(len(rb.open_batch(swept).todo(INIT)), 2)
        gated = ("* Batch 0\n:LOGBOOK:\n- Note taken on [2026-10-07 Wed 09:00] \\\\\n  Gate.\n:END:\n"
                 "** NEXT [[file:stories/story-00-old.org][Story 00]]\n\n")
        self.assertEqual(len(rb.open_batch(gated + plan).todo(INIT)), 2)

    def test_initiative_from_claude_local_md(self):
        self.assertEqual(rb.active_initiative(self.repo), INIT)

    def move_line_to_claude_md(self):
        local = os.path.join(self.repo, "CLAUDE.local.md")
        line = rb.read(local)
        os.remove(local)
        with open(os.path.join(self.repo, "CLAUDE.md"), "a") as f:
            f.write("\n" + line)

    def test_line_in_claude_md_not_read_and_refused_with_move_hint(self):
        self.move_line_to_claude_md()
        with self.assertRaises(rb.Refusal) as cm:
            rb.active_initiative(self.repo)
        self.assertIn("move it to CLAUDE.local.md", str(cm.exception))

    def test_line_in_both_files_reads_claude_local_md(self):
        with open(os.path.join(self.repo, "CLAUDE.md"), "a") as f:
            f.write("\nActive initiative: docs/2026-10-05-night-owl-bonus/\n")
        self.assertEqual(rb.active_initiative(self.repo), INIT)

    def test_no_claude_local_md_refused(self):
        os.remove(os.path.join(self.repo, "CLAUDE.local.md"))
        with self.assertRaises(rb.Refusal) as cm:
            rb.active_initiative(self.repo)
        self.assertIn("no CLAUDE.local.md", str(cm.exception))

    def test_none_initiative_refused(self):
        with open(os.path.join(self.repo, "CLAUDE.local.md"), "w") as f:
            f.write("Active initiative: none\n")
        with self.assertRaises(rb.Refusal) as cm:
            rb.active_initiative(self.repo)
        self.assertIn("names no active initiative", str(cm.exception))

    def test_chain_ignored_refuses_when_git_fails(self):
        # check-ignore exits 0 ignored, 1 not ignored, 128 on a fatal error
        os.makedirs(os.path.join(self.tmp, "not-a-repo"))
        with self.assertRaises(rb.Refusal) as cm:
            rb.chain_ignored(os.path.join(self.tmp, "not-a-repo"), INIT)
        # the main-checkout lookup runs first, so either git read may refuse
        self.assertRegex(str(cm.exception), r"git (rev-parse|check-ignore) failed")

    def test_git_failure_mid_story_is_a_stop_with_resume_hint(self):
        def corrupt_index(repo):
            mark_done(repo, S04)
            with open(os.path.join(repo, ".git", "index"), "w") as f:
                f.write("garbage")
        self.stub([(corrupt_index, reply("RESULT: done", "sess-a"))])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertIn("STOP at commit for story-04", out)
        self.assertIn("Resume with: claude --resume sess-a", out)
        self.assertNotIn("run-batch: refusing", out)

    def test_system_prompt_forbids_force_adding_ignored_paths(self):
        self.assertIn("git add -f", rb.SYSTEM_PROMPT)
        self.assertIn("RESULT: blocked", rb.SYSTEM_PROMPT)

    def test_system_prompt_forbids_stashing_the_story(self):
        # three roles stashed the live tree to compare a red test with HEAD; a
        # stage killed before the pop leaves a clean tree and a story that
        # starts over (bear-cub standing-at-a-glance Batch 2, 0.10.6)
        self.assertIn("Never run git stash", rb.SYSTEM_PROMPT)
        self.assertIn("git worktree of HEAD", rb.SYSTEM_PROMPT)

    def test_system_prompt_has_an_answer_ready_for_a_confirm_box(self):
        self.assertIn("page.once('dialog'", rb.SYSTEM_PROMPT)
        self.assertIn("browser_handle_dialog", rb.SYSTEM_PROMPT)

    def test_system_prompt_keeps_the_full_verify_run_to_the_end_of_implement(self):
        implement = next(l for l in rb.SYSTEM_PROMPT.splitlines() if l.startswith("- implement:"))
        self.assertIn("verify command green", implement)
        self.assertIn("run only the tests the change touches", implement)
        # test-first is asked for by name: a bare "implement" loaded no TDD skill
        # in eleven stories, and one wrote its code before any test ran (0.9.21)
        self.assertIn("superpowers:test-driven-development", implement)
        self.assertLess(implement.index("superpowers:test-driven-development"),
                        implement.index("run only the tests the change touches"))
        # the skill owns the method; the driver names it and restates none of it (0.9.22)
        self.assertNotIn("see it fail", implement)
        self.assertIn("once, when the code is done", implement)

    def test_system_prompt_implement_names_a_screenshot_and_no_test_per_clause(self):
        implement = next(l for l in rb.SYSTEM_PROMPT.splitlines() if l.startswith("- implement:"))
        # the name-a-test-per-clause sentence was a one-batch trial (0.10.2),
        # judged on stories passing their first verifier pass: 1 of 7 against
        # 1 of 8, so it was dropped (0.10.4)
        self.assertNotIn("name the test that proves each clause", implement)
        self.assertNotIn("clause by clause", implement)
        # a visual clause is the screenshot's, not a CSS-class test's (bear-cub
        # standing-at-a-glance Batch 1); this half matches the verifier's rule
        self.assertIn("proved by the review screenshot, not by a test of its CSS classes", implement)
        self.assertIn("name the screenshot for it when you report done", implement)
        self.assertLess(implement.index("proved by the review screenshot"),
                        implement.index("run the full verify command once"))

    def test_system_prompt_has_implement_search_for_removed_and_renamed_names(self):
        # in five of ten dotfiles pr-home stories the prose describing replaced
        # behaviour was corrected only at closeout, four at the cost of a
        # second verifier pass (0.10.5)
        implement = next(l for l in rb.SYSTEM_PROMPT.splitlines() if l.startswith("- implement:"))
        self.assertIn("search the repo for every name the story removed or renamed", implement)
        self.assertIn("comments, docstrings, docs and CLAUDE.md", implement)
        # an edit, not a report: 0.10.4 dropped a sentence whose turns named
        # gaps and did not fill them
        self.assertNotIn("name every", implement)
        # before the one full verify run, so the prose edits are inside it
        self.assertLess(implement.index("search the repo for every name"),
                        implement.index("run the full verify command once"))

    def test_system_prompt_has_closeout_check_a_fix_before_the_verifier_reruns(self):
        # two stories running each spent a verifier pass on an unchecked fix (0.9.23)
        closeout = next(l for l in rb.SYSTEM_PROMPT.splitlines() if l.startswith("- /workflow-kit:story-closeout:"))
        self.assertIn("run the tests it touches", closeout)
        self.assertIn("before you dispatch the verifier again", closeout)
        # a later pass still failed on a docstring lint the touched tests could not show (0.9.24)
        self.assertIn("run the tests it touches and the repo's lint", closeout)

    def test_system_prompt_runs_subagents_in_the_foreground_and_never_polls(self):
        # "leave it off" read as "leave the key out", which the CLI runs in the
        # background (bear-cub standing-at-a-glance Story 02, 0.10.3)
        self.assertNotIn("leave run_in_background off", rb.SYSTEM_PROMPT)
        self.assertIn("set run_in_background to false on every Agent call", rb.SYSTEM_PROMPT)
        self.assertIn("a call that leaves it out runs in the background", rb.SYSTEM_PROMPT)
        self.assertIn("never wait on one by sleeping or by polling its output file", rb.SYSTEM_PROMPT)
        self.assertIn("end your message with no RESULT line", rb.SYSTEM_PROMPT)

    def test_open_items_counted_and_unparseable_story_refused(self):
        self.assertEqual(rb.open_items(os.path.join(self.repo, S04)), 0)
        self.assertEqual(rb.open_items(os.path.join(self.repo, S05)), 15)
        blank = os.path.join(self.repo, "blank.org")
        with open(blank, "w") as f:
            f.write("* Acceptance Criteria\nnothing here\n")
        with self.assertRaises(rb.Refusal):
            rb.open_items(blank)

    def test_dry_run_never_invokes_and_shows_closeout_skipped(self):
        s = self.stub([])
        rc, out = self.run_driver("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertEqual(s.calls, [])
        self.assertRegex(out, r"story-04-shows-weather-flag\.org[\s\S]*closeout\s+skip")
        self.assertIn("first stage: update-design (story-04-shows-weather-flag)", out)
        self.assertLess(out.index("story-04"), out.index("story-05"))
        self.assertIn("permission mode: auto", out)

    def test_self_ticked_story_skips_closeout_and_batch_runs_to_gate(self):
        def commit(repo):
            self.commit_all(repo)
        s = self.stub([
            (lambda r: mark_done(r, S04), reply("Plan marked DONE.\nRESULT: done", "a")),
            (commit, reply("Committed.\nRESULT: done", "a")),
            (lambda r: open(os.path.join(r, "lib.ex"), "w").write("x"), reply("Built.\nRESULT: done", "b")),
            (lambda r: tick(r, S05), reply("All ticked.\nRESULT: done", "b")),
            (lambda r: mark_done(r, S05), reply("Plan marked DONE.\nRESULT: done", "b")),
            (commit, reply("Committed.\nRESULT: done", "b")),
        ])
        rc, out = self.run_driver()
        self.assertEqual(rc, 0, out)
        self.assertEqual(s.prompts(), [
            "/workflow-kit:update-design", "commit",
            f"implement @{S05}", "/workflow-kit:story-closeout", "/workflow-kit:update-design", "commit"])
        self.assertIn("phase-close is next", out)
        # one session per story: the first stage starts it, the rest resume it
        self.assertNotIn("--resume", s.calls[0])
        self.assertEqual(s.calls[1][s.calls[1].index("--resume") + 1], "a")
        self.assertNotIn("--resume", s.calls[2])
        self.assertTrue(all(c[c.index("--resume") + 1] == "b" for c in s.calls[3:]))

    def test_driver_never_commits(self):
        # the session commits on the "commit" prompt; the driver only reads git
        real, seen = rb.subprocess.run, []

        def spy(argv, *a, **k):
            if argv[:1] == ["git"]:
                seen.append(argv)
            return real(argv, *a, **k)
        head = subprocess.run(["git", "-C", self.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        rb.subprocess.run = spy
        try:
            s = self.stub([
                (lambda r: mark_done(r, S04), reply("RESULT: done", "a")),
                (None, reply("Committed.\nRESULT: done", "a")),  # says so, commits nothing
            ])
            rc, out = self.run_driver()
        finally:
            rb.subprocess.run = real
        self.assertNotEqual(rc, 0)
        self.assertEqual(s.prompts(), ["/workflow-kit:update-design", "commit"])
        self.assertIn("STOP at commit", out)
        self.assertEqual(head, subprocess.run(["git", "-C", self.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout)
        self.assertTrue(seen)
        # read-only git only
        self.assertLessEqual({a[a.index("-C") + 2] for a in seen}, {"status", "ls-files", "check-ignore", "rev-parse"})

    def test_stops_before_phase_close(self):
        for story in (S04, S05):
            tick(self.repo, story)
            mark_done(self.repo, story)
        self.commit_all(self.repo)
        s = self.stub([])
        rc, out = self.run_driver()
        self.assertEqual(rc, 0, out)
        self.assertEqual(s.calls, [])
        self.assertIn("phase-close is next, and it is the human's to run", out)
        self.assertNotIn("phase-close", " ".join(rb.PROMPTS.values()))

    def test_stage_timeout_stops_naming_story_and_stage(self):
        rb.CLAUDE = [sys.executable, os.path.join(FIX, "sleeping-claude.py")]
        try:
            t0 = time.monotonic()
            rc, out = self.run_driver("--stage-timeout", "0.02")  # 1.2 s
            elapsed = time.monotonic() - t0
        finally:
            rb.CLAUDE = ["claude"]
        self.assertNotEqual(rc, 0)
        self.assertLess(elapsed, 20)
        self.assertIn("STOP at update-design for story-04-shows-weather-flag.org", out)
        self.assertIn("no result after 0.02 min", out)
        # the session id was chosen up front, so even a first stage can be resumed
        self.assertRegex(out, r"claude --resume [0-9a-f-]{36}")

    def test_stage_timeout_default_and_passed_through(self):
        seen = []
        rb.invoke = lambda argv, cwd, timeout=None, on_line=None: (seen.append(timeout), (0, reply("RESULT: blocked — x"), ""))[1]
        self.run_driver()
        self.assertEqual(seen, [60 * 60])
        seen.clear()
        self.run_driver("--stage-timeout", "5")
        self.assertEqual(seen, [5 * 60])

    def idle_limit_seen_by_a_turn(self, human):
        """The idle limit a real child of rb.invoke finds in its environment."""
        name = "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"
        with mock.patch.dict(os.environ):
            os.environ.pop(name, None)
            if human is not None:
                os.environ[name] = human
            rc, out, err = rb.invoke([sys.executable, "-c", f"import os; print(os.environ.get({name!r}), os.environ['HOME'])"], self.repo)
        self.assertEqual(rc, 0, err)
        limit, home = out.split()
        self.assertEqual(home, self.home)  # the rest of the environment still reaches it
        return limit

    def test_a_silent_mcp_call_is_ended_after_five_minutes(self):
        # two browser calls waited on a page with no limit and held their stage
        # until something outside it stopped them (bear-cub, 0.11.3)
        self.assertEqual(self.idle_limit_seen_by_a_turn(None), "300000")

    def test_the_humans_own_idle_limit_wins(self):
        self.assertEqual(self.idle_limit_seen_by_a_turn("0"), "0")

    def test_first_stage_names_its_session(self):
        s = self.stub([(None, reply("RESULT: blocked — x", "a"))])
        self.run_driver()
        argv = s.calls[0]
        self.assertRegex(argv[argv.index("--session-id") + 1], r"^[0-9a-f-]{36}$")
        self.assertNotIn("--resume", argv)

    def test_argv_shape_and_never_a_bypass(self):
        s = self.stub([(None, reply("RESULT: blocked — nothing", "a"))])
        self.run_driver()
        argv = s.calls[0]
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "auto")
        self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")
        self.assertIn("--verbose", argv)  # stream-json requires it in -p mode
        self.assertIn("RESULT: done", argv[argv.index("--append-system-prompt") + 1])
        flags = argv[:argv.index("--append-system-prompt")] + argv[argv.index("--append-system-prompt") + 2:]
        source = rb.read(os.path.join(ROOT, "tools", "run-batch.py"))
        for bad in ("dangerously", "bypassPermissions", "no-gpg-sign", "gpgsign"):
            self.assertNotIn(bad, " ".join(flags))
        for bad in ("dangerously", "no-gpg-sign", "gpgsign"):
            self.assertNotIn(bad, source)

    def test_false_predicate_after_stage_stops_despite_done(self):
        s = self.stub([(None, reply("I updated the design.\nRESULT: done", "a"))])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertEqual(len(s.calls), 1)
        for want in ("update-design", "story-04-shows-weather-flag", "claude --resume a", "I updated the design."):
            self.assertIn(want, out)

    def test_blocked_result_stops_with_true_predicate(self):
        s = self.stub([(lambda r: mark_done(r, S04), reply("RESULT: blocked — D145 needs a ruling", "a"))])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertEqual(len(s.calls), 1)
        self.assertIn("D145 needs a ruling", out)

    def test_missing_or_decorated_result_line_is_a_stop(self):
        for text in ("Done.", "**RESULT: done**"):
            with self.subTest(text=text):
                s = self.stub([(lambda r: mark_done(r, S04), reply(text, "a"))])
                rc, _ = self.run_driver()
                self.assertNotEqual(rc, 0)
                self.assertEqual(len(s.calls), 1)
                git(self.repo, "checkout", "-q", "--", ".")

    def test_lost_connection_gets_one_continue(self):
        lost = reply("API Error: Connection lost mid-response. The response above may be incomplete.", "a", is_error=True)
        s = self.stub([
            (None, lost),
            (lambda r: mark_done(r, S04), reply("RESULT: done", "a")),
            (None, lost),
            (None, lost),
        ])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertEqual(s.prompts(), ["/workflow-kit:update-design", "continue", "commit", "continue"])
        self.assertEqual(s.calls[1][s.calls[1].index("--resume") + 1], "a")

    def test_connection_closed_wording_also_continues(self):
        # the desktop transcripts carry "closed" where bear-cub's CLI one says "lost"
        s = self.stub([
            (None, reply("API Error: Connection closed mid-response. The response above may be incomplete.", "a", is_error=True)),
            (None, reply("RESULT: blocked — x", "a")),
        ])
        self.run_driver()
        self.assertEqual(s.prompts(), ["/workflow-kit:update-design", "continue"])

    def test_unmatched_failure_stops_without_retry(self):
        for text in ("API Error: Server is temporarily limiting requests (not your usage limit) · Rate limited",
                     "Login expired · Please run /login",
                     "API Error: Connection lost"):  # no "mid-response": not the shape seen
            with self.subTest(text=text):
                s = self.stub([(None, reply(text, "a", is_error=True, subtype="error_during_execution"))])
                rc, out = self.run_driver()
                self.assertNotEqual(rc, 0)
                self.assertEqual(s.prompts(), ["/workflow-kit:update-design"])
                self.assertIn(text, out)

    def test_dirty_tree_refused_before_a_story_starts(self):
        tick(self.repo, S04)  # nothing left for 04, so the next start is 05's implement
        mark_done(self.repo, S04)
        self.commit_all(self.repo)
        with open(os.path.join(self.repo, "stray.txt"), "w") as f:
            f.write("x")
        s = self.stub([])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertEqual(s.calls, [])
        self.assertIn("stray.txt", out)
        # it says what to do, not only what it found
        self.assertIn("finish closeout in the resumed session", out)
        self.assertIn("then rerun run-batch.py", out)
        self.assertIn("story-05-kiosk-weather-row.org", out)

    def test_dirty_tree_allowed_when_resuming_mid_story(self):
        with open(os.path.join(self.repo, "lib.ex"), "w") as f:
            f.write("uncommitted code from the stopped session")
        s = self.stub([(None, reply("RESULT: blocked — stop here", "a"))])
        self.run_driver()
        self.assertEqual(s.prompts(), ["/workflow-kit:update-design"])

    def test_bypass_permission_default_refused(self):
        with open(os.path.join(self.home, ".claude", "settings.json"), "w") as f:
            json.dump({"permissions": {"defaultMode": "bypassPermissions"}}, f)
        s = self.stub([])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertEqual(s.calls, [])
        self.assertIn("bypassPermissions", out)

    def test_project_permission_mode_wins_over_user(self):
        os.makedirs(os.path.join(self.repo, ".claude"), exist_ok=True)
        with open(os.path.join(self.repo, ".claude", "settings.local.json"), "w") as f:
            json.dump({"permissions": {"defaultMode": "acceptEdits"}}, f)
        self.assertEqual(rb.permission_mode(self.repo)[0], "acceptEdits")

    def test_dev_server_not_answering_refused(self):
        with open(os.path.join(self.repo, ".mcp.json"), "w") as f:
            json.dump({"mcpServers": {"tidewave": {"type": "http", "url": "http://127.0.0.1:1/tidewave/mcp"}}}, f)
        self.commit_all(self.repo)
        s = self.stub([])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertEqual(s.calls, [])
        self.assertIn("127.0.0.1:1/tidewave/mcp", out)

    # Registration shapes copied from galileo's .mcp.json and its ~/.claude.json entry.
    MIX_PROXY = {"type": "stdio", "command": "elixir", "args": [
        "-e", 'Application.ensure_all_started(:inets); Application.ensure_all_started(:ssl); '
              ':httpc.request(:get, {~c"http://127.0.0.1:9/", []}, [], [])',
        "-S", "mix", "tidewave.proxy"]}

    def mcp_proxy(self, url):
        return {"type": "stdio", "command": "/Users/x/.local/bin/mcp-proxy", "args": [url]}

    def register(self, project=None, local=None):
        if project:
            with open(os.path.join(self.repo, ".mcp.json"), "w") as f:
                json.dump({"mcpServers": project}, f)
        if local:
            with open(os.path.join(self.home, ".claude.json"), "w") as f:
                json.dump({"projects": {self.repo: {"mcpServers": local}}}, f)

    def test_tidewave_url_found_in_stdio_proxy_args(self):
        self.register(local={"tidewave": self.mcp_proxy("http://localhost:4000/tidewave/mcp")})
        self.assertEqual(rb.tidewave(self.repo), ("tidewave", "http://localhost:4000/tidewave/mcp"))

    def test_tidewave_local_scope_wins_over_mcp_json(self):
        # Claude Code's precedence: a local-scope server shadows the project's .mcp.json
        self.register(project={"tidewave": self.MIX_PROXY},
                      local={"tidewave": self.mcp_proxy("http://localhost:4000/tidewave/mcp")})
        self.assertEqual(rb.tidewave(self.repo), ("tidewave", "http://localhost:4000/tidewave/mcp"))

    def test_tidewave_proxy_without_url_registered_but_not_probed(self):
        self.register(project={"tidewave": self.MIX_PROXY})
        self.commit_all(self.repo)
        self.assertEqual(rb.tidewave(self.repo), ("tidewave", None))
        self.stub([])
        rc, out = self.run_driver("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("dev server: tidewave is a stdio proxy with no URL in its config; not probed", out)

    def test_non_tidewave_stdio_server_ignored(self):
        self.register(project={"context7": {"type": "stdio", "command": "npx", "args": ["-y", "@upstash/context7-mcp@latest"]}})
        self.assertIsNone(rb.tidewave(self.repo))


# A real `claude -p --output-format stream-json --verbose` session (one Bash
# call, then "done"), keeping only its assistant, user and result events.
STREAM = open(os.path.join(FIX, "stream.jsonl")).read()
STREAM_EVENTS = STREAM.splitlines(keepends=True)[:-1]


class RunLog(Base):
    """The run's consolidated log: the driver's own lines and every turn's events."""

    def log_dir(self):
        return os.path.join(self.state, "run-batch")

    def latest(self):
        return rb.read(os.path.join(self.log_dir(), "latest.log"))

    def test_result_event_read_from_a_real_stream(self):
        rb.invoke = Stub(self.repo, [(None, STREAM)])
        data = rb.claude("x", self.repo, None, "sid", False, 60)
        self.assertEqual(data["result"], "done")
        self.assertEqual(data["subtype"], "success")
        self.assertEqual(data["session_id"], json.loads(STREAM.splitlines()[-1])["session_id"])

    def test_stream_without_result_event_is_a_stop(self):
        self.stub([(None, "".join(STREAM_EVENTS))])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertIn("did not end in a clean RESULT: done", out)

    def test_log_holds_driver_lines_and_turn_events(self):
        self.stub([(None, "".join(STREAM_EVENTS) + reply("RESULT: blocked — x", "a") + "\n")])
        rc, out = self.run_driver()
        self.assertIn("log: " + self.log_dir(), out)
        log = self.latest()
        self.assertIn("update-design: /workflow-kit:update-design", log)
        self.assertIn("Bash: echo fixture", log)
        self.assertIn("says: done", log)
        self.assertIn("STOP at update-design", log)
        self.assertNotIn("Bash: echo fixture", out)  # the terminal stays as it was

    def test_log_records_the_system_prompt_once_and_the_terminal_does_not(self):
        self.stub([(None, reply("RESULT: blocked — x", "a"))])
        rc, out = self.run_driver()
        log = self.latest()
        self.assertEqual(log.count("appended to every turn"), 1)
        for line in rb.SYSTEM_PROMPT.splitlines():
            if line:
                self.assertIn("    " + line + "\n", log)
        self.assertLess(log.index("appended to every turn"), log.index("update-design: /workflow-kit:update-design"))
        self.assertNotIn("appended to every turn", out)

    def test_latest_points_at_the_newest_run(self):
        for _ in range(2):
            self.stub([(None, reply("RESULT: blocked — x", "a"))])
            self.run_driver()
            time.sleep(1.1)  # log names are per second
        logs = sorted(n for n in os.listdir(self.log_dir()) if n != "latest.log")
        self.assertEqual(len(logs), 2)
        self.assertEqual(os.readlink(os.path.join(self.log_dir(), "latest.log")), logs[-1])

    def test_dry_run_writes_no_log(self):
        self.stub([])
        self.run_driver("--dry-run")
        self.assertFalse(os.path.exists(self.log_dir()))

    def test_event_lines(self):
        lines = [rb.event_line(l) for l in STREAM.splitlines()]
        shown = [l for l in lines if l]
        self.assertEqual(len(shown), 3, shown)  # thinking and a clean tool result are not shown
        self.assertTrue(shown[0].endswith("Bash: echo fixture"), shown[0])
        self.assertTrue(shown[1].endswith("says: done"), shown[1])
        self.assertRegex(shown[2], r"result: success after \d+s, \$\d+\.\d\d$")
        self.assertIsNone(rb.event_line("not json"))


class TtyBuffer(io.StringIO):
    def isatty(self):
        return True


class Spinner(Base):
    """The in-place status line a terminal shows while a stage runs."""

    def test_elapsed_format(self):
        self.assertEqual(rb.elapsed(7), "7s")
        self.assertEqual(rb.elapsed(75), "1m15s")
        self.assertEqual(rb.elapsed(3725), "1h02m05s")

    def test_redraws_stage_time_and_latest_activity_then_clears(self):
        buf = TtyBuffer()
        sp = rb.Spinner(buf, "implement", interval=0.01)
        sp.start()
        sp.activity("    18:50:59 Bash: mix test")
        time.sleep(0.1)
        sp.stop()
        out = buf.getvalue()
        self.assertIn("implement 0s · Bash: mix test", out)
        self.assertRegex(out, r"\r\x1b\[K[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏] implement")
        self.assertTrue(out.endswith("\r\x1b[K"), repr(out[-20:]))

    def test_line_fits_the_terminal_width(self):
        buf = TtyBuffer()
        sp = rb.Spinner(buf, "implement", interval=0.01, width=lambda: 30)
        sp.activity("    18:50:59 Bash: " + "x" * 100)
        sp.draw()
        last = buf.getvalue().split("\r\x1b[K")[-1]
        self.assertLessEqual(len(last), 29)

    def test_run_wires_events_to_the_spinner_on_a_terminal(self):
        drawn = []
        real = rb.Spinner

        class Spy(real):
            def stop(self):
                drawn.append((self.stage, self.last))
                super().stop()
        rb.Spinner = Spy
        try:
            self.stub([(None, "".join(STREAM_EVENTS) + reply("RESULT: blocked — x", "a") + "\n")])
            out = TtyBuffer()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                rb.main(["--repo", self.repo])
        finally:
            rb.Spinner = real
        self.assertEqual(drawn, [("update-design", "result: success after 0s")])
        self.assertNotIn("⠋", rb.read(os.path.join(self.state, "run-batch", "latest.log")))

    def test_no_spinner_when_not_a_terminal(self):
        self.stub([(None, reply("RESULT: blocked — x", "a"))])
        rc, out = self.run_driver()
        self.assertNotIn("\x1b[K", out)


class PluginDir(Base):
    """--plugin-dir reaches every stage and the resume line, as claude --plugin-dir would."""

    def setUp(self):
        super().setUp()
        self.plugin = os.path.join(self.tmp, "superpowers")
        os.makedirs(self.plugin)
        self.plugin = os.path.realpath(self.plugin)

    def flag_values(self, argv):
        return [argv[i + 1] for i, a in enumerate(argv) if a == "--plugin-dir"]

    def test_every_stage_gets_the_plugin_dir(self):
        s = self.stub([
            (lambda r: mark_done(r, S04), reply("RESULT: done", "a")),
            (self.commit_all, reply("RESULT: done", "a")),
            (None, reply("RESULT: blocked — x", "b")),
        ])
        self.run_driver("--plugin-dir", self.plugin)
        self.assertEqual(len(s.calls), 3)
        for argv in s.calls:
            self.assertEqual(self.flag_values(argv), [self.plugin])

    def test_repeatable_and_resolved_to_absolute_paths(self):
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        s = self.stub([(None, reply("RESULT: blocked — x", "a"))])
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            self.run_driver("--plugin-dir", "superpowers", "--plugin-dir", "~/../other")
        finally:
            os.chdir(cwd)
        self.assertEqual(self.flag_values(s.calls[0]), [self.plugin, os.path.realpath(other)])

    def test_resume_line_carries_the_plugin_dir(self):
        self.stub([(None, reply("RESULT: blocked — x", "sess-a"))])
        rc, out = self.run_driver("--plugin-dir", self.plugin)
        self.assertNotEqual(rc, 0)
        self.assertIn(f"Resume with: claude --plugin-dir {self.plugin} --resume sess-a", out)

    def test_missing_plugin_dir_refused_before_any_turn(self):
        s = self.stub([])
        rc, out = self.run_driver("--plugin-dir", os.path.join(self.tmp, "nope"))
        self.assertNotEqual(rc, 0)
        self.assertEqual(s.calls, [])
        self.assertIn("--plugin-dir", out)
        self.assertIn("nope", out)

    def test_dry_run_names_the_plugin_dir(self):
        self.stub([])
        rc, out = self.run_driver("--dry-run", "--plugin-dir", self.plugin)
        self.assertEqual(rc, 0, out)
        self.assertIn(f"plugin dirs: {self.plugin}", out)

    def test_no_flag_sends_none(self):
        s = self.stub([(None, reply("RESULT: blocked — x", "a"))])
        rc, out = self.run_driver()
        self.assertEqual(self.flag_values(s.calls[0]), [])
        self.assertIn("Resume with: claude --resume a", out)


class IgnoredChain(Base):
    """The chain documents are git-ignored, as galileo's .git/info/exclude does with docs/."""

    def setUp(self):
        super().setUp()
        git(self.repo, "rm", "-rq", "--cached", "docs")
        git(self.repo, "commit", "-qm", "untrack the chain")
        with open(os.path.join(self.repo, ".git", "info", "exclude"), "a") as f:
            f.write("docs/\n")

    def leave_code(self, repo):
        # the story's code is still uncommitted when update-design finishes
        mark_done(repo, S04)
        with open(os.path.join(repo, "lib.ex"), "w") as f:
            f.write("x")

    def test_commit_prompt_asks_for_code_commit_only(self):
        s = self.stub([
            (self.leave_code, reply("RESULT: done", "a")),
            (None, reply("RESULT: blocked — x", "a")),
        ])
        self.run_driver()
        prompt = s.prompts()[1]
        self.assertTrue(prompt.startswith("commit"), prompt)
        self.assertIn("git-ignores", prompt)
        self.assertIn(INIT, prompt)
        self.assertIn("only the code commit", prompt)

    def test_dry_run_says_docs_commit_is_skipped(self):
        self.stub([])
        rc, out = self.run_driver("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("chain documents: git-ignored", out)

    def test_force_added_ignored_path_is_a_stop(self):
        def force(repo):
            git(repo, "add", "lib.ex")
            git(repo, "add", "-f", S04)
            git(repo, "commit", "-qm", "story")
        self.stub([
            (self.leave_code, reply("RESULT: done", "a")),
            (force, reply("Committed.\nRESULT: done", "a")),
        ])
        rc, out = self.run_driver()
        self.assertNotEqual(rc, 0)
        self.assertIn("STOP at commit", out)
        self.assertIn(S04, out)
        self.assertIn("git-ignored", out)

    def test_code_only_commit_passes(self):
        def code(repo):
            self.commit_all(repo)
        self.stub([
            (self.leave_code, reply("RESULT: done", "a")),
            (code, reply("Committed.\nRESULT: done", "a")),
            (None, reply("RESULT: blocked — stop at 05", "b")),
        ])
        rc, out = self.run_driver()
        self.assertNotIn("STOP at commit", out)
        self.assertIn("STOP at implement for story-05", out)


class NotIgnored(Base):
    def test_commit_prompt_unchanged_when_chain_tracked(self):
        s = self.stub([
            (lambda r: mark_done(r, S04), reply("RESULT: done", "a")),
            (None, reply("RESULT: blocked — x", "a")),
        ])
        self.run_driver()
        self.assertEqual(s.prompts()[1], "commit")


class Worktree(Base):
    """The driver run from a git worktree, as claude --worktree makes one: the
    worktree has only tracked files, so CLAUDE.local.md and any git-ignored
    chain exist in the main checkout alone."""

    def add_worktree(self):
        self.wt = os.path.join(self.tmp, "wt")
        git(self.repo, "worktree", "add", "-q", "-b", "story", self.wt)
        return self.wt

    def run_in_worktree(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rb.main(["--repo", self.wt] + list(flags))
        return rc, out.getvalue() + err.getvalue()

    def test_main_checkout_of_a_worktree_and_of_itself(self):
        self.add_worktree()
        self.assertEqual(rb.main_checkout(self.wt), os.path.realpath(self.repo))
        self.assertEqual(rb.main_checkout(self.repo), os.path.realpath(self.repo))

    def test_claude_local_md_read_from_the_main_checkout(self):
        self.add_worktree()
        self.assertFalse(os.path.exists(os.path.join(self.wt, "CLAUDE.local.md")))
        self.assertEqual(rb.active_initiative(self.wt), INIT)

    def test_worktree_copy_of_claude_local_md_not_read(self):
        # galileo, 2026-11-24: a skill created a stub in the worktree
        self.add_worktree()
        with open(os.path.join(self.wt, "CLAUDE.local.md"), "w") as f:
            f.write("Active initiative: none\n")
        self.assertEqual(rb.active_initiative(self.wt), INIT)

    def test_tracked_chain_resolved_in_the_worktree(self):
        self.add_worktree()
        s = self.stub([(None, reply("RESULT: blocked — x", "a"))])
        s.repo = self.wt
        self.run_in_worktree()
        # S04 is ticked, so the first turn is update-design; the chain path
        # stays relative: the branch commits the worktree's copy
        self.assertEqual(s.prompts()[0], "/workflow-kit:update-design")
        rc, out = self.run_in_worktree("--dry-run")
        self.assertIn(f"initiative: {INIT}/", out)

    def ignore_chain(self):
        git(self.repo, "rm", "-rq", "--cached", "docs")
        git(self.repo, "commit", "-qm", "untrack the chain")
        with open(os.path.join(self.repo, ".git", "info", "exclude"), "a") as f:
            f.write("docs/\n")

    def test_ignored_chain_resolved_in_the_main_checkout(self):
        self.ignore_chain()
        self.add_worktree()
        self.assertFalse(os.path.exists(os.path.join(self.wt, INIT)))
        main = os.path.realpath(self.repo)
        self.assertEqual(rb.active_initiative(self.wt), os.path.join(main, INIT))
        self.assertTrue(rb.chain_ignored(self.wt, os.path.join(main, INIT)))
        rc, out = self.run_in_worktree("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("chain documents: git-ignored", out)

    def test_ignored_chain_symlinked_into_the_worktree(self):
        # galileo, 2026-11-24: the worktree keeps a symlink to the main
        # checkout's initiative for a session on an older kit, and git
        # check-ignore refuses a path beyond a symlink
        self.ignore_chain()
        self.add_worktree()
        main = os.path.realpath(self.repo)
        os.makedirs(os.path.dirname(os.path.join(self.wt, INIT)))  # galileo's docs/ is tracked
        os.symlink(os.path.join(main, INIT), os.path.join(self.wt, INIT))
        self.assertEqual(rb.active_initiative(self.wt), os.path.join(main, INIT))
        rc, out = self.run_in_worktree("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("chain documents: git-ignored", out)

    def test_ignored_chain_stages_read_and_name_the_main_checkout_copy(self):
        self.ignore_chain()
        self.add_worktree()
        main = os.path.realpath(self.repo)

        def update_design(_):
            mark_done(main, S04)
            with open(os.path.join(self.wt, "lib.ex"), "w") as f:
                f.write("x")

        def code(_):
            self.commit_all(self.wt)

        s = self.stub([
            (update_design, reply("RESULT: done", "a")),
            (code, reply("Committed.\nRESULT: done", "a")),
            (None, reply("RESULT: blocked — stop at 05", "b")),
        ])
        rc, out = self.run_in_worktree()
        self.assertNotIn("STOP at update-design", out)
        self.assertNotIn("STOP at commit", out)
        self.assertIn(f"{main}/{INIT}/", s.prompts()[1])
        self.assertEqual(s.prompts()[2], f"implement @{os.path.join(main, S05)}")
        self.assertIn("STOP at implement for story-05", out)

    def add_dirs(self, argv):
        return [argv[i + 1] for i, a in enumerate(argv) if a == "--add-dir"]

    def test_ignored_chain_grants_every_turn_the_main_checkout_docs(self):
        # galileo, 2026-11-24: update-design in a worktree was refused its
        # PLAN.org write, which lives in the main checkout, outside the
        # session's directory; docs/ also holds decisions.org and learnings.org
        self.ignore_chain()
        self.add_worktree()
        docs = os.path.join(os.path.realpath(self.repo), "docs")
        s = self.stub([
            (lambda _: mark_done(os.path.realpath(self.repo), S04), reply("RESULT: done", "a")),
            (None, reply("RESULT: blocked — x", "a")),
        ])
        s.repo = self.wt
        rc, out = self.run_in_worktree()
        self.assertEqual(len(s.calls), 2)
        for argv in s.calls:
            self.assertEqual(self.add_dirs(argv), [docs])
        self.assertIn(f"Resume with: claude --add-dir {docs} --resume a", out)

    def test_ignored_chain_dry_run_names_the_granted_directory(self):
        self.ignore_chain()
        self.add_worktree()
        docs = os.path.join(os.path.realpath(self.repo), "docs")
        rc, out = self.run_in_worktree("--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"chain access: --add-dir {docs}", out)

    def test_ignored_chain_keeps_plugin_dirs_alongside_the_grant(self):
        self.ignore_chain()
        self.add_worktree()
        plugin = os.path.join(self.tmp, "superpowers")
        os.makedirs(plugin)
        plugin = os.path.realpath(plugin)
        docs = os.path.join(os.path.realpath(self.repo), "docs")
        s = self.stub([(None, reply("RESULT: blocked — x", "a"))])
        s.repo = self.wt
        rc, out = self.run_in_worktree("--plugin-dir", plugin)
        self.assertEqual(self.add_dirs(s.calls[0]), [docs])
        self.assertIn(plugin, s.calls[0])
        rc, out = self.run_in_worktree("--dry-run", "--plugin-dir", plugin)
        self.assertIn(f"plugin dirs: {plugin}\n", out)

    def test_tracked_chain_in_a_worktree_grants_nothing(self):
        self.add_worktree()
        s = self.stub([(None, reply("RESULT: blocked — x", "a"))])
        s.repo = self.wt
        rc, out = self.run_in_worktree()
        self.assertEqual(self.add_dirs(s.calls[0]), [])
        self.assertIn("Resume with: claude --resume a", out)


class Interrupted(Base):
    """Stopping the driver stops the session it started. The session runs in
    its own process group, so a Ctrl-C or a kill aimed at the driver does not
    reach it: dotfiles' Story 12 went on editing its worktree after the driver
    was killed (0.9.23). The driver is run as a real process here, with a
    `claude` on PATH that records its pid and sleeps."""

    def interrupt(self, sig):
        bindir = os.path.join(self.tmp, "bin")
        os.makedirs(bindir)
        fake = os.path.join(bindir, "claude")
        with open(fake, "w") as f:
            f.write(f'#!/bin/sh\nexec "{sys.executable}" "{os.path.join(FIX, "sleeping-claude.py")}" "$@"\n')
        os.chmod(fake, 0o755)
        pidfile = os.path.join(self.tmp, "session.pid")
        env = dict(os.environ, PATH=bindir + os.pathsep + os.environ["PATH"], RUN_BATCH_TEST_PIDFILE=pidfile)
        driver = subprocess.Popen([sys.executable, os.path.join(ROOT, "tools", "run-batch.py"), "--repo", self.repo],
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        session = None
        try:
            deadline = time.monotonic() + 20
            while not (os.path.exists(pidfile) and rb.read(pidfile).strip()):
                self.assertLess(time.monotonic(), deadline, "the fake session never started")
                self.assertIsNone(driver.poll(), "the driver exited before its session started")
                time.sleep(0.05)
            session = int(rb.read(pidfile))
            driver.send_signal(sig)
            out, _ = driver.communicate(timeout=30)
            self.assertNotEqual(driver.returncode, 0, out)
            deadline = time.monotonic() + 15
            while True:
                try:
                    os.kill(session, 0)
                except ProcessLookupError:
                    break
                self.assertLess(time.monotonic(), deadline, "the session outlived the driver")
                time.sleep(0.05)
            return out
        finally:
            if driver.poll() is None:
                driver.kill()
            if session:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(session, signal.SIGKILL)

    def test_ctrl_c_stops_the_session_in_flight(self):
        out = self.interrupt(signal.SIGINT)
        self.assertIn("stopped with it", out)
        self.assertNotIn("Traceback", out)

    def test_a_kill_stops_the_session_in_flight(self):
        out = self.interrupt(signal.SIGTERM)
        self.assertIn("stopped with it", out)


PROBE = "d3766f3e-3420-4575-9be8-89e3d9dde61b"


class ModelAndEffort(Base):
    """The log names the model and effort each turn ran on, the session's and
    each subagent's. The stream carries no effort, so both are read from the
    session's transcript. The fixture under projects/ is a real headless
    session that dispatched one subagent, reduced to each response's
    timestamp, model and effort."""

    def setUp(self):
        super().setUp()
        self.projects = os.path.join(self.home, ".claude", "projects")
        shutil.copytree(os.path.join(FIX, "projects"), self.projects)
        self.transcript = os.path.join(self.projects, "-fixture-repo", PROBE + ".jsonl")

    def latest(self):
        return rb.read(os.path.join(self.state, "run-batch", "latest.log"))

    def test_session_and_subagent_read_from_a_real_transcript(self):
        self.assertEqual(rb.ran_on(PROBE, {}),
                         ["claude-opus-5-5 at high (session)",
                          "claude-opus-5-5 at high (workflow-kit:skeptic-reviewer)"])

    def test_a_later_turn_reports_only_its_own_responses(self):
        seen = {}
        rb.ran_on(PROBE, seen)
        self.assertEqual(rb.ran_on(PROBE, seen), [])
        with open(self.transcript, "a") as f:
            f.write(json.dumps({"type": "assistant", "effort": "medium",
                                "message": {"role": "assistant", "model": "claude-sonnet-5-5"}}) + "\n")
        self.assertEqual(rb.ran_on(PROBE, seen), ["claude-sonnet-5-5 at medium (session)"])

    def test_a_subagent_dispatched_twice_in_a_turn_is_one_counted_line(self):
        sub = os.path.join(self.transcript[:-len(".jsonl")], "subagents")
        first = next(f[:-len(".jsonl")] for f in os.listdir(sub) if f.endswith(".jsonl"))
        for ext in (".jsonl", ".meta.json"):
            shutil.copy(os.path.join(sub, first + ext), os.path.join(sub, "agent-second" + ext))
        self.assertEqual(rb.ran_on(PROBE, {}),
                         ["claude-opus-5-5 at high (session)",
                          "claude-opus-5-5 at high (workflow-kit:skeptic-reviewer, 2 dispatches)"])

    def test_a_session_with_no_transcript_says_so(self):
        self.assertEqual(rb.ran_on("no-such-session", {}), ["no transcript found, so model and effort are unknown"])

    def test_log_names_them_after_the_turn_and_the_terminal_does_not(self):
        self.stub([(None, reply("RESULT: blocked — x", PROBE))])
        rc, out = self.run_driver()
        log = self.latest()
        self.assertIn("    ran on: claude-opus-5-5 at high (session)\n", log)
        self.assertIn("    ran on: claude-opus-5-5 at high (workflow-kit:skeptic-reviewer)\n", log)
        self.assertLess(log.index("update-design: /workflow-kit:update-design"), log.index("ran on:"))
        self.assertLess(log.index("ran on:"), log.index("STOP at update-design"))
        self.assertNotIn("ran on:", out)


class ClosedBatch(Base):
    fixture = "closed"

    def test_closed_batch_refused(self):
        s = self.stub([])
        for flags in ((), ("--dry-run",)):
            rc, out = self.run_driver(*flags)
            self.assertNotEqual(rc, 0)
            self.assertIn("no open batch", out)
        self.assertEqual(s.calls, [])


if __name__ == "__main__":
    unittest.main()
