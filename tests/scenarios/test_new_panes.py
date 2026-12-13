import time
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.tmux import TmuxServer

CHECK_MARGIN = 1.0
FORGET_TIMEOUT = 10.0


@dataclass(frozen=True)
class Added:
    before: dict[str, str]
    after: dict[str, str]
    new_pane: dict[str, str]
    agent_window_suffix: str
    new_window_suffix: str


@dataclass(frozen=True)
class Respawned:
    before: dict[str, str]
    after: dict[str, str]
    suffix: str
    command: str


def waiting_marks(fake: FakeAgent) -> dict[str, str]:
    claude_code.start_session(fake)
    return fake.marks()


def let_delayed_checks_run() -> None:
    time.sleep(plugin.CHECK_DELAY + CHECK_MARGIN)


def added_outcome(fake: FakeAgent, before: dict[str, str], new_pane: str) -> Added:
    server = fake.server
    let_delayed_checks_run()
    return Added(
        before,
        fake.marks(),
        agent.marks_of(server, new_pane),
        server.expand(plugin.WINDOW_SUFFIX, fake.pane),
        server.expand(plugin.WINDOW_SUFFIX, new_pane),
    )


class NewPaneBehaviour:
    def test_should_have_the_waiting_mark_when_the_agent_is_still_running(self, added: Added) -> None:
        assert_that(added.before.get("@agent_waiting", "")).matches(EPOCH)

    def test_should_give_the_new_pane_no_marks_when_it_is_created(self, added: Added) -> None:
        assert_that(added.new_pane).is_empty()

    def test_should_keep_the_marks_of_the_waiting_pane_when_a_pane_is_created(self, added: Added) -> None:
        assert_that(added.after).is_equal_to(added.before)

    def test_should_keep_the_waiting_suffix_on_the_agent_window_when_a_pane_is_created(self, added: Added) -> None:
        assert_that(added.agent_window_suffix).is_equal_to(plugin.WAITING_SUFFIX)


class TestSplitNextToAWaitingPane(NewPaneBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def added(cls, server: TmuxServer) -> Added:
        fake = agent.start_in_window(server, WINDOW)
        before = waiting_marks(fake)
        new_pane = server.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", fake.pane)
        return added_outcome(fake, before, new_pane)


class TestNewWindowNextToAWaitingPane(NewPaneBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def added(cls, server: TmuxServer) -> Added:
        fake = agent.start_in_window(server, WINDOW)
        before = waiting_marks(fake)
        new_pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}")
        return added_outcome(fake, before, new_pane)

    def test_should_show_no_waiting_suffix_on_the_new_window_when_a_window_is_opened(self, added: Added) -> None:
        assert_that(added.new_window_suffix).is_empty()


class TestRespawnOfAWaitingPane:
    @pytest.fixture(scope="class")
    @classmethod
    def respawned(cls, server: TmuxServer) -> Respawned:
        fake = agent.start_in_window(server, WINDOW)
        before = waiting_marks(fake)
        server.tmux("respawn-pane", "-k", "-t", fake.pane)
        server.wait_until(lambda: not agent.is_shell(fake.command))
        server.wait_until(lambda: not fake.marks(), FORGET_TIMEOUT)
        return Respawned(before, fake.marks(), server.expand(plugin.WINDOW_SUFFIX, fake.pane), fake.command)

    def test_should_have_the_waiting_mark_when_the_agent_is_still_running(self, respawned: Respawned) -> None:
        assert_that(respawned.before.get("@agent_waiting", "")).matches(EPOCH)

    def test_should_run_the_agent_command_again_when_the_pane_is_respawned(self, respawned: Respawned) -> None:
        assert_that(agent.is_shell(respawned.command)).is_false()

    def test_should_leave_no_marks_when_the_pane_is_respawned(self, respawned: Respawned) -> None:
        assert_that(respawned.after).is_empty()

    def test_should_drop_the_waiting_suffix_from_the_window_name_when_the_pane_is_respawned(
        self, respawned: Respawned
    ) -> None:
        assert_that(respawned.suffix).is_empty()
