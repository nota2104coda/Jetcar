---
description: Create or refine a feature's section in specs/requirements.md. Use when the user runs /spec-requirements or asks to start a new feature spec.
argument-hint: <feature-name>
---

# Spec phase 1: Requirements

Feature: `$ARGUMENTS` (if empty, ask which feature; folder names are kebab-case, e.g. `roomba-0.1`).

## Steps
1. Read `CLAUDE.md`, all of `specs/requirements.md` (Project, Safety and existing feature sections), and `docs/safety_analysis.md`.
2. Read relevant code/docs to understand the current state (don't ask the user things the repo answers).
3. If scope is unclear, ask the user up to 3–5 focused questions **before** writing.
4. Add or update the feature's section in `specs/requirements.md` using the format below. A new feature gets the next section number at the end, a row in the table at the top of the file, and an empty `specs/$ARGUMENTS/` folder with placeholder design.md and tasks.md.
5. Stop. Summarise what you wrote in a few lines, list the open questions, and ask the user to review. Do **not** write design.md. Never edit other sections unless the user asks.

## Format
Choose a short uppercase ID prefix for the feature (e.g. `NAV`, `SEARCH`) and confirm it with the user.

```markdown
## <N>. <Feature>

Status: DRAFT            <!-- user changes to APPROVED -->
Design: [<feature>/design.md](<feature>/design.md) · Tasks: [<feature>/tasks.md](<feature>/tasks.md)

### Goal
One paragraph: what this feature achieves and why.

### Scope
In scope: ...
Out of scope: ...

### <PREFIX>-1 <short name>
**User story:** As a <role>, I want <capability>, so that <benefit>.
**Acceptance criteria** (EARS style):
1. WHEN <trigger> THE <system> SHALL <response>.
2. IF <unwanted condition> THEN THE <system> SHALL <response>.
3. WHILE <state> THE <system> SHALL <response>.
**Traces to:** REQ-xxx, SR-xx

### Open questions
- [ ] ...
```

## Rules
- Each acceptance criterion must be testable: give numbers (ms, mm, Hz, V) where possible.
- Requirements say *what*, not *how*. No pin numbers or class names here; those belong in design.md.
- Every feature requirement traces to at least one `REQ-xxx` or `SR-xx`. If none fits, propose a new Project or Safety requirement to the user rather than leaving it untraced.
- Keep IDs stable. When editing, never renumber existing IDs; mark removed ones `(withdrawn)`.
