import os
import re
import shlex
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin, processes
from tests.support.agent import FakeAgent, shows_prompt, start_in_shell, start_in_window
from tests.support.claude_code import prompt, resume_command, resumed_by, start_session
from tests.support.screen import Screen
from tests.support.tmux import SESSION, TmuxServer

PREFIX = "C-b"
WORKSPACES_KEY = "W"
CHOSEN_KEY = "V"
WAIT_TIMEOUT = 10.0
AUTOSAVE_TIMEOUT = 20.0
SET_ASIDE_TIMEOUT = 2.0
FIRST_SAMPLE_DELAY = 1.5
OBSERVATIONS_OF_A_SUSPENSION = 2
LONG_MESSAGES = "set -g display-time 10000"
NON_LOGIN_PANES = "set -g default-command /bin/sh"
WORKSPACES_OFF = "set -g @tamed_workspaces off"
HEADER = "#tmux-workspace\t1"
SAVED_AT = 1_700_000_000
BOOKMARKED_AT = "1700000123"
HOST_ID = "4f8a2c1e-9b7d-4e3a-8c6f-2d1b0a9e8f7c"
KILLED_ID = "killed-3e9a"
REMOTE_ID = "remote-7c2d"
OTHER_REMOTE_ID = "other-5e1a"
UNKNOWN_AGENT = "quokka unread-42"
MENU_MARK = "Save as"
OFFER = "Restore from before tmux restarted"
SAVE_PROMPT = "Save workspace as:"
SAVE_COLUMNS = 14
RESUME_COLUMN = 12
REMOTE_COLUMN = 13
BOOKMARK_COLUMN = 11
DASHED = "-dashed"
REMOVAL_MENU = "Delete a workspace"
USERS_HOOK = "display-message mine"
USERS_HOOK_PLACE = "client-attached[43]"
AUTOSAVE = "tamed-workspaces autosave"
DEFAULT_SOCKET = "default"
SPACED_SOCKET = "tamed work"
SPACED_SOCKET_WORKSPACE = "workspace-tamed_work.tsv"
SPACED_SOCKET_LOCK = "workspace-tamed_work.lock"
SAVING = "@tamed_workspaces_saving"
VI_KEYS = "set -g mode-keys vi"
FIRST_SELECTED = "first selected line"
LAST_SELECTED = "last selected line"
SPARE_WINDOW = "spare"
LOCK_TIMEOUT = 60
WAITED_OUT = 8.0
STYLED_SESSION = "s#[x]"
STYLED_WINDOWS = ["#[fg=red]prod", "#[bold]logs"]
STYLED_FOLDER = "#[reverse]evil"
BACKSLASHED_SESSION = "back\\slash"
BACKSLASHED_WINDOWS = ["win\\dow", "pair\\\\end\\", "\\#[bold]x"]
BACKSLASHED_WORKSPACE = "backslashed"
EARLIER_START = "1"
RESTORED_MARK = "@tamed_workspaces_restored"
RESTORED = "Restored "
SPARE_SESSION = "spare"
ROOT_TABLE = "root"
PANE_COLUMN = 8
MOUSE_ON = "set -g mouse on"
TREE_MODE = "tree-mode"
CLICK_TIMEOUT = 5.0
FOLDER_COLUMN = 10
TABBED_FOLDER = "with\ttab"
SPLIT_FOLDER = "a\nb"
FORGED_SESSION = "ghost"
FORGED_ID = "forged-0d9e"
NARROW_WIDTH = "43"
INNER_DASHED = "a-b"
LONG_NAME = "the-orchard-before-the-autumn-frost-came"
LONG_NAME_SHORTENED = "the-orchard-before-the-autumn-fr…"
SHORT_HEIGHT = "24"
MANY_WORKSPACES = [f"w{number:02d}" for number in range(1, 26)]
LISTED_ON_A_SHORT_CLIENT = 16
ZOOM_COLUMN = 6
BOOKMARK_KEY = "B"
ZOOM_KEY = "z"
QUIET_WINDOW = "quiet"
FIRST_CONVERSATION = "quiet-1"
SECOND_CONVERSATION = "quiet-2"
CONVERSATION_NOTE = "@tamed_workspaces_resume"
NAME_COLUMN = 3
MODE_NAME = "[tmux]"
TREE_KEY = "s"
COPY_MODE_KEY = "["
CLOSE_KEY = "q"
COPY_MODE = "copy-mode"
PROGRAM = "sleep"
DOTTED_NAME = ".hidden"
SLASHED_NAME = "a/b"
REFUSAL_MARK = "Workspace names"
DOTTED_REFUSAL = "Workspace names cannot start with a dot"
CHARACTERS_REFUSAL = "Workspace names can use letters, digits, spaces, dots, dashes and underscores"
EIGHTY_COLUMNS = "80"
FAILING_MV = Path(__file__).resolve().parents[1] / "support" / "failing_mv"
EARLIER_WORKSPACE = "earlier"
BLOCKED_WORKSPACE = "blocked"
NOT_SAVED = "Could not save the workspace"
TOO_LONG_NAME = "W" * 300
TICKER_WINDOW = "ticker"
TICKER = "i=0; while :; do i=$((i+1)); echo tick $i; sleep 0.2; done"
TICK = re.compile(r"tick (\d+)")
TICKS_PAST_DISPLAY_TIME = 10
DRAW_TIMEOUT = 4.0
TICKING_WORKSPACE = "ticking"
RESTORING = "Restoring…"
NO_WORKSPACE = "There is no workspace to restore"
MESSAGE_LOGGED = " message: "
GRANARY = "granary"
PAST_FIVE_SECONDS = 6.0


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def key_table_of(server: TmuxServer, screen: Screen) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, "#{client_key_table}")


def saved_folder(server: TmuxServer) -> Path:
    return server.home / ".local" / "share" / "tmux" / "workspaces"


def state_folder(server: TmuxServer) -> Path:
    return server.home / ".local" / "state" / "tmux"


def autosaved_by(server: TmuxServer) -> Path:
    return state_folder(server) / f"workspace-{server.name}.tsv"


def kept_from_before_restart_by(server: TmuxServer) -> Path:
    return state_folder(server) / f"workspace-{server.name}-before-restart.tsv"


def lock_of(server: TmuxServer) -> Path:
    return state_folder(server) / f"workspace-{server.name}.lock"


@dataclass(frozen=True)
class Row:
    session: str
    window: int
    name: str
    path: Path
    pane: int = 0
    attached: int = 1
    bookmark: str = ""
    resume: str = ""
    remote: str | None = None
    automatic_rename: str = "0"

    def line(self) -> str:
        fields = [
            self.session,
            str(self.attached),
            str(self.window),
            self.name,
            self.automatic_rename,
            "1",
            "0",
            "tiled",
            str(self.pane),
            "1" if self.pane == 0 else "0",
            str(self.path),
            self.bookmark,
            self.resume,
        ]
        if self.remote is not None:
            fields.append(self.remote)
        return "\t".join(fields)


def write_workspace(path: Path, rows: list[Row], started: str = "0") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{HEADER}\t{started}\t{SAVED_AT}", *(row.line() for row in rows)]
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def folder(server: TmuxServer, name: str) -> Path:
    made = server.work / name
    made.mkdir(parents=True, exist_ok=True)
    return made


def saved_when(seconds: int) -> str:
    return time.strftime("%d %b %H:%M", time.localtime(seconds)).removeprefix("0")


def global_value(server: TmuxServer, name: str) -> str:
    return server.tmux("show-options", "-gqv", name)


def sessions(server: TmuxServer) -> list[str]:
    return server.tmux("list-sessions", "-F", "#{session_name}").splitlines()


def shown(server: TmuxServer, pane: str) -> str:
    return server.tmux("capture-pane", "-p", "-J", "-t", pane)


def shown_sessions(server: TmuxServer) -> list[str]:
    return server.tmux("list-clients", "-F", "#{session_name}").splitlines()


def open_menu(screen: Screen) -> str:
    press(screen, WORKSPACES_KEY)
    return screen.wait_for_text(MENU_MARK, WAIT_TIMEOUT)


def rows_of(path: Path) -> list[list[str]]:
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]


def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def saved_with(path: Path, session: str) -> bool:
    return session in text_of(path)


def every_hook(server: TmuxServer) -> str:
    return "\n".join((server.tmux("show-hooks", "-g"), server.tmux("show-hooks", "-g", "-w")))


def run_tool(server: TmuxServer, *arguments: str) -> None:
    server.tmux("run-shell", shlex.join([str(plugin.tool_path("workspaces")), *arguments]))


@dataclass(frozen=True)
class Saved:
    header: str
    rows: list[list[str]]
    message: str
    current: str
    name: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestSaveAWorkspaceFromTheMenu:
    @pytest.fixture(scope="class")
    @classmethod
    def saved(cls, server: TmuxServer, screen: Screen) -> Saved:
        garden = folder(server, "garden")
        server.tmux("new-session", "-d", "-s", "garden", "-n", "beds", "-c", str(garden))
        server.tmux("new-window", "-d", "-t", "garden:", "-n", "paths", "-c", str(garden))
        pane = server.tmux("display-message", "-p", "-t", "garden:beds", "#{pane_id}")
        server.tmux("set-option", "-p", "-t", pane, "@tamed_bookmark", BOOKMARKED_AT)
        open_menu(screen)
        screen.send("s")
        screen.wait_for_text(SAVE_PROMPT, WAIT_TIMEOUT)
        screen.send("plans", "Enter")
        message = screen.wait_for_text("Saved the workspace plans", WAIT_TIMEOUT)
        saved = saved_folder(server) / "plans.tsv"
        return Saved(
            saved.read_text(encoding="utf-8").splitlines()[0],
            rows_of(saved),
            message,
            global_value(server, "@tamed_workspaces_current"),
            global_value(server, "@tamed_workspaces_name"),
        )

    def test_should_write_the_helpers_header_when_workspaces_save_writes_a_workspace(self, saved: Saved) -> None:
        assert_that(saved.header).starts_with(f"{HEADER}\t")

    def test_should_list_every_window_of_a_session_when_workspaces_save_writes_a_workspace(self, saved: Saved) -> None:
        assert_that([row[3] for row in saved.rows if row[0] == "garden"]).is_equal_to(["beds", "paths"])

    def test_should_write_every_column_when_workspaces_save_writes_a_row(self, saved: Saved) -> None:
        assert_that({len(row) for row in saved.rows}).is_equal_to({SAVE_COLUMNS})

    def test_should_keep_the_bookmark_when_workspaces_save_finds_a_bookmarked_pane(self, saved: Saved) -> None:
        assert_that([row[BOOKMARK_COLUMN] for row in saved.rows if row[3] == "beds"]).is_equal_to([BOOKMARKED_AT])

    def test_should_say_the_workspace_was_saved_when_workspaces_prompt_takes_a_name(self, saved: Saved) -> None:
        assert_that(saved.message).contains("Saved the workspace plans")

    def test_should_remember_the_name_in_tamed_workspaces_current_when_workspaces_save_succeeds(
        self, saved: Saved
    ) -> None:
        assert_that(saved.current).is_equal_to("plans")

    def test_should_leave_no_tamed_workspaces_name_when_workspaces_save_has_read_it(self, saved: Saved) -> None:
        assert_that(saved.name).is_empty()


@dataclass(frozen=True)
class Refused:
    dotted: str
    other: str


def refusal_of(screen: Screen, name: str, refusal: str) -> str:
    open_menu(screen)
    screen.send("s")
    screen.wait_for_text(SAVE_PROMPT, WAIT_TIMEOUT)
    screen.send("-l", name)
    screen.send("Enter")
    return screen.wait_for_line(REFUSAL_MARK, refusal, WAIT_TIMEOUT)


@pytest.mark.server_settings(LONG_MESSAGES)
class TestSaveRefusesAName:
    @pytest.fixture(scope="class")
    @classmethod
    def refused(cls, server: TmuxServer, screen: Screen) -> Refused:
        screen.resize(EIGHTY_COLUMNS)
        dotted = refusal_of(screen, DOTTED_NAME, DOTTED_REFUSAL)
        return Refused(dotted, refusal_of(screen, SLASHED_NAME, CHARACTERS_REFUSAL))

    def test_should_say_names_cannot_start_with_a_dot_when_workspaces_save_is_given_a_dotted_name(
        self, refused: Refused
    ) -> None:
        assert_that(refused.dotted).is_equal_to(DOTTED_REFUSAL)

    def test_should_say_on_an_80_column_client_which_characters_names_can_use_when_workspaces_save_is_given_a_slash(
        self, refused: Refused
    ) -> None:
        assert_that(refused.other).is_equal_to(CHARACTERS_REFUSAL)


def save_through_the_tool(server: TmuxServer, screen: Screen, name: str) -> None:
    server.tmux("set-option", "-g", "@tamed_workspaces_name", name)
    run_tool(server, "save", screen.client)


def left_in(path: Path) -> list[str]:
    return sorted(entry.name for entry in path.iterdir()) if path.exists() else []


@dataclass(frozen=True)
class Unwritten:
    message: str
    left_by_save: list[str]
    current: str
    left_by_autosave: list[str]


@pytest.mark.server_stubs(FAILING_MV)
@pytest.mark.server_settings(LONG_MESSAGES, WORKSPACES_OFF)
class TestSaveThatCannotBeWritten:
    @pytest.fixture(scope="class")
    @classmethod
    def unwritten(cls, server: TmuxServer, screen: Screen) -> Unwritten:
        server.tmux("set-option", "-g", "@tamed_workspaces", "on")
        server.tmux("set-option", "-g", "@tamed_workspaces_current", EARLIER_WORKSPACE)
        save_through_the_tool(server, screen, BLOCKED_WORKSPACE)
        message = screen.wait_for_text(f"{NOT_SAVED} {BLOCKED_WORKSPACE}", WAIT_TIMEOUT)
        left_by_save = left_in(saved_folder(server))
        current = global_value(server, "@tamed_workspaces_current")
        server.run("run-shell", shlex.join([str(plugin.tool_path("workspaces")), "autosave"]), check=False)
        return Unwritten(message, left_by_save, current, left_in(state_folder(server)))

    def test_should_say_the_workspace_could_not_be_saved_when_workspaces_save_cannot_write_its_file(
        self, unwritten: Unwritten
    ) -> None:
        assert_that(unwritten.message).contains(f"{NOT_SAVED} {BLOCKED_WORKSPACE}")

    def test_should_leave_no_part_written_file_when_workspaces_save_cannot_move_its_file_into_place(
        self, unwritten: Unwritten
    ) -> None:
        assert_that(unwritten.left_by_save).is_empty()

    def test_should_leave_no_part_written_file_when_workspaces_autosave_cannot_move_its_file_into_place(
        self, unwritten: Unwritten
    ) -> None:
        assert_that(unwritten.left_by_autosave).is_empty()

    def test_should_keep_tamed_workspaces_current_when_workspaces_save_cannot_write_its_file(
        self, unwritten: Unwritten
    ) -> None:
        assert_that(unwritten.current).is_equal_to(EARLIER_WORKSPACE)


@pytest.mark.server_settings(LONG_MESSAGES)
class TestSaveUnderANameTooLongForAFileName:
    @pytest.fixture(scope="class")
    @classmethod
    def unwritten(cls, server: TmuxServer, screen: Screen) -> str:
        save_through_the_tool(server, screen, TOO_LONG_NAME)
        return screen.wait_for_text(NOT_SAVED, WAIT_TIMEOUT)

    def test_should_say_the_workspace_could_not_be_saved_when_workspaces_save_is_given_a_name_too_long_for_a_file(
        self, unwritten: str
    ) -> None:
        assert_that(unwritten).contains(f"{NOT_SAVED} {TOO_LONG_NAME[:40]}")


@dataclass(frozen=True)
class MessageOverWork:
    first_tick: int
    later_tick: int
    later_screen: str


def last_tick(text: str) -> int:
    ticks = TICK.findall(text)
    return int(ticks[-1]) if ticks else 0


class TestWorkspaceMessageOverWorkOnScreen:
    @pytest.fixture(scope="class")
    @classmethod
    def message_over_work(cls, server: TmuxServer, screen: Screen) -> MessageOverWork:
        ticker = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", TICKER_WINDOW, TICKER)
        server.wait_until(lambda: last_tick(shown(server, ticker)) > 0, WAIT_TIMEOUT)
        screen.show(ticker)
        save_through_the_tool(server, screen, TICKING_WORKSPACE)
        first_tick = last_tick(screen.wait_for_text(f"Saved the workspace {TICKING_WORKSPACE}", WAIT_TIMEOUT))
        later = screen.wait_for_capture(
            lambda capture: last_tick(capture) > first_tick + TICKS_PAST_DISPLAY_TIME, DRAW_TIMEOUT
        )
        return MessageOverWork(first_tick, last_tick(later), later)

    def test_should_keep_drawing_the_pane_on_screen_when_a_message_of_workspaces_save_shows(
        self, message_over_work: MessageOverWork
    ) -> None:
        assert_that(message_over_work.later_tick).is_greater_than(
            message_over_work.first_tick + TICKS_PAST_DISPLAY_TIME
        )

    def test_should_still_show_the_message_when_tmuxs_display_time_has_passed_since_workspaces_save_said_it(
        self, message_over_work: MessageOverWork
    ) -> None:
        assert_that(message_over_work.later_screen).contains(f"Saved the workspace {TICKING_WORKSPACE}")


@dataclass(frozen=True)
class Opened:
    menu: str
    message: str
    sessions: list[str]
    windows: list[str]
    panes: int
    path: str
    bookmark: str
    agent_calls: list[list[str]]
    unknown_screen: str
    current: str
    orchard: str


@pytest.mark.server_settings(LONG_MESSAGES, NON_LOGIN_PANES)
class TestOpenASavedWorkspace:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> Opened:
        orchard = folder(server, "orchard")
        write_workspace(
            saved_folder(server) / "orchard.tsv",
            [
                Row(
                    "orchard",
                    1,
                    "editor",
                    orchard,
                    attached=100,
                    bookmark=BOOKMARKED_AT,
                    resume=resume_command(HOST_ID),
                ),
                Row("orchard", 1, "editor", orchard, pane=1, resume=UNKNOWN_AGENT),
                Row("orchard", 2, "logs", orchard),
                Row("meadow", 0, "shell", folder(server, "meadow"), attached=50),
            ],
        )
        menu = open_menu(screen)
        screen.send("1")
        message = screen.wait_for_text("Restored 2 sessions", WAIT_TIMEOUT)
        host = server.tmux("display-message", "-p", "-t", "orchard:1.0", "#{pane_id}")
        unknown = server.tmux("display-message", "-p", "-t", "orchard:1.1", "#{pane_id}")
        server.wait_until(lambda: len(server.agent_calls()) > 0, WAIT_TIMEOUT)
        return Opened(
            menu,
            message,
            sessions(server),
            server.tmux("list-windows", "-t", "orchard", "-F", "#{window_index} #{window_name}").splitlines(),
            len(server.tmux("list-panes", "-t", "orchard:1", "-F", "#{pane_id}").splitlines()),
            server.display("#{pane_current_path}", host),
            server.display("#{@tamed_bookmark}", host),
            server.agent_calls(),
            shown(server, unknown),
            global_value(server, "@tamed_workspaces_current"),
            str(orchard),
        )

    def test_should_describe_the_workspace_with_its_time_when_workspaces_menu_lists_it(self, opened: Opened) -> None:
        assert_that(opened.menu).contains(f"orchard · 2 sessions, saved {saved_when(SAVED_AT)}")

    def test_should_create_every_session_when_workspaces_open_restores_a_workspace(self, opened: Opened) -> None:
        assert_that(opened.sessions).contains("orchard", "meadow")

    def test_should_name_the_windows_at_their_indexes_when_workspaces_open_restores_them(self, opened: Opened) -> None:
        assert_that(opened.windows).is_equal_to(["1 editor", "2 logs"])

    def test_should_split_the_window_when_workspaces_open_restores_two_panes(self, opened: Opened) -> None:
        assert_that(opened.panes).is_equal_to(2)

    def test_should_start_the_pane_in_its_folder_when_workspaces_open_restores_it(self, opened: Opened) -> None:
        assert_that(str(Path(opened.path).resolve())).is_equal_to(str(Path(opened.orchard).resolve()))

    def test_should_bookmark_the_pane_with_tamed_bookmark_when_the_helpers_file_holds_a_bookmark(
        self, opened: Opened
    ) -> None:
        assert_that(opened.bookmark).is_equal_to(BOOKMARKED_AT)

    def test_should_run_the_command_its_adapter_prints_when_workspaces_open_restores_an_agent(
        self, opened: Opened
    ) -> None:
        assert_that(opened.agent_calls).is_equal_to([resumed_by(HOST_ID).split(" ")])

    def test_should_type_nothing_when_workspaces_open_finds_no_adapter_for_the_agent(self, opened: Opened) -> None:
        assert_that(opened.unknown_screen).does_not_contain("quokka")

    def test_should_count_the_restarted_agent_when_workspaces_open_says_what_it_restored(self, opened: Opened) -> None:
        assert_that(opened.message).contains("Restored 2 sessions and restarted 1 agent")

    def test_should_remember_the_workspace_in_tamed_workspaces_current_when_workspaces_open_restores_it(
        self, opened: Opened
    ) -> None:
        assert_that(opened.current).is_equal_to("orchard")


@dataclass(frozen=True)
class Reopened:
    sessions: list[str]
    windows: list[str]
    paths: set[str]
    folder: str


def styled_window(index: int, place: Path) -> list[str]:
    return ["-n", STYLED_WINDOWS[index], "-c", str(place)]


def outside_main(server: TmuxServer, command: str, fmt: str) -> list[str]:
    return server.tmux(command, "-a", "-f", "#{!=:#{session_name},main}", "-F", fmt).splitlines()


@pytest.mark.server_settings(LONG_MESSAGES)
class TestReopenAWorkspaceWhoseNamesHoldStyleMarkup:
    @pytest.fixture(scope="class")
    @classmethod
    def reopened(cls, server: TmuxServer, screen: Screen) -> Reopened:
        styled = folder(server, STYLED_FOLDER)
        session = server.tmux(
            "new-session", "-d", "-P", "-F", "#{session_id}", "-s", STYLED_SESSION, *styled_window(0, styled)
        )
        window = server.tmux(
            "new-window", "-d", "-P", "-F", "#{window_id}", "-t", f"{session}:", *styled_window(1, styled)
        )
        server.tmux("split-window", "-d", "-t", window, "-c", str(styled))
        server.tmux("set-option", "-g", "@tamed_workspaces_name", "styled")
        server.tmux("run-shell", shlex.join([str(plugin.tool_path("workspaces")), "save", ""]))
        server.tmux("kill-session", "-t", session)
        open_menu(screen)
        screen.send("1")
        screen.wait_for_text("Restored 1 session", WAIT_TIMEOUT)
        return Reopened(
            sessions(server),
            outside_main(server, "list-windows", "#{window_name}"),
            {str(Path(path).resolve()) for path in outside_main(server, "list-panes", "#{pane_current_path}")},
            str(styled.resolve()),
        )

    def test_should_keep_style_markup_in_a_session_name_when_workspaces_open_restores_it(
        self, reopened: Reopened
    ) -> None:
        assert_that(reopened.sessions).contains(STYLED_SESSION)

    def test_should_keep_style_markup_in_window_names_when_workspaces_open_restores_them(
        self, reopened: Reopened
    ) -> None:
        assert_that(reopened.windows).is_equal_to(STYLED_WINDOWS)

    def test_should_start_every_pane_in_a_folder_holding_style_markup_when_workspaces_open_restores_it(
        self, reopened: Reopened
    ) -> None:
        assert_that(reopened.paths).is_equal_to({reopened.folder})


@dataclass(frozen=True)
class Backslashed:
    saved_sessions: list[str]
    saved_windows: list[str]
    sessions: list[str]
    windows: list[str]
    reopened: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestReopenAWorkspaceWhoseNamesHoldBackslashes:
    @pytest.fixture(scope="class")
    @classmethod
    def backslashed(cls, server: TmuxServer, screen: Screen) -> Backslashed:
        first, *others = BACKSLASHED_WINDOWS
        session = server.tmux("new-session", "-d", "-P", "-F", "#{session_id}", "-s", BACKSLASHED_SESSION, "-n", first)
        for name in others:
            server.tmux("new-window", "-d", "-t", f"{session}:", "-n", name)
        saved_sessions = sorted(sessions(server))
        saved_windows = outside_main(server, "list-windows", "#{window_name}")
        save_through_the_tool(server, screen, BACKSLASHED_WORKSPACE)
        server.tmux("kill-session", "-t", session)
        run_tool(server, "open", screen.client, BACKSLASHED_WORKSPACE)
        restored = sorted(sessions(server))
        windows = outside_main(server, "list-windows", "#{window_name}")
        run_tool(server, "open", screen.client, BACKSLASHED_WORKSPACE)
        return Backslashed(saved_sessions, saved_windows, restored, windows, told_in_order(server, screen)[-1])

    def test_should_keep_each_backslash_once_in_a_session_name_when_workspaces_open_restores_it(
        self, backslashed: Backslashed
    ) -> None:
        assert_that(backslashed.sessions).is_equal_to(backslashed.saved_sessions)

    def test_should_keep_each_backslash_once_in_window_names_when_workspaces_open_restores_them(
        self, backslashed: Backslashed
    ) -> None:
        assert_that(backslashed.windows).is_equal_to(backslashed.saved_windows)

    def test_should_count_a_session_named_with_a_backslash_as_open_when_workspaces_open_finds_it_restored(
        self, backslashed: Backslashed
    ) -> None:
        assert_that(backslashed.reopened).is_equal_to(f"{RESTORED}0 sessions; 2 were already open")


@dataclass(frozen=True)
class Escaped:
    columns: list[int]
    panes: int
    plain: str
    message: str
    sessions: list[str]
    folders: dict[str, str]
    bookmark: str
    made: dict[str, str]


def laid_out_as_a_row() -> str:
    forged = Row(FORGED_SESSION, 0, "sh", Path("nowhere"), resume=resume_command(FORGED_ID), remote="")
    return f"a\n{forged.line()}\nb"


def resolved(path: str | Path) -> str:
    return str(Path(path).resolve())


def folder_of(server: TmuxServer, session: str) -> str:
    return resolved(server.expand("#{pane_current_path}", f"={session}:"))


def open_in_folders(server: TmuxServer, names: dict[str, str]) -> dict[str, str]:
    made = {session: folder(server, name) for session, name in names.items()}
    for session, place in made.items():
        server.tmux("new-session", "-d", "-s", session, "-c", str(place))
    return {session: resolved(place) for session, place in made.items()}


def saved_and_closed(server: TmuxServer, made: dict[str, str]) -> list[list[str]]:
    server.tmux("set-option", "-g", "@tamed_workspaces_name", "escaped")
    run_tool(server, "save", "")
    for session in made:
        server.tmux("kill-session", "-t", f"={session}")
    return rows_of(saved_folder(server) / "escaped.tsv")


def saved_folder_of(rows: list[list[str]], session: str) -> str:
    return resolved(next((row[FOLDER_COLUMN] for row in rows if row[0] == session), ""))


@pytest.mark.server_settings(LONG_MESSAGES)
class TestSaveAPaneInAFolderWhoseNameHoldsControlCharacters:
    @pytest.fixture(scope="class")
    @classmethod
    def escaped(cls, server: TmuxServer, screen: Screen) -> Escaped:
        made = open_in_folders(server, {"plain": "plain", "tabbed": TABBED_FOLDER, "trap": laid_out_as_a_row()})
        panes = len(server.tmux("list-panes", "-a", "-F", "#{pane_id}").splitlines())
        rows = saved_and_closed(server, made)
        open_menu(screen)
        screen.send("1")
        message = screen.wait_for_line(RESTORED, timeout=WAIT_TIMEOUT)
        return Escaped(
            [len(row) for row in rows],
            panes,
            saved_folder_of(rows, "plain"),
            message,
            sorted(sessions(server)),
            {session: folder_of(server, session) for session in made},
            server.expand("#{@tamed_bookmark}", "=tabbed:"),
            made,
        )

    def test_should_write_one_full_row_for_each_pane_when_workspaces_save_finds_control_characters_in_folders(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.columns).is_equal_to([SAVE_COLUMNS] * escaped.panes)

    def test_should_write_an_ordinary_folder_as_it_is_when_workspaces_save_escapes_other_folders(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.plain).is_equal_to(escaped.made["plain"])

    def test_should_start_the_pane_in_its_folder_when_workspaces_open_restores_a_folder_whose_name_holds_a_tab(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.folders["tabbed"]).is_equal_to(escaped.made["tabbed"])

    def test_should_leave_the_pane_unbookmarked_when_workspaces_open_restores_a_folder_whose_name_holds_a_tab(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.bookmark).is_empty()

    def test_should_start_the_pane_in_its_folder_when_workspaces_open_restores_a_folder_whose_name_holds_a_line_break(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.folders["trap"]).is_equal_to(escaped.made["trap"])

    def test_should_add_no_session_when_workspaces_open_restores_a_folder_whose_name_holds_a_line_break(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.sessions).is_equal_to(["main", "plain", "tabbed", "trap"])

    def test_should_restart_no_agent_when_workspaces_open_restores_a_folder_whose_name_lays_out_a_row(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.message).contains("Restored 3 sessions; 1 was already open")


@dataclass(frozen=True)
class Earlier:
    sessions: list[str]
    folder: str
    made: str


def octal(path: Path) -> str:
    return "".join(f"\\0{byte:03o}" for byte in str(path).encode("utf-8"))


class TestOpenAWorkspaceWhoseFoldersHoldControlCharacters:
    @pytest.fixture(scope="class")
    @classmethod
    def earlier(cls, server: TmuxServer) -> Earlier:
        tabbed = folder(server, TABBED_FOLDER)
        write_workspace(
            saved_folder(server) / "earlier.tsv",
            [
                Row("kept", 0, "sh", folder(server, "kept"), remote=""),
                Row("shifted", 0, "sh", tabbed, remote=""),
                Row("split", 0, "sh", folder(server, SPLIT_FOLDER)),
                Row("helper", 0, "sh", Path(octal(tabbed))),
            ],
        )
        run_tool(server, "open", "", "earlier")
        return Earlier(sorted(sessions(server)), folder_of(server, "helper"), resolved(tabbed))

    def test_should_leave_out_the_rows_a_folder_split_or_shifted_when_workspaces_open_reads_a_workspace_saved_raw(
        self, earlier: Earlier
    ) -> None:
        assert_that(earlier.sessions).is_equal_to(["helper", "kept", "main"])

    def test_should_start_the_pane_in_its_folder_when_workspaces_open_reads_a_folder_the_setup_script_saved_in_octal(
        self, earlier: Earlier
    ) -> None:
        assert_that(earlier.folder).is_equal_to(earlier.made)


@dataclass(frozen=True)
class Connected:
    calls: list[list[str]]
    box: str
    screen: str
    message: str


@pytest.mark.server_settings(LONG_MESSAGES, NON_LOGIN_PANES)
class TestConnectToAVagrantMachine:
    @pytest.fixture(scope="class")
    @classmethod
    def connected(cls, server: TmuxServer, screen: Screen) -> Connected:
        box = folder(server, "box")
        (box / "Vagrantfile").write_text("", encoding="utf-8")
        machine = box / ".vagrant" / "machines" / "default" / "docker" / "id"
        machine.parent.mkdir(parents=True)
        machine.write_text("0123abcd\n", encoding="utf-8")
        write_workspace(
            saved_folder(server) / "boxed.tsv", [Row("boxed", 0, "agent", box, remote=resume_command(REMOTE_ID))]
        )
        open_menu(screen)
        screen.send("1")
        message = screen.wait_for_text("Restored 1 session", WAIT_TIMEOUT)
        server.wait_until(lambda: len(server.vagrant_calls()) == 2, WAIT_TIMEOUT)
        pane = server.tmux("display-message", "-p", "-t", "boxed:0.0", "#{pane_id}")
        return Connected(server.vagrant_calls(), str(box), shown(server, pane), message)

    def test_should_start_the_machine_when_workspaces_connect_resumes_a_remote_conversation(
        self, connected: Connected
    ) -> None:
        assert_that(connected.calls[0][1:]).is_equal_to(["up"])

    def test_should_resume_the_conversation_inside_the_machine_when_workspaces_connect_runs(
        self, connected: Connected
    ) -> None:
        assert_that(connected.calls[1][1:]).is_equal_to(
            ["ssh", "--", "-c", f"\"PROMPT_COMMAND='unset PROMPT_COMMAND; {resumed_by(REMOTE_ID)}' exec bash --login\""]
        )

    def test_should_run_vagrant_in_the_project_when_workspaces_connect_finds_its_machine(
        self, connected: Connected
    ) -> None:
        assert_that(str(Path(connected.calls[0][0]).resolve())).is_equal_to(str(Path(connected.box).resolve()))

    def test_should_never_resume_on_the_host_when_workspaces_open_restores_a_remote_conversation(
        self, connected: Connected
    ) -> None:
        assert_that(connected.screen).does_not_contain(resumed_by(REMOTE_ID))

    def test_should_count_the_remote_agent_when_workspaces_open_connects_it(self, connected: Connected) -> None:
        assert_that(connected.message).contains("Restored 1 session and restarted 1 agent")


@dataclass(frozen=True)
class Recorded:
    host: list[str]
    remote: list[str]
    elsewhere: list[str]


def renamed_sleep(server: TmuxServer, name: str) -> Path:
    program = server.work / "programs" / name
    program.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(shutil.which("sleep") or "/bin/sleep", program)
    codesign = shutil.which("codesign")
    if codesign is not None:
        subprocess.run([codesign, "--force", "--sign", "-", str(program)], check=True, capture_output=True)
    return program


def titled_program(server: TmuxServer, name: str, remote_id: str) -> str:
    program = renamed_sleep(server, name)
    titles = "".join(
        f"printf '\\033]2;%s\\033\\\\' {shlex.quote(title)}; sleep 1; "
        for title in (f"tamed resume claude {remote_id}", "tamed waiting Remote")
    )
    return f"{titles}exec {shlex.quote(str(program))} 600"


def marked_behind(server: TmuxServer, pane: str, name: str) -> bool:
    return server.display("#{pane_current_command}", pane) == name and server.display("#{@agent_waiting}", pane) != ""


def start_remote_program(server: TmuxServer, name: str, remote_id: str) -> None:
    command = titled_program(server, name, remote_id)
    pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", name, command)
    server.wait_until(lambda: marked_behind(server, pane, name), WAIT_TIMEOUT)


def row_named(rows: list[list[str]], name: str) -> list[str]:
    return next((row for row in rows if row[3] == name), [])


class TestSaveRecordsTheAgents:
    @pytest.fixture(scope="class")
    @classmethod
    def recorded(cls, server: TmuxServer) -> Recorded:
        fake = start_in_window(server, "host")
        fake.session(HOST_ID)
        start_session(fake)
        start_remote_program(server, "vagrant", REMOTE_ID)
        start_remote_program(server, "container", OTHER_REMOTE_ID)
        server.tmux("set-option", "-g", "@tamed_workspaces_name", "agents")
        server.tmux("run-shell", shlex.join([str(plugin.tool_path("workspaces")), "save", ""]))
        rows = rows_of(saved_folder(server) / "agents.tsv")
        return Recorded(row_named(rows, "host"), row_named(rows, "vagrant"), row_named(rows, "container"))

    def test_should_record_the_conversation_when_workspaces_save_finds_a_marked_agent(self, recorded: Recorded) -> None:
        assert_that(recorded.host[RESUME_COLUMN]).is_equal_to(resume_command(HOST_ID))

    def test_should_record_the_remote_conversation_when_workspaces_save_finds_it_behind_vagrant(
        self, recorded: Recorded
    ) -> None:
        assert_that(recorded.remote[REMOTE_COLUMN]).is_equal_to(resume_command(REMOTE_ID))

    def test_should_leave_out_a_remote_conversation_when_workspaces_save_finds_it_behind_another_program(
        self, recorded: Recorded
    ) -> None:
        assert_that(recorded.elsewhere[REMOTE_COLUMN]).is_empty()


def shell_beside(server: TmuxServer) -> str:
    pane = server.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:")
    server.wait_until(lambda: shows_prompt(server, pane), WAIT_TIMEOUT)
    return pane


def let_the_subscription_take_its_first_sample() -> None:
    time.sleep(FIRST_SAMPLE_DELAY)


def wait_for_the_subscription_to_observe_the_suspension(server: TmuxServer, before: int) -> None:
    server.wait_until(lambda: plugin.observations(server) >= before + OBSERVATIONS_OF_A_SUSPENSION, WAIT_TIMEOUT)
    server.wait_until(lambda: plugin.pids_running(server, "observe") == [], WAIT_TIMEOUT)


def suspended_agent(server: TmuxServer, name: str, conversation: str) -> FakeAgent:
    fake = start_in_shell(server, name, pane=shell_beside(server))
    fake.session(conversation)
    start_session(fake)
    let_the_subscription_take_its_first_sample()
    before = plugin.observations(server)
    fake.suspend_until_parked()
    wait_for_the_subscription_to_observe_the_suspension(server, before)
    return fake


def has_died(pid: int) -> bool:
    state = processes.state_of(pid)
    return state == "" or state.startswith("Z")


def wait_for_the_check_of_the_load(server: TmuxServer) -> None:
    server.wait_until(lambda: plugin.pids_running(server, "watch") == [], WAIT_TIMEOUT)


def killed_while_suspended(server: TmuxServer, name: str, conversation: str) -> FakeAgent:
    fake = suspended_agent(server, name, conversation)
    wait_for_the_check_of_the_load(server)
    os.kill(fake.pid, signal.SIGKILL)
    server.wait_until(lambda: has_died(fake.pid), WAIT_TIMEOUT)
    return fake


def row_of(rows: list[list[str]], fake: FakeAgent) -> list[str]:
    place = [SESSION, fake.option("pane_index")]
    return next((row for row in rows if [row[0], row[PANE_COLUMN]] == place), [])


@dataclass(frozen=True)
class SavedSuspended:
    suspended: list[str]
    killed: list[str]
    killed_mark: str


class TestSaveRecordsASuspendedAgent:
    @pytest.fixture(scope="class")
    @classmethod
    def saved(cls, server: TmuxServer) -> SavedSuspended:
        suspended = suspended_agent(server, "suspended", HOST_ID)
        killed = killed_while_suspended(server, "killed", KILLED_ID)
        server.tmux("set-option", "-g", "@tamed_workspaces_name", "parked")
        run_tool(server, "save", "")
        rows = rows_of(saved_folder(server) / "parked.tsv")
        return SavedSuspended(row_of(rows, suspended), row_of(rows, killed), killed.option("@agent_suspended"))

    def test_should_record_the_conversation_when_workspaces_save_finds_a_suspended_agent(
        self, saved: SavedSuspended
    ) -> None:
        assert_that(saved.suspended[RESUME_COLUMN]).is_equal_to(resume_command(HOST_ID))

    def test_should_find_the_killed_agent_still_marked_suspended_when_workspaces_save_runs(
        self, saved: SavedSuspended
    ) -> None:
        assert_that(saved.killed_mark).is_not_empty()

    def test_should_leave_out_the_conversation_when_workspaces_save_finds_a_suspended_agent_whose_process_has_gone(
        self, saved: SavedSuspended
    ) -> None:
        assert_that(saved.killed[RESUME_COLUMN]).is_empty()


@dataclass(frozen=True)
class LeftAlone:
    message: str
    calls: list[list[str]]


@pytest.mark.server_settings(LONG_MESSAGES, NON_LOGIN_PANES)
class TestRestoreLeavesASuspendedConversationAlone:
    @pytest.fixture(scope="class")
    @classmethod
    def left_alone(cls, server: TmuxServer, screen: Screen) -> LeftAlone:
        place = folder(server, "parked")
        write_workspace(
            saved_folder(server) / "parked.tsv",
            [
                Row("parked", 0, "agents", place, resume=resume_command(HOST_ID)),
                Row("parked", 0, "agents", place, pane=1, resume=resume_command(KILLED_ID)),
            ],
        )
        suspended_agent(server, "suspended", HOST_ID)
        killed_while_suspended(server, "killed", KILLED_ID)
        open_menu(screen)
        screen.send("1")
        message = screen.wait_for_line(RESTORED, timeout=WAIT_TIMEOUT)
        server.wait_until(lambda: resumed_by(KILLED_ID).split(" ") in server.agent_calls(), WAIT_TIMEOUT)
        return LeftAlone(message, server.agent_calls())

    def test_should_type_nothing_when_workspaces_open_finds_the_conversation_suspended_in_an_open_pane(
        self, left_alone: LeftAlone
    ) -> None:
        assert_that(left_alone.calls).does_not_contain(resumed_by(HOST_ID).split(" "))

    def test_should_resume_the_conversation_when_workspaces_open_finds_its_suspended_agent_killed(
        self, left_alone: LeftAlone
    ) -> None:
        assert_that(left_alone.calls).contains(resumed_by(KILLED_ID).split(" "))

    def test_should_count_only_the_resumed_agent_when_workspaces_open_leaves_a_suspended_conversation_alone(
        self, left_alone: LeftAlone
    ) -> None:
        assert_that(left_alone.message).contains("Restored 1 session and restarted 1 agent")


def told_in_order(server: TmuxServer, screen: Screen) -> list[str]:
    logged = f"{screen.client}{MESSAGE_LOGGED}"
    newest_first = server.tmux("show-messages").splitlines()
    return [line.partition(logged)[2] for line in reversed(newest_first) if logged in line]


@dataclass(frozen=True)
class SaidWhileRestoring:
    held: bool
    restoring: str
    later: str
    closing: str


class TestRestoreSaysItHasStarted:
    @pytest.fixture(scope="class")
    @classmethod
    def said(cls, server: TmuxServer, screen: Screen) -> SaidWhileRestoring:
        suspended_agent(server, "suspended", HOST_ID)
        server.tmux("new-session", "-d", "-s", GRANARY)
        save_through_the_tool(server, screen, GRANARY)
        screen.wait_for_text(f"Saved the workspace {GRANARY}", WAIT_TIMEOUT)
        server.tmux("kill-session", "-t", f"={GRANARY}")
        server.hold_ps()
        open_menu(screen)
        screen.send("1")
        with server.ps_held() as held:
            restoring = screen.wait_for_line(RESTORING, timeout=WAIT_TIMEOUT)
            time.sleep(PAST_FIVE_SECONDS)
            later = screen.status_line().rstrip()
        return SaidWhileRestoring(held, restoring, later, screen.wait_for_line(RESTORED, timeout=WAIT_TIMEOUT))

    def test_should_hold_the_restore_at_its_look_at_the_suspended_agent_when_workspaces_open_runs(
        self, said: SaidWhileRestoring
    ) -> None:
        assert_that(said.held).is_true()

    def test_should_say_restoring_when_workspaces_open_has_found_its_file(self, said: SaidWhileRestoring) -> None:
        assert_that(said.restoring).is_equal_to(RESTORING)

    def test_should_still_say_restoring_when_five_seconds_have_passed_since_a_save_and_workspaces_open_said_it(
        self, said: SaidWhileRestoring
    ) -> None:
        assert_that(said.later).is_equal_to(RESTORING)

    def test_should_replace_restoring_with_what_it_restored_when_workspaces_open_ends(
        self, said: SaidWhileRestoring
    ) -> None:
        assert_that(said.closing).is_equal_to(f"{RESTORED}1 session; 1 was already open")


def restore_without_a_file(server: TmuxServer, *arguments: str) -> None:
    server.run("run-shell", shlex.join([str(plugin.tool_path("workspaces")), *arguments]), check=False)


class TestRestoreOfAWorkspaceThatIsNotThere:
    @pytest.fixture(scope="class")
    @classmethod
    def said(cls, server: TmuxServer, screen: Screen) -> list[str]:
        restore_without_a_file(server, "open", screen.client, "gone")
        restore_without_a_file(server, "restore", screen.client)
        return told_in_order(server, screen)

    def test_should_say_only_that_there_is_no_workspace_when_workspaces_open_and_workspaces_restore_find_no_file(
        self, said: list[str]
    ) -> None:
        assert_that(said).is_equal_to([NO_WORKSPACE, NO_WORKSPACE])


@dataclass(frozen=True)
class Autosaved:
    header: str
    sessions: set[str]
    held: bool
    saving: str
    released: bool
    started: str
    others_kept: bool
    others_moved: bool


def header_of(path: Path) -> str:
    return next(iter(text_of(path).splitlines()), "")


def sessions_in(path: Path) -> set[str]:
    return {line.split("\t")[0] for line in text_of(path).splitlines()[1:]}


def vineyard(server: TmuxServer) -> list[Row]:
    return [Row("vineyard", 0, "rows", folder(server, "vineyard")), Row("vineyard", 1, "press", server.work)]


@pytest.mark.server_named(SPACED_SOCKET)
class TestAutosave:
    @pytest.fixture(scope="class")
    @classmethod
    def autosaved(cls, server: TmuxServer) -> Autosaved:
        autosave = state_folder(server) / SPACED_SOCKET_WORKSPACE
        lock = state_folder(server) / SPACED_SOCKET_LOCK
        others = state_folder(server) / "workspace.tsv"
        write_workspace(others, vineyard(server), started="1")
        written = text_of(others)
        server.tmux("new-session", "-d", "-s", "harvest")
        server.wait_until(lambda: lock.is_dir() or global_value(server, SAVING) != "", WAIT_TIMEOUT)
        held = lock.is_dir()
        saving = global_value(server, SAVING)
        server.wait_until(lambda: saved_with(autosave, "harvest"), AUTOSAVE_TIMEOUT)
        released = server.wait_until(lambda: not lock.exists(), WAIT_TIMEOUT)
        return Autosaved(
            header_of(autosave),
            sessions_in(autosave),
            held,
            saving,
            released,
            server.display("#{start_time}"),
            text_of(others) == written,
            (state_folder(server) / "workspace-before-restart.tsv").exists(),
        )

    def test_should_save_every_session_when_workspaces_autosave_runs_after_a_session_is_created(
        self, autosaved: Autosaved
    ) -> None:
        assert_that(autosaved.sessions).contains("main", "harvest")

    def test_should_name_the_servers_start_when_workspaces_autosave_writes_its_header(
        self, autosaved: Autosaved
    ) -> None:
        assert_that(autosaved.header).starts_with(f"{HEADER}\t{autosaved.started}\t")

    def test_should_hold_a_lock_folder_beside_its_file_when_workspaces_autosave_waits(
        self, autosaved: Autosaved
    ) -> None:
        assert_that(autosaved.held).is_true()

    def test_should_set_no_tamed_workspaces_saving_when_workspaces_autosave_waits(self, autosaved: Autosaved) -> None:
        assert_that(autosaved.saving).is_empty()

    def test_should_remove_its_lock_folder_when_workspaces_autosave_has_finished(self, autosaved: Autosaved) -> None:
        assert_that(autosaved.released).is_true()

    def test_should_leave_the_default_servers_workspace_when_workspaces_autosave_runs_on_another_socket(
        self, autosaved: Autosaved
    ) -> None:
        assert_that(autosaved.others_kept).is_true()

    def test_should_keep_nothing_from_before_a_restart_when_workspaces_autosave_finds_another_servers_workspace(
        self, autosaved: Autosaved
    ) -> None:
        assert_that(autosaved.others_moved).is_false()


@dataclass(frozen=True)
class Rotated:
    kept: bool
    sessions: set[str]


@pytest.mark.server_named(DEFAULT_SOCKET)
class TestAutosaveOfTheDefaultServer:
    @pytest.fixture(scope="class")
    @classmethod
    def rotated(cls, server: TmuxServer) -> Rotated:
        autosave = state_folder(server) / "workspace.tsv"
        before = state_folder(server) / "workspace-before-restart.tsv"
        write_workspace(autosave, vineyard(server), started="1")
        written = text_of(autosave)
        server.tmux("new-session", "-d", "-s", "harvest")
        server.wait_until(lambda: before.exists() and saved_with(autosave, "harvest"), AUTOSAVE_TIMEOUT)
        return Rotated(text_of(before) == written, sessions_in(autosave))

    def test_should_save_to_the_helpers_file_when_workspaces_autosave_runs_on_the_default_socket(
        self, rotated: Rotated
    ) -> None:
        assert_that(rotated.sessions).contains("main", "harvest")

    def test_should_keep_the_last_servers_workspace_where_the_helper_did_when_workspaces_autosave_runs_on_default(
        self, rotated: Rotated
    ) -> None:
        assert_that(rotated.kept).is_true()


def select_two_lines(server: TmuxServer, pane: str) -> None:
    server.tmux("copy-mode", "-t", pane)
    for command in (("search-backward-text", FIRST_SELECTED), ("select-line",), ("cursor-down",), ("start-of-line",)):
        server.tmux("send-keys", "-t", pane, "-X", *command)


@pytest.mark.server_settings(VI_KEYS)
class TestLinesSelectedDuringAnAutosave:
    @pytest.fixture(scope="class")
    @classmethod
    def copied(cls, server: TmuxServer, screen: Screen) -> str:
        autosave = autosaved_by(server)
        pane = screen.shown_pane
        server.tmux("respawn-pane", "-k", "-t", pane, f"printf '%s\\n' '{FIRST_SELECTED}' '{LAST_SELECTED}'; sleep 600")
        server.wait_until(lambda: LAST_SELECTED in shown(server, pane), WAIT_TIMEOUT)
        select_two_lines(server, pane)
        server.tmux("new-window", "-d", "-n", SPARE_WINDOW)
        server.wait_until(lambda: saved_with(autosave, SPARE_WINDOW), AUTOSAVE_TIMEOUT)
        server.tmux("send-keys", "-t", pane, "-X", "copy-selection-and-cancel")
        return server.run("show-buffer").stdout

    def test_should_copy_the_whole_last_line_when_an_autosave_ends_during_a_line_selection(self, copied: str) -> None:
        assert_that(copied).is_equal_to(f"{FIRST_SELECTED}\n{LAST_SELECTED}\n")


@dataclass(frozen=True)
class TakenOver:
    sessions: set[str]
    released: bool


class TestAutosaveAfterAStoppedServer:
    @pytest.fixture(scope="class")
    @classmethod
    def taken_over(cls, server: TmuxServer) -> TakenOver:
        autosave = autosaved_by(server)
        lock = lock_of(server)
        left = int(server.display("#{start_time}")) - 1
        lock.mkdir(parents=True)
        os.utime(lock, (left, left))
        server.tmux("new-session", "-d", "-s", "harvest")
        server.wait_until(lambda: saved_with(autosave, "harvest"), AUTOSAVE_TIMEOUT)
        released = server.wait_until(lambda: not lock.exists(), WAIT_TIMEOUT)
        return TakenOver(sessions_in(autosave), released)

    def test_should_save_at_once_when_workspaces_autosave_finds_a_lock_older_than_the_server(
        self, taken_over: TakenOver
    ) -> None:
        assert_that(taken_over.sessions).contains("main", "harvest")

    def test_should_remove_the_lock_when_workspaces_autosave_has_taken_it_over_from_a_stopped_server(
        self, taken_over: TakenOver
    ) -> None:
        assert_that(taken_over.released).is_true()


@dataclass(frozen=True)
class Held:
    saved_while_held: bool
    saved_a_minute_later: set[str]


class TestAutosaveWhileAnotherHoldsTheLock:
    @pytest.fixture(scope="class")
    @classmethod
    def held(cls, server: TmuxServer) -> Held:
        autosave = autosaved_by(server)
        lock = lock_of(server)
        lock.mkdir(parents=True)
        taken = int(lock.stat().st_mtime)
        server.tmux("new-session", "-d", "-s", "harvest")
        time.sleep(WAITED_OUT)
        saved_while_held = autosave.exists()
        server.set_clock(taken + LOCK_TIMEOUT)
        server.tmux("new-session", "-d", "-s", "orchard")
        server.wait_until(lambda: saved_with(autosave, "orchard"), AUTOSAVE_TIMEOUT)
        return Held(saved_while_held, sessions_in(autosave))

    def test_should_save_nothing_when_workspaces_autosave_finds_a_lock_taken_since_the_server_started(
        self, held: Held
    ) -> None:
        assert_that(held.saved_while_held).is_false()

    def test_should_take_the_lock_over_when_workspaces_autosave_finds_it_a_minute_old(self, held: Held) -> None:
        assert_that(held.saved_a_minute_later).contains("harvest", "orchard")


def saved_row(server: TmuxServer, pane: str) -> list[str]:
    place = server.display("#{session_name}\t#{window_index}\t#{pane_index}", pane).split("\t")
    autosave = autosaved_by(server)
    rows = rows_of(autosave) if autosave.exists() else []
    return next((row for row in rows if [row[0], row[2], row[8]] == place), [])


def saved_field(server: TmuxServer, pane: str, column: int) -> str | None:
    row = saved_row(server, pane)
    return row[column] if len(row) > column else None


def modified_at(path: Path) -> int:
    return path.stat().st_mtime_ns if path.exists() else 0


def saved_since(server: TmuxServer, before: int, pane: str, column: int, value: str) -> bool:
    return modified_at(autosaved_by(server)) != before and saved_field(server, pane, column) == value


def saved_after(server: TmuxServer, pane: str, column: int, value: str) -> bool:
    before = modified_at(autosaved_by(server))
    return server.wait_until(lambda: saved_since(server, before, pane, column, value), AUTOSAVE_TIMEOUT)


def saved_within_its_wait(server: TmuxServer) -> bool:
    before = modified_at(autosaved_by(server))
    time.sleep(WAITED_OUT)
    return modified_at(autosaved_by(server)) != before


@dataclass(frozen=True)
class Marked:
    resized: bool
    bookmarked: bool
    zoomed: bool
    unbookmarked: bool


class TestAutosaveAfterABookmarkOrAZoom:
    @pytest.fixture(scope="class")
    @classmethod
    def marked(cls, server: TmuxServer, screen: Screen) -> Marked:
        pane = screen.shown_pane
        below = server.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", pane)
        server.wait_until(lambda: saved_row(server, below) != [], AUTOSAVE_TIMEOUT)
        server.tmux("resize-pane", "-t", pane, "-D", "2")
        resized = saved_within_its_wait(server)
        press(screen, BOOKMARK_KEY)
        server.wait_until(lambda: server.display("#{@tamed_bookmark}", pane) != "", WAIT_TIMEOUT)
        bookmarked = saved_after(server, pane, BOOKMARK_COLUMN, server.display("#{@tamed_bookmark}", pane))
        press(screen, ZOOM_KEY)
        zoomed = saved_after(server, pane, ZOOM_COLUMN, "1")
        press(screen, BOOKMARK_KEY)
        unbookmarked = saved_after(server, pane, BOOKMARK_COLUMN, "")
        return Marked(resized, bookmarked, zoomed, unbookmarked)

    def test_should_start_no_autosave_when_a_pane_is_resized_without_z(self, marked: Marked) -> None:
        assert_that(marked.resized).is_false()

    def test_should_save_the_bookmark_when_tamed_bookmark_is_set_without_another_event(self, marked: Marked) -> None:
        assert_that(marked.bookmarked).is_true()

    def test_should_save_the_zoom_when_resize_pane_z_runs_without_another_event(self, marked: Marked) -> None:
        assert_that(marked.zoomed).is_true()

    def test_should_save_the_removal_when_tamed_bookmark_is_unset_without_another_event(self, marked: Marked) -> None:
        assert_that(marked.unbookmarked).is_true()


@dataclass(frozen=True)
class Conversations:
    started: bool
    changed: bool
    repeated: bool
    taken_up_again: bool
    note: str


class TestAutosaveAfterAConversationStarts:
    @pytest.fixture(scope="class")
    @classmethod
    def conversations(cls, server: TmuxServer) -> Conversations:
        fake = start_in_window(server, QUIET_WINDOW)
        server.wait_until(lambda: saved_row(server, fake.pane) != [], AUTOSAVE_TIMEOUT)
        fake.session(FIRST_CONVERSATION)
        start_session(fake)
        started = saved_after(server, fake.pane, RESUME_COLUMN, resume_command(FIRST_CONVERSATION))
        fake.session(SECOND_CONVERSATION)
        start_session(fake)
        changed = saved_after(server, fake.pane, RESUME_COLUMN, resume_command(SECOND_CONVERSATION))
        prompt(fake)
        prompt(fake)
        fake.print_and_wait()
        repeated = saved_within_its_wait(server)
        fake.hook("SessionEnd", "clear")
        server.wait_until(lambda: fake.option("@agent_working") == "", WAIT_TIMEOUT)
        start_session(fake)
        taken_up_again = saved_after(server, fake.pane, RESUME_COLUMN, resume_command(SECOND_CONVERSATION))
        return Conversations(started, changed, repeated, taken_up_again, fake.option(CONVERSATION_NOTE))

    def test_should_save_the_conversation_when_agent_resume_is_set_without_another_event(
        self, conversations: Conversations
    ) -> None:
        assert_that(conversations.started).is_true()

    def test_should_save_the_new_conversation_when_agent_resume_changes_in_a_window_with_a_fixed_name(
        self, conversations: Conversations
    ) -> None:
        assert_that(conversations.changed).is_true()

    def test_should_start_no_autosave_when_a_working_agent_reports_the_same_conversation_again(
        self, conversations: Conversations
    ) -> None:
        assert_that(conversations.repeated).is_false()

    def test_should_save_the_conversation_when_agent_resume_is_set_again_in_a_pane_no_longer_marked(
        self, conversations: Conversations
    ) -> None:
        assert_that(conversations.taken_up_again).is_true()

    def test_should_note_the_saved_conversation_in_tamed_workspaces_resume_when_agent_resume_changes(
        self, conversations: Conversations
    ) -> None:
        assert_that(conversations.note).is_equal_to(resume_command(SECOND_CONVERSATION))


def mode_and_name(server: TmuxServer, pane: str) -> list[str]:
    return server.expand("#{pane_mode}\t#{window_name}", pane).split("\t")


def left_its_mode(server: TmuxServer, pane: str) -> bool:
    mode, name = mode_and_name(server, pane)
    return mode == "" and name != MODE_NAME


def enter_mode(server: TmuxServer, screen: Screen, pane: str, key: str, mode: str) -> None:
    press(screen, key)
    server.wait_until(lambda: mode_and_name(server, pane)[0] == mode, WAIT_TIMEOUT)


def leave_mode(server: TmuxServer, screen: Screen, pane: str) -> None:
    screen.send(CLOSE_KEY)
    server.wait_until(lambda: left_its_mode(server, pane), WAIT_TIMEOUT)


def autosave_started_since(server: TmuxServer, before: int) -> bool:
    lock = lock_of(server)
    return server.wait_until(lambda: lock.exists() or modified_at(autosaved_by(server)) != before, WAITED_OUT)


def looked_at_and_left(server: TmuxServer, screen: Screen, pane: str, key: str, mode: str) -> bool:
    before = modified_at(autosaved_by(server))
    press(screen, key)
    server.wait_until(lambda: mode_and_name(server, pane) == [mode, MODE_NAME], WAIT_TIMEOUT)
    leave_mode(server, screen, pane)
    started = autosave_started_since(server, before)
    server.wait_until(lambda: not lock_of(server).exists(), AUTOSAVE_TIMEOUT)
    return started


def zooms_saved_after_another_event(server: TmuxServer, pane: str, session: str) -> set[str]:
    server.tmux("new-session", "-d", "-s", session)
    server.wait_until(lambda: saved_with(autosaved_by(server), session), AUTOSAVE_TIMEOUT)
    place = server.display("#{session_name}\t#{window_index}", pane).split("\t")
    return {row[ZOOM_COLUMN] for row in rows_of(autosaved_by(server)) if [row[0], row[2]] == place}


def split_and_saved(server: TmuxServer, pane: str) -> None:
    below = server.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", pane)
    server.wait_until(lambda: saved_row(server, below) != [], AUTOSAVE_TIMEOUT)


@dataclass(frozen=True)
class AroundATree:
    started: bool
    zoomed_by_the_tree: str
    zooms: set[str]
    named_after_its_program: bool
    named_by_hand: bool


@pytest.mark.loaded_through_link
class TestAutosaveAroundATree:
    @pytest.fixture(scope="class")
    @classmethod
    def around(cls, server: TmuxServer, screen: Screen) -> AroundATree:
        pane = screen.shown_pane
        split_and_saved(server, pane)
        started = looked_at_and_left(server, screen, pane, TREE_KEY, TREE_MODE)
        enter_mode(server, screen, pane, TREE_KEY, TREE_MODE)
        zoomed_by_the_tree = server.display("#{window_zoomed_flag}", pane)
        zooms = zooms_saved_after_another_event(server, pane, "harvest")
        leave_mode(server, screen, pane)
        server.tmux("send-keys", "-t", pane, f"{PROGRAM} 600", "Enter")
        named_after_its_program = saved_after(server, pane, NAME_COLUMN, PROGRAM)
        server.tmux("rename-window", "-t", pane, MODE_NAME)
        named_by_hand = saved_after(server, pane, NAME_COLUMN, MODE_NAME)
        return AroundATree(started, zoomed_by_the_tree, zooms, named_after_its_program, named_by_hand)

    def test_should_start_no_autosave_when_a_tree_opens_and_closes_in_an_automatically_named_window(
        self, around: AroundATree
    ) -> None:
        assert_that(around.started).is_false()

    def test_should_find_the_window_zoomed_when_a_tree_opens_in_a_split_window(self, around: AroundATree) -> None:
        assert_that(around.zoomed_by_the_tree).is_equal_to("1")

    def test_should_save_the_window_unzoomed_when_workspaces_autosave_runs_while_a_tree_is_open(
        self, around: AroundATree
    ) -> None:
        assert_that(around.zooms).is_equal_to({"0"})

    def test_should_start_an_autosave_when_tmux_names_a_window_after_its_program(self, around: AroundATree) -> None:
        assert_that(around.named_after_its_program).is_true()

    def test_should_start_an_autosave_when_a_window_is_renamed_tmux_by_hand(self, around: AroundATree) -> None:
        assert_that(around.named_by_hand).is_true()


@dataclass(frozen=True)
class AroundCopyMode:
    started: bool
    zooms: set[str]


class TestAutosaveAroundCopyMode:
    @pytest.fixture(scope="class")
    @classmethod
    def around(cls, server: TmuxServer, screen: Screen) -> AroundCopyMode:
        pane = screen.shown_pane
        split_and_saved(server, pane)
        started = looked_at_and_left(server, screen, pane, COPY_MODE_KEY, COPY_MODE)
        press(screen, ZOOM_KEY)
        saved_after(server, pane, ZOOM_COLUMN, "1")
        enter_mode(server, screen, pane, COPY_MODE_KEY, COPY_MODE)
        zooms = zooms_saved_after_another_event(server, pane, "orchard")
        leave_mode(server, screen, pane)
        return AroundCopyMode(started, zooms)

    def test_should_start_no_autosave_when_copy_mode_is_entered_and_left_in_an_automatically_named_window(
        self, around: AroundCopyMode
    ) -> None:
        assert_that(around.started).is_false()

    def test_should_save_the_window_zoomed_when_workspaces_autosave_runs_while_its_zoomed_pane_is_in_copy_mode(
        self, around: AroundCopyMode
    ) -> None:
        assert_that(around.zooms).is_equal_to({"1"})


@dataclass(frozen=True)
class Restored:
    kept: bool
    menu: str
    message: str
    sessions: list[str]
    said: list[str]


@pytest.mark.server_settings(LONG_MESSAGES)
class TestRestoreFromBeforeTmuxRestarted:
    @pytest.fixture(scope="class")
    @classmethod
    def restored(cls, server: TmuxServer, screen: Screen) -> Restored:
        autosave = autosaved_by(server)
        before = kept_from_before_restart_by(server)
        write_workspace(autosave, vineyard(server), started="1")
        written = text_of(autosave)
        server.tmux("new-session", "-d", "-s", "harvest")
        server.wait_until(lambda: before.exists(), AUTOSAVE_TIMEOUT)
        menu = open_menu(screen)
        screen.send("r")
        message = screen.wait_for_text("Restored 1 session", WAIT_TIMEOUT)
        return Restored(text_of(before) == written, menu, message, sessions(server), told_in_order(server, screen))

    def test_should_keep_the_last_servers_workspace_when_workspaces_autosave_runs_on_a_new_server(
        self, restored: Restored
    ) -> None:
        assert_that(restored.kept).is_true()

    def test_should_say_restoring_and_then_what_it_restored_when_workspaces_restore_runs(
        self, restored: Restored
    ) -> None:
        assert_that(restored.said).is_equal_to([RESTORING, "Restored 1 session"])

    def test_should_offer_to_restore_it_when_workspaces_menu_finds_the_last_servers_workspace(
        self, restored: Restored
    ) -> None:
        assert_that(restored.menu).contains("Restore from before tmux restarted · 1 session")

    def test_should_create_its_sessions_when_workspaces_restore_runs(self, restored: Restored) -> None:
        assert_that(restored.sessions).contains("vineyard")


@dataclass(frozen=True)
class OfferedAtOnce:
    menu: str
    kept: bool
    saved: bool


def orchard(server: TmuxServer) -> list[Row]:
    return [Row("orchard", 0, "trees", folder(server, "orchard")), Row("cellar", 0, "casks", server.work)]


def open_menu_during_the_first_autosave(server: TmuxServer, screen: Screen) -> OfferedAtOnce:
    autosave = autosaved_by(server)
    write_workspace(autosave, vineyard(server), started=EARLIER_START)
    written = text_of(autosave)
    server.tmux("new-session", "-d", "-s", "harvest")
    server.wait_until(lambda: not autosave.exists(), SET_ASIDE_TIMEOUT)
    menu = open_menu(screen)
    return OfferedAtOnce(menu, text_of(kept_from_before_restart_by(server)) == written, saved_with(autosave, "harvest"))


@pytest.mark.server_settings(LONG_MESSAGES)
class TestRestoreOfferedDuringTheFirstAutosave:
    @pytest.fixture(scope="class")
    @classmethod
    def offered(cls, server: TmuxServer, screen: Screen) -> OfferedAtOnce:
        return open_menu_during_the_first_autosave(server, screen)

    def test_should_offer_to_restore_it_when_workspaces_menu_opens_before_the_first_autosave_has_saved(
        self, offered: OfferedAtOnce
    ) -> None:
        assert_that(offered.menu).contains(f"{OFFER} · 1 session,")

    def test_should_save_only_after_its_five_seconds_when_workspaces_autosave_has_set_the_earlier_sessions_aside(
        self, offered: OfferedAtOnce
    ) -> None:
        assert_that(offered.saved).is_false()


@pytest.mark.server_settings(LONG_MESSAGES)
class TestRestoreOfferedDuringTheFirstAutosaveAfterTwoRestarts:
    @pytest.fixture(scope="class")
    @classmethod
    def offered(cls, server: TmuxServer, screen: Screen) -> OfferedAtOnce:
        write_workspace(kept_from_before_restart_by(server), orchard(server))
        return open_menu_during_the_first_autosave(server, screen)

    def test_should_offer_the_server_that_just_stopped_when_workspaces_menu_opens_before_the_first_autosave_has_saved(
        self, offered: OfferedAtOnce
    ) -> None:
        assert_that(offered.menu).contains(f"{OFFER} · 1 session,")

    def test_should_replace_the_older_servers_workspace_when_workspaces_autosave_sets_the_last_servers_aside(
        self, offered: OfferedAtOnce
    ) -> None:
        assert_that(offered.kept).is_true()


def shell_row(session: str, home: Path, window: int = 0, pane: int = 0) -> Row:
    return Row(session, window, "sh", home, pane=pane, remote="", automatic_rename="1")


def open_numbered(server: TmuxServer, numbers: range) -> None:
    for number in numbers:
        server.tmux("new-session", "-d", "-s", str(number), "-c", str(server.home))


def restored_marks(server: TmuxServer) -> dict[str, str]:
    lines = server.tmux("list-sessions", "-F", f"#{{session_name}}\t#{{{RESTORED_MARK}}}").splitlines()
    return {name: mark for name, _, mark in (line.partition("\t") for line in lines) if mark}


def windows_of(server: TmuxServer, session: str) -> list[str]:
    only = f"#{{==:#{{session_name}},{session}}}"
    return server.tmux("list-windows", "-a", "-f", only, "-F", "#{window_index} #{window_name}").splitlines()


def restore_from_the_menu(screen: Screen) -> str:
    open_menu(screen)
    screen.send("r")
    return screen.wait_for_line(RESTORED, timeout=WAIT_TIMEOUT)


@dataclass(frozen=True)
class Renumbered:
    message: str
    windows: list[str]
    marks: dict[str, str]
    sessions: list[str]
    menu: str
    sessions_again: list[str]


@pytest.mark.server_settings(LONG_MESSAGES)
class TestRestoreNumberedSessionsAfterARestart:
    @pytest.fixture(scope="class")
    @classmethod
    def renumbered(cls, server: TmuxServer, screen: Screen) -> Renumbered:
        field = folder(server, "field")
        write_workspace(
            kept_from_before_restart_by(server),
            [Row("0", 0, "crops", field), Row("0", 1, "barn", field), shell_row("1", server.home)],
            started=EARLIER_START,
        )
        open_numbered(server, range(2))
        message = restore_from_the_menu(screen)
        restored = sorted(sessions(server))
        windows = windows_of(server, "2")
        marks = restored_marks(server)
        menu = open_menu(screen)
        run_tool(server, "restore", screen.client)
        return Renumbered(message, windows, marks, restored, menu, sorted(sessions(server)))

    def test_should_bring_the_earlier_session_back_under_a_free_number_when_workspaces_restore_finds_its_number_open(
        self, renumbered: Renumbered
    ) -> None:
        assert_that(renumbered.windows).is_equal_to(["0 crops", "1 barn"])

    def test_should_name_the_new_number_when_workspaces_restore_says_what_it_restored(
        self, renumbered: Renumbered
    ) -> None:
        assert_that(renumbered.message).contains("Restored 1 session (0 as 2); 1 was already open")

    def test_should_mark_the_session_with_tamed_workspaces_restored_when_workspaces_restore_renumbers_it(
        self, renumbered: Renumbered
    ) -> None:
        assert_that(renumbered.marks).is_equal_to({"2": f"{EARLIER_START}\t0"})

    def test_should_skip_an_untouched_shell_when_workspaces_restore_finds_its_number_open(
        self, renumbered: Renumbered
    ) -> None:
        assert_that(renumbered.sessions).is_equal_to(["0", "1", "2", "main"])

    def test_should_leave_out_the_restore_row_when_workspaces_menu_finds_the_numbered_sessions_restored_or_untouched(
        self, renumbered: Renumbered
    ) -> None:
        assert_that(renumbered.menu).does_not_contain(OFFER)

    def test_should_restore_nothing_twice_when_workspaces_restore_runs_again(self, renumbered: Renumbered) -> None:
        assert_that(renumbered.sessions_again).is_equal_to(renumbered.sessions)


@dataclass(frozen=True)
class Worked:
    message: str
    marks: set[str]


def numbered_sessions_with_work(server: TmuxServer) -> list[Row]:
    home = server.home
    return [
        shell_row("1", home),
        replace(shell_row("2", home), bookmark=BOOKMARKED_AT),
        replace(shell_row("3", home), resume=UNKNOWN_AGENT),
        replace(shell_row("4", home), remote=UNKNOWN_AGENT),
        replace(shell_row("5", home), automatic_rename="0"),
        replace(shell_row("6", home), path=folder(server, "elsewhere")),
        shell_row("7", home),
        shell_row("7", home, pane=1),
        shell_row("8", home),
        shell_row("8", home, window=1),
    ]


@pytest.mark.server_settings(LONG_MESSAGES)
class TestRestoreNumberedSessionsThatHoldWorkAfterARestart:
    @pytest.fixture(scope="class")
    @classmethod
    def worked(cls, server: TmuxServer, screen: Screen) -> Worked:
        write_workspace(kept_from_before_restart_by(server), numbered_sessions_with_work(server), started=EARLIER_START)
        open_numbered(server, range(1, 9))
        message = restore_from_the_menu(screen)
        return Worked(message, set(restored_marks(server).values()))

    @pytest.mark.parametrize(
        "number",
        ["2", "3", "4", "5", "6", "7", "8"],
        ids=["bookmark", "conversation", "remote", "named_window", "other_folder", "second_pane", "second_window"],
    )
    def test_should_bring_a_numbered_session_back_when_workspaces_restore_finds_more_than_a_shell_in_it(
        self, worked: Worked, number: str
    ) -> None:
        assert_that(worked.marks).contains(f"{EARLIER_START}\t{number}")

    def test_should_count_the_renumbered_sessions_when_workspaces_restore_cannot_name_them_in_80_characters(
        self, worked: Worked
    ) -> None:
        assert_that(worked.message).contains("Restored 7 sessions (7 renumbered); 1 was already open")


@pytest.mark.server_settings(LONG_MESSAGES)
class TestOpenAWorkspaceThisServerSaved:
    @pytest.fixture(scope="class")
    @classmethod
    def message(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("new-session", "-d", "-s", "0", "-n", "loft", "-c", str(server.home))
        server.tmux("set-option", "-g", "@tamed_workspaces_name", "loft")
        run_tool(server, "save", "")
        open_menu(screen)
        screen.send("1")
        return screen.wait_for_line(RESTORED, timeout=WAIT_TIMEOUT)

    def test_should_take_a_numbered_session_for_open_when_workspaces_open_finds_it_saved_by_the_running_server(
        self, message: str
    ) -> None:
        assert_that(message).contains("Restored 0 sessions; 2 were already open")


@dataclass(frozen=True)
class OfferedWhileItRestores:
    offered: str
    every_session_open: str
    entered: list[str]
    offered_again: str
    message: str
    kept: bool


@pytest.mark.server_settings(LONG_MESSAGES)
class TestRestoreOfferedOnlyWhileItRestoresSomething:
    @pytest.fixture(scope="class")
    @classmethod
    def offers(cls, server: TmuxServer, screen: Screen) -> OfferedWhileItRestores:
        before = kept_from_before_restart_by(server)
        write_workspace(before, orchard(server), started=EARLIER_START)
        write_workspace(saved_folder(server) / "evening.tsv", [Row("dusk", 0, "shell", server.work)])
        offered = open_menu(screen)
        screen.send("r")
        screen.wait_for_text(f"{RESTORED}2 sessions", WAIT_TIMEOUT)
        every_session_open = open_menu(screen)
        screen.send("Enter")
        screen.wait_for_text(f"{RESTORED}1 session", WAIT_TIMEOUT)
        entered = sessions(server)
        server.tmux("kill-session", "-t", "=cellar")
        offered_again = open_menu(screen)
        screen.send("r")
        message = screen.wait_for_text(f"{RESTORED}1 session; 1 was already open", WAIT_TIMEOUT)
        return OfferedWhileItRestores(offered, every_session_open, entered, offered_again, message, before.exists())

    def test_should_offer_to_restore_when_workspaces_menu_finds_sessions_from_before_tmux_restarted_not_open(
        self, offers: OfferedWhileItRestores
    ) -> None:
        assert_that(offers.offered).contains(f"{OFFER} · 2 sessions")

    def test_should_leave_out_the_restore_row_when_workspaces_menu_finds_every_session_open(
        self, offers: OfferedWhileItRestores
    ) -> None:
        assert_that(offers.every_session_open).does_not_contain(OFFER)

    def test_should_open_the_first_workspace_when_enter_is_pressed_on_workspaces_menu_with_every_session_open(
        self, offers: OfferedWhileItRestores
    ) -> None:
        assert_that(offers.entered).contains("dusk")

    def test_should_offer_to_restore_again_when_workspaces_menu_finds_a_restored_session_closed(
        self, offers: OfferedWhileItRestores
    ) -> None:
        assert_that(offers.offered_again).contains(f"{OFFER} · 2 sessions")

    def test_should_bring_back_the_closed_session_when_workspaces_restore_is_chosen_again(
        self, offers: OfferedWhileItRestores
    ) -> None:
        assert_that(offers.message).contains(f"{RESTORED}1 session; 1 was already open")

    def test_should_keep_the_earlier_state_when_workspaces_restore_has_brought_every_session_back(
        self, offers: OfferedWhileItRestores
    ) -> None:
        assert_that(offers.kept).is_true()


class TestRestoreNotOfferedForAnEarlierStateWithoutPaneRows:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> str:
        before = kept_from_before_restart_by(server)
        before.parent.mkdir(parents=True, exist_ok=True)
        before.write_text(f"{HEADER}\t{EARLIER_START}\t{SAVED_AT}\npasture\t1\t0\n", encoding="utf-8")
        return open_menu(screen)

    def test_should_leave_out_the_restore_row_when_workspaces_menu_finds_no_pane_row_from_before_tmux_restarted(
        self, menu: str
    ) -> None:
        assert_that(menu).does_not_contain(OFFER)


def left_by_the_last_server(server: TmuxServer, rows: list[Row]) -> str:
    autosave = autosaved_by(server)
    write_workspace(autosave, rows, started=EARLIER_START)
    written = text_of(autosave)
    server.tmux("new-session", "-d", "-s", "harvest")
    return written


@dataclass(frozen=True)
class OnePaneKept:
    kept: bool
    menu: str
    calls: list[list[str]]


@pytest.mark.server_settings(LONG_MESSAGES, NON_LOGIN_PANES)
class TestOnePaneWithAConversationFromBeforeTmuxRestarted:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer, screen: Screen) -> OnePaneKept:
        before = kept_from_before_restart_by(server)
        pasture = folder(server, "pasture")
        written = left_by_the_last_server(
            server, [Row("pasture", 0, "agent", pasture, resume=resume_command(HOST_ID), remote="")]
        )
        server.wait_until(lambda: before.exists(), AUTOSAVE_TIMEOUT)
        menu = open_menu(screen)
        screen.send("r")
        screen.wait_for_text(f"{RESTORED}1 session and restarted 1 agent", WAIT_TIMEOUT)
        server.wait_until(lambda: len(server.agent_calls()) > 0, WAIT_TIMEOUT)
        return OnePaneKept(text_of(before) == written, menu, server.agent_calls())

    def test_should_keep_the_last_servers_workspace_when_workspaces_autosave_finds_one_pane_with_a_conversation(
        self, kept: OnePaneKept
    ) -> None:
        assert_that(kept.kept).is_true()

    def test_should_offer_one_session_when_workspaces_menu_finds_one_pane_with_a_conversation_from_before_a_restart(
        self, kept: OnePaneKept
    ) -> None:
        assert_that(kept.menu).contains(f"{OFFER} · 1 session,")

    def test_should_resume_the_conversation_when_workspaces_restore_brings_back_one_pane_from_before_a_restart(
        self, kept: OnePaneKept
    ) -> None:
        assert_that(kept.calls).is_equal_to([resumed_by(HOST_ID).split(" ")])


@dataclass(frozen=True)
class OneBookmarkKept:
    kept: bool
    bookmark: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestOnePaneWithABookmarkFromBeforeTmuxRestarted:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer, screen: Screen) -> OneBookmarkKept:
        before = kept_from_before_restart_by(server)
        lookout = folder(server, "lookout")
        written = left_by_the_last_server(
            server, [Row("lookout", 0, "shell", lookout, bookmark=BOOKMARKED_AT, remote="")]
        )
        server.wait_until(lambda: before.exists(), AUTOSAVE_TIMEOUT)
        restore_from_the_menu(screen)
        return OneBookmarkKept(text_of(before) == written, server.expand("#{@tamed_bookmark}", "=lookout:"))

    def test_should_keep_the_last_servers_workspace_when_workspaces_autosave_finds_one_bookmarked_pane(
        self, kept: OneBookmarkKept
    ) -> None:
        assert_that(kept.kept).is_true()

    def test_should_bring_the_bookmark_back_when_workspaces_restore_brings_back_one_pane_from_before_a_restart(
        self, kept: OneBookmarkKept
    ) -> None:
        assert_that(kept.bookmark).is_equal_to(BOOKMARKED_AT)


class TestOnePaneWithARemoteConversationFromBeforeTmuxRestarted:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer) -> bool:
        before = kept_from_before_restart_by(server)
        boxed = folder(server, "boxed")
        written = left_by_the_last_server(server, [Row("boxed", 0, "agent", boxed, remote=resume_command(REMOTE_ID))])
        server.wait_until(lambda: before.exists(), AUTOSAVE_TIMEOUT)
        return text_of(before) == written

    def test_should_keep_the_last_servers_workspace_when_workspaces_autosave_finds_one_pane_with_a_remote_conversation(
        self, kept: bool
    ) -> None:
        assert_that(kept).is_true()


class TestOnePlainPaneFromBeforeTmuxRestarted:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer) -> bool:
        before = kept_from_before_restart_by(server)
        write_workspace(before, orchard(server))
        offer = text_of(before)
        left_by_the_last_server(server, [shell_row("0", server.home)])
        server.wait_until(lambda: saved_with(autosaved_by(server), "harvest"), AUTOSAVE_TIMEOUT)
        return text_of(before) == offer

    def test_should_keep_the_earlier_offer_when_workspaces_autosave_finds_one_plain_pane_left_by_the_last_server(
        self, kept: bool
    ) -> None:
        assert_that(kept).is_true()


@pytest.mark.server_settings(WORKSPACES_OFF)
class TestAutosaveTurnedOff:
    @pytest.fixture(scope="class")
    @classmethod
    def written(cls, server: TmuxServer) -> list[str]:
        run_tool(server, "autosave")
        return sorted(path.name for path in state_folder(server).glob("*"))

    def test_should_save_nothing_when_workspaces_autosave_runs_while_tamed_workspaces_is_off(
        self, written: list[str]
    ) -> None:
        assert_that(written).is_empty()


class TestWorkspacesTurnedOffAgain:
    @pytest.fixture(scope="class")
    @classmethod
    def hooks(cls, server: TmuxServer) -> str:
        server.tmux("set-hook", "-g", USERS_HOOK_PLACE, USERS_HOOK)
        server.tmux("set-option", "-g", "@tamed_workspaces", "off")
        plugin.load(server)
        return every_hook(server)

    def test_should_unhook_the_autosave_when_workspaces_load_runs_after_tamed_workspaces_is_turned_off(
        self, hooks: str
    ) -> None:
        assert_that(hooks).does_not_contain(AUTOSAVE)

    def test_should_keep_another_hook_at_index_43_when_workspaces_load_unhooks_the_autosave(self, hooks: str) -> None:
        assert_that(hooks).contains(f"{USERS_HOOK_PLACE} {USERS_HOOK}")


@dataclass(frozen=True)
class Removed:
    exists: bool
    message: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestDeleteAWorkspace:
    @pytest.fixture(scope="class")
    @classmethod
    def removed(cls, server: TmuxServer, screen: Screen) -> Removed:
        old = saved_folder(server) / "old.tsv"
        write_workspace(old, [Row("old", 0, "shell", server.work)])
        open_menu(screen)
        screen.send("d")
        screen.wait_for_text(REMOVAL_MENU, WAIT_TIMEOUT)
        screen.send("1")
        screen.wait_for_text("Delete the workspace old?", WAIT_TIMEOUT)
        screen.send("y")
        message = screen.wait_for_text("Deleted the workspace old", WAIT_TIMEOUT)
        return Removed(old.exists(), message)

    def test_should_delete_the_file_when_workspaces_remove_is_confirmed(self, removed: Removed) -> None:
        assert_that(removed.exists).is_false()

    def test_should_say_it_was_deleted_when_workspaces_choose_removal_leads_to_a_removal(
        self, removed: Removed
    ) -> None:
        assert_that(removed.message).contains("Deleted the workspace old")


@dataclass(frozen=True)
class TypedAhead:
    sessions: list[str]
    table: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestNumberTypedTogetherWithTheWorkspacesKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedAhead:
        server.tmux("new-session", "-d", "-s", SPARE_SESSION)
        write_workspace(saved_folder(server) / "fields.tsv", [Row("furrow", 0, "shell", server.work)])
        screen.send(PREFIX, WORKSPACES_KEY, "1")
        screen.wait_for_text("Restored 1 session", WAIT_TIMEOUT)
        server.wait_until(lambda: key_table_of(server, screen) == ROOT_TABLE, WAIT_TIMEOUT)
        return TypedAhead(sessions(server), key_table_of(server, screen))

    def test_should_restore_the_first_workspace_when_a_number_is_typed_together_with_the_workspaces_key(
        self, typed: TypedAhead
    ) -> None:
        assert_that(typed.sessions).contains("furrow")

    def test_should_go_back_to_the_root_table_when_a_key_typed_together_with_the_workspaces_key_has_reached_its_menu(
        self, typed: TypedAhead
    ) -> None:
        assert_that(typed.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class RemovalTypedAhead:
    removal_menu: str
    session: str
    table: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestNumberTypedTogetherWithTheDeleteKeyOfTheWorkspacesMenu:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> RemovalTypedAhead:
        server.tmux("new-session", "-d", "-s", SPARE_SESSION)
        write_workspace(saved_folder(server) / "old.tsv", [Row("old", 0, "shell", server.work)])
        open_menu(screen)
        server.wait_until(lambda: key_table_of(server, screen) == ROOT_TABLE, WAIT_TIMEOUT)
        screen.send("d", "1")
        removal_menu = screen.wait_for_text(REMOVAL_MENU, WAIT_TIMEOUT)
        server.wait_until(lambda: key_table_of(server, screen) == ROOT_TABLE, WAIT_TIMEOUT)
        return RemovalTypedAhead(removal_menu, screen.client_format("#{session_name}"), key_table_of(server, screen))

    def test_should_open_the_delete_menu_when_a_number_is_typed_together_with_the_delete_key_of_workspaces_menu(
        self, typed: RemovalTypedAhead
    ) -> None:
        assert_that(typed.removal_menu).contains(REMOVAL_MENU)

    def test_should_stay_in_the_session_when_a_number_is_typed_together_with_the_delete_key_of_workspaces_menu(
        self, typed: RemovalTypedAhead
    ) -> None:
        assert_that(typed.session).is_equal_to(SESSION)

    def test_should_go_back_to_the_root_table_when_workspaces_choose_removal_has_opened_the_delete_menu(
        self, typed: RemovalTypedAhead
    ) -> None:
        assert_that(typed.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class Clicked:
    menu: str
    sessions: list[str]
    pane_mode: str


@pytest.mark.server_settings(LONG_MESSAGES, MOUSE_ON)
class TestClickOnARowOfTheWorkspacesMenu:
    @pytest.fixture(scope="class")
    @classmethod
    def clicked(cls, server: TmuxServer, screen: Screen) -> Clicked:
        pane = screen.shown_pane
        write_workspace(saved_folder(server) / "fields.tsv", [Row("furrow", 0, "shell", server.work)])
        open_menu(screen)
        server.wait_until(lambda: key_table_of(server, screen) == ROOT_TABLE, WAIT_TIMEOUT)
        screen.click("fields · ")
        menu = screen.wait_for_text_gone(MENU_MARK, WAIT_TIMEOUT)
        server.wait_until(lambda: "furrow" in sessions(server), CLICK_TIMEOUT)
        return Clicked(menu, sessions(server), server.display("#{pane_mode}", pane))

    def test_should_close_the_workspaces_menu_when_a_row_of_it_is_clicked(self, clicked: Clicked) -> None:
        assert_that(clicked.menu).does_not_contain(MENU_MARK)

    def test_should_restore_nothing_when_a_saved_workspace_is_clicked_in_the_workspaces_menu(
        self, clicked: Clicked
    ) -> None:
        assert_that(clicked.sessions).does_not_contain("furrow")

    def test_should_leave_the_session_tree_open_when_a_row_of_the_workspaces_menu_is_clicked(
        self, clicked: Clicked
    ) -> None:
        assert_that(clicked.pane_mode).is_equal_to(TREE_MODE)


@pytest.mark.server_settings(f"set -g @tamed_workspaces_key {CHOSEN_KEY}")
class TestWorkspacesKeyChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer) -> str:
        return server.binding(CHOSEN_KEY)

    def test_should_bind_the_chosen_key_when_workspaces_load_reads_tamed_workspaces_key(self, chosen: str) -> None:
        assert_that(chosen).contains("tamed-workspaces menu ")


@dataclass(frozen=True)
class Dashed:
    menu: str
    sessions: list[str]
    removal_menu: str
    exists: bool


class TestAWorkspaceWhoseNameStartsWithADash:
    @pytest.fixture(scope="class")
    @classmethod
    def dashed(cls, server: TmuxServer, screen: Screen) -> Dashed:
        saved = saved_folder(server) / f"{DASHED}.tsv"
        write_workspace(saved, [Row("furrow", 0, "shell", server.work)])
        menu = open_menu(screen)
        screen.send("1")
        server.wait_until(lambda: "furrow" in shown_sessions(server), WAIT_TIMEOUT)
        restored = sessions(server)
        open_menu(screen)
        screen.send("d")
        removal_menu = screen.wait_for_text(REMOVAL_MENU, WAIT_TIMEOUT)
        screen.send("1")
        screen.wait_for_text(f"Delete the workspace {DASHED}?", WAIT_TIMEOUT)
        screen.send("y")
        server.wait_until(lambda: not saved.exists(), WAIT_TIMEOUT)
        return Dashed(menu, restored, removal_menu, saved.exists())

    def test_should_offer_the_workspace_when_workspaces_menu_lists_a_name_that_starts_with_a_dash(
        self, dashed: Dashed
    ) -> None:
        assert_that(dashed.menu).contains(f"{DASHED} · 1 session")

    def test_should_restore_it_when_workspaces_open_is_chosen_for_a_name_that_starts_with_a_dash(
        self, dashed: Dashed
    ) -> None:
        assert_that(dashed.sessions).contains("furrow")

    def test_should_offer_the_workspace_when_workspaces_choose_removal_lists_a_name_that_starts_with_a_dash(
        self, dashed: Dashed
    ) -> None:
        assert_that(dashed.removal_menu).contains(f" {DASHED} ")

    def test_should_delete_it_when_workspaces_remove_is_confirmed_for_a_name_that_starts_with_a_dash(
        self, dashed: Dashed
    ) -> None:
        assert_that(dashed.exists).is_false()


@dataclass(frozen=True)
class NarrowMenu:
    menu: str
    sessions: list[str]
    removal_menu: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestWorkspacesMenuOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def narrow(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        write_workspace(kept_from_before_restart_by(server), [Row("cellar", 0, "shell", server.work)])
        for name, session in ((INNER_DASHED, "furrow"), ("evening", "dusk"), ("morning", "dawn"), (LONG_NAME, "barn")):
            write_workspace(saved_folder(server) / f"{name}.tsv", [Row(session, 0, "shell", server.work)])
        screen.resize(NARROW_WIDTH)
        menu = open_menu(screen)
        screen.send("1")
        server.wait_until(lambda: "furrow" in shown_sessions(server), WAIT_TIMEOUT)
        restored = sessions(server)
        open_menu(screen)
        screen.send("d")
        return NarrowMenu(menu, restored, screen.wait_for_text(REMOVAL_MENU, WAIT_TIMEOUT))

    def test_should_keep_the_start_of_the_name_when_workspaces_menu_lists_a_workspace_on_a_narrow_client(
        self, narrow: NarrowMenu
    ) -> None:
        assert_that(narrow.menu).contains(
            f"evening · saved {saved_when(SAVED_AT)}", f"morning · saved {saved_when(SAVED_AT)}"
        )

    def test_should_keep_the_start_of_the_offer_when_workspaces_menu_offers_a_restore_on_a_narrow_client(
        self, narrow: NarrowMenu
    ) -> None:
        assert_that(narrow.menu).contains("Restore from before tmux restarted")

    def test_should_shorten_the_end_of_a_long_name_when_workspaces_menu_lists_it_on_a_narrow_client(
        self, narrow: NarrowMenu
    ) -> None:
        assert_that(narrow.menu).contains(LONG_NAME_SHORTENED)

    def test_should_restore_the_workspace_when_workspaces_menu_row_of_a_name_with_an_inner_dash_is_chosen_on_a_narrow_client(
        self, narrow: NarrowMenu
    ) -> None:
        assert_that(narrow.sessions).contains("furrow")

    def test_should_shorten_the_end_of_a_long_name_when_workspaces_choose_removal_lists_it_on_a_narrow_client(
        self, narrow: NarrowMenu
    ) -> None:
        assert_that(narrow.removal_menu).contains(LONG_NAME_SHORTENED)


def listed_in(menu: str) -> list[str]:
    return [name for name in MANY_WORKSPACES if f"{name} · " in menu]


@dataclass(frozen=True)
class ShortMenu:
    menu: str
    removal_menu: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestWorkspacesMenuOnAShortClient:
    @pytest.fixture(scope="class")
    @classmethod
    def short(cls, server: TmuxServer, screen: Screen) -> ShortMenu:
        for name in MANY_WORKSPACES:
            write_workspace(saved_folder(server) / f"{name}.tsv", [Row(f"s{name}", 0, "shell", server.work)])
        screen.resize_height(SHORT_HEIGHT)
        menu = open_menu(screen)
        screen.send("d")
        return ShortMenu(menu, screen.wait_for_text(REMOVAL_MENU, WAIT_TIMEOUT))

    def test_should_show_close_when_workspaces_menu_lists_more_workspaces_than_the_client_has_lines(
        self, short: ShortMenu
    ) -> None:
        assert_that(short.menu).contains("Close")

    def test_should_say_how_many_more_when_workspaces_menu_leaves_workspaces_out(self, short: ShortMenu) -> None:
        assert_that(short.menu).contains("and 9 more")

    def test_should_list_the_first_workspaces_when_workspaces_menu_leaves_workspaces_out(
        self, short: ShortMenu
    ) -> None:
        assert_that(listed_in(short.menu)).is_equal_to(MANY_WORKSPACES[:LISTED_ON_A_SHORT_CLIENT])

    def test_should_show_close_when_workspaces_choose_removal_lists_more_workspaces_than_the_client_has_lines(
        self, short: ShortMenu
    ) -> None:
        assert_that(short.removal_menu).contains("Close")

    def test_should_say_how_many_more_when_workspaces_choose_removal_leaves_workspaces_out(
        self, short: ShortMenu
    ) -> None:
        assert_that(short.removal_menu).contains("and 7 more")


@pytest.mark.server_settings(LONG_MESSAGES)
class TestWorkspacesMenuOnAShortClientWithEverySessionFromBeforeOpen:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> str:
        write_workspace(kept_from_before_restart_by(server), [Row(SESSION, 0, "shell", server.work)])
        for name in MANY_WORKSPACES:
            write_workspace(saved_folder(server) / f"{name}.tsv", [Row(f"s{name}", 0, "shell", server.work)])
        screen.resize_height(SHORT_HEIGHT)
        return open_menu(screen)

    def test_should_list_workspaces_on_the_lines_of_the_restore_row_when_workspaces_menu_finds_every_session_open(
        self, menu: str
    ) -> None:
        assert_that(listed_in(menu)).is_equal_to(MANY_WORKSPACES[:LISTED_ON_A_SHORT_CLIENT])
