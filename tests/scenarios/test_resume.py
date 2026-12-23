from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import WINDOW, FakeAgent
from tests.support.tmux import TmuxServer

RESUME_OPTION = "@agent_resume"
REMOTE_RESUME_OPTION = "@agent_remote_resume"
STARTED_SESSION = "11111111-1111-4111-8111-111111111111"
PROMPTED_SESSION = "22222222-2222-4222-8222-222222222222"
STOPPED_SESSION = "33333333-3333-4333-8333-333333333333"
DELEGATED_SESSION = "44444444-4444-4444-8444-444444444444"
REMOTE_SESSION = "55555555-5555-4555-8555-555555555555"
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
    claude_code.stop(fake)
    return fake.option(RESUME_OPTION)


class TestResume:
    @pytest.fixture(scope="class")
    @classmethod
    def resume(cls, server: TmuxServer) -> Resume:
        fake = agent.start_in_window(server, WINDOW)
        after_start = start(fake, STARTED_SESSION)
        after_prompt = prompt(fake, PROMPTED_SESSION)
        after_stop = stop(fake, STOPPED_SESSION)
        return Resume(after_start, after_prompt, after_stop, prompt(fake, DELEGATED_SESSION, SUBAGENT))

    def test_should_record_the_session_when_the_session_starts(self, resume: Resume) -> None:
        assert_that(resume.after_start).is_equal_to(claude_code.resume_command(STARTED_SESSION))

    def test_should_record_the_new_session_when_a_prompt_is_submitted(self, resume: Resume) -> None:
        assert_that(resume.after_prompt).is_equal_to(claude_code.resume_command(PROMPTED_SESSION))

    def test_should_keep_the_prompted_session_when_the_agent_stops_with_another_session(self, resume: Resume) -> None:
        assert_that(resume.after_stop).is_equal_to(claude_code.resume_command(PROMPTED_SESSION))

    def test_should_keep_the_prompted_session_when_a_subagent_submits_a_prompt(self, resume: Resume) -> None:
        assert_that(resume.after_subagent_prompt).is_equal_to(claude_code.resume_command(PROMPTED_SESSION))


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
