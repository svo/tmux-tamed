import time
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WAITING_WINDOW, WINDOW, FakeAgent
from tests.support.screen import GRACE, STATUS_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

QUIET_TIMEOUT = 25.0
SHORT_QUIET_SECONDS = 3
LEADING_ZERO_QUIET = "08"
WATCH_TIMEOUT = 10.0
QUIET_CHECK_TIMEOUT = 15.0
REACTION_TIMEOUT = 5.0
OBSERVE = "observe"


@dataclass(frozen=True)
class Quiet:
    last_output: str
    working_after_output: str
    silence: float
    waiting: str
    working: str
    label: str
    screen: str
    bells: int
    status: str


def wait_for_silence(fake: FakeAgent, last_output: str) -> float:
    fake.server.wait_until(lambda: fake.option("@agent_working") == "", QUIET_TIMEOUT)
    return time.time() - int(last_output)


class TestQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer, screen: Screen) -> Quiet:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.prompt(fake)
        last_output = fake.print_and_wait()
        working_after_output = fake.option("@agent_working")
        silence = wait_for_silence(fake, last_output)
        waiting = fake.option("@agent_waiting")
        working = fake.option("@agent_working")
        label = fake.option("@agent_label")
        shown = screen.wait_for_text(plugin.MESSAGE_MARK, GRACE)
        bells = screen.wait_for_bells(1, GRACE)
        status = screen.wait_for_text(WAITING_WINDOW, STATUS_TIMEOUT)
        return Quiet(last_output, working_after_output, silence, waiting, working, label, shown, bells, status)

    def test_should_keep_the_pane_working_when_the_agent_has_just_printed(self, quiet: Quiet) -> None:
        assert_that(quiet.working_after_output).matches(EPOCH)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.waiting).is_equal_to(quiet.last_output)

    def test_should_stop_working_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.working).is_empty()

    def test_should_leave_the_label_empty_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.label).is_empty()

    def test_should_wait_the_full_quiet_period_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.silence).is_greater_than_or_equal_to(plugin.QUIET_SECONDS)

    def test_should_show_no_message_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.screen).does_not_contain(plugin.MESSAGE_MARK)

    def test_should_ring_no_bell_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.bells).is_equal_to(0)

    def test_should_show_the_waiting_suffix_in_the_window_name_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.status).contains(WAITING_WINDOW)

    def test_should_list_the_session_in_the_status_line_when_the_output_stops(self, quiet: Quiet) -> None:
        assert_that(quiet.status).contains(plugin.WAITING_SESSION)


@dataclass(frozen=True)
class WentQuiet:
    last_output: str
    silence: float
    waiting: str
    working: str


def go_quiet(server: TmuxServer) -> WentQuiet:
    fake = agent.start_in_window(server, WINDOW)
    claude_code.prompt(fake)
    last_output = fake.print_and_wait()
    silence = wait_for_silence(fake, last_output)
    return WentQuiet(last_output, silence, fake.option("@agent_waiting"), fake.option("@agent_working"))


def go_quiet_after_setting(server: TmuxServer, *arguments: str) -> WentQuiet:
    server.wait_until(lambda: plugin.watch_hooks(server) > 0, WATCH_TIMEOUT)
    server.tmux("set-option", *arguments)
    return go_quiet(server)


class ShortQuietBehaviour:
    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_shorter_quiet_period_passes(
        self, short_quiet: WentQuiet
    ) -> None:
        assert_that(short_quiet.waiting).is_equal_to(short_quiet.last_output)

    def test_should_stop_working_when_the_shorter_quiet_period_passes(self, short_quiet: WentQuiet) -> None:
        assert_that(short_quiet.working).is_empty()

    def test_should_wait_the_full_shorter_quiet_period_when_tamed_quiet_is_set(self, short_quiet: WentQuiet) -> None:
        assert_that(short_quiet.silence).is_greater_than_or_equal_to(SHORT_QUIET_SECONDS)

    def test_should_mark_the_pane_before_the_default_quiet_period_when_tamed_quiet_is_shorter(
        self, short_quiet: WentQuiet
    ) -> None:
        assert_that(short_quiet.silence).is_less_than(plugin.QUIET_SECONDS)


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestShortQuiet(ShortQuietBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def short_quiet(cls, server: TmuxServer) -> WentQuiet:
        return go_quiet(server)


@dataclass(frozen=True)
class QuietWithoutOutput:
    last_output: str
    started: str
    silence: float
    waiting: str
    working: str


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestQuietWithoutOutput:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer) -> QuietWithoutOutput:
        fake = agent.start_in_window(server, WINDOW)
        started = claude_code.prompt(fake)
        silence = wait_for_silence(fake, started)
        return QuietWithoutOutput(
            fake.option("pane_last_output_time"),
            started,
            silence,
            fake.option("@agent_waiting"),
            fake.option("@agent_working"),
        )

    def test_should_have_no_output_time_when_the_agent_has_never_printed(self, quiet: QuietWithoutOutput) -> None:
        assert_that(quiet.last_output).is_empty()

    def test_should_mark_the_pane_waiting_from_the_start_of_its_work_when_it_has_never_printed(
        self, quiet: QuietWithoutOutput
    ) -> None:
        assert_that(quiet.waiting).is_equal_to(quiet.started)

    def test_should_stop_working_when_a_pane_that_has_never_printed_stays_quiet(
        self, quiet: QuietWithoutOutput
    ) -> None:
        assert_that(quiet.working).is_empty()

    def test_should_wait_the_full_quiet_period_when_the_pane_has_never_printed(self, quiet: QuietWithoutOutput) -> None:
        assert_that(quiet.silence).is_greater_than_or_equal_to(SHORT_QUIET_SECONDS)


@dataclass(frozen=True)
class ClearedWhileQuiet:
    held: bool
    cleared: dict[str, str]
    remaining: dict[str, str]


def cleared_while_the_quiet_check_marks_the_pane(server: TmuxServer) -> ClearedWhileQuiet:
    fake = agent.start_in_window(server, WINDOW)
    server.hold_wake()
    claude_code.prompt(fake)
    with server.wake_held(QUIET_CHECK_TIMEOUT) as held:
        fake.hook("SessionEnd", "clear")
        server.wait_until(lambda: fake.marks() == {}, REACTION_TIMEOUT)
        cleared = fake.marks()
    server.wait_until(lambda: plugin.pids_running(server, OBSERVE) == [], REACTION_TIMEOUT)
    return ClearedWhileQuiet(held, cleared, fake.marks())


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestClearedWhileTheQuietCheckMarksThePane:
    @pytest.fixture(scope="class")
    @classmethod
    def cleared(cls, server: TmuxServer) -> ClearedWhileQuiet:
        return cleared_while_the_quiet_check_marks_the_pane(server)

    def test_should_hold_the_quiet_check_at_its_look_for_a_wake_when_the_working_pane_goes_quiet(
        self, cleared: ClearedWhileQuiet
    ) -> None:
        assert_that(cleared.held).is_true()

    def test_should_forget_the_pane_when_the_session_ends_while_the_quiet_check_waits_for_the_wake(
        self, cleared: ClearedWhileQuiet
    ) -> None:
        assert_that(cleared.cleared).is_empty()

    def test_should_leave_the_pane_unmarked_when_the_session_ends_while_the_quiet_check_marks_the_pane(
        self, cleared: ClearedWhileQuiet
    ) -> None:
        assert_that(cleared.remaining).is_empty()


@pytest.mark.server_without(*tmux.MACOS_ONLY_COMMANDS)
@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestShortQuietWithoutSysctl(ShortQuietBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def short_quiet(cls, server: TmuxServer) -> WentQuiet:
        return go_quiet(server)

    def test_should_find_no_sysctl_when_the_server_leaves_out_the_macos_only_commands(self, server: TmuxServer) -> None:
        assert_that(server.finds("sysctl")).is_false()


@pytest.mark.loaded_through_link
@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET_SECONDS}")
class TestShortQuietThroughALinkWithCharactersShAndTmuxReadSpecially(ShortQuietBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def short_quiet(cls, server: TmuxServer) -> WentQuiet:
        return go_quiet(server)

    def test_should_run_the_core_through_the_link_when_the_plugin_folder_name_has_characters_sh_and_tmux_read_specially(
        self, server: TmuxServer
    ) -> None:
        assert_that(server.global_option("@tamed_command")).is_equal_to(str(plugin.through_link(server, plugin.SCRIPT)))

    def test_should_source_the_configuration_when_the_plugin_folder_name_has_characters_of_a_glob_pattern(
        self, server: TmuxServer
    ) -> None:
        assert_that(server.global_option("@agent_status_right")).is_not_empty()


class TestQuietShortenedAfterLoading(ShortQuietBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def short_quiet(cls, server: TmuxServer) -> WentQuiet:
        return go_quiet_after_setting(server, "-g", "@tamed_quiet", str(SHORT_QUIET_SECONDS))


class DefaultQuietAfterLoadingBehaviour:
    def test_should_mark_the_pane_waiting_from_its_last_output_when_the_default_quiet_period_passes(
        self, default_quiet: WentQuiet
    ) -> None:
        assert_that(default_quiet.waiting).is_equal_to(default_quiet.last_output)

    def test_should_stop_working_when_the_default_quiet_period_passes(self, default_quiet: WentQuiet) -> None:
        assert_that(default_quiet.working).is_empty()

    def test_should_wait_the_full_default_quiet_period_when_tamed_quiet_holds_no_valid_period_after_loading(
        self, default_quiet: WentQuiet
    ) -> None:
        assert_that(default_quiet.silence).is_greater_than_or_equal_to(plugin.QUIET_SECONDS)


class TestQuietUnsetAfterLoading(DefaultQuietAfterLoadingBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def default_quiet(cls, server: TmuxServer) -> WentQuiet:
        return go_quiet_after_setting(server, "-gu", "@tamed_quiet")


class TestQuietWithALeadingZeroAfterLoading(DefaultQuietAfterLoadingBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def default_quiet(cls, server: TmuxServer) -> WentQuiet:
        return go_quiet_after_setting(server, "-g", "@tamed_quiet", LEADING_ZERO_QUIET)
