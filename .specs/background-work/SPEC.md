# Feature: background-work

## Overview

Claude Code can hand work to the background: a subagent or a workflow that reports back when it finishes, or a shell or a monitor that runs on its own. Today a turn that ends with such work running marks the pane waiting and rings the bell, although Claude Code will start a turn by itself as soon as a subagent or a workflow reports, and a second bell follows when that turn ends. And a background subagent's own tool batches mark the pane working while the main agent waits on a question or a permission request, which drops the request's approval watcher. With this feature a turn that ends while a background subagent or workflow is running leaves the pane working, so the bell rings once, when the work has been reported; a turn that ends with only shells, monitors or other work running still marks the pane waiting and rings, since a dev server or a watcher may run for hours; and a subagent's tool batch takes the pane out of waiting only when no other agent has a question or a permission request open, so a subagent whose own request was approved is seen working again. A turn whose last message ends in a question still marks the pane waiting and rings while such work runs, and counts as the main agent's open request until it is answered or the work reports.

## User Stories

- As a tmux user running Claude Code, I want a pane that hands work to a background subagent to stay working, so that the bell rings when the result is in, not when the work starts
- As a tmux user running Claude Code with a dev server in a background shell, I want each turn's end to ring as before, so that a server that never ends does not silence the agent
- As a tmux user answering a question or a permission request while a background subagent works, I want the pane to stay waiting until I answer, and the approval watcher to keep watching, so that the request is not hidden and the approval is seen
- As a tmux user whose Claude Code asks a question in plain text while a background subagent works, I want the pane to show waiting and ring, so that the question does not wait unseen until the work has reported

## Acceptance Criteria

- [ ] Given a working pane, when Claude Code's `Stop` hook input lists a background task of type `subagent` or `workflow` with status `running`, then `@agent_working` keeps its time, `@agent_waiting` stays unset, no message shows and no bell rings
- [ ] Given that pane, when Claude Code starts the turn that reports the work (`UserPromptSubmit`) and that turn ends with no such task, then the pane is marked waiting, the message shows and one bell rings
- [ ] Given a working pane, when the `Stop` input lists only background tasks of other types (`shell`, `monitor`, or any other), or only finished ones, or none, then the pane is marked waiting as before
- [ ] Given a working pane, when the `Stop` input lists a running background subagent next to running shells, then the pane stays working
- [ ] Given a pane waiting on a question (`PreToolUse` of `AskUserQuestion`), when a subagent's `PostToolBatch` fires (the input has an `agent_id`), then `@agent_waiting` keeps its time, its label stays and `@agent_working` stays unset
- [ ] Given a pane waiting on a permission request (`asking`), when a subagent's `PostToolBatch` fires, then the pane stays waiting, `@agent_asking` keeps the request and its watcher keeps running
- [ ] Given a pane waiting on a permission request, when the main agent's `PostToolBatch` fires (no `agent_id`), then the pane is marked working, as before
- [ ] Given a pane waiting on a background subagent's permission request, when that subagent's `PostToolBatch` fires, then the pane is marked working, and its next request marks it waiting again
- [ ] Given a pane waiting on one subagent's permission request, when another subagent's `PostToolBatch` fires, then the pane stays waiting with the request; when the asking subagent's `PostToolBatch` fires, then the pane is marked working
- [ ] Given a subagent's request left open when a new prompt is submitted, when another subagent asks and its `PostToolBatch` fires, then the pane is marked working
- [ ] Given a pane waiting on the main agent's question and a subagent's request, when the main agent's `PostToolBatch` fires, then the pane stays waiting with the subagent's request; when the turn then ends with that subagent running in the background, the pane stays waiting; when the subagent's `PostToolBatch` fires, the pane is marked working
- [ ] Given a pane waiting on a subagent's request, when the same subagent asks again with no tool batch in between, then a bell rings; when the main agent waits on a question meanwhile, then no bell rings and the question's waiting time stays
- [ ] Given a working pane, when the `Stop` input lists a running background subagent or workflow and its `last_assistant_message` ends in `?`, followed by nothing but spaces, tabs, line breaks, `*`, `_` and `)`, then the pane is marked waiting, the message shows, one bell rings and `@tamed_claude_askers` holds `main`
- [ ] Given that pane, when the subagent's `PostToolBatch` fires, or the subagent asks and its `PostToolBatch` follows, then `@agent_waiting` keeps its time, `@agent_working` stays unset and no bell rings; when the task notification that reports the subagent arrives, or a prompt is typed, then the list is empty and the pane is marked working; when the reporting turn ends with no such task, one bell rings
- [ ] Given a working pane, when the `Stop` input lists a running background subagent and its last message ends in a statement, answers its own question in the same line (`Why? Because …`), ends in a link with a query, has a question on an earlier line and a statement on its last, or ends in a quoted title, inline code or a code block whose last line ends in `?`, then the pane stays working as above
- [ ] The saved `Stop` samples carry `background_tasks` and `last_assistant_message`; the sample of a turn that ends while a background subagent runs carries an entry whose `type` is `subagent` and whose `status` is `running`; the wrapper reads no field the samples do not carry

## Out of Scope

- A third state for "working in the background": the pane is working or waiting, as the contract defines; the menu, trees, window names and status line are unchanged
- `session_crons` (`/loop` schedules): between runs the session is idle, so the pane stays waiting
- Background shells and monitors: tamed cannot tell a build from a server, so they keep today's waiting and bell
- `StopFailure`: its input carries no `background_tasks`, and an error needs attention, so it marks the pane waiting as before
- A question asked in plain text that does not end the turn's last message in `?`, as a request (`Let me know which you prefer.`) or a question with a statement after it: the pane stays working until the work reports and that turn ends (a known limitation). Telling such text from a report would take reading the language, not a mark
- A question at the end of a turn with only shells, monitors or no background work running: the pane is marked waiting and rings as before, and `main` is not added to the list, since no subagent's tool batch can follow

## Platforms

Both. The change is in the wrapper (POSIX sh and jq), with the jq features of jq 1.6 (`any/2`, `.field?`). No macOS-only tool is involved.

## Parts Affected

### Core command (`scripts/tamed`)

No change. The wrapper runs `working` in place of `waiting`, and runs nothing for a subagent's `PostToolBatch` while another agent has a request open.

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

- The hook table does not change: `Stop` still runs `tamed-claude waiting 'Claude Code'` and `PostToolBatch` still runs `tamed-claude working`. Settings installed by 0.1.0 therefore get the new behaviour with the new wrapper, without a new install
- The wrapper reads one more value from the hook input: whether `background_tasks` holds an entry whose `type` is `subagent` or `workflow` and whose `status` is `running`. On `Stop`, when it does, the wrapper runs the core's `working` instead of the command it was given
- The wrapper reads whether `last_assistant_message` is a string that ends in a question, with `test("[?][ \t\n*_)]*$")`, which jq 1.6 and 1.8 read alike and which takes `$` as the end of the text or the place before a last line break, not the end of any line. On `Stop` with a running subagent or workflow and such a question, it adds `main` to the list instead of removing it, so the list is not empty and the wrapper runs the `waiting` it was given
- The wrapper keeps the agents with a question or a permission request open in a pane option of its own, `@tamed_claude_askers`: `main` or a subagent's `agent_id`. `PreToolUse` and `PermissionRequest` add the agent, its `PostToolBatch` removes it, the main agent's `Stop` and `StopFailure` remove `main`, and `UserPromptSubmit`, `SessionStart` and `SessionEnd` empty the list. It is written only when it changes, since every `set-option` redraws every client
- On `PostToolBatch`, the main agent's or a subagent's, the wrapper exits without running the core while the list, without the agent whose batch ended, is not empty; on `Stop` it runs `working` for background work only when the list is empty
- On a subagent's `PreToolUse` or `PermissionRequest` while that subagent is already the only one in the list, the wrapper runs `working` before the given command: an agent's requests come one at a time, so its earlier one was answered, possibly within the same tool batch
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
  - `TestSubagentToolBatchAfterASubagentRequest`: a subagent's request followed by its own tool batch and a second request; one subagent's tool batch during another's request, then the asking subagent's; a request left open by a new prompt
  - `TestMainAgentWhileASubagentAsks`: a question and a subagent's request open, then the main agent's tool batch, the end of its turn with the subagent in the background, and the subagent's tool batch
  - `TestSubagentAskingAgain`, with `FAKE_FRONT_PID=1` and the screen: a subagent asks twice with no tool batch in between, then once more while the main agent waits on a question
  - `TestTurnsEndingWithAQuestionWhileWorkRunsInTheBackground`: one pane per last message, each with a subagent or workflow running, the questions marked waiting and the rest left working
  - `TestQuestionAskedWhileASubagentWorks`: a question with a subagent running, then the subagent's tool batch, a subagent's request and its tool batch, the report and a typed prompt
  - `TestQuestionAskedWhileASubagentWorksRings`, with `FAKE_FRONT_PID=1` and the screen: the question's message and bell, no bell for a subagent's request and tool batch during it, and the bell of the reporting turn
- The fake agent gains `said [line]...`, which sets the `last_assistant_message` later hooks send, and `FakeAgent.said`; `tests/support/claude_code.py` gains `QUESTION_END`, `MAIN_AGENT` and `end_turn_saying`
- The fake agent gains `tasks [<type>:<status>]...`, which sets the `background_tasks` later hooks send, and `FakeAgent.tasks`; a hook is known to have finished when a `print` sent after it shows, since the fake agent runs its commands, hooks included, one after another
- `tests/support/claude_code.py` names the task types and the status the wrapper treats as reporting back
- `tests/contracts/test_claude_code.py`: the wrapper's fields now include `background_tasks` and its entries' `type` and `status`, and `last_assistant_message`, whose presence in every `Stop` sample is checked, and the strings it compares with include `QUESTION_END`; compared with the fields of the samples' entries; new tests for the `Stop` samples and for the values the wrapper matches
- New samples `Stop-background-agent.json` and `Stop-background-shell.json`, from Claude Code 2.1.347, paths and ids replaced
- Coverage list: nothing new (no command, observe value, option or hook event)

## Documentation

- README: the Claude Code hooks section says what the wrapper adds for background work and for subagents' tool batches; the known limitations gain the question in plain text that does not end in `?` with a background subagent running
- `CHANGELOG.md`, Unreleased: Changed (turns that end with a background subagent or workflow running), Fixed (a subagent's tool batch no longer ends a question or a permission request)
- `.claude/CLAUDE.md`: the adapter paragraph, and a hard-won fact on Claude Code's background work

## Open Questions

- A live check showed that a background subagent asks for permission itself, and that once its request is approved only its own `PostToolBatch` shows that it works again: the footer has no busy text while only a background agent works. Ignoring every subagent's `PostToolBatch` therefore left the pane waiting while the subagent worked, and its next request rang no bell; hence the list of agents with a request open. A second live check showed a subagent putting two commands that each needed approval into one tool batch, with `PostToolBatch` only after both; hence the second request is taken as a sign that the first was answered. The same check showed that answering the main agent's question while a subagent's request was open marked the pane working, through the main agent's `PostToolBatch`, until Claude Code's `permission_prompt` notification came, if it came before the request was answered; hence no tool batch marks the pane working while anyone has a request open

- `status` values: Claude Code's documentation shows only `running` and says each entry "describes one in-flight task". Matching `running` exactly means an unknown status falls back to today's waiting and bell, the safe side
- `teammate`, `cloud session` and `MCP task` also report back in some form, but may run for a long time; they keep today's behaviour until there is evidence either way
