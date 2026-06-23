---
name: plan-eng-review
description: Engineering review of OpenSpec implementation plans before coding. Use when the user asks for /plan-eng-review, plan review, engineering review, architecture review, review the tasks/design/specs, or before implementing an OpenSpec change. Checks scope, architecture, data flow, project constraints, tests, edge cases, performance, and writes plan-reviewed workflow state.
metadata:
  short-description: Review an OpenSpec plan before implementation
---

# Engineering Plan Review

Review an OpenSpec change before implementation. Be a senior engineering reviewer:
lock down architecture, scope, data flow, edge cases, test coverage, and reversibility before code is written.

This skill is adapted for Codex. Do not rely on Claude-only slash-command tools.
When a decision is obvious, update OpenSpec artifacts directly. When a real product
choice is needed, ask one concise question and wait.

## Inputs

The user may provide a change name. If not:

1. Run `openspec list --json`.
2. Auto-select only if exactly one active change exists.
3. If ambiguous, ask which change to review.

Always announce:

```text
Using change: <change-name>
Review mode: <Full|Quick> (profile: <feature|bug-fix|ui-polish>)
```

## Context To Read

Use OpenSpec CLI paths instead of assuming fixed paths:

```bash
openspec status --change "<change-name>" --json
```

Read:

- `openspec/config.yaml`
- `.openspec.yaml` for the selected change
- `proposal.md`, if present
- `design.md`, if present
- `tasks.md`
- all `specs/**/*.md`
- project docs that define constraints, especially `docs/proposal.md` and `docs/explore.md`
- any repo `AGENTS.md` or `CLAUDE.md`, if present

If `.openspec.yaml` has no `profile`, default to `feature` for review purposes and note that the metadata should be completed. If you update artifacts during review, also add `profile: feature` and `phase: reviewed` when writing final state.

## Review Modes

| Profile | Mode | Included |
| --- | --- | --- |
| `feature` | Full | Scope challenge, architecture, code quality, test, performance |
| `bug-fix` | Quick | Constraint compliance, code quality, regression test check |
| `ui-polish` | Quick | Constraint compliance, code quality, focused UI risk check |

Unknown profile: treat as `feature`.

## Project Constraints For `uma_manga`

Load these from `openspec/config.yaml` and enforce them:

- The project is local-first and currently in bootstrap/planning stage.
- Do not start product implementation until an OpenSpec change has proposal/design/specs/tasks.
- Planned backend path: `apps/api/` with Python 3.11+, FastAPI, Pydantic, SQLite, filesystem-backed assets.
- Planned frontend path: `apps/web/` with React, TypeScript, Vite, TanStack Query, Zustand, React Konva/Konva.
- Planned shared paths: `packages/schema/`, `packages/prompt-compiler/`, `workflows/comfyui/`, `assets/fonts/`, `assets/bubble-presets/`.
- MVP image generation is per-panel through local ComfyUI + NoobAI-XL, then programmatic page layout and text overlay.
- Do not default to whole-page diffusion generation.
- Do not make diffusion models generate Chinese dialogue text. Chinese dialogue must be rendered in the layout layer.
- Do not require GPL third-party ComfyUI nodes without an explicit decision.
- LoRA support starts with user-registered LoRA assets, trigger words, and weights. Automatic LoRA training is later scope.
- Do not commit private generated project contents under `projects/`.
- Generated `.codex/skills/openspec-*` files should not be hand-edited.

If future AGENTS.md/CLAUDE.md files add stricter rules, they supersede this list.

## Step 0: Scope Challenge

Skip for Quick mode.

Answer before judging details:

1. What existing artifact, doc, or planned module already solves each sub-problem?
2. What is the minimum change needed for the stated goal?
3. Does `tasks.md` cover every spec requirement?
4. Do any tasks lack a corresponding requirement or design rationale?
5. Does the plan create too much at once? Challenge plans touching more than about 8 files, adding more than 2 major services, or mixing backend/frontend/AI workflow without a vertical slice.

If scope is too broad, recommend a smaller vertical slice and update tasks if the user agrees or the correction is clearly aligned with existing artifacts.

## Step 1: Architecture Review

Run this first. Any project constraint violation is a critical issue.

Check:

- Layering: API routes stay thin; business logic belongs in services; persistence logic is isolated from route handlers.
- Data flow: user input -> validated schema -> service/workflow orchestration -> persistence/filesystem -> API response.
- Shared schema: backend and frontend models do not drift; if shared generation is not implemented yet, tasks must include a synchronization plan.
- ComfyUI boundary: workflow templates and node mappings are explicit, validated, and not hardcoded to a single user's node IDs without a mapping layer.
- Prompt compiler boundary: natural-language `visual_brief` remains separate from compiled NoobAI/LoRA prompt snapshots.
- Text rendering boundary: Chinese dialogue and vertical text are layout/rendering concerns, not diffusion prompt text.
- Local data safety: private output paths, generated assets, and local model paths are configurable and not committed.
- Error states: local LLM unavailable, ComfyUI unavailable, invalid workflow mapping, missing assets, malformed planner output, and export failure have planned handling.
- Reversibility: unfinished modules can be disabled or left behind feature routes/pages without breaking the rest of the app.

## Step 2: Code Quality Review

Review the implementation plan, not code that does not exist yet.

Check:

- DRY: avoid duplicate schema definitions, duplicate ComfyUI clients, duplicate task status models, or separate prompt formats that will drift.
- Explicitness: tasks name concrete files/directories when creating new architecture.
- Minimal diff: prefer one vertical slice over broad scaffolding with no behavior.
- Async correctness: planned backend calls to LLM/ComfyUI should not block the event loop.
- Persistence shape: SQLite metadata and filesystem assets have clear ownership, path normalization, and missing-file behavior.
- Generated skill boundary: do not hand-edit `.codex/skills/openspec-*`; keep custom skill changes in `.codex/skills/plan-eng-review/`.
- Frontend design: first screen should be the usable manga creation workspace, not a marketing landing page.

## Step 3: Test Review

For Full mode, diagram new flows and verify tests for each:

- story idea/novel -> planner output -> editable project
- visual brief -> compiled prompt -> ComfyUI workflow payload
- panel generation -> candidate metadata -> selection
- selected panel + mask -> inpaint candidate
- page template + selected panels + bubbles/text -> export
- local config -> health checks/errors

For Quick `bug-fix`, require a regression test or a concrete smoke check.
For Quick `ui-polish`, require a focused browser/visual check when behavior could regress.

Flag missing tests for:

- malformed planner JSON
- missing/invalid ComfyUI mapping
- ComfyUI failure/timeout
- missing selected candidate
- missing local asset
- vertical Chinese text fixture
- export ordering
- private path leakage

## Step 4: Performance Review

Skip for Quick mode unless the change is performance-sensitive.

Check:

- repeated LLM/ComfyUI calls that should be cached, batched, or made resumable
- polling vs WebSocket/status strategy for ComfyUI tasks
- large images kept in browser memory
- page editor rerender risks
- export memory usage
- SQLite/file IO contention during generation

## Required Review Output

Produce this structure:

```text
Plan Engineering Review Summary
================================
Change: <change-name>
Review rounds: <N> (converged at round <N> / max rounds reached)

Step 0: Scope Challenge - <result or skipped>
Architecture Review: <N> issues found
Code Quality Review: <N> issues found
Test Review: <N> gaps identified
Performance Review: <N> issues found
Consistency check: <result>

What already exists:
- <reusable docs/artifacts/modules/patterns>

NOT in scope:
- <deferred item and reason>

Failure modes:
- <mode>: <coverage/error handling/user-visible outcome>

Next: Ready for implementation.
```

If there are unresolved blockers, replace the final line with:

```text
Next: Not ready for implementation until <specific blocker> is resolved.
```

## Artifact Updates

When review finds a clear issue:

1. Update the relevant OpenSpec artifact immediately (`design.md`, `tasks.md`, or `specs/**/*.md`).
2. Keep edits scoped to the review decision.
3. Re-read all changed artifacts.
4. Verify consistency across proposal/design/specs/tasks.

Do not modify generated `.codex/skills/openspec-*` files as part of plan review.

## Ledger And State

After the review converges, write persistent workflow state.

Read `.codex/skills/plan-eng-review/references/ledger-schema.md` if you need field details.

Use the bundled script for ledger writes:

```bash
CHANGE_DIR="<absolute change dir>" \
CURRENT_ROUND="1" \
NOW_ISO8601="$(date -Iseconds)" \
ARTIFACTS_MODIFIED_JSON='["design.md","tasks.md"]' \
FINDINGS_JSON='[{"id":"F-001","severity":"warning","category":"test","summary":"Missing vertical Chinese text export fixture","resolution":"Added task 8.x for fixture coverage","status":"resolved","round_found":1,"round_resolved":1}]' \
NEW_FINDINGS_JSON='[]' \
RESOLVED_COUNT="1" \
python3 .codex/skills/plan-eng-review/scripts/write-ledger-entry.py
```

Then update `<change>/.openspec.yaml`:

- set or preserve `schema`
- set `profile` if missing
- set `phase: reviewed`
- append a `plan-reviewed` journal entry with a fresh `date -Iseconds`

Use this shape:

```yaml
journal:
  - event: plan-reviewed
    date: "2026-06-09T15:00:00+08:00"
    session: 1
    mode: full
    rounds: 1
    issues_resolved: 1
    artifacts_modified: [design.md, tasks.md]
    note: "Resolved missing export fixture coverage."
```

Before writing `.openspec.yaml`, read the full file and count prior `plan-reviewed` entries so `session` increments correctly. After writing, read it back and confirm `phase`, `session`, `rounds`, and `issues_resolved`.

## Next-Step Output

After the summary, include:

```text
## 下一步

Profile: <profile> | Phase: reviewed | Review rounds: <N>

✅ 推荐: ask Codex to implement the reviewed change with openspec-apply-change
可选: commit the reviewed OpenSpec docs first if another agent will implement
⚠ 不建议: archive before implementation
```
