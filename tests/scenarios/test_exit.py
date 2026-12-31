import os
import signal
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.screen import REDRAW_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

TITLE = "Thinking"
SESSION_ID = "exit-scenario"
TITLED_WAITING = f" ({TITLE} waiting...)"
WAITING = "waiting"
DEAD = "1"
FORGET_TIMEOUT = 10.0
SUBSCRIBE_TIMEOUT = 10.0
AWAY = "away"
WAITING_AWAY = f"waiting: {AWAY}"
TREE_WAITING = f"{TITLE} waiting"
TREE_MODE = "tree-mode"
PREFIX = "C-b"
SCREEN_WINDOW = "screen"
WINDOW_TREE_KEY = "w"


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


class TestExitOfAnAgentWithABackgroundShell(ForgetBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def forgotten(cls, server: TmuxServer) -> Forgotten:
        fake = agent.start_in_shell(server, WINDOW)
        start_titled_session(fake)
        claude_code.prompt(fake)
        claude_code.end_turn_with(fake, claude_code.background_task(claude_code.SHELL))
        fake.wait_for_option("@agent_waiting")
        before = fake.marks()
        fake.exit()
        return forget_outcome(fake, before)

    def test_should_name_the_shell_when_the_agent_is_still_running(self, forgotten: Forgotten) -> None:
        assert_that(forgotten.before.get(agent.BACKGROUND, "")).is_equal_to("1 shell")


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
        server.wait_until(lambda: WAITING not in screen.status_line(), REDRAW_TIMEOUT)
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


@dataclass(frozen=True)
class Redrawn:
    before: str
    after: str


def away_session(server: TmuxServer) -> str:
    first = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", AWAY)
    server.wait_until(lambda: plugin.watch_hooks(server, AWAY) > 0, SUBSCRIBE_TIMEOUT)
    return first


def waiting_away(server: TmuxServer, beside: bool) -> FakeAgent:
    first = away_session(server)
    fake = (
        agent.start_in_split(server, first, WINDOW) if beside else agent.start_in_window(server, WINDOW, session=AWAY)
    )
    start_titled_session(fake)
    return fake


def redrawn_after(screen: Screen, act: Callable[[], object], shown: str = WAITING_AWAY) -> Redrawn:
    before = screen.wait_for_text(shown)
    screen.restart_status_timer()
    act()
    return Redrawn(before, screen.wait_for_text_gone(shown, REDRAW_TIMEOUT))


class SeenFromAnotherSession:
    def test_should_show_the_waiting_session_to_a_client_on_another_session_when_the_agent_waits(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.before).contains(WAITING_AWAY)


class TestKillSessionOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        waiting_away(server, beside=False)
        return redrawn_after(screen, lambda: server.tmux("kill-session", "-t", AWAY))

    def test_should_drop_the_session_at_once_from_the_status_line_of_a_client_on_another_session_when_the_session_is_killed(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).does_not_contain(WAITING_AWAY)


class TestKillPaneOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        fake = waiting_away(server, beside=True)
        return redrawn_after(screen, lambda: server.tmux("kill-pane", "-t", fake.pane))

    def test_should_drop_the_session_at_once_from_the_status_line_of_a_client_on_another_session_when_the_pane_is_killed(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).does_not_contain(WAITING_AWAY)


class TestExitOfAWaitingAgentClosingItsWindowSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        fake = waiting_away(server, beside=False)
        return redrawn_after(screen, fake.exit)

    def test_should_drop_the_session_at_once_from_the_status_line_of_a_client_on_another_session_when_the_window_closes(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).does_not_contain(WAITING_AWAY)


class TestExitOfAWaitingAgentBesideAnotherPaneSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        fake = waiting_away(server, beside=True)
        return redrawn_after(screen, fake.exit)

    def test_should_drop_the_session_at_once_from_the_status_line_of_a_client_on_another_session_when_the_agent_exits(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).does_not_contain(WAITING_AWAY)


@dataclass(frozen=True)
class OpenTree:
    redrawn: Redrawn
    mode: str


class TestKillPaneOfAWaitingAgentInAnOpenTree:
    @pytest.fixture(scope="class")
    @classmethod
    def tree(cls, server: TmuxServer, screen: Screen) -> OpenTree:
        fake = waiting_away(server, beside=True)
        server.tmux("rename-window", "-t", tmux.SESSION, SCREEN_WINDOW)
        screen.send(PREFIX, WINDOW_TREE_KEY)
        redrawn = redrawn_after(screen, lambda: server.tmux("kill-pane", "-t", fake.pane), TREE_WAITING)
        return OpenTree(redrawn, server.display("#{pane_mode}", tmux.SESSION))

    def test_should_show_the_waiting_agent_in_an_open_tree_when_the_agent_waits(self, tree: OpenTree) -> None:
        assert_that(tree.redrawn.before).contains(TREE_WAITING)

    def test_should_keep_the_tree_open_when_a_pane_of_another_session_is_killed(self, tree: OpenTree) -> None:
        assert_that(tree.mode).is_equal_to(TREE_MODE)

    def test_should_drop_the_waiting_agent_at_once_from_an_open_tree_when_its_pane_is_killed(
        self, tree: OpenTree
    ) -> None:
        assert_that(tree.redrawn.after).does_not_contain(TREE_WAITING)
