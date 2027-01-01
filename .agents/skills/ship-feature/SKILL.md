---
name: ship-feature
description: Commit, push, create a PR, squash merge and clean up a finished feature branch. Use ONLY when the user explicitly types /ship-feature or asks to ship the feature.
---

# Ship Feature

Run the steps in order. If any step fails, STOP and report the error. Do not continue.

## Step 1: Check branch and GitHub MCP
Run `git branch --show-current` and store the result as CURRENT_BRANCH.

- If CURRENT_BRANCH is `main` or empty, stop and say:
  "You are on main. Create a feature branch first: git checkout -b feature/<name>"
- If the GitHub MCP tools are not available, stop and say:
  "GitHub MCP is not connected. Run /mcp to check connection."

## Step 2: Test and review
Run:
```bash
python3 -m pytest
git status
git diff --staged
git diff
git log main..HEAD --oneline
```
- If tests fail, stop.
- If `git status` shows `.db`, `.env`, `venv`, `venvv` or `__pycache__` files, stop and ask the user.

Read the spec for this feature in `.agents/specs/`.

Write a Conventional Commit message (feat, fix, chore or docs):
- lowercase, no period, under 72 characters
- describes what the user can now do, not what the code does

Good: `feat: add delete expense button with confirmation dialog`
Bad: `feat: added DELETE route to app.py`

## Step 3: Commit
```bash
git add .
git commit -m "<generated-message>"
```
Skip if there is nothing to commit.
Report: "✓ Committed: <message>"

## Step 4: Push
```bash
git push -u origin CURRENT_BRANCH
```
Report: "✓ Pushed: CURRENT_BRANCH"

## Step 5: Create PR (GitHub MCP `create_pull_request`)
From CURRENT_BRANCH into `main`.

Title: plain English feature name, no commit prefix.

Description:
```markdown
## What this PR does
<one paragraph from the spec overview>

## Changes
<every changed file with a one line description>

## Definition of done
<copy the checklist from the spec; mark [x] only for items
you actually verified, leave the rest [ ]>

## How to test
1. Run python3 app.py
2. Log in as demo@spendly.com / demo123
3. <feature specific steps from the spec>
```
Report: "✓ PR created: <PR URL>"

If any checklist item is unverified, stop and ask the user before merging.

## Step 6: Merge (GitHub MCP `merge_pull_request`)
Use merge method `squash`. Continue only if the merge succeeds.
Report: "✓ PR merged to main"

## Step 7: Delete remote branch
```bash
git push origin --delete CURRENT_BRANCH
```
If the branch is already deleted, continue.
Report: "✓ Remote branch deleted"

## Step 8: Update main
```bash
git checkout main
git pull origin main
```
Report: "✓ Switched to main, up to date"

## Step 9: Delete local branch
```bash
git branch -D CURRENT_BRANCH
```
Report: "✓ Local branch deleted"

## Final summary
```
/ship-feature complete
✓ Committed: <message>
✓ Pushed: <branch>
✓ PR created and merged
✓ Remote branch deleted
✓ Switched to main
✓ Local branch deleted
Next: run /create-spec for the next feature
```

## Rules
- Never commit directly to main
- Always squash merge
- Delete branches only after a successful merge
- Never merge if PR creation fails