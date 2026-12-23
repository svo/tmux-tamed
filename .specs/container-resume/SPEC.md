# Feature: container-resume

## Overview

`@agent_resume` lets a tool that restores a tmux workspace bring back each agent's conversation. For an agent in a container it is wrong or missing. The container reaches tamed only through the title protocol, which carries no session id, so its conversation cannot be resumed. And when an agent ran on the host in the same pane earlier, that agent's `@agent_resume` stays, the container's `waiting` or `working` marks the pane as active again, and a tool that follows the README, resuming where the pane is marked, runs a stale host conversation. With this feature a `waiting` or `working` title drops the host's `@agent_resume`, and a new title, `tamed resume <agent> <id>`, records the container's conversation in an option of its own, `@agent_remote_resume`, so that no tool mistakes it for one it can resume on the host.

## User Stories

- As a tmux user who ran an agent on the host and then one in a container in the same pane, I want a restored workspace not to start the host's old conversation, so that I do not get an agent, or an error, I did not ask for
- As an author of a container's agent hooks, I want to tell tamed the conversation's id through the pane's title, so that it can be resumed inside the container
- As a tool reading tamed's state, I want to tell a conversation on the host from one elsewhere, so that I run the resume command in the right place
- As a user of containers built before this feature, I want their titles to keep working unchanged, so that I need not rebuild them

## Acceptance Criteria

"Title" means a pane title set by a program in the pane. Every criterion reads pane options with `display-message -p`.

### A stale host conversation

- [ ] Given a pane whose host agent has gone and left `@agent_resume`, when a title signals `working`, then the pane is marked working and `@agent_resume` is unset
- [ ] Given the same pane, when a title signals `waiting <label>`, then the pane is marked waiting and `@agent_resume` is unset
- [ ] Both hold for the `tamed` and the `tmux-agent-status` prefix
- [ ] Given a pane whose host agent has gone, when no title signals anything, then `@agent_resume` stays, as today
- [ ] Given a host agent that runs its hooks through `tamed-claude`, when it starts, works, waits and stops, then `@agent_resume` holds its session, as today

### A conversation elsewhere

- [ ] Given any pane, when a title signals `tamed resume claude <id>`, then `@agent_remote_resume` is `claude <id>`, `@agent_resume` is unset, and the pane's marks do not change
- [ ] Given a pane, when `tamed resume claude <id>` and `tamed working` are sent back to back in one write, then the pane is working and `@agent_remote_resume` is `claude <id>`
- [ ] Given a pane with `@agent_remote_resume`, when titles signal `waiting` and `working`, then the option stays
- [ ] Given a pane with `@agent_remote_resume`, when a title signals `clear`, with either prefix, then the option is unset
- [ ] Given a pane with `@agent_remote_resume`, when the agent goes and the shell is back in front, then the marks go and the option stays, as `@agent_resume` does
- [ ] Given a pane with `@agent_remote_resume`, when a host Claude Code starts or is given a prompt there, then `@agent_resume` holds its session and `@agent_remote_resume` is unset
- [ ] Given two panes, when one signals `tamed resume`, then the other's options do not change

### What a title may hold

A title comes from whatever the pane shows, a remote machine included, and its id ends up in a command that a tool runs.

- [ ] Given a pane, when a title signals `tamed resume` with an id that starts with a dash, that holds anything but letters, digits, `-` and `_`, or that is missing, then no option changes
- [ ] The same holds for an agent name that is not lower-case letters, digits and dashes starting with a letter, for a third word, and for a title longer than 160 characters

## Out of Scope

- Restoring anything. tamed records; a tool such as a workspace script restores
- How to get back into the container. The container cannot know how the host reached it, so the signal does not say; the tool can tell from the pane's command and folder
- Checking that the conversation still exists, in the container or on the host
- A script for containers. The README shows the title to send; the script and its installation belong to the image
- The old prefix for the new signal. `tmux-agent-status resume` is not accepted: no script sends it, and the old prefix is kept for those that exist
- Containers that do not send the signal: their agents cannot be resumed, but no stale host conversation is offered either
- A title that a host agent's own child process sends to the pane: it drops `@agent_resume` until the agent's next prompt writes it again

## Platforms

Both. The change is in tmux formats and hooks, and one `tmux` call in the wrapper. No macOS-only tool and no `ps`, `sed`, `awk` or `date` is involved. The formats use no interval expression, so they do not depend on the system's regular expressions beyond what the present title protocol does.

## Parts Affected

### Core command (`scripts/tamed`)

No change. The rule is about titles, and the core cannot tell a title's `working` from a hook's. `forget` leaves `@agent_remote_resume` alone, as it leaves `@agent_resume`.

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

- On `SessionStart` and `UserPromptSubmit` from the main agent, the wrapper unsets `@agent_remote_resume` in the same `tmux` call that sets `@agent_resume`, so at most one of the two is set
- The hook table does not change, so no new install is needed

### Plugin entry point (`share/tamed.conf`)

In the `pane-title-changed` hook, all inside tmux, without starting a shell:

- `tamed resume <agent> <id>` sets `@agent_remote_resume` and unsets `@agent_resume`
- `waiting` and `working` titles unset `@agent_resume`, only when it is set, since every write redraws every client (hard-won fact 4)
- `clear` titles unset `@agent_remote_resume`, only when it is set

A prototype of the first two on tmux 3.8a, on a private server, showed that both signals of one write arrive in order, that the pane gets its own title back, that only the hook's pane changes, and that ids with a leading dash or a `;`, and titles that are too long, are ignored.

### Contract

| Change | Compatibility path |
| --- | --- |
| New title `tamed resume <agent> <id>` | An addition. An earlier tamed ignores it, so a container may send it to any version |
| New pane option `@agent_remote_resume` | An addition. The id does not go into `@agent_resume`, because tools written for 0.2.0 would run it on the host |
| `@agent_resume` is unset by a `waiting` or `working` title, and by `tamed resume` | Its name and value do not change, and it still outlives the agent. It goes only when another agent has taken over the pane |

The three existing titles, both prefixes, the commands and their arguments, and the old command names are unchanged. The contract tests cover `waiting`, `working` and `clear` under both prefixes and the new title.

### Scenario tests (`tests/`)

- `tests/contracts/test_provider.py`: the new title's exact bytes; `resume` and `working` back to back; the rejected ids, agent names and lengths, one pane each on one server; the dropped `@agent_resume` for each signal and prefix, in `TitleProtocolBehaviour`, which already runs once per prefix
- `tests/scenarios/test_resume.py`: a host agent exits and a title takes over; a remote conversation outlives its agent; `clear` drops it; a host agent takes over from it, once by `SessionStart` and once by `UserPromptSubmit`
- `tests/scenarios/test_exit.py` keeps `test_should_keep_the_resume_id_when_the_agent_is_gone` as it is
- The documentation check reads pane options from the core, `share/tamed.conf` and the wrappers, so the README's table must have it without a change to the check
- Coverage list: nothing new, since no command, observe value, `@tamed_*` option or hook event is added
- No stub is needed

## Documentation

- README, The Title Protocol: the new title, what it accepts, that it should be sent before `working` at each prompt and session start, and an example
- README, Pane Options: a row for `@agent_remote_resume`; the `@agent_resume` row says when a title drops it
- `CHANGELOG.md`, Unreleased: Added (the title and the option), Fixed (the stale host conversation)
- `.claude/CLAUDE.md`: the title protocol in non-negotiable 5, the state table, the hooks and the adapter paragraph

## Follow-up Outside This Repository

These complete the feature for the user and do not block it:

1. The container's hook script reads `session_id` from its hook input and sends `tamed resume claude <id>` before `working` on `UserPromptSubmit`, and after `clear` on `SessionStart`
2. The workspace script saves `@agent_remote_resume` for marked panes and, on restore, connects to the container and resumes there. Until then it sees no `@agent_resume` for such a pane, and restores a plain shell

## Open Questions

None. A separate option was chosen over a marker inside `@agent_resume`, such as `remote claude <id>`: a marker needs no new option, but every reader would have to learn it before it is safe, while a reader that does not know the separate option does nothing.
