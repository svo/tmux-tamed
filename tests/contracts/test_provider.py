import shlex
from collections.abc import Callable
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


def marked(server: TmuxServer, pane: str, mark: str) -> bool:
    return server.display(f"#{{{mark}}}", pane) != ""


def marks(server: TmuxServer, pane: str) -> tuple[str, ...]:
    lines = server.tmux("show-options", "-p", "-t", pane).splitlines()
    return tuple(line.split(" ", 1)[0] for line in lines if line.startswith(MARK_PREFIX))


def title_command(title_format: str, signal: str) -> str:
    return f"printf '{title_format}' {shlex.quote(signal)}"


@dataclass(frozen=True)
class PaneState:
    waiting: str
    working: str
    label: str
    marks: tuple[str, ...]
    title: str

    @classmethod
    def read(cls, server: TmuxServer, pane: str) -> Self:
        return cls(
            server.display("#{@agent_waiting}", pane),
            server.display("#{@agent_working}", pane),
            server.display("#{@agent_label}", pane),
            marks(server, pane),
            server.display("#{pane_title}", pane),
        )


@dataclass(frozen=True)
class TitleSignals:
    server: TmuxServer
    pane: str
    title_format: str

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
    after_waiting = signals.send(f"waiting {SIGNALLED_LABEL}", lambda: marked(server, pane, "@agent_waiting"))
    after_working = signals.send("working", lambda: marked(server, pane, "@agent_working"))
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
        return ExposedOptions(waiting, Exposed.read(server, fake.pane), tree)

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
