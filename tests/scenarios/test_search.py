from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import HEIGHT, WIDTH, TmuxServer

PREFIX = "C-b"
SEARCH_KEY = "F"
PROMPT = "Search:"
SEARCH_TITLE = " Search panes "
ONE_MATCH = " 1/"
POPUP_TIMEOUT = 10.0
JUMP_TIMEOUT = 5.0
OTHER_SESSION = "orchard"
MATCH = "kumquat"
LINES = f"seq 1 40; echo {MATCH}; seq 41 80; sleep 600"
IN_COPY_MODE = "1"
BACKSLASHED_SESSION = "ops\\temp"
LISTED_BACKSLASHED_SESSION = "ops\\\\temp"
BACKSLASHED_MATCH = "persimmon"
BACKSLASHED_LINES = f"echo {BACKSLASHED_MATCH}; sleep 600"
SCREEN_SIZE = ("-x", WIDTH, "-y", str(int(HEIGHT) - 1))
LONG_LINE = "head " + "a" * 230 + " wrapped needle here " + "b" * 40
SECOND_ROW = LONG_LINE[int(WIDTH) :]
WORD_COLUMN = str(SECOND_ROW.index("needle"))
WRAPPED_QUERY = "needle here"
WRAPPED_LINES = (
    f"seq 1 60; printf '%s\\n' '{LONG_LINE}'; seq 61 360; "
    "printf '%s\\n' 'another needle far below'; seq 361 380; sleep 600"
)
LAST_WRAPPED = "380"
BELOW_AN_EMPTY_ROW = f"printf '\\nfirst\\n%s\\nanother needle below\\n' '{LONG_LINE}'; sleep 600"
LAST_BELOW_AN_EMPTY_ROW = "another needle below"
WIDE_LINE = "w" * 140
PAIRED_LINES = (
    "i=1; while [ $i -le 40 ]; do "
    f"printf 'wide %03d {WIDE_LINE}\\nshort %03d common\\n' $i $i; i=$((i + 1)); done; sleep 600"
)
LAST_PAIRED = "short 040 common"
PAIRED_QUERY = "020 common"
PAIRED_CHOICE = "short 020 common"
PRINTED = "printed"
OLD_THEN_NEW = (
    f"printf 'old line %05d\\n' $(seq 1 100); tmux wait-for {PRINTED}; "
    "printf 'new line %05d\\n' $(seq 1 150); sleep 600"
)
LAST_OLD = "old line 00100"
LAST_NEW = "new line 00150"
NEW_CHOICE = "new line 00077"
HISTORY_LIMIT = "set -g history-limit 100"
STREAM_THEN_MORE = (
    f"printf 'stream line %05d\\n' $(seq 1 300); tmux wait-for {PRINTED}; "
    "printf 'extra line %05d\\n' $(seq 1 11); sleep 600"
)
LAST_STREAM = "stream line 00300"
LAST_EXTRA = "extra line 00011"
STREAM_CHOICE = "stream line 00200"


@dataclass(frozen=True)
class Jumped:
    session: str
    in_mode: str
    cursor_line: str


@dataclass(frozen=True)
class Cursor:
    line: str
    column: str


def client_format(server: TmuxServer, screen: Screen, fmt: str) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, fmt)


def background_pane(server: TmuxServer, command: str, *size: str) -> str:
    return server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", OTHER_SESSION, *size, command)


def rows_of(server: TmuxServer, pane: str) -> list[str]:
    return server.tmux("capture-pane", "-p", "-S", "-", "-t", pane).splitlines()


def wait_for_row(server: TmuxServer, pane: str, row: str) -> None:
    server.wait_until(lambda: row in rows_of(server, pane), JUMP_TIMEOUT)


def matched_once(capture: str, query: str) -> bool:
    return any(f"{PROMPT} {query} " in row and ONE_MATCH in row for row in capture.splitlines())


def open_search(screen: Screen, query: str) -> None:
    screen.send(PREFIX, SEARCH_KEY)
    screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
    screen.send(query)
    screen.wait_for_capture(lambda capture: matched_once(capture, query), POPUP_TIMEOUT)


def enter(screen: Screen) -> None:
    screen.send("Enter")
    screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)


def cursor_of(server: TmuxServer, pane: str) -> Cursor:
    return Cursor(server.expand("#{copy_cursor_line}", pane), server.display("#{copy_cursor_x}", pane))


class TestSearchGoesToTheChosenLine:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Jumped:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION, LINES)
        server.wait_until(
            lambda: MATCH in server.tmux("capture-pane", "-p", "-S", "-", "-t", f"{OTHER_SESSION}:"), JUMP_TIMEOUT
        )
        open_search(screen, MATCH)
        screen.send("Enter")
        server.wait_until(lambda: client_format(server, screen, "#{pane_in_mode}") == IN_COPY_MODE, JUMP_TIMEOUT)
        return Jumped(
            client_format(server, screen, "#{session_name}"),
            client_format(server, screen, "#{pane_in_mode}"),
            client_format(server, screen, "#{copy_cursor_line}"),
        )

    def test_should_go_to_the_session_of_the_match_when_search_choose_returns_it(self, jumped: Jumped) -> None:
        assert_that(jumped.session).is_equal_to(OTHER_SESSION)

    def test_should_show_the_pane_in_copy_mode_when_search_open_has_gone_there(self, jumped: Jumped) -> None:
        assert_that(jumped.in_mode).is_equal_to(IN_COPY_MODE)

    def test_should_put_the_cursor_on_the_match_when_search_load_has_bound_the_key(self, jumped: Jumped) -> None:
        assert_that(jumped.cursor_line).is_equal_to(MATCH)


class TestSearchListsASessionWhoseNameHoldsABackslash:
    @pytest.fixture(scope="class")
    @classmethod
    def listed(cls, server: TmuxServer, screen: Screen) -> str:
        pane = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", BACKSLASHED_SESSION, BACKSLASHED_LINES)
        server.wait_until(lambda: BACKSLASHED_MATCH in server.tmux("capture-pane", "-p", "-t", pane), JUMP_TIMEOUT)
        screen.send(PREFIX, SEARCH_KEY)
        screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
        screen.send(BACKSLASHED_MATCH)
        listed = screen.wait_for_capture(lambda capture: ONE_MATCH in capture, POPUP_TIMEOUT)
        screen.send("Escape")
        screen.wait_for_text_gone(PROMPT, POPUP_TIMEOUT)
        return listed

    def test_should_label_the_line_with_the_session_name_as_tmux_lists_it_when_search_choose_finds_a_backslash(
        self, listed: str
    ) -> None:
        assert_that(listed).contains(f"{LISTED_BACKSLASHED_SESSION} › ")


class TestSearchGoesToTheSecondRowOfALineTooLongForThePane:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        pane = background_pane(server, WRAPPED_LINES, *SCREEN_SIZE)
        wait_for_row(server, pane, LAST_WRAPPED)
        open_search(screen, WRAPPED_QUERY)
        enter(screen)
        return cursor_of(server, pane)

    def test_should_put_the_cursor_on_the_chosen_row_when_search_choose_picks_the_second_row_of_a_wrapped_line(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(SECOND_ROW)

    def test_should_put_the_cursor_on_the_typed_word_when_search_choose_picks_the_second_row_of_a_wrapped_line(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.column).is_equal_to(WORD_COLUMN)


class TestSearchGoesToTheSecondRowOfALineOnScreenBelowAnEmptyTopRow:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        pane = background_pane(server, BELOW_AN_EMPTY_ROW, *SCREEN_SIZE)
        wait_for_row(server, pane, LAST_BELOW_AN_EMPTY_ROW)
        open_search(screen, WRAPPED_QUERY)
        enter(screen)
        return cursor_of(server, pane)

    def test_should_put_the_cursor_on_the_chosen_row_when_the_screen_of_the_pane_starts_with_an_empty_row(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(SECOND_ROW)

    def test_should_put_the_cursor_on_the_typed_word_when_the_screen_of_the_pane_starts_with_an_empty_row(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.column).is_equal_to(WORD_COLUMN)


class TestSearchGoesToALineOfASessionMadeInTheBackground:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        pane = background_pane(server, PAIRED_LINES)
        wait_for_row(server, pane, LAST_PAIRED)
        open_search(screen, PAIRED_QUERY)
        enter(screen)
        return cursor_of(server, pane)

    def test_should_put_the_cursor_on_the_chosen_line_when_the_window_was_made_at_another_size(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(PAIRED_CHOICE)


class TestSearchGoesToALineOfAPaneLeftInCopyMode:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        pane = background_pane(server, OLD_THEN_NEW, *SCREEN_SIZE)
        wait_for_row(server, pane, LAST_OLD)
        server.tmux("copy-mode", "-t", pane)
        server.tmux("wait-for", "-S", PRINTED)
        wait_for_row(server, pane, LAST_NEW)
        open_search(screen, NEW_CHOICE)
        enter(screen)
        return cursor_of(server, pane)

    def test_should_put_the_cursor_on_the_chosen_line_when_the_pane_printed_after_it_entered_copy_mode(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(NEW_CHOICE)


@pytest.mark.server_settings(HISTORY_LIMIT)
class TestSearchGoesToALineOfAPaneThatDroppedHistoryUnderTheSearch:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        pane = background_pane(server, STREAM_THEN_MORE, *SCREEN_SIZE)
        wait_for_row(server, pane, LAST_STREAM)
        open_search(screen, STREAM_CHOICE)
        server.tmux("wait-for", "-S", PRINTED)
        wait_for_row(server, pane, LAST_EXTRA)
        enter(screen)
        return cursor_of(server, pane)

    def test_should_put_the_cursor_on_the_chosen_line_when_the_pane_dropped_its_oldest_rows_after_the_list_was_read(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(STREAM_CHOICE)
