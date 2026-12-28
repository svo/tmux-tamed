# Plan: working-beside-waiting

The sessions menu's part of this feature, the `, <n> working` of a waiting session's note, beside the `+n` it followed, has since given way to nested-agent-rows (`.specs/nested-agent-rows/`): every agent of a session has a row of its own beneath the session's row, and the session's row names only its own agent. What this plan says about the menu describes the count as it was built; what it says about the trees still holds.

## Implementation Strategy

Two independent changes, both in existing files. The trees change in one line of `share/tamed.conf`, the composition of `@agent_session_tree_format`; the formats it composes from stay as they are. The menu changes in the `sessions` `awk` program of `scripts/tamed`, after `fit()`, which itself does not change: the count is added to a row only once that row is final, so no row can show less than it does today. Files edited: `share/tamed.conf`, `scripts/tamed`, `tests/scenarios/test_navigation.py`, `tests/support/screen.py`, `README.md`, `CHANGELOG.md`, `.claude/CLAUDE.md`, `.claude/skills/test-generator/SKILL.md`. No file is created besides this plan and its spec.

Hard-won facts it leans on: 4 (every `set-option` redraws every client), so the trees stay pure formats that tmux evaluates when it draws; 20 (a menu row's width is counted in bytes, markup included), so the count is added only when `spent()`, the row's bytes after expansion, stays within the limit, which also keeps it within the width on screen.

## Changes by Part

### Scenario tests (`tests/`)

- `tests/scenarios/test_navigation.py`, with `@pytest.mark.server_settings` giving a quiet period long enough that no working agent goes quiet while a fixture runs:
  - `TestSessionsWithWaitingAndWorkingAgents`: the fixture starts `mix` (window `jobs` with `Lima`, then window `trio` with `Kilo`, `Alpha` and `Ask` in three panes, the working one created first, selected so that it is the session's current window), `solo` (`Wait`), `crew` (window `duo` with `Oscar` and `Papa`, both working), `marked` (window `flagged` with `Romeo` working and `Quebec` waiting, `Romeo`'s pane marked with `select-pane -m`) and `lone` (`Solo`), titles them, marks the working ones with `claude_code.prompt` and the waiting ones with `claude_code.start_session`, presses `prefix s` and `prefix w` on the screen's client and keeps what each tree shows, the window tree also with its colours, then opens the menu. Tests read the session row in both trees, the rows of `trio`, `jobs`, `duo` and `solo` in `prefix w`, the colour of the working agents against the colour of the window's name in the rows of `trio` and `flagged`, the session row of `lone`, and the notes of `mix`, `solo` and `lone`
  - `TestWorkingCountOnANarrowClient`: `frontend` with `Fix login` waiting and `api` with `Fix` waiting, each beside an agent working; the menu at 80 and at 90 columns; the note of `frontend` is `(Fix login waiting 0m)` at both, its row one byte over the limit at 90, and that of `api` is `(Fix waiting 0m, 1 working)` at 80, where its row fills the limit exactly
  - `TestWorkingCountOnTheNarrowestClients`: `mix` with two waiting agents and one working; the menu at 21 to 24 columns; the row is `mix` at each
- Helpers: `close_menu`, `menus_at` (a narrow menu at each of several widths, closed after each), `mixed_session` and `mixed_window` (a new session, or a new window in a session, whose working panes come before its waiting ones), `press_tree_key` (presses the key, waits for the last session row, keeps the tree as text and with its colours, quits the tree), `session_row` and `window_row`, which find a row of the captured tree, `styled_window_row`, which finds it among the coloured lines, and `style_at`, the last colour sequence in front of a text; `Screen.styled_capture` in `tests/support/screen.py` runs `capture-pane -e`
- Contract, boundary and coverage tests: nothing to add; `SESSION_LINE` in `tests/contracts/test_provider.py` still holds

### Core command (`scripts/tamed`)

- `agents(field)` counts the entries of a field with a start time, the rule `earliest` used for `+n`; `more(field)` builds `+n` from it, so `earliest` no longer counts
- `also_working(field)`, called after `fit()` for a session in the waiting group, adds `, <n> working` to the state when `n` is not 0 and the state is shown, and takes it away again when `spent()` then passes the limit
- No lock, no new `tmux` call: the menu still makes one `list-sessions` call and one `display-menu` call

### Adapters

- No change

### Plugin entry point (`tamed.tmux`) and `share/tamed.conf`

- `@agent_session_tree_format`: the session row concatenates the waiting and the working titles; the window row ends in `#{?#{E:@agent_window_waiting},#[default]#{?window_marked_flag,#[fg=thememagenta],}#{P:#{E:@agent_tree_working}},}`, after its flags and the single-pane title, so that the working titles take the colour of the name and a narrow client cuts them before the flags

### Contract and compatibility

- None: no name changes, and `@agent_tree_waiting`, `@agent_tree_working` and `@agent_tree_state` keep their values. The changed output of `@agent_session_tree_format` is noted in `CHANGELOG.md`

### Documentation

- README, "What tamed Shows": the trees and the sessions menu
- `CHANGELOG.md`, Unreleased, Changed, first
- `.claude/CLAUDE.md`: the `sessions` row, the formats bullet and hard-won fact 20
- `.claude/skills/test-generator/SKILL.md`: `Screen.styled_capture` among the screen's helpers

## Task List

1. [ ] specification and plan
2. [ ] scenario tests in `tests/scenarios/test_navigation.py`; against the unchanged core the session row, the `trio` row and the menu's note of `mix` fail, and the rows that must stay as they are pass
3. [ ] `share/tamed.conf`: the session row and the window row, until the tree tests pass
4. [ ] `scripts/tamed`: `agents`, `more(field)` and `also_working`, until the menu tests pass
5. [ ] mutation checks on copies: without the session row's part, with the session row in pane order, with the session row listed window by window, with every window row listing its working agents, with every window of several panes listing them, with a window's working agents before its flags, with them in the flags' grey, without the marked window's colour, with that colour on every window, with the count added without the byte check, with the byte check one byte too strict and one byte too loose, with the state put back in part, with the count built into the state before `fit()`, and without the count; each fails at least one test
6. [ ] the menu's rows against main's at widths 16 to 34, 40, 50, 80, 90, 100 and 200; the `awk` under mawk 1.3.4 and macOS `awk` on the same input
7. [ ] documentation: README, `CHANGELOG.md`, `.claude/CLAUDE.md`, the test-generator skill
8. [ ] `./test.sh` passes; `bin/test` on macOS

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, killed afterwards
- Marks come from the fake agent's hooks; the trees are opened with the real keys on the screen's client and read once their last session row has been drawn; the menu is read once `Close` shows
- Tests pass under `--random-order --random-order-bucket=class`
- Verify with `./test.sh`

## Risks and Mitigations

- Risk: the count takes bytes from the title and the row ends in `>` or loses its title → Mitigation: the count is added after `fit()`, only when the whole row stays within the limit; the 80- and 90-column scenario pins the title
- Risk: removing the count leaves a fragment of the state → Mitigation: the state is put back exactly as `fit()` left it; the 80- and 90-column scenario fails when it is not, and the 21-to-24-column scenario pins the bare name, which a count built into the state before `fit()` broke
- Risk: the working titles push a window's flags past a narrow client's right edge → Mitigation: they come after the flags
- Risk: after the flags the working titles take the flags' grey → Mitigation: the style goes back to the default, or to the marked window's colour, in front of them; the window tree is read with its colours for an unmarked and a marked window
- Risk: the fixture creates panes and windows in the order the rows list them, so a row in pane order, or listed window by window, passes → Mitigation: a window's working panes are created before its waiting ones, and `mix`'s working-only window comes before its mixed one
- Risk: the byte check is one byte off, so the count shows on a row one byte too long or goes from a row that fills the limit exactly → Mitigation: the 90-column row of `frontend` passes the limit by one byte, and the 80-column row of `api` fills it exactly
- Risk: a single-pane agent window prints its title twice → Mitigation: a window row lists working agents only when the window also holds a waiting agent, which needs at least two panes
- Risk: a working agent goes quiet and turns waiting while a fixture runs → Mitigation: a long `@tamed_quiet` on the classes
