import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import WAITING_WINDOW, WINDOW
from tests.support.screen import BLACK_TEXT, LIGHT_BACKGROUND, STATUS_TIMEOUT, Screen, foreground_before
from tests.support.tmux import TmuxServer

EXPOSED_STATUS_PART = "#{E:@agent_status_right}"
COMPACT_STATUS_PART = "#{E:@agent_status_right_compact}"
COMPACT_BELOW = "100"
NAMES_ROOM = "60"
WHOLE_ROOM_FROM = "160"
NAME_SEPARATOR = " · "
WAITING_NAMES_FORMAT = f"#{{s/· $//:#{{S:#{{?#{{E:@agent_session_waiting}},#{{q/h:session_name}}{NAME_SEPARATOR},}}}}}}"
ROOM_FOR_NAMES = (
    f"#{{?#{{e|<:#{{client_width}},{WHOLE_ROOM_FROM}}},#{{e|-:#{{client_width}},{COMPACT_BELOW}}},{NAMES_ROOM}}}"
)
COMPACT_WHEN = f"#{{e|>:#{{w:{WAITING_NAMES_FORMAT}}},{ROOM_FOR_NAMES}}}"
STATUS_PART = f"#{{?{COMPACT_WHEN},{COMPACT_STATUS_PART},{EXPOSED_STATUS_PART}}}"
WAITING_COUNT_FORMAT = "#{E:@agent_waiting_count}"
TREE_FORMAT = "#{E:@agent_session_tree_format}"
NEXT_COMMAND = "#{q:@tamed_command} next "
MENU_COMMAND = "#{q:@tamed_command} sessions "
CORE_COMMAND = "#{q:@tamed_command} "
DEFAULT_QUIET = "15"
WIDE_ENOUGH = "120"
PREVIOUS_WINDOW_STATUS = "#I:#W#{E:@agent_window_suffix}#{?window_flags,#{window_flags}, }"
PREVIOUS_STATUS_RIGHT = (
    "#{?#{S:#{E:@agent_session_waiting}},#[fg=themeblack#,bg=darkorange] waiting: "
    "#{S:#{?#{E:@agent_session_waiting},#{q/h:session_name} ,}}#[default] ,}"
    "#{?#{E:@agent_working_count},#{E:@agent_working_count} working ,}"
    '#{?window_bigger,[#{window_offset_x}#,#{window_offset_y}] ,}#{?pane_title,"#{=21:pane_title}" ,}%H:%M %d-%b-%y'
)
WORKING_WINDOW = "busy"
WORKING_COUNT = "1 working"
REFERENCE_LEFT = "[MAIN] "
CLOCK = re.compile(r"\d\d:\d\d \d\d-\w+-\d\d$")
SESSION_PREFIX = "<s>"
WINDOW_PREFIX = "<w>"
PANE_PREFIX = "<p>"
TREE_WINDOW = "home"
STYLED_WINDOW = "sty#[fg=red]le"
STYLED_SESSION = "gr#[fg=red]oup"
MIRROR_SESSION = "mirror"
GROUPED = "(group "
STYLED_WINDOW_ROW = "0: style*"
STYLED_GROUP = "(group group: group,mirror)"
STYLED_SESSION_ROW = "group: 1 windows"
STYLED_WINDOW_LIST = "0:style*"
NEXT_KEY = "N"
MENU_KEY = "G"
CHANGED_QUIET = "7"
LEADING_ZERO_QUIET = "08"
USER_STATUS_RIGHT = "#H %H:%M"
USER_LENGTH = "150"
NARROW = "30"
USER_WINDOW_STATUS = "#{window_name}/#W"
USER_CURRENT_WINDOW_STATUS = "#I*"
USER_BINDING = "display-message mine"
USER_STATUS_WITH_WAITING_SESSIONS = "#{?#{E:@agent_session_waiting},W ,}%H:%M"
USER_WINDOW_STATUS_WITH_SUFFIX = "#{E:@agent_window_suffix} #I:#W"
INVALID_OPTION = "invalid option"
SEMICOLON = ";"
NEXT_KEY_ENDING_IN_A_SEMICOLON = "M-;"
STATUS_RIGHT_ENDING_IN_A_SEMICOLON = "%H:%M;"
WINDOW_STATUS_ENDING_IN_A_SEMICOLON = "#I:#W;"
REJECTED_KEY = "Ctrl-s"
WAITING_SESSIONS = ("customer-portal", "api-gateway")
WAITING_NAMES = f"waiting: customer-portal{NAME_SEPARATOR}api-gateway "
BUILD_SESSION = "build"
SPLIT = "split"
SHELL_WINDOW = "shell"
LOGS_WINDOW = "logs"
WINDOW_LIST = "0:shell* 1:logs"
PANE_TITLE = "notes"
NARROW_CLIENT = "80"
WIDE_CLIENT = "140"
JUST_NARROWER = "99"
WIDE_ENOUGH_FOR_THE_NAMES = "130"
TWO_WORKING = "2 working"
THREE_WAITING = " 3 waiting "
COUNTS = " 3 waiting  2 working "
ORANGE = "#[fg=black,bg=darkorange]"
COMPACT_COUNTS = f"{ORANGE} 3 waiting #[default] 2 working "
WAITING = "waiting"
WORKING = "working"
WATCH_TIMEOUT = 10.0
SHORT_QUIET = "3"
QUIET_TIMEOUT = 15.0
WIDE_SCREEN = tmux.WIDTH
LONG_NAMED_SESSIONS = (
    "customer-portal-dashboard",
    "payment-settlement-worker",
    "inventory-stock-scheduler",
    "analytics-pipeline-runner",
)
FOUR_WAITING = " 4 waiting "
NAMES_AT_THE_ROOM = ("customer-portal-dashboard", "zürich-payment-settlement-tasks")
NAME_PAST_THE_ROOM = "customer-portal-dashboards"
TWO_WAITING = " 2 waiting "
NAMES_LABEL = "waiting:"
LONG_PANE_TITLE = "Fix the status layout"
CROWDED_CLIENT = "120"
ROOM_BESIDE_THE_NAMES = "160"
JUST_SHORT_OF_THE_ROOM = "159"
UNHURRIED_QUIET = "600"
SESSION_NAMED_WITH_A_SPACE = "api docs"
SESSIONS_NAMED_BY_ITS_WORDS = ("api", "docs")
HOME_WITH_A_SPACE = "home with a space"
ONE_WAITING = " 1 waiting "


def quoted(value: str) -> str:
    return "'" + value + "'"


@dataclass(frozen=True)
class Formats:
    status_right: str
    window_status_format: str
    window_status_current_format: str
    status_right_length: str

    @classmethod
    def read(cls, server: TmuxServer) -> Self:
        return cls(
            server.global_option("status-right"),
            server.global_option("window-status-format"),
            server.global_option("window-status-current-format"),
            server.global_option("status-right-length"),
        )


@dataclass(frozen=True)
class Keys:
    next_key: str
    menu_key: str
    session_tree_key: str
    window_tree_key: str
    every_key: str

    @classmethod
    def read(cls, server: TmuxServer, next_key: str = "a", menu_key: str = "S") -> Self:
        return cls(
            server.binding(next_key),
            server.binding(menu_key),
            server.binding("s"),
            server.binding("w"),
            server.bindings(),
        )


@dataclass(frozen=True)
class Loaded:
    messages: str
    quiet: str
    keys: Keys
    formats: Formats
    tmux_status_right: str

    @classmethod
    def read(cls, server: TmuxServer) -> Self:
        return cls(
            server.tmux("show-messages"),
            server.global_option("@tamed_quiet"),
            Keys.read(server),
            Formats.read(server),
            server.default_option("status-right"),
        )


class TestDefaultOptions:
    @pytest.fixture(scope="class")
    @classmethod
    def loaded(cls, server: TmuxServer) -> Loaded:
        return Loaded.read(server)

    def test_should_write_back_the_default_quiet_period_when_tamed_quiet_is_unset(self, loaded: Loaded) -> None:
        assert_that(loaded.quiet).is_equal_to(DEFAULT_QUIET)

    def test_should_bind_a_to_the_next_waiting_agent_when_tamed_next_key_is_unset(self, loaded: Loaded) -> None:
        assert_that(loaded.keys.next_key).contains(NEXT_COMMAND)

    def test_should_bind_capital_s_to_the_sessions_menu_when_tamed_menu_key_is_unset(self, loaded: Loaded) -> None:
        assert_that(loaded.keys.menu_key).contains(MENU_COMMAND)

    def test_should_bind_s_to_the_agent_session_tree_when_tamed_trees_is_unset(self, loaded: Loaded) -> None:
        assert_that(loaded.keys.session_tree_key).contains(TREE_FORMAT)

    def test_should_bind_w_to_the_agent_window_tree_when_tamed_trees_is_unset(self, loaded: Loaded) -> None:
        assert_that(loaded.keys.window_tree_key).contains(TREE_FORMAT)

    def test_should_put_tamed_in_front_of_the_default_status_right_when_tamed_status_is_unset(
        self, loaded: Loaded
    ) -> None:
        assert_that(loaded.formats.status_right).is_equal_to(STATUS_PART + loaded.tmux_status_right)

    def test_should_keep_the_previous_window_status_format_when_tamed_window_names_is_unset(
        self, loaded: Loaded
    ) -> None:
        assert_that(loaded.formats.window_status_format).is_equal_to(PREVIOUS_WINDOW_STATUS)

    def test_should_keep_the_previous_current_window_status_format_when_tamed_window_names_is_unset(
        self, loaded: Loaded
    ) -> None:
        assert_that(loaded.formats.window_status_current_format).is_equal_to(PREVIOUS_WINDOW_STATUS)

    def test_should_widen_status_right_when_it_is_narrower_than_tamed_needs(self, loaded: Loaded) -> None:
        assert_that(loaded.formats.status_right_length).is_equal_to(WIDE_ENOUGH)

    def test_should_log_no_invalid_option_when_the_tamed_options_are_unset(self, loaded: Loaded) -> None:
        assert_that(loaded.messages).does_not_contain(INVALID_OPTION)


@dataclass(frozen=True)
class Rendered:
    shown: str
    previous: str

    def without_left_and_clock(self, line: str) -> str:
        return CLOCK.sub("", line[len(REFERENCE_LEFT) :])


def wait_for_both_agents(screen: Screen) -> str:
    def both_shown(capture: str) -> bool:
        return plugin.WAITING_SESSION in capture and WORKING_COUNT in capture and WAITING_WINDOW in capture

    return screen.wait_for_capture(both_shown, STATUS_TIMEOUT).rsplit("\n", 1)[-1]


def render_previous_formats(server: TmuxServer, screen: Screen) -> str:
    server.tmux(
        *("set-option", "-g", "status-right", PREVIOUS_STATUS_RIGHT, ";"),
        *("set-option", "-g", "window-status-format", PREVIOUS_WINDOW_STATUS, ";"),
        *("set-option", "-g", "window-status-current-format", PREVIOUS_WINDOW_STATUS, ";"),
        *("set-option", "-g", "status-left", REFERENCE_LEFT),
    )
    return screen.wait_for_text(REFERENCE_LEFT, STATUS_TIMEOUT).rsplit("\n", 1)[-1]


class TestDefaultFormatsOnScreen:
    @pytest.fixture(scope="class")
    @classmethod
    def rendered(cls, server: TmuxServer, screen: Screen) -> Rendered:
        waiting = agent.start_in_window(server, WINDOW)
        claude_code.start_session(waiting)
        working = agent.start_in_window(server, WORKING_WINDOW)
        claude_code.prompt(working)
        shown = wait_for_both_agents(screen)
        return Rendered(shown, render_previous_formats(server, screen))

    def test_should_render_the_status_line_as_the_previous_formats_did_when_tmux_defaults_are_kept(
        self, rendered: Rendered
    ) -> None:
        assert_that(rendered.without_left_and_clock(rendered.shown)).is_equal_to(
            rendered.without_left_and_clock(rendered.previous)
        )

    def test_should_list_the_waiting_session_in_the_status_line_when_tmux_defaults_are_kept(
        self, rendered: Rendered
    ) -> None:
        assert_that(rendered.shown).contains(plugin.WAITING_SESSION)

    def test_should_count_the_working_agent_in_the_status_line_when_tmux_defaults_are_kept(
        self, rendered: Rendered
    ) -> None:
        assert_that(rendered.shown).contains(WORKING_COUNT)

    def test_should_show_the_waiting_suffix_in_the_window_name_when_tmux_defaults_are_kept(
        self, rendered: Rendered
    ) -> None:
        assert_that(rendered.shown).contains(WAITING_WINDOW)


def last_line(capture: str) -> str:
    return capture.rsplit("\n", 1)[-1]


def drawn_at(width: str, text: str) -> Callable[[str], bool]:
    def drawn(capture: str) -> bool:
        line = last_line(capture)
        return len(line) == int(width) and text in line

    return drawn


def drawn_line(screen: Screen, width: str, text: str = "") -> str:
    return last_line(screen.wait_for_capture(drawn_at(width, text), STATUS_TIMEOUT))


def status_line_at(screen: Screen, width: str, text: str = "") -> str:
    screen.resize(width)
    return drawn_line(screen, width, text)


def in_main(target: str) -> str:
    return f"{tmux.SESSION}:{target}"


def lay_out_the_main_session(server: TmuxServer) -> None:
    server.tmux("rename-window", "-t", in_main("0"), SHELL_WINDOW)
    server.tmux("new-window", "-d", "-t", in_main(""), "-n", LOGS_WINDOW)
    server.tmux("select-pane", "-t", in_main("0"), "-T", PANE_TITLE)


def start_two_working_agents(server: TmuxServer) -> None:
    first = agent.start_in_session(server, BUILD_SESSION)
    second = agent.start_in_split(server, first.pane, f"{BUILD_SESSION}-{SPLIT}")
    for fake in (first, second):
        claude_code.prompt(fake)


def start_three_waiting_agents_in_two_sessions(server: TmuxServer) -> None:
    portal_session, gateway_session = WAITING_SESSIONS
    portal = agent.start_in_session(server, portal_session)
    beside = agent.start_in_split(server, portal.pane, f"{portal_session}-{SPLIT}")
    gateway = agent.start_in_session(server, gateway_session)
    server.tmux("link-window", "-d", "-s", gateway.window, "-t", f"{portal_session}:")
    for fake in (portal, beside, gateway):
        claude_code.start_session(fake)


@dataclass(frozen=True)
class NarrowStatus:
    idle: str
    working_only: str
    narrow: str
    exposed: str
    compact: str
    waiting_count: str
    just_narrower: str
    beside_the_names: str


class TestStatusLineOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def narrowed(cls, server: TmuxServer, screen: Screen) -> NarrowStatus:
        lay_out_the_main_session(server)
        idle = status_line_at(screen, NARROW_CLIENT, WINDOW_LIST)
        start_two_working_agents(server)
        working_only = status_line_at(screen, NARROW_CLIENT, TWO_WORKING)
        start_three_waiting_agents_in_two_sessions(server)
        narrow = status_line_at(screen, NARROW_CLIENT, COUNTS)
        return NarrowStatus(
            idle,
            working_only,
            narrow,
            server.expand(EXPOSED_STATUS_PART),
            server.expand(COMPACT_STATUS_PART),
            server.display(WAITING_COUNT_FORMAT),
            status_line_at(screen, JUST_NARROWER),
            status_line_at(screen, WIDE_ENOUGH_FOR_THE_NAMES),
        )

    def test_should_show_nothing_of_tamed_when_no_agent_waits_or_works_on_a_narrow_client(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.idle).does_not_contain(WAITING, WORKING)

    def test_should_show_no_waiting_count_when_agents_only_work_on_a_narrow_client(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.working_only).does_not_contain(WAITING)

    def test_should_show_the_number_of_waiting_agents_when_the_client_is_narrower_than_100_columns(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.narrow).contains(THREE_WAITING)

    def test_should_follow_the_waiting_count_with_the_working_count_when_the_client_is_narrower_than_100_columns(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.narrow).contains(COUNTS)

    def test_should_name_no_waiting_session_when_the_client_is_narrower_than_100_columns(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.narrow).does_not_contain(*WAITING_SESSIONS)

    def test_should_keep_the_whole_window_list_when_the_client_is_narrower_than_100_columns(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.narrow).contains(WINDOW_LIST)

    def test_should_show_the_number_of_waiting_agents_when_the_client_is_99_columns_wide(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.just_narrower).contains(THREE_WAITING)

    def test_should_list_the_waiting_sessions_when_the_client_is_100_columns_wider_than_their_names(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.beside_the_names).contains(WAITING_NAMES)

    def test_should_still_list_every_waiting_session_in_agent_status_right_when_the_client_is_narrow(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.exposed).contains(WAITING_NAMES)

    def test_should_count_in_black_on_orange_in_agent_status_right_compact_when_agents_wait_and_work(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.compact).is_equal_to(COMPACT_COUNTS)

    def test_should_count_each_waiting_agent_once_in_agent_waiting_count_when_a_waiting_window_is_linked(
        self, narrowed: NarrowStatus
    ) -> None:
        assert_that(narrowed.waiting_count).is_equal_to("3")


@dataclass(frozen=True)
class LightStatus:
    names: str
    counts: str


def styled_status_line(screen: Screen, width: str, text: str) -> str:
    status_line_at(screen, width, text)
    return last_line(screen.styled_capture())


@pytest.mark.server_settings(LIGHT_BACKGROUND)
class TestStatusLineOnALightBackground:
    @pytest.fixture(scope="class")
    @classmethod
    def light(cls, server: TmuxServer, screen: Screen) -> LightStatus:
        claude_code.start_session(agent.start_in_window(server, WINDOW))
        names = styled_status_line(screen, WIDE_CLIENT, NAMES_LABEL)
        return LightStatus(names, styled_status_line(screen, NARROW_CLIENT, ONE_WAITING))

    def test_should_write_the_waiting_names_in_black_when_the_terminal_background_is_light(
        self, light: LightStatus
    ) -> None:
        assert_that(foreground_before(light.names, NAMES_LABEL)).is_equal_to(BLACK_TEXT)

    def test_should_write_the_waiting_count_in_black_when_the_terminal_background_is_light_on_a_narrow_client(
        self, light: LightStatus
    ) -> None:
        assert_that(foreground_before(light.counts, ONE_WAITING)).is_equal_to(BLACK_TEXT)


@dataclass(frozen=True)
class TwoClients:
    wide: str
    narrow: str


class TestStatusLineOnAWideAndANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def drawn(cls, request: pytest.FixtureRequest, server: TmuxServer, screen: Screen) -> TwoClients:
        other = Screen.attach(server)
        request.addfinalizer(other.kill)
        lay_out_the_main_session(server)
        start_three_waiting_agents_in_two_sessions(server)
        screen.resize(WIDE_CLIENT)
        other.resize(NARROW_CLIENT)
        return TwoClients(
            drawn_line(screen, WIDE_CLIENT, WAITING_NAMES),
            drawn_line(other, NARROW_CLIENT, THREE_WAITING),
        )

    def test_should_list_the_waiting_sessions_on_the_wide_client_when_a_narrow_client_shows_the_same_window(
        self, drawn: TwoClients
    ) -> None:
        assert_that(drawn.wide).contains(WAITING_NAMES)

    def test_should_show_the_number_of_waiting_agents_on_the_narrow_client_when_a_wide_client_shows_the_same_window(
        self, drawn: TwoClients
    ) -> None:
        assert_that(drawn.narrow).contains(THREE_WAITING)


def listed(names: tuple[str, ...]) -> str:
    return f"{NAMES_LABEL} {NAME_SEPARATOR.join(names)} "


def start_waiting_sessions(server: TmuxServer, names: tuple[str, ...]) -> None:
    for name in names:
        claude_code.start_session(agent.start_in_session(server, name))


@dataclass(frozen=True)
class LongNames:
    shown: str
    exposed: str


class TestStatusLineWithLongNamedSessionsWaiting:
    @pytest.fixture(scope="class")
    @classmethod
    def drawn(cls, server: TmuxServer, screen: Screen) -> LongNames:
        lay_out_the_main_session(server)
        claude_code.prompt(agent.start_in_session(server, BUILD_SESSION))
        start_waiting_sessions(server, LONG_NAMED_SESSIONS)
        return LongNames(drawn_line(screen, WIDE_SCREEN, FOUR_WAITING), server.expand(EXPOSED_STATUS_PART))

    def test_should_keep_the_clock_at_the_end_of_the_status_line_when_long_named_sessions_wait_on_a_wide_client(
        self, drawn: LongNames
    ) -> None:
        assert_that(drawn.shown).matches(CLOCK.pattern)

    def test_should_keep_the_whole_working_count_when_long_named_sessions_wait_on_a_wide_client(
        self, drawn: LongNames
    ) -> None:
        assert_that(drawn.shown).contains(f" {WORKING_COUNT} ")

    def test_should_show_the_number_of_waiting_agents_when_long_named_sessions_wait_on_a_wide_client(
        self, drawn: LongNames
    ) -> None:
        assert_that(drawn.shown).contains(FOUR_WAITING)

    def test_should_name_no_waiting_session_when_long_named_sessions_wait_on_a_wide_client(
        self, drawn: LongNames
    ) -> None:
        assert_that(drawn.shown).does_not_contain(NAMES_LABEL)

    def test_should_keep_the_whole_window_list_when_long_named_sessions_wait_on_a_wide_client(
        self, drawn: LongNames
    ) -> None:
        assert_that(drawn.shown).contains(WINDOW_LIST)

    def test_should_still_list_every_waiting_session_in_agent_status_right_when_long_named_sessions_wait(
        self, drawn: LongNames
    ) -> None:
        assert_that(drawn.exposed).contains(listed(LONG_NAMED_SESSIONS))


@dataclass(frozen=True)
class NamesAtTheRoom:
    filling: str
    past: str


class TestStatusLineWithWaitingNamesAtTheRoomForThem:
    @pytest.fixture(scope="class")
    @classmethod
    def drawn(cls, server: TmuxServer, screen: Screen) -> NamesAtTheRoom:
        lay_out_the_main_session(server)
        start_waiting_sessions(server, NAMES_AT_THE_ROOM)
        filling = drawn_line(screen, WIDE_SCREEN, NAMES_AT_THE_ROOM[-1])
        server.tmux("rename-session", "-t", NAMES_AT_THE_ROOM[0], NAME_PAST_THE_ROOM)
        return NamesAtTheRoom(filling, drawn_line(screen, WIDE_SCREEN, TWO_WAITING))

    def test_should_list_the_waiting_sessions_when_their_names_take_60_columns_on_a_wide_client(
        self, drawn: NamesAtTheRoom
    ) -> None:
        assert_that(drawn.filling).contains(listed(NAMES_AT_THE_ROOM))

    def test_should_show_the_number_of_waiting_agents_when_their_names_take_61_columns_on_a_wide_client(
        self, drawn: NamesAtTheRoom
    ) -> None:
        assert_that(drawn.past).contains(TWO_WAITING)


@dataclass(frozen=True)
class CrowdedNames:
    roomy: str
    crowded: str
    just_short: str


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestStatusLineWithWaitingNamesOnAClientShortOfRoomForThem:
    @pytest.fixture(scope="class")
    @classmethod
    def drawn(cls, server: TmuxServer, screen: Screen) -> CrowdedNames:
        lay_out_the_main_session(server)
        server.tmux("select-pane", "-t", in_main("0"), "-T", LONG_PANE_TITLE)
        claude_code.prompt(agent.start_in_session(server, BUILD_SESSION))
        start_waiting_sessions(server, NAMES_AT_THE_ROOM)
        return CrowdedNames(
            status_line_at(screen, ROOM_BESIDE_THE_NAMES, NAMES_AT_THE_ROOM[-1]),
            status_line_at(screen, CROWDED_CLIENT, TWO_WAITING),
            status_line_at(screen, JUST_SHORT_OF_THE_ROOM, TWO_WAITING),
        )

    def test_should_show_the_number_of_waiting_agents_when_their_names_leave_less_than_100_columns_beside_them(
        self, drawn: CrowdedNames
    ) -> None:
        assert_that(drawn.crowded).contains(TWO_WAITING)

    def test_should_keep_the_whole_window_list_when_the_waiting_names_leave_less_than_100_columns_beside_them(
        self, drawn: CrowdedNames
    ) -> None:
        assert_that(drawn.crowded).contains(WINDOW_LIST)

    def test_should_keep_the_whole_working_count_when_the_waiting_names_leave_less_than_100_columns_beside_them(
        self, drawn: CrowdedNames
    ) -> None:
        assert_that(drawn.crowded).contains(f" {WORKING_COUNT} ")

    def test_should_keep_the_clock_at_the_end_when_the_waiting_names_leave_less_than_100_columns_beside_them(
        self, drawn: CrowdedNames
    ) -> None:
        assert_that(drawn.crowded).matches(CLOCK.pattern)

    def test_should_list_the_waiting_sessions_when_their_names_leave_100_columns_of_the_client_beside_them(
        self, drawn: CrowdedNames
    ) -> None:
        assert_that(drawn.roomy).contains(listed(NAMES_AT_THE_ROOM))

    def test_should_show_the_number_of_waiting_agents_when_their_names_leave_99_columns_of_the_client_beside_them(
        self, drawn: CrowdedNames
    ) -> None:
        assert_that(drawn.just_short).contains(TWO_WAITING)


@dataclass(frozen=True)
class SpacedName:
    one: str
    two: str
    exposed_one: str
    exposed_two: str


def without_clock(line: str) -> str:
    return CLOCK.sub("", line)


class TestStatusLineWithASessionNameHoldingASpace:
    @pytest.fixture(scope="class")
    @classmethod
    def drawn(cls, server: TmuxServer, screen: Screen) -> SpacedName:
        lay_out_the_main_session(server)
        start_waiting_sessions(server, SESSIONS_NAMED_BY_ITS_WORDS)
        two = drawn_line(screen, WIDE_SCREEN, SESSIONS_NAMED_BY_ITS_WORDS[-1])
        exposed_two = server.expand(EXPOSED_STATUS_PART)
        for name in SESSIONS_NAMED_BY_ITS_WORDS:
            server.tmux("kill-session", "-t", f"={name}")
        screen.wait_for_text_gone(NAMES_LABEL, STATUS_TIMEOUT)
        start_waiting_sessions(server, (SESSION_NAMED_WITH_A_SPACE,))
        one = drawn_line(screen, WIDE_SCREEN, SESSION_NAMED_WITH_A_SPACE)
        return SpacedName(without_clock(one), without_clock(two), server.expand(EXPOSED_STATUS_PART), exposed_two)

    def test_should_tell_the_waiting_sessions_apart_when_a_session_name_holds_a_space(self, drawn: SpacedName) -> None:
        assert_that(drawn.one).is_not_equal_to(drawn.two)

    def test_should_tell_the_waiting_sessions_apart_in_agent_status_right_when_a_session_name_holds_a_space(
        self, drawn: SpacedName
    ) -> None:
        assert_that(drawn.exposed_one).is_not_equal_to(drawn.exposed_two)

    def test_should_put_a_dot_between_the_names_when_two_sessions_wait(self, drawn: SpacedName) -> None:
        assert_that(drawn.two).contains(listed(SESSIONS_NAMED_BY_ITS_WORDS))

    def test_should_show_the_whole_name_when_a_session_named_with_a_space_waits(self, drawn: SpacedName) -> None:
        assert_that(drawn.one).contains(listed((SESSION_NAMED_WITH_A_SPACE,)))


@dataclass(frozen=True)
class Changed:
    quiet: str
    keys: Keys
    default_next_key: str
    default_menu_key: str


@pytest.mark.server_settings(
    f"set -g @tamed_quiet {CHANGED_QUIET}",
    f"set -g @tamed_next_key {NEXT_KEY}",
    f"set -g @tamed_menu_key {MENU_KEY}",
)
class TestChangedOptions:
    @pytest.fixture(scope="class")
    @classmethod
    def changed(cls, server: TmuxServer) -> Changed:
        return Changed(
            server.global_option("@tamed_quiet"),
            Keys.read(server, NEXT_KEY, MENU_KEY),
            server.binding("a"),
            server.binding("S"),
        )

    def test_should_keep_the_quiet_period_when_tamed_quiet_is_a_positive_whole_number(self, changed: Changed) -> None:
        assert_that(changed.quiet).is_equal_to(CHANGED_QUIET)

    def test_should_bind_the_chosen_key_to_the_next_waiting_agent_when_tamed_next_key_is_set(
        self, changed: Changed
    ) -> None:
        assert_that(changed.keys.next_key).contains(NEXT_COMMAND)

    def test_should_bind_the_chosen_key_to_the_sessions_menu_when_tamed_menu_key_is_set(self, changed: Changed) -> None:
        assert_that(changed.keys.menu_key).contains(MENU_COMMAND)

    def test_should_leave_a_unbound_when_tamed_next_key_is_set(self, changed: Changed) -> None:
        assert_that(changed.default_next_key).is_empty()

    def test_should_leave_capital_s_unbound_when_tamed_menu_key_is_set(self, changed: Changed) -> None:
        assert_that(changed.default_menu_key).is_empty()


@pytest.mark.server_settings("set -g @tamed_next_key ''", "set -g @tamed_menu_key ''")
class TestEmptiedKeys:
    @pytest.fixture(scope="class")
    @classmethod
    def keys(cls, server: TmuxServer) -> Keys:
        return Keys.read(server)

    def test_should_leave_a_unbound_when_tamed_next_key_is_empty(self, keys: Keys) -> None:
        assert_that(keys.next_key).is_empty()

    def test_should_leave_capital_s_unbound_when_tamed_menu_key_is_empty(self, keys: Keys) -> None:
        assert_that(keys.menu_key).is_empty()

    def test_should_bind_no_key_to_the_core_command_when_tamed_next_key_and_tamed_menu_key_are_empty(
        self, keys: Keys
    ) -> None:
        assert_that(keys.every_key).does_not_contain(CORE_COMMAND)

    def test_should_still_bind_s_to_the_agent_session_tree_when_the_keys_are_empty(self, keys: Keys) -> None:
        assert_that(keys.session_tree_key).contains(TREE_FORMAT)


@pytest.mark.server_settings("set -g @tamed_quiet soon")
class TestQuietThatIsNoNumber:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer) -> str:
        return server.global_option("@tamed_quiet")

    def test_should_write_back_the_default_quiet_period_when_tamed_quiet_is_no_number(self, quiet: str) -> None:
        assert_that(quiet).is_equal_to(DEFAULT_QUIET)


@pytest.mark.server_settings("set -g @tamed_quiet 0")
class TestZeroQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer) -> str:
        return server.global_option("@tamed_quiet")

    def test_should_write_back_the_default_quiet_period_when_tamed_quiet_is_zero(self, quiet: str) -> None:
        assert_that(quiet).is_equal_to(DEFAULT_QUIET)


@pytest.mark.server_settings(f"set -g @tamed_quiet {LEADING_ZERO_QUIET}")
class TestQuietWithALeadingZero:
    @pytest.fixture(scope="class")
    @classmethod
    def quiet(cls, server: TmuxServer) -> str:
        return server.global_option("@tamed_quiet")

    def test_should_write_back_the_default_quiet_period_when_tamed_quiet_has_a_leading_zero(self, quiet: str) -> None:
        assert_that(quiet).is_equal_to(DEFAULT_QUIET)


@dataclass(frozen=True)
class Untouched:
    keys: Keys
    formats: Formats
    exposed_status_part: str


@pytest.mark.server_settings(
    f"bind s {USER_BINDING}",
    f"bind w {USER_BINDING}",
    f"set -g status-right {quoted(USER_STATUS_RIGHT)}",
    f"set -g status-right-length {NARROW}",
    f"set -g window-status-format {quoted(USER_WINDOW_STATUS)}",
    f"set -g window-status-current-format {quoted(USER_CURRENT_WINDOW_STATUS)}",
    "set -g @tamed_trees off",
    "set -g @tamed_status off",
    "set -g @tamed_window_names off",
)
class TestFeaturesOff:
    @pytest.fixture(scope="class")
    @classmethod
    def untouched(cls, server: TmuxServer) -> Untouched:
        return Untouched(Keys.read(server), Formats.read(server), server.global_option("@agent_status_right"))

    def test_should_keep_the_users_binding_of_s_when_tamed_trees_is_off(self, untouched: Untouched) -> None:
        assert_that(untouched.keys.session_tree_key).contains(USER_BINDING)

    def test_should_keep_the_users_binding_of_w_when_tamed_trees_is_off(self, untouched: Untouched) -> None:
        assert_that(untouched.keys.window_tree_key).contains(USER_BINDING)

    def test_should_still_bind_the_next_key_when_tamed_trees_is_off(self, untouched: Untouched) -> None:
        assert_that(untouched.keys.next_key).contains(NEXT_COMMAND)

    def test_should_keep_the_users_status_right_when_tamed_status_is_off(self, untouched: Untouched) -> None:
        assert_that(untouched.formats.status_right).is_equal_to(USER_STATUS_RIGHT)

    def test_should_keep_the_users_status_right_length_when_tamed_status_is_off(self, untouched: Untouched) -> None:
        assert_that(untouched.formats.status_right_length).is_equal_to(NARROW)

    def test_should_still_expose_the_status_part_when_tamed_status_is_off(self, untouched: Untouched) -> None:
        assert_that(untouched.exposed_status_part).contains("waiting:")

    def test_should_keep_the_users_window_status_format_when_tamed_window_names_is_off(
        self, untouched: Untouched
    ) -> None:
        assert_that(untouched.formats.window_status_format).is_equal_to(USER_WINDOW_STATUS)

    def test_should_keep_the_users_current_window_status_format_when_tamed_window_names_is_off(
        self, untouched: Untouched
    ) -> None:
        assert_that(untouched.formats.window_status_current_format).is_equal_to(USER_CURRENT_WINDOW_STATUS)


@dataclass(frozen=True)
class Reloaded:
    first: Formats
    second: Formats


@pytest.mark.server_settings(
    f"set -g status-right {quoted(USER_STATUS_RIGHT)}",
    f"set -g status-right-length {USER_LENGTH}",
    f"set -g window-status-format {quoted(USER_WINDOW_STATUS)}",
    f"set -g window-status-current-format {quoted(USER_CURRENT_WINDOW_STATUS)}",
)
class TestUserFormats:
    @pytest.fixture(scope="class")
    @classmethod
    def reloaded(cls, server: TmuxServer) -> Reloaded:
        first = Formats.read(server)
        plugin.load(server)
        return Reloaded(first, Formats.read(server))

    def test_should_put_tamed_in_front_of_the_users_status_right_when_the_plugin_loads(
        self, reloaded: Reloaded
    ) -> None:
        assert_that(reloaded.first.status_right).is_equal_to(STATUS_PART + USER_STATUS_RIGHT)

    def test_should_add_the_suffix_after_the_first_window_name_when_the_users_format_names_the_window_twice(
        self, reloaded: Reloaded
    ) -> None:
        assert_that(reloaded.first.window_status_format).is_equal_to("#{window_name}" + plugin.WINDOW_SUFFIX + "/#W")

    def test_should_append_the_suffix_when_the_users_format_does_not_name_the_window(self, reloaded: Reloaded) -> None:
        assert_that(reloaded.first.window_status_current_format).is_equal_to(
            USER_CURRENT_WINDOW_STATUS + plugin.WINDOW_SUFFIX
        )

    def test_should_keep_the_users_status_right_length_when_it_is_wider_than_tamed_needs(
        self, reloaded: Reloaded
    ) -> None:
        assert_that(reloaded.first.status_right_length).is_equal_to(USER_LENGTH)

    def test_should_add_tamed_to_status_right_once_when_the_plugin_loads_twice(self, reloaded: Reloaded) -> None:
        assert_that(reloaded.second.status_right).is_equal_to(reloaded.first.status_right)

    def test_should_add_the_suffix_to_the_window_status_format_once_when_the_plugin_loads_twice(
        self, reloaded: Reloaded
    ) -> None:
        assert_that(reloaded.second.window_status_format).is_equal_to(reloaded.first.window_status_format)

    def test_should_add_the_suffix_to_the_current_window_status_format_once_when_the_plugin_loads_twice(
        self, reloaded: Reloaded
    ) -> None:
        assert_that(reloaded.second.window_status_current_format).is_equal_to(
            reloaded.first.window_status_current_format
        )


@pytest.mark.server_settings(
    f"set -g status-right {quoted(USER_STATUS_WITH_WAITING_SESSIONS)}",
    f"set -g window-status-format {quoted(USER_WINDOW_STATUS_WITH_SUFFIX)}",
    f"set -g window-status-current-format {quoted(PREVIOUS_WINDOW_STATUS)}",
)
class TestFormatsThatAlreadyShowTamed:
    @pytest.fixture(scope="class")
    @classmethod
    def formats(cls, server: TmuxServer) -> Formats:
        return Formats.read(server)

    def test_should_leave_status_right_alone_when_it_already_lists_the_waiting_sessions(self, formats: Formats) -> None:
        assert_that(formats.status_right).is_equal_to(USER_STATUS_WITH_WAITING_SESSIONS)

    def test_should_leave_the_window_status_format_alone_when_it_already_has_the_suffix(self, formats: Formats) -> None:
        assert_that(formats.window_status_format).is_equal_to(USER_WINDOW_STATUS_WITH_SUFFIX)

    def test_should_leave_the_current_window_status_format_alone_when_it_already_has_the_suffix(
        self, formats: Formats
    ) -> None:
        assert_that(formats.window_status_current_format).is_equal_to(PREVIOUS_WINDOW_STATUS)


@pytest.mark.server_settings(f"set -g status-right {quoted(PREVIOUS_STATUS_RIGHT)}")
class TestPreviousStatusRight:
    @pytest.fixture(scope="class")
    @classmethod
    def status_right(cls, server: TmuxServer) -> str:
        return server.global_option("status-right")

    def test_should_leave_status_right_alone_when_the_previous_configuration_set_it(self, status_right: str) -> None:
        assert_that(status_right).is_equal_to(PREVIOUS_STATUS_RIGHT)


@pytest.mark.server_settings(
    f"set -g status-right {quoted(STATUS_RIGHT_ENDING_IN_A_SEMICOLON)}",
    f"set -g window-status-format {quoted(WINDOW_STATUS_ENDING_IN_A_SEMICOLON)}",
)
class TestFormatsEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def formats(cls, server: TmuxServer) -> Formats:
        return Formats.read(server)

    def test_should_keep_the_semicolon_ending_status_right_when_tamed_adds_its_part(self, formats: Formats) -> None:
        assert_that(formats.status_right).is_equal_to(STATUS_PART + STATUS_RIGHT_ENDING_IN_A_SEMICOLON)

    def test_should_keep_the_semicolon_ending_window_status_format_when_tamed_adds_its_suffix(
        self, formats: Formats
    ) -> None:
        assert_that(formats.window_status_format).is_equal_to("#I:#W" + plugin.WINDOW_SUFFIX + SEMICOLON)


@pytest.mark.server_settings(
    f"set -g @tamed_next_key {quoted(NEXT_KEY_ENDING_IN_A_SEMICOLON)}",
    f"set -g @tamed_menu_key {quoted(SEMICOLON)}",
)
class TestKeysEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def keys(cls, server: TmuxServer) -> Keys:
        return Keys.read(server, NEXT_KEY_ENDING_IN_A_SEMICOLON, SEMICOLON)

    def test_should_bind_a_key_ending_in_a_semicolon_to_the_next_waiting_agent_when_tamed_next_key_is_set(
        self, keys: Keys
    ) -> None:
        assert_that(keys.next_key).contains(NEXT_COMMAND)

    def test_should_bind_the_semicolon_to_the_sessions_menu_when_tamed_menu_key_is_set(self, keys: Keys) -> None:
        assert_that(keys.menu_key).contains(MENU_COMMAND)


@dataclass(frozen=True)
class Rejected:
    subscriptions: int
    next_key: str
    status: int
    output: str


def wait_for_subscription(server: TmuxServer) -> int:
    server.wait_until(lambda: plugin.watch_hooks(server) > 0, WATCH_TIMEOUT)
    return plugin.watch_hooks(server)


@pytest.mark.server_settings(f"set -g @tamed_menu_key {REJECTED_KEY}")
@pytest.mark.plugin_load_may_fail
class TestKeyThatTmuxRejects:
    @pytest.fixture(scope="class")
    @classmethod
    def rejected(cls, server: TmuxServer) -> Rejected:
        subscriptions = wait_for_subscription(server)
        next_key = server.binding("a")
        loading = plugin.try_load(server)
        return Rejected(subscriptions, next_key, loading.returncode, loading.stdout)

    def test_should_subscribe_the_session_when_tamed_menu_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.subscriptions).is_equal_to(1)

    def test_should_still_bind_the_next_key_when_tamed_menu_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.next_key).contains(NEXT_COMMAND)

    def test_should_report_the_failure_when_tamed_menu_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.status).is_not_equal_to(0)

    def test_should_name_the_rejected_key_when_tamed_menu_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.output).contains(REJECTED_KEY)


@dataclass(frozen=True)
class Tree:
    shown: str
    pane_command: str


def open_tree(server: TmuxServer, screen: Screen, pane: str, shown_with: str = PANE_PREFIX) -> str:
    server.tmux("choose-tree", "-t", pane, "-F", TREE_FORMAT)
    shown = screen.wait_for_text(shown_with)
    screen.send("q")
    server.wait_until(lambda: server.display("#{pane_mode}", pane) == "")
    return shown


@pytest.mark.server_settings(
    f"set -g @tamed_tree_session_prefix {quoted(SESSION_PREFIX)}",
    f"set -g @tamed_tree_window_prefix {quoted(WINDOW_PREFIX)}",
    f"set -g @tamed_tree_pane_prefix {quoted(PANE_PREFIX)}",
)
class TestTreePrefixes:
    @pytest.fixture(scope="class")
    @classmethod
    def tree(cls, server: TmuxServer, screen: Screen) -> Tree:
        pane = screen.shown_pane
        server.tmux("rename-window", "-t", pane, TREE_WINDOW)
        return Tree(open_tree(server, screen, pane), server.display("#{pane_current_command}", pane))

    def test_should_show_the_session_prefix_when_tamed_tree_session_prefix_is_set(self, tree: Tree) -> None:
        assert_that(tree.shown).contains(f"{tmux.SESSION}: {SESSION_PREFIX}1 windows")

    def test_should_show_the_window_prefix_when_tamed_tree_window_prefix_is_set(self, tree: Tree) -> None:
        assert_that(tree.shown).contains(f"{WINDOW_PREFIX}{TREE_WINDOW}")

    def test_should_show_the_pane_prefix_when_tamed_tree_pane_prefix_is_set(self, tree: Tree) -> None:
        assert_that(tree.shown).contains(f"{PANE_PREFIX}{tree.pane_command}")


class TestTreeRowsOfNamesHoldingStyleMarkup:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        pane = screen.shown_pane
        server.tmux("rename-window", "-t", pane, STYLED_WINDOW)
        server.tmux("new-session", "-d", "-s", STYLED_SESSION)
        server.tmux("new-session", "-d", "-t", STYLED_SESSION, "-s", MIRROR_SESSION)
        return open_tree(server, screen, pane, GROUPED)

    def test_should_style_a_window_name_holding_markup_as_tmux_does_when_the_tree_shows_its_window_row(
        self, shown: str
    ) -> None:
        assert_that(shown).contains(STYLED_WINDOW_ROW)

    def test_should_style_a_group_holding_markup_as_tmux_does_when_the_tree_shows_a_grouped_session_row(
        self, shown: str
    ) -> None:
        assert_that(shown).contains(STYLED_GROUP)

    def test_should_style_a_session_name_holding_markup_as_tmux_draws_it_when_the_tree_starts_its_session_row(
        self, shown: str
    ) -> None:
        assert_that(shown).contains(STYLED_SESSION_ROW)

    def test_should_style_a_window_name_holding_markup_as_tmux_does_when_the_window_list_shows_it(
        self, shown: str
    ) -> None:
        assert_that(shown).contains(STYLED_WINDOW_LIST)


@dataclass(frozen=True)
class Started:
    subscriptions: int
    keys: Keys
    last_output: str
    waiting: str


@pytest.mark.server_settings(f"set -g @tamed_quiet {SHORT_QUIET}")
@pytest.mark.loaded_at_start
class TestLoadedAtStart:
    @pytest.fixture(scope="class")
    @classmethod
    def started(cls, server: TmuxServer) -> Started:
        subscriptions = wait_for_subscription(server)
        keys = Keys.read(server)
        fake = agent.start_in_window(server, WINDOW)
        claude_code.prompt(fake)
        last_output = fake.print_and_wait()
        return Started(subscriptions, keys, last_output, fake.wait_for_option("@agent_waiting", QUIET_TIMEOUT))

    def test_should_subscribe_the_first_session_once_when_the_plugin_loads_at_start(self, started: Started) -> None:
        assert_that(started.subscriptions).is_equal_to(1)

    def test_should_bind_the_next_key_when_the_plugin_loads_at_start(self, started: Started) -> None:
        assert_that(started.keys.next_key).contains(NEXT_COMMAND)

    def test_should_bind_the_menu_key_when_the_plugin_loads_at_start(self, started: Started) -> None:
        assert_that(started.keys.menu_key).contains(MENU_COMMAND)

    def test_should_mark_a_quiet_pane_waiting_from_its_last_output_when_the_plugin_loads_at_start(
        self, started: Started
    ) -> None:
        assert_that(started.waiting).is_equal_to(started.last_output)


@dataclass(frozen=True)
class LoadedByTheReadme:
    command: str
    cloned_command: str
    subscriptions: int


@pytest.mark.loaded_at_start(plugin.readme_entry_line())
class TestLoadedByTheReadmesLineInAHomeWithASpace:
    @pytest.fixture(scope="class")
    @classmethod
    def home(cls, tmp_path_factory: pytest.TempPathFactory) -> Path:
        home = tmp_path_factory.mktemp("home") / HOME_WITH_A_SPACE
        plugin.clone_as_the_readme_does(home)
        return home

    @pytest.fixture(scope="class")
    @classmethod
    def loaded(cls, server: TmuxServer) -> LoadedByTheReadme:
        subscriptions = wait_for_subscription(server)
        cloned_command = server.home / plugin.README_CLONE / plugin.tracked_name(plugin.SCRIPT)
        return LoadedByTheReadme(server.display("#{@tamed_command}"), str(cloned_command), subscriptions)

    def test_should_load_tamed_when_the_readmes_run_shell_line_runs_in_a_home_with_a_space(
        self, loaded: LoadedByTheReadme
    ) -> None:
        assert_that(loaded.command).is_equal_to(loaded.cloned_command)

    def test_should_subscribe_the_first_session_when_the_readmes_run_shell_line_runs_in_a_home_with_a_space(
        self, loaded: LoadedByTheReadme
    ) -> None:
        assert_that(loaded.subscriptions).is_equal_to(1)
