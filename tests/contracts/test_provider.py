import shlex
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WINDOW
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

SIGNALLED_LABEL = "Container Agent"
MARK_TIMEOUT = 10.0
MARK_PREFIX = "@agent_"
TAMED_TITLE_FORMAT = r"\033[22;2t\033]2;tamed %s\033\\\033[23;2t"
OLD_TITLE_FORMAT = r"\033[22;2t\033]2;tmux-agent-status %s\033\\\033[23;2t"
CONSUMER_SCRIPT = plugin.ROOT / "infrastructure" / "ansible" / "roles" / "claude-code" / "files" / "tmux-agent-status"
TREE_FORMAT = "#{E:@agent_session_tree_format}"
WAITING_STATE = "(waiting 0m)"
WORKING_STATE = "(working 0m)"
SESSION_LINE = f"{tmux.SESSION}: 2 windows (attached) {WAITING_STATE}"
BACK_TO_BACK_PANES = 10
RESUME_OPTION = "@agent_resume"
HOST_CONVERSATION = "claude 11111111-1111-4111-8111-111111111111"
REMOTE_RESUME_OPTION = "@agent_remote_resume"
REMOTE_CONVERSATION = "claude 22222222-2222-4222-8222-222222222222"
RESUME_SIGNAL = f"resume {REMOTE_CONVERSATION}"
LONGEST_ID = "a" * 140
REJECTED_RESUME_SIGNALS = (
    "resume claude",
    "resume claude --help",
    "resume claude a;b",
    "resume claude #{pane_id}",
    "resume claude first second",
    "resume Claude first",
    "resume 1claude first",
    f"resume claude {LONGEST_ID}a",
)
TITLE_CHANGES_PER_SIGNAL = 2
SIGNAL_COMMANDS = ("waiting", "working", "clear")


def marked(server: TmuxServer, pane: str, mark: str) -> bool:
    return server.display(f"#{{{mark}}}", pane) != ""


def marks(server: TmuxServer, pane: str) -> tuple[str, ...]:
    lines = server.tmux("show-options", "-p", "-t", pane).splitlines()
    return tuple(line.split(" ", 1)[0] for line in lines if line.startswith(MARK_PREFIX))


def title_command(title_format: str, signal: str) -> str:
    return f"printf '{title_format}' {shlex.quote(signal)}"


def back_to_back(title_format: str, signals: Iterable[str]) -> str:
    return "; ".join(title_command(title_format, signal) for signal in signals)


def signal_jobs_running(server: TmuxServer) -> bool:
    return any(plugin.pids_running(server, command) for command in SIGNAL_COMMANDS)


def panes_marked(server: TmuxServer, panes: Iterable[str], mark: str) -> tuple[str, ...]:
    return tuple(pane for pane in panes if marked(server, pane, mark))


def panes_with_marks(server: TmuxServer, panes: Iterable[str]) -> tuple[str, ...]:
    return tuple(pane for pane in panes if marks(server, pane))


def drained(server: TmuxServer, sentinel: str) -> bool:
    return marked(server, sentinel, "@agent_working") and not signal_jobs_running(server)


@dataclass(frozen=True)
class PaneState:
    waiting: str
    working: str
    label: str
    resume: str
    remote_resume: str
    marks: tuple[str, ...]
    title: str

    @classmethod
    def read(cls, server: TmuxServer, pane: str) -> Self:
        return cls(
            server.display("#{@agent_waiting}", pane),
            server.display("#{@agent_working}", pane),
            server.display("#{@agent_label}", pane),
            server.display(f"#{{{RESUME_OPTION}}}", pane),
            server.display(f"#{{{REMOTE_RESUME_OPTION}}}", pane),
            marks(server, pane),
            server.display("#{pane_title}", pane),
        )


@dataclass(frozen=True)
class TitleSignals:
    server: TmuxServer
    pane: str
    title_format: str

    def send_after_a_host_agent(self, signal: str, settled: Callable[[], bool]) -> PaneState:
        self.server.tmux("set-option", "-p", "-t", self.pane, RESUME_OPTION, HOST_CONVERSATION)
        return self.send(signal, settled)

    def send(self, signal: str, settled: Callable[[], bool]) -> PaneState:
        self.server.tmux("send-keys", "-t", self.pane, title_command(self.title_format, signal), "Enter")
        self.server.wait_until(settled, MARK_TIMEOUT)
        return PaneState.read(self.server, self.pane)


@dataclass(frozen=True)
class TitleProtocol:
    title_before: str
    after_waiting: PaneState
    after_working: PaneState
    after_clear: PaneState


def exercise_title_protocol(server: TmuxServer, title_format: str) -> TitleProtocol:
    pane = agent.new_shell_window(server, "typed")
    title_before = server.display("#{pane_title}", pane)
    signals = TitleSignals(server, pane, title_format)
    server.tmux("set-option", "-p", "-t", pane, REMOTE_RESUME_OPTION, REMOTE_CONVERSATION)
    after_waiting = signals.send_after_a_host_agent(
        f"waiting {SIGNALLED_LABEL}", lambda: marked(server, pane, "@agent_waiting")
    )
    after_working = signals.send_after_a_host_agent("working", lambda: marked(server, pane, "@agent_working"))
    after_clear = signals.send("clear", lambda: marks(server, pane) == ())
    return TitleProtocol(title_before, after_waiting, after_working, after_clear)


class TitleProtocolBehaviour:
    def test_should_mark_the_pane_waiting_when_the_title_signals_waiting(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_waiting.waiting).matches(EPOCH)

    def test_should_label_the_pane_when_the_title_signals_waiting(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_waiting.label).is_equal_to(SIGNALLED_LABEL)

    def test_should_restore_the_pane_title_when_the_title_signals_waiting(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_waiting.title).is_equal_to(protocol.title_before)

    def test_should_mark_the_pane_working_when_the_title_signals_working(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_working.working).matches(EPOCH)

    def test_should_stop_waiting_when_the_title_signals_working(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_working.waiting).is_empty()

    def test_should_restore_the_pane_title_when_the_title_signals_working(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_working.title).is_equal_to(protocol.title_before)

    def test_should_drop_the_host_conversation_when_the_title_signals_waiting(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_waiting.resume).is_empty()

    def test_should_drop_the_host_conversation_when_the_title_signals_working(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_working.resume).is_empty()

    def test_should_keep_the_remote_conversation_when_the_title_signals_waiting(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_waiting.remote_resume).is_equal_to(REMOTE_CONVERSATION)

    def test_should_keep_the_remote_conversation_when_the_title_signals_working(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_working.remote_resume).is_equal_to(REMOTE_CONVERSATION)

    def test_should_forget_every_mark_when_the_title_signals_clear(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_clear.marks).is_empty()

    def test_should_restore_the_pane_title_when_the_title_signals_clear(self, protocol: TitleProtocol) -> None:
        assert_that(protocol.after_clear.title).is_equal_to(protocol.title_before)


class TestTamedTitleProtocol(TitleProtocolBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def protocol(cls, server: TmuxServer) -> TitleProtocol:
        return exercise_title_protocol(server, TAMED_TITLE_FORMAT)


class TestOldTitleProtocol(TitleProtocolBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def protocol(cls, server: TmuxServer) -> TitleProtocol:
        return exercise_title_protocol(server, OLD_TITLE_FORMAT)

    @pytest.fixture(scope="class")
    @classmethod
    def consumer_script(cls) -> str:
        return CONSUMER_SCRIPT.read_text(encoding="utf-8")

    def test_should_type_the_bytes_the_consumer_script_writes_when_the_old_prefix_is_exercised(
        self, consumer_script: str
    ) -> None:
        assert_that(consumer_script).contains(f"printf '{OLD_TITLE_FORMAT}'")

    def test_should_type_the_bytes_the_consumer_script_writes_when_the_resume_title_is_exercised(
        self, consumer_script: str
    ) -> None:
        assert_that(consumer_script).contains(f"printf '{TAMED_TITLE_FORMAT}'".replace("%s", "resume claude %s"))


@dataclass(frozen=True)
class RecordedConversation:
    title_before: str
    working_before: str
    pane: PaneState
    other_pane: PaneState


class TestResumeTitle:
    @pytest.fixture(scope="class")
    @classmethod
    def recorded(cls, server: TmuxServer) -> RecordedConversation:
        pane, other_pane = (agent.new_shell_window(server, name) for name in ("typed", "other"))
        title_before = server.display("#{pane_title}", pane)
        signals = TitleSignals(server, pane, TAMED_TITLE_FORMAT)
        working = signals.send("working", lambda: marked(server, pane, "@agent_working")).working
        after = signals.send_after_a_host_agent(RESUME_SIGNAL, lambda: marked(server, pane, REMOTE_RESUME_OPTION))
        return RecordedConversation(title_before, working, after, PaneState.read(server, other_pane))

    def test_should_record_the_conversation_when_the_title_signals_resume(self, recorded: RecordedConversation) -> None:
        assert_that(recorded.pane.remote_resume).is_equal_to(REMOTE_CONVERSATION)

    def test_should_drop_the_host_conversation_when_the_title_signals_resume(
        self, recorded: RecordedConversation
    ) -> None:
        assert_that(recorded.pane.resume).is_empty()

    def test_should_keep_the_working_time_when_the_title_signals_resume(self, recorded: RecordedConversation) -> None:
        assert_that(recorded.pane.working).is_equal_to(recorded.working_before)

    def test_should_restore_the_pane_title_when_the_title_signals_resume(self, recorded: RecordedConversation) -> None:
        assert_that(recorded.pane.title).is_equal_to(recorded.title_before)

    def test_should_leave_another_pane_alone_when_the_title_signals_resume(
        self, recorded: RecordedConversation
    ) -> None:
        assert_that(recorded.other_pane.marks).is_empty()


@dataclass(frozen=True)
class CheckedConversations:
    longest: str
    rejected: tuple[str, ...]
    old_prefix: str


def conversation_after(server: TmuxServer, title_format: str, signal: str) -> str:
    pane = agent.new_shell_window(server, "typed")
    typed = back_to_back(title_format, (signal, "working"))
    server.tmux("send-keys", "-t", pane, typed, "Enter")
    if not server.wait_until(lambda: marked(server, pane, "@agent_working"), MARK_TIMEOUT):
        raise TimeoutError(f"the title after {signal} did not mark pane {pane} within {MARK_TIMEOUT} seconds")
    return server.display(f"#{{{REMOTE_RESUME_OPTION}}}", pane)


class TestCheckedResumeTitles:
    @pytest.fixture(scope="class")
    @classmethod
    def checked(cls, server: TmuxServer) -> CheckedConversations:
        return CheckedConversations(
            conversation_after(server, TAMED_TITLE_FORMAT, f"resume claude {LONGEST_ID}"),
            tuple(conversation_after(server, TAMED_TITLE_FORMAT, signal) for signal in REJECTED_RESUME_SIGNALS),
            conversation_after(server, OLD_TITLE_FORMAT, RESUME_SIGNAL),
        )

    def test_should_record_the_conversation_when_the_title_has_the_longest_id(
        self, checked: CheckedConversations
    ) -> None:
        assert_that(checked.longest).is_equal_to(f"claude {LONGEST_ID}")

    def test_should_record_no_conversation_when_the_title_is_malformed(self, checked: CheckedConversations) -> None:
        assert_that("".join(checked.rejected)).is_empty()

    def test_should_record_no_conversation_when_the_old_prefix_signals_resume(
        self, checked: CheckedConversations
    ) -> None:
        assert_that(checked.old_prefix).is_empty()


@dataclass(frozen=True)
class BackToBackSignals:
    panes: tuple[str, ...]
    working: tuple[str, ...]
    waiting: tuple[str, ...]
    remote: tuple[str, ...]
    marked: tuple[str, ...]

    @classmethod
    def read(cls, server: TmuxServer, panes: tuple[str, ...]) -> Self:
        return cls(
            panes,
            panes_marked(server, panes, "@agent_working"),
            panes_marked(server, panes, "@agent_waiting"),
            panes_marked(server, panes, REMOTE_RESUME_OPTION),
            panes_with_marks(server, panes),
        )


def signal_back_to_back(server: TmuxServer, signals: Sequence[str]) -> BackToBackSignals:
    panes = tuple(agent.new_shell_window(server, f"typed{index}") for index in range(BACK_TO_BACK_PANES))
    sentinel = agent.new_shell_window(server, "sentinel")
    fired = plugin.title_hook_fires(server) + TITLE_CHANGES_PER_SIGNAL * len(signals) * len(panes)
    typed = back_to_back(TAMED_TITLE_FORMAT, signals)
    for pane in panes:
        server.tmux("send-keys", "-t", pane, typed, "Enter")
    server.wait_until(lambda: plugin.title_hook_fires(server) >= fired, MARK_TIMEOUT)
    server.tmux("send-keys", "-t", sentinel, title_command(TAMED_TITLE_FORMAT, "working"), "Enter")
    server.wait_until(lambda: drained(server, sentinel), MARK_TIMEOUT)
    return BackToBackSignals.read(server, panes)


class TestWaitingThenWorkingSentBackToBack:
    @pytest.fixture(scope="class")
    @classmethod
    def signals(cls, server: TmuxServer) -> BackToBackSignals:
        return signal_back_to_back(server, (f"waiting {SIGNALLED_LABEL}", "working"))

    def test_should_mark_every_pane_working_when_each_pane_signals_waiting_then_working_back_to_back(
        self, signals: BackToBackSignals
    ) -> None:
        assert_that(signals.working).is_equal_to(signals.panes)

    def test_should_leave_no_pane_waiting_when_each_pane_signals_waiting_then_working_back_to_back(
        self, signals: BackToBackSignals
    ) -> None:
        assert_that(signals.waiting).is_empty()


class TestResumeThenWorkingSentBackToBack:
    @pytest.fixture(scope="class")
    @classmethod
    def signals(cls, server: TmuxServer) -> BackToBackSignals:
        return signal_back_to_back(server, (RESUME_SIGNAL, "working"))

    def test_should_mark_every_pane_working_when_each_pane_signals_resume_then_working_back_to_back(
        self, signals: BackToBackSignals
    ) -> None:
        assert_that(signals.working).is_equal_to(signals.panes)

    def test_should_record_every_conversation_when_each_pane_signals_resume_then_working_back_to_back(
        self, signals: BackToBackSignals
    ) -> None:
        assert_that(signals.remote).is_equal_to(signals.panes)


class TestWorkingThenClearSentBackToBack:
    @pytest.fixture(scope="class")
    @classmethod
    def signals(cls, server: TmuxServer) -> BackToBackSignals:
        return signal_back_to_back(server, ("working", "clear"))

    def test_should_leave_no_pane_marked_when_each_pane_signals_working_then_clear_back_to_back(
        self, signals: BackToBackSignals
    ) -> None:
        assert_that(signals.marked).is_empty()


@dataclass(frozen=True)
class Exposed:
    session_waiting: str
    session_working: str
    marks: tuple[str, ...]
    tree_line: str

    @classmethod
    def read(cls, server: TmuxServer, pane: str) -> Self:
        return cls(
            server.display("#{E:@agent_session_waiting}", pane),
            server.display("#{E:@agent_session_working}", pane),
            marks(server, pane),
            server.display(TREE_FORMAT, pane),
        )


@dataclass(frozen=True)
class ExposedOptions:
    waiting: Exposed
    working: Exposed
    ended: Exposed
    tree: str


def open_tree(server: TmuxServer, screen: Screen) -> str:
    pane = screen.shown_pane
    server.tmux("choose-tree", "-t", pane, "-F", TREE_FORMAT)
    shown = screen.wait_for_text(WAITING_STATE)
    screen.send("q")
    server.wait_until(lambda: server.display("#{pane_mode}", pane) == "")
    return shown


class TestExposedOptions:
    @pytest.fixture(scope="class")
    @classmethod
    def exposed(cls, server: TmuxServer, screen: Screen) -> ExposedOptions:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        waiting = Exposed.read(server, fake.pane)
        tree = open_tree(server, screen)
        claude_code.prompt(fake)
        working = Exposed.read(server, fake.pane)
        claude_code.end_turn_with(fake, claude_code.background_task(claude_code.SHELL))
        fake.wait_for_option("@agent_waiting")
        return ExposedOptions(waiting, working, Exposed.read(server, fake.pane), tree)

    def test_should_flag_the_session_waiting_when_a_pane_waits(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.waiting.session_waiting).is_equal_to("1")

    def test_should_not_flag_the_session_working_when_a_pane_waits(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.waiting.session_working).is_empty()

    def test_should_flag_the_session_working_when_a_pane_works(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.working.session_working).is_equal_to("1")

    def test_should_not_flag_the_session_waiting_when_a_pane_works(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.working.session_waiting).is_empty()

    def test_should_expose_the_waiting_time_as_a_pane_option_when_a_pane_waits(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.waiting.marks).contains("@agent_waiting")

    def test_should_expose_the_resume_command_as_a_pane_option_when_a_pane_waits(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.waiting.marks).contains("@agent_resume")

    def test_should_expose_the_working_time_as_a_pane_option_when_a_pane_works(self, exposed: ExposedOptions) -> None:
        assert_that(exposed.working.marks).contains("@agent_working")

    def test_should_expose_the_background_work_as_a_pane_option_when_a_turn_ends_with_a_shell_running(
        self, exposed: ExposedOptions
    ) -> None:
        assert_that(exposed.ended.marks).contains(agent.BACKGROUND)

    def test_should_expand_the_tree_format_to_the_waiting_state_when_display_message_prints_a_waiting_pane(
        self, exposed: ExposedOptions
    ) -> None:
        assert_that(exposed.waiting.tree_line).contains(WAITING_STATE)

    def test_should_expand_the_tree_format_to_the_working_state_when_display_message_prints_a_working_pane(
        self, exposed: ExposedOptions
    ) -> None:
        assert_that(exposed.working.tree_line).contains(WORKING_STATE)

    def test_should_show_the_waiting_state_when_choose_tree_draws_the_tree_format(
        self, exposed: ExposedOptions
    ) -> None:
        assert_that(exposed.tree).contains(WAITING_STATE)

    def test_should_show_the_waiting_session_when_choose_tree_draws_the_tree_format(
        self, exposed: ExposedOptions
    ) -> None:
        assert_that(exposed.tree).contains(SESSION_LINE)
