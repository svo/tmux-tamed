# Feature: working-beside-waiting

The sessions menu's part of this feature, the `, <n> working` of a waiting session's note, beside the `+n` it followed, has since given way to nested-agent-rows (`.specs/nested-agent-rows/`): every agent of a session has a row of its own beneath the session's row, and the session's row names only its own agent. What this spec says about the menu describes the count as it was built; what it says about the trees still holds.

## Overview

A session often holds an agent that waits for the user next to another that is still working. Today the waiting agent wins everywhere above the single pane: the session row of the trees lists only the waiting agents, a window row lists only its waiting agents, and the sessions menu shows the waiting state, whose `+n` counts only the other waiting agents. The working agents show only in the status line's server-wide `<n> working` and on their own pane rows once the window is expanded in `prefix w`, so it is easy to leave or kill a session without knowing that work still runs there. With this feature every first view says so, as far as the client's width allows: the session row lists the working agents after the waiting ones, a window row that holds a waiting agent lists them after its flags, and the menu's note of a waiting session gains `, <n> working` whenever the row has room for it.

## User Stories

- As a tmux user running several agents in one session, I want the session's row in `prefix s` and `prefix w` to list its working agents after its waiting ones, so that I see work still running there before I act on the session
- As a tmux user with a waiting and a working agent in one window, I want that window's row in `prefix w` to list both, so that I need not expand the window
- As a tmux user opening the sessions menu, I want a waiting session's note to count its working agents, without losing anything the menu shows today at any width
- As a tool reading tamed's formats, I want `@agent_tree_waiting`, `@agent_tree_working` and `@agent_tree_state` to keep their values, so that what I built on them keeps working

## Acceptance Criteria

- [ ] Given a session `mix` whose first window, `jobs`, holds only `Lima`, working, and whose current window, `trio`, holds `Alpha` and `Ask` waiting and `Kilo` working, when `prefix s` or `prefix w` opens, then the session's row reads `mix: 2 windows (Alpha waiting 0m) (Ask waiting 0m) (Lima working 0m) (Kilo working 0m)`, still on orange: every waiting agent comes before every working one, whatever its window
- [ ] Given that session, when `prefix w` opens, then the row of `trio` reads `trio (Alpha waiting 0m) (Ask waiting 0m)* (Kilo working 0m)`: the working agents come after the window's flags, so that a narrow client cuts them before the flags
- [ ] Given that session and a session `marked` whose window `flagged` holds `Quebec` waiting and `Romeo` working, `Romeo`'s pane being the marked pane, when `prefix w` opens, then the working agents of `trio` and of `flagged` are drawn in the colour of the window's name, as the waiting ones are, and not in the grey of the flags before them
- [ ] Given that session, when `prefix w` opens, then the row of `jobs` reads `jobs-: "✳ Lima"`, as today, so a single-pane window whose agent works does not show its title twice, and the row of a single-pane window whose agent waits reads `solo (Wait waiting 0m)*: "✳ Wait"`, as today
- [ ] Given that session on a 200-column client, when the sessions menu opens, then its note reads `(Alpha waiting 0m +1, 2 working)`: the count counts the session's working agents as `+n` counts its waiting ones
- [ ] Given a session whose agents all work, when the trees or the menu open, then its rows are as today: `lone: 1 windows (Solo working 0m)` and `(Solo working 0m)`; the same holds for a session whose agents all wait
- [ ] Given a session `crew` whose window `duo` holds `Oscar` and `Papa` in two panes, both working, when `prefix w` opens, then the row of `duo` reads `duo*`, as today
- [ ] Given a session `frontend`, an 8-byte name, with `Fix login` waiting and another agent working, on an 80-column and on a 90-column client, when the menu opens, then its note reads `(Fix login waiting 0m)`, as today: the count gives way before the agent's title
- [ ] Given a session `api` with `Fix` waiting and another agent working, on an 80-column client, when the menu opens, then its note reads `(Fix waiting 0m, 1 working)`: with the count its row takes exactly the 76 bytes of the limit, which it may
- [ ] Given a session `mix` with two agents waiting and one working, on clients 21, 22, 23 and 24 columns wide, when the menu opens, then its row reads `mix`, as today, with no fragment of the state or the count
- [ ] At every width from 16 to 34 columns and at 40, 50, 80, 90, 100 and 200, for a mixed session with a short name, one with an 8-byte name, one with two waiting agents and one working, the client's own session and a name with multibyte characters, every row of the menu is the row it is today, or that row with a complete `, <n> working` added; the menu's `awk` gives the same rows under mawk 1.3.4 and macOS `awk`

## Out of Scope

- The status line: its `<n> working` still counts the whole server
- Window names: `@agent_window_suffix` still names only waiting agents
- The rows of windows without a waiting agent: a single-pane agent window already shows its pane's title after its flags, so listing its working agent there would print the title twice
- The colour, the order of the menu and the pane a row leads to: a session with a waiting agent stays orange, sorts among the waiting sessions and leads to its longest waiting agent
- A colour of its own for the count: each style in a menu row costs about 30 bytes of the byte limit (hard-won fact 20)
- Room on narrow clients (a known limitation): the trees cut each row at the client's right edge, the working agents first, and the menu's count gives way before the title, so on an 80-column client it shows only when the session's name and the agent's title take at most 11 bytes together, or the name at most 12 with no title, and on the row of a session that a client is attached to, the client's own included, only for a name of 1 byte with no title

## Platforms

Both. The trees are tmux formats that tmux evaluates. The count is worked out in the `sessions` `awk` program under `LC_ALL=C` with `split`, `length` and numbers only, which mawk 1.3.4 and macOS `awk` read alike. No macOS-only tool is involved.

## Parts Affected

### Core command (`scripts/tamed`)

- `sessions <client>`: for a session with a waiting agent, the row is built and fitted exactly as today; then `, <n> working` is added to the state when the session has working agents, the state is still shown, and the whole row with the count keeps within the byte limit, `client_width - 4`, and so within the width on screen. Otherwise the count is left out whole. `<n>` and `+n` are counted by one function, over the working and the waiting entries of the session
- Rows of sessions with only working agents, or none, do not change
- No pane option is read or written beyond what `sessions` reads today, and no lock is involved

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

No change.

### Plugin entry point (`tamed.tmux`)

No change. `share/tamed.conf`, which it sources, changes `@agent_session_tree_format`:

- the session row lists `#{W:#{P:#{E:@agent_tree_waiting}}}` followed by `#{W:#{P:#{E:@agent_tree_working}}}`, instead of the working agents only when nothing waits
- the window row lists `#{P:#{E:@agent_tree_working}}` at its end, after the window's flags, when `#{E:@agent_window_waiting}` is not `0`, in the colour of the window's name

Both are formats only, with no new `set-option` (hard-won fact 4, pitfall 7), the same on macOS and Linux. No option, format, key or hook is added.

### Contract

None changes. The `@agent_*` formats keep their names, and `@agent_tree_waiting`, `@agent_tree_working` and `@agent_tree_state` keep their values. `@agent_session_tree_format` shows more only for a session, or a window, with both waiting and working agents, and the same as before everywhere else, so a tool that draws its trees with it gets the new rows without a change. `CHANGELOG.md` notes it.

### Scenario tests (`tests/`)

In `tests/scenarios/test_navigation.py`, which tests the sessions menu, with a quiet period long enough that the working agents stay working while the fixture runs:

- `TestSessionsWithWaitingAndWorkingAgents`: the fixture starts the sessions of the criteria above with the fake agent, creating a window's working panes before its waiting ones, and `mix`'s working-only window before its mixed one, so that rows listed in pane order, or window by window, would differ, titles each agent, marks `Kilo`, `Lima`, `Oscar`, `Papa`, `Romeo` and `Solo` working and `Alpha`, `Ask`, `Quebec` and `Wait` waiting, marks `Romeo`'s pane with `select-pane -m`, then presses `prefix s` and `prefix w` on the screen's client, reading each tree, the window tree also with its colours, and opens the menu
- `TestWorkingCountOnANarrowClient`: `frontend`, and `api`, whose row with the count fills the 80-column limit exactly, each with a waiting and a working agent; the menu opened at 80, then at 90 columns
- `TestWorkingCountOnTheNarrowestClients`: `mix` with two waiting agents and one working; the menu opened at 21, 22, 23 and 24 columns

Outcomes are read from the screen through the second server, the colours with `capture-pane -e` through a new `Screen.styled_capture`. No stub is needed, and the coverage list gains nothing.

## Documentation

- README: the trees and the sessions menu in "What tamed Shows", saying that the count appears only when the row has room and gives way before the agent's title
- `CHANGELOG.md`, Unreleased, Changed
- `.claude/CLAUDE.md`: the `sessions` row, the formats bullet on what the tree format lists, and hard-won fact 20 for the count
- `.claude/skills/test-generator/SKILL.md`: `Screen.styled_capture` among the screen's helpers

## Open Questions

The user chose "Both" (design question 2, option 4): the working agents in the trees, a window row only where the window also holds a waiting agent, and a working count in the menu that gives way before the title.

- Whether an 80-column client should show the work too. With the orders chosen, it mostly does not: a session row's working agents come after its waiting agents' titles, and the menu's count comes after the title. A short `(<n> working)` in front of the titles in the trees, and a count that takes its room from the end of the title in the menu, would show it there, at the cost of rows that differ from today's in more cases; that is the user's call
