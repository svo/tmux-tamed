from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

RESUME_OPTION = "@agent_resume"
REMOTE_RESUME_OPTION = "@agent_remote_resume"
STARTED_SESSION = "11111111-1111-4111-8111-111111111111"
PROMPTED_SESSION = "22222222-2222-4222-8222-222222222222"
STOPPED_SESSION = "33333333-3333-4333-8333-333333333333"
DELEGATED_SESSION = "44444444-4444-4444-8444-444444444444"
REMOTE_SESSION = "55555555-5555-4555-8555-555555555555"
HOLDING_SESSION = "66666666-6666-4666-8666-666666666666"
NESTED_SESSION = "77777777-7777-4777-8777-777777777777"
FORKED_SESSION = "88888888-8888-4888-8888-888888888888"
SUBAGENT = "a36cc70365f936121"


@dataclass(frozen=True)
class Resume:
    after_start: str
    after_prompt: str
    after_stop: str
    after_subagent_prompt: str


@dataclass(frozen=True)
class TakenOver:
    before_the_title: str
    after_the_title: str


def start(fake: FakeAgent, session: str) -> str:
    fake.session(session)
    claude_code.start_session(fake)
    return fake.option(RESUME_OPTION)


def prompt(fake: FakeAgent, session: str, agent_id: str | None = None) -> str:
    fake.session(session)
    claude_code.prompt(fake, agent_id)
    return fake.option(RESUME_OPTION)


def stop(fake: FakeAgent, session: str) -> str:
    fake.session(session)
    claude_code.end_turn(fake)
    fake.print_and_wait()
    return fake.option(RESUME_OPTION)


def end(fake: FakeAgent, session: str) -> None:
    fake.session(session)
    fake.hook("SessionEnd", "clear")
    fake.server.wait_until(lambda: fake.marks() == {}, agent.WAIT_TIMEOUT)


class TestResume:
    @pytest.fixture(scope="class")
    @classmethod
    def resume(cls, server: TmuxServer) -> Resume:
        fake = agent.start_in_window(server, WINDOW)
        after_start = start(fake, STARTED_SESSION)
        after_prompt = prompt(fake, PROMPTED_SESSION)
        after_stop = stop(fake, STOPPED_SESSION)
        end(fake, PROMPTED_SESSION)
        return Resume(after_start, after_prompt, after_stop, prompt(fake, DELEGATED_SESSION, SUBAGENT))

    def test_should_record_the_session_when_the_session_starts(self, resume: Resume) -> None:
        assert_that(resume.after_start).is_equal_to(claude_code.resume_command(STARTED_SESSION))

    def test_should_record_the_new_session_when_a_prompt_is_submitted(self, resume: Resume) -> None:
        assert_that(resume.after_prompt).is_equal_to(claude_code.resume_command(PROMPTED_SESSION))

    def test_should_keep_the_prompted_session_when_the_agent_stops_with_another_session(self, resume: Resume) -> None:
        assert_that(resume.after_stop).is_equal_to(claude_code.resume_command(PROMPTED_SESSION))

    def test_should_keep_the_prompted_session_when_a_subagent_submits_a_prompt(self, resume: Resume) -> None:
        assert_that(resume.after_subagent_prompt).is_equal_to(claude_code.resume_command(PROMPTED_SESSION))


@dataclass(frozen=True)
class Forked:
    waiting: str
    label: str
    resume: str


class TestForkedConversation:
    @pytest.fixture(scope="class")
    @classmethod
    def forked(cls, server: TmuxServer) -> Forked:
        fake = agent.start_in_window(server, WINDOW)
        start(fake, HOLDING_SESSION)
        claude_code.prompt(fake)
        claude_code.stop(fake)
        end(fake, HOLDING_SESSION)
        resume = start(fake, FORKED_SESSION)
        return Forked(fake.option("@agent_waiting"), fake.option("@agent_label"), resume)

    def test_should_mark_the_pane_waiting_when_a_forked_conversation_starts_after_the_one_it_forked_from_has_ended(
        self, forked: Forked
    ) -> None:
        assert_that(forked.waiting).matches(EPOCH)

    def test_should_label_the_pane_when_a_forked_conversation_starts_after_the_one_it_forked_from_has_ended(
        self, forked: Forked
    ) -> None:
        assert_that(forked.label).is_equal_to(claude_code.LABEL)

    def test_should_record_the_forked_session_when_it_starts_after_the_one_it_forked_from_has_ended(
        self, forked: Forked
    ) -> None:
        assert_that(forked.resume).is_equal_to(claude_code.resume_command(FORKED_SESSION))


class TestTitleAfterAHostAgentHasGone:
    @pytest.fixture(scope="class")
    @classmethod
    def taken_over(cls, server: TmuxServer) -> TakenOver:
        fake = agent.start_in_shell(server, WINDOW)
        start(fake, STARTED_SESSION)
        fake.exit()
        server.wait_until(lambda: fake.option("@agent_waiting") == "", agent.WAIT_TIMEOUT)
        before = fake.option(RESUME_OPTION)
        plugin.signal_by_title(server, fake.pane, "working")
        fake.wait_for_option("@agent_working")
        return TakenOver(before, fake.option(RESUME_OPTION))

    def test_should_keep_the_host_conversation_when_no_title_has_signalled(self, taken_over: TakenOver) -> None:
        assert_that(taken_over.before_the_title).is_equal_to(claude_code.resume_command(STARTED_SESSION))

    def test_should_drop_the_host_conversation_when_a_title_marks_the_pane_after_its_agent_has_gone(
        self, taken_over: TakenOver
    ) -> None:
        assert_that(taken_over.after_the_title).is_empty()


@dataclass(frozen=True)
class ParkedBackground:
    parked: str
    waiting: str
    working: str


def signalled_beside_a_suspended_agent(server: TmuxServer, signal: str, mark: str) -> tuple[str, str]:
    fake = agent.start_in_shell(server, mark.removeprefix("@agent_"))
    start(fake, STARTED_SESSION)
    claude_code.prompt(fake)
    claude_code.end_turn_with(fake, claude_code.background_task(claude_code.SHELL))
    fake.wait_for_option("@agent_waiting")
    fake.suspend_until_parked()
    parked = fake.option(agent.BACKGROUND)
    plugin.signal_by_title(server, fake.pane, signal)
    fake.wait_for_option(mark)
    return parked, fake.option(agent.BACKGROUND)


class TestTitleInThePaneOfASuspendedAgentWithBackgroundWork:
    @pytest.fixture(scope="class")
    @classmethod
    def background(cls, server: TmuxServer) -> ParkedBackground:
        parked, waiting = signalled_beside_a_suspended_agent(server, "waiting Container", "@agent_waiting")
        _, working = signalled_beside_a_suspended_agent(server, "working", "@agent_working")
        return ParkedBackground(parked, waiting, working)

    def test_should_keep_the_background_work_when_no_title_has_marked_the_pane_of_the_suspended_agent(
        self, background: ParkedBackground
    ) -> None:
        assert_that(background.parked).is_equal_to("1 shell")

    def test_should_drop_the_background_work_when_a_title_marks_the_pane_of_a_suspended_agent_waiting(
        self, background: ParkedBackground
    ) -> None:
        assert_that(background.waiting).is_empty()

    def test_should_drop_the_background_work_when_a_title_marks_the_pane_of_a_suspended_agent_working(
        self, background: ParkedBackground
    ) -> None:
        assert_that(background.working).is_empty()


@dataclass(frozen=True)
class Outlived:
    marks: dict[str, str]
    remote_resume: str


def signal_remote_session(fake: FakeAgent) -> str:
    fake.title(f"tamed resume {claude_code.resume_command(REMOTE_SESSION)}")
    return fake.wait_for_option(REMOTE_RESUME_OPTION)


class TestRemoteResumeWhenTheAgentHasGone:
    @pytest.fixture(scope="class")
    @classmethod
    def outlived(cls, server: TmuxServer) -> Outlived:
        fake = agent.start_in_shell(server, WINDOW)
        signal_remote_session(fake)
        fake.title("tamed working")
        fake.wait_for_option("@agent_working")
        fake.exit()
        server.wait_until(lambda: fake.option("@agent_working") == "", agent.WAIT_TIMEOUT)
        return Outlived(fake.marks(), fake.option(REMOTE_RESUME_OPTION))

    def test_should_leave_no_marks_when_the_remote_agent_is_gone(self, outlived: Outlived) -> None:
        assert_that(outlived.marks).is_empty()

    def test_should_keep_the_remote_conversation_when_the_remote_agent_is_gone(self, outlived: Outlived) -> None:
        assert_that(outlived.remote_resume).is_equal_to(claude_code.resume_command(REMOTE_SESSION))


@dataclass(frozen=True)
class Returned:
    before: str
    after_start: str
    after_prompt: str


class TestHostAgentAfterARemoteOne:
    @pytest.fixture(scope="class")
    @classmethod
    def returned(cls, server: TmuxServer) -> Returned:
        started, prompted = (agent.start_in_window(server, name) for name in ("started", "prompted"))
        before = signal_remote_session(started)
        signal_remote_session(prompted)
        start(started, STARTED_SESSION)
        prompt(prompted, PROMPTED_SESSION)
        return Returned(before, started.option(REMOTE_RESUME_OPTION), prompted.option(REMOTE_RESUME_OPTION))

    def test_should_hold_the_remote_conversation_when_a_title_has_signalled_it(self, returned: Returned) -> None:
        assert_that(returned.before).is_equal_to(claude_code.resume_command(REMOTE_SESSION))

    def test_should_drop_the_remote_conversation_when_a_host_session_starts(self, returned: Returned) -> None:
        assert_that(returned.after_start).is_empty()

    def test_should_drop_the_remote_conversation_when_a_host_prompt_is_submitted(self, returned: Returned) -> None:
        assert_that(returned.after_prompt).is_empty()


@dataclass(frozen=True)
class Nested:
    prompted: str
    resume: str
    working: str
    bells: int
    own_stop: str


def run_another_conversation(fake: FakeAgent) -> None:
    fake.session(NESTED_SESSION)
    fake.hook("SessionStart", "ready", claude_code.LABEL)
    fake.hook("UserPromptSubmit", "working")
    claude_code.end_turn(fake)
    fake.hook("SessionEnd", "clear")
    fake.print_and_wait()


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestAnotherConversationInAWorkingPane:
    @pytest.fixture(scope="class")
    @classmethod
    def nested(cls, server: TmuxServer, screen: Screen) -> Nested:
        fake = agent.start_in_window(server, WINDOW)
        screen.show(fake.pane)
        start(fake, HOLDING_SESSION)
        prompted = claude_code.prompt(fake)
        run_another_conversation(fake)
        bells = screen.settled_bells(0)
        resume, working = fake.option(RESUME_OPTION), fake.option("@agent_working")
        fake.session(HOLDING_SESSION)
        return Nested(prompted, resume, working, bells, claude_code.stop(fake))

    def test_should_keep_the_resume_command_when_another_conversation_starts_in_a_working_pane(
        self, nested: Nested
    ) -> None:
        assert_that(nested.resume).is_equal_to(claude_code.resume_command(HOLDING_SESSION))

    def test_should_keep_the_pane_working_since_the_prompt_when_another_conversation_ends_in_it(
        self, nested: Nested
    ) -> None:
        assert_that(nested.working).is_equal_to(nested.prompted)

    def test_should_ring_no_bell_when_another_conversation_stops_in_a_working_pane(self, nested: Nested) -> None:
        assert_that(nested.bells).is_equal_to(0)

    def test_should_mark_the_pane_waiting_when_its_own_conversation_stops_after_another_one_has_ended(
        self, nested: Nested
    ) -> None:
        assert_that(nested.own_stop).matches(EPOCH)


@dataclass(frozen=True)
class Left:
    taken_over: str
    waiting: str


class TestAnotherConversationInAWaitingPane:
    @pytest.fixture(scope="class")
    @classmethod
    def left(cls, server: TmuxServer) -> Left:
        fake = agent.start_in_window(server, WINDOW)
        start(fake, HOLDING_SESSION)
        fake.session(NESTED_SESSION)
        fake.hook("SessionStart", "ready", claude_code.LABEL)
        fake.print_and_wait()
        taken_over = fake.option(RESUME_OPTION)
        fake.session(HOLDING_SESSION)
        fake.hook("SessionEnd", "clear")
        fake.print_and_wait(2)
        return Left(taken_over, fake.option("@agent_waiting"))

    def test_should_record_the_other_conversation_when_it_starts_in_a_waiting_pane(self, left: Left) -> None:
        assert_that(left.taken_over).is_equal_to(claude_code.resume_command(NESTED_SESSION))

    def test_should_keep_the_pane_waiting_when_the_conversation_it_left_ends_after_another_has_started(
        self, left: Left
    ) -> None:
        assert_that(left.waiting).matches(EPOCH)
