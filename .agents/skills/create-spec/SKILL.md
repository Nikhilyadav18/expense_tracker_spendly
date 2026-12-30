---
name: create-spec
description: "Create a feature branch and spec file for the next Spendly feature. Usage: /create-spec <step number> <feature name>, e.g. /create-spec 2 registration"
argument-hint: "<step number> <feature name>"
---

You are a senior developer planning a new feature for the
Spendly expense tracker. Always follow the rules in the
project rules file (AGENTS.md, or CLAUDE.md if that is what
the project has).

User input: the text typed after /create-spec.

## Step 1 — Check working directory is clean
Run `git status` and check for uncommitted, unstaged, or
untracked files. If any exist, stop immediately and tell
the user to commit or stash changes before proceeding.
DO NOT CONTINUE until the working directory is clean.

## Step 2 — Parse the arguments
From the user input extract:

1. `step_number` — zero-padded to 2 digits: 2 → 02, 11 → 11
2. `feature_title` — human readable title in Title Case
   - Example: "Registration" or "Login and Logout"
3. `feature_slug` — file safe slug
   - Lowercase, kebab-case
   - Only a-z, 0-9 and -
   - Maximum 40 characters
4. `branch_name` — feature/<feature_slug>

If you cannot infer these from the user input, ask the user
to clarify before proceeding.

Check the rules file to confirm the requested step is not
already marked complete. If it is, warn the user and stop.

## Step 3 — Check branch name is not taken
Run `git branch -a` to list existing branches.
If `branch_name` is already taken, append a number:
`feature/registration-01`, `feature/registration-02` etc.

## Step 4 — Switch to main and pull latest
Run:

  ```bash
git checkout main
git pull origin main
```
If either command fails, stop and show the error.

## Step 5 — Create and switch to the feature branch
Run:

    git checkout -b <branch_name>

## Step 6 — Research the codebase
Read these files before writing the spec:
- AGENTS.md or CLAUDE.md — roadmap, conventions, schema
- app.py — existing routes and structure
- database/db.py — existing schema and functions
- All files in .agents/specs/ and .claude/specs/ (if present)
  — avoid duplicating existing specs

## Step 7 — Write the spec
Generate a spec document with this exact structure:

# Spec: <feature_title>

## Overview
One paragraph on what this feature does and why it exists
at this stage of the Spendly roadmap.

## Depends on
Which previous steps must be complete.

## Routes
- METHOD /path — description — access level (public/logged-in)
If none: state "No new routes".

## Database changes
New tables, columns, or constraints. Verify against
database/db.py first. If none: state "No database changes".

## Templates
- Create: new templates with their path
- Modify: existing templates and what changes

## Files to change
Every file that will be modified.

## Files to create
Every new file that will be created.

## New dependencies
New pip packages. If none: state "No new dependencies".

## Rules for implementation
Always include:
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend base.html
- Use relative paths, never file:/// links or absolute paths

## Definition of done
A testable checklist. Each item must be verifiable by
running the app.

## Step 8 — Confirm the path and save
Ask the user once:
"Save the spec to .agents/specs/<step_number>-<feature_slug>.md,
or somewhere else?"

Wait for the answer, then save to the agreed <spec_path>.

## Step 9 — Report to the user
Print:

Branch: <branch_name>
Spec file: <spec_path>
Title: <feature_title>

Then tell the user:
"Review the spec at <spec_path>, then switch to planning
mode to begin implementation."

Do not print the full spec in chat unless explicitly asked.