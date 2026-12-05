---
description: Break an approved design.md into an ordered tasks.md checklist for a feature spec. Use when the user runs /spec-tasks.
argument-hint: <feature-name>
---

# Spec phase 3: Tasks

Feature: `$ARGUMENTS` (if empty, ask which feature).

## Steps
1. Read `CLAUDE.md`, the feature's section of `specs/requirements.md`, `specs/$ARGUMENTS/design.md`, and any existing `tasks.md`.
2. **Gate:** if design.md is not `Status: APPROVED`, stop and ask the user to approve it first.
3. Write `specs/$ARGUMENTS/tasks.md` using the format below.
4. Stop. Show the task list headings and ask the user to review.

## Format
```markdown
# <Feature> — Tasks
Status: DRAFT
Design: specs/<feature>/design.md

## Phase 1: <name>
- [ ] 1.1 <imperative, specific action>
  - Files: <paths>
  - Done when: <observable check: builds, test passes, value seen on topic, etc.>
  - Verify on: build | unit test | sim | bench | robot
  - Requirements: <PREFIX>-1, <PREFIX>-2
- [ ] 1.2 ...

## Phase 2: ...
```

## Rules
- Each task should be completable and verifiable in one sitting (roughly under 2 hours of work).
- Order so the robot is never left in an unsafe state: safety interlocks come before motion features.
- Put hardware-only checks (wiring, multimeter, on-robot tests) as separate tasks marked `Verify on: robot` or `bench`. Those are done by the user.
- Every feature requirement ID must appear in at least one task. List any that don't at the end as a warning.
- If tasks.md already exists with ticked items, preserve them and their numbers.
