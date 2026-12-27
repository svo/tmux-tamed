import re
from dataclasses import dataclass

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

PREFIX = "C-b"
PALETTE_KEY = "P"
PROMPT = "Command:"
ONE_MATCH = " 1/"
NO_MATCH = " 0/"
ALL_LOADED = re.compile(r" ([1-9][0-9]*)/\1\b")
POPUP_TIMEOUT = 10.0
RENAME_TIMEOUT = 5.0
PREFIX_NAME = "quokka"
ROOT_NAME = "jujube"
OWN_NOTE = "Run a key binding from a searchable list"
COPY_MODE_NOTE = "Quince in copy mode"
MOUSE_NOTE = "Mulberry on the status line"
HOLDING_NOTE = "Pass the first key typed before the sessions menu opened on to it"
TYPE_AHEAD_NOTE = "Drop the keys typed before the switcher opened"


def window_name(server: TmuxServer) -> str:
    return server.display("#{window_name}")


def opened(screen: Screen) -> None:
    screen.send(PREFIX, PALETTE_KEY)
    screen.wait_for_capture(lambda capture: PROMPT in capture and ALL_LOADED.search(capture) is not None, POPUP_TIMEOUT)


def run_chosen(server: TmuxServer, screen: Screen, query: str) -> str:
    opened(screen)
    screen.send(query)
    screen.wait_for_text(ONE_MATCH, POPUP_TIMEOUT)
    screen.send("Enter")
    server.wait_until(lambda: window_name(server) == query, RENAME_TIMEOUT)
    return window_name(server)


def matches_of(screen: Screen, query: str) -> str:
    opened(screen)
    screen.send(query)
    shown = screen.wait_for_capture(lambda capture: query in capture and NO_MATCH in capture, POPUP_TIMEOUT)
    screen.send("C-u", "Escape")
    screen.wait_for_text_gone(PROMPT, POPUP_TIMEOUT)
    return shown


@dataclass(frozen=True)
class Ran:
    prefix_key: str
    root_key: str


@pytest.mark.server_settings(
    f"bind-key -N 'Name the window {PREFIX_NAME}' Y rename-window {PREFIX_NAME}",
    f"bind-key -n -N 'Name the window {ROOT_NAME}' M-y rename-window {ROOT_NAME}",
)
class TestPaletteRunsTheChosenBinding:
    @pytest.fixture(scope="class")
    @classmethod
    def ran(cls, server: TmuxServer, screen: Screen) -> Ran:
        prefix_key = run_chosen(server, screen, PREFIX_NAME)
        root_key = run_chosen(server, screen, ROOT_NAME)
        return Ran(prefix_key, root_key)

    def test_should_run_a_prefix_key_when_palette_choose_returns_it(self, ran: Ran) -> None:
        assert_that(ran.prefix_key).is_equal_to(PREFIX_NAME)

    def test_should_run_a_root_key_when_palette_open_gets_it_back(self, ran: Ran) -> None:
        assert_that(ran.root_key).is_equal_to(ROOT_NAME)


@dataclass(frozen=True)
class Listed:
    own: str
    copy_mode: str
    mouse: str
    holding: str
    type_ahead: str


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
