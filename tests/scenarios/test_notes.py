import os
import re
import shlex
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

PREFIX = "C-b"
DAILY_KEY = "N"
FIND_KEY = "J"
CLIP_KEY = "C"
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
ONE_MATCH = " 1/"
NO_MATCH = " 0/"
NOTHING_LISTED = " 0/0"
BOTH_LISTED = " 2/2"
ATTEMPTS = 3
DAILY_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")
OWNER_ONLY = 0o700
MARKED = "true"
CLIPPED = "clip-me"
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
STYLED_NOTES = "#[x]notes"
SLOW_RIPGREP = Path(__file__).resolve().parents[1] / "support" / "slow"
GIT = shutil.which("git") or "git"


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


def open_finder(screen: Screen) -> None:
    press(screen, FIND_KEY)
    screen.wait_for_text(NOTES_PROMPT, WAIT_TIMEOUT)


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
class Unrecorded:
    history: bool
    edit: list[str]
    created: list[str]


@dataclass(frozen=True)
class StyledFolder:
    notes: str
    edited_in: str


class TestDailyNoteInAFolderNamedWithStyleMarkup:
    @pytest.fixture(scope="class")
    @classmethod
    def styled(cls, server: TmuxServer, screen: Screen) -> StyledFolder:
        notes = use_notes(server, server.work / STYLED_NOTES)
        press(screen, DAILY_KEY)
        edited_in = edited_folder(server)
        return StyledFolder(str(notes.resolve()), edited_in)

    def test_should_open_the_editor_in_the_notes_folder_when_tamed_notes_dir_holds_style_markup(
        self, styled: StyledFolder
    ) -> None:
        assert_that(styled.edited_in).is_equal_to(styled.notes)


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
        status = server.run("run-shell", command, check=False).returncode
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

    def test_should_head_the_note_with_its_name_when_notes_find_creates_it(self, created: Created) -> None:
        assert_that(created.text).is_equal_to(f"# {TYPED_NOTE}\n")

    def test_should_commit_the_note_when_notes_find_has_created_it(self, created: Created) -> None:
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


class TestFindListsTheNewestNoteFirst:
    @pytest.fixture(scope="class")
    @classmethod
    def newest_first(cls, server: TmuxServer, screen: Screen) -> bool:
        notes = use_notes(server, server.work / "notes")
        notes.mkdir()
        for name, seconds in ((OLDEST_NOTE, OLDER_TIME), (NEWEST_NOTE, NEWER_TIME)):
            note = notes / f"{name}.md"
            note.write_text(f"# {name}\n", encoding="utf-8")
            os.utime(note, (seconds, seconds))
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

    def test_should_say_that_the_editor_is_missing_when_notes_find_cannot_find_it(self, uneditable: Uneditable) -> None:
        assert_that(uneditable.shown).contains(NO_EDITOR)

    def test_should_make_no_note_when_notes_find_cannot_find_the_editor(self, uneditable: Uneditable) -> None:
        assert_that(uneditable.notes).is_empty()

    def test_should_make_no_notes_folder_when_notes_find_cannot_find_the_editor(self, uneditable: Uneditable) -> None:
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
        assert_that(keys.find).contains("tamed-notes find ")

    def test_should_bind_no_clip_key_when_tamed_notes_clip_key_is_empty(self, keys: Keys) -> None:
        assert_that(keys.clip).is_empty()
