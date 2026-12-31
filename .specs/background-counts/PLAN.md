# Plan: background-counts

## Implementation Strategy

Two changes that meet in one pane option. The Claude Code adapter's wrapper, `scripts/tamed-claude`, counts the running entries of `background_tasks` in its one `jq` call and keeps the text in `@agent_background`; the core, `scripts/tamed`, shows whatever that option holds in the waiting message and the sessions menu, and drops it with the pane's other marks. The core names no agent and no kind of work. Files edited: `scripts/tamed`, `scripts/tamed-claude`, `tests/support/agent.py`, `tests/support/claude_code.py`, `tests/scenarios/test_background.py`, `test_exit.py`, `test_life_cycle.py`, `test_navigation.py` and `test_resume.py`, `tests/contracts/test_claude_code.py`, `tests/contracts/test_provider.py`, `README.md`, `CHANGELOG.md`, `.claude/CLAUDE.md`. No file is created besides this plan and its spec.

Hard-won facts it leans on: 4 (every `set-option` redraws every client, so an unchanged text is not written again), 10 and 35 (a trailing `;` and `#` in what tmux is handed), 16 (no process joins the message's path), 17 and 40 (what `Stop` lists, and the lines `jq` hands the shell) and 20 (a menu row's width is counted in bytes, markup included).

## Changes by Part

### Scenario tests (`tests/`)

- `tests/support/agent.py`: `BACKGROUND`, the option's name, joins `MARKS`; `tests/support/claude_code.py`: `end_turn_with(fake, *tasks)`, a `Stop` that lists them, `notify_idle`, `end_session` and `fail_turn`
- `tests/scenarios/test_background.py`: `TestBackgroundNamedAtTheEndOfATurn`, `TestBackgroundWrittenOnlyWhenItChanges`, `TestBackgroundUntilTheNextTurn`, `TestHookOfAnAgentJustBroughtBackWithFg` and `TestBackgroundBesideARequest`
- `tests/scenarios/test_exit.py`: `TestExitOfAnAgentWithABackgroundShell`
- `tests/scenarios/test_resume.py`: `TestTitleInThePaneOfASuspendedAgentWithBackgroundWork`
- `tests/scenarios/test_life_cycle.py`: `TestWaitingMessageNamesTheBackgroundWork` and `TestWaitingMessageWithBackgroundTextsHardToShow`, whose texts only another adapter would write, so they are set with `set-option` as such an adapter does
- `tests/scenarios/test_navigation.py`: `TestSessionsMenuWithBackgroundWork`, `TestSessionsMenuWithBackgroundWorkOnANarrowClient`, `TestSessionsMenuWithBackgroundWorkInTheAttachedSession` and `TestSessionsMenuWithBackgroundTextsHardToShow`
- `tests/contracts/test_claude_code.py`: the strings of the wrapper's program; `tests/contracts/test_provider.py`: `@agent_background` among the options other tools read

### Core command (`scripts/tamed`)

- `still_running`, a format beside `also_waiting`: ` · <text> running` when the text has a length; `announce` puts it between the title and the count
- `forget_parked_background`, the command `start_waiting`, after its lock, and `working` run through `if -F` before they unset `@agent_suspended`, when `another_agent` holds: the pane is parked and the parked agent's command is not back in front, by the `back` the condition uses
- `forget` unsets the option too
- `sessions`: each entry of `list-sessions` ends in the title, a record separator and the text with its control characters as spaces, or nothing for a text that is not valid UTF-8; `collect` splits the two, `row` puts the text after the age, `spent` and `shown` count it, and `fit` drops it when the row passes the limit without its title, before the title is shortened to what is left
- No lock changes and no `tmux` call more

### Adapters

- `scripts/tamed-claude`: the `jq` program binds the types of the running entries once, for `reporting` and for the new line, the text, printed before the task id
- `wanted` is the format of what the option should hold after the event: nothing on `UserPromptSubmit`, `PreToolUse`, `PermissionRequest`, `StopFailure`, `Interrupt` and a notification that runs `asking`; on `Stop` the text while `@tamed_claude_askers` is empty, or nothing after a question; and otherwise what it holds already. Two `if -F` on `wanted` differing from the option unset it and then set the text, so one path serves every event and an unchanged text is written no second time. `change_askers` runs them after its change, in its one call, and the notification in a call of its own
- `share/claude-code-hooks.jq`: no change

### Plugin entry point (`tamed.tmux`) and `share/tamed.conf`

- No change: `pane-created` runs `clear` for a pane that inherits marks

### Contract and compatibility

- `@agent_background` is added; nothing is renamed or removed

### Documentation

- As the spec lists it: README, `CHANGELOG.md`, `.claude/CLAUDE.md`

## Task List

1. [ ] specification and plan
2. [ ] scenario and contract tests; they fail against the unchanged scripts where the behaviour changes, and those of what must stay as it is pass
3. [ ] core: message, menu, `forget`, the parked pane, until its scenarios pass
4. [ ] adapter: the text, `wanted`, until its scenarios and the contract tests pass
5. [ ] mutation checks on copies: each of the rules below taken out fails at least one test
6. [ ] documentation
7. [ ] `./test.sh` passes; `bin/test` on macOS

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, killed afterwards
- The text comes from the fake agent's `Stop`; where nothing should change, the fixture waits for a line the fake agent prints once the hook has finished
- Tests pass under `--random-order --random-order-bucket=class`
- Verify with `./test.sh`

## Risks and Mitigations

- Risk: a request shows a count, which invites the user to skip it → Mitigation: every event that asks unsets the text before the core announces it; `TestBackgroundBesideARequest` has one pane per way of asking
- Risk: the text of a parked agent shows beside another agent's mark → Mitigation: `start_waiting` and `working` drop it while the pane is parked and another command is in front; both titles are in the scenario
- Risk: that same rule takes the agent itself for another one right after `fg`, while `@agent_suspended` is still set → Mitigation: it looks at the command in front; the scenario holds `resume`'s `ps` so that the hook always comes first
- Risk: a comma in the text splits the format it is compared in → Mitigation: it is escaped as `#,`; the scenario that counts writes uses a text of two kinds
- Risk: a tab or line break in another adapter's text breaks the menu's rows, and the menu does not open → Mitigation: control characters become spaces in the format; the scenario holds both
- Risk: the text pushes a row past the byte limit and tmux cuts the session's name → Mitigation: `spent` counts it with its escapes and `fit` drops it whole; rows at the limit and a byte over are in the scenario
- Risk: jq 1.6 and 1.8 differ → Mitigation: the program uses nothing newer than jq 1.6; the gate runs the builder's jq and macOS its own
