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
| `tests/support/tmux.py` | `TmuxServer(work, home)`: a private server with a random `-L` name under its own `TMUX_TMPDIR`, `TMUX` and `TMUX_PANE` removed, `HOME` pointed at the fake home, and `PATH` starting with `tests/support/stubs` and `<home>/.local/bin`. Methods: `start()`, `tmux(*arguments)`, `display(fmt, target)`, `source(path)`, `wait_until(predicate, timeout, interval)`, `kill()` |
| `tests/support/plugin.py` | The only place that knows where the plugin's files are: `install(home)` links the commands into `<home>/.local/bin`, `load(server)` sources the conf. `ROOT`, `CORE_FILES`, `ADAPTER_FILES` for boundary and contract tests |
| `tests/conftest.py` | Class-scoped `home` and `server` fixtures: a fake home with the plugin installed, and a started server with the plugin loaded, killed after the class |
| `tests/support/fake_agent.py` | The fake agent, a Python 3 program run in a pane with `--control <fifo>`; it reads one command per line |
| `tests/support/stubs/` | `lsappinfo` and `sysctl`, first on the server's `PATH`, driven by `FAKE_FRONT_PID` and `FAKE_WAKE_SEC` |

The fake agent's commands: `print [n]` prints `n` lines; `title <words>` sets the pane title with OSC 2 (the first word is the symbol); `symbol <s>` changes only the symbol; `busy` and `busy off` show and erase the footer line `Working... (esc to interrupt)`; `dialog` prints a permission dialog; `hook <event> [agent_id] -- <wrapper arguments>` runs the hook command with the JSON Claude Code would send (`session_id`, `hook_event_name`, `agent_id`); `exit [code]` ends it. It stops on SIGTSTP and continues on SIGCONT like any process, so a Ctrl-Z scenario starts it from a shell in the pane with `send-keys`, not with `exec`, so that the shell comes to the front when it stops.

## The Shape of a Scenario

Scenarios are slow: each starts a tmux server, loads the plugin, runs the fake agent and waits for hooks. So:

1. **One private server per scenario class**, from the `server` fixture. Never the user's own server.
2. **A class-scoped fixture acts once** and returns a frozen snapshot of what it observed. Class-scoped fixtures cannot use function-scoped ones such as `tmp_path`; use `server.work` or `tmp_path_factory`.
3. **Tests only read the snapshot.** With `--random-order --random-order-bucket=class`, tests within a class run in any order, so no test may change state or depend on another test.
4. **Drive the fake agent, never the options.** A test that runs `set-option @agent_waiting` itself proves nothing about the plugin.

```python
@dataclass(frozen=True)
class HookObservations:
    waiting: str
    label: str
    working: str


class TestFakeAgentHook:
    @pytest.fixture(scope="class")
    def observations(self, server: TmuxServer) -> HookObservations:
        control = server.work / "control"
        pane = start_fake_agent(server, control)
        send(control, "hook SessionStart -- ready 'Claude Code'")
        server.wait_until(lambda: server.display("#{@agent_waiting}", pane) != "")
        waiting = server.display("#{@agent_waiting}", pane)
        label = server.display("#{@agent_label}", pane)
        send(control, "hook UserPromptSubmit -- working")
        server.wait_until(lambda: server.display("#{@agent_working}", pane) != "")
        return HookObservations(waiting, label, server.display("#{@agent_working}", pane))

    def test_should_mark_the_pane_waiting_when_the_session_starts(self, observations: HookObservations) -> None:
        assert_that(observations.waiting).matches(r"^\d+$")
```

`start_fake_agent()` makes a fifo, opens a window running `python3 tests/support/fake_agent.py --control <fifo>` and waits until `pane_current_command` is no longer a shell; `send()` writes one command line to the fifo. They live in `tests/test_smoke.py` today; move them to `tests/support/` when a second module needs them.

## Waiting for Hooks

Hooks and `observe` run asynchronously (`run-shell -b`, delayed checks, the approval watcher's polls). A test that sleeps a fixed time is either slow or flaky. Poll a condition with a deadline instead, with `server.wait_until(predicate, timeout, interval)`. Wait for the state you expect, record it in the snapshot, then move on. When the expected outcome is that nothing changes (no bell, marks untouched after a symbol animation), wait for the thing that would have changed it to finish, then read. Record the boolean `wait_until` returns when "it happened in time" is itself the outcome.

## The Stubs

- `lsappinfo` answers only when `FAKE_FRONT_PID` is set: `front` prints an application serial number and `info` prints `pid = $FAKE_FRONT_PID`. Unset, it prints nothing, which is also what Linux sees: a client that shows the pane counts as looking at it, so no bell. Set it to `1` to make every client count as outside the frontmost application, so bells ring; set it to a client's ancestor pid to make that client count as looking.
- `sysctl -n kern.waketime` prints `{ sec = $FAKE_WAKE_SEC, usec = 0 } ...` when `FAKE_WAKE_SEC` is set and fails otherwise, which is what a machine without `kern.waketime` does.
- The stubs read the environment the tmux server was started with. The `server` fixture starts without these variables, so a scenario that needs them builds its own `TmuxServer(work, home)`, sets them in `server.environment` before `server.start()`, and loads the plugin with `plugin.load(server)`.
- Keep the quiet period short through the quiet option so that `quiet` and `sleep` scenarios take seconds.

## Reading Outcomes

- **Options and formats**: `server.display("#{@agent_waiting}", pane)`; a global format through `#{E:@agent_window_suffix}`; the keys with `server.tmux("list-keys", "-T", "prefix", "a")`; the hooks with `show-hooks`.
- **Screen only** (status line, window names, menus, messages, bells): start a second `TmuxServer` whose first pane runs `env -u TMUX TMUX_TMPDIR=<inner sockets> tmux -L <inner name> attach`, then `capture-pane -p` that pane. Log bells on the second server with `bell-action any`, `monitor-bell on` and an `alert-bell` hook that appends to a file.
- **Exit statuses and output** of the core command and of the hook filter: `subprocess.run` with `capture_output=True`.

## Other Test Kinds

- **Contract tests**: the exact bytes of the title protocol (`\033[22;2t\033]2;tamed waiting <label>\033\\\033[23;2t`, and the same with the old `tmux-agent-status` prefix), the hook input fields and event names tamed relies on (checked against saved samples with home paths, folder names and session IDs replaced), and the options and formats other tools read.
- **Boundary tests** (`tests/test_boundaries.py`): the core names no agent, no tracked file has comments, every shell file is POSIX sh and executable, no machine paths; add the README check and the coverage list there: a test reads every command, observe value, option and hook event from the source and fails when one has no test.
- **Properties of the hook filter**, with Hypothesis: idempotent, leaves other hooks alone, prints nothing when nothing changes, leaves no hook calling an old path. One assertion per property; set `deadline=None` because each example runs jq.

## Test Checklist

Before completing test generation, verify:

- [ ] Each test has exactly ONE assertpy assertion and no bare `assert`
- [ ] Test names follow `test_should_<behaviour>_when_<condition>`
- [ ] The scenario runs once in a class-scoped fixture; tests only read a frozen snapshot
- [ ] Hooks are awaited with `server.wait_until`, never a bare `sleep`
- [ ] The server comes from the `server` fixture or is built the same way, and is killed afterwards
- [ ] The plugin is loaded through `tests/support/plugin.py`
- [ ] The fake agent is driven, not the `@agent_*` options
- [ ] Every new command, observe value, option and hook event is in the coverage list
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

See the `references/` directory for complete examples: a scenario class with its snapshot, a second server for screen checks, the stubs, a boundary test that reads the source, and a Hypothesis property.
