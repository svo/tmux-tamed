# Feature: nested-agent-rows

## Overview

A session that holds several agents is one row of the sessions menu. The row names its longest waiting agent, or longest working when none waits, counts its other agents in that state as `+n` and, beside a waiting agent, counts the working ones as `, <n> working`. Only that agent can be reached from the menu: to reach another, the user opens the trees, or presses `prefix a` again and again for a waiting one, and the counts give way first on a narrow client. With this feature every other agent of the session has a row of its own beneath the session's row, marked `├`, or `└` for the last, with its title, state and age in its state's colour, and picking it goes to its pane. The session's row names only its own agent, so its note loses `+n` and the working count. The sessions keep their order and their groups: a session with a waiting agent stays among the waiting sessions, its working agents listed under it.

## User Stories

- As a tmux user running several agents in one session, I want each of them on a row of its own in the sessions menu, so that I can go straight to any of them, the working ones included
- As a tmux user, I want a session's agents listed beneath it, waiting before working and each longest first, so that the session stays one block and the agent I am most likely to want comes first
- As a tmux user, I want the menu to open on my own session's row, as today, whatever agents it holds

## Acceptance Criteria

- [ ] Given a session `queue` whose panes, in the order they were created, hold `Docs`, working for 2 minutes, `Test`, waiting for 1 minute, `Lint`, waiting for 3 minutes, and `Ship`, working for 5 minutes, when the sessions menu opens, then its rows read, in this order, `queue` with `(Lint waiting 3m)`, `├` with `(Test waiting 1m)`, `├` with `(Ship working 5m)` and `└` with `(Docs working 2m)`: the session's row names its longest waiting agent, and the rows beneath it list its waiting agents, then its working ones, each by how long it has waited or worked, not in the order the panes were created
- [ ] Given that session, when the menu opens, then the note of each waiting agent's row is drawn in the colours of a waiting session's note, and that of each working agent's row in the colours of a working session's note
- [ ] Given that session, when the row of `Ship` is picked, then the client goes to `Ship`'s pane, as picking a session's row goes to its agent's
- [ ] Given a session `crew` whose agents both work, when the menu opens, then it sorts among the working sessions, as today, its row naming the one that has worked longer and a `└` row beneath it naming the other
- [ ] Given two agents of one session that started waiting in the same second, in two windows, when the menu opens, then the session's row names the agent whose pane was created first, with no `+1`, and the row beneath it the other
- [ ] Given a session whose agents' window is linked into it twice, when the menu opens, then its agent has one row, the session's: an agent the session lists twice gets no row of its own
- [ ] Given a client whose own session holds two agents, when the menu opens, then the session's row is selected, not a row beneath it
- [ ] Given a session with one agent, or none, when the menu opens, then its row is as today
- [ ] Given a session with a waiting and a working agent on an 80-column client, when the menu opens, then each row fits within the byte limit, `client_width - 4`, as the session rows do: a long title is shortened with `…`, never inside a multibyte character, or left out, so no row ends in tmux's `>`. On clients 21 to 24 columns wide each row keeps its state whole, ending in tmux's `>`, or leaves it out when even that is wider than the client, as a session's row does today: for `mix`, with two agents waiting and one working, the session's row reads `mix` at 21 columns and `mix  (waiting 0m)>` from 22, and the rows beneath it `├  (waiting 0m)>` and `└  (working 0m)>`
- [ ] Given a client too short for every row, when the menu opens, then rows drop from the bottom as sessions did: those without agents, then the working, the rows beneath a session before the session's own, and `All sessions` shows under the last listed row
- [ ] The menu's `awk` gives the same rows under mawk 1.3.4 and macOS `awk` for the same input

## Out of Scope

- The trees and the status line, which already show every agent
- A cap on the rows beneath one session: every agent gets a row, and on a client too short for them all, rows drop from the bottom
- The window's name or the pane's number on the rows beneath a session: every window is named after its command unless the user names it, so its name rarely tells two agents apart, and two agents often share a window
- A key on each row: the rows have none today
- A cut row beneath a session showing that more agents follow: a session's last listed row keeps its `├` when the rows after it dropped

## Platforms

Both. The rows are worked out in the `sessions` `awk` program under `LC_ALL=C` with `split`, `sub`, `length` and numbers only, and ordered by `sort` with numeric keys, which mawk 1.3.4, macOS `awk` and both `sort`s read alike. No macOS-only tool is involved.

## Parts Affected

### Core command (`scripts/tamed`)

- `sessions <client>`: the `awk` program reads each session's waiting and working agents into one list, once each, by pane, and takes the session's agent as today, the longest waiting, or the longest working when none waits, the pane created first breaking a tie. It prints the session's row as today, without `+n` or the working count, then a row for each other agent, `├`, or `└` for the last, with that agent's note, fitted to the byte limit by the same `fit()`, and leading to that agent's pane. Each row carries the session's sort keys and three of its own, so `sort` keeps a session's rows together, the session's first, then its waiting agents and then its working ones, each by its start time and pane number
- The menu's height counts rows, not sessions: when the rows and the separators do not all fit, one line is kept for `All sessions` and the rows drop from the bottom; `All sessions` shows whenever a row did not fit
- The menu opens on the client's own session's row, never on a row beneath it
- `agents`, `more` and `also_working` go: nothing counts agents any more
- No pane option is read or written beyond what `sessions` reads today, no lock is involved, and the menu still makes one `list-sessions` call and one `display-menu` call

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

No change.

### Plugin entry point (`tamed.tmux`) and `share/tamed.conf`

No change.

## Contract and Compatibility

No option, format, key or hook changes. The menu's rows change, as `CHANGELOG.md` says: the `+n` and `, <n> working` of a session's note are gone, its other agents listed beneath it instead.

## Documentation

- README, "What tamed Shows": the sessions menu
- README, Known Limitations: the working count's entry gives way to one on rows beneath a session on narrow and short clients
- `CHANGELOG.md`, Unreleased, Changed
- `.claude/CLAUDE.md`: the `sessions` row, hard-won fact 20 and the known limitations
- `.specs/working-beside-waiting/SPEC.md` and its plan: the menu's working count is gone, replaced by this feature
