# Plan: nested-agent-rows

## Implementation Strategy

One change, in the `sessions` branch of `scripts/tamed`: its `awk` program prints a row for every agent of a session, not one per session, and the shell loop after it counts rows. `fit()`, `spent()`, `shown()`, `trimmed()`, `shorten()`, `cost()` and `esc()` do not change; each row, a session's or an agent's, goes through them as the session rows do today. Files edited: `scripts/tamed`, `tests/scenarios/test_navigation.py`, `tests/support/screen.py`, `README.md`, `CHANGELOG.md`, `.claude/CLAUDE.md`, `.specs/working-beside-waiting/SPEC.md` and its `PLAN.md`. No file is created besides this plan and its spec.

Hard-won fact 20 is the one it leans on: every row's width is counted in bytes, markup included, so a row beneath a session is fitted like any other, `├` and `└` taking 3 bytes and one column, and each row keeps one colour, its state's, as a session's note does.

## Changes by Part

### Scenario tests (`tests/`)

- `tests/scenarios/test_navigation.py`, the classes with `@pytest.mark.server_settings` giving a quiet period long enough that no working agent goes quiet while a fixture runs:
  - `TestSessionsMenuWithSeveralAgentsInASession`, also with `menu-selected-style`: under the fake clock, `queue` gets `Docs` working 2 minutes, `Test` waiting 1, `Lint` waiting 3 and `Ship` working 5, in panes created in that order; `twice` gets `Echo` waiting, its window linked into it a second time; `build` gets `Pack` working 2 minutes and `Make` working 4, `Pack`'s pane first; the client's own session gets `Read` waiting and `Plan` working. The fixture opens the menu at the clock's time, keeps it as text and with its colours and the row it opened on, then picks the third row with `g`, `Down`, `Down` and Enter. Tests read the rows of `queue`, `build`, `twice` and the client's own session, the selected row, the pane the pick reached, and the colours of `Test`'s and `Ship`'s notes against those of `Lint`'s and `Make`'s
  - `TestSessionsMenuWithSeveralAgentsOnANarrowClient`: at 80 columns, `checkout` with `Fix` waiting and `Update the API` working, whose row fills the byte limit exactly, and `frontend-shop` with `Fix login` waiting and `Update the APIs` working, one byte over it, beside an agent with a long title; the rows beneath them, and no row ending in `>`
  - `TestSessionsMenuWithSeveralAgentsOnTheNarrowestClients`, in place of `TestWorkingCountOnTheNarrowestClients`: `mix` with two waiting agents and one working; at 21 to 24 columns each of its rows shows its state whole, with tmux's `>`, or not at all
  - `TestSessionsMenuOnAClientTooShortForEveryRow`: the client's own session with an agent waiting longer, and `stack` with one waiting and three working, on a client 9 lines high: the rows read the client's session, `stack`, one `├`, `All sessions` and `Close`
  - `TestSessionsWithWaitingAndWorkingAgents` reads the rows of `mix`, `crew`, `marked`, `solo` and `lone` instead of their notes, and `TestWorkingCountOnANarrowClient` goes
  - `TestNavigationWithAgentsWaitingFromTheSameSecond`: the note of `pair` loses its `+1`, and a test reads the row beneath it
- Helpers: `block_of`, the rows of a session and of its agents, each as its name and note; `colours_before` in `tests/support/screen.py`, the last foreground and background in front of a text, beside `foreground_before`
- Contract, boundary and coverage tests: nothing to add

### Core command (`scripts/tamed`)

- `collect(field, rank)` reads a field's agents into one list, skipping a pane already read, and `before(one, other)` orders two of them: waiting before working, then the earlier start, then the lower pane number. `earliest`, `agents`, `more` and `also_working` go
- `row(label, width, attachment, agent)` builds and fits one row, a session's or an agent's; `age(start)` takes the start it counts from
- Each printed row carries the session's group, time, pane number and place, then its own order, `0` for the session's row and `1` or `2` for a waiting or working agent's, its start and its pane number; `sort` takes seven numeric keys
- The loop counts the rows for the height, sets `choice` only on a session's row, and adds `All sessions` when a row was left out; `#{server_sessions}` is no longer read
- No lock, no new `tmux` call

### Adapters

- No change

### Plugin entry point (`tamed.tmux`) and `share/tamed.conf`

- No change

### Contract and compatibility

- None: no name changes. The changed rows are noted in `CHANGELOG.md`

### Documentation

- README, "What tamed Shows", and the Known Limitations entry on working agents beside a waiting one
- `CHANGELOG.md`, Unreleased, Changed
- `.claude/CLAUDE.md`: the `sessions` row, hard-won fact 20 and the known limitations
- `.specs/working-beside-waiting/`: the menu's count is gone

## Task List

1. [ ] specification and plan
2. [ ] scenario tests; against the unchanged core the rows beneath sessions, the selected row's test aside, fail, and the rows that must stay as they are pass
3. [ ] `scripts/tamed`, until the tests pass
4. [ ] mutation checks on copies: without the rows beneath a session, with them in pane order, with working agents before waiting ones, with every mark `├`, with `choice` on every row of a session, without skipping a pane read twice, with the rows beneath a session not fitted, with a mark counted as one byte, with the fit one byte too strict, with the height counting sessions, and with `All sessions` only when a session is left out; each fails at least one test
5. [ ] the menu's `awk` under mawk 1.3.4 and macOS `awk` on the same input
6. [ ] documentation
7. [ ] `./test.sh` passes; `bin/test` on macOS

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, killed afterwards
- Marks come from the fake agent's hooks under the fake clock; the menu is read once `Close` shows
- Tests pass under `--random-order --random-order-bucket=class`
- Verify with `./test.sh`

## Risks and Mitigations

- Risk: a session's rows split up in the sort → Mitigation: every row carries its session's four keys ahead of its own three
- Risk: the menu opens on the last row of the client's session → Mitigation: `choice` only on a row whose order is `0`; the client's own session holds two agents in the scenario
- Risk: an agent listed twice, as through a window linked into its session twice → Mitigation: `collect` skips a pane it has read; the scenario links `twice`'s window again
- Risk: a row beneath a session passes the byte limit and tmux cuts its start → Mitigation: it goes through `fit()`; one row fills the limit exactly and one passes it by a byte at 80 columns
- Risk: the menu runs past a short client's bottom, `Close` with it → Mitigation: the height counts rows; the scenario on a 9-line client lists exactly what fits
- Risk: a working agent goes quiet and turns waiting while a fixture runs → Mitigation: a long `@tamed_quiet` on the classes
