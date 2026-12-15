# Feature: background-work

## Overview

Claude Code can hand work to the background: a subagent or a workflow that reports back when it finishes, or a shell or a monitor that runs on its own. Today a turn that ends with such work running marks the pane waiting and rings the bell, although Claude Code will start a turn by itself as soon as a subagent or a workflow reports, and a second bell follows when that turn ends. And a background subagent's own tool batches mark the pane working while the main agent waits on a question or a permission request, which drops the request's approval watcher. With this feature a turn that ends while a background subagent or workflow is running leaves the pane working, so the bell rings once, when the work has been reported; a turn that ends with only shells, monitors or other work running still marks the pane waiting and rings, since a dev server or a watcher may run for hours; and a subagent's tool batch never takes the pane out of waiting.

## User Stories

- As a tmux user running Claude Code, I want a pane that hands work to a background subagent to stay working, so that the bell rings when the result is in, not when the work starts
- As a tmux user running Claude Code with a dev server in a background shell, I want each turn's end to ring as before, so that a server that never ends does not silence the agent
- As a tmux user answering a question or a permission request while a background subagent works, I want the pane to stay waiting until I answer, and the approval watcher to keep watching, so that the request is not hidden and the approval is seen

## Acceptance Criteria

- [ ] Given a working pane, when Claude Code's `Stop` hook input lists a background task of type `subagent` or `workflow` with status `running`, then `@agent_working` keeps its time, `@agent_waiting` stays unset, no message shows and no bell rings
- [ ] Given that pane, when Claude Code starts the turn that reports the work (`UserPromptSubmit`) and that turn ends with no such task, then the pane is marked waiting, the message shows and one bell rings
- [ ] Given a working pane, when the `Stop` input lists only background tasks of other types (`shell`, `monitor`, or any other), or only finished ones, or none, then the pane is marked waiting as before
- [ ] Given a working pane, when the `Stop` input lists a running background subagent next to running shells, then the pane stays working
- [ ] Given a pane waiting on a question (`PreToolUse` of `AskUserQuestion`), when a subagent's `PostToolBatch` fires (the input has an `agent_id`), then `@agent_waiting` keeps its time, its label stays and `@agent_working` stays unset
- [ ] Given a pane waiting on a permission request (`asking`), when a subagent's `PostToolBatch` fires, then the pane stays waiting, `@agent_asking` keeps the request and its watcher keeps running
- [ ] Given a pane waiting on a permission request, when the main agent's `PostToolBatch` fires (no `agent_id`), then the pane is marked working, as before
- [ ] The saved `Stop` samples carry `background_tasks`; the sample of a turn that ends while a background subagent runs carries an entry whose `type` is `subagent` and whose `status` is `running`; the wrapper reads no field the samples do not carry

## Out of Scope

- A third state for "working in the background": the pane is working or waiting, as the contract defines; the menu, trees, window names and status line are unchanged
- `session_crons` (`/loop` schedules): between runs the session is idle, so the pane stays waiting
- Background shells and monitors: tamed cannot tell a build from a server, so they keep today's waiting and bell
- `StopFailure`: its input carries no `background_tasks`, and an error needs attention, so it marks the pane waiting as before
- A plain-text question at the end of a turn while a background subagent runs: the pane stays working until the subagent reports and that turn ends (a known limitation)

## Platforms

Both. The change is in the wrapper (POSIX sh and jq), with the jq features of jq 1.6 (`any/2`, `.field?`). No macOS-only tool is involved.

## Parts Affected

### Core command (`scripts/tamed`)

No change. The wrapper runs `working` in place of `waiting`, and runs nothing for a subagent's `PostToolBatch`.

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

- The hook table does not change: `Stop` still runs `tamed-claude waiting 'Claude Code'` and `PostToolBatch` still runs `tamed-claude working`. Settings installed by 0.1.0 therefore get the new behaviour with the new wrapper, without a new install
- The wrapper reads one more value from the hook input: whether `background_tasks` holds an entry whose `type` is `subagent` or `workflow` and whose `status` is `running`. On `Stop`, when it does, the wrapper runs the core's `working` instead of the command it was given
- On `PostToolBatch` with an `agent_id`, the wrapper exits without running the core
- Every other event behaves as before. Input that is not JSON, or that lacks the field, falls back to the given command

### Plugin entry point (`tamed.tmux`)

No change.

### Contract

None: the commands, the title protocol, the `@agent_*` options and formats, the hook table and the old names are unchanged. What changes is which command the Claude Code adapter runs for two of Claude Code's inputs.

### Scenario tests (`tests/`)

- New `tests/scenarios/test_background.py`:
  - `TestTurnsEndingWithBackgroundWork`: one server, one fake agent per kind of background work (none, a running subagent, a running workflow, a running subagent next to a running shell, a running shell, a running monitor, a finished subagent), each started, prompted and stopped once
  - `TestBackgroundSubagentReported`, with `FAKE_FRONT_PID=1` and the screen: the turn ends with a running subagent, then the reporting turn ends with none; bells and messages counted at each end
  - `TestSubagentToolBatchWhileWaiting`: a pane waiting on a question and a pane waiting on a permission request each get a subagent's `PostToolBatch`, then the second gets the main agent's
- The fake agent gains `tasks [<type>:<status>]...`, which sets the `background_tasks` later hooks send, and `FakeAgent.tasks`; a hook is known to have finished when a `print` sent after it shows, since the fake agent runs its commands, hooks included, one after another
- `tests/support/claude_code.py` names the task types and the status the wrapper treats as reporting back
- `tests/contracts/test_claude_code.py`: the wrapper's fields now include `background_tasks` and its entries' `type` and `status`, compared with the fields of the samples' entries; new tests for the `Stop` samples and for the values the wrapper matches
- New samples `Stop-background-agent.json` and `Stop-background-shell.json`, from Claude Code 2.1.347, paths and ids replaced
- Coverage list: nothing new (no command, observe value, option or hook event)

## Documentation

- README: the Claude Code hooks section says what the wrapper adds for background work and for subagents' tool batches; the known limitations gain the plain-text question at the end of a turn with a background subagent running
- `CHANGELOG.md`, Unreleased: Changed (turns that end with a background subagent or workflow running), Fixed (a subagent's tool batch no longer ends a question or a permission request)
- `.claude/CLAUDE.md`: the adapter paragraph, and a hard-won fact on Claude Code's background work

## Open Questions

- `status` values: Claude Code's documentation shows only `running` and says each entry "describes one in-flight task". Matching `running` exactly means an unknown status falls back to today's waiting and bell, the safe side
- `teammate`, `cloud session` and `MCP task` also report back in some form, but may run for a long time; they keep today's behaviour until there is evidence either way
