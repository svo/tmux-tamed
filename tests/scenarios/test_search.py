from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

PREFIX = "C-b"
SEARCH_KEY = "F"
PROMPT = "Search:"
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


@dataclass(frozen=True)
class Jumped:
    session: str
    in_mode: str
    cursor_line: str


def client_format(server: TmuxServer, screen: Screen, fmt: str) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, fmt)


class TestSearchGoesToTheChosenLine:
    @pytest.fixture(scope="class")
    @classmethod
    def jumped(cls, server: TmuxServer, screen: Screen) -> Jumped:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION, LINES)
        server.wait_until(
            lambda: MATCH in server.tmux("capture-pane", "-p", "-S", "-", "-t", f"{OTHER_SESSION}:"), JUMP_TIMEOUT
        )
        screen.send(PREFIX, SEARCH_KEY)
        screen.wait_for_text(PROMPT, POPUP_TIMEOUT)
        screen.send(MATCH)
        screen.wait_for_capture(lambda capture: ONE_MATCH in capture, POPUP_TIMEOUT)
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
