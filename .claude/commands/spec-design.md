---
description: Write design.md for a feature spec from its approved section in specs/requirements.md. Use when the user runs /spec-design or asks to design a spec'd feature.
argument-hint: <feature-name>
---

# Spec phase 2: Design

Feature: `$ARGUMENTS` (if empty, ask which feature).

## Steps
1. Read `CLAUDE.md`, the feature's section of `specs/requirements.md` (and the Project/Safety requirements it traces to), existing `specs/$ARGUMENTS/design.md`, and `specs/architecture.md`.
2. **Gate:** if the feature's requirements section is not `Status: APPROVED`, stop and ask the user to approve it first (or confirm they want to proceed anyway).
3. Study the code the design will touch (MCU code in `src/mcu/`, pin maps in `src/mcu/include/`, ROS packages in `src/`). Reuse existing modules where possible.
4. Write `specs/$ARGUMENTS/design.md` using the format below.
5. Stop. Summarise the key decisions and open questions, and ask the user to review. Do **not** write tasks.md.

## Format
```markdown
# <Feature> — Design
Status: DRAFT
Requirements: [specs/requirements.md § <N> <Feature>](../requirements.md#<anchor>)

## Overview
Short description plus a Mermaid diagram of the components and data flow.

## Components
### <Component name>  (serves <PREFIX>-1, <PREFIX>-3)
- Responsibility
- Location in repo (file/package, existing or new)
- Interfaces: inputs/outputs, ROS topics/services with message types, MAVLink messages, UART/I2C/GPIO

## Hardware
Wiring table (signal | from | to | voltage | notes), power budget, pin assignments.
Cite the source of every pin number (header file line or wiring .fzz).

## Timing & safety
Loop rates, deadlines, timeouts, failure modes and the safe state for each. Cite SR-xx.

## Testing strategy
How each requirement is verified: unit test, sim (Gazebo/Isaac), bench test, on-robot.

## Decisions
| Decision | Options considered | Choice & reason |

## Open questions
- [ ] ...
```

## Rules
- Every component lists the requirement IDs it serves; every feature requirement is served by at least one component (check this before finishing).
- Unknown facts are `TBD` plus an open question, never guesses.
