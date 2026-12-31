---
name: org-conventions
description: The single source of truth for org-mode formatting in the document chain — LOGBOOK drawers, timestamps, checkbox semantics, Decision Log entries, Advisories, batches and gates, and per-document mutability. ALWAYS read this before writing any LOGBOOK entry, Decision Log entry, Advisory, or checkbox state in PRD.org, DESIGN.org, PLAN.org, or stories/ files, and before creating any of those files.
---

# Org Conventions

This skill is the single source of truth for org-mode formatting used across the document chain (PRD.org, DESIGN.org, PLAN.org, stories/). Any skill writing a LOGBOOK entry, Decision Log entry, Advisory, or checkbox state MUST follow these conventions exactly. Do not improvise variants. Formatting conventions change here and nowhere else.

## Document chain format rule

All durable planning artifacts are org format, never markdown: PRD.org, DESIGN.org, PLAN.org, and every file under stories/. Ephemeral scratch output (brainstorm specs, subagent reports) may be any format. Do not hard-wrap lines in org documents; let lines flow naturally.

## Document chain location

The document chain for an initiative lives in a date-stamped initiative directory: `docs/YYYY-MM-DD-<initiative-slug>/` containing PRD.org, DESIGN.org, PLAN.org, and `stories/`. One initiative = one chain; phases of the same initiative share the directory (a new dated directory means a new PRD, not a new phase). `retro.org` lives alongside them: phase-close appends one batch section per gate crossed, holding the per-story metrics table, session observations, and a human-only Retro subheading. `SKETCH.org`, when present, sits beside PRD.org: scratch parked during the PRD conversation, the starting material for the design brainstorm, org like the rest, and never a chain document.

Path resolution, in order: (1) the `Active initiative:` line in the repo's CLAUDE.local.md — never CLAUDE.md: which chain is active is one person's working state, and a shared CLAUDE.md is not always that person's to edit; CLAUDE.local.md stays git-ignored — (2) the repo root (legacy layout). When neither names a chain, ask the human which initiative is active; never pick a `docs/*/` directory by date. Filenames inside the directory stay canonical uppercase (PRD.org, DESIGN.org, PLAN.org) — the prd-lock hook matches `*PRD.org` at any depth, and lowercase names escape the lock.

The `Verify command:` line, the `## Weight class` section, the `Local review:` line and the `Design system:` line are each read from the repo's CLAUDE.local.md, else its CLAUDE.md. Each is looked up on its own: when both files carry the same declaration, CLAUDE.local.md's is the one that applies; when only one file carries it, that file's applies; when neither does, the declaration is absent (no `Verify command:` means the weight-class default, no `Local review:` means the repo has not declared a local review, no `Design system:` means the repo has not declared a design system). In a shared repo, CLAUDE.md is the team's and the kit is one person's workflow, so these four declarations live in that person's uncommitted CLAUDE.local.md; in a repo the person owns, they are repo facts and stay in the committed CLAUDE.md. The `Active initiative:` line is not one of them: it is read from CLAUDE.local.md only, as above.

In a git worktree, git-ignored files exist in the main worktree only: a worktree checks out tracked files, and anything ignored that is written into it is deleted with it. The main worktree is the directory above the path `git rev-parse --path-format=absolute --git-common-dir` prints; from the main worktree itself, that is the current directory. So "the repo's CLAUDE.local.md" is always the main worktree's: read it there, edit it there, and never create one in a worktree. A chain path (an initiative directory) and the repo-level files `docs/learnings.org`, `docs/decisions.org` and `docs/backlog.org` follow `git check-ignore`: an ignored path is read and written in the main worktree, by its absolute path there; a tracked path stays in the current worktree, whose branch commits it. `git check-ignore` answers for a path that does not exist yet, so an initiative started in a worktree is created where it will survive. CLAUDE.md is tracked and is read in the current worktree.

## Lessons file

Lessons live at the repo level, never inside an initiative directory: `docs/learnings.org` is a single cumulative file across initiatives (project-setup seeds it). One dated entry per learning, newest first; update rather than duplicate; delete entries that prove wrong. Wherever this skill or another names a "lesson candidate," this file is the destination.

## Set-aside ideas

Ideas the PRD conversation sets aside are recorded at the repo level in `docs/backlog.org`, never inside an initiative directory: one entry per idea, in the format below, its body carrying the verdict, the reason in the human's words, and any lines parked in SKETCH.org. create-prd creates the file with a `#+title:` line and the `#+TAGS:` line if absent. An entry is reopened by starting a new PRD conversation from it.

## Backlog entries

Every entry in `docs/backlog.org`, whatever wrote it, has one shape, in every repo:

```org
* TODO [#B] <title> :<size>:
:PROPERTIES:
:CREATED:  [2026-12-28 Mon 13:54]
:END:
:LOGBOOK:
- Note taken on [2026-12-28 Mon 13:54] \\
  <what was found, ruled or changed>
:END:
<what was seen, the files it touches, what would make it worth doing>
```

- The keyword is `TODO` while the entry is open, `DONE` when it is done, and `KILL` when it is dropped. The priority and the size tag are left out until the entry is triaged, at a backlog review or when it is pulled.
- The size tag is one of two, in every repo: `oneshot` is work for one session from a single prompt, however small, and `promote` is a candidate for an initiative of its own, starting with a PRD. A triaged entry carries exactly one of them. The file declares them under its title with the `#+TAGS:` line shown after this list. Any other tag a repo uses is its preamble's to explain, and never stands in for a size.
- `:CREATED:` is when it was written down. The drawer is there once there is something to log, newest note first, and holds as many notes as the entry has gathered.
- Entries carry no ID. One entry refers to another by its quoted title, never by "above" or "below", which a re-sort makes wrong. A retitled entry's note keeps the old title, so a search still finds it.
- `docs/completed.org` and `docs/wontdo.org` hold entries moved from the backlog and keep this shape.

```org
#+title: Backlog
#+TAGS: oneshot(o) promote(p)
```

A file that predates this format keeps its old entries until someone converts them; new entries use it. Size tags are the exception: a backlog review puts them on every open entry, old ones included.

## Document chain & version control

- Chain documents are committed in doc-only commits, never mixed with code changes. Code commits carry code; doc commits carry chain documents.
- Chain documents enter version control at their canonical moments only: the PRD at lock (the human rename is the approval act; the lock commit follows it), the DESIGN at canon approval, and thereafter each update-design pass (D-entry + body edit + Advisory) as its own doc commit. Working drafts and intermediates are never committed. The shared decision log `docs/decisions.org` rides in the doc commit of the pass that minted its entry.
- The brainstorm spec is never committed. It is scratch material supporting PRD and DESIGN drafting; the DESIGN supersedes it. `docs/superpowers/specs/` is permanently gitignored. Nothing that survives to a document's first commit may reference the brainstorm spec or SKETCH.org by section number or line — rejected alternatives drawn from either are restated in words so the entry is self-contained.
- A Claude Design handoff bundle, and any Claude Design or Artifact canvas, is scratch — outside git, editable after the fact, cited by no chain document as something to follow. The brainstorm spec records each adopted visual decision as prose complete enough to implement from without the bundle. A durable document may name a handoff as provenance (as Decision Log entries do), never as a dependency.
- `SKETCH.org` rides in the PRD lock commit — it records what the human was thinking when the contract was set — and is edited freely afterward, with no commit discipline, until DESIGN.org exists.

## Batches and gates

PLAN.org organizes stories under batch headings. A batch is the unit of work that ends at a gate; "Phase N" is an optional label on a batch heading — decoration, never load-bearing.

Orientation is structural, not nominal: the gate record (a LOGBOOK entry on the batch heading, written by phase-close) doubles as the closed-marker. The open batch is the batch heading without a gate record. At most one batch is open at a time. A legacy PLAN with no batch headings is one open batch.

A LOGBOOK on a batch heading is read as the gate record whatever it says, so nothing else is ever logged there. A story inserted into an open batch is recorded on that story's own heading, never on the batch heading. That heading is the one place a drawer may hold two notes: when update-design later has something to record for the story, its note goes in the same drawer, above the insertion note, which stays as written.

The PRD may declare gate criteria (what must be verified at gates, e.g. on-device checks); the PLAN must carry the batch structure. A single-batch initiative satisfies this trivially and never thinks about phases.

Gate record format: a standard single-note LOGBOOK drawer on the batch heading — timestamp, checks run, verdict, advisories withdrawn/promoted counts, the builder's readings, the missing review, and the design-system re-sync outcome. The missing review is the sentence "no whole-branch review was found", present only when phase-close found none and the human did not name one, so that whoever carries out a deferred Rollout later reads it there. The builder's readings are the calls a story made on the design's behalf and logged in the PLAN (one reading where the text allowed another, a gap filled, a departure), listed under the label `Builder's readings:`, each with its story and the human's ruling, accepted or reversed, and for a reversed one what was done about it; the field is present only when phase-close found any, and a reading the human did not rule on is never recorded as accepted. The re-sync outcome is present only when phase-close's re-sync step ran — the repo declares a `Design system:` line and a story in the batch passed the visual test — and reads as the human reported it: re-synced, or deferred with the human's reason. A gate record for a batch that skipped the step carries no re-sync field, and a re-sync the human did not report as run is never recorded as run.

## Story file naming

Stories live in a `stories/` subdirectory adjacent to the PRD, saved with a numbered filename for easy reference: `story-01-<slug>.org`, `story-02-<slug>.org`, ...

## Checkbox state semantics

- `[X]` — done, with evidence recorded in a LOGBOOK entry
- `[ ]` — not done, with what is missing recorded in a LOGBOOK entry
- `[-]` — deferred, with the reason recorded in a LOGBOOK entry

## Capturing timestamps

Timestamps reflect the ACTUAL time of the entry, never an invented or reused time. Run the `date` shell command immediately before writing each entry: every bracketed timestamp in chain documents (LOGBOOK notes, gate records, Advisory headings) is an org-native inactive timestamp, captured via `date '+%Y-%m-%d %a %H:%M'` and wrapped in brackets: `[2026-07-11 Sat 14:22]`.

D-entry dates like `(2026-07-10)` are inline notation, not org timestamps — this rule does not apply to them. Gate records are LOGBOOK notes and use the LOGBOOK entry format.

Run `date` per item, not once per session — entries written at different times carry different timestamps.

## Inline markup

Inline markup: ~code~ for anything a language would parse — identifiers, module/function names (~BearCub.Chores~, ~list_extras/2~), expressions, shell commands (~mix precommit~), file paths. =verbatim= only for literal non-code strings quoted exactly — stored values (=morning=), config keys, log output. When unsure, prefer ~code~.

## Line-initial asterisks

No line in body or LOGBOOK text may begin with an asterisk unless it is intentionally an org heading. Quoted code or error output that happens to start a line with `*` (e.g. Elixir error text) parses as an org level-2 heading and silently corrupts document structure — and LOGBOOK evidence quotes error text constantly. When quoting such text: reflow so the `*` lands mid-sentence, or wrap it in a `#+begin_src`/`#+begin_example` block. Self-check: run `grep '^\*\*'` on the file before finishing any org write.

## LOGBOOK entry format

LOGBOOK entries follow org-mode's native LOGBOOK drawer convention. Each item gets a single drawer with a single timestamped note. The entry describes _how_ the item was verified (for `[X]`), _what is missing_ (for `[ ]`), or _why it was deferred_ (for `[-]`).

For met items:

```org
** [X] <criterion text>
:LOGBOOK:
- Note taken on [2026-05-06 Wed 14:32] \\
  <verification description, naming concrete evidence: test name, command run, file path and line, etc.>
:END:
```

For deferred items:

```org
** [-] <criterion text>
:LOGBOOK:
- Note taken on [2026-05-06 Wed 14:32] \\
  Deferred — <reason; e.g., "not applicable to documentation-only stories" or "no context functions in this story">
:END:
```

For not-met items:

```org
** [ ] <criterion text>
:LOGBOOK:
- Note taken on [2026-05-06 Wed 14:32] \\
  Not met — <description of what's missing or why it could not be verified>
:END:
```

The LOGBOOK contains a single entry per item. Multi-line detail goes inside that single entry's body, separated by line breaks (use `\\` at end of a line for org-mode's hard line break, or write as a single paragraph). Do not create multiple LOGBOOK entries per item.

Plan-level LOGBOOK entries (status updates, implementation observations, decisions, deferrals) use the same single-drawer, single-note format:

```org
:LOGBOOK:
- Note taken on [2026-05-06 Wed 14:32] \\
  <description of status update, decision, observation, or deferral>
:END:
```

## Decision Log

A decision entry is the permanent record of a judgment call: a fork where a competent person could have gone the other way, which way was chosen, and why — including the rejected alternative when one was seriously considered. Creation threshold: would a plausible future reader choose otherwise if the reasoning weren't recorded? If yes, record it. Renaming a variable is not a decision entry; choosing emoji icons over an asset pipeline is.

Its referent is the system being built, never the document describing it.

Location: the repo-level shared log `docs/decisions.org` (project-setup seeds it) — one monotonic D-sequence per repo, across all initiatives, appended newest last, never inside an initiative directory. DESIGN.org's `* Decision Log` section holds no entries — only a pointer to the shared log. In repos adopted mid-stream, earlier entries remain in situ in their historical chains, in the older list format — no retroactive surgery; the shared log starts at the next number (the highest existing number anywhere in the repo, plus one), with a header noting where the historical ranges live.

Format: each entry is a heading in the shared log with a `:CUSTOM_ID:` (the lowercase D-number), so citations are real org links rather than grep targets:

```org
* Dn (YYYY-MM-DD) — terse title
:PROPERTIES:
:CUSTOM_ID: dn
:END:

What was decided; compressed rationale; rejected alternative if one was live; what it settles (FR-x, PRD deferrals); → § pointers to where the body reflects it.
```

- Lookup: an entry starts at its level-one heading. Print one with `awk '/^\* /{p=/^\* D27 /} p' docs/decisions.org` (here D27) rather than reading the whole log.
- → § pointers target PRD or DESIGN sections only. Pre-chain working documents (the brainstorm spec) are never pointer targets: a rejected alternative that originated in the brainstorm is restated in words within the entry, never cited by spec section.
- Once the log serves more than one chain, "settles" targets and → § pointers are chain-qualified with the initiative slug (e.g. "settles extras/SC-2", "→ extras/Key Behaviors") — bare "FR-13"/"§6" is ambiguous across initiatives.
- Citation form: from a chain document, `[[file:../decisions.org::#d27][D27]]` (path relative to the citing file, so from `stories/` it is `../../decisions.org`; text copied into a file in another directory has its link paths rewritten for that directory, which does not count as changing the text); within the shared log, `[[#d27][D27]]`. Historical list-format entries keep their bare `(Dx)` citations — the link convention applies from adoption forward, no retroactive conversion.

Example — an entry, and an Advisory line citing it as a link:

```org
* D27 (2026-07-12) — Extras are chore rows with routine = nil
:PROPERTIES:
:CUSTOM_ID: d27
:END:

Extras reuse the chore table with ~routine = nil~ rather than a parallel ~extras~ table; one query path and one component tree serve both. Rejected: a separate extras schema — two shapes of the same concept drift apart. Settles extras/SC-2. → extras/Key Behaviors.
```

and, in that initiative's DESIGN Advisories: `Rationale: [[file:../decisions.org::#d27][D27]].`

Created at three moments:

- design-time (through canon approval) — minted freely, entry and body born together, no pairing machinery;
- implementation-time (post-canon, via update-design) — the full three-step applies: mint the D-entry, make the body edit, issue the Advisory citing the D-number;
- amendment-time — the design consequences a PRD Amendment forces get D-entries like any other pivot.

Append-only, forever. A decision entry cannot become wrong; it records that a judgment happened. A reversed decision gets a new entry citing the old (`Dn — supersedes Dm: ...`); the old entry stays.

Overrule protocol — eager notice, lazy repair, owner-only writes. When a session's pivot overrules a decision another chain relies on, that session's whole obligation is a loud supersession entry in the shared log: cite the old D-number as a link, and state the superseded position explicitly (advisory-style payload) wherever the dead position could trap a later reader. Each open chain reconciles with supersessions that touch it at its own gates — never earlier, and never by the overruling session. A session NEVER writes into another chain's documents.

Accepted risk: two concurrent sessions can mint the same next number. Rare while working solo; the gate repairs it — renumber the later-committed entry and fix its citations. A numbering repair is not a decision and mints nothing.

Referenced by: document bodies inline as citation links (see the citation form above); Advisories (the why behind a notice); CLAUDE.md invariants (curated distillations); fresh sessions and design reviews (rejected alternatives fence off relitigation); Amendment analysis (the → § trail shows what an amendment invalidates); initiative-close extraction (survived decisions become confirmed-approach lessons).

Only what a D-entry records carries decision authority. Body prose that goes beyond what a D-entry settles is session-authored implementation guidance, not contract — it yields to owner preference without ceremony.

## Advisories

Purpose: active notices to future sessions reading this document cold — positions the document previously took that no longer hold. The primary consumer is the next agent session; git holds the permanent history, but a stateless reader will not run `git log`, so the working set of protective deltas lives in the document.

Payload rule: Each advisory's payload is the SUPERSEDED position, stated explicitly — what this document used to say, and why it still looks attractive. The current position is already in the body; do not restate it as the entry's substance. Test before writing: could a reader reconstruct the old position from this entry alone? "§5 tap target adjusted" fails. "§5 tap target raised from 72 px to 88 px" passes. An entry that fails this test is a commit message, not an advisory, and protects no one.

Issuance rule: an Advisory is issued only where a superseded position could trap a future reader — never as a mutation record. The test is the payload litmus itself: if there is no superseded position worth stating, there is no advisory. Additive or neutral body edits get no entry; git and the gate's reconciliation pass own mutation completeness. An advisory's "Sections affected" line may name a section only if that section's superseded position is stated in the payload — naming an affected section without stating what it used to say is the litmus failure in disguise.

Format: `** [YYYY-MM-DD Day HH:MM] <heading naming what no longer holds>`, then an italic `/Sections affected: .../` line, then prose. Timestamp via `date '+%Y-%m-%d %a %H:%M'`, wrapped in brackets. Appended under `* Advisories`, newest last.

```org
** [2026-07-10 Fri 16:40] §11 no longer permits async DB tests (D24)

/Sections affected: §11 Testing strategy/

Earlier versions of this document specified ~async: true~ on the ConnCase LiveView tests. Do not reintroduce it, even though it looks like an easy win: ~ecto_sqlite3~'s SQL.Sandbox collides under concurrent per-test write transactions ("Database busy"), and ~busy_timeout~/WAL are not the fix — they're already adapter defaults. Rationale: [[file:../decisions.org::#d24][D24]].

** [2026-07-13 Mon 09:12] §5 chore-row tap target raised from 72 px to 88 px

/Sections affected: §5 Kiosk layout/

This document previously specified ~72 px minimum tap height; on-device QA showed misses. If you're reading old excerpts, story fixtures, or CSS referencing 72, they're stale — 88 px is the floor. No D-entry: this is a corrected value, not a decision.
```

**An Advisory without a corresponding DESIGN body edit is never correct.** If an implementation decision clarifies something the design already says correctly, it belongs in the Plan LOGBOOK, not here. Decision-driven advisories cite their D-number; repair-class advisories (corrected errors, not judgments) mint no D-entry. Reciprocally: **a post-canon D-entry claiming a → § effect without a paired Advisory is equally suspect** — drift is detectable from both directions.

Lifecycle: issued post-canon only (pre-canon edits have no prior readers to protect). Withdrawn — deleted, not annotated — at a gate, once no reader could plausibly reintroduce the superseded position. Withdrawal is also promotion review: a withdrawn advisory that generalizes beyond this project is a lesson candidate, reported at the gate. Git remains the permanent archive.

## Mutability policy per document

- **PRD.org** — invariant contract. Human-only edits via the Amendment protocol (see the template). Agents NEVER edit this file; a PreToolUse hook enforces the lock. If work appears to conflict with PRD Success Criteria, stop and surface for a human decision.
- **SKETCH.org** — scratch. Freely editable by anyone until DESIGN.org exists; never cited by any chain document; superseded by DESIGN.org on contact.
- **DESIGN.org** — adaptive mechanism. Body edits allowed when new information surfaces, always paired per the Decision Log / Advisories rules above.
- **docs/decisions.org** — append-only shared log across initiatives. Entries are never edited or deleted; a reversal or overrule is a new entry citing the old. The only sanctioned repair is the gate's duplicate-number fix.
- **PLAN.org and stories/** — execution state. Updated freely per the skills that own them, with LOGBOOK evidence.
- **retro.org** — append-only per batch. phase-close writes a batch section once, at gate close; Metrics tables are never edited afterward (a wrong number is a script bug, fixed in the kit, and the corrected table is a new note beneath the old, not a replacement); the Retro subheading is human-only.
