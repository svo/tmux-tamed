import re
import shlex
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.screen import Screen
from tests.support.tmux import SESSION, TmuxServer

PREFIX = "C-b"
TOGGLE_KEY = "B"
MENU_KEY = "b"
CHOSEN_TOGGLE_KEY = "Y"
CHOSEN_MENU_KEY = "U"
WAIT_TIMEOUT = 10.0
LONG_MESSAGES = "set -g display-time 10000"
BOOKMARK = "#{@tamed_bookmark}"
HELPER_BOOKMARK = "#{@bookmark}"
BOOKMARKED = "Bookmarked "
REMOVED = "Removed the bookmark from "
STAMP = "1700000000"
OTHER_SESSION = "orchard"
NO_BOOKMARKS = "No bookmarked panes"
BOOKMARK_THIS_PANE = "Bookmark this pane"
STAR = "★ "
PANE_FLAG = "#{E:@tamed_bookmark_pane_flag}"
WINDOW_FLAG = "#{E:@tamed_bookmark_window_flag}"
SESSION_FLAG = "#{E:@tamed_bookmark_session_flag}"
USER_PREFIX = "<p>"
IN_NO_MODE = "0"
DASHED_SESSION = "-dash"
LATER_STAMP = "1700000100"
ROOT_TABLE = "root"
MOUSE_ON = "set -g mouse on"
TREE_MODE = "tree-mode"
CLICK_TIMEOUT = 3.0
HELD_SECOND = int(STAMP)
CREATED_WINDOWS = ("alpha", "bravo", "charlie")
BOOKMARKED_WINDOWS = ("charlie", "alpha", "bravo")
STAMPS_SET_BY_HAND = (str(HELD_SECOND - 600), f"{HELD_SECOND + 500}x", "9" * 16, "1 ; set -g @pwned 1")
NUMBERED_WINDOWS = tuple(f"w{number}" for number in range(1, 11))
LISTED_WINDOW = re.compile(r"› \d+:(\S+)")
LINKED_SESSION = "alpha"
LATER_SESSION = "zulu"
SHARED_WINDOW = "shared"
SHARED_INDEX = "1"
LINKED_INDEX = "5"
FIRST_WINDOW_INDEX = "0"
GROUP_WINDOW_INDEX = "2"
FIRST_ROW = "1"
TYPED_ELSEWHERE = "zqz"
PANE_NOT_FOUND = "Can't find pane: "
SHARED_ROW = re.compile(rf"\S+ › \d+:{SHARED_WINDOW}")
ZOOMED = "1"
UNZOOMED = "0"
SHORT_HEIGHT = "12"
FITTING_WINDOWS = ("one", "two", "three", "four", "five")
LAST_WINDOW = "six"
FURTHER_WINDOWS = ("six", "seven")
ONE_MORE = "and 1 more"
TWO_MORE = "and 2 more"
CLOSE = "Close"
ENTER = "Enter"
MENU_BORDER = "│"
NARROW_WIDTH = "40"
NARROWEST_WIDTH = "22"
SESSION_WINDOW = "w"
AGENT_WINDOW = "agent"
AGENT_TITLE = "✳ Investigate flaky integration tests"
NOTES_WINDOW = "notes"
ACCENTED_TITLE = "é" * 16
DASHED_TITLE = "Deploy the staging cluster"
WIDE_SESSION = "語" * 10
LONG_SESSION = "orchard-before-the-autumn-frost"
MODE_NAME = "[tmux]"
NAMED_WINDOW = "work"


def bookmark_of(server: TmuxServer, pane: str) -> str:
    return server.display(BOOKMARK, pane)


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def window_pane(server: TmuxServer, name: str) -> str:
    return server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", name, "-t", f"{SESSION}:")


def bookmark_by_key(server: TmuxServer, screen: Screen, pane: str) -> str:
    screen.show(pane)
    press(screen, TOGGLE_KEY)
    server.wait_until(lambda: bookmark_of(server, pane) != "", WAIT_TIMEOUT)
    return bookmark_of(server, pane)


def listed_windows(menu: str) -> list[str]:
    return LISTED_WINDOW.findall(menu)


def menu_listing(screen: Screen, count: int) -> list[str]:
    press(screen, MENU_KEY)
    return listed_windows(screen.wait_for_capture(lambda capture: len(listed_windows(capture)) == count, WAIT_TIMEOUT))


def shown_to(server: TmuxServer, screen: Screen, fmt: str) -> str:
    return server.tmux("list-clients", "-f", f"#{{==:#{{client_name}},{screen.client}}}", "-F", fmt)


def shared_pane(server: TmuxServer) -> str:
    target = f"{SESSION}:{SHARED_INDEX}"
    return server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", SHARED_WINDOW, "-t", target)


def link_shared_window(server: TmuxServer, session: str) -> None:
    server.tmux("link-window", "-d", "-s", f"{SESSION}:{SHARED_INDEX}", "-t", f"{session}:{LINKED_INDEX}")


def activity_of(server: TmuxServer, session: str) -> int:
    return int(server.display("#{session_activity}", f"{session}:"))


def used_later(server: TmuxServer, screen: Screen, session: str, than: str) -> bool:
    screen.show(session)
    return activity_of(server, session) > activity_of(server, than)


def shared_rows(screen: Screen) -> list[str]:
    return SHARED_ROW.findall(screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT))


def rows_of_the_shared_window(screen: Screen) -> list[str]:
    press(screen, MENU_KEY)
    return shared_rows(screen)


def open_menu_for(server: TmuxServer, screen: Screen) -> None:
    pane = shown_to(server, screen, "#{pane_id}")
    server.tmux("run-shell", shlex.join([str(plugin.tool_path("bookmarks")), "menu", screen.client, pane]))


def choose_the_first_row(server: TmuxServer, screen: Screen, pane: str) -> None:
    screen.send(FIRST_ROW)
    server.wait_until(lambda: shown_to(server, screen, "#{pane_id}") == pane, WAIT_TIMEOUT)


def split_window(server: TmuxServer) -> tuple[str, str]:
    first = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:")
    beside = server.tmux("split-window", "-d", "-h", "-P", "-F", "#{pane_id}", "-t", first)
    return first, beside


def zoom_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{window_zoomed_flag}", pane)


def bookmark_windows(server: TmuxServer, names: tuple[str, ...]) -> None:
    for step, name in enumerate(names):
        server.tmux("set-option", "-p", "-t", window_pane(server, name), "@tamed_bookmark", str(HELD_SECOND + step))


def short_menu(screen: Screen) -> str:
    screen.resize_height(SHORT_HEIGHT)
    press(screen, MENU_KEY)
    return screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)


def session_pane(server: TmuxServer, name: str) -> str:
    return server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", name, "-n", SESSION_WINDOW)


def entitled(server: TmuxServer, pane: str, title: str) -> str:
    server.tmux("select-pane", "-t", pane, "-T", title)
    return pane


def narrow_menu(screen: Screen, width: str) -> str:
    screen.resize(width)
    press(screen, MENU_KEY)
    return screen.wait_for_text(CLOSE, WAIT_TIMEOUT)


def menu_row(menu: str, start: str) -> str:
    found = re.search(rf"{MENU_BORDER} ({re.escape(start)}.*?)(?: +\(\w\))? *{MENU_BORDER}", menu)
    return found.group(1) if found else ""


@dataclass(frozen=True)
class Toggled:
    marked: str
    marked_message: str
    unmarked: str
    unmarked_message: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestBookmarkToggledByItsKey:
    @pytest.fixture(scope="class")
    @classmethod
    def toggled(cls, server: TmuxServer, screen: Screen) -> Toggled:
        pane = screen.shown_pane
        press(screen, TOGGLE_KEY)
        server.wait_until(lambda: bookmark_of(server, pane) != "", WAIT_TIMEOUT)
        marked = bookmark_of(server, pane)
        marked_message = screen.wait_for_text(BOOKMARKED, WAIT_TIMEOUT)
        press(screen, TOGGLE_KEY)
        server.wait_until(lambda: bookmark_of(server, pane) == "", WAIT_TIMEOUT)
        unmarked = bookmark_of(server, pane)
        return Toggled(marked, marked_message, unmarked, screen.wait_for_text(REMOVED, WAIT_TIMEOUT))

    def test_should_bookmark_the_pane_when_bookmarks_toggle_runs_for_a_pane_without_one(self, toggled: Toggled) -> None:
        assert_that(toggled.marked).matches(r"^\d+$")

    def test_should_say_the_pane_is_bookmarked_when_bookmarks_toggle_has_marked_it(self, toggled: Toggled) -> None:
        assert_that(toggled.marked_message).contains(BOOKMARKED)

    def test_should_remove_the_bookmark_when_bookmarks_toggle_runs_for_a_bookmarked_pane(
        self, toggled: Toggled
    ) -> None:
        assert_that(toggled.unmarked).is_empty()

    def test_should_say_the_bookmark_is_removed_when_bookmarks_toggle_has_unmarked_it(self, toggled: Toggled) -> None:
        assert_that(toggled.unmarked_message).contains(REMOVED)


@dataclass(frozen=True)
class ToggledInCopyMode:
    program: str
    marked_message: str
    unmarked_message: str
    named_message: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestBookmarkToggledInCopyMode:
    @pytest.fixture(scope="class")
    @classmethod
    def toggled(cls, server: TmuxServer, screen: Screen) -> ToggledInCopyMode:
        pane = screen.shown_pane
        server.tmux("copy-mode", "-t", pane)
        server.wait_until(lambda: server.display("#{window_name}", pane) == MODE_NAME, WAIT_TIMEOUT)
        press(screen, TOGGLE_KEY)
        marked_message = screen.wait_for_line(BOOKMARKED, timeout=WAIT_TIMEOUT)
        press(screen, TOGGLE_KEY)
        unmarked_message = screen.wait_for_line(REMOVED, timeout=WAIT_TIMEOUT)
        server.tmux("rename-window", "-t", pane, NAMED_WINDOW)
        press(screen, TOGGLE_KEY)
        named_message = screen.wait_for_line(BOOKMARKED, timeout=WAIT_TIMEOUT)
        program = server.display("#{pane_current_command}", pane)
        return ToggledInCopyMode(program, marked_message, unmarked_message, named_message)

    def test_should_name_the_window_by_its_program_when_bookmarks_toggle_runs_in_copy_mode(
        self, toggled: ToggledInCopyMode
    ) -> None:
        assert_that(toggled.marked_message).is_equal_to(f"{BOOKMARKED}{SESSION} › {toggled.program}")

    def test_should_name_the_window_by_its_program_when_bookmarks_toggle_removes_a_bookmark_in_copy_mode(
        self, toggled: ToggledInCopyMode
    ) -> None:
        assert_that(toggled.unmarked_message).is_equal_to(f"{REMOVED}{SESSION} › {toggled.program}")

    def test_should_name_the_window_as_it_was_named_when_bookmarks_toggle_runs_in_a_window_renamed_by_hand(
        self, toggled: ToggledInCopyMode
    ) -> None:
        assert_that(toggled.named_message).is_equal_to(f"{BOOKMARKED}{SESSION} › {NAMED_WINDOW}")


@dataclass(frozen=True)
class MadeInOneSecond:
    stamps: list[str]
    listed: list[str]


class TestBookmarksMadeInTheSameSecond:
    @pytest.fixture(scope="class")
    @classmethod
    def made(cls, server: TmuxServer, screen: Screen) -> MadeInOneSecond:
        panes = {name: window_pane(server, name) for name in CREATED_WINDOWS}
        server.set_clock(HELD_SECOND)
        stamps = [bookmark_by_key(server, screen, panes[name]) for name in BOOKMARKED_WINDOWS]
        return MadeInOneSecond(stamps, menu_listing(screen, len(stamps)))

    def test_should_give_each_bookmark_a_stamp_one_higher_when_bookmarks_toggle_runs_three_times_in_one_second(
        self, made: MadeInOneSecond
    ) -> None:
        assert_that(made.stamps).is_equal_to([str(HELD_SECOND + step) for step in range(3)])

    def test_should_list_the_bookmarks_in_the_order_made_when_bookmarks_toggle_runs_three_times_in_one_second(
        self, made: MadeInOneSecond
    ) -> None:
        assert_that(made.listed).is_equal_to(list(BOOKMARKED_WINDOWS))


@dataclass(frozen=True)
class MadeBesideStampsSetByHand:
    stamp: str
    pwned: str


class TestBookmarkMadeBesideStampsSetByHand:
    @pytest.fixture(scope="class")
    @classmethod
    def made(cls, server: TmuxServer, screen: Screen) -> MadeBesideStampsSetByHand:
        for number, value in enumerate(STAMPS_SET_BY_HAND):
            server.tmux("set-option", "-p", "-t", window_pane(server, f"set{number}"), "@tamed_bookmark", value)
        server.set_clock(HELD_SECOND)
        stamp = bookmark_by_key(server, screen, screen.shown_pane)
        return MadeBesideStampsSetByHand(stamp, server.tmux("show-options", "-gqv", "@pwned"))

    def test_should_give_the_present_second_when_bookmarks_toggle_finds_only_earlier_or_odd_stamps(
        self, made: MadeBesideStampsSetByHand
    ) -> None:
        assert_that(made.stamp).is_equal_to(STAMP)

    def test_should_run_nothing_a_stamp_holds_when_bookmarks_toggle_reads_the_stamps(
        self, made: MadeBesideStampsSetByHand
    ) -> None:
        assert_that(made.pwned).is_empty()


@dataclass(frozen=True)
class Chosen:
    session: str
    pane_mode: str
    menu: str


class TestBookmarksMenuGoesToABookmarkedPane:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer, screen: Screen) -> Chosen:
        start = screen.shown_pane
        server.tmux("new-session", "-d", "-s", OTHER_SESSION)
        server.tmux("set-option", "-p", "-t", f"{OTHER_SESSION}:", "@tamed_bookmark", STAMP)
        press(screen, MENU_KEY)
        menu = screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
        screen.send("1")
        server.wait_until(lambda: screen.client_format("#{session_name}") == OTHER_SESSION, WAIT_TIMEOUT)
        server.wait_until(lambda: server.display("#{pane_in_mode}", start) == IN_NO_MODE, WAIT_TIMEOUT)
        return Chosen(screen.client_format("#{session_name}"), server.display("#{pane_in_mode}", start), menu)

    def test_should_list_the_bookmarked_pane_when_bookmarks_menu_opens(self, chosen: Chosen) -> None:
        assert_that(chosen.menu).contains(OTHER_SESSION)

    def test_should_go_to_the_bookmarked_pane_when_its_number_is_pressed_in_the_bookmarks_menu(
        self, chosen: Chosen
    ) -> None:
        assert_that(chosen.session).is_equal_to(OTHER_SESSION)

    def test_should_close_the_tree_under_the_menu_when_bookmarks_menu_goes_to_a_pane(self, chosen: Chosen) -> None:
        assert_that(chosen.pane_mode).is_equal_to(IN_NO_MODE)


class TestBookmarksMenuWithOneStampOnPanesNumberedInOneAndTwoDigits:
    @pytest.fixture(scope="class")
    @classmethod
    def listed(cls, server: TmuxServer, screen: Screen) -> list[str]:
        panes = [window_pane(server, name) for name in NUMBERED_WINDOWS]
        for pane in (panes[-1], panes[1]):
            server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", STAMP)
        return menu_listing(screen, 2)

    def test_should_list_the_lower_pane_number_first_when_bookmarks_menu_lists_bookmarks_of_one_stamp(
        self, listed: list[str]
    ) -> None:
        assert_that(listed).is_equal_to([NUMBERED_WINDOWS[1], NUMBERED_WINDOWS[-1]])


@dataclass(frozen=True)
class ChosenOnAShortClient:
    menu: str
    last: str
    shown: str


class TestBookmarksMenuWithOneBookmarkPastItsHeight:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer, screen: Screen) -> ChosenOnAShortClient:
        bookmark_windows(server, FITTING_WINDOWS)
        last = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", DASHED_SESSION, "-n", LAST_WINDOW)
        server.tmux("set-option", "-p", "-t", last, "@tamed_bookmark", str(HELD_SECOND + len(FITTING_WINDOWS)))
        menu = short_menu(screen)
        screen.send(str(len(FITTING_WINDOWS) + 1))
        server.wait_until(lambda: screen.client_format("#{pane_id}") == last, WAIT_TIMEOUT)
        return ChosenOnAShortClient(menu, last, screen.client_format("#{pane_id}"))

    def test_should_list_the_last_bookmark_when_bookmarks_menu_has_room_for_all_but_one(
        self, chosen: ChosenOnAShortClient
    ) -> None:
        assert_that(listed_windows(chosen.menu)).is_equal_to([*FITTING_WINDOWS, LAST_WINDOW])

    def test_should_leave_out_the_count_of_more_when_bookmarks_menu_has_room_for_all_but_one(
        self, chosen: ChosenOnAShortClient
    ) -> None:
        assert_that(chosen.menu).does_not_contain(ONE_MORE)

    def test_should_go_to_the_last_bookmark_when_its_number_is_pressed_in_bookmarks_menu_with_room_for_all_but_one(
        self, chosen: ChosenOnAShortClient
    ) -> None:
        assert_that(chosen.shown).is_equal_to(chosen.last)


class TestBookmarksMenuWithTwoBookmarksPastItsHeight:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> str:
        bookmark_windows(server, (*FITTING_WINDOWS, *FURTHER_WINDOWS))
        return short_menu(screen)

    def test_should_list_the_bookmarks_that_fit_when_bookmarks_menu_has_room_for_all_but_two(self, menu: str) -> None:
        assert_that(listed_windows(menu)).is_equal_to(list(FITTING_WINDOWS))

    def test_should_count_the_two_left_out_when_bookmarks_menu_has_room_for_all_but_two(self, menu: str) -> None:
        assert_that(menu).contains(TWO_MORE)


class TestBookmarksMenuOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> str:
        shown = entitled(server, screen.shown_pane, AGENT_TITLE)
        server.tmux("rename-window", "-t", shown, AGENT_WINDOW)
        panes = (
            shown,
            entitled(server, window_pane(server, NOTES_WINDOW), ACCENTED_TITLE),
            entitled(server, session_pane(server, DASHED_SESSION), DASHED_TITLE),
            session_pane(server, WIDE_SESSION),
            session_pane(server, LONG_SESSION),
        )
        for step, pane in enumerate(panes):
            server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", str(HELD_SECOND + step))
        return narrow_menu(screen, NARROW_WIDTH)

    def test_should_keep_the_start_of_the_session_name_when_a_bookmarks_row_is_wider_than_the_client(
        self, menu: str
    ) -> None:
        assert_that(menu_row(menu, f"{SESSION} › 0:")).is_equal_to(f"{SESSION} › 0:{AGENT_WINDOW}  ✳ Investi…")

    def test_should_shorten_the_title_between_characters_when_a_bookmarks_row_holds_multibyte_characters(
        self, menu: str
    ) -> None:
        assert_that(menu_row(menu, f"{SESSION} › 1:")).is_equal_to(f"{SESSION} › 1:{NOTES_WINDOW}  ééééé…")

    def test_should_keep_the_start_of_a_session_name_starting_with_a_dash_when_its_bookmarks_row_is_too_wide(
        self, menu: str
    ) -> None:
        assert_that(menu_row(menu, f"{DASHED_SESSION} › ")).is_equal_to(f"{DASHED_SESSION} › 0:{SESSION_WINDOW}  Depl…")

    def test_should_keep_the_whole_name_when_a_bookmarks_row_of_wide_characters_fits_the_client(
        self, menu: str
    ) -> None:
        assert_that(menu_row(menu, WIDE_SESSION[:1])).starts_with(f"{WIDE_SESSION} › 0:{SESSION_WINDOW}")

    def test_should_cut_the_end_of_the_name_when_a_bookmarks_row_name_alone_is_wider_than_the_client(
        self, menu: str
    ) -> None:
        assert_that(menu_row(menu, LONG_SESSION[:8])).is_equal_to(f"{LONG_SESSION[:29]}…")

    def test_should_keep_the_start_of_the_toggle_row_when_bookmarks_menu_opens_on_a_narrow_client(
        self, menu: str
    ) -> None:
        assert_that(menu_row(menu, "Remove")).is_equal_to("Remove the bookmark from this…")


@dataclass(frozen=True)
class ChosenOnANarrowClient:
    menu: str
    bookmark: str
    pane_mode: str


class TestBookmarksMenuWithoutBookmarksOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer, screen: Screen) -> ChosenOnANarrowClient:
        pane = screen.shown_pane
        menu = narrow_menu(screen, NARROWEST_WIDTH)
        screen.send(ENTER)
        server.wait_until(lambda: bookmark_of(server, pane) != "", WAIT_TIMEOUT)
        return ChosenOnANarrowClient(menu, bookmark_of(server, pane), server.display("#{pane_in_mode}", pane))

    def test_should_keep_the_start_of_the_no_bookmarks_row_when_bookmarks_menu_opens_on_a_narrow_client(
        self, chosen: ChosenOnANarrowClient
    ) -> None:
        assert_that(menu_row(chosen.menu, "No")).is_equal_to("No bookmarked…")

    def test_should_keep_the_start_of_the_bookmark_row_when_bookmarks_menu_opens_on_a_narrow_client(
        self, chosen: ChosenOnANarrowClient
    ) -> None:
        assert_that(menu_row(chosen.menu, "Bookmark")).is_equal_to("Bookmark th…")

    def test_should_bookmark_the_pane_when_enter_is_pressed_in_bookmarks_menu_without_bookmarks_on_a_narrow_client(
        self, chosen: ChosenOnANarrowClient
    ) -> None:
        assert_that(chosen.bookmark).matches(r"^\d+$")

    def test_should_close_the_tree_when_enter_is_pressed_in_bookmarks_menu_without_bookmarks_on_a_narrow_client(
        self, chosen: ChosenOnANarrowClient
    ) -> None:
        assert_that(chosen.pane_mode).is_equal_to(IN_NO_MODE)


@dataclass(frozen=True)
class ChosenAhead:
    second: str
    shown: str
    table: str


class TestNumberTypedTogetherWithTheBookmarksMenuKey:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer, screen: Screen) -> ChosenAhead:
        first = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", OTHER_SESSION)
        second = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{OTHER_SESSION}:")
        server.tmux("set-option", "-p", "-t", first, "@tamed_bookmark", STAMP)
        server.tmux("set-option", "-p", "-t", second, "@tamed_bookmark", LATER_STAMP)
        screen.send(PREFIX, MENU_KEY, "2")
        server.wait_until(lambda: screen.client_format("#{pane_id}") == second, WAIT_TIMEOUT)
        server.wait_until(lambda: screen.client_format("#{client_key_table}") == ROOT_TABLE, WAIT_TIMEOUT)
        return ChosenAhead(second, screen.client_format("#{pane_id}"), screen.client_format("#{client_key_table}"))

    def test_should_go_to_the_second_bookmark_when_a_number_is_typed_together_with_the_bookmarks_menu_key(
        self, chosen: ChosenAhead
    ) -> None:
        assert_that(chosen.shown).is_equal_to(chosen.second)

    def test_should_go_back_to_the_root_table_when_a_key_typed_together_with_the_bookmarks_menu_key_has_reached_it(
        self, chosen: ChosenAhead
    ) -> None:
        assert_that(chosen.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class Clicked:
    menu: str
    bookmark: str
    pane_mode: str


@pytest.mark.server_settings(MOUSE_ON)
class TestClickOnARowOfTheBookmarksMenu:
    @pytest.fixture(scope="class")
    @classmethod
    def clicked(cls, server: TmuxServer, screen: Screen) -> Clicked:
        pane = screen.shown_pane
        press(screen, MENU_KEY)
        screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
        server.wait_until(lambda: screen.client_format("#{client_key_table}") == ROOT_TABLE, WAIT_TIMEOUT)
        screen.click(BOOKMARK_THIS_PANE)
        menu = screen.wait_for_text_gone(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
        server.wait_until(lambda: bookmark_of(server, pane) != "", CLICK_TIMEOUT)
        return Clicked(menu, bookmark_of(server, pane), server.display("#{pane_mode}", pane))

    def test_should_close_the_bookmarks_menu_when_a_row_of_it_is_clicked(self, clicked: Clicked) -> None:
        assert_that(clicked.menu).does_not_contain(BOOKMARK_THIS_PANE)

    def test_should_leave_the_pane_without_a_bookmark_when_the_bookmark_row_of_the_bookmarks_menu_is_clicked(
        self, clicked: Clicked
    ) -> None:
        assert_that(clicked.bookmark).is_empty()

    def test_should_leave_the_window_tree_open_when_a_row_of_the_bookmarks_menu_is_clicked(
        self, clicked: Clicked
    ) -> None:
        assert_that(clicked.pane_mode).is_equal_to(TREE_MODE)


@dataclass(frozen=True)
class ChosenWithADash:
    menu: str
    session: str


class TestBookmarksMenuGoesToASessionNamedWithADash:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer, screen: Screen) -> ChosenWithADash:
        pane = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", DASHED_SESSION)
        server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", STAMP)
        press(screen, MENU_KEY)
        menu = screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
        screen.send("1")
        server.wait_until(lambda: screen.client_format("#{session_name}") == DASHED_SESSION, WAIT_TIMEOUT)
        return ChosenWithADash(menu, screen.client_format("#{session_name}"))

    def test_should_show_the_whole_session_name_when_bookmarks_menu_lists_a_session_named_with_a_dash(
        self, chosen: ChosenWithADash
    ) -> None:
        assert_that(chosen.menu).contains(f"{DASHED_SESSION} › ")

    def test_should_go_to_the_bookmarked_pane_when_bookmarks_menu_lists_it_under_a_session_named_with_a_dash(
        self, chosen: ChosenWithADash
    ) -> None:
        assert_that(chosen.session).is_equal_to(DASHED_SESSION)


@dataclass(frozen=True)
class ChosenInASharedWindow:
    rows: list[str]
    session: str
    other_window: str


def chosen_after_a_key_in_the_other_session(
    request: pytest.FixtureRequest, server: TmuxServer, screen: Screen, pane: str
) -> ChosenInASharedWindow:
    other = Screen.attach(server, LINKED_SESSION)
    request.addfinalizer(other.kill)
    server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", STAMP)
    rows = rows_of_the_shared_window(screen)
    other.send(TYPED_ELSEWHERE)
    other.wait_for_text(TYPED_ELSEWHERE, WAIT_TIMEOUT)
    choose_the_first_row(server, screen, pane)
    return ChosenInASharedWindow(
        rows, shown_to(server, screen, "#{session_name}"), shown_to(server, other, "#{window_index}")
    )


class TestBookmarkInAWindowLinkedIntoTwoSessions:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, request: pytest.FixtureRequest, server: TmuxServer, screen: Screen) -> ChosenInASharedWindow:
        server.tmux("new-session", "-d", "-s", LINKED_SESSION)
        pane = shared_pane(server)
        link_shared_window(server, LINKED_SESSION)
        return chosen_after_a_key_in_the_other_session(request, server, screen, pane)

    def test_should_list_the_bookmark_under_the_clients_own_session_when_bookmarks_menu_opens_there(
        self, chosen: ChosenInASharedWindow
    ) -> None:
        assert_that(chosen.rows).is_equal_to([f"{SESSION} › {SHARED_INDEX}:{SHARED_WINDOW}"])

    def test_should_go_to_the_bookmark_in_the_clients_own_session_when_a_key_was_typed_in_the_other_session_meanwhile(
        self, chosen: ChosenInASharedWindow
    ) -> None:
        assert_that(chosen.session).is_equal_to(SESSION)

    def test_should_leave_the_window_of_the_other_session_when_bookmarks_menu_goes_to_a_window_linked_into_both(
        self, chosen: ChosenInASharedWindow
    ) -> None:
        assert_that(chosen.other_window).is_equal_to(FIRST_WINDOW_INDEX)


class TestBookmarkInASessionGroup:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, request: pytest.FixtureRequest, server: TmuxServer, screen: Screen) -> ChosenInASharedWindow:
        pane = shared_pane(server)
        server.tmux("new-window", "-d", "-t", f"{SESSION}:{GROUP_WINDOW_INDEX}")
        server.tmux("new-session", "-d", "-t", SESSION, "-s", LINKED_SESSION)
        server.tmux("select-window", "-t", f"{LINKED_SESSION}:{GROUP_WINDOW_INDEX}")
        return chosen_after_a_key_in_the_other_session(request, server, screen, pane)

    def test_should_list_the_bookmark_under_the_clients_own_session_when_bookmarks_menu_opens_in_a_session_group(
        self, chosen: ChosenInASharedWindow
    ) -> None:
        assert_that(chosen.rows).is_equal_to([f"{SESSION} › {SHARED_INDEX}:{SHARED_WINDOW}"])

    def test_should_go_to_the_bookmark_in_the_clients_own_session_when_a_key_was_typed_in_another_of_its_group(
        self, chosen: ChosenInASharedWindow
    ) -> None:
        assert_that(chosen.session).is_equal_to(SESSION)

    def test_should_leave_the_window_of_the_other_session_when_bookmarks_menu_goes_to_a_pane_of_their_group(
        self, chosen: ChosenInASharedWindow
    ) -> None:
        assert_that(chosen.other_window).is_equal_to(GROUP_WINDOW_INDEX)


@dataclass(frozen=True)
class ChosenRow:
    rows: list[str]
    place: str


def chosen_row(server: TmuxServer, screen: Screen, pane: str, rows: list[str]) -> ChosenRow:
    choose_the_first_row(server, screen, pane)
    return ChosenRow(rows, shown_to(server, screen, "#{session_name}:#{window_index}"))


class TestBookmarksMenuForAClientWhoseSessionWasNotUsedLast:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, request: pytest.FixtureRequest, server: TmuxServer, screen: Screen) -> ChosenRow:
        server.tmux("new-session", "-d", "-s", LINKED_SESSION)
        pane = shared_pane(server)
        link_shared_window(server, LINKED_SESSION)
        server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", STAMP)
        other = Screen.attach(server, LINKED_SESSION)
        request.addfinalizer(other.kill)
        server.wait_until(lambda: used_later(server, other, LINKED_SESSION, SESSION), WAIT_TIMEOUT)
        open_menu_for(server, screen)
        return chosen_row(server, screen, pane, shared_rows(screen))

    def test_should_list_the_bookmark_under_the_clients_own_session_when_another_holding_it_was_used_since(
        self, chosen: ChosenRow
    ) -> None:
        assert_that(chosen.rows).is_equal_to([f"{SESSION} › {SHARED_INDEX}:{SHARED_WINDOW}"])

    def test_should_go_to_the_bookmark_in_the_clients_own_session_when_another_holding_it_was_used_since(
        self, chosen: ChosenRow
    ) -> None:
        assert_that(chosen.place).is_equal_to(f"{SESSION}:{SHARED_INDEX}")


class TestBookmarkInALinkedWindowFromASessionWithoutIt:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer, screen: Screen) -> ChosenRow:
        server.tmux("new-session", "-d", "-s", LATER_SESSION)
        server.tmux("new-session", "-d", "-s", OTHER_SESSION)
        pane = shared_pane(server)
        link_shared_window(server, LATER_SESSION)
        server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", STAMP)
        server.wait_until(lambda: used_later(server, screen, LATER_SESSION, SESSION), WAIT_TIMEOUT)
        screen.show(OTHER_SESSION)
        return chosen_row(server, screen, pane, rows_of_the_shared_window(screen))

    def test_should_list_the_bookmark_under_the_session_used_last_when_bookmarks_menu_opens_where_its_window_is_not(
        self, chosen: ChosenRow
    ) -> None:
        assert_that(chosen.rows).is_equal_to([f"{LATER_SESSION} › {LINKED_INDEX}:{SHARED_WINDOW}"])

    def test_should_go_to_the_window_its_row_names_when_bookmarks_menu_opens_where_the_window_is_not(
        self, chosen: ChosenRow
    ) -> None:
        assert_that(chosen.place).is_equal_to(f"{LATER_SESSION}:{LINKED_INDEX}")


@dataclass(frozen=True)
class ClosedMeanwhile:
    pane: str
    shown: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestBookmarkOfAPaneClosedWhileTheMenuIsOpen:
    @pytest.fixture(scope="class")
    @classmethod
    def closed(cls, server: TmuxServer, screen: Screen) -> ClosedMeanwhile:
        pane = shared_pane(server)
        server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", STAMP)
        press(screen, MENU_KEY)
        screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
        server.tmux("kill-pane", "-t", pane)
        screen.send(FIRST_ROW)
        return ClosedMeanwhile(pane, screen.wait_for_text(f"{PANE_NOT_FOUND}{pane}", WAIT_TIMEOUT))

    def test_should_say_the_pane_is_not_found_when_its_bookmark_is_chosen_after_it_closed_under_bookmarks_menu(
        self, closed: ClosedMeanwhile
    ) -> None:
        assert_that(closed.shown).contains(f"{PANE_NOT_FOUND}{closed.pane}")


@dataclass(frozen=True)
class Arrival:
    bookmark: str
    shown: str
    zoomed: str


def arrival_at(server: TmuxServer, screen: Screen, opened_from: str, bookmark: str) -> Arrival:
    server.tmux("set-option", "-p", "-t", bookmark, "@tamed_bookmark", STAMP)
    screen.show(opened_from)
    press(screen, MENU_KEY)
    screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
    choose_the_first_row(server, screen, bookmark)
    arrival = Arrival(bookmark, shown_to(server, screen, "#{pane_id}"), zoom_of(server, bookmark))
    server.tmux("set-option", "-pu", "-t", bookmark, "@tamed_bookmark")
    return arrival


@dataclass(frozen=True)
class ZoomedArrivals:
    elsewhere: Arrival
    beside: Arrival


class TestBookmarkBehindAZoomedPane:
    @pytest.fixture(scope="class")
    @classmethod
    def arrivals(cls, server: TmuxServer, screen: Screen) -> ZoomedArrivals:
        start = screen.shown_pane
        zoomed_elsewhere, hidden_elsewhere = split_window(server)
        server.tmux("resize-pane", "-Z", "-t", zoomed_elsewhere)
        zoomed_here, hidden_here = split_window(server)
        server.tmux("resize-pane", "-Z", "-t", zoomed_here)
        return ZoomedArrivals(
            arrival_at(server, screen, start, hidden_elsewhere), arrival_at(server, screen, zoomed_here, hidden_here)
        )

    def test_should_keep_the_window_zoomed_when_bookmarks_menu_goes_to_a_pane_hidden_by_the_zoom(
        self, arrivals: ZoomedArrivals
    ) -> None:
        assert_that(arrivals.elsewhere.zoomed).is_equal_to(ZOOMED)

    def test_should_show_the_hidden_pane_when_bookmarks_menu_goes_to_a_pane_hidden_by_the_zoom(
        self, arrivals: ZoomedArrivals
    ) -> None:
        assert_that(arrivals.elsewhere.shown).is_equal_to(arrivals.elsewhere.bookmark)

    def test_should_keep_the_window_zoomed_when_bookmarks_menu_goes_to_a_pane_beside_the_zoomed_pane_it_opened_over(
        self, arrivals: ZoomedArrivals
    ) -> None:
        assert_that(arrivals.beside.zoomed).is_equal_to(ZOOMED)

    def test_should_move_the_zoom_onto_the_bookmark_when_bookmarks_menu_goes_to_a_pane_beside_the_zoomed_one(
        self, arrivals: ZoomedArrivals
    ) -> None:
        assert_that(arrivals.beside.shown).is_equal_to(arrivals.beside.bookmark)


class TestBookmarkBesideThePaneOfTheTree:
    @pytest.fixture(scope="class")
    @classmethod
    def arrival(cls, server: TmuxServer, screen: Screen) -> Arrival:
        opened_from, bookmark = split_window(server)
        return arrival_at(server, screen, opened_from, bookmark)

    def test_should_leave_the_window_unzoomed_when_bookmarks_menu_goes_to_another_pane_of_the_window_of_the_tree(
        self, arrival: Arrival
    ) -> None:
        assert_that(arrival.zoomed).is_equal_to(UNZOOMED)

    def test_should_make_the_bookmark_the_shown_pane_when_bookmarks_menu_goes_to_another_pane_of_the_window_of_the_tree(
        self, arrival: Arrival
    ) -> None:
        assert_that(arrival.shown).is_equal_to(arrival.bookmark)


@dataclass(frozen=True)
class MarkedFromTheMenu:
    menu: str
    bookmark: str


class TestBookmarkThisPaneFromTheMenu:
    @pytest.fixture(scope="class")
    @classmethod
    def marked(cls, server: TmuxServer, screen: Screen) -> MarkedFromTheMenu:
        pane = screen.shown_pane
        press(screen, MENU_KEY)
        menu = screen.wait_for_text(BOOKMARK_THIS_PANE, WAIT_TIMEOUT)
        screen.send(TOGGLE_KEY)
        server.wait_until(lambda: bookmark_of(server, pane) != "", WAIT_TIMEOUT)
        return MarkedFromTheMenu(menu, bookmark_of(server, pane))

    def test_should_say_there_are_no_bookmarks_when_bookmarks_menu_opens_without_any(
        self, marked: MarkedFromTheMenu
    ) -> None:
        assert_that(marked.menu).contains(NO_BOOKMARKS)

    def test_should_bookmark_the_pane_when_its_row_in_the_bookmarks_menu_is_chosen(
        self, marked: MarkedFromTheMenu
    ) -> None:
        assert_that(marked.bookmark).matches(r"^\d+$")


@dataclass(frozen=True)
class Flags:
    pane_prefix: str
    window_prefix: str
    session_prefix: str
    tree: str


class TestBookmarkFlagsInTheTrees:
    @pytest.fixture(scope="class")
    @classmethod
    def flags(cls, server: TmuxServer, screen: Screen) -> Flags:
        server.tmux("set-option", "-p", "-t", screen.shown_pane, "@tamed_bookmark", STAMP)
        press(screen, "s")
        return Flags(
            server.global_option("@tamed_tree_pane_prefix"),
            server.global_option("@tamed_tree_window_prefix"),
            server.global_option("@tamed_tree_session_prefix"),
            screen.wait_for_text(STAR, WAIT_TIMEOUT),
        )

    def test_should_show_the_pane_flag_in_the_trees_when_tamed_tree_pane_prefix_is_unset(self, flags: Flags) -> None:
        assert_that(flags.pane_prefix).is_equal_to(PANE_FLAG)

    def test_should_show_the_window_flag_in_the_trees_when_tamed_tree_window_prefix_is_unset(
        self, flags: Flags
    ) -> None:
        assert_that(flags.window_prefix).is_equal_to(WINDOW_FLAG)

    def test_should_show_the_session_flag_in_the_trees_when_tamed_tree_session_prefix_is_unset(
        self, flags: Flags
    ) -> None:
        assert_that(flags.session_prefix).is_equal_to(SESSION_FLAG)

    def test_should_star_the_session_of_a_bookmarked_pane_when_the_session_tree_opens(self, flags: Flags) -> None:
        assert_that(flags.tree).contains(STAR)


@pytest.mark.server_settings(f"set -g @tamed_tree_pane_prefix '{USER_PREFIX}'")
class TestTreePrefixTheUserSet:
    @pytest.fixture(scope="class")
    @classmethod
    def pane_prefix(cls, server: TmuxServer) -> str:
        return server.global_option("@tamed_tree_pane_prefix")

    def test_should_keep_the_users_pane_prefix_when_bookmarks_load_shows_its_flags(self, pane_prefix: str) -> None:
        assert_that(pane_prefix).is_equal_to(USER_PREFIX)


@dataclass(frozen=True)
class AdoptedPrefixes:
    pane: str
    window: str
    session: str


@pytest.mark.server_settings(
    "set -g @tamed_tree_pane_prefix '#{E:@bookmark_pane_flag}'",
    "set -g @tamed_tree_window_prefix '#{E:@bookmark_window_flag}'",
    "set -g @tamed_tree_session_prefix '#{E:@bookmark_session_flag}'",
)
class TestTreePrefixesSetToTheHelpersFlags:
    @pytest.fixture(scope="class")
    @classmethod
    def prefixes(cls, server: TmuxServer) -> AdoptedPrefixes:
        return AdoptedPrefixes(
            server.global_option("@tamed_tree_pane_prefix"),
            server.global_option("@tamed_tree_window_prefix"),
            server.global_option("@tamed_tree_session_prefix"),
        )

    def test_should_show_the_pane_flag_when_tamed_tree_pane_prefix_named_the_helpers_flag(
        self, prefixes: AdoptedPrefixes
    ) -> None:
        assert_that(prefixes.pane).is_equal_to(PANE_FLAG)

    def test_should_show_the_window_flag_when_tamed_tree_window_prefix_named_the_helpers_flag(
        self, prefixes: AdoptedPrefixes
    ) -> None:
        assert_that(prefixes.window).is_equal_to(WINDOW_FLAG)

    def test_should_show_the_session_flag_when_tamed_tree_session_prefix_named_the_helpers_flag(
        self, prefixes: AdoptedPrefixes
    ) -> None:
        assert_that(prefixes.session).is_equal_to(SESSION_FLAG)


@dataclass(frozen=True)
class PrefixesAfterTurningOff:
    pane: str
    window: str
    session: str


def prefix_if_set(server: TmuxServer, name: str) -> str:
    return server.tmux("show-options", "-gq", name)


class TestBookmarksTurnedOffAfterTheyLoaded:
    @pytest.fixture(scope="class")
    @classmethod
    def prefixes(cls, server: TmuxServer) -> PrefixesAfterTurningOff:
        server.tmux("set-option", "-g", "@tamed_tree_session_prefix", USER_PREFIX)
        server.tmux("set-option", "-g", "@tamed_bookmarks", "off")
        plugin.load(server)
        return PrefixesAfterTurningOff(
            prefix_if_set(server, "@tamed_tree_pane_prefix"),
            prefix_if_set(server, "@tamed_tree_window_prefix"),
            server.global_option("@tamed_tree_session_prefix"),
        )

    def test_should_unset_tamed_tree_pane_prefix_when_tamed_bookmarks_is_turned_off_and_tamed_loads_again(
        self, prefixes: PrefixesAfterTurningOff
    ) -> None:
        assert_that(prefixes.pane).is_empty()

    def test_should_unset_tamed_tree_window_prefix_when_tamed_bookmarks_is_turned_off_and_tamed_loads_again(
        self, prefixes: PrefixesAfterTurningOff
    ) -> None:
        assert_that(prefixes.window).is_empty()

    def test_should_keep_a_tamed_tree_session_prefix_the_user_set_when_tamed_bookmarks_is_turned_off(
        self, prefixes: PrefixesAfterTurningOff
    ) -> None:
        assert_that(prefixes.session).is_equal_to(USER_PREFIX)


@dataclass(frozen=True)
class Migrated:
    bookmark: str
    helper_bookmark: str


@pytest.mark.previous_setup
class TestBookmarksTheHelperSet:
    @pytest.fixture(scope="class")
    @classmethod
    def migrated(cls, server: TmuxServer) -> Migrated:
        pane = server.display("#{pane_id}")
        server.tmux("set-option", "-p", "-t", pane, "@bookmark", STAMP)
        plugin.load(server)
        return Migrated(bookmark_of(server, pane), server.display(HELPER_BOOKMARK, pane))

    def test_should_move_the_helpers_bookmark_onto_tamed_bookmark_when_bookmarks_load_runs(
        self, migrated: Migrated
    ) -> None:
        assert_that(migrated.bookmark).is_equal_to(STAMP)

    def test_should_unset_the_helpers_bookmark_when_bookmarks_load_has_moved_it(self, migrated: Migrated) -> None:
        assert_that(migrated.helper_bookmark).is_empty()


@dataclass(frozen=True)
class Keys:
    toggle: str
    menu: str
    default_toggle: str


@pytest.mark.server_settings(
    f"set -g @tamed_bookmarks_toggle_key {CHOSEN_TOGGLE_KEY}",
    f"set -g @tamed_bookmarks_menu_key {CHOSEN_MENU_KEY}",
)
class TestBookmarkKeysChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def keys(cls, server: TmuxServer) -> Keys:
        return Keys(server.binding(CHOSEN_TOGGLE_KEY), server.binding(CHOSEN_MENU_KEY), server.binding(TOGGLE_KEY))

    def test_should_bind_the_chosen_key_when_tamed_bookmarks_toggle_key_is_set(self, keys: Keys) -> None:
        assert_that(keys.toggle).contains("tamed-bookmarks toggle ")

    def test_should_bind_the_chosen_key_when_tamed_bookmarks_menu_key_is_set(self, keys: Keys) -> None:
        assert_that(keys.menu).contains("tamed-bookmarks menu ")

    def test_should_leave_the_default_key_unbound_when_tamed_bookmarks_toggle_key_is_set(self, keys: Keys) -> None:
        assert_that(keys.default_toggle).is_empty()
