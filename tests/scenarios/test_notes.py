import os
import re
import shlex
import shutil
import stat
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.screen import Screen
from tests.support.tmux import LATE_FZF, LATE_FZF_NOTICE, SESSION, WIDTH, TmuxServer

PREFIX = "C-b"
DAILY_KEY = "N"
FIND_KEY = "J"
CLIP_KEY = "C"
COPY_MODE_KEY = "["
IN_MODE = "#{pane_in_mode}"
CHOSEN_DAILY_KEY = "Y"
CHOSEN_FIND_KEY = "U"
WAIT_TIMEOUT = 10.0
NOTES_DIR = "@tamed_notes_dir"
PROJECT_ROOTS = "@tamed_project_roots"
PROJECT_SKIP = "@tamed_project_skip"
SKIPPED_FOLDER = ".claude/skills"
VI_KEYS = "set -g mode-keys vi"
LONG_MESSAGES = "set -g display-time 10000"
NOTES_PROMPT = "Notes:"
ALL_PROMPT = "Notes and projects:"
FINDER_TITLE = " Notes "
ONE_MATCH = " 1/"
NO_MATCH = " 0/"
NOTHING_LISTED = " 0/0"
BOTH_LISTED = " 2/2"
ATTEMPTS = 3
DAILY_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")
OWNER_ONLY = 0o700
MARKED = "true"
CLIPPED = "clip-me"
NOTHING_TO_CLIP = "Nothing to clip"
ENTRY_START = "**"
NOTE_HEADING = "# Mine"
CLIPPING_WINDOW = "clipping"
LINE_BREAK_FOLDER = "new\nline"
LINE_BREAK_SHOWN = "new line"
ENDING_LINE_BREAK_FOLDER = "end\n"
ENDING_LINE_BREAK_SHOWN = "end "
ENDING_TAB_FOLDER = "end\t"
TYPED_NOTE = "Brand New"
NEEDLE = "the needle line"
FIRST_LINE = "# alpha"
TYPED_OVER_A_MATCH = "alp"
OLDER_TIME = 1_000_000_000
NEWER_TIME = 2_000_000_000
NEWEST_NOTE = "zulu"
OLDEST_NOTE = "alpha"
MISSING_EDITOR = "no-such-editor"
NO_EDITOR = f"{MISSING_EDITOR} is not installed"
QUOTED_WORDS = ["-a", "", "two words", "*"]
QUOTED_EDITOR = "vi -a '' 'two words' *"
STYLED_NOTES = "#[x]notes"
RELATIVE_NOTES = "Vault"
DEFAULT_NOTES = "Notes"
PROJECT = "project"
SLOW_RIPGREP = Path(__file__).resolve().parents[1] / "support" / "slow"
GIT = shutil.which("git") or "git"
REMAIN_ON_EXIT = "set -g remain-on-exit on"
TYPED_IN_THE_NOTE = "typed-in-the-note"
TYPED_AHEAD = "typed-ahead"
TYPED_NAME = "fresh-idea"
HELD_TEXT = "echo held-$((6 * 7))"
HELD_MARK = "held-"
HELD_KEYS_TIMEOUT = 2.0
ROOT_TABLE = "root"
EARLIER_KEY = "K"
EARLIER_BINDING = "#{q;d:@tamed_command}/tamed-notes find #{q:client_name}"
MISSING_FZF = "fzf is not installed"
NARROW = "100"
ONE_COLUMN = "1"
SIZE_ERROR = "too big or too small"
FLOATING = "1"
CENTRED = ("-1", "0", "1")
ACROSS = "#{e|-:#{pane_left},#{e|-:#{e|-:#{window_width},#{pane_left}},#{pane_width}}}"
DOWN = "#{e|-:#{pane_top},#{e|-:#{e|-:#{window_height},#{pane_top}},#{pane_height}}}"
GEOMETRY = "#{window_width} #{pane_floating_flag} #{pane_left} #{pane_top} #{pane_width} #{pane_height}"
UTF_8_LINE = "\u2014 caf\u00e9 \u65e5\u672c\u8a9e \U0001f389 on {{date}}\n".encode("utf-8")
NOT_UTF_8_TEMPLATE = b"# {{title}}\ncaf\xe9 on {{title}}\n" + UTF_8_LINE + b"\n## Log\nlast line r\xe9sum\xe9\n"
UNREADABLE_TEMPLATE = b"# {{title}} from the template\n"
READABLE = 0o644
READABLE_BY_NOBODY = 0o000
ROOTED = os.geteuid() == 0


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def git_run(folder: Path, *arguments: str) -> None:
    subprocess.run([GIT, "-C", str(folder), *arguments], check=True, capture_output=True)


def git_output(folder: Path, *arguments: str) -> str:
    finished = subprocess.run([GIT, "-C", str(folder), *arguments], check=False, capture_output=True, encoding="utf-8")
    return finished.stdout.strip()


def commits(folder: Path) -> list[str]:
    if not (folder / ".git").exists():
        return []
    return git_output(folder, "log", "--format=%s").splitlines()


def use_notes(server: TmuxServer, folder: Path) -> Path:
    server.tmux("set-option", "-g", NOTES_DIR, str(folder))
    return folder


def daily_notes(folder: Path) -> list[Path]:
    daily = folder / "Daily"
    return sorted(daily.iterdir()) if daily.is_dir() else []


def first_edit(server: TmuxServer) -> list[str]:
    server.wait_until(lambda: server.edited() != [], WAIT_TIMEOUT)
    edits = server.edited()
    return edits[0] if edits else []


def edited_folder(server: TmuxServer) -> str:
    edit = first_edit(server)
    return str(Path(edit[0]).resolve()) if edit else ""


def wait_for_commit(server: TmuxServer, folder: Path) -> list[str]:
    server.wait_until(lambda: commits(folder) != [], WAIT_TIMEOUT)
    return commits(folder)


def open_finder(screen: Screen, key: str = FIND_KEY) -> None:
    press(screen, key)
    screen.wait_for_text(NOTES_PROMPT, WAIT_TIMEOUT)


def close_finder(screen: Screen) -> None:
    screen.send("Escape")
    screen.wait_for_text_gone(NOTES_PROMPT, WAIT_TIMEOUT)


def pane_text(server: TmuxServer, pane: str) -> str:
    return server.tmux("capture-pane", "-p", "-t", pane)


def held_in(server: TmuxServer, pane: str) -> str:
    server.wait_until(lambda: HELD_MARK in pane_text(server, pane), HELD_KEYS_TIMEOUT)
    return pane_text(server, pane)


def key_table(server: TmuxServer, screen: Screen) -> str:
    server.wait_until(lambda: screen.client_format("#{client_key_table}") == ROOT_TABLE, WAIT_TIMEOUT)
    return screen.client_format("#{client_key_table}")


def editor_pane(server: TmuxServer) -> str:
    server.wait_until(lambda: server.editor_panes() != [], WAIT_TIMEOUT)
    panes = server.editor_panes()
    return panes[0] if panes else ""


def pane_value(server: TmuxServer, pane: str, fmt: str) -> str:
    if not pane:
        return ""
    return server.run("display-message", "-p", "-t", pane, fmt, check=False).stdout.removesuffix("\n")


def all_panes(server: TmuxServer) -> list[str]:
    return server.tmux("list-panes", "-a", "-F", "#{pane_id}").split()


def floating_panes(server: TmuxServer) -> list[str]:
    return server.tmux("list-panes", "-a", "-f", "#{pane_floating_flag}", "-F", "#{pane_id}").split()


def wait_for_editors_to_close(server: TmuxServer) -> None:
    server.wait_until(lambda: floating_panes(server) == [], WAIT_TIMEOUT)


def type_into_the_editor(server: TmuxServer, screen: Screen, line: str) -> None:
    screen.send(line, "Enter")
    server.wait_until(lambda: line in server.typed(), WAIT_TIMEOUT)


@dataclass(frozen=True)
class Daily:
    edit: list[str]
    name: str
    text: str
    mode: int
    marker: str
    commits: list[str]
    folder: str


class TestDailyNoteInANewFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def daily(cls, server: TmuxServer, screen: Screen) -> Daily:
        notes = use_notes(server, server.work / "notes")
        press(screen, DAILY_KEY)
        edit = first_edit(server)
        made = wait_for_commit(server, notes)
        note = daily_notes(notes)[0]
        return Daily(
            edit,
            note.name,
            note.read_text(encoding="utf-8"),
            stat.S_IMODE(notes.stat().st_mode),
            git_output(notes, "config", "tamed-notes.commit"),
            made,
            str(notes),
        )

    def test_should_name_the_note_after_today_when_notes_daily_runs(self, daily: Daily) -> None:
        assert_that(daily.name).matches(DAILY_NAME.pattern)

    def test_should_open_the_note_at_its_end_when_notes_daily_runs(self, daily: Daily) -> None:
        assert_that(daily.edit[1:]).is_equal_to(["+", f"{daily.folder}/Daily/{daily.name}"])

    def test_should_start_the_editor_in_the_notes_folder_when_notes_daily_opens_it(self, daily: Daily) -> None:
        assert_that(str(Path(daily.edit[0]).resolve())).is_equal_to(str(Path(daily.folder).resolve()))

    def test_should_head_the_note_with_the_date_when_notes_daily_creates_it(self, daily: Daily) -> None:
        assert_that(daily.text).is_equal_to(f"# {daily.name.removesuffix('.md')}\n")

    def test_should_create_the_folder_for_its_owner_alone_when_tamed_notes_dir_does_not_exist(
        self, daily: Daily
    ) -> None:
        assert_that(daily.mode).is_equal_to(OWNER_ONLY)

    def test_should_mark_the_new_folder_for_commits_when_tamed_notes_history_is_on(self, daily: Daily) -> None:
        assert_that(daily.marker).is_equal_to(MARKED)

    def test_should_commit_the_new_note_when_notes_daily_has_created_it(self, daily: Daily) -> None:
        assert_that(daily.commits).is_equal_to([f"Add Daily/{daily.name}"])


@dataclass(frozen=True)
class InAPane:
    pressed_in: str
    editor: str
    new_panes: list[str]
    floating: str
    shown: str
    across: str
    down: str
    held: str
    titled: str
    border: str
    note: str
    commits_while_open: list[str]
    commits: list[str]
    panes_after: list[str]
    shown_after: str


@pytest.mark.server_settings(REMAIN_ON_EXIT)
class TestDailyNoteInAPane:
    @pytest.fixture(scope="class")
    @classmethod
    def in_a_pane(cls, server: TmuxServer, screen: Screen) -> InAPane:
        notes = use_notes(server, server.work / "notes")
        pressed_in = screen.shown_pane
        server.hold_editor()
        press(screen, DAILY_KEY)
        editor = editor_pane(server)
        note = daily_notes(notes)[0]
        border = screen.wait_for_text(f" {note.stem} ", WAIT_TIMEOUT)
        new_panes = [pane for pane in all_panes(server) if pane != pressed_in]
        opened = InAPane(
            pressed_in,
            editor,
            new_panes,
            pane_value(server, editor, "#{pane_floating_flag}"),
            screen.shown_pane,
            pane_value(server, editor, ACROSS),
            pane_value(server, editor, DOWN),
            pane_value(server, editor, "#{@tamed_editor_file}"),
            pane_value(server, editor, "#{@tamed_editor_title}"),
            border,
            str(note),
            commits(notes),
            [],
            [],
            "",
        )
        type_into_the_editor(server, screen, TYPED_IN_THE_NOTE)
        made = wait_for_commit(server, notes)
        wait_for_editors_to_close(server)
        return replace(opened, commits=made, panes_after=all_panes(server), shown_after=screen.shown_pane)

    def test_should_give_the_editor_a_pane_when_notes_daily_opens_the_note(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.new_panes).is_equal_to([in_a_pane.editor])

    def test_should_float_the_editor_over_the_window_when_notes_daily_opens_the_note(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.floating).is_equal_to(FLOATING)

    def test_should_give_the_editor_the_keys_when_notes_daily_opens_the_note(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.shown).is_equal_to(in_a_pane.editor)

    def test_should_centre_the_editor_across_the_window_when_notes_daily_opens_the_note(
        self, in_a_pane: InAPane
    ) -> None:
        assert_that(in_a_pane.across).is_in(*CENTRED)

    def test_should_centre_the_editor_down_the_window_when_notes_daily_opens_the_note(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.down).is_in(*CENTRED)

    def test_should_keep_the_real_path_of_the_note_in_tamed_editor_file_when_notes_daily_opens_it(
        self, in_a_pane: InAPane
    ) -> None:
        assert_that(in_a_pane.held).is_equal_to(str(Path(in_a_pane.note).resolve()))

    def test_should_name_the_note_in_tamed_editor_title_when_notes_daily_opens_it(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.titled).is_equal_to(Path(in_a_pane.note).stem)

    def test_should_show_the_name_of_the_note_on_the_border_when_notes_daily_opens_it(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.border).contains(f" {Path(in_a_pane.note).stem} ")

    def test_should_commit_nothing_while_the_editor_is_open_when_notes_daily_has_created_the_note(
        self, in_a_pane: InAPane
    ) -> None:
        assert_that(in_a_pane.commits_while_open).is_empty()

    def test_should_commit_the_note_when_notes_edit_has_closed_the_editor(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.commits).is_equal_to([f"Add Daily/{Path(in_a_pane.note).name}"])

    def test_should_close_the_pane_with_the_editor_when_remain_on_exit_is_on(self, in_a_pane: InAPane) -> None:
        assert_that(in_a_pane.panes_after).does_not_contain(in_a_pane.editor)

    def test_should_give_the_keys_back_to_the_pane_they_came_from_when_the_editor_closes(
        self, in_a_pane: InAPane
    ) -> None:
        assert_that(in_a_pane.shown_after).is_equal_to(in_a_pane.pressed_in)


@dataclass(frozen=True)
class TypedAfterTheKey:
    typed: list[str]
    underneath: str


class TestDailyNoteTypedIntoRightAfterTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed_after(cls, server: TmuxServer, screen: Screen) -> TypedAfterTheKey:
        use_notes(server, server.work / "notes")
        pressed_in = screen.shown_pane
        server.hold_editor()
        screen.send(PREFIX, DAILY_KEY, TYPED_AHEAD, "Enter")
        server.wait_until(lambda: server.typed() != [], WAIT_TIMEOUT)
        wait_for_editors_to_close(server)
        return TypedAfterTheKey(server.typed(), server.tmux("capture-pane", "-p", "-t", pressed_in))

    def test_should_hand_the_keys_typed_after_the_daily_key_to_the_editor_when_notes_daily_opens_the_note(
        self, typed_after: TypedAfterTheKey
    ) -> None:
        assert_that(typed_after.typed).is_equal_to([TYPED_AHEAD])

    def test_should_type_nothing_into_the_pane_underneath_when_keys_follow_the_daily_key(
        self, typed_after: TypedAfterTheKey
    ) -> None:
        assert_that(typed_after.underneath).does_not_contain(TYPED_AHEAD)


@dataclass(frozen=True)
class OpenAlready:
    editor: str
    shown: str
    editors: int


class TestDailyNoteOpenAlready:
    @pytest.fixture(scope="class")
    @classmethod
    def open_already(cls, server: TmuxServer, screen: Screen) -> OpenAlready:
        use_notes(server, server.work / "notes")
        server.hold_editor()
        press(screen, DAILY_KEY)
        editor = editor_pane(server)
        server.tmux("new-window")
        press(screen, DAILY_KEY)
        server.wait_until(lambda: screen.shown_pane == editor, WAIT_TIMEOUT)
        return OpenAlready(editor, screen.shown_pane, len(server.edited()))

    def test_should_go_to_the_editor_when_notes_daily_finds_the_note_open_in_another_window(
        self, open_already: OpenAlready
    ) -> None:
        assert_that(open_already.shown).is_equal_to(open_already.editor)

    def test_should_start_no_second_editor_when_notes_daily_finds_the_note_open(
        self, open_already: OpenAlready
    ) -> None:
        assert_that(open_already.editors).is_equal_to(1)


@dataclass(frozen=True)
class Resized:
    opened: str
    narrowed: str
    widened: str
    messages: str


class TestDailyNoteThroughAResize:
    @pytest.fixture(scope="class")
    @classmethod
    def resized(cls, server: TmuxServer, screen: Screen) -> Resized:
        use_notes(server, server.work / "notes")
        server.hold_editor()
        press(screen, DAILY_KEY)
        editor = editor_pane(server)
        opened = pane_value(server, editor, GEOMETRY)
        screen.resize(NARROW)
        server.wait_until(lambda: pane_value(server, editor, GEOMETRY).startswith(f"{NARROW} "), WAIT_TIMEOUT)
        narrowed = pane_value(server, editor, GEOMETRY)
        screen.resize(WIDTH)
        server.wait_until(lambda: pane_value(server, editor, GEOMETRY) == opened, WAIT_TIMEOUT)
        widened = pane_value(server, editor, GEOMETRY)
        screen.resize(ONE_COLUMN)
        server.wait_until(lambda: pane_value(server, editor, "#{window_width}") == ONE_COLUMN, WAIT_TIMEOUT)
        screen.resize(WIDTH)
        server.wait_until(lambda: pane_value(server, editor, GEOMETRY) == opened, WAIT_TIMEOUT)
        return Resized(opened, narrowed, widened, server.tmux("show-messages"))

    def test_should_shrink_the_editor_with_its_window_when_the_window_narrows(self, resized: Resized) -> None:
        assert_that(resized.narrowed).is_not_equal_to(resized.opened)

    def test_should_give_the_editor_its_share_and_place_back_when_the_window_grows_again(
        self, resized: Resized
    ) -> None:
        assert_that(resized.widened).is_equal_to(resized.opened)

    def test_should_show_no_error_when_the_window_is_one_column_wide_while_the_editor_is_open(
        self, resized: Resized
    ) -> None:
        assert_that(resized.messages).does_not_contain(SIZE_ERROR)


def resize_and_back(server: TmuxServer, screen: Screen, editor: str) -> None:
    screen.resize(NARROW)
    server.wait_until(lambda: pane_value(server, editor, "#{window_width}") == NARROW, WAIT_TIMEOUT)
    screen.resize(WIDTH)
    server.wait_until(lambda: pane_value(server, editor, "#{window_width}") == WIDTH, WAIT_TIMEOUT)


@dataclass(frozen=True)
class OverAZoomedPane:
    border: str
    title: str
    opened: str
    widened: str
    zoomed: str


class TestDailyNoteOverAZoomedPaneThroughAResize:
    @pytest.fixture(scope="class")
    @classmethod
    def over_a_zoomed_pane(cls, server: TmuxServer, screen: Screen) -> OverAZoomedPane:
        notes = use_notes(server, server.work / "notes")
        pressed_in = screen.shown_pane
        server.tmux("split-window", "-d", "-t", pressed_in)
        server.tmux("resize-pane", "-Z", "-t", pressed_in)
        server.hold_editor()
        press(screen, DAILY_KEY)
        editor = editor_pane(server)
        title = daily_notes(notes)[0].stem
        border = screen.wait_for_text(f" {title} ", WAIT_TIMEOUT)
        opened = pane_value(server, editor, GEOMETRY)
        resize_and_back(server, screen, editor)
        server.wait_until(lambda: pane_value(server, editor, GEOMETRY) == opened, WAIT_TIMEOUT)
        widened = pane_value(server, editor, GEOMETRY)
        return OverAZoomedPane(border, title, opened, widened, pane_value(server, pressed_in, "#{window_zoomed_flag}"))

    def test_should_show_the_editor_over_a_zoomed_pane_when_notes_daily_opens_the_note(
        self, over_a_zoomed_pane: OverAZoomedPane
    ) -> None:
        assert_that(over_a_zoomed_pane.border).contains(f" {over_a_zoomed_pane.title} ")

    def test_should_give_the_editor_its_share_back_over_a_zoomed_pane_when_the_window_grows_again(
        self, over_a_zoomed_pane: OverAZoomedPane
    ) -> None:
        assert_that(over_a_zoomed_pane.widened).is_equal_to(over_a_zoomed_pane.opened)

    def test_should_keep_the_window_zoomed_when_the_editor_gets_its_share_back(
        self, over_a_zoomed_pane: OverAZoomedPane
    ) -> None:
        assert_that(over_a_zoomed_pane.zoomed).is_equal_to("1")


@dataclass(frozen=True)
class ZoomedThroughAResize:
    opened: str
    zoomed: str
    unzoomed: str


class TestDailyNoteZoomedThroughAResize:
    @pytest.fixture(scope="class")
    @classmethod
    def zoomed_through(cls, server: TmuxServer, screen: Screen) -> ZoomedThroughAResize:
        use_notes(server, server.work / "notes")
        server.hold_editor()
        press(screen, DAILY_KEY)
        editor = editor_pane(server)
        opened = pane_value(server, editor, GEOMETRY)
        server.run("resize-pane", "-Z", "-t", editor, check=False)
        resize_and_back(server, screen, editor)
        zoomed = pane_value(server, editor, "#{window_zoomed_flag}")
        server.run("resize-pane", "-Z", "-t", editor, check=False)
        server.wait_until(lambda: pane_value(server, editor, GEOMETRY) == opened, WAIT_TIMEOUT)
        return ZoomedThroughAResize(opened, zoomed, pane_value(server, editor, GEOMETRY))

    def test_should_keep_the_editor_zoomed_when_the_window_is_resized_meanwhile(
        self, zoomed_through: ZoomedThroughAResize
    ) -> None:
        assert_that(zoomed_through.zoomed).is_equal_to("1")

    def test_should_give_the_editor_its_share_and_place_back_when_it_is_unzoomed_after_a_resize(
        self, zoomed_through: ZoomedThroughAResize
    ) -> None:
        assert_that(zoomed_through.unzoomed).is_equal_to(zoomed_through.opened)


@dataclass(frozen=True)
class Unrecorded:
    history: bool
    edit: list[str]
    created: list[str]


@dataclass(frozen=True)
class StyledFolder:
    notes: str
    edited_in: str
    clipped_to: str
    clip_message: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestDailyNoteInAFolderNamedWithStyleMarkup:
    @pytest.fixture(scope="class")
    @classmethod
    def styled(cls, server: TmuxServer, screen: Screen) -> StyledFolder:
        notes = use_notes(server, server.work / STYLED_NOTES)
        press(screen, DAILY_KEY)
        edited_in = edited_folder(server)
        wait_for_editors_to_close(server)
        clip_in(server, screen, server.work, CLIPPED)
        clipped_to = f"Clipped 1 line to {notes}/Daily/"
        message = screen.wait_for_text(clipped_to, WAIT_TIMEOUT)
        return StyledFolder(str(notes.resolve()), edited_in, clipped_to, message)

    def test_should_open_the_editor_in_the_notes_folder_when_tamed_notes_dir_holds_style_markup(
        self, styled: StyledFolder
    ) -> None:
        assert_that(styled.edited_in).is_equal_to(styled.notes)

    def test_should_name_the_notes_folder_as_written_when_notes_clip_runs_with_style_markup_in_tamed_notes_dir(
        self, styled: StyledFolder
    ) -> None:
        assert_that(styled.clip_message).contains(styled.clipped_to)


def clip_in(server: TmuxServer, screen: Screen, folder: Path, text: str) -> None:
    printed = shlex.join(["printf", "%s\\n", text])
    clip = shlex.join([str(plugin.tool_path("notes")), "clip", screen.client, screen.shown_pane])
    server.run("run-shell", "-c", str(folder), f"{printed} | {clip}", check=False)


def text_of(note: Path) -> str:
    return note.read_text(encoding="utf-8") if note.is_file() else ""


@dataclass(frozen=True)
class RelativeFolder:
    notes: list[str]
    edit: list[str]
    edited_in: str
    note: str
    vault: str
    text: str
    message: str
    in_the_project: list[str]


@pytest.mark.server_settings(LONG_MESSAGES)
class TestDailyNoteInARelativeFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def relative(cls, server: TmuxServer, screen: Screen) -> RelativeFolder:
        server.tmux("set-option", "-g", NOTES_DIR, RELATIVE_NOTES)
        project = server.work / PROJECT
        project.mkdir()
        server.tmux("new-session", "-d", "-s", PROJECT, "-c", str(project))
        screen.show(PROJECT)
        press(screen, DAILY_KEY)
        edit = first_edit(server)
        wait_for_editors_to_close(server)
        clip_in(server, screen, project, CLIPPED)
        message = screen.wait_for_text("Clipped 1 line to", WAIT_TIMEOUT)
        vault = server.home / RELATIVE_NOTES
        note = vault / "Daily" / Path(edit[-1] if edit else "").name
        return RelativeFolder(
            [path.name for path in daily_notes(vault)],
            edit[1:],
            edited_folder(server),
            str(note),
            str(vault.resolve()),
            text_of(note),
            message,
            sorted(path.name for path in project.iterdir()),
        )

    def test_should_make_the_daily_note_below_the_home_folder_when_tamed_notes_dir_is_relative(
        self, relative: RelativeFolder
    ) -> None:
        assert_that(relative.notes).is_length(1)

    def test_should_open_the_daily_note_by_its_full_path_when_tamed_notes_dir_is_relative(
        self, relative: RelativeFolder
    ) -> None:
        assert_that(relative.edit).is_equal_to(["+", relative.note])

    def test_should_start_the_editor_in_the_notes_folder_below_the_home_folder_when_tamed_notes_dir_is_relative(
        self, relative: RelativeFolder
    ) -> None:
        assert_that(relative.edited_in).is_equal_to(relative.vault)

    def test_should_clip_to_the_daily_note_below_the_home_folder_when_tamed_notes_dir_is_relative(
        self, relative: RelativeFolder
    ) -> None:
        assert_that(relative.text).contains(f"```\n{CLIPPED}\n```\n")

    def test_should_name_the_daily_note_below_the_home_folder_when_notes_clip_runs_with_a_relative_tamed_notes_dir(
        self, relative: RelativeFolder
    ) -> None:
        assert_that(relative.message).contains(f"Clipped 1 line to ~/{RELATIVE_NOTES}/Daily/{Path(relative.note).name}")

    def test_should_make_nothing_in_the_folder_the_session_started_in_when_tamed_notes_dir_is_relative(
        self, relative: RelativeFolder
    ) -> None:
        assert_that(relative.in_the_project).is_empty()


@dataclass(frozen=True)
class EmptyFolder:
    notes: list[str]
    opened_in: str
    daily: str


@pytest.mark.server_settings(f"set -g {NOTES_DIR} ''")
class TestDailyNoteWithAnEmptyNotesFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def emptied(cls, server: TmuxServer, screen: Screen) -> EmptyFolder:
        daily = server.home / DEFAULT_NOTES / "Daily"
        press(screen, DAILY_KEY)
        edit = first_edit(server)
        return EmptyFolder(
            [path.name for path in daily_notes(daily.parent)],
            str(Path(edit[-1] if edit else "").parent),
            str(daily),
        )

    def test_should_make_the_daily_note_in_the_default_notes_folder_when_tamed_notes_dir_is_empty(
        self, emptied: EmptyFolder
    ) -> None:
        assert_that(emptied.notes).is_length(1)

    def test_should_open_the_daily_note_in_the_default_notes_folder_when_tamed_notes_dir_is_empty(
        self, emptied: EmptyFolder
    ) -> None:
        assert_that(emptied.opened_in).is_equal_to(emptied.daily)


@pytest.mark.server_settings("set -g @tamed_notes_history off")
class TestDailyNoteWithoutHistory:
    @pytest.fixture(scope="class")
    @classmethod
    def unrecorded(cls, server: TmuxServer, screen: Screen) -> Unrecorded:
        notes = use_notes(server, server.work / "notes")
        press(screen, DAILY_KEY)
        edit = first_edit(server)
        return Unrecorded((notes / ".git").exists(), edit, [str(note) for note in daily_notes(notes)])

    def test_should_keep_no_history_when_tamed_notes_history_is_off(self, unrecorded: Unrecorded) -> None:
        assert_that(unrecorded.history).is_false()

    def test_should_open_the_new_daily_note_when_tamed_notes_history_is_off(self, unrecorded: Unrecorded) -> None:
        assert_that(unrecorded.edit[1:]).is_equal_to(["+", *unrecorded.created])


@dataclass(frozen=True)
class Reopened:
    status: int
    edits: list[list[str]]
    created: list[str]


class TestDailyNoteOpenedAgainUnchanged:
    @pytest.fixture(scope="class")
    @classmethod
    def reopened(cls, server: TmuxServer, screen: Screen) -> Reopened:
        notes = use_notes(server, server.work / "notes")
        command = shlex.join([str(plugin.tool_path("notes")), "daily", screen.client])
        server.run("run-shell", command, check=False)
        wait_for_editors_to_close(server)
        status = server.run("run-shell", command, check=False).returncode
        wait_for_editors_to_close(server)
        return Reopened(status, [edit[1:] for edit in server.edited()], [str(note) for note in daily_notes(notes)])

    def test_should_succeed_when_notes_daily_opens_a_note_left_unchanged(self, reopened: Reopened) -> None:
        assert_that(reopened.status).is_equal_to(0)

    def test_should_open_the_note_each_time_when_notes_daily_runs_twice(self, reopened: Reopened) -> None:
        assert_that(reopened.edits).is_equal_to([["+", *reopened.created]] * 2)


@dataclass(frozen=True)
class Uneditable:
    shown: str
    notes: list[Path]
    folder: bool


@pytest.mark.server_environment(VISUAL=MISSING_EDITOR)
@pytest.mark.server_settings(LONG_MESSAGES)
class TestDailyNoteWithoutTheEditor:
    @pytest.fixture(scope="class")
    @classmethod
    def uneditable(cls, server: TmuxServer, screen: Screen) -> Uneditable:
        notes = use_notes(server, server.work / "notes")
        press(screen, DAILY_KEY)
        shown = screen.wait_for_text(NO_EDITOR, WAIT_TIMEOUT)
        return Uneditable(shown, daily_notes(notes), notes.exists())

    def test_should_say_that_the_editor_is_missing_when_notes_daily_cannot_find_it(
        self, uneditable: Uneditable
    ) -> None:
        assert_that(uneditable.shown).contains(NO_EDITOR)

    def test_should_make_no_daily_note_when_notes_daily_cannot_find_the_editor(self, uneditable: Uneditable) -> None:
        assert_that(uneditable.notes).is_empty()

    def test_should_make_no_notes_folder_when_notes_daily_cannot_find_the_editor(self, uneditable: Uneditable) -> None:
        assert_that(uneditable.folder).is_false()


@dataclass(frozen=True)
class QuotedEditor:
    edit: list[str]
    created: list[str]


@pytest.mark.server_environment(VISUAL=QUOTED_EDITOR)
class TestDailyNoteInAnEditorSetWithQuotes:
    @pytest.fixture(scope="class")
    @classmethod
    def quoted(cls, server: TmuxServer, screen: Screen) -> QuotedEditor:
        notes = use_notes(server, server.work / "notes")
        press(screen, DAILY_KEY)
        edit = first_edit(server)
        return QuotedEditor(edit[1:], [str(note) for note in daily_notes(notes)])

    def test_should_hand_the_editor_its_words_as_sh_splits_them_when_the_editor_setting_holds_quotes(
        self, quoted: QuotedEditor
    ) -> None:
        assert_that(quoted.edit).is_equal_to([*QUOTED_WORDS, "+", *quoted.created])


@dataclass(frozen=True)
class Existing:
    history: bool
    text: str


class TestDailyNoteInAFolderThatExists:
    @pytest.fixture(scope="class")
    @classmethod
    def existing(cls, server: TmuxServer, screen: Screen) -> Existing:
        notes = use_notes(server, server.work / "notes")
        (notes / "Templates").mkdir(parents=True)
        (notes / "Templates" / "Daily.md").write_text("Day {{date}} at {{time}}\n", encoding="utf-8")
        press(screen, DAILY_KEY)
        first_edit(server)
        return Existing((notes / ".git").exists(), daily_notes(notes)[0].read_text(encoding="utf-8"))

    def test_should_start_no_history_when_tamed_notes_dir_exists_already(self, existing: Existing) -> None:
        assert_that(existing.history).is_false()

    def test_should_fill_in_the_template_when_notes_daily_finds_one(self, existing: Existing) -> None:
        assert_that(existing.text).matches(r"^Day \d{4}-\d{2}-\d{2} at \d{2}:\d{2}\n$")


@dataclass(frozen=True)
class FromATemplate:
    daily: str
    clipped: str
    day: str


def bytes_of_the_daily_note(folder: Path) -> str:
    notes = daily_notes(folder)
    return notes[0].read_bytes().decode("latin-1") if notes else ""


def with_template(folder: Path, template: bytes, mode: int) -> Path:
    path = folder / "Templates" / "Daily.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(template)
    path.chmod(mode)
    return folder


def from_a_template(server: TmuxServer, screen: Screen, template: bytes, mode: int) -> FromATemplate:
    daily = use_notes(server, with_template(server.work / "daily", template, mode))
    press(screen, DAILY_KEY)
    first_edit(server)
    wait_for_editors_to_close(server)
    clipped = use_notes(server, with_template(server.work / "clipped", template, mode))
    clip_in(server, screen, clipped, CLIPPED)
    server.wait_until(lambda: CLIPPED in bytes_of_the_daily_note(clipped), WAIT_TIMEOUT)
    made = daily_notes(daily)
    return FromATemplate(bytes_of_the_daily_note(daily), bytes_of_the_daily_note(clipped), made[0].stem if made else "")


def filled(template: bytes, day: str) -> str:
    return template.decode("latin-1").replace("{{title}}", day).replace("{{date}}", day)


class TestDailyNoteFromATemplateWithALatin1Byte:
    @pytest.fixture(scope="class")
    @classmethod
    def not_utf_8(cls, server: TmuxServer, screen: Screen) -> FromATemplate:
        return from_a_template(server, screen, NOT_UTF_8_TEMPLATE, READABLE)

    def test_should_copy_every_line_of_the_template_when_notes_daily_finds_a_byte_that_is_not_utf_8_in_it(
        self, not_utf_8: FromATemplate
    ) -> None:
        assert_that(not_utf_8.daily).is_equal_to(filled(NOT_UTF_8_TEMPLATE, not_utf_8.day))

    def test_should_copy_every_line_of_the_template_when_notes_clip_finds_a_byte_that_is_not_utf_8_in_it(
        self, not_utf_8: FromATemplate
    ) -> None:
        assert_that(not_utf_8.clipped).starts_with(filled(NOT_UTF_8_TEMPLATE, not_utf_8.day))


@pytest.mark.skipif(ROOTED, reason="root reads a file whatever its mode")
class TestDailyNoteFromATemplateThatCannotBeRead:
    @pytest.fixture(scope="class")
    @classmethod
    def unreadable(cls, server: TmuxServer, screen: Screen) -> FromATemplate:
        return from_a_template(server, screen, UNREADABLE_TEMPLATE, READABLE_BY_NOBODY)

    def test_should_head_the_note_with_the_date_when_notes_daily_cannot_read_the_template(
        self, unreadable: FromATemplate
    ) -> None:
        assert_that(unreadable.daily).is_equal_to(f"# {unreadable.day}\n")

    def test_should_head_the_note_with_the_date_when_notes_clip_cannot_read_the_template(
        self, unreadable: FromATemplate
    ) -> None:
        assert_that(unreadable.clipped).starts_with(f"# {unreadable.day}\n")


class TestDailyNoteInAFolderTheHelperMarked:
    @pytest.fixture(scope="class")
    @classmethod
    def made(cls, server: TmuxServer, screen: Screen) -> list[str]:
        notes = use_notes(server, server.work / "notes")
        notes.mkdir()
        git_run(notes, "init", "-q")
        git_run(notes, "config", "tmux-notes.commit", "true")
        press(screen, DAILY_KEY)
        made = wait_for_commit(server, notes)
        return [subject.removesuffix(daily_notes(notes)[0].name) for subject in made]

    def test_should_commit_to_a_folder_the_helper_marked_when_tmux_notes_commit_is_true(self, made: list[str]) -> None:
        assert_that(made).is_equal_to(["Add Daily/"])


@dataclass(frozen=True)
class Clipped:
    text: str
    message: str
    commits: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestClipToTheDailyNote:
    @pytest.fixture(scope="class")
    @classmethod
    def clipped(cls, server: TmuxServer, screen: Screen) -> Clipped:
        notes = use_notes(server, server.work / "notes")
        pane = screen.shown_pane
        server.tmux("respawn-pane", "-k", "-t", pane, f"printf '{CLIPPED}\\n'; sleep 600")
        server.wait_until(lambda: CLIPPED in server.tmux("capture-pane", "-p", "-t", pane), WAIT_TIMEOUT)
        server.tmux("copy-mode", "-t", pane)
        server.tmux("send-keys", "-t", pane, "-X", "search-backward-text", CLIPPED)
        screen.send(CLIP_KEY)
        made = wait_for_commit(server, notes)
        message = screen.wait_for_text("Clipped 1 line to", WAIT_TIMEOUT)
        return Clipped(daily_notes(notes)[0].read_text(encoding="utf-8"), message, made)

    def test_should_fence_the_line_in_the_daily_note_when_notes_clip_runs(self, clipped: Clipped) -> None:
        assert_that(clipped.text).contains(f"```\n{CLIPPED}\n```\n")

    def test_should_say_what_was_clipped_when_notes_clip_has_written_it(self, clipped: Clipped) -> None:
        assert_that(clipped.message).contains("Clipped 1 line to")

    def test_should_commit_the_clip_when_notes_clip_has_written_it(self, clipped: Clipped) -> None:
        assert_that(clipped.commits[0]).starts_with("Clip 1 line to Daily/")


@dataclass(frozen=True)
class NothingClipped:
    message: str
    notes: list[Path]
    folder: bool


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestClipOfAnEmptyLine:
    @pytest.fixture(scope="class")
    @classmethod
    def nothing_clipped(cls, server: TmuxServer, screen: Screen) -> NothingClipped:
        notes = use_notes(server, server.work / "notes")
        pane = screen.shown_pane
        server.tmux("respawn-pane", "-k", "-t", pane, f"printf '{CLIPPED}\\n\\n{CLIPPED}\\n'; sleep 600")
        server.wait_until(lambda: CLIPPED in server.tmux("capture-pane", "-p", "-t", pane), WAIT_TIMEOUT)
        server.tmux("copy-mode", "-t", pane)
        server.tmux("send-keys", "-t", pane, "-X", "search-backward-text", CLIPPED)
        server.tmux("send-keys", "-t", pane, "-X", "cursor-up")
        screen.send(CLIP_KEY)
        message = screen.wait_for_text(NOTHING_TO_CLIP, WAIT_TIMEOUT)
        return NothingClipped(message, daily_notes(notes), notes.exists())

    def test_should_say_there_is_nothing_to_clip_when_notes_clip_gets_an_empty_line(
        self, nothing_clipped: NothingClipped
    ) -> None:
        assert_that(nothing_clipped.message).contains(NOTHING_TO_CLIP)

    def test_should_make_no_daily_note_when_notes_clip_gets_an_empty_line(
        self, nothing_clipped: NothingClipped
    ) -> None:
        assert_that(nothing_clipped.notes).is_empty()

    def test_should_make_no_notes_folder_when_notes_clip_gets_an_empty_line(
        self, nothing_clipped: NothingClipped
    ) -> None:
        assert_that(nothing_clipped.folder).is_false()


def clip_commits(folder: Path) -> list[str]:
    return [subject for subject in commits(folder) if subject.startswith("Clip ")]


@dataclass(frozen=True)
class ClippedInANote:
    text: str
    commits: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestClipFromAnOpenNote:
    @pytest.fixture(scope="class")
    @classmethod
    def clipped_in_a_note(cls, server: TmuxServer, screen: Screen) -> ClippedInANote:
        notes = use_notes(server, server.work / "notes")
        server.hold_editor()
        press(screen, DAILY_KEY)
        editor = editor_pane(server)
        screen.send(CLIPPED)
        server.wait_until(lambda: CLIPPED in server.tmux("capture-pane", "-p", "-t", editor), WAIT_TIMEOUT)
        press(screen, COPY_MODE_KEY)
        server.wait_until(lambda: pane_value(server, editor, IN_MODE) == "1", WAIT_TIMEOUT)
        server.tmux("send-keys", "-t", editor, "-X", "search-backward-text", CLIPPED)
        screen.send(CLIP_KEY)
        server.wait_until(lambda: clip_commits(notes) != [], WAIT_TIMEOUT)
        return ClippedInANote(daily_notes(notes)[0].read_text(encoding="utf-8"), clip_commits(notes))

    def test_should_clip_the_line_to_the_daily_note_when_notes_clip_runs_in_the_open_note(
        self, clipped_in_a_note: ClippedInANote
    ) -> None:
        assert_that(clipped_in_a_note.text).contains(f"```\n{CLIPPED}\n```\n")

    def test_should_commit_the_clip_when_notes_clip_runs_in_the_open_note(
        self, clipped_in_a_note: ClippedInANote
    ) -> None:
        assert_that(clipped_in_a_note.commits).is_length(1)


@dataclass(frozen=True)
class Spaced:
    empty: str
    after_a_blank_line: str
    after_only_a_line_break: str
    after_a_line_break: str
    after_no_line_break: str


def clipped_after(server: TmuxServer, screen: Screen, note: Path, text: str) -> str:
    note.write_text(text, encoding="utf-8")
    clip_in(server, screen, server.work, CLIPPED)
    return text_of(note)


class TestClipSpacingInTheDailyNote:
    @pytest.fixture(scope="class")
    @classmethod
    def spaced(cls, server: TmuxServer, screen: Screen) -> Spaced:
        notes = use_notes(server, with_template(server.work / "notes", b"", READABLE))
        clip_in(server, screen, server.work, CLIPPED)
        note = daily_notes(notes)[0]
        return Spaced(
            text_of(note),
            clipped_after(server, screen, note, f"{NOTE_HEADING}\n\n"),
            clipped_after(server, screen, note, "\n"),
            clipped_after(server, screen, note, f"{NOTE_HEADING}\n"),
            clipped_after(server, screen, note, NOTE_HEADING),
        )

    def test_should_start_the_note_with_the_entry_when_notes_clip_writes_to_an_empty_note(self, spaced: Spaced) -> None:
        assert_that(spaced.empty).starts_with(ENTRY_START)

    def test_should_add_no_second_blank_line_when_notes_clip_writes_to_a_note_that_ends_in_a_blank_line(
        self, spaced: Spaced
    ) -> None:
        assert_that(spaced.after_a_blank_line).starts_with(f"{NOTE_HEADING}\n\n{ENTRY_START}")

    def test_should_follow_at_once_when_notes_clip_writes_to_a_note_that_is_one_line_break(
        self, spaced: Spaced
    ) -> None:
        assert_that(spaced.after_only_a_line_break).starts_with(f"\n{ENTRY_START}")

    def test_should_add_one_blank_line_when_notes_clip_writes_to_a_note_that_ends_in_a_line_break(
        self, spaced: Spaced
    ) -> None:
        assert_that(spaced.after_a_line_break).starts_with(f"{NOTE_HEADING}\n\n{ENTRY_START}")

    def test_should_add_a_line_break_and_a_blank_line_when_notes_clip_writes_to_a_note_without_a_final_line_break(
        self, spaced: Spaced
    ) -> None:
        assert_that(spaced.after_no_line_break).starts_with(f"{NOTE_HEADING}\n\n{ENTRY_START}")


@dataclass(frozen=True)
class ClippedFromFolders:
    text: str
    source: str


def clip_from(server: TmuxServer, screen: Screen, folder: Path) -> None:
    folder.mkdir()
    pane = screen.shown_pane
    server.tmux("respawn-pane", "-k", "-t", pane, "-c", str(folder), "sleep 600")
    server.wait_until(lambda: server.expand("#{pane_current_path}", pane) == str(folder), WAIT_TIMEOUT)
    clip_in(server, screen, server.work, CLIPPED)


def in_the_header(shown: str) -> str:
    return f" · `~/{shown}`\n\n```\n{CLIPPED}\n"


class TestClipFromFoldersNamedWithALineBreakOrATab:
    @pytest.fixture(scope="class")
    @classmethod
    def clipped_from_folders(cls, server: TmuxServer, screen: Screen) -> ClippedFromFolders:
        notes = use_notes(server, server.work / "notes")
        pane = screen.shown_pane
        server.tmux("rename-window", "-t", pane, CLIPPING_WINDOW)
        window = server.display("#{window_index}", pane)
        for name in (LINE_BREAK_FOLDER, ENDING_LINE_BREAK_FOLDER, ENDING_TAB_FOLDER):
            clip_from(server, screen, server.home / name)
        source = f"{ENTRY_START} · {SESSION} › {window}:{CLIPPING_WINDOW} · "
        return ClippedFromFolders(text_of(daily_notes(notes)[0]), source)

    def test_should_name_the_whole_folder_when_notes_clip_runs_in_a_folder_with_a_line_break(
        self, clipped_from_folders: ClippedFromFolders
    ) -> None:
        assert_that(clipped_from_folders.text).contains(in_the_header(LINE_BREAK_SHOWN))

    def test_should_write_a_space_for_the_line_break_that_ends_the_folder_when_notes_clip_runs_in_such_a_folder(
        self, clipped_from_folders: ClippedFromFolders
    ) -> None:
        assert_that(clipped_from_folders.text).contains(in_the_header(ENDING_LINE_BREAK_SHOWN))

    def test_should_keep_the_tab_that_ends_the_folder_when_notes_clip_runs_in_such_a_folder(
        self, clipped_from_folders: ClippedFromFolders
    ) -> None:
        assert_that(clipped_from_folders.text).contains(in_the_header(ENDING_TAB_FOLDER))

    def test_should_name_the_session_and_window_as_before_when_notes_clip_reads_the_folder_on_its_own(
        self, clipped_from_folders: ClippedFromFolders
    ) -> None:
        assert_that(clipped_from_folders.text).contains(clipped_from_folders.source)


@dataclass(frozen=True)
class Found:
    edit: list[str]
    path: str
    preview: str


class TestFindANoteByItsText:
    @pytest.fixture(scope="class")
    @classmethod
    def found(cls, server: TmuxServer, screen: Screen) -> Found:
        notes = use_notes(server, server.work / "notes")
        note = notes / "Ideas" / "alpha.md"
        note.parent.mkdir(parents=True)
        note.write_text(f"{FIRST_LINE}\n{NEEDLE}\n", encoding="utf-8")
        open_finder(screen)
        screen.send(NEEDLE)
        preview = screen.wait_for_capture(lambda capture: ONE_MATCH in capture and FIRST_LINE in capture, WAIT_TIMEOUT)
        screen.send("Enter")
        return Found(first_edit(server), str(note), preview)

    def test_should_show_the_lines_around_the_match_when_notes_preview_runs(self, found: Found) -> None:
        assert_that(found.preview).contains(FIRST_LINE)

    def test_should_open_the_note_at_the_matching_line_when_notes_choose_returns_a_line(self, found: Found) -> None:
        assert_that(found.edit[1:]).is_equal_to(["+2", found.path])


@dataclass(frozen=True)
class Created:
    edit: list[str]
    path: str
    text: str
    commits: list[str]


class TestFindCreatesANote:
    @pytest.fixture(scope="class")
    @classmethod
    def created(cls, server: TmuxServer, screen: Screen) -> Created:
        notes = use_notes(server, server.work / "notes")
        open_finder(screen)
        screen.send(TYPED_NOTE)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("Enter")
        edit = first_edit(server)
        made = wait_for_commit(server, notes)
        note = notes / f"{TYPED_NOTE}.md"
        return Created(edit, str(note), note.read_text(encoding="utf-8"), made)

    def test_should_open_the_note_as_typed_when_notes_pick_finds_no_match(self, created: Created) -> None:
        assert_that(created.edit[1:]).is_equal_to([created.path])

    def test_should_head_the_note_with_its_name_when_notes_choose_creates_it(self, created: Created) -> None:
        assert_that(created.text).is_equal_to(f"# {TYPED_NOTE}\n")

    def test_should_commit_the_note_when_notes_choose_has_created_it(self, created: Created) -> None:
        assert_that(created.commits).is_equal_to([f"Add {TYPED_NOTE}.md"])


@dataclass(frozen=True)
class TypedAhead:
    listed: str
    edit: list[str]
    path: str


@pytest.mark.server_stubs(SLOW_RIPGREP)
class TestFindCreatesANoteTypedBeforeTheNotesHaveLoaded:
    @pytest.fixture(scope="class")
    @classmethod
    def typed_ahead(cls, server: TmuxServer, screen: Screen) -> TypedAhead:
        notes = use_notes(server, server.work / "notes")
        notes.mkdir()
        (notes / "alpha.md").write_text(f"{FIRST_LINE}\n", encoding="utf-8")
        open_finder(screen)
        listed = screen.wait_for_text(NOTHING_LISTED, WAIT_TIMEOUT)
        screen.send(TYPED_NOTE, "Enter")
        return TypedAhead(listed, first_edit(server)[1:], str(notes / f"{TYPED_NOTE}.md"))

    def test_should_take_keys_before_its_list_has_loaded_when_notes_choose_reads_a_slow_notes_list(
        self, typed_ahead: TypedAhead
    ) -> None:
        assert_that(typed_ahead.listed).contains(NOTHING_LISTED)

    def test_should_create_the_note_as_typed_when_notes_loaded_finds_an_enter_pressed_before_the_list(
        self, typed_ahead: TypedAhead
    ) -> None:
        assert_that(typed_ahead.edit).is_equal_to([typed_ahead.path])


def create_typed_with_its_enter(server: TmuxServer, screen: Screen, note: Path) -> list[list[str]]:
    before = len(server.edited())
    open_finder(screen)
    screen.wait_for_text(BOTH_LISTED, WAIT_TIMEOUT)
    screen.send(TYPED_NOTE, "Enter")
    server.wait_until(lambda: len(server.edited()) > before, WAIT_TIMEOUT)
    screen.wait_for_text_gone(NOTES_PROMPT, WAIT_TIMEOUT)
    wait_for_editors_to_close(server)
    note.unlink(missing_ok=True)
    return [edit[1:] for edit in server.edited()[before:]][:1]


@dataclass(frozen=True)
class Opened:
    edits: list[list[str]]
    path: str


class TestFindCreatesANoteTypedWithItsEnter:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> Opened:
        notes = use_notes(server, server.work / "notes")
        notes.mkdir()
        (notes / "alpha.md").write_text(f"{FIRST_LINE}\n", encoding="utf-8")
        note = notes / f"{TYPED_NOTE}.md"
        edits = [edit for _ in range(ATTEMPTS) for edit in create_typed_with_its_enter(server, screen, note)]
        return Opened(edits, str(note))

    def test_should_create_the_note_as_typed_when_notes_pick_runs_before_the_typed_name_is_matched(
        self, opened: Opened
    ) -> None:
        assert_that(opened.edits).is_equal_to([[opened.path]] * ATTEMPTS)


class TestFindCreatesANoteAsTyped:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> list[str]:
        notes = use_notes(server, server.work / "notes")
        notes.mkdir()
        (notes / "alpha.md").write_text(f"{FIRST_LINE}\n", encoding="utf-8")
        open_finder(screen)
        screen.send(TYPED_OVER_A_MATCH)
        screen.wait_for_text(ONE_MATCH, WAIT_TIMEOUT)
        screen.send("M-Enter")
        return [*first_edit(server)[1:], str(notes / f"{TYPED_OVER_A_MATCH}.md")]

    def test_should_create_the_note_as_typed_when_alt_enter_is_pressed_over_a_match(self, typed: list[str]) -> None:
        assert_that(typed[0]).is_equal_to(typed[-1])


def write_an_older_and_a_newer_note(notes: Path) -> None:
    notes.mkdir()
    for name, seconds in ((OLDEST_NOTE, OLDER_TIME), (NEWEST_NOTE, NEWER_TIME)):
        note = notes / f"{name}.md"
        note.write_text(f"# {name}\n", encoding="utf-8")
        os.utime(note, (seconds, seconds))


class TestFindListsTheNewestNoteFirst:
    @pytest.fixture(scope="class")
    @classmethod
    def newest_first(cls, server: TmuxServer, screen: Screen) -> bool:
        write_an_older_and_a_newer_note(use_notes(server, server.work / "notes"))
        open_finder(screen)
        listed = screen.wait_for_capture(
            lambda capture: OLDEST_NOTE in capture and NEWEST_NOTE in capture, WAIT_TIMEOUT
        )
        screen.send("Escape")
        return listed.find(NEWEST_NOTE) < listed.find(OLDEST_NOTE)

    def test_should_list_the_newest_note_first_when_notes_list_reads_the_modification_times(
        self, newest_first: bool
    ) -> None:
        assert_that(newest_first).is_true()


@dataclass(frozen=True)
class EnterBeforeFzf:
    edit: list[str]
    path: str
    capture: str


@pytest.mark.server_stubs(LATE_FZF)
class TestFindEnterBeforeFzfHasSetUpTheTerminal:
    @pytest.fixture(scope="class")
    @classmethod
    def early(cls, server: TmuxServer, screen: Screen) -> EnterBeforeFzf:
        notes = use_notes(server, server.work / "notes")
        write_an_older_and_a_newer_note(notes)
        press(screen, FIND_KEY)
        screen.wait_for_text(LATE_FZF_NOTICE, WAIT_TIMEOUT)
        screen.send("Enter")
        edit = first_edit(server)[1:]
        capture = screen.wait_for_text_gone(FINDER_TITLE, WAIT_TIMEOUT)
        return EnterBeforeFzf(edit, str(notes / f"{NEWEST_NOTE}.md"), capture)

    def test_should_open_the_top_note_when_enter_reaches_notes_choose_before_fzf_has_set_up_the_terminal(
        self, early: EnterBeforeFzf
    ) -> None:
        assert_that(early.edit).is_equal_to([early.path])

    def test_should_close_the_finder_when_enter_reaches_notes_choose_before_fzf_has_set_up_the_terminal(
        self, early: EnterBeforeFzf
    ) -> None:
        assert_that(early.capture).does_not_contain(FINDER_TITLE)


@dataclass(frozen=True)
class Projects:
    listed: str
    skipped: str


class TestFindAcrossProjects:
    @pytest.fixture(scope="class")
    @classmethod
    def projects(cls, server: TmuxServer, screen: Screen) -> Projects:
        use_notes(server, server.work / "notes").mkdir()
        roots = server.work / "projects"
        project = roots / "web"
        (project / ".git").mkdir(parents=True)
        (project / "README.md").write_text("# web readme\n", encoding="utf-8")
        skill = project / SKIPPED_FOLDER / "tidy" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("# tidy skill\n", encoding="utf-8")
        server.tmux("set-option", "-g", PROJECT_ROOTS, str(roots))
        server.tmux("set-option", "-g", PROJECT_SKIP, SKIPPED_FOLDER)
        open_finder(screen)
        screen.send("C-t")
        screen.wait_for_text(ALL_PROMPT, WAIT_TIMEOUT)
        screen.send("README")
        listed = screen.wait_for_text("web/README", WAIT_TIMEOUT)
        screen.send("C-u", "SKILL")
        skipped = screen.wait_for_capture(lambda capture: "SKILL" in capture and NO_MATCH in capture, WAIT_TIMEOUT)
        screen.send("Escape")
        return Projects(listed, skipped)

    def test_should_list_the_projects_notes_when_notes_toggle_adds_them(self, projects: Projects) -> None:
        assert_that(projects.listed).contains("web/README")

    def test_should_leave_out_a_folder_when_notes_list_reads_tamed_project_skip(self, projects: Projects) -> None:
        assert_that(projects.skipped).contains(NO_MATCH)


@dataclass(frozen=True)
class TypedStraightAfterTheKey:
    prompt: str
    pane: str


class TestFindTakesANameTypedStraightAfterTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedStraightAfterTheKey:
        use_notes(server, server.work / "notes")
        pane = screen.shown_pane
        press(screen, FIND_KEY)
        screen.send(TYPED_NAME)
        prompt = screen.wait_for_text(f"{NOTES_PROMPT} {TYPED_NAME}", WAIT_TIMEOUT)
        close_finder(screen)
        return TypedStraightAfterTheKey(prompt, pane_text(server, pane))

    def test_should_type_the_name_into_the_finder_when_it_follows_the_find_key_at_once(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.prompt).contains(f"{NOTES_PROMPT} {TYPED_NAME}")

    def test_should_keep_the_typed_name_out_of_the_pane_when_it_follows_the_find_key_at_once(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.pane).does_not_contain(TYPED_NAME)


@dataclass(frozen=True)
class Dropped:
    pane: str
    table: str


class TestFindDropsKeysSentWithTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def dropped(cls, server: TmuxServer, screen: Screen) -> Dropped:
        use_notes(server, server.work / "notes")
        pane = screen.shown_pane
        screen.send(PREFIX, FIND_KEY, HELD_TEXT, "Enter")
        screen.wait_for_text(NOTES_PROMPT, WAIT_TIMEOUT)
        close_finder(screen)
        table = key_table(server, screen)
        return Dropped(held_in(server, pane), table)

    def test_should_leave_the_pane_without_the_held_text_when_the_finder_closes(self, dropped: Dropped) -> None:
        assert_that(dropped.pane).does_not_contain(HELD_MARK)

    def test_should_put_the_client_back_in_the_root_table_when_the_finder_closes(self, dropped: Dropped) -> None:
        assert_that(dropped.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class DroppedOnAnOpen:
    typed: list[str]
    pane: str
    table: str


class TestFindDropsKeysSentWithTheKeyWhenItOpensANote:
    @pytest.fixture(scope="class")
    @classmethod
    def dropped(cls, server: TmuxServer, screen: Screen) -> DroppedOnAnOpen:
        use_notes(server, server.work / "notes")
        pane = screen.shown_pane
        server.hold_editor()
        screen.send(PREFIX, FIND_KEY, HELD_TEXT, "Enter")
        screen.wait_for_text(NOTES_PROMPT, WAIT_TIMEOUT)
        screen.send(TYPED_NOTE)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("Enter")
        editor_pane(server)
        table = key_table(server, screen)
        type_into_the_editor(server, screen, TYPED_IN_THE_NOTE)
        wait_for_editors_to_close(server)
        return DroppedOnAnOpen(server.typed(), held_in(server, pane), table)

    def test_should_hand_the_editor_only_what_is_typed_into_it_when_keys_sent_with_the_find_key_follow_the_open(
        self, dropped: DroppedOnAnOpen
    ) -> None:
        assert_that(dropped.typed).is_equal_to([TYPED_IN_THE_NOTE])

    def test_should_leave_the_pane_without_the_held_text_when_the_finder_opens_a_note(
        self, dropped: DroppedOnAnOpen
    ) -> None:
        assert_that(dropped.pane).does_not_contain(HELD_MARK)

    def test_should_put_the_client_back_in_the_root_table_when_the_finder_opens_a_note(
        self, dropped: DroppedOnAnOpen
    ) -> None:
        assert_that(dropped.table).is_equal_to(ROOT_TABLE)


class TestFindFromTheKeyAnEarlierReleaseBound:
    @pytest.fixture(scope="class")
    @classmethod
    def found(cls, server: TmuxServer, screen: Screen) -> Found:
        notes = use_notes(server, server.work / "notes")
        notes.mkdir()
        note = notes / "alpha.md"
        note.write_text(f"{FIRST_LINE}\n{NEEDLE}\n", encoding="utf-8")
        server.tmux("bind-key", EARLIER_KEY, "run-shell", "-b", EARLIER_BINDING)
        open_finder(screen, EARLIER_KEY)
        screen.send(NEEDLE)
        preview = screen.wait_for_capture(lambda capture: ONE_MATCH in capture and FIRST_LINE in capture, WAIT_TIMEOUT)
        screen.send("Enter")
        return Found(first_edit(server), str(note), preview)

    def test_should_open_the_chosen_note_at_its_line_when_notes_find_runs_from_the_key_an_earlier_release_bound(
        self, found: Found
    ) -> None:
        assert_that(found.edit[1:]).is_equal_to(["+2", found.path])


@pytest.mark.server_environment(VISUAL=MISSING_EDITOR)
@pytest.mark.server_settings(LONG_MESSAGES)
class TestFindWithoutTheEditor:
    @pytest.fixture(scope="class")
    @classmethod
    def uneditable(cls, server: TmuxServer, screen: Screen) -> Uneditable:
        notes = use_notes(server, server.work / "notes")
        open_finder(screen)
        screen.send(TYPED_NOTE)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("Enter")
        shown = screen.wait_for_text(NO_EDITOR, WAIT_TIMEOUT)
        return Uneditable(shown, sorted(notes.glob("*.md")), notes.exists())

    def test_should_say_that_the_editor_is_missing_when_notes_choose_cannot_find_it(
        self, uneditable: Uneditable
    ) -> None:
        assert_that(uneditable.shown).contains(NO_EDITOR)

    def test_should_make_no_note_when_notes_choose_cannot_find_the_editor(self, uneditable: Uneditable) -> None:
        assert_that(uneditable.notes).is_empty()

    def test_should_make_no_notes_folder_when_notes_choose_cannot_find_the_editor(self, uneditable: Uneditable) -> None:
        assert_that(uneditable.folder).is_false()


@pytest.mark.server_without("rg")
@pytest.mark.server_settings(LONG_MESSAGES)
class TestFindWithoutRipgrep:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> str:
        press(screen, FIND_KEY)
        return screen.wait_for_text("rg is not installed", WAIT_TIMEOUT)

    def test_should_say_that_rg_is_missing_when_the_find_key_is_pressed_without_it(self, shown: str) -> None:
        assert_that(shown).contains("rg is not installed")


@pytest.mark.server_without("fzf")
@pytest.mark.server_settings(LONG_MESSAGES)
class TestFindWithoutFzf:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> str:
        press(screen, FIND_KEY)
        return screen.wait_for_text(MISSING_FZF, WAIT_TIMEOUT)

    def test_should_say_that_fzf_is_missing_when_notes_choose_runs_without_it(self, shown: str) -> None:
        assert_that(shown).contains(MISSING_FZF)


@dataclass(frozen=True)
class Keys:
    daily: str
    find: str
    clip: str


@pytest.mark.server_settings(
    f"set -g @tamed_notes_daily_key {CHOSEN_DAILY_KEY}",
    f"set -g @tamed_notes_find_key {CHOSEN_FIND_KEY}",
    "set -g @tamed_notes_clip_key ''",
)
class TestNotesKeysChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def keys(cls, server: TmuxServer) -> Keys:
        return Keys(
            server.binding(CHOSEN_DAILY_KEY),
            server.binding(CHOSEN_FIND_KEY),
            server.run("list-keys", "-T", "copy-mode-vi", CLIP_KEY, check=False).stdout,
        )

    def test_should_bind_the_chosen_key_when_notes_load_reads_tamed_notes_daily_key(self, keys: Keys) -> None:
        assert_that(keys.daily).contains("tamed-notes daily ")

    def test_should_bind_the_chosen_key_when_tamed_notes_find_key_is_set(self, keys: Keys) -> None:
        assert_that(keys.find).contains("tamed-notes choose ")

    def test_should_bind_no_clip_key_when_tamed_notes_clip_key_is_empty(self, keys: Keys) -> None:
        assert_that(keys.clip).is_empty()
