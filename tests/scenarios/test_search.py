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
LAST_SURROUNDING = "80"
CASED_LINE = "some ERROR upper case here"
CASED_QUERY = "error upper"
CASED_COLUMN = str(CASED_LINE.index("ERROR"))
CASED_LINES = f"seq 1 60; printf '%s\\n' 'error above' '{CASED_LINE}' 'error below'; seq 61 80; sleep 600"
CAPITAL_QUERY = "Error | upper"
CAPITAL_COLUMN = str(CASED_LINE.index("upper"))
ACCENTED_LINE = "ÉCOLE normale"
ACCENTED_QUERY = "école normale"
ACCENTED_COLUMN = str(ACCENTED_LINE.index("normale"))
ACCENTED_LINES = f"seq 1 60; printf '%s\\n' 'école above' '{ACCENTED_LINE}' 'école below'; seq 61 80; sleep 600"
ALTERNATIVES_LINE = "alpha beta gamma delta"
ALTERNATIVES_QUERY = "zzz | gamma"
ALTERNATIVES_COLUMN = str(ALTERNATIVES_LINE.index("gamma"))
ALTERNATIVES_LINES = f"seq 1 60; printf '%s\\n' '{ALTERNATIVES_LINE}' 'omega alpha beta'; seq 61 80; sleep 600"
FLAGS_LINE = "rm -rf build --force now"
FLAGS_QUERY = "-rf"
FLAGS_COLUMN = str(FLAGS_LINE.index(FLAGS_QUERY))
FLAGS_LINES = f"seq 1 60; printf '%s\\n' 'task before the flags' '{FLAGS_LINE}'; seq 61 80; sleep 600"
FIRST_ROW = "long line 00001"
FIRST_ROW_QUERY = "line 00001"
FIRST_ROW_COLUMN = str(FIRST_ROW.index("line"))
FIRST_ROW_LINES = "printf 'long line %05d\\n' $(seq 1 300); sleep 600"
LAST_FIRST_ROW = "long line 00300"
STARTING_QUERY = "long 00001"
STARTING_LINES = "printf 'long line %05d\\n' $(seq 1 10); sleep 600"
LAST_STARTING = "long line 00010"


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
    screen.send("--", query)
    screen.wait_for_capture(lambda capture: matched_once(capture, query), POPUP_TIMEOUT)


def enter(screen: Screen) -> None:
    screen.send("Enter")
    screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)


def cursor_of(server: TmuxServer, pane: str) -> Cursor:
    return Cursor(server.expand("#{copy_cursor_line}", pane), server.display("#{copy_cursor_x}", pane))


def jumped_in(server: TmuxServer, screen: Screen, lines: str, last: str, query: str) -> Cursor:
    pane = background_pane(server, lines, *SCREEN_SIZE)
    wait_for_row(server, pane, last)
    open_search(screen, query)
    enter(screen)
    return cursor_of(server, pane)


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


class TestSearchPutsTheCursorOnAWordTypedInLowerCase:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, CASED_LINES, LAST_SURROUNDING, CASED_QUERY)

    def test_should_put_the_cursor_on_the_word_when_the_line_has_it_in_capitals(self, jumped: Cursor) -> None:
        assert_that(jumped.column).is_equal_to(CASED_COLUMN)

    def test_should_keep_the_cursor_on_the_chosen_line_when_the_lines_around_it_have_the_word_in_lower_case(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(CASED_LINE)


class TestSearchPastAWordTypedWithACapitalThatTheLineHasInAnotherCase:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, CASED_LINES, LAST_SURROUNDING, CAPITAL_QUERY)

    def test_should_put_the_cursor_on_the_next_typed_word_when_the_line_has_the_first_only_in_another_case(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.column).is_equal_to(CAPITAL_COLUMN)


class TestSearchPastAWordTypedWithAnAccentedLetterInLowerCase:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, ACCENTED_LINES, LAST_SURROUNDING, ACCENTED_QUERY)

    def test_should_put_the_cursor_on_the_next_typed_word_when_the_line_has_the_first_with_an_accented_capital(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.column).is_equal_to(ACCENTED_COLUMN)

    def test_should_keep_the_cursor_on_the_chosen_line_when_the_lines_around_it_have_the_accented_word_as_typed(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(ACCENTED_LINE)


class TestSearchPutsTheCursorOnTheSecondOfTwoAlternatives:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, ALTERNATIVES_LINES, LAST_SURROUNDING, ALTERNATIVES_QUERY)

    def test_should_put_the_cursor_on_the_alternative_the_line_has_when_the_first_alternative_is_not_in_it(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.column).is_equal_to(ALTERNATIVES_COLUMN)


class TestSearchForAWordThatStartsWithAHyphen:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, FLAGS_LINES, LAST_SURROUNDING, FLAGS_QUERY)

    def test_should_put_the_cursor_on_the_word_when_it_starts_with_a_hyphen(self, jumped: Cursor) -> None:
        assert_that(jumped.column).is_equal_to(FLAGS_COLUMN)

    def test_should_keep_the_cursor_on_the_chosen_line_when_the_word_starts_with_a_hyphen(self, jumped: Cursor) -> None:
        assert_that(jumped.line).is_equal_to(FLAGS_LINE)


class TestSearchPutsTheCursorOnAWordInTheFirstRowOfAPane:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, FIRST_ROW_LINES, LAST_FIRST_ROW, FIRST_ROW_QUERY)

    def test_should_put_the_cursor_on_the_word_when_the_chosen_row_is_the_first_of_the_history(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.column).is_equal_to(FIRST_ROW_COLUMN)

    def test_should_keep_the_cursor_on_the_first_row_when_the_rows_below_have_the_word_in_the_same_column(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(FIRST_ROW)


class TestSearchForAWordThatStartsTheFirstRowOfAPane:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        return jumped_in(server, screen, STARTING_LINES, LAST_STARTING, STARTING_QUERY)

    def test_should_keep_the_cursor_on_the_first_row_when_the_row_starts_with_the_word(self, jumped: Cursor) -> None:
        assert_that(jumped.line).is_equal_to(FIRST_ROW)
