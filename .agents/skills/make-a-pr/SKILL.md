---
name: make-a-pr
description: Commit changes, push the branch and open a pull request with an agent-written description. Use when you have changes ready to submit — after implementing, testing, and self-reviewing.
---

# Make a PR

The agent prepares the branch, commits, pushes, and opens the PR with a description it writes (AGENTS.md). The human reviews and merges.

## Branch

1. Create a feature branch from main: `feat/short-description` or `fix/short-description`.
2. **Never push or merge directly to `main`.** All changes arrive through PRs.

## Commit

1. One logical change per commit. Fixing lint and adding a feature = two commits.
2. Conventional commits: `feat(scope): add ...`, `fix(scope): handle ...`, `docs: ...`, `test: ...`.
3. First line under 50 chars, imperative mood. Add a body if the "why" isn't obvious.

## Self-review

Before pushing, review your own diff:

```bash
git diff main...HEAD
```

Check for:
- Leftover debug prints, commented-out code, accidental formatting changes
- Missing tests for new public functions
- Changes you don't remember making

## Pre-commit

```bash
uv run pre-commit run --all-files
```

Fix any failures before pushing.

## Push

```bash
git push -u origin feat/short-description
```

## Open the PR

Write the description to a file, then open the PR against `main`:

```bash
gh pr create --repo junwen94/goldilocks-core --base main --head feat/short-description \
  --title "type(scope): short title" --body-file /tmp/pr-body.md
```

The description says, for a reviewer:

- what changed and why (the issue's decision, not a restatement of the diff);
- how it was verified: the checks run and their results, real-run evidence;
- anything the reviewer should know: behaviour changes, merge order, what wasn't checked;
- `Closes #N` for the issue it finishes (every PR closes one, AGENTS.md);
- the footer `Written by an agent on behalf of <user>.`, plus any attribution line the harness asks for.

Hand the human the PR URL.

## After opening the PR

- Confirm the issue is linked: `gh pr view <number> --repo junwen94/goldilocks-core --json closingIssuesReferences`.
- The linked issue must have a milestone; assign one before merge if it doesn't (`gh api repos/junwen94/goldilocks-core/issues/<N> --method PATCH -F milestone=<id>`).
- Inspect CI: `gh pr checks <number>`. For detail, `gh run list --branch <branch>` and `gh run view <run-id> --log`. If there is no CI, say so plainly.
- Respond to review comments by pushing new commits — don't force-push reviewed code unless asked.

## Merging

- The human merges, after review approval and passing CI when CI exists.
- The `Closes #N` in the PR body auto-closes the issue on merge.