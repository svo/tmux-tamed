---
name: Self-Documenting Code Refactorer
description: This skill should be used when the user asks to "remove comments", "make code self-documenting", "refactor to eliminate comments", "improve code clarity", "make this clearer without comments", or mentions the no-comments rule. This skill helps refactor shell, tmux formats, Python and configuration to be self-explanatory through naming instead of comments, and says what belongs in the commit message instead.
version: 1.0.0
---

# Self-Documenting Code Refactorer

## Overview

This project has a **strict NO COMMENTS policy** in every file that is not Markdown: POSIX sh, tmux formats, Python, YAML, HCL, Ruby, jq, `tox.ini`, `setup.cfg`, `pyproject.toml`, `.gitignore`. Code must explain *what* it does through names and structure; the *why* goes into the commit message and the pull request. This skill guides you through finding comments and refactoring the code so that they are not needed.

## Core Principle

> Names carry the what. Commit messages carry the why. Comments carry nothing that survives the next edit.

## When to Use This Skill

Use this skill when:
- You find a comment, or a suppression comment such as `# shellcheck disable`, `# noqa`, `# type: ignore`, `# nosec` or `# pragma`
- You are tempted to add a comment because a line is hard to follow
- You are reviewing a change for the no-comments rule before `./test.sh`
- A shell function, a tmux format or a test has grown beyond what its name says

## The NO COMMENTS Rule

### Absolutely Forbidden
- Comments explaining what code does, or why
- TODO, FIXME, HACK and NOTE markers
- Commented-out code and commented-out formats
- Suppression comments. Fix the finding; if a check really must stay off, turn it off in the tool's configuration file (`.shellcheckrc`, `setup.cfg`, `pyproject.toml`)
- Docstrings in Python

### Not Comments
- The shebang on line 1 (`#!/bin/sh`, `#!/usr/bin/env python3`)
- `#{...}` and `#[...]` inside tmux formats
- Markdown, which is prose
- The `name:` of an Ansible task and the `description` of a Packer variable: both are data the tool uses

## Refactoring Strategies

### Strategy 1: Name the Function After the Effect (shell)

**Before (with comment):**
```sh
# drop every mark so the pane looks untouched
tmux set-option -p -u -t "$TMUX_PANE" @agent_waiting \; \
    set-option -p -u -t "$TMUX_PANE" @agent_working \; \
    set-option -p -u -t "$TMUX_PANE" @agent_title
```

**After (self-documenting):**
```sh
forget() {
    tmux set-option -p -u -t "$TMUX_PANE" @agent_waiting \; \
        set-option -p -u -t "$TMUX_PANE" @agent_working \; \
        set-option -p -u -t "$TMUX_PANE" @agent_title
}
```

**Key Insight:** `forget`, `park`, `resume`, `announce`, `start_waiting` read as the story of a pane. A caller never needs to know how.

### Strategy 2: Store a Format in a Named Variable (tmux)

**Before (with comment):**
```sh
# the agent is gone when the pane died or a shell other than the agent is in front
tmux set-hook -t "$1" -B "@agent-watch:%*:#{||:#{pane_dead},#{&&:#{m/r:^-?(ba|da|fi|k|tc|z|c)?sh$,#{pane_current_command}},#{!=:#{pane_current_command},#{@agent_command}}}}" ...
```

**After (self-documenting):**
```sh
shells='^-?(ba|da|fi|k|tc|z|c)?sh$'
gone="#{||:#{pane_dead},#{&&:#{m/r:$shells,#{pane_current_command}},#{!=:#{pane_current_command},#{@agent_command}}}}"
condition="#{?@agent_working,#{?$gone,gone,...},...}"
```

**Key Insight:** a format is an expression; give each sub-expression the name of the question it answers (`gone`, `quiet`, `back`, `marked`, `title`). In `tamed.tmux` the same holds for global options: `@agent_window_suffix` is composed from `@agent_window_waiting` and read with `#{E:...}`, so each piece has a name a user can read too.

### Strategy 3: Name the Condition (shell)

**Before (with comment):**
```sh
# is this client looking at the pane: it shows the window and the pane is not covered by a zoomed pane
if [ "$shown" = "$window" ] && [ "$covered" = 0 ]; then
```

**After (self-documenting):**
```sh
looking_at_pane() {
    [ "$shown" = "$window" ] && [ "$covered" = 0 ]
}

if looking_at_pane; then
```

**Key Insight:** a predicate function reads like the sentence the comment was trying to be. In POSIX sh the function is the only place to name a condition; there are no booleans, so the name must say what true means.

### Strategy 4: Name the Number

**Before (with comment):**
```sh
# tmux's pane_current_command is cut to 15 characters
[ "${#command}" -le 15 ]
```

**After (self-documenting):**
```sh
current_command_width=15
[ "${#command}" -le "$current_command_width" ]
```

In Python the constant is `UPPER_SNAKE_CASE` at module level: `QUIET_SECONDS_FOR_TESTS = 2`.

### Strategy 5: Split the Test Instead of Commenting It (Python)

**Before (with comment):**
```python
def test_resume(self, suspended: Suspended) -> None:
    # marks come back with their original times and no bell rings
    assert_that(suspended.waiting_after_fg).is_equal_to(suspended.waiting_before_stop)
    assert_that(suspended.bells).is_equal_to(0)
```

**After (self-documenting):**
```python
def test_should_restore_waiting_time_when_suspended_agent_is_resumed(self, suspended: Suspended) -> None:
    assert_that(suspended.waiting_after_fg).is_equal_to(suspended.waiting_before_stop)

def test_should_not_ring_bell_when_suspended_agent_is_resumed(self, suspended: Suspended) -> None:
    assert_that(suspended.bells).is_equal_to(0)
```

**Key Insight:** the test name is the sentence; one assertion per test keeps it true.

### Strategy 6: Use the Tool's Own Field (YAML, HCL)

**Before (with comment):**
```yaml
# tmux 3.3a from apt is too old, build 3.8 from the release tarball
- ansible.builtin.unarchive:
```

**After (self-documenting):**
```yaml
- name: Unpack the tmux 3.8 release, newer than the packaged 3.3a
  ansible.builtin.unarchive:
```

In Packer HCL, a `variable` block's `description` attribute does the same job. In `tox.ini` and `setup.cfg` a section or key name is all there is: keep the explanation for the commit message.

## What Goes in the Commit Message Instead

The why does not disappear; it moves to where `git log` and `git blame` find it. Write it in prose, wrapped at 72 columns, after an imperative subject:

- the tmux behaviour the code relies on (`set-option -o` fails when the option is set, so it guards the sequence)
- the fact that was expensive to learn (the permission dialog redraws twice a second, so output activity cannot detect an approval)
- the alternative that was rejected and why
- the platform difference that forced a form (`ps -o ucomm` shows 16 characters on macOS where `pane_current_command` shows 15)

The pull request description repeats the why under "Why" and "What changes", and `.claude/CLAUDE.md` keeps the facts every future change must respect.

## Refactoring Process

### Step 1: Find the Comments

```bash
python3 .claude/skills/self-documenting-refactor/scripts/find_comments.py
```

The script scans the checkout (or the paths given) for lines whose first non-blank character is `#`, except a shebang on line 1, and `//` in HCL. It covers sh, Python, YAML, HCL, jq, tmux, conf, ini, cfg, toml and Ruby files, `.gitignore`, `.shellcheckrc` and `requirements.txt`, and files without a suffix that start with a shebang; it skips `.claude/skills/` and Markdown. It prints `path:line: text` for each finding and exits 1 when it found any; the boundary test applies the same rule to every tracked file.

### Step 2: Understand What the Comment Carries

- The *what* of a block → Strategy 1 or 3
- The meaning of a format → Strategy 2
- A number → Strategy 4
- Several outcomes of a test → Strategy 5
- The purpose of a task or variable → Strategy 6
- A *why* → the commit message

### Step 3: Refactor, Then Delete the Comment

Rename, extract, split; run the tests; delete the comment; run `shfmt -i 4 -ln posix` and `shellcheck -x` on shell, `tox -e format` on Python.

### Step 4: Verify

The script reports `0 comment lines found`, and `./test.sh` passes.

## Naming Conventions

### POSIX sh
- Functions are verbs or verb phrases in `snake_case`: `start_waiting`, `forget`, `park`, `announce`, `subscribe`
- Predicates say what true means: `stopped` prints the stopped pid and succeeds only then; `inspect` succeeds when the pane exists
- Variables are nouns: `since`, `window`, `covered`, `polls`, `capacity`
- Formats are named after the question they answer: `gone`, `quiet`, `back`, `marked`, `condition`, `title`
- Local state passes through positional parameters and `read -r`, so name every field in the `read`: `read -r pid kind started label`

### tmux options and formats
- Pane state: `@agent_<noun>` (`@agent_waiting`, `@agent_title`)
- Formats other tools read: `@agent_<scope>_<noun>` (`@agent_session_waiting`, `@agent_window_suffix`, `@agent_tree_state`)
- Settings: `@tamed_<noun>` (`@tamed_quiet`, `@tamed_next_key`)
- Hooks tamed owns: `@agent-watch:<pane>:<condition>`

### Python (tests)
- Tests: `test_should_<behaviour>_when_<condition>`
- Scenario snapshots: a frozen dataclass named after the scenario (`LifeCycle`, `Quiet`, `Approval`) with fields named after the reading (`waiting_after_start`, `bells_after_resume`)
- Helpers: verbs (`wait_until`, `stub_folder`, `write_executable`); predicates `is_*`, `has_*`
- Constants: `UPPER_SNAKE_CASE`

## Code Review Checklist

- [ ] `find_comments.py` reports zero
- [ ] No suppression comments; any disabled check is in the tool's configuration file
- [ ] Every shell function is named after its effect, every format after its question
- [ ] Numbers that mean something have a name
- [ ] Each test asserts one thing and its name says which
- [ ] The commit message explains the why that used to be in the comment

## Remember

In a tmux plugin the reader is often a user looking at `tmux show-options -g` or a `run-shell` line in their config. A good name helps them too; a comment in the script never reaches them.

## References

See the `references/` directory for before-and-after examples from this codebase in shell, tmux formats and Python, and for a commit message that carries the why.
