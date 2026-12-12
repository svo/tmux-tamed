import os
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.tmux import TmuxServer

FAKE_AGENT = Path(__file__).resolve().parent / "support" / "fake_agent.py"
SHELLS = ("", "sh", "bash", "dash")


def send(control: Path, command: str) -> None:
    with control.open("w") as stream:
        stream.write(f"{command}\n")


def start_fake_agent(server: TmuxServer, control: Path) -> str:
    os.mkfifo(control)
    pane = server.tmux(
        "new-window",
        "-d",
        "-P",
        "-F",
        "#{pane_id}",
        "-c",
        str(plugin.ROOT),
        f"exec python3 {FAKE_AGENT} --control {control}",
    )
    server.wait_until(lambda: server.display("#{pane_current_command}", pane) not in SHELLS)
    return pane


@dataclass(frozen=True)
class HookObservations:
    waiting: str
    label: str
    working: str
    waiting_after_prompt: str


@pytest.fixture(scope="class")
def loaded(server: TmuxServer) -> TmuxServer:
    server.wait_until(lambda: "@agent-watch" in server.tmux("show-hooks", "-t", "main"))
    return server


@pytest.fixture(scope="class")
def observations(server: TmuxServer) -> HookObservations:
    control = server.work / "control"
    pane = start_fake_agent(server, control)
    send(control, "hook SessionStart -- ready 'Claude Code'")
    server.wait_until(lambda: server.display("#{@agent_waiting}", pane) != "")
    waiting = server.display("#{@agent_waiting}", pane)
    label = server.display("#{@agent_label}", pane)
    send(control, "hook UserPromptSubmit -- working")
    server.wait_until(lambda: server.display("#{@agent_working}", pane) != "")
    working = server.display("#{@agent_working}", pane)
    return HookObservations(waiting, label, working, server.display("#{@agent_waiting}", pane))


class TestLoadedPlugin:
    def test_should_subscribe_the_session_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.tmux("show-hooks", "-t", "main")).contains("@agent-watch")

    def test_should_define_the_session_tree_format_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.display("#{@agent_session_tree_format}")).is_not_empty()

    def test_should_show_waiting_sessions_in_the_status_line_when_the_plugin_is_loaded(
        self, loaded: TmuxServer
    ) -> None:
        assert_that(loaded.display("#{status-right}")).contains("waiting:")

    def test_should_add_the_waiting_suffix_to_window_names_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.display("#{window-status-format}")).contains("@agent_window_suffix")

    def test_should_bind_the_next_command_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.tmux("list-keys", "-T", "prefix", "a")).contains("next")

    def test_should_bind_the_sessions_command_when_the_plugin_is_loaded(self, loaded: TmuxServer) -> None:
        assert_that(loaded.tmux("list-keys", "-T", "prefix", "S")).contains("sessions")


class TestFakeAgentHook:
    def test_should_mark_the_pane_waiting_when_the_session_starts(self, observations: HookObservations) -> None:
        assert_that(observations.waiting).matches(r"^\d+$")

    def test_should_label_the_pane_when_the_session_starts(self, observations: HookObservations) -> None:
        assert_that(observations.label).is_equal_to("Claude Code")

    def test_should_mark_the_pane_working_when_a_prompt_is_submitted(self, observations: HookObservations) -> None:
        assert_that(observations.working).is_not_empty()

    def test_should_stop_waiting_when_a_prompt_is_submitted(self, observations: HookObservations) -> None:
        assert_that(observations.waiting_after_prompt).is_empty()
