---
name: Test Generator with One-Assertion Rule
description: This skill should be used when the user asks to "generate tests", "create tests for", "write test cases", "add test coverage", "write tests", "add a scenario", or "test this code". This skill generates tamed's scenario, contract and boundary tests following the project's strict one-assertion-per-test rule, with a class-scoped fixture that runs each scenario once.
version: 1.0.0
---

# Test Generator with One-Assertion Rule

## Overview

tamed is tested by driving real tmux servers. This skill generates tests that follow the project's mandatory testing standards:
- **One assertion per test** (critical rule - violations will break the build)
- **Descriptive test names** using `test_should_<behaviour>_when_<condition>`
- **One scenario run per class**: a class-scoped fixture acts once, tests only read
- **Waiting, not sleeping**: asynchronous hooks are awaited with `wait_until` and a deadline
- **Every command, observe value, option and hook event has a test**, and a test reads that list from the source

## When to Use This Skill

Use this skill when:
- Adding a scenario for new or changed behaviour
- Adding a contract test for the title protocol, the hook input, or the options and formats other tools read
- Adding a boundary test or an entry to the coverage list
- Converting multi-assertion tests into separate test functions

## Critical Rule: ONE ASSERTION PER TEST

Each test function MUST contain exactly ONE assertion, written with assertpy's `assert_that`. Bare `assert` is forbidden. If a scenario has several outcomes, each outcome gets its own test; the scenario still runs once.

### Wrong (Multiple Assertions)
```python
def test_hooks(self, observations: HookObservations) -> None:
    assert_that(observations.waiting).matches(r"^\d+$")
    assert_that(observations.label).is_equal_to("Claude Code")
    assert_that(observations.working).is_not_empty()
```

### Correct (One Assertion Each)
```python
def test_should_mark_the_pane_waiting_when_the_session_starts(self, observations: HookObservations) -> None:
    assert_that(observations.waiting).matches(r"^\d+$")

def test_should_label_the_pane_when_the_session_starts(self, observations: HookObservations) -> None:
    assert_that(observations.label).is_equal_to("Claude Code")

def test_should_mark_the_pane_working_when_a_prompt_is_submitted(self, observations: HookObservations) -> None:
    assert_that(observations.working).is_not_empty()
```

## Test Naming Convention

```
test_should_<expected_behaviour>_when_<condition>
```

- `test_should_keep_the_earlier_time_when_waiting_is_repeated()`
- `test_should_mark_the_pane_waiting_from_its_last_output_when_a_working_pane_goes_quiet()`
- `test_should_restore_the_marks_with_their_original_times_when_a_suspended_agent_is_resumed()`
- `test_should_take_the_longest_waiting_pane_when_next_is_pressed()`
- `test_should_accept_the_old_prefix_when_the_title_protocol_is_used()`

Start with `test_should_`, say what is observed, end with `_when_` and the trigger. Use full words.

## The Helpers

Reuse these and extend them; do not redefine them in a test module.

| Where | What |
| --- | --- |
| `tests/support/tmux.py` | `TmuxServer(work, home, variables, missing)`: a private server with a random `-L` name, its sockets in `<work>/sockets` as `TMUX_TMPDIR`, `TMUX` and `TMUX_PANE` removed, `HOME` pointed at the fake home, `PATH` starting with `tests/support/stubs` and `<home>/.local/bin`, and `FAKE_FRONT_PID_FILE`, `FAKE_FRONT_GATE_FILE`, `FAKE_WAKE_FILE` and `FAKE_CLOCK_FILE` pointed at files in `work`. Methods: `start(command, settings)` (the session `SESSION`, 200 by 50, `default-shell /bin/sh`), `run(*arguments, check)`, `tmux(*arguments)`, `display(fmt, target)` (stripped), `expand(fmt, target)` (keeps leading spaces), `source(path)`, `global_option(name)`, `default_option(name)` (tmux's own default), `binding(key)` (a key ending in `;` included) and `bindings()` (the prefix table), `finds(command)` (on the server's `PATH`), `wait_until(predicate, timeout, interval)`, `control_output(until, timeout)` (attaches a control-mode client and returns what it received once `until` appears; messages arrive as `%message <text>`), `hook_fire_count(hook, session)`, `global_hook_fire_count(hook, window_scope)`, `set_front_pid(pid)`, `hold_front()` and `front_held(timeout)` (see The Stubs), `set_wake_time(seconds)`, `set_clock(seconds)`, `kill()` |
| `tests/support/plugin.py` | The only place that knows where the plugin's files are: `ROOT`, `ENTRY`, `README`, `SCRIPT`, `CONF`, `ADAPTER`, `HOOK_FILTER`, `PREVIOUS_CONF`, `CORE_FILES`; `script_path(name)` and `share_path(name)` give the path of a command under `scripts/` and of a file under `share/`, `plugin_files(names)` picks the plugin's files, `tamed.tmux` and what lies under `scripts/` and `share/`, out of the names it is handed, `wrapper_names(names)` picks the files under `scripts/` other than the core, and `tracked_name(script)` is `scripts/<the script's file name>`; `Adapter` is the description of an adapter: its `wrapper`, the `words` that name its agent, `hook_events`, a reader that returns its hook events, `events_header`, the header row of its events table, and `document`, the Markdown file that holds that table and the wrapper's usage, the README unless given; `install(home, further)` links `tamed`, `tamed-claude` and both old names into `<home>/.local/bin`, and next to them the links it is handed, which the `home` fixture takes from the listed adapters, `load(server)` runs `run-shell <root>/tamed.tmux`, `try_load(server)` does the same and returns the result without failing, `configuration_line()` is that `run-shell` line quoted for a configuration file, `load_previous(server)` sources the configuration tamed replaces, `load_through_link(server)` runs `tamed.tmux` through a link named `LINKED_FOLDER`, whose name holds quotes, a hash, a dollar, a backslash and the characters of a glob pattern, and `through_link(server, path)` names a plugin file through it, `run_entry(environment)` runs `tamed.tmux` outside tmux, `run(server, *arguments, pane=...)` runs the installed core command through `run-shell`, and `run_together(server, copies, *arguments, pane=...)` starts several copies of it at once from one tmux call, as several sessions' subscriptions do. What the core and the conf show: `WATCH_HOOK`, `TITLE_HOOK`, `WINDOW_SUFFIX`, `WAITING_SUFFIX`, `WAITING_SESSION`, `MESSAGE_MARK`, `OTHERS_WAITING`, `QUIET_SECONDS`, `CHECK_DELAY`. `observations(server, session)`, `observation_counts(server, sessions)` and `observers_since(server, before, timeout)` count the `observe` runs of each session's `@agent-watch` subscription, `watch_hooks(server, session)` counts the subscriptions, `subscriptions(server, session)` and `subscription_command(server, session)` read them, and `pids_running(server, subcommand)`, `pids_running_as(server, paths, subcommand)`, `watcher_pids(server)`, `watched_tokens(pids)` and `wait_for_watchers(server, count, timeout)` find the core's jobs and the approval watchers, matching each path as literal text and counting only the class's own server |
| `tests/support/agent.py` | The fake agent in a pane. `start_in_window(server, name, adapter, session)`, whose window opens in `session` when given, `start_in_session(server, session, adapter)`, `start_in_split(server, target, name, adapter)` and `start_in_shell(server, name, pane, program, adapter)`, which types it into a shell for Ctrl-Z scenarios, under `program` when given, return a `FakeAgent` once it is in front; each takes as `adapter` the wrapper the agent's hooks call, any path of an adapter, and uses the fake home's `tamed-claude` when given none. `python_named(server, name)` links Python under another name in the server's work folder, for a `program` whose name Linux shows in full. `FakeAgent` sends the fake agent's commands (`print`, `title`, `symbol`, `busy`, `dialog`, `session`, `tasks`, `hook`, `exit`; `busy(text=...)` gives the words to show where the footer goes) and the keys `suspend()` and `foreground()`, reads with `option(name)`, `expanded(name)`, `marks()`, `state()` (an `AgentState`: the marks, the open request and the approval watchers) and `shows(text)`, and waits with `wait_for_option(name)`, `print_and_wait(lines)`, `retitle(title)` and `suspend_until_parked()`. Also `new_shell_window`, `marks_of`, `is_shell`, `WINDOW`, `WAITING_WINDOW` and `EPOCH` |
| `tests/support/screen.py` | `Screen.attach(server)`: a second server whose only pane is a client of the scenario's server, with its bells logged to a file. `show(target)`, `client_format(fmt)` (any format, read from the client's own row of `list-clients`, as `shown_pane` and `shown_session` are: `display-message -p -c` without `-t` reads the session, window and pane of the session with the latest activity, not the client's), `shown_pane`, `shown_session`, `width` (the client's width as the scenario's server sees it), `resize(width)` (resizes the client and waits until the scenario's server sees the new width), `restart_status_timer()` (switches the client to the session it shows, which restarts its `status-interval` timer, so that only a redraw updates its status line within `REDRAW_TIMEOUT`), `capture()`, `styled_capture()`, which keeps the colours, `status_line()`, `bells()`, `wait_for_capture(accepted, timeout)`, `wait_for_text(text, timeout)`, `wait_for_text_gone(text, timeout)`, `wait_for_line(mark, ending, timeout)` (the last line holding `mark` once it ends in `ending`, without its trailing spaces), `wait_for_bells(count, timeout)`, `settled_bells(expected)`, `send(*keys)`, `terminal_pid`; `GRACE`, `STATUS_TIMEOUT` and `REDRAW_TIMEOUT` |
| `tests/support/processes.py` | `command_of(pid)`, `state_of(pid)` (empty once the process is gone), `children_of(pid)` and `pids_matching(pattern, parents)`, through `ps` and `pgrep` in forms BSD and procps both accept, and `literal(text)`, which escapes text for `pgrep`'s extended regular expressions. A `run-shell` job's command is a child of the server on macOS, where `sh` is bash and replaces itself with the command, but a grandchild under the `sh -c` that dash keeps running, so `plugin.py` passes the server and its children as the parents |
| `tests/support/claude_code.py` | Everything the tests know about Claude Code: `LABEL`, `DEPTH` and `PATTERN`, the arguments of its `asking` hook, which `tests/contracts/test_claude_code.py` checks against the hook filter; `REQUEST` (what `@agent_asking` matches), `MESSAGE`, `SYMBOL` and `titled(text)` for its titles, `resume_command(session_id)`, and the events `start_session(fake, label)`, `prompt(fake, agent_id)`, `stop(fake, label)`, `ask_permission(fake, label, pattern, agent_id)` and `ask_question(fake)`, each fired through the wrapper and returning the mark it waited for; `end_turn(fake, label)` and `tool_batch(fake, agent_id)` fire without waiting, and `RUNNING`, `REPORTING_TYPES` and `background_task(kind, status)` describe the background work its `Stop` lists. `hook_events()` reads the hook filter's events, and `DESCRIPTION` is the adapter's description, a `plugin.Adapter` |
| `tests/support/adapters.py` | The adapters the suite knows: `ADAPTERS` holds one description on a line each, in the order of the wrappers' names, and the module imports each adapter's support module on a line of its own in the same order. From a list it is handed it derives what the checks need: `links(listed)`, `wrappers(listed)`, `words(listed)` and `hook_events(listed)`, the last two raising an error that names the wrapper of an adapter that declares no word or whose reader returns no event, and the two sides of the wrapper check, `unlisted_wrappers(listed, tracked)` and `untracked_wrappers(listed, tracked)`. Only `tests/conftest.py` and test modules import it |
| `tests/conftest.py` | Class-scoped fixtures: `home`, a fake home with the plugin installed; `server`, a started server with the plugin loaded, killed after the class; `screen`, a `Screen` attached to it. Markers on the class shape the server: `server_environment(**variables)`, `server_settings(*lines)` (configuration read before the plugin loads, as a user's `tmux.conf`), `server_without(*commands)` (left off its `PATH`, stubs included), `previous_setup` (sources the configuration tamed replaces instead of loading the plugin), `loaded_at_start` (loads the plugin from its startup configuration, after the settings, before any session exists), `loaded_through_link` (loads the plugin through a link whose name holds quotes, a hash, a dollar, a backslash and the characters of a glob pattern) and `plugin_load_may_fail` (a load that exits non-zero does not fail the class) |
| `tests/support/source.py` | What the plugin's source defines, for the coverage and documentation tests: `commands()`, `observe_values()`, `options()`, `formats()`, `pane_options(files)`, the `@agent_*` pane options set in the files it is handed, and `adapter_usage(wrapper)`, the usage that the wrapper it is handed prints. The hook events come from each adapter's own reader, which shares the parsing here (`text_of`, `text_after`, `nesting`) |
| `tests/support/recording/tmux` | A stub `tmux` for running `tamed.tmux` without a server: `tmux.recording_environment(calls, version, format_version, attached)` puts it first on `PATH`; it answers the version and `list-sessions` (the attached-client count) and records every other call. `tmux.reporting_environment(version)`, given to `server_environment`, puts it in front of a real server instead: it answers only the version and passes every other call to the real tmux |
| `tests/support/fake_agent.py` | The fake agent, a Python 3 program run in a pane with `--control <fifo>`, `--pid-file <file>` and `--hook-command <wrapper>`; it reads one command per line |
| `tests/support/stubs/` | `lsappinfo` and `sysctl`, first on the server's `PATH`, driven by the files `set_front_pid` and `set_wake_time` write, or by `FAKE_FRONT_PID` and `FAKE_WAKE_SEC`, `lsappinfo front` held while the fifo `hold_front` makes is there, and `date`, whose `+%s` answers from the file `set_clock` writes |

The fake agent's commands: `print [n]` prints `line 1` to `line n`; `title <words>` sets the pane title with OSC 2 (the first word is the symbol); `symbol <s>` changes only the symbol; `busy [words]` shows the footer line `Working... (esc to interrupt)`, or the given words in its place, and `busy off` erases the line above the cursor, so either footer while it is the last line written; `dialog` prints a permission dialog; `session <id>` changes the `session_id` later hooks send; `tasks [<type>:<status>]...` sets the `background_tasks` later hooks send; `hook <event> [agent_id] -- <wrapper arguments>` runs the hook command with the JSON Claude Code would send (`session_id`, `hook_event_name`, `agent_id`, and `background_tasks` once `tasks` has run); `exit [code]` ends it. It stops on SIGTSTP and continues on SIGCONT like any process, so a Ctrl-Z scenario starts it with `agent.start_in_shell`, which types it into the pane's shell instead of running it with `exec`, so that the shell comes to the front when it stops.

## The Shape of a Scenario

Scenarios are slow: each starts a tmux server, loads the plugin, runs the fake agent and waits for hooks. So:

1. **One private server per scenario class**, from the `server` fixture. Never the user's own server.
2. **A class-scoped fixture acts once** and returns a frozen snapshot of what it observed. Class-scoped fixtures cannot use function-scoped ones such as `tmp_path`; use `server.work` or `tmp_path_factory`.
3. **Tests only read the snapshot.** With `--random-order --random-order-bucket=class`, tests within a class run in any order, so no test may change state or depend on another test.
4. **Drive the fake agent, never the options.** A test that runs `set-option @agent_waiting` itself proves nothing about the plugin.

```python
@dataclass(frozen=True)
class SessionStart:
    waiting: str
    label: str
    working: str


class TestSessionStart:
    @pytest.fixture(scope="class")
    @classmethod
    def started(cls, server: TmuxServer) -> SessionStart:
        fake = agent.start_in_window(server)
        waiting = claude_code.start_session(fake)
        label = fake.option("@agent_label")
        return SessionStart(waiting, label, claude_code.prompt(fake))

    def test_should_mark_the_pane_waiting_when_the_session_starts(self, started: SessionStart) -> None:
        assert_that(started.waiting).matches(EPOCH)
```

`agent.start_in_window()` makes the fifo, opens a window that runs `fake_agent.py` with `exec` and returns a `FakeAgent` once the agent, not a shell, is in front. `claude_code.start_session()` and `claude_code.prompt()` fire the hooks through the Claude Code wrapper and return the mark they waited for. Event names, the label and the approval pattern come only from `tests/support/claude_code.py`, which `adapters.py` names only to list its description; `tmux.py`, `agent.py`, `screen.py`, `processes.py` and `source.py` name no agent, and `plugin.py` names the Claude Code adapter only by its files, just as the core names no agent.

## Waiting for Hooks

Hooks and `observe` run asynchronously (`run-shell -b`, delayed checks, the approval watcher's polls, the `@agent-watch` monitor that samples once a second). A test that sleeps a fixed time is either slow or flaky. Poll a condition with a deadline instead, with `server.wait_until(predicate, timeout, interval)` or the helpers that already do: `FakeAgent.wait_for_option`, `print_and_wait`, `retitle` and `suspend_until_parked`, the `claude_code` events, `Screen.wait_for_text`, `wait_for_text_gone`, `wait_for_bells` and `settled_bells`, `plugin.wait_for_watchers`, and `plugin.observation_counts` before an action with `plugin.observers_since` after it, to know that every session holding the pane has observed the change. Wait for the state you expect, record it in the snapshot, then move on. When the expected outcome is that nothing changes (no bell, marks untouched after a symbol animation), wait for the thing that would have changed it to finish, then read; a bare `sleep` fits that case, sized from the delay it waits out, and the two cases below, and no other. Record the boolean `wait_until` returns when "it happened in time" is itself the outcome.

The monitor takes its first sample of a pane one period after it is subscribed, or after the pane joins one of its windows, and that sample only sets the baseline: a change made before it is never reported, and tmux shows no sign that the sample was taken. A scenario that needs every session to report a change therefore lets the new subscriptions take their first sample before it acts, as `let_the_new_subscriptions_take_their_first_sample` in `tests/scenarios/test_grouped.py` does. A scenario about time itself acts at fixed offsets on its own clock: `Timeline.at` in `tests/scenarios/test_sleep.py` sleeps until `WAKE_AT` to write the wake time and until `LATER_OUTPUT_AT` to print again, because when those steps happen is what the scenario tests, and there is no state to wait for; its reads at `WITHIN_THE_PERIOD_AT` and `PAST_THE_PERIOD_AT` are nothing-happened checks on the same clock. Those are the only bare sleeps: a check that nothing happened, the first-sample delay, and an action at a fixed offset on a scenario's clock.

## The Stubs

- `lsappinfo` answers only when a front pid is set: `front` prints an application serial number and `info` prints `pid = <front pid>`. Unset, it prints nothing, which is also what Linux sees: a client that shows the pane counts as looking at it, so no bell. Set it to `1` to make every client count as outside the frontmost application, so bells ring; set it to `screen.terminal_pid` to make the attached client count as looking.
- `sysctl -n kern.waketime` prints `{ sec = <wake time>, usec = 0 } <date>` when a wake time is set, with the date as a Mac prints it, and fails otherwise, which is what a machine without `kern.waketime` does. `tests/contracts/test_macos.py` compares the line with a sample from a real Mac.
- The stubs read the files `FAKE_FRONT_PID_FILE` and `FAKE_WAKE_FILE` name first. Every `TmuxServer` points them at `front_pid` and `wake` in its work folder, and `server.set_front_pid(pid)` and `server.set_wake_time(seconds)` write them, so a fixture changes the answer while the server runs; `None` writes an empty file, which counts as unset. Without the files they read `FAKE_FRONT_PID` and `FAKE_WAKE_SEC` from the environment the server was started with: put `@pytest.mark.server_environment(FAKE_FRONT_PID="1")` on the class and the `server` fixture starts with it.
- `lsappinfo front` first waits while the file `FAKE_FRONT_GATE_FILE` names, `front_gate` in the work folder, exists, keeping a file of its own beside it, `front_gate.<pid>`, while it waits. `announce` asks for the frontmost application after it has marked the pane and before it shows any message, so a fixture can act in between: `server.hold_front()` makes the gate, the hook then waits in `lsappinfo front`, and `with server.front_held() as held:` waits until it does, `held` saying whether it came, keeps it waiting while the block runs, then removes the gate and lets every waiting call go. `TestWaitingMessageOfAnAgentWorkingAgainBeforeItShows` in `tests/scenarios/test_life_cycle.py` runs `working` there. `sysctl` and `ps` wait at `wake_gate` and `ps_gate` the same way, through `hold_wake()` and `wake_held()`, and `hold_ps()` and `ps_held()`, and `server.ps_waiting()` counts the calls waiting at `ps_gate`. The gates are plain files, not fifos, because on macOS a fifo's writer closing lets only one of its waiting readers go.
- `date +%s` answers the seconds in the file `FAKE_CLOCK_FILE` names, which every `TmuxServer` points at `clock` in its work folder and `server.set_clock(seconds)` writes, so a fixture can stop the core's clock, for instance to make agents start waiting in the same second; missing or empty, and for every other call, the system's `date` answers.
- Keep the quiet period short with `@pytest.mark.server_settings("set -g @tamed_quiet 3")` on the class, so that `quiet` and `sleep` scenarios take seconds; only the classes that pin the default wait the real 15-second period plus `observe`'s two-second second look.

## Reading Outcomes

- **Options and formats**: `fake.option("@agent_waiting")` or `server.display("#{@agent_waiting}", pane)`; a global format with `fake.expanded("@agent_window_suffix")` or `server.expand("#{E:@agent_window_suffix}", pane)`, which keep the leading spaces that `display` strips; the keys with `server.tmux("list-keys", "-T", "prefix", "a")`; the hooks with `show-hooks`, `server.hook_fire_count` and `server.global_hook_fire_count`.
- **Screen only** (status line, window names, menus, messages, bells): take the `screen` fixture. `Screen.attach` starts a second `TmuxServer` in the same work folder and home whose only pane runs `env -u TMUX -u TMUX_PANE tmux -u -L <inner name> attach-session -t main`, with the status line off, `monitor-bell on`, `bell-action any` and an `alert-bell` hook that appends to a file; `capture()`, `styled_capture()` and `status_line()` read its pane and `bells()` counts the file's lines.
- **Processes**: `plugin.watcher_pids(server)`, `plugin.watched_tokens(pids)` and `plugin.wait_for_watchers(server, count)` for the approval watcher, `processes.state_of(pid)` and `processes.command_of(pid)` for anything else.
- **Exit statuses and output** of the core command and of the hook filter: `subprocess.run` with `capture_output=True`.

## Other Test Kinds

- **Contract tests**: the exact bytes of the title protocol (`\033[22;2t\033]2;tamed waiting <label>\033\\\033[23;2t`, and the same with the old `tmux-agent-status` prefix), the order in which signals sent back to back take effect, the hook input fields and event names tamed relies on (checked against saved samples with home paths, folder names and session IDs replaced), how each adapter is listed and described to the suite (for Claude Code, `TestClaudeCodeDescription` in `tests/contracts/test_claude_code.py`), and the options and formats other tools read.
- **Boundary tests** (`tests/test_boundaries.py`): the core names no agent, so none of its files holds a word that a listed adapter declares, in any letter case and inside a longer word; no tracked file has comments; every shell file is POSIX sh and executable; none of the plugin's tracked files (`tamed.tmux` and the files under `scripts/` and `share/`) names an install path such as `~/` or `.local/`; no tracked file outside the skills names a machine path; every tracked file under `scripts/` other than the core is a listed adapter's wrapper, and every listed wrapper is tracked. The checks on tracked files read `git ls-files`, so a new file counts once it is staged. The documentation's tables name exactly what the source defines: in the README the commands (`Command | Run by | Effect`), the `@tamed_*` options (`Option | Default | Effect`), the `@agent_*` formats (`Format | Shows`) and the `@agent_*` pane options that the core and the listed wrappers set with `set-option -p` (`Pane option | Holds`), and in each listed adapter's document, the README unless its description names another, the hook events its reader returns, in the one table under its header row (for Claude Code `Event | Matcher | Command`), plus its wrapper's usage line. Each code span in a row's first cell names an item by its first word, so one row can name several. The checks that read the list are functions that take a list or a description and report names, so `TestAMadeUpAdapter` hands them an adapter it builds in a temporary folder beside the listed ones, and `TestADocumentWithoutItsAdaptersParts` each listed adapter's document without its usage line and without its events table.
- **Coverage** (`tests/test_coverage.py`): reads, through `tests/support/source.py` and the listed adapters, the commands from the core's `case $1 in` block, the observe values from its `condition` format, the hook events each listed adapter's reader returns, for Claude Code the keys of `ours` in the jq filter, and the `@tamed_*` options that `tamed.tmux`, `share/tamed.conf` and `scripts/tamed` name, and fails for any item that no other test module names in a test function's name or a string constant, with no letter or digit next to it; an option counts without its `@`, so `test_should_..._when_tamed_quiet_is_set` names `@tamed_quiet`. A helper or variable name does not count. Give a new item a test whose name says it, or a string that holds it.
- **Properties of the hook filter**, with Hypothesis: idempotent, leaves other hooks alone, prints nothing when nothing changes, leaves no hook calling an old path, and, for generated install folders, calls the wrapper as the first shell word. One assertion per property; set `deadline=None` because each example runs jq.

## Test Checklist

Before completing test generation, verify:

- [ ] Each test has exactly ONE assertpy assertion and no bare `assert`
- [ ] Test names follow `test_should_<behaviour>_when_<condition>`
- [ ] The scenario runs once in a class-scoped fixture; tests only read a frozen snapshot
- [ ] Hooks are awaited with `server.wait_until` or a helper that does; a bare `sleep` only checks that nothing happened, lets new `@agent-watch` subscriptions take their first sample, or places an action at a fixed offset on a scenario's clock
- [ ] The server comes from the `server` fixture or is built the same way, and is killed afterwards
- [ ] The plugin is loaded through `tests/support/plugin.py`
- [ ] The fake agent is driven, not the `@agent_*` options
- [ ] Every new command, observe value, option and hook event is in the coverage list, every new command, option, format and pane option has its row in the README's tables, and every new hook event its row in the table of its adapter's document
- [ ] Tests pass in random order within the class
- [ ] Everything is typed (mypy strict), xenon grade A, black-formatted, without comments
- [ ] `./test.sh` passes (and `bin/test` on macOS when the scenario touches macOS-only parts)

## Common Mistakes to Avoid

1. **Multiple assertions** - one outcome per test
2. **Bare `assert`** - always `assert_that`
3. **Acting inside a test** - the fixture acts, the test reads
4. **Fixed sleeps** - poll with a deadline
5. **Setting `@agent_*` options by hand** - drive the fake agent instead
6. **A shell fake agent** - macOS reports it as `bash`, which the plugin reads as the agent gone
7. **Starting the agent with `exec` in a Ctrl-Z scenario** - no shell is left to come to the front
8. **Reading the screen through the same server** - attach a second server
9. **Loading the plugin from a hard-coded path** - go through `tests/support/plugin.py`
10. **Using pytest for final verification** - `./test.sh` is the gate

## References

See `references/scenario-test-examples.md` for complete examples written with the support modules: a scenario class with its snapshot, a Ctrl-Z scenario, the screen through the `screen` fixture, the stubs, the coverage test that reads the source, and a Hypothesis property.
