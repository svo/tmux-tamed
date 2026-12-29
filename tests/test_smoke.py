import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, fake_agent, plugin, processes, tmux
from tests.support.agent import EPOCH, WAIT_TIMEOUT, FakeAgent
from tests.support.claude_code import LABEL
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

DETACHED_SESSION = "detached"
GIVEN_SESSION = "given-session"
GIVEN_SPLIT = "given-split"
GIVEN_SHELL = "given-shell"
USUAL_SESSION = "usual-session"
USUAL_SPLIT = "usual-split"
USUAL_SHELL = "usual-shell"
GIVEN_WORDS = "Mulling it over (tap to hush)"
USUAL_FOOTER = fake_agent.BUSY_FOOTER.strip()
HELD_CALLS = 3
HOLD_PAUSE = 0.5


@dataclass(frozen=True)
class HookObservations:
    waiting: str
    label: str
    working: str
    waiting_after_prompt: str


@dataclass(frozen=True)
class WrapperObservations:
    given: str
    usual: str
    given_session: str
    given_split: str
    given_shell: str
    usual_session: str
    usual_split: str
    usual_shell: str
    shows_given_words: bool
    erases_given_words: bool
    shows_usual_footer: bool
    erases_usual_footer: bool


@dataclass(frozen=True)
class ScreenObservations:
    pane: str
    session: str
    shown_pane: str
    shown_session: str


def hook_command(wrapper: Path) -> str:
    return f"--hook-command {wrapper}"


def command_line_of(fake: FakeAgent) -> str:
    return processes.command_of(fake.pid)


def appears(fake: FakeAgent, text: str) -> bool:
    return fake.server.wait_until(lambda: fake.shows(text), WAIT_TIMEOUT)


def disappears(fake: FakeAgent, text: str) -> bool:
    return fake.server.wait_until(lambda: not fake.shows(text), WAIT_TIMEOUT)


def shown_then_erased(fake: FakeAgent, footer: str, words: str = "") -> tuple[bool, bool]:
    fake.busy(text=words)
    shown = appears(fake, footer)
    fake.busy(False)
    return shown, disappears(fake, footer)


@dataclass(frozen=True)
class GateObservations:
    held: bool
    waiting: int
    running: int
    returned: int
    left_waiting: int


def held_call(gate: Path) -> subprocess.Popen[bytes]:
    environment = {**os.environ, tmux.PS_GATE_FILE_VARIABLE: str(gate)}
    stub = tmux.STUBS / "ps"
    return subprocess.Popen(
        [str(stub), "-o", "pid=", "-p", str(os.getpid())], env=environment, stdout=subprocess.DEVNULL
    )


def stopped(calls: list[subprocess.Popen[bytes]]) -> int:
    still_running = [call for call in calls if call.poll() is None]
    for call in still_running:
        call.kill()
        call.wait()
    return len(calls) - len(still_running)


@pytest.fixture(scope="class")
def loaded(server: TmuxServer) -> TmuxServer:
    server.wait_until(lambda: plugin.watch_hooks(server) > 0)
    return server


@pytest.fixture(scope="class")
def observations(server: TmuxServer) -> HookObservations:
    fake = agent.start_in_window(server)
    waiting = claude_code.start_session(fake)
    label = fake.option("@agent_label")
    working = claude_code.prompt(fake)
    return HookObservations(waiting, label, working, fake.option("@agent_waiting"))


@pytest.fixture(scope="class")
def wrappers(server: TmuxServer) -> WrapperObservations:
    given = plugin.installed(server.home, plugin.OLD_ADAPTER_COMMAND)
    first = server.display("#{pane_id}", tmux.SESSION)
    given_session = agent.start_in_session(server, GIVEN_SESSION, adapter=given)
    given_split = agent.start_in_split(server, first, GIVEN_SPLIT, adapter=given)
    given_shell = agent.start_in_shell(server, GIVEN_SHELL, adapter=given)
    usual_session = agent.start_in_session(server, USUAL_SESSION)
    usual_split = agent.start_in_split(server, first, USUAL_SPLIT)
    usual_shell = agent.start_in_shell(server, USUAL_SHELL)
    shows_given_words, erases_given_words = shown_then_erased(given_split, GIVEN_WORDS, GIVEN_WORDS)
    shows_usual_footer, erases_usual_footer = shown_then_erased(given_split, USUAL_FOOTER)
    return WrapperObservations(
        hook_command(given),
        hook_command(plugin.installed(server.home, plugin.ADAPTER_COMMAND)),
        command_line_of(given_session),
        command_line_of(given_split),
        command_line_of(given_shell),
        command_line_of(usual_session),
        command_line_of(usual_split),
        command_line_of(usual_shell),
        shows_given_words,
        erases_given_words,
        shows_usual_footer,
        erases_usual_footer,
    )


@pytest.fixture(scope="class")
def shown_after_a_detached_session(server: TmuxServer, screen: Screen) -> ScreenObservations:
    pane = server.display("#{pane_id}", tmux.SESSION)
    session = server.display("#{session_id}", tmux.SESSION)
    server.tmux("new-session", "-d", "-s", DETACHED_SESSION)
    return ScreenObservations(pane, session, screen.shown_pane, screen.shown_session)


@pytest.fixture(scope="class")
def through_the_gate(tmp_path_factory: pytest.TempPathFactory) -> GateObservations:
    gate = tmp_path_factory.mktemp("gate") / "ps_gate"
    gate.touch()
    calls = [held_call(gate) for _ in range(HELD_CALLS)]
    with tmux.gate_held(gate, WAIT_TIMEOUT) as held:
        tmux.wait_until(lambda: len(tmux.waiting_at(gate)) == HELD_CALLS, WAIT_TIMEOUT)
        time.sleep(HOLD_PAUSE)
        waiting = len(tmux.waiting_at(gate))
        running = sum(call.poll() is None for call in calls)
    tmux.wait_until(lambda: all(call.poll() is not None for call in calls), WAIT_TIMEOUT)
    return GateObservations(held, waiting, running, stopped(calls), len(tmux.waiting_at(gate)))


class TestLoadedPlugin:
    def test_should_subscribe_the_session_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.tmux("show-hooks", "-t", tmux.SESSION)).contains(plugin.WATCH_HOOK)

    def test_should_define_the_session_tree_format_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.display("#{@agent_session_tree_format}")).is_not_empty()

    def test_should_show_waiting_sessions_in_the_status_line_when_the_plugin_is_loaded(
        self, loaded: TmuxServer
    ) -> None:
        assert_that(loaded.display("#{status-right}")).contains("#{E:@agent_status_right}")

    def test_should_add_the_waiting_suffix_to_window_names_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.display("#{window-status-format}")).contains("@agent_window_suffix")

    def test_should_bind_the_next_command_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.tmux("list-keys", "-T", "prefix", "a")).contains("next")

    def test_should_bind_the_sessions_command_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.tmux("list-keys", "-T", "prefix", "S")).contains("sessions")


class TestFakeAgentHook:
    def test_should_mark_the_pane_waiting_when_the_session_starts(self, observations: HookObservations) -> None:
        assert_that(observations.waiting).matches(EPOCH)

    def test_should_label_the_pane_when_the_session_starts(self, observations: HookObservations) -> None:
        assert_that(observations.label).is_equal_to(LABEL)

    def test_should_mark_the_pane_working_when_a_prompt_is_submitted(self, observations: HookObservations) -> None:
        assert_that(observations.working).is_not_empty()

    def test_should_stop_waiting_when_a_prompt_is_submitted(self, observations: HookObservations) -> None:
        assert_that(observations.waiting_after_prompt).is_empty()


class TestFakeAgentThroughAGivenWrapper:
    def test_should_name_the_given_wrapper_as_the_hook_command_when_the_agent_starts_in_a_session(
        self, wrappers: WrapperObservations
    ) -> None:
        assert_that(wrappers.given_session).ends_with(wrappers.given)

    def test_should_name_the_given_wrapper_as_the_hook_command_when_the_agent_starts_in_a_split(
        self, wrappers: WrapperObservations
    ) -> None:
        assert_that(wrappers.given_split).ends_with(wrappers.given)

    def test_should_name_the_given_wrapper_as_the_hook_command_when_the_agent_starts_in_a_shell(
        self, wrappers: WrapperObservations
    ) -> None:
        assert_that(wrappers.given_shell).ends_with(wrappers.given)

    def test_should_name_the_installed_wrapper_as_the_hook_command_when_no_wrapper_is_given_for_a_session(
        self, wrappers: WrapperObservations
    ) -> None:
        assert_that(wrappers.usual_session).ends_with(wrappers.usual)

    def test_should_name_the_installed_wrapper_as_the_hook_command_when_no_wrapper_is_given_for_a_split(
        self, wrappers: WrapperObservations
    ) -> None:
        assert_that(wrappers.usual_split).ends_with(wrappers.usual)

    def test_should_name_the_installed_wrapper_as_the_hook_command_when_no_wrapper_is_given_for_a_shell(
        self, wrappers: WrapperObservations
    ) -> None:
        assert_that(wrappers.usual_shell).ends_with(wrappers.usual)

    def test_should_show_the_given_words_when_busy_is_given_words(self, wrappers: WrapperObservations) -> None:
        assert_that(wrappers.shows_given_words).is_true()

    def test_should_erase_the_given_words_when_busy_is_turned_off(self, wrappers: WrapperObservations) -> None:
        assert_that(wrappers.erases_given_words).is_true()

    def test_should_show_the_usual_footer_when_busy_is_given_no_words(self, wrappers: WrapperObservations) -> None:
        assert_that(wrappers.shows_usual_footer).is_true()

    def test_should_erase_the_usual_footer_when_busy_is_turned_off_again(self, wrappers: WrapperObservations) -> None:
        assert_that(wrappers.erases_usual_footer).is_true()


class TestScreenAfterADetachedSession:
    def test_should_name_the_pane_the_client_shows_when_a_detached_session_was_created_after_it(
        self, shown_after_a_detached_session: ScreenObservations
    ) -> None:
        assert_that(shown_after_a_detached_session.shown_pane).is_equal_to(shown_after_a_detached_session.pane)

    def test_should_name_the_session_the_client_shows_when_a_detached_session_was_created_after_it(
        self, shown_after_a_detached_session: ScreenObservations
    ) -> None:
        assert_that(shown_after_a_detached_session.shown_session).is_equal_to(shown_after_a_detached_session.session)


class TestStubCallsHeldAtTheirGate:
    def test_should_say_a_call_waits_when_the_gate_is_held(self, through_the_gate: GateObservations) -> None:
        assert_that(through_the_gate.held).is_true()

    def test_should_hold_every_call_when_several_calls_reach_the_gate(self, through_the_gate: GateObservations) -> None:
        assert_that(through_the_gate.waiting).is_equal_to(HELD_CALLS)

    def test_should_keep_every_call_from_returning_while_the_gate_is_held(
        self, through_the_gate: GateObservations
    ) -> None:
        assert_that(through_the_gate.running).is_equal_to(HELD_CALLS)

    def test_should_let_every_held_call_go_when_the_gate_is_released(self, through_the_gate: GateObservations) -> None:
        assert_that(through_the_gate.returned).is_equal_to(HELD_CALLS)

    def test_should_leave_no_call_waiting_when_the_gate_is_released(self, through_the_gate: GateObservations) -> None:
        assert_that(through_the_gate.left_waiting).is_equal_to(0)
