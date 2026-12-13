import os
import signal
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

TITLE = "Thinking"
SESSION_ID = "exit-scenario"
TITLED_WAITING = f" ({TITLE} waiting...)"
WAITING = "waiting"
DEAD = "1"
FORGET_TIMEOUT = 10.0
STATUS_CLEAR_TIMEOUT = 20.0


@dataclass(frozen=True)
class Forgotten:
    before: dict[str, str]
    after: dict[str, str]
    resume: str
    suffix: str
    dead: str


@dataclass(frozen=True)
class Killed:
    shown: str
    suffix_before: str
    status: str
    suffix: str
    waiting_panes: str


def start_titled_session(fake: FakeAgent) -> dict[str, str]:
    fake.session(SESSION_ID)
    claude_code.start_session(fake)
    fake.retitle(claude_code.titled(TITLE))
    fake.server.wait_until(lambda: fake.option("@agent_title") == TITLE)
    return fake.marks()


def forget_outcome(fake: FakeAgent, before: dict[str, str]) -> Forgotten:
    fake.server.wait_until(lambda: fake.option("@agent_waiting") == "", FORGET_TIMEOUT)
    return Forgotten(
        before,
        fake.marks(),
        fake.option("@agent_resume"),
        fake.server.expand(plugin.WINDOW_SUFFIX, fake.pane),
        fake.option("pane_dead"),
    )


def waiting_panes(server: TmuxServer) -> str:
    return server.tmux("list-panes", "-a", "-f", "#{@agent_waiting}", "-F", "#{pane_id}")


class ForgetBehaviour:
    def test_should_have_the_waiting_mark_when_the_agent_is_still_running(self, forgotten: Forgotten) -> None:
        assert_that(forgotten.before.get("@agent_waiting", "")).matches(EPOCH)

    def test_should_leave_no_marks_when_observe_sees_the_agent_gone(self, forgotten: Forgotten) -> None:
        assert_that(forgotten.after).is_empty()

    def test_should_keep_the_resume_id_when_the_agent_is_gone(self, forgotten: Forgotten) -> None:
        assert_that(forgotten.resume).is_equal_to(claude_code.resume_command(SESSION_ID))

    def test_should_drop_the_waiting_suffix_from_the_window_name_when_the_agent_is_gone(
        self, forgotten: Forgotten
    ) -> None:
        assert_that(forgotten.suffix).is_empty()


class TestExitOfAWaitingAgent(ForgetBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def forgotten(cls, server: TmuxServer) -> Forgotten:
        fake = agent.start_in_shell(server, WINDOW)
        before = start_titled_session(fake)
        fake.exit()
        return forget_outcome(fake, before)


class TestKillNineOfAWaitingAgent(ForgetBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def forgotten(cls, server: TmuxServer) -> Forgotten:
        fake = agent.start_in_shell(server, WINDOW)
        before = start_titled_session(fake)
        os.kill(fake.pid, signal.SIGKILL)
        server.wait_until(lambda: agent.is_shell(fake.command))
        plugin.run(server, "check")
        return forget_outcome(fake, before)


class TestExitOfAWaitingAgentInARemainingPane(ForgetBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def forgotten(cls, server: TmuxServer) -> Forgotten:
        fake = agent.start_in_window(server, WINDOW)
        server.tmux("set-option", "-p", "-t", fake.pane, "remain-on-exit", "on")
        before = start_titled_session(fake)
        fake.exit()
        server.wait_until(lambda: fake.option("pane_dead") == DEAD)
        return forget_outcome(fake, before)

    def test_should_keep_the_dead_pane_when_remain_on_exit_is_on(self, forgotten: Forgotten) -> None:
        assert_that(forgotten.dead).is_equal_to(DEAD)


class TestKillPaneOfAWaitingAgent:
    @pytest.fixture(scope="class")
    @classmethod
    def killed(cls, server: TmuxServer, screen: Screen) -> Killed:
        first = server.display("#{pane_id}", tmux.SESSION)
        fake = agent.start_in_split(server, first, WINDOW)
        start_titled_session(fake)
        shown = screen.wait_for_text(plugin.WAITING_SESSION)
        suffix_before = server.expand(plugin.WINDOW_SUFFIX, fake.pane)
        server.tmux("kill-pane", "-t", fake.pane)
        server.wait_until(lambda: WAITING not in screen.status_line(), STATUS_CLEAR_TIMEOUT)
        suffix = server.expand(plugin.WINDOW_SUFFIX, first)
        return Killed(shown, suffix_before, screen.status_line(), suffix, waiting_panes(server))

    def test_should_show_the_waiting_session_in_the_status_line_when_the_agent_is_still_running(
        self, killed: Killed
    ) -> None:
        assert_that(killed.shown).contains(plugin.WAITING_SESSION)

    def test_should_mark_the_window_waiting_when_the_agent_is_still_running(self, killed: Killed) -> None:
        assert_that(killed.suffix_before).is_equal_to(TITLED_WAITING)

    def test_should_drop_the_waiting_session_from_the_status_line_when_the_pane_is_killed(self, killed: Killed) -> None:
        assert_that(killed.status).does_not_contain(WAITING)

    def test_should_drop_the_waiting_suffix_from_the_window_name_when_the_pane_is_killed(self, killed: Killed) -> None:
        assert_that(killed.suffix).is_empty()

    def test_should_leave_no_waiting_pane_when_the_pane_is_killed(self, killed: Killed) -> None:
        assert_that(killed.waiting_panes).is_empty()
