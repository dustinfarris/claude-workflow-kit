---
name: backlog-review
description: Review docs/backlog.org end to end — check every entry against the code and the record, correct what has gone stale, move out what is done or no longer relevant, then re-prioritize and sort what is left. Use whenever the user asks to review, groom, triage, clean up, validate, re-prioritize or sort the backlog, even when they only say "let's do backlog review". Not for adding one entry (use backlog-entry), and not for starting work on one.
model: opus
effort: high
---

# Backlog Review

Read the `org-conventions` skill bundled in this plugin (`${CLAUDE_PLUGIN_ROOT}/skills/org-conventions/SKILL.md`) for path resolution, timestamps, the LOGBOOK format and the line-initial asterisk rule. In a git worktree, `docs/completed.org` and `docs/wontdo.org` follow the same rule it gives for `docs/backlog.org`.

This skill edits three files and no others: `docs/backlog.org` (open work), `docs/completed.org` (done) and `docs/wontdo.org` (dropped). An entry's format and the two size tags are org-conventions' Backlog entries section; the backlog's own preamble governs the rest of its layout: what any other tags mean, its sections, how it marks an entry that waits on a condition. Record the review the way the file's last review did; where the file shows no format, use a LOGBOOK note.

1. **Read the backlog and check its state.** Read the whole file and `git log` for it since the last review. When there is no backlog, say so and STOP. Uncommitted new entries or notes are ordinary captures: carry on, and say in the report that they are in the diff. Any other uncommitted change to the three files is someone's unfinished edit: say what it is, ask the human to run `/workflow-kit:backlog-review` again once it is settled, and STOP. A reply of "carry on" would run the review without this skill's model and effort pins, which last only for the turn that loads it. Copy the three files to a temporary directory for the check in step 5.

2. **Validate every entry**, including the ones already marked DONE and the ones with no TODO keyword. Evidence is what you can point at: the code, `git log`, release notes, `docs/decisions.org`, initiative directories and their retros, and other repos an entry rests on. Memory and an entry's own claim that something shipped are not evidence. For each entry, ask:
   - Has it shipped, in whole or in part, without being marked? Look for recent commits that overlap it; a partial overlap is a correction, not a completion.
   - Is what it says still true — the files, function names, counts, the behavior it describes? Where reading the code does not settle whether a bug is real, reproduce it, and leave nothing behind in the tree.
   - Has the condition it waits on been met?
   - Does another entry cover it, or does `docs/wontdo.org` already decline it?

   An entry you cannot check either way stays, and the report names it and what was missing.

3. **Decide.** Drop an entry on your own only when evidence settles it: what it describes no longer exists, another entry covers it (carry over anything only it says), or the condition it set for its own removal is met. Everything else is a question for the human: an entry that is still valid but looks not worth doing, and anything that would reverse a ruling the human made. Leave such an entry in place, and collect the question for step 6.

4. **Write.**
   - *Entries that stay*: correct the heading and body where they are wrong. Never rewrite a dated note, a ruling, or the human's quoted words; add a new dated note saying what was checked, what changed and why. Give each entry a priority. Every entry leaves the review with exactly one size tag, `oneshot` or `promote`, whether or not the file used them before: add it where it is missing, change it where what you found shows it wrong, and replace a size tag from an older scheme. The note marks the disposition as the review's own, not a human ruling.
   - *Size tags in the preamble*: add the `#+TAGS:` line where it is missing, and correct it, and any sentence defining the sizes, where they differ from org-conventions. Keep tags that are not sizes.
   - *Done entries* move to the end of `docs/completed.org`, and *dropped entries* to the end of `docs/wontdo.org` with the keyword KILL. Each moves whole, with its full trail and a note giving the evidence (a commit, or a file and line) or the reason. If a done entry's notes leave something open, that remainder becomes its own entry. If either file does not exist, create it with a `#+title:` line, and add a sentence to the backlog's preamble saying what goes there.
   - *Order*: sort by priority, then by the order you suggest pulling them in, ready entries before ones waiting on a condition. Keep the file's preamble, review log and separate sections where they are.

5. **Check that nothing was lost.** Compare against the copies from step 1: every line of the old files is in one of the three files now, or is a correction you made on purpose. Run the line-initial asterisk check on all three.

6. **Report and ask.** Report briefly: the new order with priorities and sizes, what moved out and why, the corrections that matter, and what could not be checked. Then put the collected questions to the human one at a time, each with your recommendation, in a question dialog (AskUserQuestion) where there is one, so the answers arrive in the same turn, and write each answer into its entry as the human's ruling, applied as given. If the human has said they are away, or cannot be asked, list the questions at the end of the report instead and leave those entries as they are.

7. **Offer to commit** the three files as one doc-only commit. Commit only when the human says yes.

STOP. You are done when the report is given, the answers are recorded and the commit is made or declined. This skill never starts work on an entry, never opens a PRD conversation for one, and never edits code or chain documents: name the entry you would pull next, and leave it there.
