import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import BACKGROUND, EPOCH, WINDOW, AgentState, FakeAgent
from tests.support.claude_code import LABEL, MESSAGE, background_task
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

SUBAGENT, WORKFLOW = claude_code.REPORTING_TYPES
SHELL = claude_code.SHELL
MONITOR = claude_code.MONITOR
TEAMMATE = "teammate"
REMOTE_WORK = "cloud_session"
FINISHED = "completed"
SUBAGENT_ID = "a0000000000000001"
OTHER_SUBAGENT_ID = "a0000000000000002"
SPECIAL_SUBAGENT_ID = "a1 .*'#{b},}"
SHELL_TASK_ID = "b0000000000000001"
ASKING_TOGETHER = (SUBAGENT_ID, OTHER_SUBAGENT_ID)
PANES_ASKING_TOGETHER = 10
SLOW_OPTION = Path(__file__).resolve().parents[1] / "support" / "slow_option"
SETTLE_TIMEOUT = 30.0
PAST_A_WATCHER_LOOK = 2.0
QUESTION = ("Shall I merge #139 into main?",)
BOLD_QUESTION = ("Shall I merge **#139**?**",)
ITALIC_QUESTION = ("_Shall I merge it?_ ",)
QUESTION_IN_PARENTHESES = ("(Or shall I wait for the gate?)\t",)
QUESTION_AND_BLANK_LINES = ("Want me to go ahead?", "", "")
CODE_BLOCK_ENDING_IN_A_QUESTION_MARK = (
    "Here is the query I ran:",
    "",
    "```sql",
    "SELECT * FROM runs WHERE id = ?",
    "```",
)
INLINE_CODE_ENDING_IN_A_QUESTION_MARK = ("I listed them with `ls *.tx?`",)
QUOTED_QUESTION = ('Started the agent on "Why does the build fail?"',)
STATEMENT = ("I will report its last line once it finishes.",)
QUESTION_ANSWERED = ("Why? Because the gate takes a while.",)
LINK_WITH_A_QUERY = ("See https://example.com/runs?id=1",)
QUESTION_ABOVE_A_STATEMENT = ("Shall I merge #139 into main?", "", "I will wait for the gate first.")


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
class QuestionEnds:
    subagent: TurnEnd
    workflow: TurnEnd
    bold: TurnEnd
    italic: TurnEnd
    parentheses: TurnEnd
    blank_lines: TurnEnd
    statement: TurnEnd
    answered: TurnEnd
    link: TurnEnd
    question_above: TurnEnd
    code_block: TurnEnd
    inline_code: TurnEnd
    quoted: TurnEnd


@dataclass(frozen=True)
class QuestionWhileWorkRuns:
    asked: AgentState
    askers: str
    after_subagent_batch: AgentState
    after_subagent_request: AgentState
    requester_asked: AgentState
    reported: str
    reported_askers: str
    typed: str
    typed_askers: str


@dataclass(frozen=True)
class QuestionRings:
    asked_bells: int
    asked_screen: str
    request_bells: int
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


@dataclass(frozen=True)
class InterruptedRequest:
    asked: AgentState
    after_interrupt: AgentState
    after_subagent_batch: str


@dataclass(frozen=True)
class AskedTogether:
    not_waiting_after_one_batch: list[str]
    not_working_after_both_batches: list[str]


@dataclass(frozen=True)
class TaskNotified:
    asked: AgentState
    notified: AgentState
    notified_askers: str
    after_turn: AgentState
    after_subagent_batch: str
    beside_main_askers: str
    own_report: str
    own_report_askers: str
    beside_another_request_askers: str
    special_own_report: str
    without_request: str
    typed: str
    typed_askers: str


@dataclass(frozen=True)
class SpecialId:
    asked: str
    during_other_batch: AgentState
    after_own_batch: str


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


def end_turn_saying(server: TmuxServer, name: str, said: tuple[str, ...], *tasks: str) -> TurnEnd:
    fake, prompted = prompted_agent(server, name)
    fake.tasks(*tasks)
    claude_code.end_turn_saying(fake, *said)
    fake.print_and_wait()
    return TurnEnd(prompted, fake.option("@agent_working"), fake.option("@agent_waiting"))


def asked_while_handed_off(server: TmuxServer, name: str) -> FakeAgent:
    fake, _ = prompted_agent(server, name)
    fake.tasks(background_task(SUBAGENT))
    claude_code.end_turn_saying(fake, *QUESTION)
    fake.wait_for_option("@agent_waiting")
    return fake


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


def asking_together(server: TmuxServer, name: str) -> FakeAgent:
    fake = agent.start_in_window(server, name)
    fake.hook("SessionStart", "ready", LABEL)
    fake.hook("UserPromptSubmit", "working")
    claude_code.ask_permission_together(fake, *ASKING_TOGETHER)
    return fake


def printed(fake: FakeAgent, lines: int) -> bool:
    return fake.server.wait_until(lambda: fake.shows(f"line {lines}"), SETTLE_TIMEOUT)


def batches_ended(fakes: list[FakeAgent], shift: int, lines: int) -> None:
    for place, fake in enumerate(fakes):
        claude_code.tool_batch(fake, ASKING_TOGETHER[(place + shift) % len(ASKING_TOGETHER)])
        fake.print(lines)
    for fake in fakes:
        printed(fake, lines)


def panes_without(fakes: list[FakeAgent], option: str) -> list[str]:
    return [fake.pane for fake in fakes if not fake.option(option)]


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


class TestTurnsEndingWithAQuestionWhileWorkRunsInTheBackground:
    @pytest.fixture(scope="class")
    @classmethod
    def ends(cls, server: TmuxServer) -> QuestionEnds:
        subagent = background_task(SUBAGENT)
        return QuestionEnds(
            subagent=end_turn_saying(server, "subagent", QUESTION, subagent),
            workflow=end_turn_saying(server, "workflow", QUESTION, background_task(WORKFLOW)),
            bold=end_turn_saying(server, "bold", BOLD_QUESTION, subagent),
            italic=end_turn_saying(server, "italic", ITALIC_QUESTION, subagent),
            parentheses=end_turn_saying(server, "parentheses", QUESTION_IN_PARENTHESES, subagent),
            blank_lines=end_turn_saying(server, "blank-lines", QUESTION_AND_BLANK_LINES, subagent),
            statement=end_turn_saying(server, "statement", STATEMENT, subagent),
            answered=end_turn_saying(server, "answered", QUESTION_ANSWERED, subagent),
            link=end_turn_saying(server, "link", LINK_WITH_A_QUERY, subagent),
            question_above=end_turn_saying(server, "question-above", QUESTION_ABOVE_A_STATEMENT, subagent),
            code_block=end_turn_saying(server, "code-block", CODE_BLOCK_ENDING_IN_A_QUESTION_MARK, subagent),
            inline_code=end_turn_saying(server, "inline-code", INLINE_CODE_ENDING_IN_A_QUESTION_MARK, subagent),
            quoted=end_turn_saying(server, "quoted", QUOTED_QUESTION, subagent),
        )

    def test_should_mark_the_pane_waiting_when_the_turn_ends_with_a_question_while_a_background_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.subagent.waiting).matches(EPOCH)

    def test_should_stop_working_when_the_turn_ends_with_a_question_while_a_background_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.subagent.working).is_empty()

    def test_should_mark_the_pane_waiting_when_the_turn_ends_with_a_question_while_a_background_workflow_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.workflow.waiting).matches(EPOCH)

    def test_should_mark_the_pane_waiting_when_a_question_in_bold_ends_the_turn_while_a_background_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.bold.waiting).matches(EPOCH)

    def test_should_mark_the_pane_waiting_when_a_question_in_italics_and_a_space_end_the_turn_while_a_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.italic.waiting).matches(EPOCH)

    def test_should_mark_the_pane_waiting_when_a_question_in_parentheses_and_a_tab_end_the_turn_while_a_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.parentheses.waiting).matches(EPOCH)

    def test_should_mark_the_pane_waiting_when_a_question_and_blank_lines_end_the_turn_while_a_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.blank_lines.waiting).matches(EPOCH)

    def test_should_keep_the_pane_working_when_a_statement_ends_the_turn_while_a_background_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.statement.working).is_equal_to(ends.statement.prompted)

    def test_should_keep_the_pane_working_when_a_question_answered_in_the_same_line_ends_the_turn(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.answered.working).is_equal_to(ends.answered.prompted)

    def test_should_keep_the_pane_working_when_a_link_with_a_query_ends_the_turn_while_a_background_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.link.working).is_equal_to(ends.link.prompted)

    def test_should_keep_the_pane_working_when_a_statement_follows_a_question_at_the_end_of_the_turn(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.question_above.working).is_equal_to(ends.question_above.prompted)

    def test_should_keep_the_pane_working_when_a_code_block_whose_last_line_ends_in_a_question_mark_ends_the_turn(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.code_block.working).is_equal_to(ends.code_block.prompted)

    def test_should_keep_the_pane_working_when_inline_code_ending_in_a_question_mark_ends_the_turn(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.inline_code.working).is_equal_to(ends.inline_code.prompted)

    def test_should_keep_the_pane_working_when_a_quoted_question_ends_the_turn_while_a_background_subagent_runs(
        self, ends: QuestionEnds
    ) -> None:
        assert_that(ends.quoted.working).is_equal_to(ends.quoted.prompted)


class TestQuestionAskedWhileASubagentWorks:
    @pytest.fixture(scope="class")
    @classmethod
    def question(cls, server: TmuxServer) -> QuestionWhileWorkRuns:
        fake = asked_while_handed_off(server, WINDOW)
        asked = fake.state()
        askers = fake.option(claude_code.ASKERS)
        after_subagent_batch = subagent_batch_during(fake)
        requester = asked_while_handed_off(server, "request")
        requester_asked = requester.state()
        claude_code.ask_permission(requester, agent_id=SUBAGENT_ID)
        after_subagent_request = subagent_batch_during(requester)
        fake.tasks()
        claude_code.report_task(fake, SUBAGENT_ID)
        reported = fake.wait_for_option("@agent_working")
        typist = asked_while_handed_off(server, "typed")
        claude_code.submit(typist, claude_code.TYPED_PROMPT)
        return QuestionWhileWorkRuns(
            asked,
            askers,
            after_subagent_batch,
            after_subagent_request,
            requester_asked,
            reported,
            fake.option(claude_code.ASKERS),
            typist.wait_for_option("@agent_working"),
            typist.option(claude_code.ASKERS),
        )

    def test_should_keep_the_main_agent_on_the_open_requests_when_its_turn_ends_with_a_question_while_a_subagent_runs(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.askers).is_equal_to(claude_code.MAIN_AGENT)

    def test_should_keep_the_waiting_time_when_a_subagent_tool_batch_ends_during_a_question_in_plain_text(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.after_subagent_batch.waiting).is_equal_to(question.asked.waiting)

    def test_should_not_mark_the_pane_working_when_a_subagent_tool_batch_ends_during_a_question_in_plain_text(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.after_subagent_batch.working).is_empty()

    def test_should_keep_the_waiting_time_when_a_subagent_request_and_its_tool_batch_come_during_a_question(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.after_subagent_request.waiting).is_equal_to(question.requester_asked.waiting)

    def test_should_not_mark_the_pane_working_when_a_subagent_request_and_its_tool_batch_come_during_a_question(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.after_subagent_request.working).is_empty()

    def test_should_mark_the_pane_working_when_the_subagent_reports_after_a_question_in_plain_text(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.reported).matches(EPOCH)

    def test_should_empty_the_open_requests_when_the_subagent_reports_after_a_question_in_plain_text(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.reported_askers).is_empty()

    def test_should_mark_the_pane_working_when_a_typed_prompt_answers_a_question_in_plain_text(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.typed).matches(EPOCH)

    def test_should_empty_the_open_requests_when_a_typed_prompt_answers_a_question_in_plain_text(
        self, question: QuestionWhileWorkRuns
    ) -> None:
        assert_that(question.typed_askers).is_empty()


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestQuestionAskedWhileASubagentWorksRings:
    @pytest.fixture(scope="class")
    @classmethod
    def rings(cls, server: TmuxServer, screen: Screen) -> QuestionRings:
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        claude_code.start_session(fake)
        claude_code.prompt(fake)
        fake.tasks(background_task(SUBAGENT))
        claude_code.end_turn_saying(fake, *QUESTION)
        fake.wait_for_option("@agent_waiting")
        asked_screen = screen.wait_for_text(MESSAGE)
        asked_bells = screen.settled_bells(1)
        claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
        claude_code.tool_batch(fake, SUBAGENT_ID)
        fake.print_and_wait()
        requested_bells = screen.settled_bells(asked_bells)
        fake.tasks()
        claude_code.report_task(fake, SUBAGENT_ID)
        fake.wait_for_option("@agent_working")
        claude_code.stop(fake)
        reported_bells = screen.settled_bells(requested_bells + 1) - requested_bells
        return QuestionRings(asked_bells, asked_screen, requested_bells - asked_bells, reported_bells)

    def test_should_ring_one_bell_when_the_turn_ends_with_a_question_while_a_background_subagent_runs(
        self, rings: QuestionRings
    ) -> None:
        assert_that(rings.asked_bells).is_equal_to(1)

    def test_should_show_the_waiting_message_when_the_turn_ends_with_a_question_while_a_background_subagent_runs(
        self, rings: QuestionRings
    ) -> None:
        assert_that(rings.asked_screen).contains(MESSAGE)

    def test_should_ring_no_bell_when_a_subagent_asks_and_its_tool_batch_ends_during_a_question_in_plain_text(
        self, rings: QuestionRings
    ) -> None:
        assert_that(rings.request_bells).is_equal_to(0)

    def test_should_ring_one_bell_when_the_turn_that_reports_the_subagent_ends_after_a_question_in_plain_text(
        self, rings: QuestionRings
    ) -> None:
        assert_that(rings.reported_bells).is_equal_to(1)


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


class TestSubagentToolBatchAfterATurnInterruptedDuringARequest:
    @pytest.fixture(scope="class")
    @classmethod
    def interrupted_request(cls, server: TmuxServer) -> InterruptedRequest:
        fake, _ = prompted_agent(server, WINDOW)
        claude_code.ask_permission(fake)
        plugin.wait_for_watchers(server, 1)
        asked = fake.state()
        claude_code.interrupt(fake)
        fake.print_and_wait()
        after_interrupt = fake.state()
        claude_code.tool_batch(fake, SUBAGENT_ID)
        return InterruptedRequest(asked, after_interrupt, fake.wait_for_option("@agent_working"))

    def test_should_keep_the_waiting_time_when_the_turn_is_interrupted_during_a_permission_request(
        self, interrupted_request: InterruptedRequest
    ) -> None:
        assert_that(interrupted_request.after_interrupt.waiting).is_equal_to(interrupted_request.asked.waiting)

    def test_should_mark_the_pane_working_when_a_subagent_tool_batch_follows_a_turn_interrupted_during_a_request(
        self, interrupted_request: InterruptedRequest
    ) -> None:
        assert_that(interrupted_request.after_subagent_batch).matches(EPOCH)


@pytest.mark.server_stubs(SLOW_OPTION)
@pytest.mark.server_environment(FAKE_SLOW_OPTION=claude_code.ASKERS)
class TestSubagentsAskingAtTheSameMoment:
    @pytest.fixture(scope="class")
    @classmethod
    def asked_together(cls, server: TmuxServer) -> AskedTogether:
        fakes = [asking_together(server, f"together-{place}") for place in range(PANES_ASKING_TOGETHER)]
        batches_ended(fakes, 0, 1)
        not_waiting = panes_without(fakes, "@agent_waiting")
        batches_ended(fakes, 1, 2)
        return AskedTogether(not_waiting, panes_without(fakes, "@agent_working"))

    def test_should_keep_every_pane_waiting_when_one_of_two_subagents_that_asked_at_the_same_moment_ends_its_batch(
        self, asked_together: AskedTogether
    ) -> None:
        assert_that(asked_together.not_waiting_after_one_batch).is_empty()

    def test_should_mark_every_pane_working_when_both_subagents_that_asked_at_the_same_moment_have_ended_their_batches(
        self, asked_together: AskedTogether
    ) -> None:
        assert_that(asked_together.not_working_after_both_batches).is_empty()


class TestSubagentWithAnIdOfSpecialCharacters:
    @pytest.fixture(scope="class")
    @classmethod
    def special(cls, server: TmuxServer) -> SpecialId:
        fake, _ = prompted_agent(server, WINDOW)
        claude_code.ask_permission(fake, agent_id=SPECIAL_SUBAGENT_ID)
        asked = fake.option("@agent_waiting")
        during_other_batch = subagent_batch_during(fake)
        claude_code.tool_batch(fake, SPECIAL_SUBAGENT_ID)
        return SpecialId(asked, during_other_batch, fake.wait_for_option("@agent_working"))

    def test_should_keep_the_waiting_time_when_another_subagent_ends_its_batch_while_one_with_a_special_id_asks(
        self, special: SpecialId
    ) -> None:
        assert_that(special.during_other_batch.waiting).is_equal_to(special.asked)

    def test_should_mark_the_pane_working_when_the_subagent_with_a_special_id_ends_its_batch(
        self, special: SpecialId
    ) -> None:
        assert_that(special.after_own_batch).matches(EPOCH)


def reported_beside_a_main_agent_question(server: TmuxServer) -> str:
    fake = handed_off_agent(server, "beside-main")
    claude_code.ask_question(fake)
    claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
    claude_code.report_task(fake, OTHER_SUBAGENT_ID)
    fake.print_and_wait(2)
    return fake.option(claude_code.ASKERS)


def reported_by_the_asking_subagent(server: TmuxServer, name: str, subagent_id: str) -> tuple[str, str]:
    fake = handed_off_agent(server, name)
    claude_code.ask_permission(fake, agent_id=subagent_id)
    claude_code.report_task(fake, subagent_id)
    return fake.wait_for_option("@agent_working"), fake.option(claude_code.ASKERS)


def reported_beside_another_subagent_request(server: TmuxServer) -> str:
    fake = handed_off_agent(server, "beside-another")
    claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
    claude_code.ask_permission(fake, agent_id=OTHER_SUBAGENT_ID)
    claude_code.report_task(fake, OTHER_SUBAGENT_ID)
    fake.print_and_wait(2)
    return fake.option(claude_code.ASKERS)


def reported_without_a_request(server: TmuxServer) -> str:
    fake, _ = prompted_agent(server, "without-request")
    fake.tasks(background_task(SHELL))
    claude_code.end_turn(fake)
    fake.wait_for_option("@agent_waiting")
    claude_code.report_task(fake, SHELL_TASK_ID)
    return fake.wait_for_option("@agent_working")


def typed_while_a_subagent_asks(server: TmuxServer) -> tuple[str, str]:
    fake = handed_off_agent(server, "typed")
    claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
    claude_code.submit(fake, claude_code.TYPED_PROMPT)
    return fake.wait_for_option("@agent_working"), fake.option(claude_code.ASKERS)


class TestTaskNotificationWhileASubagentAsks:
    @pytest.fixture(scope="class")
    @classmethod
    def task_notified(cls, server: TmuxServer) -> TaskNotified:
        fake = handed_off_agent(server, WINDOW)
        claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
        plugin.wait_for_watchers(server, 1)
        asked = fake.state()
        claude_code.tool_batch(fake, OTHER_SUBAGENT_ID)
        claude_code.report_task(fake, OTHER_SUBAGENT_ID)
        fake.print_and_wait(2)
        time.sleep(PAST_A_WATCHER_LOOK)
        notified = fake.state()
        notified_askers = fake.option(claude_code.ASKERS)
        claude_code.end_turn(fake)
        fake.print_and_wait(3)
        after_turn = fake.state()
        claude_code.tool_batch(fake, SUBAGENT_ID)
        after_subagent_batch = fake.wait_for_option("@agent_working")
        typed, typed_askers = typed_while_a_subagent_asks(server)
        own_report, own_report_askers = reported_by_the_asking_subagent(server, "own-report", SUBAGENT_ID)
        special_own_report, _ = reported_by_the_asking_subagent(server, "special-report", SPECIAL_SUBAGENT_ID)
        return TaskNotified(
            asked,
            notified,
            notified_askers,
            after_turn,
            after_subagent_batch,
            reported_beside_a_main_agent_question(server),
            own_report,
            own_report_askers,
            reported_beside_another_subagent_request(server),
            special_own_report,
            reported_without_a_request(server),
            typed,
            typed_askers,
        )

    def test_should_keep_the_pane_waiting_when_a_task_notification_prompt_arrives_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.notified.waiting).is_equal_to(task_notified.asked.waiting)

    def test_should_not_mark_the_pane_working_when_a_task_notification_prompt_arrives_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.notified.working).is_empty()

    def test_should_keep_the_request_when_a_task_notification_prompt_arrives_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.notified.asking).is_equal_to(task_notified.asked.asking)

    def test_should_keep_the_watcher_running_when_a_task_notification_prompt_arrives_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.notified.watched_tokens).is_equal_to((task_notified.asked.token,))

    def test_should_keep_the_asking_subagent_listed_when_a_task_notification_prompt_arrives_while_it_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.notified_askers).is_equal_to(SUBAGENT_ID)

    def test_should_keep_the_pane_waiting_when_the_turn_of_a_task_notification_ends_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.after_turn.waiting).is_equal_to(task_notified.asked.waiting)

    def test_should_mark_the_pane_working_when_the_asking_subagent_tool_batch_ends_after_a_task_notification(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.after_subagent_batch).matches(EPOCH)

    def test_should_take_the_main_agent_but_not_an_asking_subagent_off_the_open_requests_when_another_subagent_reports(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.beside_main_askers).is_equal_to(SUBAGENT_ID)

    def test_should_mark_the_pane_working_when_the_asking_subagent_reports_without_a_tool_batch(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.own_report).matches(EPOCH)

    def test_should_empty_the_open_requests_when_the_asking_subagent_reports_without_a_tool_batch(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.own_report_askers).is_empty()

    def test_should_keep_the_other_asking_subagent_listed_when_one_of_two_asking_subagents_reports(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.beside_another_request_askers).is_equal_to(SUBAGENT_ID)

    def test_should_mark_the_pane_working_when_an_asking_subagent_with_an_id_of_special_characters_reports(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.special_own_report).matches(EPOCH)

    def test_should_mark_the_pane_working_when_a_task_notification_prompt_arrives_while_no_request_is_open(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.without_request).matches(EPOCH)

    def test_should_mark_the_pane_working_when_a_typed_prompt_arrives_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.typed).matches(EPOCH)

    def test_should_forget_the_open_requests_when_a_typed_prompt_arrives_while_a_subagent_asks(
        self, task_notified: TaskNotified
    ) -> None:
        assert_that(task_notified.typed_askers).is_empty()


ONE_SHELL = "1 shell"
ONE_AGENT = "1 agent"
SHELL_AND_MONITOR = (background_task(SHELL), background_task(MONITOR))
WRITES = "@background_writes"
COUNT_THE_WRITES = (
    f'if -F "#{{==:#{{hook_argument_0}},{BACKGROUND}}}" ' f"\"set-option -g -F {WRITES} '#{{e|+:#{{{WRITES}}},1}}'\""
)


@dataclass(frozen=True)
class NamedWork:
    one_shell: str
    several: str
    every_kind: str
    other_kinds: str
    shell_beside_finished: str
    finished: str
    statement: str
    question: str


@dataclass(frozen=True)
class Writes:
    named: str
    named_again: str
    dropped: str
    dropped_again: str


@dataclass(frozen=True)
class UntilTheNextTurn:
    ended: str
    typed: str
    notified: str
    started_again: str
    session_ended: str
    ended_again: str
    asked_at_the_end: str
    interrupted: str
    interrupted_without_a_prompt: str
    failed_without_a_prompt: str
    handed_off: str
    after_subagent_batch: str
    suspended: str
    resumed: str


@dataclass(frozen=True)
class BesideARequest:
    handed_off: str
    subagent_asked: str
    subagent_message: str
    notified: str
    notified_message: str
    main_asked: str
    main_requested: str
    subagent_questioned: str
    ended_during_a_request: str
    denied: str
    idle: str


@dataclass(frozen=True)
class JustResumed:
    held: bool
    background: str


def named_after(server: TmuxServer, name: str, *tasks: str, said: tuple[str, ...] = STATEMENT) -> str:
    fake, _ = prompted_agent(server, name)
    fake.tasks(*tasks)
    claude_code.end_turn_saying(fake, *said)
    fake.print_and_wait()
    return fake.option(BACKGROUND)


def left_with_a_shell(server: TmuxServer, name: str) -> FakeAgent:
    fake, _ = prompted_agent(server, name)
    claude_code.end_turn_with(fake, background_task(SHELL))
    fake.wait_for_option("@agent_waiting")
    return fake


def background_after_the_hook(fake: FakeAgent, lines: int = 2) -> str:
    fake.print_and_wait(lines)
    return fake.option(BACKGROUND)


def typed_after_the_turn(server: TmuxServer) -> tuple[str, str]:
    fake = left_with_a_shell(server, "typed")
    ended = fake.option(BACKGROUND)
    claude_code.submit(fake, claude_code.TYPED_PROMPT)
    return ended, background_after_the_hook(fake)


def notified_after_the_turn(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "notified")
    claude_code.report_task(fake, SHELL_TASK_ID)
    return background_after_the_hook(fake)


def started_again_after_the_turn(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "started")
    claude_code.start_session(fake)
    return background_after_the_hook(fake)


def session_ended_after_the_turn(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "ended")
    claude_code.end_session(fake)
    return background_after_the_hook(fake)


def ended_again_with_nothing_running(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "again")
    claude_code.end_turn_with(fake)
    return background_after_the_hook(fake)


def ended_again_with_a_question(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "question")
    claude_code.end_turn_saying(fake, *QUESTION)
    return background_after_the_hook(fake)


def interrupted_with_a_shell_running(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "interrupted")
    claude_code.prompt(fake)
    claude_code.interrupt(fake)
    return background_after_the_hook(fake)


def carried_on_without_a_prompt(server: TmuxServer, name: str) -> FakeAgent:
    fake = left_with_a_shell(server, name)
    claude_code.tool_batch(fake)
    fake.wait_for_option("@agent_working")
    return fake


def interrupted_after_a_turn_that_carried_on(server: TmuxServer) -> str:
    fake = carried_on_without_a_prompt(server, "halted")
    claude_code.interrupt(fake)
    return background_after_the_hook(fake)


def failed_after_a_turn_that_carried_on(server: TmuxServer) -> str:
    fake = carried_on_without_a_prompt(server, "failed")
    claude_code.fail_turn(fake)
    return background_after_the_hook(fake)


def subagent_batch_after_the_turn(server: TmuxServer) -> tuple[str, str]:
    fake = handed_off_agent(server, "batch")
    handed_off = fake.option(BACKGROUND)
    claude_code.tool_batch(fake, SUBAGENT_ID)
    return handed_off, background_after_the_hook(fake)


def suspended_after_the_turn(server: TmuxServer) -> tuple[str, str]:
    fake = agent.start_in_shell(server, "suspended")
    claude_code.start_session(fake)
    claude_code.prompt(fake)
    claude_code.end_turn_with(fake, background_task(SHELL))
    fake.wait_for_option("@agent_waiting")
    fake.suspend_until_parked()
    suspended = fake.option(BACKGROUND)
    fake.foreground()
    fake.wait_for_option("@agent_waiting")
    return suspended, fake.option(BACKGROUND)


def writes_of(fake: FakeAgent, lines: int) -> str:
    fake.print_and_wait(lines)
    return fake.option(WRITES)


class TestBackgroundNamedAtTheEndOfATurn:
    @pytest.fixture(scope="class")
    @classmethod
    def named(cls, server: TmuxServer) -> NamedWork:
        shell, monitor = background_task(SHELL), background_task(MONITOR)
        subagent, workflow = background_task(SUBAGENT), background_task(WORKFLOW)
        return NamedWork(
            one_shell=named_after(server, "shell", shell),
            several=named_after(server, "several", monitor, shell, shell),
            every_kind=named_after(
                server, "every-kind", background_task(TEAMMATE), monitor, shell, workflow, subagent, workflow, subagent
            ),
            other_kinds=named_after(server, "other-kinds", background_task(TEAMMATE), background_task(REMOTE_WORK)),
            shell_beside_finished=named_after(server, "beside", background_task(SHELL, FINISHED), shell),
            finished=named_after(server, "finished", background_task(SHELL, FINISHED)),
            statement=named_after(server, "statement", shell, said=QUESTION_ABOVE_A_STATEMENT),
            question=named_after(server, "question", shell, said=QUESTION),
        )

    def test_should_name_one_shell_when_the_turn_ends_with_a_background_shell_running(self, named: NamedWork) -> None:
        assert_that(named.one_shell).is_equal_to(ONE_SHELL)

    def test_should_count_each_kind_when_the_turn_ends_with_two_shells_and_a_monitor_running(
        self, named: NamedWork
    ) -> None:
        assert_that(named.several).is_equal_to("2 shells, 1 monitor")

    def test_should_name_agents_first_and_other_tasks_last_when_the_turn_ends_with_every_kind_running(
        self, named: NamedWork
    ) -> None:
        assert_that(named.every_kind).is_equal_to("2 agents, 2 workflows, 1 shell, 1 monitor, 1 task")

    def test_should_count_unknown_kinds_as_tasks_when_the_turn_ends_with_them_running(self, named: NamedWork) -> None:
        assert_that(named.other_kinds).is_equal_to("2 tasks")

    def test_should_leave_finished_work_out_when_the_turn_ends_with_one_of_two_shells_running(
        self, named: NamedWork
    ) -> None:
        assert_that(named.shell_beside_finished).is_equal_to(ONE_SHELL)

    def test_should_name_nothing_when_the_turn_ends_with_only_finished_work(self, named: NamedWork) -> None:
        assert_that(named.finished).is_empty()

    def test_should_name_the_shell_when_a_statement_after_a_question_ends_the_turn(self, named: NamedWork) -> None:
        assert_that(named.statement).is_equal_to(ONE_SHELL)

    def test_should_name_nothing_when_a_question_ends_the_turn_while_a_shell_runs(self, named: NamedWork) -> None:
        assert_that(named.question).is_empty()


class TestBackgroundWrittenOnlyWhenItChanges:
    @pytest.fixture(scope="class")
    @classmethod
    def writes(cls, server: TmuxServer) -> Writes:
        fake, _ = prompted_agent(server, WINDOW)
        server.tmux("set-option", "-g", WRITES, "0")
        server.tmux("set-hook", "-g", "after-set-option[99]", COUNT_THE_WRITES)
        claude_code.end_turn_with(fake, *SHELL_AND_MONITOR)
        named = writes_of(fake, 2)
        claude_code.end_turn_with(fake, *SHELL_AND_MONITOR)
        named_again = writes_of(fake, 3)
        claude_code.prompt(fake)
        dropped = writes_of(fake, 4)
        claude_code.ask_question(fake)
        claude_code.end_turn_with(fake)
        return Writes(named, named_again, dropped, writes_of(fake, 5))

    def test_should_write_the_background_work_when_a_turn_ends_with_work_running(self, writes: Writes) -> None:
        assert_that(writes.named).is_not_equal_to("0")

    def test_should_write_nothing_when_a_turn_ends_with_the_same_work_running(self, writes: Writes) -> None:
        assert_that(writes.named_again).is_equal_to(writes.named)

    def test_should_write_the_option_when_a_prompt_drops_the_background_work(self, writes: Writes) -> None:
        assert_that(writes.dropped).is_not_equal_to(writes.named_again)

    def test_should_write_nothing_when_a_question_and_a_turn_without_work_find_no_background_work(
        self, writes: Writes
    ) -> None:
        assert_that(writes.dropped_again).is_equal_to(writes.dropped)


class TestBackgroundUntilTheNextTurn:
    @pytest.fixture(scope="class")
    @classmethod
    def until(cls, server: TmuxServer) -> UntilTheNextTurn:
        ended, typed = typed_after_the_turn(server)
        handed_off, after_subagent_batch = subagent_batch_after_the_turn(server)
        suspended, resumed = suspended_after_the_turn(server)
        return UntilTheNextTurn(
            ended,
            typed,
            notified_after_the_turn(server),
            started_again_after_the_turn(server),
            session_ended_after_the_turn(server),
            ended_again_with_nothing_running(server),
            ended_again_with_a_question(server),
            interrupted_with_a_shell_running(server),
            interrupted_after_a_turn_that_carried_on(server),
            failed_after_a_turn_that_carried_on(server),
            handed_off,
            after_subagent_batch,
            suspended,
            resumed,
        )

    def test_should_name_the_shell_when_no_prompt_has_followed_the_turn(self, until: UntilTheNextTurn) -> None:
        assert_that(until.ended).is_equal_to(ONE_SHELL)

    def test_should_drop_the_background_work_when_a_prompt_is_typed(self, until: UntilTheNextTurn) -> None:
        assert_that(until.typed).is_empty()

    def test_should_drop_the_background_work_when_a_task_notification_starts_a_turn(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.notified).is_empty()

    def test_should_drop_the_background_work_when_a_session_starts(self, until: UntilTheNextTurn) -> None:
        assert_that(until.started_again).is_empty()

    def test_should_drop_the_background_work_when_the_session_ends(self, until: UntilTheNextTurn) -> None:
        assert_that(until.session_ended).is_empty()

    def test_should_drop_the_background_work_when_the_next_turn_ends_with_nothing_running(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.ended_again).is_empty()

    def test_should_drop_the_background_work_when_a_question_ends_a_turn_that_no_prompt_started(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.asked_at_the_end).is_empty()

    def test_should_name_nothing_when_the_next_turn_is_interrupted_while_the_shell_runs(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.interrupted).is_empty()

    def test_should_drop_the_background_work_when_a_turn_that_carried_on_without_a_prompt_is_interrupted(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.interrupted_without_a_prompt).is_empty()

    def test_should_drop_the_background_work_when_an_api_error_ends_a_turn_that_carried_on_without_a_prompt(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.failed_without_a_prompt).is_empty()

    def test_should_name_the_subagent_when_the_turn_ends_with_a_background_subagent_running(
        self, until: UntilTheNextTurn
    ) -> None:
        assert_that(until.handed_off).is_equal_to(ONE_AGENT)

    def test_should_keep_the_background_work_when_a_subagent_tool_batch_ends(self, until: UntilTheNextTurn) -> None:
        assert_that(until.after_subagent_batch).is_equal_to(ONE_AGENT)

    def test_should_keep_the_background_work_when_the_agent_is_suspended(self, until: UntilTheNextTurn) -> None:
        assert_that(until.suspended).is_equal_to(ONE_SHELL)

    def test_should_keep_the_background_work_when_the_agent_is_resumed(self, until: UntilTheNextTurn) -> None:
        assert_that(until.resumed).is_equal_to(ONE_SHELL)


def parked_after_a_turn(server: TmuxServer, name: str, *tasks: str) -> FakeAgent:
    fake = agent.start_in_shell(server, name)
    claude_code.start_session(fake)
    claude_code.prompt(fake)
    claude_code.end_turn_with(fake, *tasks)
    fake.print_and_wait()
    fake.suspend_until_parked()
    return fake


def reported_right_after_fg(server: TmuxServer, fake: FakeAgent, report: Callable[[FakeAgent], None]) -> JustResumed:
    server.hold_ps()
    fake.foreground()
    with server.ps_held() as held:
        report(fake)
        background = background_after_the_hook(fake)
    return JustResumed(held, background)


class TestHookOfAnAgentJustBroughtBackWithFg:
    @pytest.fixture(scope="class")
    @classmethod
    def ended(cls, server: TmuxServer) -> JustResumed:
        fake = parked_after_a_turn(server, "stopped")
        return reported_right_after_fg(
            server, fake, lambda resumed: claude_code.end_turn_with(resumed, background_task(SHELL))
        )

    @pytest.fixture(scope="class")
    @classmethod
    def batched(cls, server: TmuxServer, ended: JustResumed) -> JustResumed:
        fake = parked_after_a_turn(server, "batched", background_task(SUBAGENT))
        return reported_right_after_fg(server, fake, lambda resumed: claude_code.tool_batch(resumed, SUBAGENT_ID))

    def test_should_hold_the_look_at_the_resumed_agent_when_its_turn_ends_right_after_fg(
        self, ended: JustResumed
    ) -> None:
        assert_that(ended.held).is_true()

    def test_should_name_the_shell_when_the_turn_ends_right_after_fg(self, ended: JustResumed) -> None:
        assert_that(ended.background).is_equal_to(ONE_SHELL)

    def test_should_hold_the_look_at_the_resumed_agent_when_a_subagent_tool_batch_ends_right_after_fg(
        self, batched: JustResumed
    ) -> None:
        assert_that(batched.held).is_true()

    def test_should_keep_the_background_work_when_a_subagent_tool_batch_ends_right_after_fg(
        self, batched: JustResumed
    ) -> None:
        assert_that(batched.background).is_equal_to(ONE_AGENT)


def asked_by_a_subagent(server: TmuxServer, screen: Screen) -> tuple[str, str, str]:
    fake = handed_off_agent(server, WINDOW)
    handed_off = fake.option(BACKGROUND)
    claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
    message = screen.wait_for_line(MESSAGE)
    asked = background_after_the_hook(fake)
    claude_code.tool_batch(fake, SUBAGENT_ID)
    fake.wait_for_option("@agent_working")
    return handed_off, asked, message


def asked_by_a_notification(server: TmuxServer, screen: Screen) -> tuple[str, str]:
    fake = handed_off_agent(server, "notified")
    claude_code.notify_permission(fake)
    message = screen.wait_for_line(f"{plugin.MESSAGE_MARK} notified")
    return background_after_the_hook(fake), message


def asked_by_the_main_agent(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "asked")
    claude_code.ask_question(fake)
    return background_after_the_hook(fake)


def requested_by_the_main_agent(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "requested")
    claude_code.ask_permission(fake)
    return background_after_the_hook(fake)


def questioned_by_a_subagent(server: TmuxServer) -> str:
    fake = handed_off_agent(server, "questioned")
    claude_code.ask_question(fake, SUBAGENT_ID)
    return background_after_the_hook(fake)


def ended_after_a_denied_request(server: TmuxServer) -> str:
    fake, _ = prompted_agent(server, "denied")
    claude_code.ask_permission(fake)
    claude_code.end_turn_with(fake, background_task(SHELL))
    return background_after_the_hook(fake)


def ended_while_a_subagent_asks(server: TmuxServer) -> str:
    fake, _ = prompted_agent(server, "during")
    claude_code.ask_permission(fake, agent_id=SUBAGENT_ID)
    claude_code.end_turn_with(fake, background_task(SUBAGENT), background_task(SHELL))
    return background_after_the_hook(fake)


def idle_after_the_turn(server: TmuxServer) -> str:
    fake = left_with_a_shell(server, "idle")
    claude_code.notify_idle(fake)
    return background_after_the_hook(fake)


class TestBackgroundBesideARequest:
    @pytest.fixture(scope="class")
    @classmethod
    def beside(cls, server: TmuxServer, screen: Screen) -> BesideARequest:
        handed_off, subagent_asked, subagent_message = asked_by_a_subagent(server, screen)
        notified, notified_message = asked_by_a_notification(server, screen)
        return BesideARequest(
            handed_off,
            subagent_asked,
            subagent_message,
            notified,
            notified_message,
            asked_by_the_main_agent(server),
            requested_by_the_main_agent(server),
            questioned_by_a_subagent(server),
            ended_while_a_subagent_asks(server),
            ended_after_a_denied_request(server),
            idle_after_the_turn(server),
        )

    def test_should_name_the_subagent_when_it_has_not_asked_yet(self, beside: BesideARequest) -> None:
        assert_that(beside.handed_off).is_equal_to(ONE_AGENT)

    def test_should_drop_the_background_work_when_a_subagent_asks_for_permission_after_the_turn(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.subagent_asked).is_empty()

    def test_should_name_no_background_work_in_the_message_when_a_subagent_asks_for_permission(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.subagent_message).is_equal_to(MESSAGE)

    def test_should_drop_the_background_work_when_only_a_notification_tells_of_a_permission_prompt(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.notified).is_empty()

    def test_should_name_no_background_work_in_the_message_when_a_notification_tells_of_a_permission_prompt(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.notified_message).is_equal_to(f"{LABEL} {plugin.MESSAGE_MARK} notified")

    def test_should_drop_the_background_work_when_the_main_agent_asks_a_question_without_a_new_prompt(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.main_asked).is_empty()

    def test_should_drop_the_background_work_when_the_main_agent_asks_for_permission_without_a_new_prompt(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.main_requested).is_empty()

    def test_should_drop_the_background_work_when_a_subagent_asks_a_question_after_the_turn(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.subagent_questioned).is_empty()

    def test_should_name_nothing_when_the_turn_ends_while_a_subagent_asks_for_permission(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.ended_during_a_request).is_empty()

    def test_should_name_the_shell_when_the_turn_ends_after_a_request_denied_without_a_tool_batch(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.denied).is_equal_to(ONE_SHELL)

    def test_should_keep_the_background_work_when_a_notification_says_the_agent_is_idle(
        self, beside: BesideARequest
    ) -> None:
        assert_that(beside.idle).is_equal_to(ONE_SHELL)
