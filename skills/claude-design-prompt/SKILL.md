---
name: claude-design-prompt
description: Write the one paste-in prompt that opens a Claude Design round, from the locked PRD and the repo's shipped decisions. Use at the opening of a design session in a repo that declares a `Design system:` line, when the initiative changes what a user sees, before the first visual question is asked or answered — and whenever the human asks for a Claude Design prompt. Not for a returned handoff: reading, ingesting, or adapting one is the brainstorm's job.
model: opus
---

# Claude Design Prompt

Read the `org-conventions` skill bundled in this plugin (`${CLAUDE_PLUGIN_ROOT}/skills/org-conventions/SKILL.md`) for how the active initiative directory is resolved and what marks a batch open.

This skill produces exactly one thing: a prompt, in chat, that the human pastes into a Claude Design session on the repo's declared design-system project. It is written from the locked PRD and the repo's shipped decisions, because the record ties the adaptation cost of a handoff to the prompt's content — literal values restated where the design system already had a token, placeholder variables that came back as tokens that do not exist, a direction that contradicted a shipped decision — not to when the prompt was written. The skill writes no file.

1. **Read the declared line.** The repo carries a `Design system:` line, read from its CLAUDE.local.md, else its CLAUDE.md (per org-conventions), of the form `Design system: <claude.ai/design project> via <re-sync command>` — the claude.ai/design project the prompt is pasted into, and the command that re-syncs that project from the repo. Both must be named; a line that names only one, or no line at all, means the repo has not declared a design system. Read the line; do not infer a design system from other prose in either file. When the repo has not declared one, say that the repo declares no design system and STOP.

2. **Resolve the active initiative** (per org-conventions). If the directory holds no `PRD.org` — a `PRD-draft.org` only, or nothing — say that the problem and scope are not settled, so Claude Design cannot be prompted yet, and STOP. The PRD conversation and the human's own rename of the draft settle them; do not read the draft as a stand-in. If `PLAN.org` exists and has an open batch — a batch heading without a gate record — say that a design round runs before user-stories or between batches, never inside an open batch (README.org's design-iteration rule), so the batch must be finished or gated first, and STOP. No `PLAN.org` at all is the ordinary case: the round is running before user-stories.

3. **Read the sources and ask the one question.** Read PRD.org, the `Local review:` line (CLAUDE.local.md, else CLAUDE.md), the repo-level `docs/decisions.org`, and any further record CLAUDE.md names as binding for what the UI shows (a repo may keep visual rulings in a file beside the decision log, and a ruling there binds as a D-entry does); then DESIGN.org if it exists — a round between batches — otherwise SKETCH.org. Once DESIGN.org exists, SKETCH.org is never read: DESIGN.org superseded it, and the sketch is kept only as a historical record. From those records, list the shipped decisions about what the UI shows that this initiative's screens touch: entries that fix something a user sees — a screen's content, a state, a label, an ordering, what is and is not displayed — on a surface this initiative changes. Decisions about internals are left off. Present the list in chat, numbered, each item in one sentence with its D-number, or the ruling's own heading when it carries none, so the human can check it, and ask the human exactly one question: which of these, if any, does this round reopen? Wait for the answer. The decisions the human did not reopen must not be contradicted by any direction (the decided list, below); the ones the human reopened are open for the round to explore (the reopened list). Ask nothing else — not the viewport, not what to include, not which directions to try.

4. **Write the prompt** in chat as one fenced block, for pasting into a Claude Design session on the declared project. It is written for an agent that does not have the repo, so everything it needs is in the prompt itself, in words it can act on. Its parts, in order:

   - *The problem and the outcomes*, in user terms, restated from the PRD's Problem and Success Criteria — what hurts, for whom, and what a user would observe if it worked. No SC numbers, no file paths, no document names.
   - *What is out of scope*, from the PRD's Out of Scope section, and from DESIGN.org's own Out of Scope section when that document exists.
   - *The design-system instruction*: build from the attached design system — use its named tokens and conventions for every value and pattern it covers; where a value is needed that the system lacks, name it as a proposed new token, with the purpose it serves, rather than writing a literal.
   - *The decided list*, marked as decisions that no direction may contradict, and *the reopened list*, marked as open for this round — each item a sentence the agent can act on, from step 3. D-numbers stay in the chat list; the prompt carries the decisions in words only.
   - *The frame*: the viewport read from the `Local review:` line, when that line exists. When it does not, the prompt says nothing about a viewport — no guessed frame.
   - *The deliverable*: a handoff whose README describes each direction in words — what it shows, how it differs from the others, which tokens it uses and which it proposes — since the README, not the prototype, is what crosses back into the repo.

   Nothing in the prompt is the skill's own visual opinion: no color, size, font, or component choice appears unless a shipped decision states it, and then in the decision's words. The skeleton the block fills in:

   ```
   <problem and outcomes, in user terms>

   Out of scope: <from the PRD, and from the design when it exists>

   Build from the attached design system: use its named tokens and conventions for every value and pattern it covers. Where you need a value the system lacks, name it as a proposed new token and say what it is for; do not write a literal.

   Decided — do not contradict:
   - <one sentence per decision>

   Open for this round:
   - <one sentence per reopened decision, or "nothing">

   Frame: <viewport from the Local review: line — omit this line entirely when the repo declares none>

   Deliver a handoff whose README describes each direction in words: what it shows, how it differs from the others, which tokens it uses and which it proposes. The README is what comes back to the repo.
   ```

5. **Hand back and STOP.** Tell the human: the brainstorm continues on the non-visual decisions while the round runs; visual decisions are taken when the handoff returns, in the brainstorm, under the repo's own adaptation rules; `/workflow-kit:promote-design` waits for it. Then STOP.

STOP. You are done when the prompt has been emitted and the hand-back given. This skill writes no file. It never reads, ingests, or adapts a handoff — the brainstorm does that.
