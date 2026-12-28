import re
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import LATE_FZF, LATE_FZF_NOTICE, SESSION, TmuxServer

PREFIX = "C-b"
PALETTE_KEY = "P"
EARLIER_KEY = "U"
EARLIER_BINDING = "#{q;d:@tamed_command}/tamed-palette open #{q:client_name}"
PROMPT = "Command:"
TITLE = " Commands "
ONE_MATCH = " 1/"
NO_MATCH = " 0/"
ALL_LOADED = re.compile(r" ([1-9][0-9]*)/\1\b")
POPUP_TIMEOUT = 10.0
RENAME_TIMEOUT = 5.0
HELD_KEYS_TIMEOUT = 2.0
PREFIX_NAME = "quokka"
ROOT_NAME = "jujube"
QUOTE_NAME = "apricot"
OWN_NOTE = "Run a key binding from a searchable list"
COPY_MODE_NOTE = "Quince in copy mode"
MOUSE_NOTE = "Mulberry on the status line"
HOLDING_NOTE = "Pass the first key typed before the sessions menu opened on to it"
TYPE_AHEAD_NOTE = "Drop the keys typed before the switcher opened"
PALETTE_TYPE_AHEAD_NOTE = "Drop the keys typed before the palette opened"
SEARCH_TYPE_AHEAD_NOTE = "Drop the keys typed before the search opened"
NOTES_TYPE_AHEAD_NOTE = "Drop the keys typed before the notes finder opened"
PRINTING_NOTE = "Show the fruit of the day"
PRINTED = "persimmon"
FAILING_NOTE = "Read a settings file that is not there"
MISSING_FILE = "/nowhere/kumquat.conf"
FAILED = "kumquat"
TYPED_QUERY = "wombat"
HELD_TEXT = "echo held-$((6 * 7))"
HELD_MARK = "held-"
ROOT_TABLE = "root"
PICK_OPTION = "@tamed_palette_pick_"
STALE_NAME = "stale-pick"
FIRST_ROW_NAME = "aardvark"
SECOND_ROW_NAME = "aardwolf"
LONG_NOTE = "Rename the window to bilby, after the marsupial of the desert"
LONG_KEY = "Z"
LONG_ROW = f"{LONG_NOTE}  {PREFIX} {LONG_KEY}"
LONG_QUERY = "bilby"
NARROW_WIDTH = "80"
SHORTEST_HEIGHT = "6"
TOO_SHORT_HEIGHT = "5"
TOO_SHORT = "The terminal is too short to list the key bindings"
PREFIX_NOTE = f"Name the window {PREFIX_NAME}"
LETTERS_IN_ORDER = "qka"
PART_OF_A_WORD = "okka"
SESSION_PREFIX = "C-a"
SESSION_PREFIX_ROW = f"{PREFIX_NOTE}  {SESSION_PREFIX} Y"


def window_name(server: TmuxServer) -> str:
    return server.display("#{window_name}")


def opened(screen: Screen, key: str = PALETTE_KEY, prefix: str = PREFIX) -> None:
    screen.send(prefix, key)
    screen.wait_for_capture(lambda capture: PROMPT in capture and ALL_LOADED.search(capture) is not None, POPUP_TIMEOUT)


def closed(screen: Screen) -> None:
    screen.send("Escape")
    screen.wait_for_text_gone(TITLE, POPUP_TIMEOUT)


def chosen(screen: Screen, query: str, key: str = PALETTE_KEY) -> None:
    opened(screen, key)
    screen.send(query)
    screen.wait_for_text(ONE_MATCH, POPUP_TIMEOUT)
    screen.send("Enter")


def run_chosen(server: TmuxServer, screen: Screen, query: str, key: str = PALETTE_KEY) -> str:
    chosen(screen, query, key)
    server.wait_until(lambda: window_name(server) == query, RENAME_TIMEOUT)
    return window_name(server)


def shown_after(screen: Screen, query: str, text: str) -> str:
    chosen(screen, query)
    screen.wait_for_text_gone(TITLE, POPUP_TIMEOUT)
    return screen.wait_for_text(text, POPUP_TIMEOUT)


def matches_of(screen: Screen, query: str, count: str = NO_MATCH) -> str:
    opened(screen)
    screen.send(query)
    shown = screen.wait_for_capture(lambda capture: query in capture and count in capture, POPUP_TIMEOUT)
    screen.send("C-u")
    closed(screen)
    return shown


def pane_text(server: TmuxServer, pane: str) -> str:
    return server.tmux("capture-pane", "-p", "-t", pane)


def held_in(server: TmuxServer, pane: str) -> str:
    server.wait_until(lambda: HELD_MARK in pane_text(server, pane), HELD_KEYS_TIMEOUT)
    return pane_text(server, pane)


def key_table(server: TmuxServer, screen: Screen) -> str:
    server.wait_until(lambda: screen.client_format("#{client_key_table}") == ROOT_TABLE, POPUP_TIMEOUT)
    return screen.client_format("#{client_key_table}")


def server_options(server: TmuxServer) -> str:
    return server.tmux("show-options", "-s")


@dataclass(frozen=True)
class Ran:
    prefix_key: str
    root_key: str
    quote_key: str
    options: str


@pytest.mark.server_settings(
    f"bind-key -N 'Name the window {PREFIX_NAME}' Y rename-window {PREFIX_NAME}",
    f"bind-key -n -N 'Name the window {ROOT_NAME}' M-y rename-window {ROOT_NAME}",
    f"bind-key -N 'Name the window {QUOTE_NAME}' \"'\" rename-window {QUOTE_NAME}",
)
class TestPaletteRunsTheChosenBinding:
    @pytest.fixture(scope="class")
    @classmethod
    def ran(cls, server: TmuxServer, screen: Screen) -> Ran:
        prefix_key = run_chosen(server, screen, PREFIX_NAME)
        root_key = run_chosen(server, screen, ROOT_NAME)
        quote_key = run_chosen(server, screen, QUOTE_NAME)
        return Ran(prefix_key, root_key, quote_key, server_options(server))

    def test_should_run_a_prefix_key_when_palette_choose_leaves_it_for_the_key(self, ran: Ran) -> None:
        assert_that(ran.prefix_key).is_equal_to(PREFIX_NAME)

    def test_should_run_a_root_key_when_palette_choose_leaves_it_for_the_key(self, ran: Ran) -> None:
        assert_that(ran.root_key).is_equal_to(ROOT_NAME)

    def test_should_run_a_key_named_with_a_quote_when_palette_choose_leaves_it_for_the_key(self, ran: Ran) -> None:
        assert_that(ran.quote_key).is_equal_to(QUOTE_NAME)

    def test_should_leave_no_pick_behind_when_the_chosen_binding_has_run(self, ran: Ran) -> None:
        assert_that(ran.options).does_not_contain(PICK_OPTION)


@dataclass(frozen=True)
class Shown:
    output: str
    error: str


@pytest.mark.server_settings(
    "set -g display-time 10000",
    f"bind-key -N '{PRINTING_NOTE}' Y display-message -p {PRINTED}",
    f"bind-key -N '{FAILING_NOTE}' Z source-file {MISSING_FILE}",
)
class TestPaletteShowsWhatAPickedBindingPrints:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> Shown:
        output = shown_after(screen, PRINTING_NOTE, PRINTED)
        return Shown(output, shown_after(screen, FAILING_NOTE, FAILED))

    def test_should_show_the_output_of_the_chosen_binding_when_palette_choose_runs_it(self, shown: Shown) -> None:
        assert_that(shown.output).contains(PRINTED)

    def test_should_show_the_error_of_the_chosen_binding_when_palette_choose_runs_it(self, shown: Shown) -> None:
        assert_that(shown.error).contains(FAILED)


@dataclass(frozen=True)
class TypedStraightAfterTheKey:
    prompt: str
    pane: str


class TestPaletteTakesTextTypedStraightAfterTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedStraightAfterTheKey:
        pane = server.display("#{pane_id}", SESSION)
        screen.send(PREFIX, PALETTE_KEY)
        screen.send(TYPED_QUERY)
        prompt = screen.wait_for_text(f"{PROMPT} {TYPED_QUERY}", POPUP_TIMEOUT)
        closed(screen)
        return TypedStraightAfterTheKey(prompt, pane_text(server, pane))

    def test_should_search_for_text_typed_straight_after_the_key_when_the_palette_opens(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.prompt).contains(f"{PROMPT} {TYPED_QUERY}")

    def test_should_leave_the_pane_without_text_typed_straight_after_the_key_when_the_palette_opens(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.pane).does_not_contain(TYPED_QUERY)


@dataclass(frozen=True)
class Closed:
    pane: str
    table: str
    window: str
    options: str


class TestPaletteClosedAfterKeysSentWithTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def closed(cls, server: TmuxServer, screen: Screen) -> Closed:
        pane = server.display("#{pane_id}", SESSION)
        pid = screen.client_format("#{client_pid}")
        server.tmux("set-option", "-s", f"{PICK_OPTION}{pid}", f"rename-window {STALE_NAME}")
        screen.send(PREFIX, PALETTE_KEY, HELD_TEXT, "Enter")
        screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
        closed(screen)
        table = key_table(server, screen)
        held = held_in(server, pane)
        return Closed(held, table, window_name(server), server_options(server))

    def test_should_leave_the_pane_without_the_held_text_when_the_palette_closes(self, closed: Closed) -> None:
        assert_that(closed.pane).does_not_contain(HELD_MARK)

    def test_should_put_the_client_back_in_the_root_table_when_the_palette_closes(self, closed: Closed) -> None:
        assert_that(closed.table).is_equal_to(ROOT_TABLE)

    def test_should_not_run_a_pick_an_earlier_client_left_when_the_palette_closes_without_one(
        self, closed: Closed
    ) -> None:
        assert_that(closed.window).is_not_equal_to(STALE_NAME)

    def test_should_remove_a_pick_an_earlier_client_left_when_the_palette_opens(self, closed: Closed) -> None:
        assert_that(closed.options).does_not_contain(PICK_OPTION)


@dataclass(frozen=True)
class EarlyEnter:
    window: str
    capture: str


@pytest.mark.server_stubs(LATE_FZF)
@pytest.mark.server_settings(
    f"bind-key -N 'Aardvark the window' F7 rename-window {FIRST_ROW_NAME}",
    f"bind-key -N 'Aardwolf the window' F8 rename-window {SECOND_ROW_NAME}",
)
class TestPaletteEnterBeforeFzfHasSetUpTheTerminal:
    @pytest.fixture(scope="class")
    @classmethod
    def early(cls, server: TmuxServer, screen: Screen) -> EarlyEnter:
        before = window_name(server)
        screen.send(PREFIX, PALETTE_KEY)
        screen.wait_for_text(LATE_FZF_NOTICE, POPUP_TIMEOUT)
        screen.send("Enter")
        capture = screen.wait_for_text_gone(TITLE, POPUP_TIMEOUT)
        server.wait_until(lambda: window_name(server) != before, RENAME_TIMEOUT)
        return EarlyEnter(window_name(server), capture)

    def test_should_run_the_first_row_when_enter_reaches_palette_choose_before_fzf_has_set_up_the_terminal(
        self, early: EarlyEnter
    ) -> None:
        assert_that(early.window).is_equal_to(FIRST_ROW_NAME)

    def test_should_close_the_palette_when_enter_reaches_palette_choose_before_fzf_has_set_up_the_terminal(
        self, early: EarlyEnter
    ) -> None:
        assert_that(early.capture).does_not_contain(TITLE)


@pytest.mark.server_settings(f"bind-key -N 'Name the window {PREFIX_NAME}' Y rename-window {PREFIX_NAME}")
class TestPaletteFromTheKeyAnEarlierReleaseBound:
    @pytest.fixture(scope="class")
    @classmethod
    def name(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("bind-key", EARLIER_KEY, "run-shell", "-b", EARLIER_BINDING)
        return run_chosen(server, screen, PREFIX_NAME, EARLIER_KEY)

    def test_should_run_the_chosen_binding_when_palette_open_runs_from_the_key_an_earlier_release_bound(
        self, name: str
    ) -> None:
        assert_that(name).is_equal_to(PREFIX_NAME)


@dataclass(frozen=True)
class Listed:
    own: str
    copy_mode: str
    mouse: str
    holding: str
    type_ahead: str
    palette_type_ahead: str
    search_type_ahead: str
    notes_type_ahead: str


@pytest.mark.server_settings(
    f"bind-key -T copy-mode-vi -N '{COPY_MODE_NOTE}' Q send-keys -X cancel",
    f"bind-key -n -N '{MOUSE_NOTE}' MouseDown3Status display-message mulberry",
)
class TestPaletteLeavesOutKeysItCannotRun:
    @pytest.fixture(scope="class")
    @classmethod
    def listed(cls, screen: Screen) -> Listed:
        return Listed(
            matches_of(screen, OWN_NOTE),
            matches_of(screen, COPY_MODE_NOTE),
            matches_of(screen, MOUSE_NOTE),
            matches_of(screen, HOLDING_NOTE),
            matches_of(screen, TYPE_AHEAD_NOTE),
            matches_of(screen, PALETTE_TYPE_AHEAD_NOTE),
            matches_of(screen, SEARCH_TYPE_AHEAD_NOTE),
            matches_of(screen, NOTES_TYPE_AHEAD_NOTE),
        )

    def test_should_leave_out_its_own_key_when_palette_load_has_bound_it(self, listed: Listed) -> None:
        assert_that(listed.own).contains(NO_MATCH)

    def test_should_leave_out_copy_mode_keys_when_the_palette_lists_the_keys(self, listed: Listed) -> None:
        assert_that(listed.copy_mode).contains(NO_MATCH)

    def test_should_leave_out_mouse_keys_when_the_palette_lists_the_keys(self, listed: Listed) -> None:
        assert_that(listed.mouse).contains(NO_MATCH)

    def test_should_leave_out_the_keys_that_hold_what_is_typed_before_a_menu_opens_when_the_palette_lists_the_keys(
        self, listed: Listed
    ) -> None:
        assert_that(listed.holding).contains(NO_MATCH)

    def test_should_leave_out_the_switchers_type_ahead_key_when_the_palette_lists_the_keys(
        self, listed: Listed
    ) -> None:
        assert_that(listed.type_ahead).contains(NO_MATCH)

    def test_should_leave_out_its_own_type_ahead_key_when_the_palette_lists_the_keys(self, listed: Listed) -> None:
        assert_that(listed.palette_type_ahead).contains(NO_MATCH)

    def test_should_leave_out_the_type_ahead_key_of_the_search_when_the_palette_lists_the_keys(
        self, listed: Listed
    ) -> None:
        assert_that(listed.search_type_ahead).contains(NO_MATCH)

    def test_should_leave_out_the_type_ahead_key_of_the_notes_finder_when_the_palette_lists_the_keys(
        self, listed: Listed
    ) -> None:
        assert_that(listed.notes_type_ahead).contains(NO_MATCH)


@dataclass(frozen=True)
class Matched:
    letters_in_order: str
    part_of_a_word: str


@pytest.mark.server_settings(f"bind-key -N '{PREFIX_NOTE}' Y rename-window {PREFIX_NAME}")
class TestPaletteMatchesWordsAsTyped:
    @pytest.fixture(scope="class")
    @classmethod
    def matched(cls, screen: Screen) -> Matched:
        return Matched(matches_of(screen, LETTERS_IN_ORDER), matches_of(screen, PART_OF_A_WORD, ONE_MATCH))

    def test_should_list_no_row_when_the_typed_word_holds_only_letters_of_a_note_in_order(
        self, matched: Matched
    ) -> None:
        assert_that(matched.letters_in_order).contains(NO_MATCH)

    def test_should_list_the_row_when_the_typed_word_is_part_of_a_word_of_its_note(self, matched: Matched) -> None:
        assert_that(matched.part_of_a_word).contains(PREFIX_NOTE)


@pytest.mark.server_settings(f"bind-key -N '{PREFIX_NOTE}' Y rename-window {PREFIX_NAME}")
class TestPaletteInASessionWithItsOwnPrefix:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("set-option", "-t", SESSION, "prefix", SESSION_PREFIX)
        opened(screen, prefix=SESSION_PREFIX)
        screen.send(PREFIX_NAME)
        return screen.wait_for_capture(lambda capture: ONE_MATCH in capture and PREFIX_NOTE in capture, POPUP_TIMEOUT)

    def test_should_show_the_sessions_own_prefix_beside_a_prefix_key_when_the_session_has_one(self, shown: str) -> None:
        assert_that(shown).contains(SESSION_PREFIX_ROW)


@pytest.mark.server_settings(f"bind-key -N '{LONG_NOTE}' {LONG_KEY} rename-window bilby")
class TestPaletteOnTheShortestClientItFits:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> str:
        screen.resize(NARROW_WIDTH)
        screen.resize_height(SHORTEST_HEIGHT)
        opened(screen)
        screen.send(LONG_QUERY)
        return screen.wait_for_capture(lambda capture: ONE_MATCH in capture and LONG_ROW in capture, POPUP_TIMEOUT)

    def test_should_show_the_row_enter_would_run_when_the_client_is_six_lines_high(self, shown: str) -> None:
        assert_that(shown).contains(LONG_NOTE)

    def test_should_show_the_key_at_the_end_of_a_long_row_when_the_client_is_eighty_columns_wide(
        self, shown: str
    ) -> None:
        assert_that(shown).contains(LONG_ROW)


@dataclass(frozen=True)
class Refused:
    shown: str
    pane: str


@pytest.mark.server_settings("set -g display-time 10000")
class TestPaletteOnAClientTooShortForARow:
    @pytest.fixture(scope="class")
    @classmethod
    def refused(cls, server: TmuxServer, screen: Screen) -> Refused:
        pane = server.display("#{pane_id}", SESSION)
        screen.resize(NARROW_WIDTH)
        screen.resize_height(TOO_SHORT_HEIGHT)
        screen.send(PREFIX, PALETTE_KEY)
        shown = screen.wait_for_text(TOO_SHORT, POPUP_TIMEOUT)
        screen.send(HELD_TEXT, "Enter")
        return Refused(shown, held_in(server, pane))

    def test_should_say_the_terminal_is_too_short_when_the_client_is_five_lines_high(self, refused: Refused) -> None:
        assert_that(refused.shown).contains(TOO_SHORT)

    def test_should_hand_the_keys_typed_next_to_the_pane_when_the_client_is_too_short_for_the_palette(
        self, refused: Refused
    ) -> None:
        assert_that(refused.pane).contains(HELD_MARK)
