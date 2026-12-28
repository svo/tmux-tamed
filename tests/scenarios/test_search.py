import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import HEIGHT, LATE_FZF, LATE_FZF_NOTICE, SESSION, WIDTH, TmuxServer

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
SLEEPING = "sleep 600"
JOINED_LINE = "x" * 150
HIDDEN_LINE = "elderberry behind the zoom"
HIDDEN_QUERY = "elderberry"
HIDDEN_LINES = f"seq 1 60; printf '%s\\n' '{JOINED_LINE}' '{HIDDEN_LINE}'; seq 61 80; sleep 600"
ZOOMED = "1"
UNZOOMED = "0"
TREE_KEY = "w"
PICKERS_UNDER_THE_TREE = ("D", "=", "C", TREE_KEY)
COPIED_TEXT = "copied"
TREE_MODE = "tree-mode"
COPY_MODE = "copy-mode"
NO_MODE = ""
TREE_TIMEOUT = 5.0
FAR_LINE = "apricot in another window"
FAR_QUERY = "apricot"
NEIGHBOUR_LINE = "bilberry beside the tree"
NEIGHBOUR_QUERY = "bilberry"
UNDER_LINE = "cranberry under the tree"
UNDER_QUERY = "cranberry"
BEHIND_LINE = "damson behind a zoom"
BEHIND_QUERY = "damson"
GONE_LINE = "quince in a pane that closes"
GONE_QUERY = "quince"
LAST_PRINTED = "40"
SLOW_CAPTURE = Path(__file__).resolve().parents[1] / "support" / "slow_capture"
FURTHER_SESSION = "grove"
CURRENT_LINES = "printf 'here line %05d\\n' $(seq 1 40); sleep 600"
NEWEST_CURRENT = "here line 00040"
OTHER_LINES = "printf 'there line %05d\\n' $(seq 1 40); sleep 600"
NEWEST_OTHER = "there line 00040"
LABEL_MARK = " › "
POPUP_BORDER = "│"
ACCENTED_SESSION = "café"
WIDE_SESSION = "日本語"
STYLED_SESSION = "x#[dim]y"
PLAIN_TEXT = "lined up beside a plain name"
ACCENTED_TEXT = "lined up beside an accent"
WIDE_TEXT = "lined up beside wide characters"
STYLED_TEXT = "lined up beside style markup"
LINED_UP_TEXTS = (PLAIN_TEXT, ACCENTED_TEXT, WIDE_TEXT, STYLED_TEXT)
TWO_CELLS = ("W", "F")
TYPED_WORDS = "wombat burrow"
HELD_TEXT = "echo held-$((6 * 7))"
HELD_MARK = "held-"
HELD_MOVES = ("Up", "Up")
HELD_KEYS_TIMEOUT = 2.0
ROOT_TABLE = "root"
EARLIER_KEY = "Y"
EARLIER_BINDING = "#{q;d:@tamed_command}/tamed-search open #{q:client_name}"
MISSING_FZF = "fzf is not installed"
OLDER_ROW = "older row of the current pane"
NEWER_ROW = "newer row of the current pane"
TWO_ROWS = f"printf '%s\\n' '{OLDER_ROW}' '{NEWER_ROW}'; sleep 600"


@dataclass(frozen=True)
class Jumped:
    session: str
    in_mode: str
    cursor_line: str


@dataclass(frozen=True)
class Cursor:
    line: str
    column: str


@dataclass(frozen=True)
class TextColumns:
    plain: int
    accented: int
    wide: int
    styled: int


@dataclass(frozen=True)
class EarlyEnter:
    top_row: str
    cursor_line: str
    captured: int
    panes: int


@dataclass(frozen=True)
class ZoomedJump:
    hidden: str
    shown: str
    zoomed: str
    cursor_line: str


@dataclass(frozen=True)
class Departure:
    target: str
    shown: str
    mode: str
    zoomed: str


@dataclass(frozen=True)
class UnderTheTree:
    mode: str
    cursor_line: str
    zoomed: str
    mode_under_copy_mode: str


@dataclass(frozen=True)
class TreeDepartures:
    to_another_window: Departure
    over_pickers: Departure
    to_a_neighbour: Departure
    over_a_zoom: Departure
    under_the_tree: UnderTheTree
    escaped: Departure
    to_a_closed_pane: Departure


def background_pane(server: TmuxServer, command: str, *size: str) -> str:
    return server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", OTHER_SESSION, *size, command)


def rows_of(server: TmuxServer, pane: str) -> list[str]:
    return server.tmux("capture-pane", "-p", "-S", "-", "-t", pane).splitlines()


def wait_for_row(server: TmuxServer, pane: str, row: str) -> None:
    server.wait_until(lambda: row in rows_of(server, pane), JUMP_TIMEOUT)


def matched_once(capture: str, query: str) -> bool:
    return any(f"{PROMPT} {query} " in row and ONE_MATCH in row for row in capture.splitlines())


def open_search(screen: Screen, query: str, key: str = SEARCH_KEY) -> None:
    screen.send(PREFIX, key)
    screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
    screen.send("--", query)
    screen.wait_for_capture(lambda capture: matched_once(capture, query), POPUP_TIMEOUT)


def enter(screen: Screen) -> None:
    screen.send("Enter")
    screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)


def closed(screen: Screen) -> None:
    screen.send("Escape")
    screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)


def pane_text(server: TmuxServer, pane: str) -> str:
    return server.tmux("capture-pane", "-p", "-t", pane)


def held_in(server: TmuxServer, pane: str) -> str:
    server.wait_until(lambda: HELD_MARK in pane_text(server, pane), HELD_KEYS_TIMEOUT)
    return pane_text(server, pane)


def key_table(server: TmuxServer, screen: Screen) -> str:
    server.wait_until(lambda: screen.client_format("#{client_key_table}") == ROOT_TABLE, POPUP_TIMEOUT)
    return screen.client_format("#{client_key_table}")


def listed_rows(capture: str) -> list[str]:
    inside = [row.split(POPUP_BORDER)[1] for row in capture.splitlines() if POPUP_BORDER in row]
    return [row for row in inside if LABEL_MARK in row]


def cells(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(character) in TWO_CELLS else 1 for character in text)


def every_text_listed(capture: str) -> bool:
    rows = listed_rows(capture)
    return all(any(text in row for row in rows) for text in LINED_UP_TEXTS)


def text_column(rows: list[str], text: str) -> int:
    for row in rows:
        if text in row:
            return cells(row[: row.index(text)])
    raise LookupError(f"the search lists no row holding {text!r}")


def printing_only(line: str) -> str:
    return f"printf '%s\\n' '{line}'; sleep 600"


def window_printing(server: TmuxServer, line: str) -> str:
    return server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", printing_only(line))


def session_printing(server: TmuxServer, session: str, line: str) -> str:
    return server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", session, printing_only(line))


def cursor_of(server: TmuxServer, pane: str) -> Cursor:
    return Cursor(server.expand("#{copy_cursor_line}", pane), server.display("#{copy_cursor_x}", pane))


def jumped_in(server: TmuxServer, screen: Screen, lines: str, last: str, query: str, key: str = SEARCH_KEY) -> Cursor:
    pane = background_pane(server, lines, *SCREEN_SIZE)
    wait_for_row(server, pane, last)
    open_search(screen, query, key)
    enter(screen)
    return cursor_of(server, pane)


def mode_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{pane_mode}", pane)


def zoom_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{window_zoomed_flag}", pane)


def printing(line: str) -> str:
    return f"seq 1 30; printf '%s\\n' '{line}'; seq 31 {LAST_PRINTED}; sleep 600"


def split_window(server: TmuxServer, first: str, second: str) -> tuple[str, str]:
    left = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", first)
    beside = server.tmux("split-window", "-d", "-h", "-P", "-F", "#{pane_id}", "-t", left, second)
    return left, beside


def zoomed_away_from(server: TmuxServer, lines: str) -> str:
    shown = background_pane(server, SLEEPING, *SCREEN_SIZE)
    hidden = server.tmux("split-window", "-d", "-h", "-P", "-F", "#{pane_id}", "-t", shown, lines)
    server.tmux("resize-pane", "-Z", "-t", shown)
    return hidden


def open_picker(server: TmuxServer, screen: Screen, pane: str, key: str) -> None:
    before = mode_of(server, pane)
    screen.send(PREFIX, key)
    server.wait_until(lambda: mode_of(server, pane) != before, TREE_TIMEOUT)


def open_tree(server: TmuxServer, screen: Screen, pane: str, keys: tuple[str, ...] = (TREE_KEY,)) -> None:
    screen.show(pane)
    for key in keys:
        open_picker(server, screen, pane, key)


def leave_tree(
    server: TmuxServer, screen: Screen, left: str, target: str, query: str, keys: tuple[str, ...] = (TREE_KEY,)
) -> Departure:
    open_tree(server, screen, left, keys)
    open_search(screen, query)
    enter(screen)
    return Departure(target, screen.shown_pane, mode_of(server, left), zoom_of(server, left))


def escape_from_tree(server: TmuxServer, screen: Screen, left: str, query: str) -> Departure:
    open_tree(server, screen, left)
    open_search(screen, query)
    screen.send("Escape")
    screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)
    return Departure(left, screen.shown_pane, mode_of(server, left), zoom_of(server, left))


def jump_to_a_closed_pane(server: TmuxServer, screen: Screen, left: str, gone: str, query: str) -> Departure:
    open_tree(server, screen, left)
    open_search(screen, query)
    server.tmux("kill-pane", "-t", gone)
    enter(screen)
    return Departure(left, screen.shown_pane, mode_of(server, left), zoom_of(server, left))


def jump_under_tree(server: TmuxServer, screen: Screen, pane: str, query: str) -> UnderTheTree:
    open_tree(server, screen, pane)
    open_search(screen, query)
    enter(screen)
    mode = mode_of(server, pane)
    line = cursor_of(server, pane).line
    zoomed = zoom_of(server, pane)
    server.tmux("send-keys", "-t", pane, "-X", "cancel")
    return UnderTheTree(mode, line, zoomed, mode_of(server, pane))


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
        server.wait_until(lambda: screen.client_format("#{pane_in_mode}") == IN_COPY_MODE, JUMP_TIMEOUT)
        return Jumped(
            screen.client_format("#{session_name}"),
            screen.client_format("#{pane_in_mode}"),
            screen.client_format("#{copy_cursor_line}"),
        )

    def test_should_go_to_the_session_of_the_match_when_search_choose_returns_it(self, jumped: Jumped) -> None:
        assert_that(jumped.session).is_equal_to(OTHER_SESSION)

    def test_should_show_the_pane_in_copy_mode_when_search_choose_has_gone_there(self, jumped: Jumped) -> None:
        assert_that(jumped.in_mode).is_equal_to(IN_COPY_MODE)

    def test_should_put_the_cursor_on_the_match_when_search_load_has_bound_the_key(self, jumped: Jumped) -> None:
        assert_that(jumped.cursor_line).is_equal_to(MATCH)


@dataclass(frozen=True)
class TypedStraightAfterTheKey:
    prompt: str
    pane: str


class TestSearchTakesWordsTypedStraightAfterItsKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedStraightAfterTheKey:
        pane = server.display("#{pane_id}", SESSION)
        screen.send(PREFIX, SEARCH_KEY)
        screen.send(TYPED_WORDS)
        prompt = screen.wait_for_text(f"{PROMPT} {TYPED_WORDS}", POPUP_TIMEOUT)
        closed(screen)
        return TypedStraightAfterTheKey(prompt, pane_text(server, pane))

    def test_should_type_the_words_into_the_search_when_they_follow_the_search_key_at_once(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.prompt).contains(f"{PROMPT} {TYPED_WORDS}")

    def test_should_keep_the_typed_words_out_of_the_pane_when_they_follow_the_search_key_at_once(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.pane).does_not_contain(TYPED_WORDS)


@dataclass(frozen=True)
class Dropped:
    pane: str
    table: str


class TestSearchDropsKeysSentWithItsKey:
    @pytest.fixture(scope="class")
    @classmethod
    def dropped(cls, server: TmuxServer, screen: Screen) -> Dropped:
        pane = server.display("#{pane_id}", SESSION)
        screen.send(PREFIX, SEARCH_KEY, HELD_TEXT, "Enter")
        screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
        closed(screen)
        table = key_table(server, screen)
        return Dropped(held_in(server, pane), table)

    def test_should_leave_the_pane_without_the_held_text_when_the_search_closes(self, dropped: Dropped) -> None:
        assert_that(dropped.pane).does_not_contain(HELD_MARK)

    def test_should_put_the_client_back_in_the_root_table_when_the_search_closes(self, dropped: Dropped) -> None:
        assert_that(dropped.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class DroppedOnAJump:
    cursor_line: str
    mode: str
    table: str


class TestSearchDropsKeysSentWithItsKeyWhenItJumps:
    @pytest.fixture(scope="class")
    @classmethod
    def dropped(cls, server: TmuxServer, screen: Screen) -> DroppedOnAJump:
        pane = background_pane(server, LINES, *SCREEN_SIZE)
        wait_for_row(server, pane, LAST_SURROUNDING)
        screen.send(PREFIX, SEARCH_KEY, *HELD_MOVES)
        screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
        screen.send(MATCH)
        screen.wait_for_capture(lambda capture: matched_once(capture, MATCH), POPUP_TIMEOUT)
        enter(screen)
        table = key_table(server, screen)
        return DroppedOnAJump(cursor_of(server, pane).line, mode_of(server, pane), table)

    def test_should_keep_the_cursor_on_the_chosen_line_when_keys_sent_with_the_search_key_follow_the_jump(
        self, dropped: DroppedOnAJump
    ) -> None:
        assert_that(dropped.cursor_line).is_equal_to(MATCH)

    def test_should_keep_the_pane_in_copy_mode_when_keys_sent_with_the_search_key_follow_the_jump(
        self, dropped: DroppedOnAJump
    ) -> None:
        assert_that(dropped.mode).is_equal_to(COPY_MODE)

    def test_should_put_the_client_back_in_the_root_table_when_the_search_jumps(self, dropped: DroppedOnAJump) -> None:
        assert_that(dropped.table).is_equal_to(ROOT_TABLE)


class TestSearchFromTheKeyAnEarlierReleaseBound:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Cursor:
        server.tmux("bind-key", EARLIER_KEY, "run-shell", "-b", EARLIER_BINDING)
        return jumped_in(server, screen, LINES, LAST_SURROUNDING, MATCH, EARLIER_KEY)

    def test_should_go_to_the_chosen_line_when_search_open_runs_from_the_key_an_earlier_release_bound(
        self, jumped: Cursor
    ) -> None:
        assert_that(jumped.line).is_equal_to(MATCH)


@pytest.mark.server_without("fzf")
@pytest.mark.server_settings("set -g display-time 10000")
class TestSearchWithoutFzf:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> str:
        screen.send(PREFIX, SEARCH_KEY)
        return screen.wait_for_text(MISSING_FZF, POPUP_TIMEOUT)

    def test_should_say_that_fzf_is_missing_when_search_choose_runs_without_it(self, shown: str) -> None:
        assert_that(shown).contains(MISSING_FZF)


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


class TestSearchLinesUpTheRowsOfSessionsWithAccentedWideOrStyledNames:
    @pytest.fixture(scope="class")
    @classmethod
    def columns(cls, server: TmuxServer, screen: Screen) -> TextColumns:
        panes = (
            window_printing(server, PLAIN_TEXT),
            session_printing(server, ACCENTED_SESSION, ACCENTED_TEXT),
            session_printing(server, WIDE_SESSION, WIDE_TEXT),
            session_printing(server, STYLED_SESSION, STYLED_TEXT),
        )
        for pane, text in zip(panes, LINED_UP_TEXTS, strict=True):
            wait_for_row(server, pane, text)
        screen.send(PREFIX, SEARCH_KEY)
        rows = listed_rows(screen.wait_for_capture(every_text_listed, POPUP_TIMEOUT))
        screen.send("Escape")
        screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)
        return TextColumns(*(text_column(rows, text) for text in LINED_UP_TEXTS))

    def test_should_start_the_text_in_the_same_column_when_a_session_name_holds_an_accent(
        self, columns: TextColumns
    ) -> None:
        assert_that(columns.accented).is_equal_to(columns.plain)

    def test_should_start_the_text_in_the_same_column_when_a_session_name_holds_wide_characters(
        self, columns: TextColumns
    ) -> None:
        assert_that(columns.wide).is_equal_to(columns.plain)

    def test_should_start_the_text_in_the_same_column_when_a_session_name_holds_style_markup(
        self, columns: TextColumns
    ) -> None:
        assert_that(columns.styled).is_equal_to(columns.plain)


@pytest.mark.server_stubs(SLOW_CAPTURE)
class TestSearchListsTheCurrentPaneFirst:
    @pytest.fixture(scope="class")
    @classmethod
    def early(cls, server: TmuxServer, screen: Screen) -> EarlyEnter:
        for session in (OTHER_SESSION, FURTHER_SESSION):
            other = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", session, OTHER_LINES)
            wait_for_row(server, other, NEWEST_OTHER)
        current = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", CURRENT_LINES)
        wait_for_row(server, current, NEWEST_CURRENT)
        screen.show(current)
        screen.send(PREFIX, SEARCH_KEY)
        shown = listed_rows(screen.wait_for_capture(lambda capture: bool(listed_rows(capture)), POPUP_TIMEOUT))
        screen.send("Enter")
        screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)
        panes = server.tmux("list-panes", "-a", "-F", "#{pane_id}").splitlines()
        return EarlyEnter((shown or [""])[0], cursor_of(server, current).line, len(server.captured()), len(panes))

    def test_should_show_the_newest_line_of_the_current_pane_on_top_when_search_choose_has_read_only_part_of_the_panes(
        self, early: EarlyEnter
    ) -> None:
        assert_that(early.top_row).contains(NEWEST_CURRENT)

    def test_should_go_to_the_newest_line_of_the_current_pane_when_enter_comes_as_soon_as_search_choose_shows_rows(
        self, early: EarlyEnter
    ) -> None:
        assert_that(early.cursor_line).is_equal_to(NEWEST_CURRENT)

    def test_should_read_no_further_pane_when_enter_comes_before_search_choose_has_read_every_pane(
        self, early: EarlyEnter
    ) -> None:
        assert_that(early.captured).is_less_than(early.panes)


@dataclass(frozen=True)
class EnterBeforeFzf:
    cursor_line: str
    capture: str


@pytest.mark.server_stubs(LATE_FZF)
class TestSearchEnterBeforeFzfHasSetUpTheTerminal:
    @pytest.fixture(scope="class")
    @classmethod
    def early(cls, server: TmuxServer, screen: Screen) -> EnterBeforeFzf:
        current = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", TWO_ROWS)
        wait_for_row(server, current, NEWER_ROW)
        screen.show(current)
        screen.send(PREFIX, SEARCH_KEY)
        screen.wait_for_text(LATE_FZF_NOTICE, POPUP_TIMEOUT)
        screen.send("Enter")
        capture = screen.wait_for_text_gone(SEARCH_TITLE, POPUP_TIMEOUT)
        return EnterBeforeFzf(cursor_of(server, current).line, capture)

    def test_should_go_to_the_top_row_when_enter_reaches_search_choose_before_fzf_has_set_up_the_terminal(
        self, early: EnterBeforeFzf
    ) -> None:
        assert_that(early.cursor_line).is_equal_to(NEWER_ROW)

    def test_should_close_the_search_when_enter_reaches_search_choose_before_fzf_has_set_up_the_terminal(
        self, early: EnterBeforeFzf
    ) -> None:
        assert_that(early.capture).does_not_contain(SEARCH_TITLE)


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


class TestSearchIntoAPaneHiddenByAZoom:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> ZoomedJump:
        hidden = zoomed_away_from(server, HIDDEN_LINES)
        wait_for_row(server, hidden, LAST_SURROUNDING)
        open_search(screen, HIDDEN_QUERY)
        enter(screen)
        return ZoomedJump(hidden, screen.shown_pane, zoom_of(server, hidden), cursor_of(server, hidden).line)

    def test_should_keep_the_window_zoomed_when_search_choose_goes_to_a_pane_hidden_by_the_zoom(
        self, jumped: ZoomedJump
    ) -> None:
        assert_that(jumped.zoomed).is_equal_to(ZOOMED)

    def test_should_show_the_hidden_pane_when_search_choose_goes_to_a_pane_hidden_by_the_zoom(
        self, jumped: ZoomedJump
    ) -> None:
        assert_that(jumped.shown).is_equal_to(jumped.hidden)

    def test_should_put_the_cursor_on_the_chosen_line_when_the_zoom_joins_a_wrapped_line_above_it(
        self, jumped: ZoomedJump
    ) -> None:
        assert_that(jumped.cursor_line).is_equal_to(HIDDEN_LINE)


class TestSearchOpenedOverAWindowTree:
    @pytest.fixture(scope="class")
    @classmethod
    def departures(cls, server: TmuxServer, screen: Screen) -> TreeDepartures:
        far = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", printing(FAR_LINE))
        left, _ = split_window(server, SLEEPING, SLEEPING)
        stacked, _ = split_window(server, SLEEPING, SLEEPING)
        server.tmux("set-buffer", COPIED_TEXT)
        beside_neighbour, neighbour = split_window(server, SLEEPING, printing(NEIGHBOUR_LINE))
        beside_hidden, hidden = split_window(server, SLEEPING, printing(BEHIND_LINE))
        server.tmux("resize-pane", "-Z", "-t", beside_hidden)
        under, _ = split_window(server, printing(UNDER_LINE), SLEEPING)
        escaped, _ = split_window(server, SLEEPING, SLEEPING)
        beside_gone, _ = split_window(server, SLEEPING, SLEEPING)
        gone = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", printing(GONE_LINE))
        for pane in (far, neighbour, hidden, under, gone):
            wait_for_row(server, pane, LAST_PRINTED)
        return TreeDepartures(
            leave_tree(server, screen, left, far, FAR_QUERY),
            leave_tree(server, screen, stacked, far, FAR_QUERY, PICKERS_UNDER_THE_TREE),
            leave_tree(server, screen, beside_neighbour, neighbour, NEIGHBOUR_QUERY),
            leave_tree(server, screen, beside_hidden, hidden, BEHIND_QUERY),
            jump_under_tree(server, screen, under, UNDER_QUERY),
            escape_from_tree(server, screen, escaped, FAR_QUERY),
            jump_to_a_closed_pane(server, screen, beside_gone, gone, GONE_QUERY),
        )

    def test_should_close_the_tree_in_the_pane_left_when_search_choose_goes_to_another_window(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_another_window.mode).is_equal_to(NO_MODE)

    def test_should_remove_the_zoom_the_tree_added_when_search_choose_goes_to_another_window(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_another_window.zoomed).is_equal_to(UNZOOMED)

    def test_should_go_to_the_chosen_pane_when_search_choose_is_opened_over_a_window_tree(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_another_window.shown).is_equal_to(departures.to_another_window.target)

    def test_should_close_every_picker_stacked_in_the_pane_left_when_search_choose_goes_to_another_window(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_pickers.mode).is_equal_to(NO_MODE)

    def test_should_remove_the_zoom_the_first_picker_added_when_search_choose_leaves_a_stack_of_pickers(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_pickers.zoomed).is_equal_to(UNZOOMED)

    def test_should_close_the_tree_when_search_choose_goes_to_another_pane_of_its_window(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_neighbour.mode).is_equal_to(NO_MODE)

    def test_should_leave_the_window_unzoomed_when_search_choose_goes_to_another_pane_of_the_window_of_the_tree(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_neighbour.zoomed).is_equal_to(UNZOOMED)

    def test_should_show_the_other_pane_when_search_choose_goes_to_another_pane_of_the_window_of_the_tree(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_neighbour.shown).is_equal_to(departures.to_a_neighbour.target)

    def test_should_close_the_tree_when_search_choose_leaves_a_window_zoomed_before_the_tree_opened(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_a_zoom.mode).is_equal_to(NO_MODE)

    def test_should_keep_the_zoom_set_before_the_tree_opened_when_search_choose_goes_to_a_pane_hidden_by_it(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_a_zoom.zoomed).is_equal_to(ZOOMED)

    def test_should_show_the_hidden_pane_when_search_choose_leaves_a_tree_opened_over_a_zoom(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_a_zoom.shown).is_equal_to(departures.over_a_zoom.target)

    def test_should_show_the_pane_under_the_tree_in_copy_mode_when_search_choose_goes_to_a_line_of_it(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.under_the_tree.mode).is_equal_to(COPY_MODE)

    def test_should_put_the_cursor_on_the_chosen_line_when_search_choose_goes_to_a_line_of_the_pane_under_the_tree(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.under_the_tree.cursor_line).is_equal_to(UNDER_LINE)

    def test_should_remove_the_zoom_the_tree_added_when_search_choose_goes_to_a_line_of_the_pane_under_it(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.under_the_tree.zoomed).is_equal_to(UNZOOMED)

    def test_should_leave_no_tree_under_copy_mode_when_search_choose_goes_to_a_line_of_the_pane_under_the_tree(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.under_the_tree.mode_under_copy_mode).is_equal_to(NO_MODE)

    def test_should_keep_the_tree_open_when_search_choose_is_closed_with_escape(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.escaped.mode).is_equal_to(TREE_MODE)

    def test_should_keep_the_zoom_of_the_tree_when_search_choose_is_closed_with_escape(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.escaped.zoomed).is_equal_to(ZOOMED)

    def test_should_remove_the_zoom_the_tree_added_when_search_choose_picks_a_line_of_a_pane_that_has_closed(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_closed_pane.zoomed).is_equal_to(UNZOOMED)

    def test_should_stay_on_the_pane_left_when_search_choose_picks_a_line_of_a_pane_that_has_closed(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_closed_pane.shown).is_equal_to(departures.to_a_closed_pane.target)
