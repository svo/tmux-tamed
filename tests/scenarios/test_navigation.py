import time
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import WINDOW, FakeAgent
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

AGENT_SESSIONS = ("alpha", "beta", "gamma")
WAITING_ORDER = ("gamma", "alpha", "beta")
WORKING_SESSION = "busy"
IDLE_SESSION = "idle"
SEMICOLON_SESSION = "idle;"
TITLES = {"alpha": "Planning", "beta": "Testing", "gamma": "Reviewing", WORKING_SESSION: "Building"}
MENU_TITLE = " Sessions "
MENU_BORDER = "│"
NOTE_GAP = "  "
CLOSE = "Close"
NO_OTHERS = "No other agents waiting"
DISPLAY_TIME = "2000"
CLOCK_TIMEOUT = 3.0
MESSAGE_TIMEOUT = 5.0
WIDTH_TIMEOUT = 5.0
NARROW_WIDTH = "80"
VERY_NARROW_WIDTH = "40"
NARROWEST_WIDTH = "21"
TINY_WIDTH = "10"
EMOJI_SESSION = "\U0001f642\U0001f642\U0001f642"
PORTAL_SESSION = "customer-portal"
PORTAL_TITLE = "Investigate flaky integration tests in CI pipeline"
API_SESSION = "api"
API_TITLE = "Refactor #12 #34 in the authentication middleware"
DOCS_SESSION = "docs"
DOCS_TITLE = "Rédiger éléments du café"
WEB_SESSION = "web"
WEB_TITLE = "Build"
STAGING_SESSION = "customer-portal-staging"
WIDE_SESSION = "a-session-whose-name-is-wider-than-the-client-" * 3
WIDE_PREFIX_LENGTH = 20
ELLIPSIS = "…"
MORE = ">"
ATTACHED = "(attached)"
FIRST_TITLE = "First"
SECOND_TITLE = "Second"
PAIR_SESSION = "pair"
SECOND_WINDOW = "second"
OLDER_SESSION = "xray"
NEWER_SESSION = "yank"
NINE_SESSION = "nine"
TEN_SESSION = "ten"
NINE_AND_TEN = ("%9", "%10")
LATER_SESSION = "later"
SHARING_SESSIONS = ("zulu", "alfa", "mike")
SESSIONS_EIGHT_TO_TEN = ("$8", "$9", "$10")
A_MINUTE = 60


@dataclass(frozen=True)
class Hops:
    oldest: str
    middle: str
    newest: str
    from_shell: str
    from_oldest: str
    from_middle: str
    from_newest: str


@dataclass(frozen=True)
class Menu:
    screen: str
    names: tuple[str, ...]
    notes: dict[str, str]
    picked: str
    closed: str


@dataclass(frozen=True)
class Listing:
    screen: str
    names: tuple[str, ...]


@dataclass(frozen=True)
class NarrowMenu:
    rows: tuple[str, ...]
    names: tuple[str, ...]
    notes: dict[str, str]


@dataclass(frozen=True)
class Navigation:
    hops: Hops
    menu: Menu


@dataclass(frozen=True)
class Tie:
    second: str
    waiting: frozenset[str]
    first: str
    later: str
    from_shell: str
    from_first: str
    menu: Menu


@dataclass(frozen=True)
class SharedTie:
    sessions: tuple[str, ...]
    menu: Menu


@dataclass(frozen=True)
class Ties:
    windows: Tie
    sessions: Tie
    nine_and_ten: Tie
    shared: SharedTie


@dataclass(frozen=True)
class Reaction:
    screen: str
    shown: str


@dataclass(frozen=True)
class LoneAgent:
    shell: str
    agent: str
    without_agents: Reaction
    from_shell: str
    from_agent: Reaction


def entitle(fake: FakeAgent, title: str) -> None:
    fake.retitle(claude_code.titled(title))


def wait_for_a_later_second(server: TmuxServer, mark: int) -> None:
    server.wait_until(lambda: int(time.time()) > mark, CLOCK_TIMEOUT)


def start_session_after(fake: FakeAgent, title: str, after: int) -> int:
    entitle(fake, title)
    wait_for_a_later_second(fake.server, after)
    return int(claude_code.start_session(fake))


def start_sessions_in_order(fakes: dict[str, FakeAgent]) -> None:
    mark = 0
    for name in WAITING_ORDER:
        mark = start_session_after(fakes[name], TITLES[name], mark)


def start_working_session(server: TmuxServer) -> FakeAgent:
    fake = agent.start_in_session(server, WORKING_SESSION)
    entitle(fake, TITLES[WORKING_SESSION])
    claude_code.prompt(fake)
    return fake


def next_from(server: TmuxServer, screen: Screen, pane: str) -> str:
    screen.show(pane)
    plugin.run(server, "next", screen.client, pane=pane)
    return screen.shown_pane


def tour(server: TmuxServer, screen: Screen, shell: str, fakes: dict[str, FakeAgent]) -> Hops:
    oldest, middle, newest = [fakes[name].pane for name in WAITING_ORDER]
    return Hops(
        oldest,
        middle,
        newest,
        next_from(server, screen, shell),
        next_from(server, screen, oldest),
        next_from(server, screen, middle),
        next_from(server, screen, newest),
    )


def rows_of(capture: str) -> list[str]:
    return [line.strip(f"{MENU_BORDER} ") for line in capture.splitlines() if MENU_BORDER in line]


def entries_of(capture: str) -> tuple[tuple[str, ...], dict[str, str]]:
    entries = [row.partition(NOTE_GAP) for row in rows_of(capture)]
    return tuple(name for name, _, _ in entries), {name: note.strip() for name, _, note in entries}


def open_menu(server: TmuxServer, screen: Screen) -> str:
    plugin.run(server, "sessions", screen.client, pane=screen.shown_pane)
    return screen.wait_for_text(CLOSE)


def client_width(server: TmuxServer, screen: Screen) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, "#{client_width}")


def narrow(server: TmuxServer, screen: Screen, width: str) -> None:
    screen.outer.tmux("resize-window", "-t", screen.pane, "-x", width)
    server.wait_until(lambda: client_width(server, screen) == width, WIDTH_TIMEOUT)


def waiting_in_session(server: TmuxServer, session: str, title: str) -> None:
    fake = agent.start_in_session(server, session)
    entitle(fake, title)
    claude_code.start_session(fake)


def working_in_session(server: TmuxServer, session: str, title: str) -> None:
    fake = agent.start_in_session(server, session)
    entitle(fake, title)
    claude_code.prompt(fake)


def row_starting(rows: tuple[str, ...], start: str) -> str:
    return next((row for row in rows if row.startswith(start)), "")


def narrow_menu(server: TmuxServer, screen: Screen, shell: str, width: str) -> NarrowMenu:
    narrow(server, screen, width)
    screen.show(shell)
    shown = open_menu(server, screen)
    names, notes = entries_of(shown)
    return NarrowMenu(tuple(rows_of(shown)), names, notes)


def pick_first_entry(server: TmuxServer, screen: Screen) -> tuple[str, str]:
    before = screen.shown_pane
    screen.send("Enter")
    server.wait_until(lambda: screen.shown_pane != before)
    return screen.shown_pane, screen.wait_for_text_gone(CLOSE)


def browse_sessions(server: TmuxServer, screen: Screen) -> Menu:
    shown = open_menu(server, screen)
    names, notes = entries_of(shown)
    picked, closed = pick_first_entry(server, screen)
    return Menu(shown, names, notes, picked, closed)


def next_without_others(server: TmuxServer, screen: Screen, pane: str) -> Reaction:
    plugin.run(server, "next", screen.client, pane=pane)
    reaction = Reaction(screen.wait_for_text(NO_OTHERS, MESSAGE_TIMEOUT), screen.shown_pane)
    screen.wait_for_text_gone(NO_OTHERS, MESSAGE_TIMEOUT)
    return reaction


def press_next_key(server: TmuxServer, screen: Screen) -> str:
    before = screen.shown_pane
    screen.send("C-b", "a")
    server.wait_until(lambda: screen.shown_pane != before)
    return screen.shown_pane


def two_windows_of_one_session(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    first = agent.start_in_session(server, PAIR_SESSION)
    return first, agent.start_in_window(server, SECOND_WINDOW, session=PAIR_SESSION)


def the_newer_pane_in_the_older_session(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    server.tmux("new-session", "-d", "-s", OLDER_SESSION)
    first = agent.start_in_session(server, NEWER_SESSION)
    return first, agent.start_in_window(server, OLDER_SESSION, session=OLDER_SESSION)


def pane_number(pane: str) -> int:
    return int(pane.removeprefix("%"))


def highest_pane_number(server: TmuxServer) -> int:
    return max(pane_number(pane) for pane in server.tmux("list-panes", "-a", "-F", "#{pane_id}").split())


def panes_nine_and_ten(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    for _ in range(pane_number(NINE_AND_TEN[0]) - 1 - highest_pane_number(server)):
        server.tmux("new-window", "-d", "-t", f"{tmux.SESSION}:")
    return agent.start_in_session(server, NINE_SESSION), agent.start_in_session(server, TEN_SESSION)


def session_number(session: str) -> int:
    return int(session.removeprefix("$"))


def highest_session_number(server: TmuxServer) -> int:
    return max(session_number(session) for session in server.tmux("list-sessions", "-F", "#{session_id}").split())


def one_pane_in_sessions_eight_to_ten(server: TmuxServer) -> FakeAgent:
    for _ in range(session_number(SESSIONS_EIGHT_TO_TEN[0]) - 1 - highest_session_number(server)):
        server.tmux("new-session", "-d")
    first, *grouped = SHARING_SESSIONS
    fake = agent.start_in_session(server, first)
    for name in grouped:
        server.tmux("new-session", "-d", "-t", first, "-s", name)
    return fake


def wait_after_every_tie(server: TmuxServer, second: int) -> None:
    fake = agent.start_in_session(server, LATER_SESSION)
    server.set_clock(second)
    claude_code.start_session(fake)


def wait_from(second: int, first: FakeAgent, later: FakeAgent) -> frozenset[str]:
    entitle(first, FIRST_TITLE)
    entitle(later, SECOND_TITLE)
    first.server.set_clock(second)
    return frozenset((claude_code.start_session(later), claude_code.start_session(first)))


def tie(server: TmuxServer, screen: Screen, shell: str, second: int, agents: tuple[FakeAgent, FakeAgent]) -> Tie:
    first, later = agents
    waiting = wait_from(second, first, later)
    from_shell = next_from(server, screen, shell)
    from_first = next_from(server, screen, first.pane)
    screen.show(shell)
    return Tie(str(second), waiting, first.pane, later.pane, from_shell, from_first, browse_sessions(server, screen))


def shared_tie(server: TmuxServer, screen: Screen, shell: str, second: int, fake: FakeAgent) -> SharedTie:
    server.set_clock(second)
    claude_code.start_session(fake)
    screen.show(shell)
    sessions = tuple(server.display("#{session_id}", f"{name}:") for name in SHARING_SESSIONS)
    return SharedTie(sessions, browse_sessions(server, screen))


class TestNavigationAcrossSessions:
    @pytest.fixture(scope="class")
    @classmethod
    def navigation(cls, server: TmuxServer, screen: Screen) -> Navigation:
        shell = screen.shown_pane
        fakes = {name: agent.start_in_session(server, name) for name in AGENT_SESSIONS}
        start_working_session(server)
        server.tmux("new-session", "-d", "-s", IDLE_SESSION)
        start_sessions_in_order(fakes)
        hops = tour(server, screen, shell, fakes)
        screen.show(shell)
        return Navigation(hops, browse_sessions(server, screen))

    def test_should_go_to_the_longest_waiting_agent_when_next_runs_from_a_pane_without_an_agent(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_shell).is_equal_to(navigation.hops.oldest)

    def test_should_go_to_the_next_longest_waiting_agent_when_next_runs_from_the_longest_waiting_one(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_oldest).is_equal_to(navigation.hops.middle)

    def test_should_go_to_the_newest_waiting_agent_when_next_runs_from_the_middle_one(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_middle).is_equal_to(navigation.hops.newest)

    def test_should_wrap_around_to_the_longest_waiting_agent_when_next_runs_from_the_newest_one(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_newest).is_equal_to(navigation.hops.oldest)

    def test_should_title_the_menu_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.screen).contains(MENU_TITLE)

    def test_should_list_the_longest_waiting_session_first_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[0]).is_equal_to(WAITING_ORDER[0])

    def test_should_list_waiting_sessions_by_waiting_time_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[:3]).is_equal_to(WAITING_ORDER)

    def test_should_show_the_agent_title_and_waiting_age_when_a_listed_session_has_a_waiting_agent(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.notes[WAITING_ORDER[0]]).is_equal_to(f"({TITLES[WAITING_ORDER[0]]} waiting 0m)")

    def test_should_list_the_working_session_after_the_waiting_ones_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[3]).is_equal_to(WORKING_SESSION)

    def test_should_show_the_agent_title_and_working_age_when_a_listed_session_has_a_working_agent(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.notes[WORKING_SESSION]).is_equal_to(f"({TITLES[WORKING_SESSION]} working 0m)")

    def test_should_list_sessions_without_agents_last_in_index_order_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[4:6]).is_equal_to((tmux.SESSION, IDLE_SESSION))

    def test_should_mark_the_attached_session_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.notes[tmux.SESSION]).is_equal_to("(attached)")

    def test_should_show_no_note_when_a_listed_session_has_neither_agents_nor_clients(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.notes[IDLE_SESSION]).is_empty()

    def test_should_end_with_a_close_entry_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.names[-1]).is_equal_to(CLOSE)

    def test_should_offer_q_to_close_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.notes[CLOSE]).is_equal_to("(q)")

    def test_should_switch_the_client_to_the_longest_waiting_agent_when_the_first_entry_is_picked(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.picked).is_equal_to(navigation.hops.oldest)

    def test_should_close_the_menu_when_an_entry_is_picked(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.closed).does_not_contain(CLOSE)


class TestNavigationWithAgentsWaitingFromTheSameSecond:
    @pytest.fixture(scope="class")
    @classmethod
    def ties(cls, server: TmuxServer, screen: Screen) -> Ties:
        shell = screen.shown_pane
        now = int(time.time())
        wait_after_every_tie(server, now)
        windows = tie(server, screen, shell, now - A_MINUTE, two_windows_of_one_session(server))
        sessions = tie(server, screen, shell, now - 2 * A_MINUTE, the_newer_pane_in_the_older_session(server))
        nine_and_ten = tie(server, screen, shell, now - 3 * A_MINUTE, panes_nine_and_ten(server))
        shared = shared_tie(server, screen, shell, now - 4 * A_MINUTE, one_pane_in_sessions_eight_to_ten(server))
        return Ties(windows, sessions, nine_and_ten, shared)

    def test_should_mark_both_windows_waiting_from_one_second_when_the_clock_stands_still(self, ties: Ties) -> None:
        assert_that(ties.windows.waiting).is_equal_to({ties.windows.second})

    def test_should_go_to_the_window_created_first_when_next_runs_and_two_windows_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.from_shell).is_equal_to(ties.windows.first)

    def test_should_go_on_to_the_window_created_second_when_next_runs_from_the_first_of_two_waiting_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.from_first).is_equal_to(ties.windows.later)

    def test_should_switch_to_the_window_created_first_when_the_first_entry_is_picked_and_two_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.menu.picked).is_equal_to(ties.windows.first)

    def test_should_name_the_agent_of_the_window_created_first_when_two_windows_of_a_session_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.menu.notes[PAIR_SESSION]).is_equal_to(f"({FIRST_TITLE} waiting 0m +1)")

    def test_should_mark_both_sessions_waiting_from_one_second_when_the_clock_stands_still(self, ties: Ties) -> None:
        assert_that(ties.sessions.waiting).is_equal_to({ties.sessions.second})

    def test_should_go_to_the_pane_created_first_when_next_runs_and_two_sessions_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.from_shell).is_equal_to(ties.sessions.first)

    def test_should_go_on_to_the_pane_created_second_when_next_runs_from_the_first_of_two_sessions_waiting_together(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.from_first).is_equal_to(ties.sessions.later)

    def test_should_list_the_newer_session_first_when_it_holds_the_pane_created_first_and_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.menu.names[0]).is_equal_to(NEWER_SESSION)

    def test_should_switch_to_the_pane_created_first_when_the_first_entry_is_picked_and_two_sessions_wait_together(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.menu.picked).is_equal_to(ties.sessions.first)

    def test_should_number_the_tied_panes_nine_and_ten_when_nine_panes_were_opened_before_them(
        self, ties: Ties
    ) -> None:
        assert_that((ties.nine_and_ten.first, ties.nine_and_ten.later)).is_equal_to(NINE_AND_TEN)

    def test_should_mark_panes_nine_and_ten_waiting_from_one_second_when_the_clock_stands_still(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.waiting).is_equal_to({ties.nine_and_ten.second})

    def test_should_go_to_pane_nine_before_pane_ten_when_next_runs_and_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.from_shell).is_equal_to(ties.nine_and_ten.first)

    def test_should_go_on_to_pane_ten_when_next_runs_from_pane_nine_and_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.from_first).is_equal_to(ties.nine_and_ten.later)

    def test_should_switch_to_pane_nine_when_the_first_entry_is_picked_and_panes_nine_and_ten_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.menu.picked).is_equal_to(ties.nine_and_ten.first)

    def test_should_number_the_sessions_sharing_the_pane_eight_to_ten_when_eight_sessions_were_opened_before_them(
        self, ties: Ties
    ) -> None:
        assert_that(ties.shared.sessions).is_equal_to(SESSIONS_EIGHT_TO_TEN)

    def test_should_list_the_sessions_sharing_a_waiting_pane_in_the_order_they_were_created_when_numbered_eight_to_ten(
        self, ties: Ties
    ) -> None:
        assert_that(ties.shared.menu.names[: len(SHARING_SESSIONS)]).is_equal_to(SHARING_SESSIONS)


class TestNavigationWithOneWaitingAgent:
    @pytest.fixture(scope="class")
    @classmethod
    def lone_agent(cls, server: TmuxServer, screen: Screen) -> LoneAgent:
        server.tmux("set-option", "-g", "display-time", DISPLAY_TIME)
        shell = screen.shown_pane
        without_agents = next_without_others(server, screen, shell)
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        from_shell = press_next_key(server, screen)
        return LoneAgent(shell, fake.pane, without_agents, from_shell, next_without_others(server, screen, fake.pane))

    def test_should_say_no_other_agents_waiting_when_next_runs_with_no_waiting_agent(
        self, lone_agent: LoneAgent
    ) -> None:
        assert_that(lone_agent.without_agents.screen).contains(NO_OTHERS)

    def test_should_stay_on_the_pane_when_next_runs_with_no_waiting_agent(self, lone_agent: LoneAgent) -> None:
        assert_that(lone_agent.without_agents.shown).is_equal_to(lone_agent.shell)

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_a_pane_without_an_agent(
        self, lone_agent: LoneAgent
    ) -> None:
        assert_that(lone_agent.from_shell).is_equal_to(lone_agent.agent)

    def test_should_say_no_other_agents_waiting_when_next_runs_from_the_only_waiting_pane(
        self, lone_agent: LoneAgent
    ) -> None:
        assert_that(lone_agent.from_agent.screen).contains(NO_OTHERS)

    def test_should_stay_on_the_pane_when_next_runs_from_the_only_waiting_pane(self, lone_agent: LoneAgent) -> None:
        assert_that(lone_agent.from_agent.shown).is_equal_to(lone_agent.agent)


class TestSessionsMenuWithASessionNameEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def listing(cls, server: TmuxServer, screen: Screen) -> Listing:
        shell = screen.shown_pane
        server.tmux("new-session", "-d", "-s", tmux.argument(SEMICOLON_SESSION))
        screen.show(shell)
        shown = open_menu(server, screen)
        names, _ = entries_of(shown)
        return Listing(shown, names)

    def test_should_open_the_sessions_menu_when_a_session_name_ends_in_a_semicolon(self, listing: Listing) -> None:
        assert_that(listing.screen).contains(MENU_TITLE)

    def test_should_list_the_session_with_its_trailing_semicolon_when_its_name_ends_in_a_semicolon(
        self, listing: Listing
    ) -> None:
        assert_that(listing.names).contains(SEMICOLON_SESSION)


class TestSessionsMenuOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        waiting_in_session(server, PORTAL_SESSION, PORTAL_TITLE)
        waiting_in_session(server, API_SESSION, API_TITLE)
        waiting_in_session(server, DOCS_SESSION, DOCS_TITLE)
        working_in_session(server, WEB_SESSION, WEB_TITLE)
        server.tmux("new-session", "-d", "-s", WIDE_SESSION)
        return narrow_menu(server, screen, shell, NARROW_WIDTH)

    def test_should_end_no_row_in_the_more_marker_when_the_client_is_narrow(self, menu: NarrowMenu) -> None:
        assert_that([row for row in menu.rows if row.endswith(MORE)]).is_empty()

    def test_should_keep_the_whole_session_name_when_a_long_title_does_not_fit(self, menu: NarrowMenu) -> None:
        assert_that(menu.names).contains(PORTAL_SESSION)

    def test_should_keep_the_waiting_state_when_the_title_gives_way(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(PORTAL_SESSION, "")).matches(r"^\(waiting \d+m\)$")

    def test_should_shorten_a_long_title_with_an_ellipsis_when_the_client_is_narrow(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(API_SESSION, "")).matches(rf"^\(Refactor[^)]*{ELLIPSIS} waiting \d+m\)$")

    def test_should_keep_a_short_title_whole_when_the_client_is_narrow(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(WEB_SESSION, "")).matches(rf"^\({WEB_TITLE} working \d+m\)$")

    def test_should_shorten_a_title_between_characters_when_it_holds_multibyte_characters(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(DOCS_SESSION, "")).matches(rf"^\(Rédiger{ELLIPSIS} waiting \d+m\)$")

    def test_should_cut_the_end_of_a_session_name_when_the_name_alone_is_wider_than_the_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(row_starting(menu.rows, WIDE_SESSION[:WIDE_PREFIX_LENGTH])).ends_with(ELLIPSIS)


class TestSessionsMenuOnAVeryNarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        waiting_in_session(server, PORTAL_SESSION, PORTAL_TITLE)
        waiting_in_session(server, STAGING_SESSION, PORTAL_TITLE)
        return narrow_menu(server, screen, shell, VERY_NARROW_WIDTH)

    def test_should_keep_the_whole_session_name_when_only_the_markup_makes_the_row_too_long(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.names).contains(PORTAL_SESSION)

    def test_should_keep_the_state_when_only_the_markup_makes_the_row_too_long(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(PORTAL_SESSION, "")).matches(r"^\(waiting \d+m\)")

    def test_should_keep_the_whole_session_name_when_the_state_would_be_cut(self, menu: NarrowMenu) -> None:
        assert_that(menu.names).contains(STAGING_SESSION)

    def test_should_drop_the_state_when_it_would_be_cut(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(STAGING_SESSION)).is_equal_to("")


class TestSessionsMenuOnTheNarrowestClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        fake = agent.start_in_window(server, WINDOW)
        entitle(fake, PORTAL_TITLE)
        claude_code.start_session(fake)
        return narrow_menu(server, screen, shell, NARROWEST_WIDTH)

    def test_should_keep_the_attached_mark_when_the_state_gives_way(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(tmux.SESSION, "")).starts_with(ATTACHED)


class TestSessionsMenuOnATinyClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        server.tmux("new-session", "-d", "-s", EMOJI_SESSION)
        return narrow_menu(server, screen, shell, TINY_WIDTH)

    def test_should_open_the_sessions_menu_when_a_name_cannot_be_shortened_to_fit(self, menu: NarrowMenu) -> None:
        assert_that(menu.names).contains(CLOSE)
