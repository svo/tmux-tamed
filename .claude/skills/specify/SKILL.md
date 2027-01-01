---
name: specify
description: Defines a feature specification for tamed using spec-driven development. Produces structured requirements with user stories, acceptance criteria, the parts of the plugin the feature touches (core command, adapters, tamed.tmux, the contract, the scenario tests) and a compatibility path for every contract change. Invoke as /specify <feature-description> before any code is written; run /plan on the result.
disable-model-invocation: true
allowed-tools: Read Glob Grep Write Bash
argument-hint: "[feature-description]"
---

# Specify

Define feature specifications before implementation. Requirements are fully articulated before any code is written. A spec describes **what** the feature does, as seen by someone watching tmux; `/plan` later describes **how** it is built.

## Usage

`/specify <feature-description>`

The full description is available as `$ARGUMENTS`.

## Process

1. **Read the project CLAUDE.md** (`.claude/CLAUDE.md`) for the non-negotiables: no comments, POSIX sh, no hard-coded install paths, the contract never changes without a compatibility path, the lock sequences stay as they are, one assertpy assertion per test, prefer editing over creating. Read the files in `.claude/rules/` that its "How tamed Works" lists for the state table, the commands, the observe values and the hard-won facts the feature must respect.

2. **Derive `<feature-name>`** from `$ARGUMENTS` as a kebab-case slug (for example "give quiet panes the full period after a wake" → `sleep-handling`). This slug is the argument to `/plan`.

3. **Scan the existing code** for what the feature extends rather than duplicates:
   - `scripts/tamed`: the format variables at the top (`title`, `gone`, `quiet`, `condition`, ...), the named functions, and the subcommands in the `case $1 in` block
   - `tamed.tmux` and `share/tamed.conf`: the options read, the formats, keys and hooks set, the title protocol
   - `scripts/tamed-claude` and `share/claude-code-hooks.jq`: the hook table and what the wrapper reads from the hook input
   - `tests/`: the closest scenario class, the helpers under `tests/support/` (`tmux.py` with `TmuxServer` and its `wait_until`, `plugin.py`, `agent.py`, `screen.py`, `processes.py`, `source.py`, `claude_code.py`, `adapters.py` with the list of adapters, `fake_agent.py`, `stubs/`, `recording/`), the fixtures in `tests/conftest.py`, the contract and boundary tests
   - `.specs/`: earlier specs for consistency and conflicts

   `tamed.tmux` sources `share/tamed.conf`, which holds the `@agent_*` formats and the hooks; `tamed.tmux` itself holds what depends on an option.

4. **Identify the parts the feature touches**: the core command, the adapters, the plugin entry point, the contract, the scenario tests. Most features touch the core and the tests; a feature that touches the contract needs a compatibility path before anything else.

5. **Produce a specification document** saved to `.specs/<feature-name>/SPEC.md` with this structure:

```markdown
# Feature: <name>

## Overview
One paragraph: what changes for the user watching tmux, and why it matters.

## User Stories
- As a <tmux user running an agent | author of an adapter for another agent | tool reading tamed's state>, I want <goal> so that <benefit>
- ...

## Acceptance Criteria
- [ ] Given <pane state, screen and platform>, when <hook, key, tmux event or time passing>, then <marks, message, bell, menu, window name or title>
- ...
Each criterion names what is observed: a pane option read with `display-message -p`, a line captured from a second server, a bell counted on a second server, or a command's exit status.

## Out of Scope
What this feature deliberately does not do.

## Platforms
Which criteria hold on macOS only, on Linux only, or on both.
The Linux behaviour for every macOS-only tool used (`lsappinfo`, `sysctl kern.waketime`).
Portable forms of `ps`, `sed`, `awk` and `date` the feature needs.

## Parts Affected

### Core command (`scripts/tamed`)
Subcommands added or changed, with their arguments, and whether they need `TMUX_PANE`.
`@agent_*` pane options read or written, and which lock (`set-option -o` or `show-options -v`) guards each write.
Changes to the observe condition: new or changed values and what `observe` does for each.
Timing: polls, delays, the quiet period.
The core names no agent; anything agent-specific belongs in an adapter.

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`, or a new `scripts/tamed-<agent>` with its hook definition)
Which moments in the agent's life call which command, with which label, depth and pattern.
Fields read from the agent's hook input.
What the hook filter adds, removes or leaves alone. It stays idempotent and prints nothing when nothing changes.

### Plugin entry point (`tamed.tmux`)
Options read when it runs (`@tamed_*`), with defaults that keep today's behaviour.
Formats added or changed (`@agent_*` global options), and how they are added to the user's `status-right` and window-status formats without being added twice.
Key bindings and hooks added or changed; an empty key turns a binding off.
Title protocol changes.

### Contract
Every change to: the commands and their arguments, the title protocol (`tamed …` and the old `tmux-agent-status …` prefix), the `@agent_*` options and formats other tools read, the old command names.
For each change: the compatibility path (old form accepted next to the new one, state migrated, deprecation noted in `CHANGELOG.md`) and the contract test that covers both forms.
Write "none" when the contract does not change.

### Scenario tests (`tests/`)
The scenario class, existing or new, and what its class-scoped fixture does once.
Fake agent commands used: print, go quiet, set or animate the title, show or hide the footer, or show other words in its place, show a dialog, stop and continue, fire a hook event.
Stubs needed on `PATH` (`lsappinfo`, `sysctl`, `date`) and what each returns.
Outcomes read: options with `display-message -p`, the screen through a second server.
Boundary and contract tests touched, and the entries added to the coverage list (every command, observe value, option and hook event has a test).
For a new adapter, what lets it join the suite: its support module under `tests/support/` with its description (a `plugin.Adapter`) and a start helper of its own that hands its wrapper as `adapter` to the start helpers in `tests/support/agent.py`, its import and its entry in `tests/support/adapters.py`, and in its document, the README unless the description names another, its wrapper's usage line and one table of its hook events.

## Documentation
README sections to update: the commands and the title protocol (the contract for other adapters), options and keys, the pane options and formats for other tools, limitations.
The `CHANGELOG.md` entry.

## Open Questions
Ambiguities and decisions that need resolution before `/plan`.
```

6. **Cross-reference** the spec against existing specs in `.specs/` for consistency and conflicts, and against the README's tables of commands, options, formats and pane options and the table of hook events in each adapter's document: boundary tests check that they match the source.

7. Present the spec for review before proceeding to `/plan <feature-name>`.

## Additional resources

- For the non-negotiables, see [CLAUDE.md](../../CLAUDE.md); for how tamed works and the test conventions, the files in [`rules/`](../../rules/) that it lists
- For how a scenario test is shaped, see [test-generator](../test-generator/SKILL.md)
- For the next step, see [plan](../plan/SKILL.md)
