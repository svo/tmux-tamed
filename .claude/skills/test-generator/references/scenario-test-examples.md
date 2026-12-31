# Scenario Test Examples

Complete examples of the test shapes tamed uses, written with the modules under `tests/support/` and the fixtures in `tests/conftest.py`.

## The Fixtures and Helpers in Use

```python
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.claude_code import LABEL, MESSAGE
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer
```

**Observations:**
- `server` and `screen` (from `tests/conftest.py`) are class-scoped: one started server with the plugin loaded per test class, and a client attached to it from a second server, both killed afterwards
- `agent.start_in_window(server)` makes the fifo, runs `fake_agent.py` in a new window with `exec` and returns a `FakeAgent` once `pane_current_command` is no longer a shell (`Python` on macOS, `python3` on Linux); that is what makes the first hook land on a pane the plugin sees as an agent
- `claude_code` fires the Claude Code events through the wrapper and waits for the mark each one sets; it is the one support module that knows Claude Code, and it holds the adapter's description, which `tests/support/adapters.py` lists

## A Scenario Class

The fixture acts once and returns a frozen snapshot. Every test reads one field.

```python
QUIET_TIMEOUT = 25.0


@dataclass(frozen=True)
class Quiet:
    last_output: str
    waiting: str
    working: str


class TestQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer) -> Quiet:
        fake = agent.start_in_window(server)
        claude_code.prompt(fake)
        last_output = fake.print_and_wait()
        server.wait_until(lambda: fake.option("@agent_working") == "", QUIET_TIMEOUT)
        return Quiet(last_output, fake.option("@agent_waiting"), fake.option("@agent_working"))

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.waiting).is_equal_to(quiet.last_output)

    def test_should_stop_working_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.working).is_empty()
```

**Observations:**
- Two outcomes, two tests, one scenario run
- The snapshot is frozen: a test cannot change what another test reads, so random order within the class is safe
- `print_and_wait()` returns `pane_last_output_time` once the printed line is on screen
- Without `@tamed_quiet` the wait is the full 15-second period plus `observe`'s two-second second look, which is why the timeout is explicit; a class marked `@pytest.mark.server_settings("set -g @tamed_quiet 3")` takes seconds instead, and only the class that pins the default should wait the full period

## A Ctrl-Z Scenario Starts the Agent from a Shell

```python
@dataclass(frozen=True)
class Suspension:
    parked: str
    restored: str


class TestSuspendedWhileWaiting:
    @pytest.fixture(scope="class")
    @classmethod
    def suspension(cls, server: TmuxServer) -> Suspension:
        fake = agent.start_in_shell(server)
        claude_code.stop(fake)
        fake.suspend()
        parked = fake.wait_for_option("@agent_suspended")
        fake.foreground()
        server.wait_until(lambda: fake.option("@agent_suspended") == "")
        return Suspension(parked, fake.option("@agent_waiting"))

    def test_should_park_the_marks_when_the_agent_is_suspended(self, suspension: Suspension) -> None:
        assert_that(suspension.parked).contains(" waiting ")
```

**Observations:**
- `agent.start_in_shell` opens a window, waits for the shell's prompt and types the fake agent into it; with `exec` there is no shell to come to the front, so the plugin would see the agent as gone rather than stopped
- `suspend()` sends `C-z` and `foreground()` types `fg`; wait for `@agent_suspended` to appear and to clear, which are the plugin's reactions to `gone` and `resumed`
- `suspend_until_parked()` does the first half and also waits until no approval watcher is left, then returns the pane's `AgentState`

## A Second Server for the Screen

What only shows on screen is read through the `screen` fixture, a client attached to the scenario's server from a second server.

```python
@dataclass(frozen=True)
class Stopped:
    shown: str
    bells: int


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestStopBehindAnotherApplication:
    @pytest.fixture(scope="class")
    @classmethod
    def stopped(cls, server: TmuxServer, screen: Screen) -> Stopped:
        fake = agent.start_in_window(server)
        screen.show(fake.pane)
        claude_code.prompt(fake)
        claude_code.stop(fake)
        return Stopped(screen.wait_for_text(MESSAGE), screen.settled_bells(1))

    def test_should_ring_one_bell_when_the_agent_stops_behind_another_application(self, stopped: Stopped) -> None:
        assert_that(stopped.bells).is_equal_to(1)
```

**Observations:**
- `MESSAGE` in `tests/support/claude_code.py` is the announcement for the default window, `Claude Code waiting: main › agent`
- `Screen.attach`, behind the `screen` fixture, starts the outer server in the inner server's work folder with the same fake home, so the sockets, the plugin's links and the stubs are the same; its only pane runs `env -u TMUX -u TMUX_PANE tmux -u -L <inner name> attach-session -t main`
- The outer client's size decides the inner server's size; `TmuxServer.start()` sets 200 by 50
- Bells reach the outer server's terminal, where `monitor-bell on`, `bell-action any` and an `alert-bell` hook append them to a file that `bells()` counts; `settled_bells(1)` waits for one and then `GRACE` seconds for a second
- `wait_for_text` polls `capture-pane` with a deadline until two captures in a row are the same, so that it never returns a screen that tmux is still drawing, and returns the last one; the status line redraws after the option changes
- The `screen` fixture kills the outer server after the class

## The Stubs

`tests/support/stubs/lsappinfo` and `tests/support/stubs/sysctl` are first on every server's `PATH`. They read the files `FAKE_FRONT_PID_FILE` and `FAKE_WAKE_FILE` name, and otherwise the environment the tmux server was started with. `tests/support/stubs/date` is first on it too: `date +%s` answers the seconds in the file `FAKE_CLOCK_FILE` names, which `server.set_clock(seconds)` writes, and every other call, or a missing or empty file, goes to the system's `date`.

```python
class TestStopOnScreen:
    @pytest.fixture(scope="class")
    @classmethod
    def stopped(cls, server: TmuxServer, screen: Screen) -> Stopped:
        server.set_front_pid(screen.terminal_pid)
        fake = agent.start_in_window(server)
        screen.show(fake.pane)
        claude_code.prompt(fake)
        claude_code.stop(fake)
        return Stopped(screen.wait_for_text(MESSAGE), screen.settled_bells(0))

    def test_should_ring_no_bell_when_the_agent_stops_on_screen_in_the_frontmost_application(
        self, stopped: Stopped
    ) -> None:
        assert_that(stopped.bells).is_equal_to(0)
```

**Observations:**
- `@pytest.mark.server_environment(FAKE_FRONT_PID="1")` on a class starts its `server` with that variable; `FAKE_FRONT_PID=1` makes every client count as outside the frontmost application, so bells ring; unset, `lsappinfo` prints nothing, which is what Linux sees
- `server.set_front_pid(pid)` and `server.set_wake_time(seconds)` write the files the stubs read before the variables, so a fixture changes the answer while the server runs; `None` writes an empty file, which counts as unset
- `screen.terminal_pid` is an ancestor of the attached client, so it makes that client count as looking at the pane
- A wake time later than the pane's last output makes the pane quiet across a wake; unset, `sysctl` fails as it does on a machine without `kern.waketime`
- `server.set_clock(seconds)` stops the core's clock at `seconds`, so that agents started one after another all start waiting in that second, as `TestNavigationWithAgentsWaitingFromTheSameSecond` in `tests/scenarios/test_navigation.py` does; `None` gives the clock back to the system
- The `home` fixture already has the plugin installed and the `server` fixture loads it, so no scenario builds its own server

## The Coverage Test That Reads the Source

The coverage list is read from the source, so a new command without a test fails the build instead of going unnoticed.

```python
def mention_of(item: str) -> re.Pattern[str]:
    name = re.escape(item.removeprefix(OPTION_SIGIL))
    return re.compile(rf"(?<![{ALPHANUMERIC}]){name}(?![{ALPHANUMERIC}])")


def mentions(path: Path, item: str) -> bool:
    mention = mention_of(item)
    return any(mention.search(text) for text in texts_of(path))


@pytest.mark.parametrize(("kind", "item"), ITEMS)
def test_should_have_a_test_when_the_source_defines_an_item(kind: str, item: str) -> None:
    assert_that(modules_mentioning(item)).described_as(f"test modules mentioning the {kind} {item!r}").is_not_empty()
```

**Observations:**
- `tests/test_coverage.py` reads the items from the source through `tests/support/source.py` and the listed adapters: the commands from the labels of the core's `case $1 in` block, the observe values from the literal words of its `condition` format, the hook events from each listed adapter's reader, for Claude Code the keys of `ours` in the jq filter, and the `@tamed_*` options that `tamed.tmux`, `share/tamed.conf` and `scripts/tamed` name
- An item counts as tested when another test module has it, with no letter or digit next to it, in a test function's name or a string constant; helper and variable names do not count, so `kill_and_check` does not cover `check`
- An option counts without its `@`, so the test name `test_should_keep_the_quiet_period_when_tamed_quiet_is_a_positive_whole_number` covers `@tamed_quiet`
- Paths come from `tests/support/plugin.py`, through `tests/support/source.py` and each adapter's support module, so the test survives a layout change

## A Property of the Hook Filter

```python
import json
import subprocess

from hypothesis import given, settings
from hypothesis import strategies as st

HOOK_FILTER = plugin.HOOK_FILTER
SCRIPT = "/opt/tamed/scripts/tamed"
HOOK = "/opt/tamed/scripts/tamed-claude"

hook_entries = st.fixed_dictionaries(
    {"hooks": st.lists(st.fixed_dictionaries({"type": st.just("command"), "command": st.text(min_size=1)}), min_size=1)}
)
settings_documents = st.fixed_dictionaries(
    {"hooks": st.dictionaries(st.sampled_from(["Stop", "PreToolUse", "Other"]), st.lists(hook_entries))}
)


def merged(document: dict[str, object]) -> dict[str, object]:
    completed = subprocess.run(
        ["jq", "--null-input", "--arg", "script", SCRIPT, "--arg", "hook", HOOK, "--from-file", str(HOOK_FILTER)],
        input=json.dumps(document),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(completed.stdout) if completed.stdout else document


class TestHookFilterProperties:
    @settings(deadline=None)
    @given(document=settings_documents)
    def test_should_return_the_same_settings_when_the_filter_runs_twice(self, document: dict[str, object]) -> None:
        once = merged(document)

        assert_that(merged(once)).is_equal_to(once)
```

The filter reads the settings with `first(inputs)`, so it must run with `--null-input` and the document on stdin, as the install command does. Without `--null-input` the document becomes `.`, `$settings` is empty, and every setting other than `hooks` is lost from the output.

**Observations:**
- Empty output means "nothing to change", so `merged()` returns its input in that case; the property then reads naturally
- `deadline=None` because every example runs jq
- Still one assertion

## Splitting a Multi-Assertion Test

**Before (violates the rule):**
```python
def test_next(self, navigation: Navigation) -> None:
    assert_that(navigation.first_target).is_equal_to(navigation.longest_waiting_pane)
    assert_that(navigation.second_target).is_not_equal_to(navigation.current_pane)
    assert_that(navigation.last_target).is_equal_to(navigation.first_target)
```

**After (one assertion each):**
```python
def test_should_take_the_longest_waiting_pane_when_next_is_pressed(self, navigation: Navigation) -> None:
    assert_that(navigation.first_target).is_equal_to(navigation.longest_waiting_pane)

def test_should_skip_the_current_pane_when_next_is_pressed(self, navigation: Navigation) -> None:
    assert_that(navigation.second_target).is_not_equal_to(navigation.current_pane)

def test_should_wrap_around_when_next_is_pressed_past_the_last_pane(self, navigation: Navigation) -> None:
    assert_that(navigation.last_target).is_equal_to(navigation.first_target)
```

The scenario still runs once; only the readings are split.
