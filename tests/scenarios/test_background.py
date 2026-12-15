from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WINDOW, AgentState, FakeAgent
from tests.support.claude_code import LABEL, MESSAGE, background_task
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

SUBAGENT, WORKFLOW = claude_code.REPORTING_TYPES
SHELL = "shell"
MONITOR = "monitor"
FINISHED = "completed"
SUBAGENT_ID = "a0000000000000001"
OTHER_SUBAGENT_ID = "a0000000000000002"


@dataclass(frozen=True)
class TurnEnd:
    prompted: str
    working: str
    waiting: str


@dataclass(frozen=True)
class TurnEnds:
    nothing: TurnEnd
    subagent: TurnEnd
    workflow: TurnEnd
    subagent_beside_shell: TurnEnd
    lone_shell: TurnEnd
    lone_monitor: TurnEnd
    finished_subagent: TurnEnd


@dataclass(frozen=True)
class Reported:
    handed_off_working: str
    handed_off_bells: int
    handed_off_screen: str
    reported_waiting: str
    reported_screen: str
    reported_bells: int


@dataclass(frozen=True)
class Interrupted:
    asked: AgentState
    after_question: AgentState
    requested: AgentState
    after_request: AgentState
    after_main_batch: str


@dataclass(frozen=True)
class SubagentRequests:
    approved: str
    asked_again: str
    other_waiting: str
    other_request: str
    during_other: AgentState
    other_approved: str
    after_new_prompt: str


@dataclass(frozen=True)
class AskedAgain:
    first_bells: int
    again_bells: int
    question_waiting: str
    during_question_bells: int
    during_question: AgentState


@dataclass(frozen=True)
class MainWhileSubagentAsks:
    asked: AgentState
    after_answer: AgentState
    after_turn: AgentState
    after_subagent_batch: str


def prompted_agent(server: TmuxServer, name: str) -> tuple[FakeAgent, str]:
    fake = agent.start_in_window(server, name)
    claude_code.start_session(fake)
    return fake, claude_code.prompt(fake)


def end_turn_with(server: TmuxServer, name: str, *tasks: str) -> TurnEnd:
    fake, prompted = prompted_agent(server, name)
    fake.tasks(*tasks)
    claude_code.end_turn(fake)
    fake.print_and_wait()
    return TurnEnd(prompted, fake.option("@agent_working"), fake.option("@agent_waiting"))


def handed_off_agent(server: TmuxServer, name: str) -> FakeAgent:
    fake, _ = prompted_agent(server, name)
    fake.tasks(background_task(SUBAGENT))
    claude_code.end_turn(fake)
    fake.print_and_wait()
    return fake


def subagent_batch_during(fake: FakeAgent) -> AgentState:
    claude_code.tool_batch(fake, SUBAGENT_ID)
    fake.print_and_wait()
    return fake.state()


class TestTurnsEndingWithBackgroundWork:
    @pytest.fixture(scope="class")
    @classmethod
    def ends(cls, server: TmuxServer) -> TurnEnds:
        return TurnEnds(
            nothing=end_turn_with(server, "nothing"),
            subagent=end_turn_with(server, "subagent", background_task(SUBAGENT)),
            workflow=end_turn_with(server, "workflow", background_task(WORKFLOW)),
            subagent_beside_shell=end_turn_with(
                server, "subagent-beside-shell", background_task(SHELL), background_task(SUBAGENT)
            ),
            lone_shell=end_turn_with(server, "shell", background_task(SHELL)),
            lone_monitor=end_turn_with(server, "monitor", background_task(MONITOR)),
            finished_subagent=end_turn_with(server, "finished-subagent", background_task(SUBAGENT, FINISHED)),
        )

    def test_should_mark_the_pane_waiting_when_the_turn_ends_with_no_background_work(self, ends: TurnEnds) -> None:
        assert_that(ends.nothing.waiting).matches(EPOCH)

    def test_should_keep_the_pane_working_since_the_prompt_when_the_turn_ends_with_a_background_subagent_running(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.subagent.working).is_equal_to(ends.subagent.prompted)

    def test_should_leave_the_pane_unmarked_waiting_when_the_turn_ends_with_a_background_subagent_running(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.subagent.waiting).is_empty()

    def test_should_keep_the_pane_working_since_the_prompt_when_the_turn_ends_with_a_background_workflow_running(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.workflow.working).is_equal_to(ends.workflow.prompted)

    def test_should_keep_the_pane_working_since_the_prompt_when_the_turn_ends_with_a_subagent_beside_a_shell_running(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.subagent_beside_shell.working).is_equal_to(ends.subagent_beside_shell.prompted)

    def test_should_mark_the_pane_waiting_when_the_turn_ends_with_only_a_background_shell_running(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.lone_shell.waiting).matches(EPOCH)

    def test_should_stop_working_when_the_turn_ends_with_only_a_background_shell_running(self, ends: TurnEnds) -> None:
        assert_that(ends.lone_shell.working).is_empty()

    def test_should_mark_the_pane_waiting_when_the_turn_ends_with_only_a_background_monitor_running(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.lone_monitor.waiting).matches(EPOCH)

    def test_should_mark_the_pane_waiting_when_the_turn_ends_with_a_finished_background_subagent(
        self, ends: TurnEnds
    ) -> None:
        assert_that(ends.finished_subagent.waiting).matches(EPOCH)


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestBackgroundSubagentReported:
    @pytest.fixture(scope="class")
    @classmethod
    def reported(cls, server: TmuxServer, screen: Screen) -> Reported:
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        claude_code.start_session(fake)
        claude_code.prompt(fake)
        fake.tasks(background_task(SUBAGENT))
        claude_code.end_turn(fake)
        fake.print_and_wait()
        handed_off_bells = screen.settled_bells(0)
        handed_off_screen = screen.capture()
        handed_off_working = fake.option("@agent_working")
        fake.tasks()
        claude_code.prompt(fake)
        reported_waiting = claude_code.stop(fake)
        reported_screen = screen.wait_for_text(MESSAGE)
        return Reported(
            handed_off_working,
            handed_off_bells,
            handed_off_screen,
            reported_waiting,
            reported_screen,
            screen.settled_bells(handed_off_bells + 1) - handed_off_bells,
        )

    def test_should_keep_the_pane_working_when_the_turn_ends_with_a_background_subagent_running(
        self, reported: Reported
    ) -> None:
        assert_that(reported.handed_off_working).matches(EPOCH)

    def test_should_ring_no_bell_when_the_turn_ends_with_a_background_subagent_running(
        self, reported: Reported
    ) -> None:
        assert_that(reported.handed_off_bells).is_equal_to(0)

    def test_should_show_no_message_when_the_turn_ends_with_a_background_subagent_running(
        self, reported: Reported
    ) -> None:
        assert_that(reported.handed_off_screen).does_not_contain(MESSAGE)

    def test_should_mark_the_pane_waiting_when_the_turn_that_reports_the_background_work_ends(
        self, reported: Reported
    ) -> None:
        assert_that(reported.reported_waiting).matches(EPOCH)

    def test_should_show_the_waiting_message_when_the_turn_that_reports_the_background_work_ends(
        self, reported: Reported
    ) -> None:
        assert_that(reported.reported_screen).contains(MESSAGE)

    def test_should_ring_one_bell_when_the_turn_that_reports_the_background_work_ends(self, reported: Reported) -> None:
        assert_that(reported.reported_bells).is_equal_to(1)


class TestSubagentToolBatchWhileWaiting:
    @pytest.fixture(scope="class")
    @classmethod
    def interrupted(cls, server: TmuxServer) -> Interrupted:
        asker, _ = prompted_agent(server, "question")
        claude_code.ask_question(asker)
        asked = asker.state()
        after_question = subagent_batch_during(asker)
        requester, _ = prompted_agent(server, "request")
        claude_code.ask_permission(requester)
        plugin.wait_for_watchers(server, 1)
        requested = requester.state()
        after_request = subagent_batch_during(requester)
        claude_code.tool_batch(requester)
        return Interrupted(asked, after_question, requested, after_request, requester.wait_for_option("@agent_working"))

    def test_should_keep_the_waiting_time_when_a_subagent_tool_batch_ends_during_a_question(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_question.waiting).is_equal_to(interrupted.asked.waiting)

    def test_should_keep_the_label_when_a_subagent_tool_batch_ends_during_a_question(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_question.label).is_equal_to(LABEL)

    def test_should_not_mark_the_pane_working_when_a_subagent_tool_batch_ends_during_a_question(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_question.working).is_empty()

    def test_should_keep_the_waiting_time_when_a_subagent_tool_batch_ends_during_a_permission_request(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_request.waiting).is_equal_to(interrupted.requested.waiting)

    def test_should_keep_the_request_when_a_subagent_tool_batch_ends_during_a_permission_request(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_request.asking).is_equal_to(interrupted.requested.asking)

    def test_should_keep_the_watcher_running_when_a_subagent_tool_batch_ends_during_a_permission_request(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_request.watched_tokens).is_equal_to((interrupted.requested.token,))

    def test_should_mark_the_pane_working_when_the_main_agent_tool_batch_ends_during_a_permission_request(
        self, interrupted: Interrupted
    ) -> None:
        assert_that(interrupted.after_main_batch).matches(EPOCH)


class TestSubagentToolBatchAfterASubagentRequest:
    @pytest.fixture(scope="class")
    @classmethod
    def requests(cls, server: TmuxServer) -> SubagentRequests:
        own = handed_off_agent(server, "own")
        claude_code.ask_permission(own, agent_id=SUBAGENT_ID)
        claude_code.tool_batch(own, SUBAGENT_ID)
        approved = own.wait_for_option("@agent_working")
        claude_code.ask_permission(own, agent_id=SUBAGENT_ID)
        asked_again = own.wait_for_option("@agent_waiting")
        other = handed_off_agent(server, "other")
        other_request = claude_code.ask_permission(other, agent_id=OTHER_SUBAGENT_ID)
        other_waiting = other.option("@agent_waiting")
        during_other = subagent_batch_during(other)
        claude_code.tool_batch(other, OTHER_SUBAGENT_ID)
        other_approved = other.wait_for_option("@agent_working")
        left = handed_off_agent(server, "left")
        claude_code.ask_permission(left, agent_id=OTHER_SUBAGENT_ID)
        claude_code.prompt(left)
        claude_code.ask_permission(left, agent_id=SUBAGENT_ID)
        claude_code.tool_batch(left, SUBAGENT_ID)
        return SubagentRequests(
            approved,
            asked_again,
            other_waiting,
            other_request,
            during_other,
            other_approved,
            left.wait_for_option("@agent_working"),
        )

    def test_should_mark_the_pane_working_when_a_subagent_tool_batch_ends_after_its_own_request(
        self, requests: SubagentRequests
    ) -> None:
        assert_that(requests.approved).matches(EPOCH)

    def test_should_mark_the_pane_waiting_when_the_subagent_asks_again_after_its_tool_batch(
        self, requests: SubagentRequests
    ) -> None:
        assert_that(requests.asked_again).matches(EPOCH)

    def test_should_keep_the_waiting_time_when_a_subagent_tool_batch_ends_during_another_subagent_request(
        self, requests: SubagentRequests
    ) -> None:
        assert_that(requests.during_other.waiting).is_equal_to(requests.other_waiting)

    def test_should_keep_the_request_when_a_subagent_tool_batch_ends_during_another_subagent_request(
        self, requests: SubagentRequests
    ) -> None:
        assert_that(requests.during_other.asking).is_equal_to(requests.other_request)

    def test_should_mark_the_pane_working_when_the_tool_batch_of_the_asking_subagent_ends(
        self, requests: SubagentRequests
    ) -> None:
        assert_that(requests.other_approved).matches(EPOCH)

    def test_should_mark_the_pane_working_when_a_subagent_tool_batch_ends_after_a_prompt_left_a_request_open(
        self, requests: SubagentRequests
    ) -> None:
        assert_that(requests.after_new_prompt).matches(EPOCH)


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestSubagentAskingAgain:
    @pytest.fixture(scope="class")
    @classmethod
    def asked_again(cls, server: TmuxServer, screen: Screen) -> AskedAgain:
        fake = handed_off_agent(server, WINDOW)
        screen.show(fake.pane)
        claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
        first_bells = screen.settled_bells(1)
        claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
        fake.print_and_wait(2)
        again_bells = screen.settled_bells(first_bells + 1) - first_bells
        claude_code.ask_question(fake)
        fake.print_and_wait(3)
        question_waiting = fake.option("@agent_waiting")
        before = screen.bells()
        claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
        fake.print_and_wait(4)
        during_question_bells = screen.settled_bells(before) - before
        return AskedAgain(first_bells, again_bells, question_waiting, during_question_bells, fake.state())

    def test_should_ring_a_bell_when_a_subagent_asks_for_permission(self, asked_again: AskedAgain) -> None:
        assert_that(asked_again.first_bells).is_equal_to(1)

    def test_should_ring_a_bell_when_a_subagent_asks_again_after_its_earlier_request(
        self, asked_again: AskedAgain
    ) -> None:
        assert_that(asked_again.again_bells).is_equal_to(1)

    def test_should_ring_no_bell_when_a_subagent_asks_again_while_the_main_agent_waits_on_a_question(
        self, asked_again: AskedAgain
    ) -> None:
        assert_that(asked_again.during_question_bells).is_equal_to(0)

    def test_should_keep_the_waiting_time_of_the_question_when_a_subagent_asks_again_during_it(
        self, asked_again: AskedAgain
    ) -> None:
        assert_that(asked_again.during_question.waiting).is_equal_to(asked_again.question_waiting)


class TestMainAgentWhileASubagentAsks:
    @pytest.fixture(scope="class")
    @classmethod
    def main_while_asked(cls, server: TmuxServer) -> MainWhileSubagentAsks:
        fake, _ = prompted_agent(server, WINDOW)
        claude_code.ask_question(fake)
        claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
        plugin.wait_for_watchers(server, 1)
        asked = fake.state()
        claude_code.tool_batch(fake)
        fake.print_and_wait()
        after_answer = fake.state()
        fake.tasks(background_task(SUBAGENT))
        claude_code.end_turn(fake)
        fake.print_and_wait(2)
        after_turn = fake.state()
        claude_code.tool_batch(fake, SUBAGENT_ID)
        return MainWhileSubagentAsks(asked, after_answer, after_turn, fake.wait_for_option("@agent_working"))

    def test_should_keep_the_pane_waiting_when_the_main_agent_tool_batch_ends_while_a_subagent_asks(
        self, main_while_asked: MainWhileSubagentAsks
    ) -> None:
        assert_that(main_while_asked.after_answer.waiting).is_equal_to(main_while_asked.asked.waiting)

    def test_should_keep_the_subagent_request_when_the_main_agent_tool_batch_ends_while_it_asks(
        self, main_while_asked: MainWhileSubagentAsks
    ) -> None:
        assert_that(main_while_asked.after_answer.asking).is_equal_to(main_while_asked.asked.asking)

    def test_should_keep_the_pane_waiting_when_the_turn_ends_with_a_background_subagent_that_asks(
        self, main_while_asked: MainWhileSubagentAsks
    ) -> None:
        assert_that(main_while_asked.after_turn.waiting).is_equal_to(main_while_asked.asked.waiting)

    def test_should_not_mark_the_pane_working_when_the_turn_ends_with_a_background_subagent_that_asks(
        self, main_while_asked: MainWhileSubagentAsks
    ) -> None:
        assert_that(main_while_asked.after_turn.working).is_empty()

    def test_should_mark_the_pane_working_when_the_asking_subagent_tool_batch_ends_after_the_turn(
        self, main_while_asked: MainWhileSubagentAsks
    ) -> None:
        assert_that(main_while_asked.after_subagent_batch).matches(EPOCH)
