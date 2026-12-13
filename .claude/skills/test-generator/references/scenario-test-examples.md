# Scenario Test Examples

Complete examples of the test shapes tamed uses, written against the helpers under `tests/support/` and the fixtures in `tests/conftest.py`.

## The Fixtures and Helpers in Use

```python
import os
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.tmux import TmuxServer

FAKE_AGENT = plugin.ROOT / "tests" / "support" / "fake_agent.py"
SHELLS = ("", "sh", "bash", "dash")


def send(control: Path, command: str) -> None:
    with control.open("w") as stream:
        stream.write(f"{command}\n")


def start_fake_agent(server: TmuxServer, control: Path) -> str:
    os.mkfifo(control)
    pane = server.tmux(
        "new-window", "-d", "-P", "-F", "#{pane_id}", "-c", str(plugin.ROOT), f"exec python3 {FAKE_AGENT} --control {control}"
    )
    server.wait_until(lambda: server.display("#{pane_current_command}", pane) not in SHELLS)
    return pane
```

**Observations:**
- `server` (from `tests/conftest.py`) is class-scoped: one started server with the plugin loaded per test class, killed afterwards
- The fifo is the fake agent's control channel; the pane runs only the agent, so `pane_current_command` is `Python` on macOS and `python3` on Linux
- Waiting until the command is no longer a shell is what makes the first hook land on a pane the plugin sees as an agent

## A Scenario Class

The fixture acts once and returns a frozen snapshot. Every test reads one field.

```python
@dataclass(frozen=True)
class Quiet:
    waiting_after_quiet: str
    working_after_quiet: str
    last_output_time: str


class TestQuiet:
    @pytest.fixture(scope="class")
    def quiet(self, server: TmuxServer) -> Quiet:
        control = server.work / "control"
        pane = start_fake_agent(server, control)
        send(control, "hook SessionStart -- ready 'Claude Code'")
        send(control, "hook UserPromptSubmit -- working")
        server.wait_until(lambda: server.display("#{@agent_working}", pane) != "")
        send(control, "print 1")
        server.wait_until(lambda: server.display("#{pane_last_output_time}", pane) != "")
        last_output_time = server.display("#{pane_last_output_time}", pane)
        server.wait_until(lambda: server.display("#{@agent_waiting}", pane) != "", timeout=30.0)
        return Quiet(
            waiting_after_quiet=server.display("#{@agent_waiting}", pane),
            working_after_quiet=server.display("#{@agent_working}", pane),
            last_output_time=last_output_time,
        )

    def test_should_mark_the_pane_waiting_when_a_working_pane_goes_quiet(self, quiet: Quiet) -> None:
        assert_that(quiet.waiting_after_quiet).is_not_empty()

    def test_should_stop_working_when_a_working_pane_goes_quiet(self, quiet: Quiet) -> None:
        assert_that(quiet.working_after_quiet).is_empty()

    def test_should_date_waiting_from_the_last_output_when_a_working_pane_goes_quiet(self, quiet: Quiet) -> None:
        assert_that(quiet.waiting_after_quiet).is_equal_to(quiet.last_output_time)
```

**Observations:**
- Three outcomes, three tests, one scenario run
- The snapshot is frozen: a test cannot change what another test reads, so random order within the class is safe
- The quiet period is set short through the quiet option when the plugin loads; until that option exists the wait is the full period, which is why the timeout is explicit

## A Ctrl-Z Scenario Starts the Agent from a Shell

```python
def start_fake_agent_from_shell(server: TmuxServer, control: Path) -> str:
    os.mkfifo(control)
    pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-c", str(plugin.ROOT))
    server.tmux("send-keys", "-t", pane, f"python3 {FAKE_AGENT} --control {control}", "Enter")
    server.wait_until(lambda: server.display("#{pane_current_command}", pane) not in SHELLS)
    return pane


def suspend(server: TmuxServer, pane: str) -> None:
    server.tmux("send-keys", "-t", pane, "C-z")
    server.wait_until(lambda: server.display("#{pane_current_command}", pane) in SHELLS)


def resume(server: TmuxServer, pane: str) -> None:
    server.tmux("send-keys", "-t", pane, "fg", "Enter")
    server.wait_until(lambda: server.display("#{pane_current_command}", pane) not in SHELLS)
```

**Observations:**
- With `exec` there is no shell to come to the front, so the plugin would see the agent as gone rather than stopped
- Waiting on `pane_current_command` is how the test knows the shell is in front, which is exactly what the plugin's condition format watches

## A Second Server for the Screen

What only shows on screen is read by attaching a client from another server to the scenario's server.

```python
class OuterServer:
    def __init__(self, inner: TmuxServer, bell_log: Path) -> None:
        self.server = TmuxServer(inner.work / "outer", inner.home)
        self.bell_log = bell_log
        self.server.start()
        attach = f"env -u TMUX TMUX_TMPDIR={inner.sockets} tmux -L {inner.name} attach -t main"
        self.server.tmux("set-option", "-g", "bell-action", "any")
        self.server.tmux("set-option", "-g", "monitor-bell", "on")
        self.server.tmux("set-hook", "-g", "alert-bell", f"run-shell 'echo bell >> {bell_log}'")
        self.server.tmux("respawn-pane", "-k", "-t", "main", attach)

    def screen(self) -> list[str]:
        return self.server.tmux("capture-pane", "-p", "-t", "main").splitlines()

    def status_line(self) -> str:
        return self.screen()[-1]

    def bells_rung(self) -> int:
        return len(self.bell_log.read_text().splitlines()) if self.bell_log.exists() else 0

    def kill(self) -> None:
        self.server.kill()
```

```python
def test_should_show_the_waiting_session_in_the_status_line_when_an_agent_waits(self, life_cycle: LifeCycle) -> None:
    assert_that(life_cycle.status_line).contains("waiting:")
```

**Observations:**
- The outer server reuses the inner server's fake home, so the plugin's links and the stubs are the same
- The outer client's size decides the inner server's size; `TmuxServer.start()` sets 200 by 50
- Bells reach the outer server's terminal, which is where `alert-bell` counts them
- Use `wait_until(lambda: "waiting:" in outer.status_line())` before taking the snapshot; the status line redraws after the option changes
- The fixture that builds an `OuterServer` must kill it, so it yields and kills in a `finally` or after the `yield`

## The Stubs

`tests/support/stubs/lsappinfo` and `tests/support/stubs/sysctl` are first on every server's `PATH`. They answer according to the environment the tmux server was started with.

```python
@pytest.fixture(scope="class")
def server_with_front_application(home: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[TmuxServer]:
    server = TmuxServer(tmp_path_factory.mktemp("work"), home)
    server.environment["FAKE_FRONT_PID"] = "1"
    server.environment["FAKE_WAKE_SEC"] = str(int(time.time()))
    server.start()
    plugin.load(server)
    yield server
    server.kill()
```

**Observations:**
- `FAKE_FRONT_PID=1` makes every client count as outside the frontmost application, so bells ring; the pid of an ancestor of the attached client makes that client count as looking at the pane; unset, `lsappinfo` prints nothing, which is what Linux sees
- `FAKE_WAKE_SEC` later than the pane's last output makes the pane quiet across a wake; unset, `sysctl` fails as it does on a machine without `kern.waketime`
- The variables must be in `server.environment` before `server.start()`: the server process inherits them and passes them to the hooks' `run-shell` jobs
- The `home` fixture from `tests/conftest.py` already has the plugin installed, so only the server is built here

## A Boundary Test That Reads the Source

The coverage list is read from the source, so a new command without a test fails the build instead of going unnoticed.

```python
import re

CASE_LABEL = re.compile(r"^([a-z]+(?: \| [a-z]+)*)\)$", re.MULTILINE)
COVERS = re.compile(r"covers\(\"([a-z]+)\"\)")


def commands_in(script: Path) -> set[str]:
    return {name for label in CASE_LABEL.findall(script.read_text()) for name in label.split(" | ")}


def commands_with_tests(tests: Path) -> set[str]:
    return {name for test_file in tests.rglob("test_*.py") for name in COVERS.findall(test_file.read_text())}


def test_should_have_a_test_for_every_command_when_the_script_defines_them() -> None:
    untested = commands_in(plugin.ROOT / plugin.CORE_FILES[0]) - commands_with_tests(plugin.ROOT / "tests")

    assert_that(untested).is_empty()
```

**Observations:**
- Whatever marks a test as covering an item (a decorator, a marker, a naming rule) must be greppable from the source of the tests
- The same pattern covers observe values (the words in the condition format), options (`@tamed_*` read in `tamed.tmux`) and hook events (the keys of `ours` in the jq filter)
- Paths come from `tests/support/plugin.py`, so the test survives the layout change

## A Property of the Hook Filter

```python
import json
import subprocess

from hypothesis import given, settings
from hypothesis import strategies as st

HOOK_FILTER = plugin.ROOT / plugin.ADAPTER_FILES[1]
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
