---
name: backlog-entry
description: Write one line up as a full entry in docs/backlog.org — look into it, then record what was seen, which files it touches and when it would be worth acting on, without asking anything back. Use whenever the user wants something remembered for later instead of done now — "add this to the backlog", "backlog this", "note this for later", "we should fix that some day" — even mid-task and even when all they give is a title. With --text it returns the entry and touches no file, for an unattended caller. Not for reviewing or sorting the backlog (use backlog-review), and not for starting work on an entry.
argument-hint: "[--text] <one line, with an optional file or region>"
model: opus
effort: medium
---

# Backlog Entry

Read the `org-conventions` skill bundled in this plugin (`${CLAUDE_PLUGIN_ROOT}/skills/org-conventions/SKILL.md`): its Backlog entries section is the format, and its path resolution, timestamp, inline markup and line-initial asterisk rules apply.

The input is one line, with optional context: a file, a region, an error. In a session, the conversation is context too, and an invocation with no line means what was just being discussed. If there is nothing to record either way, say so and STOP. `--text` as the first argument asks for the result as text (step 4).

Never ask the human anything, in a session or unattended. What you cannot settle becomes an open question in the entry. The entry may go unread until the next backlog review, so it has to make sense to someone who was not here.

1. **Look for it in the record.** Read the headings of `docs/backlog.org`, `docs/completed.org` and `docs/wontdo.org`, and the whole of any entry that may cover the same thing. In a git worktree the last two follow the same rule org-conventions gives for the first.

2. **Look into it.** Read whatever helps: the code, `git log`, GitHub, Jira, notes, any MCP server or plugin at hand. Go as far as a later reader needs to see what the line is about and why it matters, and no further: do not solve the problem or design the fix. Only read: the backlog is the one thing this skill changes, so run nothing that writes to the repo or to another system. A source you needed and could not reach is named in the entry as not checked.

3. **Decide what it is.**
   - *An open entry covers the same thing*: a dated LOGBOOK note on that entry, newest first, saying what was seen this time. Leave its heading, body and earlier notes alone.
   - *The match was finished or dropped*: a new entry that names the old one by its quoted title and says which file holds it.
   - *The match is unclear, or there is none*: a new entry. Name the near match by its title.

   A new entry's title says what is wrong or wanted, specific enough to recognize in a list. No priority and no size tag: those wait for triage. The body has these, in prose or short lists, and is as short as they allow. Leave out what you looked at and found beside the point:
   - the line as the human gave it, quoted, so a misreading can be caught later
   - what was seen, keeping what you checked apart from what you did not
   - the files it touches
   - "Act only if", and the condition that would make it worth doing
   - open questions, only those whose answer would change whether or how to act

4. **Give the result.**

   *Without `--text`*, write it into `docs/backlog.org` without showing it first. A new entry goes after the last entry of the file's main list; if the preamble says where captures go, follow that. If the file does not exist, create it with the lines org-conventions gives. The file may hold someone's unfinished edits: insert your own lines and touch no others, and do not commit. Run the line-initial asterisk check, then say in a line or two what was recorded, under which title, and that it is uncommitted.

   *With `--text`*, touch no file. The final message is the result and nothing else, with no code fence and no comment around it. Its first line is one of:
   - `NEW`
   - `NOTE <title>`, the title of the open entry exactly as its heading has it, without the keyword, priority or tags

   From the second line on comes the org text to insert: the whole entry after `NEW`, or after `NOTE` the one LOGBOOK item, starting at `- Note taken on`, with no drawer lines.

STOP. You are done when the entry or note is written, or returned as text. Do not start work on it, triage it, or change any other entry. If this came up in the middle of other work, that work is what comes next.
