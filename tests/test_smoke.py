from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH
from tests.support.claude_code import LABEL
from tests.support.tmux import TmuxServer


@dataclass(frozen=True)
class HookObservations:
    waiting: str
    label: str
    working: str
    waiting_after_prompt: str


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
