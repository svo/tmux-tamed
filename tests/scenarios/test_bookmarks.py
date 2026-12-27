import re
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


def bookmark_of(server: TmuxServer, pane: str) -> str:
    return server.display(BOOKMARK, pane)


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def client_format(server: TmuxServer, screen: Screen, fmt: str) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, fmt)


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
        server.wait_until(lambda: client_format(server, screen, "#{session_name}") == OTHER_SESSION, WAIT_TIMEOUT)
        server.wait_until(lambda: server.display("#{pane_in_mode}", start) == IN_NO_MODE, WAIT_TIMEOUT)
        return Chosen(client_format(server, screen, "#{session_name}"), server.display("#{pane_in_mode}", start), menu)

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
        server.wait_until(lambda: client_format(server, screen, "#{pane_id}") == second, WAIT_TIMEOUT)
        server.wait_until(lambda: client_format(server, screen, "#{client_key_table}") == ROOT_TABLE, WAIT_TIMEOUT)
        return ChosenAhead(
            second, client_format(server, screen, "#{pane_id}"), client_format(server, screen, "#{client_key_table}")
        )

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
        server.wait_until(lambda: client_format(server, screen, "#{client_key_table}") == ROOT_TABLE, WAIT_TIMEOUT)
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
        server.wait_until(lambda: client_format(server, screen, "#{session_name}") == DASHED_SESSION, WAIT_TIMEOUT)
        return ChosenWithADash(menu, client_format(server, screen, "#{session_name}"))

    def test_should_show_the_whole_session_name_when_bookmarks_menu_lists_a_session_named_with_a_dash(
        self, chosen: ChosenWithADash
    ) -> None:
        assert_that(chosen.menu).contains(f"{DASHED_SESSION} › ")

    def test_should_go_to_the_bookmarked_pane_when_bookmarks_menu_lists_it_under_a_session_named_with_a_dash(
        self, chosen: ChosenWithADash
    ) -> None:
        assert_that(chosen.session).is_equal_to(DASHED_SESSION)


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
