---
description: Implement the next unticked task (or a given task number) from a feature's tasks.md, then tick it off. Use when the user runs /spec-implement or says "do the next task".
argument-hint: <feature-name> [task-number]
---

# Spec phase 4: Implement one task

Arguments: `$ARGUMENTS`. The first word is the feature, the optional second is a task number like `2.3`.

## Steps
1. Read `CLAUDE.md`, the feature's section of `specs/requirements.md`, and its `design.md` and `tasks.md`.
2. **Gate:** tasks.md should be `Status: APPROVED`. If not, ask before proceeding.
3. Pick the task: the given number, or else the first `- [ ]` item. Tell the user which task you're doing in one line.
4. Read the files the task lists, then implement it exactly as design.md describes.
   - If the design is wrong or incomplete, stop and propose a design.md change to the user before coding around it.
5. Verify according to the task's "Done when" / "Verify on":
   - build / unit test / sim: run it yourself and report the actual result.
   - bench / robot: give the user precise steps to check, and leave the task unticked until they confirm.
6. When verified, tick it: `- [x] 1.2 ...` and add a sub-line `- Done: <date>, <one-line note / commit>`.
7. Report: what changed (files), how it was verified, and what the next task is. Do **only one task** per run unless the user asks for more.

## Rules
- Don't commit unless the user asks.
- Don't tick a task whose verification failed or was skipped. Say so plainly.
- If you had to update design.md, mention it in the report.
