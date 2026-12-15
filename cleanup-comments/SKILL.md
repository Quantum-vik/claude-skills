---
name: cleanup-comments
description: Remove the inline comments a change added and shorten its docstrings, without touching the code. Use when asked to clean up, remove, trim or reduce comments or docstrings, to strip AI-style comments, or after writing code whose diff has explanatory comments.
argument-hint: "[path | diff | branch | repo] [--base <ref>]"
---

# Cleanup comments

Code says what it does through its names and tests. The reason for a change lives in its commit message or PR
description. So an explanatory inline comment goes, even a true and well-written one. **Comments and docstrings change;
the code never does**, and the check in step 5 proves it.

## Scope

| Argument | Comments to clean |
|---|---|
| none or `branch` | Those added since the branch left its base, plus uncommitted and untracked files |
| `diff` | Uncommitted and untracked ones only |
| a path | Every comment in that file or folder |
| `repo` | The whole repository; confirm with the user first |

The base is the branch the PR targets (`gh pr view --json baseRefName`), else the repo's main or release branch.
Comments that were there before the change belong to someone else: leave them, unless the argument is a path or `repo`.
Skip generated, vendored, minified, lock and snapshot files.

## Steps

1. **Check the state.** Run `git status`. In files that already hold uncommitted work, change comments only. Leave local
   settings files alone.
2. **List what the change added.** For Python:

   `python3 ~/.claude/skills/cleanup-comments/scripts/comments.py list --base <ref> [path ...]`

   It prints each added comment as `line`, `trailing`, `MIXED` (sharing a block with older lines) or `KEEP?` (looks like a
   directive), and each added docstring longer than one line. `--base HEAD` covers the `diff` scope; `--all` lists every
   comment under the given paths. For other languages, read the added lines of `git diff <merge-base>`.
3. **Remove the comments**, whole-line and trailing, in code and tests. Done when every listed comment is gone or is in
   the Keep list below.
   - In a `MIXED` block, read the whole block and leave the older sentence complete.
   - When a comment holds a warning found nowhere else (data loss, security, an outside system's quirk), remove it and
     put the fact in your report, so it can go in the commit or PR text.
   - A comment that contradicts the code may mean the code is wrong. Leave it and report it.
4. **Shorten the docstrings** the change added: one line saying what the name and signature don't. Delete one that only
   repeats the name. Two or three lines are fine for a contract the caller needs (units, what None means, what it raises).
5. **Prove the code is unchanged.** Run `comments.py check`: every changed Python file must have the same syntax tree as
   in `HEAD`, docstrings aside. When the files already held uncommitted code changes, copy them to a folder before step 3
   and pass `--against <folder>`. For other languages, read the diff and run the project's parser or type check. Then run
   the linter on the touched files, `git diff --check`, and the tests that cover them.
6. **Report** how many comments were removed, how many docstrings were shortened, what was kept and why, any facts worth
   moving to the PR, and the check results. Commit or push only when the user has asked for it.

## Keep

- **Directives tools read:** `noqa`, `type: ignore`, `pragma`, `fmt:`, `ruff:`, `eslint-disable`, `@ts-expect-error`,
  shebangs, encoding lines, build tags, `# syntax=` in a Dockerfile.
- **Licence and copyright notices**, and generated-file markers.
- **Docstrings something reads at runtime:** CLI help from `__doc__`, API schema text, LLM tool descriptions, or a base
  class that requires certain headings. Search for what reads them before shortening one.
- **Public API docs** the project's linter or docs build requires.
- **A `TODO` or `FIXME`** that names an owner or a ticket. Report the others.
- **Numbered or paired comments** that belong to an older series ("Gate 3" after Gates 1 and 2).
- **Anything that only looks like a comment:** a `#` or `//` inside a string, URL, heredoc, template or regex.

## When writing new code

The same rule applies from the start: no explanatory inline comments, one-line docstrings, and the reason in the commit
message. Put it in the brief of any agent that writes code.
