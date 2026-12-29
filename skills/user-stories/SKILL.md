---
name: user-stories
description: Break an approved design into implementation-ready user stories with embedded design excerpts, then emit PLAN.org. Use whenever the user asks to create stories, break down a design, generate a story set, or plan implementation from PRD.org and DESIGN.org — and use this INSTEAD of any generic plan-writing skill when the repo has a PRD.org/DESIGN.org document chain.
model: opus
---

# User Stories from PRD + Design

Read the `org-conventions` skill bundled in this plugin (`${CLAUDE_PLUGIN_ROOT}/skills/org-conventions/SKILL.md`) before writing any files.

The user may pass paths when invoking (e.g. `/workflow-kit:user-stories PRD.org DESIGN.org`); otherwise resolve the active initiative directory per org-conventions' path resolution and use its `PRD.org` and `DESIGN.org`. Read both fully before writing anything. Also read the `## Weight class` section (CLAUDE.local.md, else CLAUDE.md) — it selects the Definition of Done variant below.

Create user stories to implement the design in a `stories/` sub-directory adjacent to the PRD. The stories are written in org format and saved with numbered filenames for easy reference (e.g. `story-01-<slug>.org`).

User stories should be small and focused — each completable in one focused session ending in a demoable, test-passing state. Stories may bundle adjacent edits when they share an insertion point or are reviewed together (co-located AGENTS.md edits, for example). Order the set so the app is runnable (even if ugly) as early as possible. Target 6–10 stories for an MVP-class project; if you're producing many more, the stories are too small or the design is too big.

At work-grade, a contract that DESIGN.org states between two processes is built, both sides, by one story. The story whose excerpt carries the contract implements the side that writes each field or exit code and the side that reads it, and its Acceptance Criteria cover both. Split across two stories, each side passes its own review while the seam between them belongs to neither.

DESIGN.org's `* Rollout` section lists steps only the human can do (a deploy, a migration run against live data, a production check). Never excerpt it, and write no story and no Acceptance Criterion from it: a story is closed by a session working in the repo, and a criterion that waits on the human's live run cannot be met there. phase-close presents those steps to the human at the batch gate. Where Rollout says a behavior cannot be built or used until a step is done, do not write that behavior's stories in this run: end the story set before them, and tell the human which DESIGN.org sections are left for the next user-stories run, after the gate. If an excerpt from elsewhere in DESIGN.org states such a step as a requirement, surface it as a "# GAP:" comment instead of writing the criterion; it belongs in Rollout, and moving it there is a DESIGN.org edit, which is not this skill's to make. A DESIGN.org with no Rollout section has no such steps listed.

The Acceptance Criteria should be clear, verifiable, and center around the user experience, without delving into system internals or implementation details.

## AC drift guard

Acceptance Criteria must be consistent with both the embedded Design excerpt (see below) and the PRD's Success Criteria section in PRD.org. The intent of an AC should trace back to a specific PRD Success Criterion, cited as SC-n, even if the AC's wording is more specific than the PRD's. If you find yourself wanting to write an AC that goes beyond either the embedded Design excerpt or the PRD's intent — asking for more examples, more file scope, or behavior the spec does not cover — stop. Either narrow the AC to match what the spec says, or surface the gap as a comment for the human to resolve before the story is finalized. Acceptance criteria that drift past the embedded spec create the same problem the embedding was meant to prevent.

Tracing runs both directions. Outward: no AC may exceed the excerpt or the PRD's intent. Inward: every requirement the embedded excerpt explicitly enumerates for this story's scope must be either covered by an AC or surfaced as uncovered — quoting a requirement in the excerpt and then omitting it from the ACs is the same drift in reverse.

Where the design is silent on a detail an AC would need to state (a location, a threshold, a behavior), do not resolve the silence — write the AC at the design's level of specificity, or surface the gap as a "# GAP:" comment in the story for human adjudication. "# GAP:" is the greppable convention for surfaced gaps. An alternative the design leaves open ("A or B", "either X or Y") is a gap of the same kind: the AC does not pick a side — write it at the design's level of specificity or surface the choice as a "# GAP:" comment. A side picked in an AC is a design decision made where no decision is recorded.

Example Acceptance Criteria for documentation work:

```org
* Acceptance Criteria

** [ ] The integration document INTEGRATION.md lists the five subsections as a nested numbered list.
```

Example Acceptance Criteria for code work:

```org
* Acceptance Criteria

** [ ] The Build Plan Verifier's prior-art check rules list contains the four new category-choice rule identifiers.
** [ ] The artifact validation requires the `category_choice_rationale` field on every artifact.
```

## Story structure

Each user story includes, at a minimum:

1. A "Design" section containing a link to DESIGN.org and the verbatim relevant content from it for that story's scope (see DESIGN EXCERPT SCOPE below).
2. The User Story in standard "As a / I need / so that" form.
3. Acceptance Criteria as checkbox TODOs.
4. The Definition of Done for the declared weight class, copied verbatim from the matching block below, plus the visual review item when its conditions hold (see Definition of Done — visual review item).
5. A "Technical Notes" section for implementation details relevant to the story but not part of the acceptance criteria. The Technical Notes reference the Design excerpt as the source of truth for the spec, with DESIGN.org as broader context only. Dependencies on previous stories are noted here ("This story depends on Story N because ..."). The Technical Notes also tell the implementer to read the Plan LOGBOOK entries of earlier stories in PLAN.org before starting — notes an earlier story left for this one ("for Story N") live there, not in this file.

## Definition of Done — work-grade weight class (verbatim)

```org
* Definition of Done

** [ ] All acceptance criteria have been either met or have had a documented removal or deferral
** [ ] Unit tests written and passing for all context functions
** [ ] Integration tests written and passing for all user flows in this story
** [ ] moduledocs have been reviewed and updated if appropriate
** [ ] Code follows style guidelines in CLAUDE.md
** [ ] The repo's declared ~Verify command:~ (CLAUDE.local.md, else CLAUDE.md; default ~mix check~) passes without errors
```

## Definition of Done — personal-mvp weight class (verbatim)

```org
* Definition of Done

** [ ] All acceptance criteria have been either met or have had a documented removal or deferral
** [ ] Tests written and passing for the acceptance criteria in this story
** [ ] Code follows style guidelines in CLAUDE.md
** [ ] The repo's declared ~Verify command:~ (CLAUDE.local.md, else CLAUDE.md; default ~mix format --check-formatted~ and ~mix test~) passes without errors
```

## Definition of Done — visual review item (conditional, verbatim)

A story's Definition of Done gains one more item, appended after the weight-class block, when both of these hold:

1. The story's Design excerpt touches visuals — it includes content from a Screens section of DESIGN.org, or it specifies styling (layout, color, typography, spacing, CSS).
2. The repo carries a `Local review:` line, read from its CLAUDE.local.md, else its CLAUDE.md, of the form `Local review: <viewport> via <staging mechanism>` — the viewport visual work is reviewed at, and the mechanism that stages a reviewable state for that review. Both must be named; a line that names only one, or no line at all, means the repo has not declared a local review. Read the line; do not infer a local review from other prose in CLAUDE.local.md or CLAUDE.md.

The item applies at every weight class; the `Local review:` line is its gate, not the weight class. When either condition fails, omit the item — do not add it with a guessed viewport or staging step. Copy the item verbatim; the viewport and the staging mechanism are read from the `Local review:` line when the review is done and are never written into the story.

```org
** [ ] The story's visual changes were viewed at the repo's declared review viewport, in a state staged through its declared staging mechanism (~Local review:~ line in CLAUDE.local.md, else CLAUDE.md), before close-out — a screenshot at that viewport is the evidence
```

## DESIGN EXCERPT SCOPE

The Design excerpt section contains the verbatim relevant content from DESIGN.org for that story's scope:

- For documentation-only stories (AGENTS.md / INTEGRATION.md / README.md prose edits): copy the entire `#+begin_src markdown ... #+end_src` block(s) from DESIGN.org. Include surrounding sentences that name the insertion point in the target file ("after the existing first paragraph of Step 7", "at the start of the X subsection"). Do not paraphrase — copy the design's prose exactly.

- For code stories (verifier internals, mix tasks, test files): copy the relevant `#+begin_src elixir` / `#+begin_src json` blocks plus the surrounding prose that explains behavior, integration points, and constraints. Include "What stays the same" or equivalent constraint paragraphs where they apply.

- For test stories (shape tests, coverage tests, seeded fixtures): copy the assertion shape, helper definitions, fixture file contents, and the verification criteria.

Scope each excerpt tightly to what the story implements. If a story covers two adjacent design subsections, include both. Do not include unrelated parts of the same workstream. Do not modify the design's prose during extraction; if something looks wrong, flag it but copy the existing version. A relative link's path is the one thing rewritten, per org-conventions' citation form.

## Emit the plan

After the story set is written, review the stories and observe any dependencies they may have on each other. PLAN.org lives alongside the PRD in the initiative directory; each story is listed in the order you determine as an org TODO linking to its story file, under a batch heading, and the plan links to DESIGN.org.

If PLAN.org is absent, create it from the repo-local `templates/PLAN.org` if present, otherwise `${CLAUDE_PLUGIN_ROOT}/templates/PLAN.org`, and place this run's stories as the first batch — label the batch from the given phase scope if any was passed, else "Batch 1".

If PLAN.org already exists, first verify no batch is open — an open batch is a batch heading without a gate record (see org-conventions). An open batch may be inserted into only with explicit human authorization for this run: quote the authorization back to the human, then insert the new story or stories into the open batch instead of opening a new one, and write a LOGBOOK note on each inserted story's own heading (per org-conventions; one on the batch heading would close the batch) recording (a) the insertion and a link to the inserted story/stories, (b) the evidence motivating it, (c) the authorization quoted back.

Absent that authorization: if a batch is open, STOP and surface it: generating a new batch over an open one breaks gate orientation, and the open batch must be closed at a gate first. Otherwise append this run's stories as a new batch heading after the existing batches. Never modify prior batches or their gate records.

STOP. You are done when the stories and PLAN.org exist. Do not begin implementing.
