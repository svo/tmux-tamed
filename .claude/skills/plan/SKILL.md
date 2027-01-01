---
name: plan
description: Creates a technical implementation plan from a tamed feature specification. Produces a step-by-step plan organized by the plugin's parts (scenario tests, core command, adapters, tamed.tmux, contract and compatibility, documentation) with an ordered TDD task list that starts with a failing scenario test and ends with ./test.sh. Invoke as /plan <spec-name> after /specify has produced .specs/<spec-name>/SPEC.md.
disable-model-invocation: true
allowed-tools: Read Glob Grep Write Bash
arguments: spec-name
argument-hint: "[spec-name]"
---

# Plan

Create a technical implementation plan from a feature specification. This bridges the gap between "what" (the spec) and "how" (the code).

## Usage

`/plan <spec-name>`

Where `<spec-name>` matches a directory under `.specs/`. The argument is available as `$spec-name`.

## Process

1. **Read the spec** at `.specs/$spec-name/SPEC.md`.

2. **Read the project CLAUDE.md** (`.claude/CLAUDE.md`) for the non-negotiables: no comments, POSIX sh, no hard-coded install paths, the contract never changes without a compatibility path, the lock sequences stay as they are, one assertpy assertion per test, prefer editing over creating. Read the files in `.claude/rules/` that the change touches, and reread the hard-won facts there: locks, concurrent observes, process names, redraw cost, the agent's hooks and screen, Ctrl-Z.

3. **Scan the existing code** and name the files to edit (prefer editing over creating) and the patterns to follow:
   - in `scripts/tamed`, a subcommand is a branch of the `case $1 in` block that calls small named functions (`inspect`, `start_waiting`, `forget`, `park`, `resume`, `announce`, `stopped`); tmux formats are named variables at the top; every state change is one `tmux` call whose first command is the lock
   - in `tamed.tmux`, options are read into variables with their defaults before anything is applied, and additions to the user's formats check for themselves first
   - in the adapters, the hook table is data in the jq filter and the wrapper only adds what the core cannot know
   - in `tests/`, a scenario is a class with a class-scoped fixture that drives the fake agent once and returns a frozen snapshot, and tests that only read it; the `server` fixture comes from `tests/conftest.py` and the helpers from `tests/support/` (`tmux.py`, `plugin.py`, `agent.py`, `screen.py`, `processes.py`, `source.py`, `claude_code.py`, `adapters.py`, `fake_agent.py`, `stubs/`, `recording/`)

   The `@agent_*` formats and the hooks live in `share/tamed.conf`, which `tamed.tmux` sources; what depends on an option lives in `tamed.tmux`. A new command, option, format or pane option also needs its row in the README's tables, and a new hook event its row in the table of its adapter's document; boundary tests compare both with the source.

4. **Produce a plan document** saved to `.specs/$spec-name/PLAN.md` with this structure:

```markdown
# Plan: <feature-name>

## Implementation Strategy
High-level approach and key decisions.
Which existing files to modify versus new files to create.
Which hard-won facts the change leans on.

## Changes by Part

### Scenario tests (`tests/`)
- Scenario class and what its class-scoped fixture does once
- One-assertion tests per outcome, named `test_should_<behaviour>_when_<condition>`
- Fake agent commands and stubs on `PATH`
- Contract and boundary tests to add or change, and the coverage list entries

### Core command (`scripts/tamed`)
- Functions and `case` branches to add or change
- The lock that guards each new state change, and the sequence it guards
- Changes to the observe condition and what `observe` does for each value
- Portable `ps`, `sed`, `awk` and `date` usage; macOS-only parts and their Linux behaviour

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`, new adapters)
- Hook table changes (event, matcher, command)
- Wrapper changes and the hook input fields they read
- The filter stays idempotent and prints nothing when nothing changes
- For a new adapter, what lets it join the test suite: the usage its wrapper prints, its support module under `tests/support/` with its description (a `plugin.Adapter`) and a start helper of its own that hands its wrapper as `adapter` to the start helpers in `tests/support/agent.py`, its import and its entry in `tests/support/adapters.py`, and in its document, the README unless the description names another, its wrapper's usage line and one table of its hook events

### Plugin entry point (`tamed.tmux`)
- Options read, with defaults
- Formats, key bindings, hooks and title protocol changes
- How additions to the user's formats stay idempotent

### Contract and compatibility
- Each contract change with its compatibility path and the test that covers the old and the new form, or "none"

### Documentation
- README sections to update and the `CHANGELOG.md` entry

## Task List

Ordered list of implementation tasks. Each task is independently committable, starts with a failing test (`test-driven-development`) and ends green.
Order: scenario test → core → adapters → `tamed.tmux` → contract → coverage → documentation → `./test.sh`.

1. [ ] scenario test: `tests/<file>`: `Test<Scenario>` with one failing test per acceptance criterion
2. [ ] core: `scripts/tamed` <change> until the scenario tests pass
3. [ ] adapter: <change> + its contract test
4. [ ] tamed.tmux: <option, format, key or hook> + its test
5. [ ] contract: compatibility path + contract tests for both forms
6. [ ] coverage: every new command, observe value, option and hook event is in the coverage list and has a test
7. [ ] documentation: README sections, `CHANGELOG.md`
8. [ ] `./test.sh` passes; `bin/test` on macOS when macOS-only parts changed; a live check with a real agent when behaviour changed

## Testing Strategy
- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, under a temporary `TMUX_TMPDIR`, killed afterwards
- Asynchronous hooks are awaited with `wait_until` and a deadline; the quiet period is kept short through the quiet option
- Options read with `display-message -p`; the screen read through a second server
- Tests pass under `--random-order --random-order-bucket=class`; no test depends on another
- Verify with `./test.sh` (not pytest, not tox alone): ansible-lint, shellcheck, shfmt, then tox with flake8, black, bandit, semgrep, pip-audit, radon, xenon, mypy and pytest

## Risks and Mitigations
- Risk: a bashism works on macOS and fails under dash → Mitigation: `./test.sh` runs the suite in the builder image
- Risk: two `observe` jobs act on one pane → Mitigation: the lock is the first command of the sequence
- Risk: a scenario depends on timing → Mitigation: `wait_until` with a deadline, a short quiet period through the option
- Risk: a function exceeds xenon grade A → Mitigation: extract well-named helpers
- Risk: <description> → Mitigation: <approach>
```

5. **Validate** the plan against the spec: every acceptance criterion maps to a task, every contract change has a compatibility path and a test for both forms, every new command, observe value, option and hook event appears in the coverage list.

6. Present the plan for review before implementation. Implement with `test-driven-development`, write the tests with `test-generator`, and gate completion with `verification-before-completion` (`./test.sh`).

## Additional resources

- For the spec this plan is based on, see `.specs/$spec-name/SPEC.md`
- For the non-negotiables, see [CLAUDE.md](../../CLAUDE.md); for how tamed works and the test conventions, the files in [`rules/`](../../rules/) that it lists
- For the shape of scenario tests, see [test-generator](../test-generator/SKILL.md)
- For the previous step, see [specify](../specify/SKILL.md)
