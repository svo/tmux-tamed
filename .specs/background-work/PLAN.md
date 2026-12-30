# Plan: background-work

## Implementation Strategy

All of the change lives in the Claude Code adapter's wrapper, `scripts/tamed-claude`, which already parses the hook input with one `jq` call and then runs the core. The core stays agent-free and the hook table stays as it is, so 0.1.0's installed hooks pick the behaviour up with the new wrapper. Files edited: `scripts/tamed-claude`, `tests/support/fake_agent.py`, `tests/support/agent.py`, `tests/support/claude_code.py`, `tests/contracts/test_claude_code.py`, `README.md`, `CHANGELOG.md`, `.claude/CLAUDE.md`. Files created: `tests/scenarios/test_background.py`, since no scenario module is about background work, and two samples.

Hard-won facts it leans on: 5 (`PostToolBatch` fires once the tool has finished, and the approval watcher, not a hook, sees an approval), so ignoring a subagent's batch leaves the watcher in charge; and what the live check of 2026-12-16 showed with Claude Code 2.1.347: `Stop` lists the running background work, a finished subagent or shell starts a turn with a `<task-notification>` prompt, a subagent's `PostToolBatch` carries its `agent_id`, and while a background subagent runs Claude Code redraws `Waiting for 1 background agent to finish` every second, so the pane stays `live` rather than going `quiet`.

## Changes by Part

### Scenario tests (`tests/`)

- `tests/support/fake_agent.py`: `tasks [<type>:<status>]...` stores `background_tasks` as a list of `{"type", "status"}` objects, sent with every later hook; `tasks` with no argument stores an empty list
- `tests/support/agent.py`: `FakeAgent.tasks(*tasks)`. A fixture knows the hooks sent before it have finished with the existing `print_and_wait`, once per fake agent, since the fake agent runs its commands one after another
- `tests/support/claude_code.py`: `RUNNING`, `REPORTING_TYPES = ("subagent", "workflow")`, `background_task(kind, status)` giving `<kind>:<status>`, `end_turn` (a `Stop` without waiting) and `tool_batch(fake, agent_id)`
- `tests/scenarios/test_background.py`, three classes as in the spec, one assertion per test, named `test_should_<behaviour>_when_<condition>`
- `tests/contracts/test_claude_code.py`: `Sample.task_fields`, the keys of its `background_tasks` entries, joined to `sampled_fields`; `WRAPPER_FIELDS` gains `background_tasks`, `type` and `status`; tests that every `Stop` sample carries `background_tasks`, that a `Stop` sample lists a running subagent as the wrapper expects, and that the strings the wrapper's program compares with are `RUNNING` and `REPORTING_TYPES`
- Samples: `Stop-background-agent.json`, `Stop-background-shell.json`

### Core command (`scripts/tamed`)

- No change

### Adapters

- `scripts/tamed-claude`: the `jq` program prints a fourth line, `any(.background_tasks[]?; .status? == "running" and (.type? == "subagent" or .type? == "workflow"))`. The wrapper reads `@tamed_claude_askers` with `display-message`, works out the new list with `including` and `excluding`, and writes it only when it changes. The `case` gains `PostToolBatch`, which exits while the list, without the agent whose batch ended, is not empty, and `Stop`, which runs `"$script" working` when the fourth line is `true` and the list is empty. `set -f` keeps an id from being read as a glob. On a subagent's `PreToolUse` or `PermissionRequest`, when the list did not change and holds no one else, it runs `"$script" working` before the given command
- `share/claude-code-hooks.jq`: no change, so the filter still prints nothing for settings installed by 0.1.0

### Plugin entry point (`tamed.tmux`)

- No change

### Contract and compatibility

- None

### Documentation

- README, the Claude Code hooks section and the known limitations; `CHANGELOG.md` Unreleased; `.claude/CLAUDE.md`

## Task List

1. [ ] specification and plan
2. [ ] fake agent `tasks`, `FakeAgent.tasks`, the Claude Code constants and events
3. [ ] scenario tests in `tests/scenarios/test_background.py`; they fail against 0.1.0's wrapper where the behaviour changes, and those of `TestSubagentToolBatchAfterASubagentRequest` against a wrapper that ignores every subagent's tool batch
4. [ ] wrapper: background work on `Stop`, subagents' `PostToolBatch`, until the scenario tests pass
5. [ ] contract: samples and tests
6. [ ] documentation: README, `CHANGELOG.md`, `.claude/CLAUDE.md`
7. [ ] `./test.sh` passes; `bin/test` on macOS; a live check with Claude Code: a background subagent of more than a minute (no `idle_prompt`, one bell), a background shell, a question while a background subagent works
8. [ ] question at the end of a turn: fake agent `said`, `end_turn_saying`, `QUESTION_END` and `MAIN_AGENT`; the three question classes in `tests/scenarios/test_background.py` fail against the wrapper without the rule
9. [ ] wrapper: the `jq` program reads whether `last_assistant_message` ends in a question, and `Stop` with reporting work and such a question puts `main` on the list through `put_on`, the add that `PreToolUse` and `PermissionRequest` share, until the scenarios pass
10. [ ] contract: `last_assistant_message` in the wrapper's fields and in every `Stop` sample, `QUESTION_END` among the compared strings; README, `CHANGELOG.md`, `.claude/CLAUDE.md`; `./test.sh` and the background scenarios on macOS

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, killed afterwards
- Hooks are awaited with `wait_until`; where nothing should change, the fixture waits for a line printed after the hook, which the fake agent prints only once the hook has finished
- Tests pass under `--random-order --random-order-bucket=class`
- Verify with `./test.sh`

## Risks and Mitigations

- Risk: Claude Code uses another status for in-flight work → Mitigation: anything but `running` keeps today's waiting and bell
- Risk: Claude Code stops redrawing while a background subagent runs → Mitigation: the pane then goes `quiet` and is marked waiting without a bell, and the reporting turn still rings
- Risk: a subagent's approval is seen only through its `PostToolBatch`, since the footer shows no busy text while only a background agent works → Mitigation: the subagent's own tool batch still marks the pane working once no other agent has a request open; the live check covers it
- Risk: a request denied without a tool batch keeps its agent in the list → Mitigation: a new prompt and the start or end of a session empty it, and the main agent's own events still mark the pane
- Risk: jq 1.6 in the builder image lacks a builtin → Mitigation: only `any/2` and `?`, both in jq 1.5; `./test.sh` runs the builder's jq
- Risk: a question mark at the end of text that asks nothing rings once more and keeps the pane waiting, `main` on the list, through the subagent's tool batches until the work reports → Mitigation: only spaces, tabs, line breaks, `*`, `_` and `)` may follow it, so a quoted title, inline code and a code block's last line, which a turn that starts background work often ends with, ask nothing (`TestTurnsEndingWithAQuestionWhileWorkRunsInTheBackground`); the reporting turn and a typed prompt still clear it, and the README's Known Limitations name the rest
- Risk: jq's `$` matching at the end of any line, so a question on an earlier line counts → Mitigation: jq 1.6 and 1.8 were probed alike, and `TestTurnsEndingWithAQuestionWhileWorkRunsInTheBackground` keeps a pane working whose question is followed by a statement
