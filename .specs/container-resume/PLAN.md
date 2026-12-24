# Plan: container-resume

## Implementation Strategy

The rule is about titles, so it lives in the `pane-title-changed` hook of `share/tamed.conf`, as tmux formats and `set-option`, without a shell. The wrapper gains one command in a `tmux` call it already makes. The core does not change.

Files edited: `share/tamed.conf`, `scripts/tamed-claude`, `infrastructure/ansible/roles/claude-code/files/tmux-agent-status`, `tests/contracts/test_provider.py`, `tests/scenarios/test_resume.py`, `tests/scenarios/test_life_cycle.py`, whose `signal_by_title` moves to `tests/support/plugin.py` for `test_resume.py` to share, `README.md`, `CHANGELOG.md`, `.claude/CLAUDE.md`. No file is created.

Hard-won facts it leans on:

- 4: every write redraws every client, so the unsets of `waiting`, `working` and `clear` titles run only when the option is set
- 9: `share/tamed.conf` sets the whole `pane-title-changed` hook, so the new parts go inside it, not at an index
- 16: the hook's parts run in order and in the foreground, so two signals of one write take effect in order

Within the hook the option changes come before the `run-shell` of the same title. A tool that finds the pane marked then never still sees the stale `@agent_resume`.

## Changes by Part

### Scenario tests (`tests/`)

`tests/scenarios/test_resume.py`, one class-scoped fixture each:

- `TestTitleAfterAHostAgentHasGone`: a host agent starts in a shell, exits and is forgotten, then a title signals `working`; `@agent_resume` is there before the title and gone after it
- `TestRemoteResumeWhenTheAgentHasGone`: a remote conversation is recorded and the pane marked while a program other than a shell is in front, then the shell comes back; the marks go, `@agent_remote_resume` stays
- `TestHostAgentAfterARemoteOne`: two panes with a remote conversation, one given `SessionStart` and one `UserPromptSubmit`; each ends with the host's `@agent_resume` and no `@agent_remote_resume`

### Contract tests (`tests/contracts/test_provider.py`)

- `TitleProtocolBehaviour`, which runs once per prefix: the pane has `@agent_resume` set before `waiting` and again before `working`; each drops it. `@agent_remote_resume` is set before `waiting`, survives `waiting` and `working`, and goes at `clear`. `marks` lists every `@agent_` option, so the existing check that `clear` leaves none covers the new option too
- `TestResumeTitle`: the title's exact bytes record the conversation, drop `@agent_resume`, leave the marks as they were, give the pane its title back and leave another pane alone
- `TestResumeThenWorkingSentBackToBack`: every pane is working and holds the conversation. It uses `signal_back_to_back`
- `TestCheckedResumeTitles`: the longest id that passes, the old prefix, and one pane per rejected title (no id, a leading dash, `;`, a space and third word, an upper-case agent name, over 160 characters), each followed by a `working` signal so the fixture knows that the title was handled; no pane has `@agent_remote_resume`
- The container script in this repository contains the `printf` of the new title, next to the present test for the old one

### Core command (`scripts/tamed`)

No change.

### Adapters (`scripts/tamed-claude`)

- The `SessionStart | UserPromptSubmit` branch sets `@agent_resume` and unsets `@agent_remote_resume` in one `tmux` call. `share/claude-code-hooks.jq` does not change

### Plugin entry point (`share/tamed.conf`)

At the start of the `pane-title-changed` hook, three `if -F` parts:

1. The title matches `^tamed resume [a-z][a-z0-9-]* [A-Za-z0-9][A-Za-z0-9_-]*$` and is at most 160 characters (`#{n:hook_new_title}`): set `@agent_remote_resume` to the title without `tamed resume `, with `set-option -p -F`, and unset `@agent_resume`
2. `@agent_resume` is set and the title is `waiting <label>` or `working` under either prefix: unset it
3. `@agent_remote_resume` is set and the title is `clear` under either prefix: unset it

### The development image (`infrastructure/`)

- `tmux-agent-status` reads `hook_event_name`, `session_id` and `agent_id` from the hook input with `jq`, which the role already installs. For the main agent it sends `tamed resume claude <id>` before `working` on `UserPromptSubmit`, and after `clear` on `SessionStart`. Its present `printf` stays byte for byte, since the contract test reads it. The same file goes to the other projects' images

### Contract and compatibility

As in the spec's table: a new title that an earlier tamed ignores, a new option that an earlier reader ignores, and `@agent_resume` keeping its name and value. The tests above cover the present titles under both prefixes.

### Documentation

- README: The Title Protocol, the Pane Options table, and the paragraph on what `tamed-claude` records
- `CHANGELOG.md`, Unreleased: Added and Fixed
- `.claude/CLAUDE.md`: non-negotiable 5, the state table, the hooks, the adapter paragraph

## Task List

1. [x] specification and plan
2. [x] stale host conversation: failing tests in `TitleProtocolBehaviour` and `TestTitleAfterAHostAgentHasGone`, then part 2 of the hook, with its documentation
3. [x] the new title: failing `TestResumeTitle`, `TestResumeThenWorkingSentBackToBack`, `TestCheckedResumeTitles` and `TestRemoteResumeWhenTheAgentHasGone`, then parts 1 and 3 of the hook, with the README row the documentation check asks for
4. [x] adapter: failing `TestHostAgentAfterARemoteOne`, then the wrapper
5. [x] the image's script: failing contract test, then the script
6. [ ] `./test.sh` passes, and `bin/test` on macOS, run at the same time; a live check with Claude Code on the host after a container in the same pane, and with a rebuilt container

Task 2 can be released by itself; it needs no change to any image.

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, killed afterwards
- Where nothing should change, the fixture sends a later signal and waits for its mark, rather than sleeping
- Tests pass under `--random-order --random-order-bucket=class`
- Verify with `./test.sh`

## Risks and Mitigations

- Risk: a remote machine sends a title that puts something harmful into a command → Mitigation: only a plain id passes, it cannot start with a dash, and it goes into an option that no present reader runs
- Risk: Linux's regular expressions read the pattern differently from macOS's → Mitigation: no interval expression; `./test.sh` runs the contract tests on Debian
- Risk: a host agent's child process sends a `working` title and drops the agent's `@agent_resume` → Mitigation: the next prompt writes it again; listed in the spec's Out of Scope
- Risk: images are rebuilt before tamed is upgraded → Mitigation: an earlier tamed ignores the new title, and the old ones are unchanged
- Risk: images are rebuilt long after tamed is upgraded → Mitigation: task 2 works with the present images
