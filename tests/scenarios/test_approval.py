import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WAITING_WINDOW, WINDOW, AgentState, FakeAgent
from tests.support.claude_code import DEPTH, LABEL, MESSAGE, PATTERN, REQUEST
from tests.support.screen import GRACE, STATUS_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

HOOK_TIMEOUT = 10.0
APPROVAL_TIMEOUT = 3.0
DELIBERATION = 4.0
NOTIFICATION_DELAY = 6
SEMICOLON_PATTERN = f"{PATTERN};"
SEMICOLON_REQUEST = rf"^\d+ {re.escape(DEPTH)} {re.escape(SEMICOLON_PATTERN)}$"
DIALOG_COMMAND_PATTERN = "build.sh"
SPACE_ENDED_PATTERN = "busy "
SPACE_LED_PATTERN = " busy"


@dataclass(frozen=True)
class Resolved:
    in_time: bool
    working: str
    waiting: str
    asking: str
    watchers_gone: bool


@dataclass(frozen=True)
class Requested:
    asked: AgentState


@dataclass(frozen=True)
class Approval(Requested):
    resolved: Resolved


@dataclass(frozen=True)
class Deliberation(Approval):
    undecided: AgentState


@dataclass(frozen=True)
class Renotified(Approval):
    notified: AgentState
    bells: int


@dataclass(frozen=True)
class Unmatched(Requested):
    marked_working: bool
    shown: AgentState


@dataclass(frozen=True)
class Spaced(Unmatched):
    resolved: Resolved


@dataclass(frozen=True)
class Denial(Requested):
    shown: str
    bells: int
    status: str
    denied: AgentState
    resolved: Resolved
    status_after: str


def start_busy_agent(server: TmuxServer, adapter: Path | None = None) -> FakeAgent:
    fake = agent.start_in_window(server, WINDOW, adapter)
    claude_code.start_session(fake)
    claude_code.prompt(fake)
    fake.busy()
    return fake


def open_dialog(fake: FakeAgent, pattern: str = PATTERN) -> AgentState:
    fake.busy(False)
    fake.dialog()
    claude_code.ask_permission(fake, pattern=pattern)
    plugin.wait_for_watchers(fake.server, 1)
    return fake.state()


def open_notified_dialog(fake: FakeAgent) -> AgentState:
    fake.busy(False)
    fake.dialog()
    claude_code.notify_permission(fake)
    plugin.wait_for_watchers(fake.server, 1)
    return fake.state()


def handed_over(fake: FakeAgent, token: str) -> bool:
    state = fake.state()
    return state.token != token and state.watched_tokens == (state.token,)


def notify_again(fake: FakeAgent, asked: AgentState) -> AgentState:
    fake.server.set_clock(int(asked.waiting) + NOTIFICATION_DELAY)
    claude_code.notify_permission(fake)
    fake.server.wait_until(lambda: handed_over(fake, asked.token), HOOK_TIMEOUT)
    fake.server.set_clock(None)
    return fake.state()


def resolve(fake: FakeAgent, timeout: float) -> Resolved:
    in_time = fake.server.wait_until(lambda: fake.option("@agent_working") != "", timeout)
    watchers = plugin.wait_for_watchers(fake.server, 0)
    return Resolved(
        in_time=in_time,
        working=fake.option("@agent_working"),
        waiting=fake.option("@agent_waiting"),
        asking=fake.option("@agent_asking"),
        watchers_gone=watchers == 0,
    )


def watch_spaced_pattern(server: TmuxServer, pattern: str, without_space: str, with_space: str) -> Spaced:
    fake = start_busy_agent(server)
    asked = open_dialog(fake, pattern)
    fake.busy(text=without_space)
    server.wait_until(lambda: fake.shows(without_space), HOOK_TIMEOUT)
    marked_working = server.wait_until(lambda: fake.option("@agent_working") != "", DELIBERATION)
    shown = fake.state()
    fake.busy(text=with_space)
    return Spaced(asked=asked, marked_working=marked_working, shown=shown, resolved=resolve(fake, APPROVAL_TIMEOUT))


class AskedBehaviour:
    def test_should_mark_the_pane_waiting_when_permission_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.waiting).matches(EPOCH)

    def test_should_stop_working_when_permission_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.working).is_empty()

    def test_should_label_the_pane_when_permission_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.label).is_equal_to(LABEL)

    def test_should_record_the_request_when_permission_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.asking).matches(REQUEST)

    def test_should_start_one_watcher_when_permission_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.watchers).is_equal_to(1)

    def test_should_hand_the_request_token_to_the_watcher_when_permission_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.watched_tokens).is_equal_to((scenario.asked.token,))


class ApprovalBehaviour:
    def test_should_mark_the_pane_working_in_time_when_the_request_is_approved(self, scenario: Approval) -> None:
        assert_that(scenario.resolved.in_time).is_true()

    def test_should_record_the_working_time_when_the_request_is_approved(self, scenario: Approval) -> None:
        assert_that(scenario.resolved.working).matches(EPOCH)

    def test_should_stop_waiting_when_the_request_is_approved(self, scenario: Approval) -> None:
        assert_that(scenario.resolved.waiting).is_empty()

    def test_should_forget_the_request_when_the_request_is_approved(self, scenario: Approval) -> None:
        assert_that(scenario.resolved.asking).is_empty()

    def test_should_end_the_watcher_when_the_request_is_approved(self, scenario: Approval) -> None:
        assert_that(scenario.resolved.watchers_gone).is_true()


class TestQuickApproval(AskedBehaviour, ApprovalBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Approval:
        fake = start_busy_agent(server)
        asked = open_dialog(fake)
        fake.busy()
        return Approval(asked=asked, resolved=resolve(fake, APPROVAL_TIMEOUT))


@pytest.mark.loaded_through_link
class TestApprovalThroughALinkWithCharactersShAndTmuxReadSpecially(AskedBehaviour, ApprovalBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Approval:
        fake = start_busy_agent(server, plugin.through_link(server, plugin.ADAPTER))
        asked = open_dialog(fake)
        fake.busy()
        return Approval(asked=asked, resolved=resolve(fake, APPROVAL_TIMEOUT))


class TestSlowApproval(AskedBehaviour, ApprovalBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Deliberation:
        fake = start_busy_agent(server)
        asked = open_dialog(fake)
        server.wait_until(lambda: fake.option("@agent_asking") == "", DELIBERATION)
        undecided = fake.state()
        fake.busy()
        return Deliberation(asked=asked, undecided=undecided, resolved=resolve(fake, APPROVAL_TIMEOUT))

    def test_should_keep_the_pane_waiting_when_the_user_has_not_answered_yet(self, scenario: Deliberation) -> None:
        assert_that(scenario.undecided.waiting).is_equal_to(scenario.asked.waiting)

    def test_should_not_mark_the_pane_working_when_the_user_has_not_answered_yet(self, scenario: Deliberation) -> None:
        assert_that(scenario.undecided.working).is_empty()

    def test_should_keep_the_request_when_the_user_has_not_answered_yet(self, scenario: Deliberation) -> None:
        assert_that(scenario.undecided.asking).is_equal_to(scenario.asked.asking)

    def test_should_keep_the_watcher_when_the_user_has_not_answered_yet(self, scenario: Deliberation) -> None:
        assert_that(scenario.undecided.watchers).is_equal_to(1)


class TestApprovalWithTwoLinesUnderTheBusyLine(AskedBehaviour, ApprovalBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Approval:
        fake = start_busy_agent(server)
        asked = open_dialog(fake)
        fake.busy()
        fake.print(2)
        return Approval(asked=asked, resolved=resolve(fake, APPROVAL_TIMEOUT))


class TestApprovalAnnouncedOnlyByANotification(AskedBehaviour, ApprovalBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Approval:
        fake = start_busy_agent(server)
        asked = open_notified_dialog(fake)
        fake.busy()
        return Approval(asked=asked, resolved=resolve(fake, APPROVAL_TIMEOUT))


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestApprovalOfARequestThatANotificationAnnouncesAgain(AskedBehaviour, ApprovalBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer, screen: Screen) -> Renotified:
        fake = start_busy_agent(server)
        screen.show(fake.pane)
        asked = open_dialog(fake)
        notified = notify_again(fake, asked)
        bells = screen.settled_bells(1)
        fake.busy()
        return Renotified(asked=asked, resolved=resolve(fake, APPROVAL_TIMEOUT), notified=notified, bells=bells)

    def test_should_keep_the_waiting_time_when_a_notification_announces_the_request_again(
        self, scenario: Renotified
    ) -> None:
        assert_that(scenario.notified.waiting).is_equal_to(scenario.asked.waiting)

    def test_should_ring_no_second_bell_when_a_notification_announces_the_request_again(
        self, scenario: Renotified
    ) -> None:
        assert_that(scenario.bells).is_equal_to(1)

    def test_should_leave_one_watcher_on_the_request_when_a_notification_announces_it_again(
        self, scenario: Renotified
    ) -> None:
        assert_that(scenario.notified.watched_tokens).is_equal_to((scenario.notified.token,))


class TestRequestWhoseDialogCommandMatchesThePattern:
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Unmatched:
        fake = start_busy_agent(server)
        asked = open_dialog(fake, DIALOG_COMMAND_PATTERN)
        marked_working = server.wait_until(lambda: fake.option("@agent_working") != "", DELIBERATION)
        return Unmatched(asked=asked, marked_working=marked_working, shown=fake.state())

    def test_should_not_mark_the_pane_working_when_the_dialog_command_matches_the_pattern(
        self, scenario: Unmatched
    ) -> None:
        assert_that(scenario.marked_working).is_false()

    def test_should_keep_the_pane_waiting_when_the_dialog_command_matches_the_pattern(
        self, scenario: Unmatched
    ) -> None:
        assert_that(scenario.shown.waiting).is_equal_to(scenario.asked.waiting)

    def test_should_keep_the_watcher_when_the_dialog_command_matches_the_pattern(self, scenario: Unmatched) -> None:
        assert_that(scenario.shown.watchers).is_equal_to(1)


class TestRequestWithAPatternEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Unmatched:
        fake = start_busy_agent(server)
        asked = open_dialog(fake, SEMICOLON_PATTERN)
        fake.busy()
        marked_working = server.wait_until(lambda: fake.option("@agent_working") != "", DELIBERATION)
        return Unmatched(asked=asked, marked_working=marked_working, shown=fake.state())

    def test_should_record_the_pattern_with_its_trailing_semicolon_when_permission_is_asked(
        self, scenario: Unmatched
    ) -> None:
        assert_that(scenario.asked.asking).matches(SEMICOLON_REQUEST)

    def test_should_not_mark_the_pane_working_when_the_screen_shows_the_pattern_without_its_trailing_semicolon(
        self, scenario: Unmatched
    ) -> None:
        assert_that(scenario.marked_working).is_false()

    def test_should_keep_the_pane_waiting_when_the_screen_shows_the_pattern_without_its_trailing_semicolon(
        self, scenario: Unmatched
    ) -> None:
        assert_that(scenario.shown.waiting).is_equal_to(scenario.asked.waiting)

    def test_should_keep_the_watcher_when_the_screen_shows_the_pattern_without_its_trailing_semicolon(
        self, scenario: Unmatched
    ) -> None:
        assert_that(scenario.shown.watchers).is_equal_to(1)


class SpacedPatternBehaviour:
    def test_should_not_mark_the_pane_working_when_the_pane_shows_the_pattern_without_its_space(
        self, scenario: Spaced
    ) -> None:
        assert_that(scenario.marked_working).is_false()

    def test_should_keep_the_pane_waiting_when_the_pane_shows_the_pattern_without_its_space(
        self, scenario: Spaced
    ) -> None:
        assert_that(scenario.shown.waiting).is_equal_to(scenario.asked.waiting)

    def test_should_mark_the_pane_working_in_time_when_the_pane_shows_the_pattern_with_its_space(
        self, scenario: Spaced
    ) -> None:
        assert_that(scenario.resolved.in_time).is_true()


class TestRequestWithAPatternEndingInASpace(SpacedPatternBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Spaced:
        return watch_spaced_pattern(server, SPACE_ENDED_PATTERN, "busybody", "busy body")


class TestRequestWithAPatternStartingWithASpace(SpacedPatternBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Spaced:
        return watch_spaced_pattern(server, SPACE_LED_PATTERN, "notbusy", "not busy")


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestDeniedRequest(AskedBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer, screen: Screen) -> Denial:
        fake = start_busy_agent(server)
        screen.show(fake.pane)
        asked = open_dialog(fake)
        shown = screen.wait_for_text(MESSAGE)
        bells = screen.settled_bells(1)
        status = screen.wait_for_text(WAITING_WINDOW, STATUS_TIMEOUT)
        denied = fake.state()
        claude_code.prompt(fake)
        fake.busy()
        resolved = resolve(fake, HOOK_TIMEOUT)
        return Denial(
            asked=asked,
            shown=shown,
            bells=bells,
            status=status,
            denied=denied,
            resolved=resolved,
            status_after=screen.wait_for_text_gone(WAITING_WINDOW, STATUS_TIMEOUT),
        )

    def test_should_show_the_waiting_message_when_permission_is_asked(self, scenario: Denial) -> None:
        assert_that(scenario.shown).contains(MESSAGE)

    def test_should_ring_one_bell_when_permission_is_asked_behind_another_application(self, scenario: Denial) -> None:
        assert_that(scenario.bells).is_equal_to(1)

    def test_should_show_the_waiting_suffix_in_the_window_name_when_the_request_is_denied(
        self, scenario: Denial
    ) -> None:
        assert_that(scenario.status).contains(WAITING_WINDOW)

    def test_should_keep_the_pane_waiting_when_the_request_is_denied(self, scenario: Denial) -> None:
        assert_that(scenario.denied.waiting).is_equal_to(scenario.asked.waiting)

    def test_should_keep_the_request_when_the_request_is_denied(self, scenario: Denial) -> None:
        assert_that(scenario.denied.asking).is_equal_to(scenario.asked.asking)

    def test_should_keep_the_watcher_alive_when_the_request_is_denied(self, scenario: Denial) -> None:
        assert_that(scenario.denied.watchers).is_equal_to(1)

    def test_should_mark_the_pane_working_when_a_prompt_follows_a_denied_request(self, scenario: Denial) -> None:
        assert_that(scenario.resolved.working).matches(EPOCH)

    def test_should_stop_waiting_when_a_prompt_follows_a_denied_request(self, scenario: Denial) -> None:
        assert_that(scenario.resolved.waiting).is_empty()

    def test_should_forget_the_request_when_a_prompt_follows_a_denied_request(self, scenario: Denial) -> None:
        assert_that(scenario.resolved.asking).is_empty()

    def test_should_end_the_watcher_when_a_prompt_follows_a_denied_request(self, scenario: Denial) -> None:
        assert_that(scenario.resolved.watchers_gone).is_true()

    def test_should_drop_the_waiting_suffix_from_the_window_name_when_a_prompt_follows_a_denied_request(
        self, scenario: Denial
    ) -> None:
        assert_that(scenario.status_after).does_not_contain(WAITING_WINDOW)


class TestQuestion:
    @pytest.fixture(scope="class")
    @classmethod
    def scenario(cls, server: TmuxServer) -> Requested:
        fake = start_busy_agent(server)
        claude_code.ask_question(fake)
        plugin.wait_for_watchers(server, 1, GRACE)
        return Requested(asked=fake.state())

    def test_should_mark_the_pane_waiting_when_a_question_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.waiting).matches(EPOCH)

    def test_should_stop_working_when_a_question_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.working).is_empty()

    def test_should_label_the_pane_when_a_question_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.label).is_equal_to(LABEL)

    def test_should_record_no_request_when_a_question_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.asking).is_empty()

    def test_should_start_no_watcher_when_a_question_is_asked(self, scenario: Requested) -> None:
        assert_that(scenario.asked.watchers).is_equal_to(0)
