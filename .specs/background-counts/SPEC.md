# Feature: background-counts

## Overview

Claude Code can end a turn with work still running in the background: shells, monitors, subagents and workflows. Only its own pane says so, in its footer (`1 shell still running`, `Waiting for 1 background agent to finish`). Everywhere else tamed shows only working or waiting, so a session whose agent is waiting while a build runs in a background shell, and will carry on by itself when the build ends, looks the same as one that needs you now. With this feature the waiting message and the sessions menu say what is still running at the end of an agent's last turn, in words, beside its state: `Claude Code waiting: api › main › Fix the tests · 1 shell running` and `api  (Fix the tests waiting 3m · 1 shell)`. In one long Claude Code conversation, 137 of about 303 turn ends left only shells or monitors running, and 87 of the 97 of those that did not end with a question carried on by themselves before anyone typed. A question or a permission request shows no background work, since it needs you whatever runs. The core shows a text that the adapter writes and names no agent; the counts appear for any adapter that writes the option.

## User Stories

- As a tmux user running Claude Code in several sessions, I want the sessions menu to show which waiting agents still have background work running, so that I can answer the ones that need me first and leave the ones that will carry on by themselves
- As a tmux user, I want the waiting message to say that background work is still running, so that I can tell from the message alone whether the bell asks something of me
- As a tmux user whose Claude Code ends a turn with a question while a shell runs, I want no background count beside that question, so that the count does not invite me to skip it
- As an author of an adapter for another agent, I want a pane option I can write with the background work in my own words, so that the core shows it without knowing my agent
- As a tool reading tamed's state, I want the background work in an `@agent_*` pane option, so that I can show it too

## Acceptance Criteria

- [ ] Given a working Claude Code pane, when the `Stop` input lists running background tasks, the turn's last message does not end in a question and no agent has a request open once the `Stop` has changed `@tamed_claude_askers`, then `@agent_background` holds their counts in words, by kind, joined by `, `: `<n> agent` or `agents` for `subagent`, `<n> workflow` or `workflows`, `<n> shell` or `shells`, `<n> monitor` or `monitors`, and `<n> task` or `tasks` for every other type, in that order, as in `2 agents, 1 shell`
- [ ] Given that input with entries whose `status` is not `running`, then those entries are not counted, and with none left `@agent_background` is unset
- [ ] Given a working pane, when the `Stop` input lists running background tasks and the turn's last message ends in a question (the rule of `.specs/background-work/SPEC.md`), or a subagent's request is still open, then `@agent_background` is unset
- [ ] Given a pane with `@agent_background` set, when any agent asks something, then the wrapper unsets it before it runs the core: on every `PreToolUse` and `PermissionRequest`, the main agent's or a subagent's, and on the `permission_prompt` notification, whose command is `asking`. A background subagent can ask after the `Stop` that wrote the text, and a turn that another `Stop` hook keeps going has no new prompt. The `idle_prompt` notification leaves the text
- [ ] Given a subagent's tool batch, then `@agent_background` is left as it is: only the main agent's `Stop` writes it
- [ ] Given a pane with `@agent_background` set, when `StopFailure` or `Interrupt` ends a turn, then the wrapper unsets it, also in a turn that another `Stop` hook kept going, which has no new prompt
- [ ] Given a pane with `@agent_background` set, when a `UserPromptSubmit` arrives, typed or a task notification, then the wrapper unsets `@agent_background`, whatever core command it then runs, so that a request or a question in the middle of a turn shows no background work
- [ ] Given a pane with `@agent_background` set, when the core forgets the pane (`clear`, as `SessionEnd` runs it, `ready`, as `SessionStart` runs it, or the agent gone), then `@agent_background` is unset with the other marks; when the agent is suspended with Ctrl-Z, `park` leaves it, and it shows again once the agent is resumed; a hook of the agent right after `fg`, before tamed has seen it back, keeps the text it writes or finds
- [ ] Given `@agent_background` holds the value the `Stop` would write, then the wrapper writes nothing, so that the option redraws no client (hard-won fact 4)
- [ ] Given a pane that becomes waiting with `@agent_background` set, when the waiting message shows, then it reads `<label> waiting: <session> › <window>[ › <title>] · <background> running[ (+<n> waiting)]`; with `@agent_background` unset it reads as today. A turn that ends with a subagent or workflow running keeps the pane working and announces nothing, and a question or a request unsets the text, so with Claude Code the message names only shells, monitors and other tasks, apart from an MCP server's dialog (Out of Scope)
- [ ] Given a background text holding `#`, style markup or a trailing `;`, then the message and the menu show it as written (hard-won facts 10, 20 and 35), and a text of `0` shows in both; given one holding a tab or a line break, then the menu still opens and shows a space in its place; one that is not valid UTF-8 is left out of the menu
- [ ] Given the sessions menu, when an agent of a session has `@agent_background` set, then its row's note reads `(<title> <state> <age> · <background>)`, for a session's row and for the rows beneath it, waiting or working
- [ ] Given a row that with its whole title and the background text would pass the byte limit of hard-won fact 20 (the client's width less 4, markup counted), then the agent's title gives way first, shortened or left out, and the background text stays: on an 80-column client the overview's example reads `api  (Fix t… waiting 3m · 1 shell)`, and from 85 columns it shows whole. Given a row that would pass the limit even without a title, then the background text is left out whole rather than cut, and the title takes the room as today. The rules for `(attached)`, the state and the name stay as hard-won fact 20 gives them
- [ ] Given a pane marked by the title protocol or by an adapter that never writes `@agent_background`, then the message and the menu are as today, also when the pane still holds the text of an agent suspended there with Ctrl-Z, unless the two have the same command name and the second marks the pane without `ready`

## Out of Scope

- The status line, window names, the trees and `prefix a`: they stay as they are. The trees could show the text beside an agent's state later; their width is already the most crowded part of the session row
- Counts kept current during a turn: of the events the adapter hooks, only `Stop` lists background tasks in its input (`SubagentStop`, which it does not hook, lists them too), so the text describes the end of the last turn. While the pane waits it stays right as long as the work ends by itself: a background shell, subagent or monitor that finishes starts a turn of its own, which unsets the text and, when it ends with a `Stop`, writes it again. A shell or monitor stopped from `/tasks` starts none, so its count stays until the next turn starts
- A turn stopped with Esc (`Interrupt`) or ended by an API error (`StopFailure`): neither input lists background tasks and the event itself unsets the text, so none shows until the next `Stop`, though work may still run
- A count beside a request or a question, in the middle of a turn or from a background subagent after it: the turn's prompt or the request itself has unset the text, so none shows. An MCP server's dialog that opens after the `Stop`, for a background subagent or in a turn that another `Stop` hook keeps going, is the exception, since its notification runs the same `waiting` as `idle_prompt`
- Setting the text through the title protocol: agents in containers keep `tamed waiting`, `tamed working` and `tamed clear`
- Telling a dev server from a build: tamed counts the shells; it cannot know which will end

## Platforms

Both. The adapter's counting is one more expression in the wrapper's single `jq` call, with the jq of 1.6 (the builder image) and 1.8 (macOS); the core's changes are tmux formats and the `awk` of `sessions`, under `LC_ALL=C` as today. No macOS-only tool is involved.

## Parts Affected

### Core command (`scripts/tamed`)

- `announce` adds ` · #{q/h:@agent_background} running` after the title, when `@agent_background` is not empty, tested by its length (`#{n:@agent_background}`) as the title is, inside the message's own format, so no process joins the foreground path (hard-won fact 16)
- `sessions` reads `@agent_background` beside each agent's title in its `list-sessions` format, separated so that no title can be mistaken for it and with each run of control characters replaced by a space (`#{s/[[#:cntrl#:]]+/ /:@agent_background}`), or as nothing when it is not valid UTF-8, which that substitution leaves as it is on macOS, since a pane option keeps the tabs and line breaks that tmux strips from titles and either would break the menu's rows; `row()` puts ` · <background>` after the age; `spent()` and `shown()` count it, and `fit()` drops it when the row without its title passes the byte limit, before it shortens the title to the room left
- `forget` unsets `@agent_background` in its one `tmux` call; `park` and `resume` leave it
- `start_waiting` and `working` unset it in their one `tmux` call when `@agent_suspended` is set and the parked agent's command is not back in front, with an `if -F` before they unset that option, in `start_waiting` after its lock, since the mark then belongs to another agent, which a title or another adapter started there. `@agent_suspended` alone would not do: after `fg` it stays set until tamed has seen the agent back
- No new command, observe value or lock

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

- The hook table does not change
- Builds on the question rule of `.specs/background-work/SPEC.md`, merged in #140, whose `asked` line it reads
- The wrapper's `jq` call prints one more line: the text, built from `background_tasks` entries whose `status` is `running`, grouped by `type` as above, or an empty line; it holds no line break, so the `read` of the lines after it stays aligned, and it comes before the task id, which must stay last (hard-won fact 40)
- On the main agent's `Stop` the wrapper writes the text, or unsets it when the turn ends with a question, when nothing runs or when the list is not empty after its change, in the same `tmux` call as that change of `@tamed_claude_askers`, through `if -F` so that an unchanged value is not written again; on `UserPromptSubmit`, `PreToolUse`, `PermissionRequest`, `StopFailure` and `Interrupt` it unsets it in that call when it is set, and on a notification whose command is `asking` in a call of its own. `SessionStart` and `SessionEnd` need nothing of their own, since the `ready` and `clear` they run forget the pane
- It writes the text before it runs the core command, so `announce` reads the new text

### Plugin entry point (`tamed.tmux`)

No change.

### Contract

- A new pane option, `@agent_background`: what still runs in the background as the agent's last turn ended, in the adapter's words: a short phrase on one line that names things, such as `1 shell`, without `running`, which the waiting message adds after it. The adapter writes it before it runs `waiting`, which reads it for the message, and unsets it when a prompt arrives or the agent asks something, since the core unsets it only when it forgets the pane or marks another agent in a parked one. It is added, not changed, so existing tools and adapters keep working; the README's `Pane option | Holds` table gains its row, which the documentation check requires once the wrapper sets it with `set-option -p`
- The waiting message gains its part only when the option is set
- `CHANGELOG.md` notes the option under Added

### Scenario tests (`tests/`)

- `tests/scenarios/test_background.py`: `TestBackgroundNamedAtTheEndOfATurn`, one fake agent per case (a shell, two shells and a monitor, every kind at once, a type the adapter does not know, finished entries only, a question with a shell running, a statement with a shell running), each prompted and stopped once, reading `@agent_background`; a second `Stop` with the same tasks and no prompt in between, which writes the option no second time, counted with an `after-set-option` hook; the unset on a typed prompt, on a task notification, on `SessionStart` and on `SessionEnd`; a prompt and then `Interrupt` with a shell running, which leaves it unset; `Interrupt` and `StopFailure` in a turn that carried on after its `Stop` without a prompt, which unset it; a subagent's tool batch leaving it; and the text kept through Ctrl-Z and `fg`
- In the same file, `TestHookOfAnAgentJustBroughtBackWithFg`: a `Stop` and a subagent's tool batch right after `fg`, while `resume`'s `ps` is held, which keep the text
- In the same file, `TestBackgroundBesideARequest`: a subagent's request and its question after the turn's end, the main agent's question and its request after a `Stop` with no prompt in between, and the `permission_prompt` notification alone, each unsetting the text; a `Stop` while a subagent's request is open, which writes none, and one after a request of the main agent that was denied without a tool batch, which writes it; and `idle_prompt`, which keeps it
- `tests/support/agent.py`: `MARKS` gains `@agent_background`; `tests/scenarios/test_exit.py`: an agent that exits after a turn that ended with a shell running leaves no marks
- `tests/scenarios/test_resume.py`, beside `TestTitleAfterAHostAgentHasGone`: an agent with the text set is stopped with Ctrl-Z, then a `waiting` and a `working` title mark another agent in its pane, which shows no text
- `tests/scenarios/test_life_cycle.py`: the waiting message with the text, read from the screen, alone and while another agent waits, where it comes before `(+1 waiting)`, and on a client narrow enough to cut it; the message of a title-marked pane unchanged
- `tests/scenarios/test_navigation.py`: the sessions menu with the text on a session's row, on a row beneath it and on a working row; on a narrow client, the title shortened and then left out beside the text, and the text left out whole once the row passes the limit without a title, which then shows again, each with a row that fits exactly and one a byte over, as `TestSessionsMenuWithSeveralAgentsOnANarrowClient` does, and the last also in the session the client shows, whose `(attached)` takes the room
- `tests/scenarios/test_life_cycle.py` and `test_navigation.py`, for the message and the menu: a text with `#`, `#[fg=red]` and a trailing `;`, and one of `0`; for the menu also one with a tab and a line break and one that is not valid UTF-8
- `tests/contracts/test_claude_code.py`: the wrapper's fields still only those the samples carry; the strings its `jq` program holds, which the test compares as a whole set, gain `shell`, `monitor` and the words and separators it prints, with no quoted string inside an interpolation, which the test's pattern would split
- `tests/contracts/test_provider.py`: `@agent_background` among the options other tools read
- The fake agent's `tasks` already sends any type and status; nothing new there
- Coverage list: nothing new (no command, observe value, `@tamed_*` option or hook event)

## Documentation

- README: the pane option table; the waiting message's form in the Messages and bells bullet of What tamed Shows; the sessions menu's description; the Claude Code hooks section, what the wrapper writes and when it unsets it; Known Limitations, the entry on menu rows that end in `>`, where the agent's title gives way first and then the background text, and a new one, that no background work shows after a turn stopped with Esc or ended by an API error until the next turn ends, that a shell or monitor stopped from `/tasks` still counts until the next turn starts, and that the text shows beside an MCP server's dialog and a question tamed does not take for one
- `.claude/CLAUDE.md`: the state table, the `waiting` and `sessions` rows of the commands tables, the same two entries under Known limitations, hard-won fact 20 (the menu's byte counting with the text), the adapter paragraph
- `CHANGELOG.md`, Unreleased: Added

## Decisions

Taken with the user on 2026-12-31:

1. Words, `2 agents, 1 shell`, not letters such as `A2 S1`: they read without a key
2. In the message, the text comes before `(+<n> waiting)`, beside the agent it belongs to, so a narrow client loses the count of other agents first, as today
3. In a menu row too narrow for both, the agent's title gives way before the text, since the text tells which waiting agents carry on by themselves. Titles are therefore cut more often, and left out beside a long session name
4. Working rows show the text too: subagents and workflows keep the pane working, so on waiting rows alone they would almost never show
5. A turn that ends with a question shows no text and no mark of its own
6. Every type but the four counts as `task`, so nothing running is hidden, `teammate`, `cloud session` and `MCP task` among them

## Open Questions

- The trees: worth a follow-up spec once the menu and the message have been used for a while?
- Answered by a live check with Claude Code 2.1.358 on macOS: `background_tasks` listed no finished entry and no `status` but `running`; a shell that ends, a subagent that ends or is stopped from `/tasks`, and a monitor that ends, with or without output, or passes its deadline each start a turn in an idle session, which corrects the count. A shell or a monitor stopped from `/tasks` starts none and fires no hook that would tell the adapter: the shell's count was still there more than a minute later and the monitor's after 25 seconds, so Known Limitations names both. Not checked live: workflows, and turns that end by an API error
