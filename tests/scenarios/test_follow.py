import io
import re
import shlex
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

PREFIX = "C-b"
DAILY_KEY = "N"
COPY_MODE_KEY = "["
IN_MODE = "#{pane_in_mode}"
FOLLOW_KEY = "O"
FLOATING = "1"
CHOSEN_FOLLOW_KEY = "Z"
CLICK_KEY = "MouseUp1Pane"
WAIT_TIMEOUT = 10.0
VI_KEYS = "set -g mode-keys vi"
LONG_MESSAGES = "set -g display-time 10000"
NOTES_DIR = "@tamed_notes_dir"
RELATIVE_NOTES = "Vault"
PROJECT = "project"
LINK_OPTION = "#{@tamed_follow_link}"
IN_MODE = "#{pane_in_mode}"
URL = "https://example.com/page"
LINK = "https://example.org/linked"
STOPPED_CLOCK = 1_000_000_000
FILE_LINE = "3"
WIKILINK_NOTE = "Plans"
QUESTION_NOTE = "What next?"
QUESTION_DECOY = "What nextX"
OTHER_CASE_NOTE = "Projects/Project Plan.md"
OTHER_CASE_LINK = "project plan"
SEVERAL_NOTES = ("Plan.md", "Deep/plan.md", "Early/Idea.md", "Late/Idea.md", "Docs/README.md")
LINE_BREAK_NOTE_FOLDER = "Old\nDeep"
DIAGRAM = "diagram.png"
ATTACHED_DIAGRAM = f"Attachments/{DIAGRAM}"
NOTHING = "Nothing to follow under the cursor"
NO_NOTE = "No note to open"
OUTSIDE = "../outside"
NOT_A_NOTE = f"Not a note name: {OUTSIDE}"
NO_OPENER = "xdg-open is not installed"
NO_EDITOR = "vi is not installed"
PICTURE = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
PACKAGE = b"xar!\x00\x1c\x00\x01" + bytes(range(256))
PACKAGE_NAME = "setup.pkg"
WITHHELD_PACKAGE = f"Not opening the hyperlinked file ~/Downloads/{PACKAGE_NAME}"
needs_file = pytest.mark.skipif(shutil.which("file") is None, reason="a hyperlink to media opens once file says so")
LOOSE_NOTE = "Loose.md"
STYLED_FOLDER = "#[x]src"
NOTHING_AT = "Nothing to follow at"
STYLED_NAME = "missing-st#[fg=red]yle.txt"
TWO_HASHES_NAME = "missing-a##b.txt"
UNCLOSED_STYLE_NAME = "gone#[fg=red"
NOT_UTF_8_LINK = "file:///nowhere/caf%E9.txt"
NOT_UTF_8_SHOWN = "/nowhere/caf"
TWO_HASHES_FILE = "a##b.txt"
LINKED_FOLDER = "linked"
GIT = shutil.which("git") or "git"
MOUSE = "set -g mouse on"
REMAIN = "set -g remain-on-exit on"
HYPERLINK = "see \\033]8;;%s\\033\\\\%s\\033]8;;\\033\\\\ here\\n"
LINKED = "linked"
CLICKED = "clicked"
BACKSLASHED_FILE = "back\\slash.txt"
BACKSLASHED_LINK = "https://example.com/back\\slash"
TWO_BACKSLASHES_FILE = "two\\\\slashes.txt"
ZERO_FILE = "0001-change.patch"
TILDE_FILE = "~root/notes.txt"
LINE_BREAK_FOLDER = "new\nline"
UNIT = "\x1f"
SLOW_FOLLOW = Path(__file__).resolve().parents[1] / "support" / "slow_follow"
SECOND_HELPER_WAIT = 3.0
TRACKED_FILE = "tracked.txt"
AFTER_A_TAB = f"\tmodified:   {TRACKED_FILE}"
SKIN_TONED_THUMB = "\U0001f44d\U0001f3fd"
AFTER_AN_EMOJI = f"{SKIN_TONED_THUMB} {URL} tail"
WRAPPED_LINK = "https://example.com/" + "/".join(f"part{number:02d}" for number in range(10))
WRAPPED_LINE = f"{'w' * 180} {WRAPPED_LINK} end"
LAST_PART = "part09"
TOO_LONG_LINE = (
    "printf 'https://example.com/%s%s%s\\n' \"$(printf '%06000d' 0 | tr 0 a)\" middle "
    "\"$(printf '%06000d' 0 | tr 0 b)\"; sleep 600"
)
TOO_LONG = "Too long to follow from the cursor: select it and press O"
ODD_TEMPORARY = "t m'p #1; $(touch pwned)"
ARTICLE = "https://en.wikipedia.org/wiki/Tmux_(software)"
UNPAIRED = "https://example.com/search?q=$(canaryhit"
TWO_LINKS = f"see [the page]({UNPAIRED}) and [the article]({ARTICLE}) now"
TITLED = "https://example.com/docs/page"
TITLED_LINE = f'read [the page]({TITLED} "Its title") now'
ESCAPED_NAME = "My Folder/My File.txt"
ESCAPED = "My%20Folder/My%20File.txt"
ESCAPED_LINE = f"read [the file]({ESCAPED}:{FILE_LINE}) now"
PERCENT_NAME = "100%.txt"
DOUBLY_ESCAPED_NAME = "100%20.txt"
ESCAPED_ADDRESS = "https://example.com/a%20b"
ESCAPED_FOREIGN = "FTP://HOST/a%20b"
NOT_FOLLOWING_FOREIGN = f"Not following FTP links: {ESCAPED_FOREIGN}"
SHELL_TEST = "if [[ -f docs/todo.md ]]; then"
SED_CLASS = "s/[[:space:]]*$//"
SED_LINE = f"sed {SED_CLASS} notes.txt"
SELECTED_CLASSES = 'grep "[[:alpha:][:digit:]]" list'
BRACKETED_ADDRESS = "https://example.com/a?b=[[c]]&d=1"
BRACKETED_ROUND = "https://example.com/a?b=[[c]]"
BRACKETED_MAIL = "mailto:someone@example.com?subject=[[c]]"
BRACKETED_CAPITALS = "WWW.EXAMPLE.COM/?q=[[c]]"
BRACKETED_AFTER_A_KEY = "DOCS_URL=https://example.com/?q=[[c]]"
BRACKETED_SEARCH = "https://example.com/search?q=[[1,2]]"
MARKDOWN_SHAPED = "[the site](https://example.com)"
SPACED_NOTE = "Projects/Plan.md"
SPACED_MISSING = "see [[ Gone ]] here"
BRACKETED_NAME = "[id].tsx"
BRACKETED_FOLDER_FILE = "[id]/page.tsx"
ROUND_BRACKETED_FOLDER = "(group)"
ROUND_BRACKETED_FOLDER_FILE = f"{ROUND_BRACKETED_FOLDER}/layout.tsx"
SLUG_NAME = "[slug].tsx"
GUIDE = "docs/guide.md"
ADDRESS_FOLDER = "www.example.com"
COLON_NAME = "notes:42"
COLON_STEM = "notes"
DIGITS_NAME = "12"
HASH_LINE_NAME = "42"
MISSING_AT_A_LINE = "nothing/here.txt:12"
SEMICOLON_NAME = "semi;"
DOTS_LINE = "wait ... then"
ROOT_QUESTION = "rev-parse --show-toplevel"
LISTED = "docs/todo.md"
GREP_HIT = f"{LISTED}:2:two"
COLONS_NAME = "x:1:y"
LINE_RANGE = f"{LISTED}:2-3"
BOTH_SIDES = "docs/both.md"
TOP_ONLY = "docs/top.md"
DOCS_WORD = f"DOCS_URL={URL}"
DOCS_LINE = f"export {DOCS_WORD}"
FOREIGN_AFTER_A_KEY = "DOCS_URL=ftp://host/x"
NOT_FOLLOWING_FTP = "Not following ftp links: ftp://host/x"
ARTICLE_AFTER_A_KEY = f"url={ARTICLE}"
READ_WORD = f"Read({LISTED})"
READ_LINE = f"\u23fa {READ_WORD}"
JSON_LINE = '{"file":"' + LISTED + '","url":"' + URL + '"}'
CAPITAL_LINK = "HTTPS://EXAMPLE.COM/PAGE"
MIXED_CASE_WWW = "Www.Example.com/x"
CAPITAL_MAIL = "MAILTO:someone@example.com"
MIXED_CASE_LINK = "Http://Example.com/x"
COMMENTED_SOURCE = "src/a.cpp"
SSH_LINK = "ssh://git@example.com/r.git"
SYMBOLS_SCHEME_LINK = "git+https://example.com/r.git"
NO_SCHEME = "x_y://z"
NOT_IN_A_MODE = "not in a mode"


def run_in_pane(server: TmuxServer, pane: str, folder: Path, command: str, shown: str) -> None:
    server.tmux("respawn-pane", "-k", "-t", pane, "-c", str(folder), command)
    server.wait_until(lambda: shown in server.tmux("capture-pane", "-p", "-t", pane), WAIT_TIMEOUT)


def show_line(server: TmuxServer, pane: str, folder: Path, line: str, shown: str = "") -> None:
    run_in_pane(server, pane, folder, f"printf '%s\\n' '{line}'; sleep 600", shown or line)
    server.tmux("copy-mode", "-t", pane)


def printed_hyperlink(target: str, text: str) -> str:
    return shlex.join(["printf", HYPERLINK, target, text])


def show_hyperlink(server: TmuxServer, pane: str, folder: Path, target: str, text: str = LINKED) -> None:
    run_in_pane(server, pane, folder, f"{printed_hyperlink(target, text)}; sleep 600", f"see {text} here")


def put_cursor_on(server: TmuxServer, pane: str, text: str) -> None:
    server.tmux("send-keys", "-t", pane, "-X", "search-backward-text", text)


def first_edit(server: TmuxServer) -> list[str]:
    server.wait_until(lambda: server.edited() != [], WAIT_TIMEOUT)
    edits = server.edited()
    return edits[0] if edits else []


def first_opened(server: TmuxServer) -> str:
    server.wait_until(lambda: server.opened() != [], WAIT_TIMEOUT)
    opened = server.opened()
    return opened[0] if opened else ""


def edit_record(server: TmuxServer) -> str:
    def recorded() -> str:
        return server.edited_file.read_text(encoding="utf-8") if server.edited_file.exists() else ""

    server.wait_until(lambda: recorded().endswith("\n"), WAIT_TIMEOUT)
    return recorded()


def resolved(path: str) -> str:
    return str(Path(path).resolve())


def git_run(folder: Path, *arguments: str) -> None:
    subprocess.run([GIT, "-C", str(folder), *arguments], check=True, capture_output=True)


def git_subjects(folder: Path) -> list[str]:
    finished = subprocess.run(
        [GIT, "-C", str(folder), "log", "--format=%s"], check=False, capture_output=True, encoding="utf-8"
    )
    return finished.stdout.splitlines()


def window_paths(server: TmuxServer) -> list[str]:
    listed = server.tmux("list-windows", "-F", "#{pane_current_path}")
    return [resolved(path) for path in listed.splitlines()]


def follow_selection(server: TmuxServer, screen: Screen, text: str) -> int:
    selected = server.work / "selected.txt"
    selected.write_text(text, encoding="utf-8")
    selection = shlex.join([str(plugin.tool_path("follow")), "selection", screen.client, screen.shown_pane])
    command = f"{selection} < {shlex.quote(str(selected))}"
    return server.run("run-shell", command, check=False).returncode


@dataclass(frozen=True)
class Edited:
    edit: list[str]
    file: str


def click_a_link_to_a_file(server: TmuxServer, screen: Screen, name: str) -> Edited:
    folder = server.work / "project"
    file = folder / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("text\n", encoding="utf-8")
    show_hyperlink(server, screen.shown_pane, folder, name)
    screen.click(LINKED)
    return Edited([resolved(path) for path in first_edit(server)[1:]], resolved(str(file)))


def downloaded(server: TmuxServer, name: str, data: bytes) -> Path:
    file = server.home / "Downloads" / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return file


def behind_a_picture() -> bytes:
    held = io.BytesIO(PICTURE)
    with zipfile.ZipFile(held, "a") as archive:
        archive.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
    return held.getvalue()


def follow_link(server: TmuxServer, screen: Screen, target: Path | str) -> None:
    link = shlex.join([str(plugin.tool_path("follow")), "link", screen.client, screen.shown_pane, str(target)])
    server.run("run-shell", link, check=False)


def opened_by_link(server: TmuxServer, screen: Screen, target: Path | str) -> list[str]:
    already = len(server.opened())
    follow_link(server, screen, target)
    return server.opened()[already:]


def opened_by_selection(server: TmuxServer, screen: Screen, target: Path) -> list[str]:
    already = len(server.opened())
    follow_selection(server, screen, str(target))
    return server.opened()[already:]


def floating_panes(server: TmuxServer) -> list[str]:
    return server.tmux("list-panes", "-a", "-f", "#{pane_floating_flag}", "-F", "#{pane_id}").split()


def follow_and_close(server: TmuxServer, screen: Screen, text: str) -> int:
    status = follow_selection(server, screen, text)
    server.wait_until(lambda: floating_panes(server) == [], WAIT_TIMEOUT)
    return status


def edited_by_following(server: TmuxServer, screen: Screen, text: str) -> list[str]:
    already = len(server.edited())
    follow_and_close(server, screen, text)
    edits = server.edited()[already:]
    return edits[0][1:] if edits else []


def opened_by_following(server: TmuxServer, screen: Screen, text: str) -> list[str]:
    already = len(server.opened())
    follow_and_close(server, screen, text)
    return server.opened()[already:]


def written(folder: Path, name: str, data: bytes = b"text\n") -> Path:
    file = folder / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return file


def files_below(folder: Path) -> list[str]:
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file())


def editor_pane(server: TmuxServer) -> str:
    server.wait_until(lambda: server.editor_panes() != [], WAIT_TIMEOUT)
    panes = server.editor_panes()
    return panes[0] if panes else ""


def pane_value(server: TmuxServer, pane: str, fmt: str) -> str:
    if not pane:
        return ""
    return server.run("display-message", "-p", "-t", pane, fmt, check=False).stdout.removesuffix("\n")


def follow_the_link_under_the_cursor(server: TmuxServer, screen: Screen) -> None:
    pane = screen.shown_pane
    show_line(server, pane, server.work, f"visit {URL} then")
    put_cursor_on(server, pane, URL)
    screen.send(FOLLOW_KEY)


@dataclass(frozen=True)
class FollowedPath:
    edit: list[str]
    file: str
    buffers: str
    in_mode: str


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAPathUnderTheCursor:
    @pytest.fixture(scope="class")
    @classmethod
    def followed(cls, server: TmuxServer, screen: Screen) -> FollowedPath:
        folder = server.work / "project"
        target = folder / "docs" / "todo.md"
        target.parent.mkdir(parents=True)
        target.write_text("one\ntwo\nthree\n", encoding="utf-8")
        pane = screen.shown_pane
        show_line(server, pane, folder, f"open (docs/todo.md:{FILE_LINE}), then")
        put_cursor_on(server, pane, "todo.md")
        screen.send(FOLLOW_KEY)
        edit = first_edit(server)
        return FollowedPath(edit, str(target), server.tmux("list-buffers"), server.display(IN_MODE, pane))

    def test_should_open_the_file_at_its_line_when_follow_cursor_finds_a_path(self, followed: FollowedPath) -> None:
        assert_that([followed.edit[1], resolved(followed.edit[2])]).is_equal_to(
            [f"+{FILE_LINE}", resolved(followed.file)]
        )

    def test_should_start_the_editor_beside_the_file_when_follow_cursor_opens_it(self, followed: FollowedPath) -> None:
        assert_that(resolved(followed.edit[0])).is_equal_to(resolved(str(Path(followed.file).parent)))

    def test_should_make_no_paste_buffer_when_follow_cursor_has_read_the_line(self, followed: FollowedPath) -> None:
        assert_that(followed.buffers).is_empty()

    def test_should_leave_copy_mode_when_follow_cursor_has_read_the_line(self, followed: FollowedPath) -> None:
        assert_that(followed.in_mode).is_equal_to("0")


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAPathAfterATab:
    @pytest.fixture(scope="class")
    @classmethod
    def edited(cls, server: TmuxServer, screen: Screen) -> Edited:
        file = server.work / TRACKED_FILE
        file.write_text("text\n", encoding="utf-8")
        pane = screen.shown_pane
        show_line(server, pane, server.work, AFTER_A_TAB, TRACKED_FILE)
        put_cursor_on(server, pane, TRACKED_FILE)
        server.tmux("send-keys", "-t", pane, "-X", "-N", str(len(TRACKED_FILE) - 1), "cursor-right")
        screen.send(FOLLOW_KEY)
        return Edited([resolved(path) for path in first_edit(server)[1:]], resolved(str(file)))

    def test_should_open_the_file_when_follow_cursor_is_on_the_last_character_of_a_path_after_a_tab(
        self, edited: Edited
    ) -> None:
        assert_that(edited.edit).is_equal_to([edited.file])


@pytest.mark.server_settings(VI_KEYS)
class TestFollowALinkAfterAnEmojiOfSeveralCodePoints:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> str:
        pane = screen.shown_pane
        show_line(server, pane, server.work, AFTER_AN_EMOJI, f"{URL} tail")
        put_cursor_on(server, pane, URL)
        screen.send(FOLLOW_KEY)
        return first_opened(server)

    def test_should_open_the_link_when_follow_cursor_is_on_its_first_character_after_an_emoji_of_two_code_points(
        self, opened: str
    ) -> None:
        assert_that(opened).is_equal_to(URL)


@dataclass(frozen=True)
class Wrapped:
    from_first_row: str
    from_second_row: str


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAWrappedLink:
    @pytest.fixture(scope="class")
    @classmethod
    def wrapped(cls, server: TmuxServer, screen: Screen) -> Wrapped:
        pane = screen.shown_pane
        show_line(server, pane, server.work, WRAPPED_LINE, f"{LAST_PART} end")
        put_cursor_on(server, pane, LAST_PART)
        screen.send(FOLLOW_KEY)
        from_second_row = first_opened(server)
        server.opened_file.unlink(missing_ok=True)
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, "https")
        screen.send(FOLLOW_KEY)
        return Wrapped(first_opened(server), from_second_row)

    def test_should_open_the_whole_link_when_follow_cursor_is_on_the_first_row_of_a_link_that_wraps(
        self, wrapped: Wrapped
    ) -> None:
        assert_that(wrapped.from_first_row).is_equal_to(WRAPPED_LINK)

    def test_should_open_the_whole_link_when_follow_cursor_is_on_the_second_row_of_a_link_that_wraps(
        self, wrapped: Wrapped
    ) -> None:
        assert_that(wrapped.from_second_row).is_equal_to(WRAPPED_LINK)


@dataclass(frozen=True)
class TooLong:
    shown: str
    opened: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowALinkTooLongToFollowFromTheCursor:
    @pytest.fixture(scope="class")
    @classmethod
    def too_long(cls, server: TmuxServer, screen: Screen) -> TooLong:
        pane = screen.shown_pane
        run_in_pane(server, pane, server.work, TOO_LONG_LINE, "bbbb")
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, "middle")
        screen.send(FOLLOW_KEY)
        return TooLong(screen.wait_for_text(TOO_LONG, WAIT_TIMEOUT), server.opened())

    def test_should_say_to_select_it_when_follow_cursor_is_on_a_link_longer_than_it_reads(
        self, too_long: TooLong
    ) -> None:
        assert_that(too_long.shown).contains(TOO_LONG)

    def test_should_open_nothing_when_follow_cursor_is_on_a_link_longer_than_it_reads(self, too_long: TooLong) -> None:
        assert_that(too_long.opened).is_empty()


@dataclass(frozen=True)
class Scratch:
    opened: str
    left: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowTheCursorWithATemporaryFolderNamedWithQuotesAndAHash:
    @pytest.fixture(scope="class")
    @classmethod
    def scratch(cls, server: TmuxServer, screen: Screen) -> Scratch:
        temporary = server.work / ODD_TEMPORARY
        temporary.mkdir()
        server.tmux("set-environment", "-g", "TMPDIR", str(temporary))
        follow_the_link_under_the_cursor(server, screen)
        opened = first_opened(server)
        return Scratch(opened, sorted(path.name for path in temporary.iterdir()))

    def test_should_open_the_link_when_follow_cursor_reads_through_a_temporary_folder_named_with_quotes_and_a_hash(
        self, scratch: Scratch
    ) -> None:
        assert_that(scratch.opened).is_equal_to(URL)

    def test_should_leave_nothing_in_the_temporary_folder_when_follow_cursor_has_read_the_line(
        self, scratch: Scratch
    ) -> None:
        assert_that(scratch.left).is_empty()


@pytest.mark.server_settings(VI_KEYS)
class TestFollowASelectedLink:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> str:
        pane = screen.shown_pane
        show_line(server, pane, server.work, f"visit {URL}, then")
        put_cursor_on(server, pane, URL)
        server.tmux("send-keys", "-t", pane, "-X", "begin-selection")
        server.tmux("send-keys", "-t", pane, "-X", "-N", str(len(URL)), "cursor-right")
        screen.send(FOLLOW_KEY)
        return first_opened(server)

    def test_should_open_the_link_without_its_punctuation_when_follow_selection_reads_it(self, opened: str) -> None:
        assert_that(opened).is_equal_to(URL)


@pytest.mark.server_without("xdg-open")
@pytest.mark.server_settings(VI_KEYS)
class TestFollowALinkWithOpen:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> str:
        follow_the_link_under_the_cursor(server, screen)
        return first_opened(server)

    def test_should_open_the_link_with_open_when_follow_cursor_finds_no_xdg_open(self, opened: str) -> None:
        assert_that(opened).is_equal_to(URL)


@pytest.mark.server_without("xdg-open", "open")
@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowALinkWithoutAnOpener:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        follow_the_link_under_the_cursor(server, screen)
        return screen.wait_for_text(NO_OPENER, WAIT_TIMEOUT)

    def test_should_say_that_xdg_open_is_missing_when_follow_cursor_finds_no_opener(self, shown: str) -> None:
        assert_that(shown).contains(NO_OPENER)


def follow_from_the_cursor(
    server: TmuxServer, screen: Screen, line: str, shown: str, folder: Path | None = None
) -> None:
    pane = screen.shown_pane
    show_line(server, pane, folder or server.work, line)
    put_cursor_on(server, pane, shown)
    screen.send(FOLLOW_KEY)


def opened_from_the_cursor(server: TmuxServer, screen: Screen, line: str, shown: str) -> list[str]:
    already = len(server.opened())
    follow_from_the_cursor(server, screen, line, shown)
    server.wait_until(lambda: len(server.opened()) > already, WAIT_TIMEOUT)
    return server.opened()[already:]


def said_from_the_cursor(
    server: TmuxServer, screen: Screen, line: str, shown: str, message: str, folder: Path | None = None
) -> str:
    follow_from_the_cursor(server, screen, line, shown, folder)
    return screen.wait_for_text(message, WAIT_TIMEOUT)


def resolved_arguments(arguments: list[str]) -> list[str]:
    return [part if part.startswith("+") else resolved(part) for part in arguments]


def edited_since(server: TmuxServer, already: int) -> list[str]:
    server.wait_until(lambda: len(server.edited()) > already, WAIT_TIMEOUT)
    server.wait_until(lambda: floating_panes(server) == [], WAIT_TIMEOUT)
    edits = server.edited()[already:]
    return resolved_arguments(edits[0][1:]) if edits else []


def edited_from_the_cursor(
    server: TmuxServer, screen: Screen, line: str, shown: str, folder: Path | None = None
) -> list[str]:
    already = len(server.edited())
    follow_from_the_cursor(server, screen, line, shown, folder)
    return edited_since(server, already)


def follow_a_hyperlink_from_the_cursor(server: TmuxServer, screen: Screen, target: str) -> None:
    pane = screen.shown_pane
    show_hyperlink(server, pane, server.work, target)
    server.tmux("copy-mode", "-t", pane)
    put_cursor_on(server, pane, LINKED)
    screen.send(FOLLOW_KEY)


def edited_from_a_hyperlink(server: TmuxServer, screen: Screen, target: str) -> list[str]:
    already = len(server.edited())
    follow_a_hyperlink_from_the_cursor(server, screen, target)
    return edited_since(server, already)


def opened_from_a_hyperlink(server: TmuxServer, screen: Screen, target: str) -> list[str]:
    already = len(server.opened())
    follow_a_hyperlink_from_the_cursor(server, screen, target)
    server.wait_until(lambda: len(server.opened()) > already, WAIT_TIMEOUT)
    return server.opened()[already:]


def edited_by_link(server: TmuxServer, screen: Screen, target: str) -> list[str]:
    already = len(server.edited())
    follow_link(server, screen, target)
    return edited_since(server, already)


def edited_by_selecting(server: TmuxServer, screen: Screen, text: str) -> list[str]:
    return resolved_arguments(edited_by_following(server, screen, text))


@dataclass(frozen=True)
class Bracketed:
    selected: list[str]
    on_the_last_bracket: list[str]
    unpaired: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAMarkdownLinkWithBracketsInItsTarget:
    @pytest.fixture(scope="class")
    @classmethod
    def bracketed(cls, server: TmuxServer, screen: Screen) -> Bracketed:
        return Bracketed(
            selected=opened_by_following(server, screen, f"[the article]({ARTICLE})"),
            on_the_last_bracket=opened_from_the_cursor(server, screen, TWO_LINKS, ") now"),
            unpaired=opened_from_the_cursor(server, screen, TWO_LINKS, "page]"),
        )

    def test_should_open_the_whole_address_when_follow_selection_is_on_a_markdown_link_whose_target_holds_brackets(
        self, bracketed: Bracketed
    ) -> None:
        assert_that(bracketed.selected).is_equal_to([ARTICLE])

    def test_should_open_the_whole_address_when_follow_cursor_is_on_the_last_bracket_of_a_link_whose_target_holds_some(
        self, bracketed: Bracketed
    ) -> None:
        assert_that(bracketed.on_the_last_bracket).is_equal_to([ARTICLE])

    def test_should_end_the_target_at_its_first_bracket_when_follow_cursor_is_on_a_link_whose_brackets_do_not_pair_up(
        self, bracketed: Bracketed
    ) -> None:
        assert_that(bracketed.unpaired).is_equal_to([UNPAIRED])


@dataclass(frozen=True)
class Titled:
    double_quoted: list[str]
    single_quoted: list[str]
    on_the_title: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAMarkdownLinkWithATitle:
    @pytest.fixture(scope="class")
    @classmethod
    def titled(cls, server: TmuxServer, screen: Screen) -> Titled:
        return Titled(
            double_quoted=opened_by_following(server, screen, f'see [the page]({TITLED} "Its title") now'),
            single_quoted=opened_by_following(server, screen, f"see [the page]({TITLED} 'Its title') now"),
            on_the_title=opened_from_the_cursor(server, screen, TITLED_LINE, "title"),
        )

    def test_should_leave_out_a_title_in_double_quotes_when_follow_selection_is_on_a_markdown_link_with_one(
        self, titled: Titled
    ) -> None:
        assert_that(titled.double_quoted).is_equal_to([TITLED])

    def test_should_leave_out_a_title_in_single_quotes_when_follow_selection_is_on_a_markdown_link_with_one(
        self, titled: Titled
    ) -> None:
        assert_that(titled.single_quoted).is_equal_to([TITLED])

    def test_should_leave_out_the_title_when_follow_cursor_is_on_the_title_of_a_markdown_link(
        self, titled: Titled
    ) -> None:
        assert_that(titled.on_the_title).is_equal_to([TITLED])


@dataclass(frozen=True)
class Escaped:
    file: str
    percent: str
    doubly: str
    spaces: list[str]
    percent_sign: list[str]
    lone_percent: list[str]
    from_the_cursor: list[str]
    address: list[str]
    file_link: list[str]
    foreign: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAMarkdownLinkWithPercentEscapes:
    @pytest.fixture(scope="class")
    @classmethod
    def escaped(cls, server: TmuxServer, screen: Screen) -> Escaped:
        work = server.work
        file = written(work, ESCAPED_NAME)
        percent = written(work, PERCENT_NAME)
        doubly = written(work, DOUBLY_ESCAPED_NAME)
        spaces = edited_by_following(server, screen, f"see [the file]({work}/{ESCAPED}) here")
        percent_sign = edited_by_following(server, screen, f"see [the file]({work}/100%25.txt) here")
        lone_percent = edited_by_following(server, screen, f"see [the file]({work}/{PERCENT_NAME}) here")
        from_the_cursor = edited_from_the_cursor(server, screen, ESCAPED_LINE, "Folder")
        address = opened_by_following(server, screen, f"see [the page]({ESCAPED_ADDRESS}) here")
        file_link = edited_by_following(server, screen, f"see [the file](file://{work}/100%2520.txt) here")
        follow_selection(server, screen, f"see [the page]({ESCAPED_FOREIGN}) here")
        return Escaped(
            file=str(file),
            percent=str(percent),
            doubly=str(doubly),
            spaces=spaces,
            percent_sign=percent_sign,
            lone_percent=lone_percent,
            from_the_cursor=from_the_cursor,
            address=address,
            file_link=file_link,
            foreign=screen.wait_for_text(NOT_FOLLOWING_FOREIGN, WAIT_TIMEOUT),
        )

    def test_should_open_the_file_named_with_spaces_when_follow_selection_is_on_a_markdown_link_escaping_them(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.spaces).is_equal_to([escaped.file])

    def test_should_open_the_file_named_with_a_percent_sign_when_follow_selection_is_on_a_link_escaping_it(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.percent_sign).is_equal_to([escaped.percent])

    def test_should_keep_a_percent_sign_when_follow_selection_is_on_a_markdown_link_where_it_starts_no_escape(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.lone_percent).is_equal_to([escaped.percent])

    def test_should_open_the_file_at_its_line_when_follow_cursor_is_on_a_markdown_link_escaping_its_spaces(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.from_the_cursor).is_equal_to([f"+{FILE_LINE}", resolved(escaped.file)])

    def test_should_keep_the_escapes_of_a_web_address_when_follow_selection_is_on_a_markdown_link_to_it(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.address).is_equal_to([ESCAPED_ADDRESS])

    def test_should_decode_a_file_link_once_when_follow_selection_is_on_a_markdown_link_to_it(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.file_link).is_equal_to([escaped.doubly])

    def test_should_name_another_kind_of_link_as_written_when_follow_selection_is_on_a_markdown_link_to_it(
        self, escaped: Escaped
    ) -> None:
        assert_that(escaped.foreign).contains(NOT_FOLLOWING_FOREIGN)


@dataclass(frozen=True)
class Wikilink:
    edit: list[str]
    note: str
    commits: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAWikilink:
    @pytest.fixture(scope="class")
    @classmethod
    def wikilink(cls, server: TmuxServer, screen: Screen) -> Wikilink:
        notes = server.work / "notes"
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        pane = screen.shown_pane
        show_line(server, pane, server.work, f"see [[{WIKILINK_NOTE}|the plans]] today")
        put_cursor_on(server, pane, WIKILINK_NOTE)
        screen.send(FOLLOW_KEY)
        edit = first_edit(server)
        server.wait_until(lambda: (notes / ".git").exists() and git_subjects(notes) != [], WAIT_TIMEOUT)
        return Wikilink(edit, str(notes / f"{WIKILINK_NOTE}.md"), git_subjects(notes))

    def test_should_open_the_note_it_names_when_follow_cursor_is_on_a_wikilink(self, wikilink: Wikilink) -> None:
        assert_that(wikilink.edit[1:]).is_equal_to([wikilink.note])

    def test_should_commit_the_new_note_when_follow_cursor_has_opened_a_wikilink(self, wikilink: Wikilink) -> None:
        assert_that(wikilink.commits).is_equal_to([f"Add {WIKILINK_NOTE}.md"])


@dataclass(frozen=True)
class RelativeWikilink:
    edit: list[str]
    note: str
    in_the_project: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAWikilinkInARelativeNotesFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def relative_wikilink(cls, server: TmuxServer, screen: Screen) -> RelativeWikilink:
        server.tmux("set-option", "-g", NOTES_DIR, RELATIVE_NOTES)
        project = server.work / PROJECT
        project.mkdir()
        server.tmux("new-session", "-d", "-s", PROJECT, "-c", str(project))
        screen.show(PROJECT)
        pane = screen.shown_pane
        show_line(server, pane, project, f"see [[{WIKILINK_NOTE}]] today")
        put_cursor_on(server, pane, WIKILINK_NOTE)
        screen.send(FOLLOW_KEY)
        edit = first_edit(server)
        return RelativeWikilink(
            edit[1:],
            str(server.home / RELATIVE_NOTES / f"{WIKILINK_NOTE}.md"),
            sorted(path.name for path in project.iterdir()),
        )

    def test_should_open_the_wikilinks_note_below_the_home_folder_when_tamed_notes_dir_is_relative(
        self, relative_wikilink: RelativeWikilink
    ) -> None:
        assert_that(relative_wikilink.edit).is_equal_to([relative_wikilink.note])

    def test_should_make_nothing_in_the_session_folder_when_a_wikilink_is_followed_and_tamed_notes_dir_is_relative(
        self, relative_wikilink: RelativeWikilink
    ) -> None:
        assert_that(relative_wikilink.in_the_project).is_empty()


@dataclass(frozen=True)
class InANote:
    note: str
    first: str
    second: str
    edit: list[str]
    floating: str
    shown: str
    panes: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAWikilinkInAnOpenNote:
    @pytest.fixture(scope="class")
    @classmethod
    def in_a_note(cls, server: TmuxServer, screen: Screen) -> InANote:
        notes = server.work / "notes"
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        server.hold_editor()
        screen.send(PREFIX, DAILY_KEY)
        first = editor_pane(server)
        screen.send(f"see [[{WIKILINK_NOTE}]] next")
        server.wait_until(lambda: WIKILINK_NOTE in server.tmux("capture-pane", "-p", "-t", first), WAIT_TIMEOUT)
        screen.send(PREFIX, COPY_MODE_KEY)
        server.wait_until(lambda: pane_value(server, first, IN_MODE) == "1", WAIT_TIMEOUT)
        put_cursor_on(server, first, WIKILINK_NOTE)
        screen.send(FOLLOW_KEY)
        server.wait_until(lambda: len(server.editor_panes()) > 1, WAIT_TIMEOUT)
        second = server.editor_panes()[-1]
        return InANote(
            str(notes / f"{WIKILINK_NOTE}.md"),
            first,
            second,
            server.edited()[-1][1:],
            pane_value(server, second, "#{pane_floating_flag}"),
            screen.shown_pane,
            server.tmux("list-panes", "-a", "-F", "#{pane_id}").split(),
        )

    def test_should_open_the_linked_note_when_follow_cursor_is_on_a_wikilink_in_an_open_note(
        self, in_a_note: InANote
    ) -> None:
        assert_that(in_a_note.edit).is_equal_to([in_a_note.note])

    def test_should_float_the_linked_note_over_the_open_note_when_follow_cursor_opens_it(
        self, in_a_note: InANote
    ) -> None:
        assert_that(in_a_note.floating).is_equal_to(FLOATING)

    def test_should_give_the_linked_note_the_keys_when_follow_cursor_opens_it_from_an_open_note(
        self, in_a_note: InANote
    ) -> None:
        assert_that(in_a_note.shown).is_equal_to(in_a_note.second)

    def test_should_keep_the_open_note_open_when_follow_cursor_opens_the_note_it_links_to(
        self, in_a_note: InANote
    ) -> None:
        assert_that(in_a_note.panes).contains(in_a_note.first)


@dataclass(frozen=True)
class Unchanged:
    messages: str
    status: int
    edits: list[list[str]]
    note: str


class TestFollowANoteLeftUnchanged:
    @pytest.fixture(scope="class")
    @classmethod
    def unchanged(cls, server: TmuxServer, screen: Screen) -> Unchanged:
        notes = server.work / "notes"
        note = str(notes / f"{WIKILINK_NOTE}.md")
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        follow_and_close(server, screen, f"see [[{WIKILINK_NOTE}]] here")
        follow_and_close(server, screen, f"see [[{WIKILINK_NOTE}]] again")
        status = follow_and_close(server, screen, note)
        return Unchanged(server.tmux("show-messages"), status, [edit[1:] for edit in server.edited()], note)

    def test_should_say_nothing_when_follow_selection_opens_the_note_of_a_wikilink_again(
        self, unchanged: Unchanged
    ) -> None:
        assert_that(unchanged.messages).does_not_contain(NO_NOTE)

    def test_should_succeed_when_follow_selection_opens_a_note_left_unchanged(self, unchanged: Unchanged) -> None:
        assert_that(unchanged.status).is_equal_to(0)

    def test_should_open_the_note_each_time_when_follow_selection_follows_it_three_times(
        self, unchanged: Unchanged
    ) -> None:
        assert_that(unchanged.edits).is_equal_to([[unchanged.note]] * 3)


@dataclass(frozen=True)
class Uneditable:
    messages: str
    note: bool
    folder: bool


@pytest.mark.server_without("vi")
class TestFollowAWikilinkWithoutTheEditor:
    @pytest.fixture(scope="class")
    @classmethod
    def uneditable(cls, server: TmuxServer, screen: Screen) -> Uneditable:
        notes = server.work / "notes"
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        follow_selection(server, screen, f"see [[{WIKILINK_NOTE}]] here")
        return Uneditable(server.tmux("show-messages"), (notes / f"{WIKILINK_NOTE}.md").exists(), notes.exists())

    def test_should_make_no_note_when_follow_selection_is_on_a_wikilink_and_the_editor_is_missing(
        self, uneditable: Uneditable
    ) -> None:
        assert_that(uneditable.note).is_false()

    def test_should_make_no_notes_folder_when_follow_selection_is_on_a_wikilink_and_the_editor_is_missing(
        self, uneditable: Uneditable
    ) -> None:
        assert_that(uneditable.folder).is_false()

    def test_should_say_that_the_editor_is_missing_when_follow_selection_is_on_a_wikilink_without_it(
        self, uneditable: Uneditable
    ) -> None:
        assert_that(uneditable.messages).contains(NO_EDITOR)


@pytest.mark.server_without("vi")
class TestFollowAPathToANoteWithoutTheEditor:
    @pytest.fixture(scope="class")
    @classmethod
    def commits(cls, server: TmuxServer, screen: Screen) -> list[str]:
        notes = server.work / "notes"
        notes.mkdir()
        git_run(notes, "init", "-q")
        git_run(notes, "config", "tamed-notes.commit", "true")
        (notes / LOOSE_NOTE).write_text("# Loose\n", encoding="utf-8")
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        follow_selection(server, screen, str(notes / LOOSE_NOTE))
        return git_subjects(notes)

    def test_should_commit_nothing_when_follow_selection_names_a_note_and_the_editor_is_missing(
        self, commits: list[str]
    ) -> None:
        assert_that(commits).is_empty()


@dataclass(frozen=True)
class OpenAlready:
    editor: str
    shown: str
    editors: int


class TestFollowAFileOpenAlready:
    @pytest.fixture(scope="class")
    @classmethod
    def open_already(cls, server: TmuxServer, screen: Screen) -> OpenAlready:
        folder = server.work / "project"
        target = folder / "docs" / "todo.md"
        target.parent.mkdir(parents=True)
        target.write_text("one\n", encoding="utf-8")
        (server.work / LINKED_FOLDER).symlink_to(folder)
        pressed_in = screen.shown_pane
        server.hold_editor()
        follow_selection(server, screen, str(target))
        editor = editor_pane(server)
        server.tmux("select-pane", "-t", pressed_in)
        follow_selection(server, screen, str(server.work / LINKED_FOLDER / "docs" / "todo.md"))
        return OpenAlready(editor, screen.shown_pane, len(server.edited()))

    def test_should_go_to_the_editor_when_follow_selection_names_a_file_open_already_through_a_linked_folder(
        self, open_already: OpenAlready
    ) -> None:
        assert_that(open_already.shown).is_equal_to(open_already.editor)

    def test_should_start_no_second_editor_when_follow_selection_names_a_file_open_already(
        self, open_already: OpenAlready
    ) -> None:
        assert_that(open_already.editors).is_equal_to(1)


@dataclass(frozen=True)
class Existing:
    edit: list[str]
    note: str


class TestFollowAWikilinkToANoteNamedWithAWildcard:
    @pytest.fixture(scope="class")
    @classmethod
    def existing(cls, server: TmuxServer, screen: Screen) -> Existing:
        notes = server.work / "notes"
        note = notes / "Later" / f"{QUESTION_NOTE}.md"
        note.parent.mkdir(parents=True)
        note.write_text(f"# {QUESTION_NOTE}\n", encoding="utf-8")
        (notes / f"{QUESTION_DECOY}.md").write_text(f"# {QUESTION_DECOY}\n", encoding="utf-8")
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        follow_selection(server, screen, f"see [[{QUESTION_NOTE}]] soon")
        return Existing(first_edit(server)[1:], str(note))

    def test_should_open_the_note_of_exactly_that_name_when_follow_selection_is_on_a_wikilink_holding_a_question_mark(
        self, existing: Existing
    ) -> None:
        assert_that(existing.edit).is_equal_to([existing.note])


@dataclass(frozen=True)
class OtherCase:
    edit: list[str]
    note: str
    files: list[str]


class TestFollowAWikilinkInAnotherCase:
    @pytest.fixture(scope="class")
    @classmethod
    def other_case(cls, server: TmuxServer, screen: Screen) -> OtherCase:
        notes = server.work / "notes"
        note = written(notes, OTHER_CASE_NOTE)
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        follow_selection(server, screen, f"see [[{OTHER_CASE_LINK}]] today")
        return OtherCase(first_edit(server)[1:], str(note), files_below(notes))

    def test_should_open_the_note_in_its_folder_when_follow_selection_is_on_a_wikilink_in_another_case(
        self, other_case: OtherCase
    ) -> None:
        assert_that(other_case.edit).is_equal_to([other_case.note])

    def test_should_make_no_second_note_when_follow_selection_is_on_a_wikilink_in_another_case(
        self, other_case: OtherCase
    ) -> None:
        assert_that(other_case.files).is_equal_to([OTHER_CASE_NOTE])


@dataclass(frozen=True)
class SeveralMatches:
    notes: Path
    spelled: list[str]
    nearest: list[str]
    first_by_path: list[str]
    first_by_path_in_another_case: list[str]
    ending_in_capitals: list[str]
    before: list[str]
    after: list[str]


class TestFollowAWikilinkThatSeveralNotesMatch:
    @pytest.fixture(scope="class")
    @classmethod
    def several(cls, server: TmuxServer, screen: Screen) -> SeveralMatches:
        notes = server.work / "notes"
        for name in SEVERAL_NOTES:
            written(notes, name)
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        before = files_below(notes)
        return SeveralMatches(
            notes=notes,
            spelled=edited_by_following(server, screen, "see [[plan]] here"),
            nearest=edited_by_following(server, screen, "see [[PLAN]] here"),
            first_by_path=edited_by_following(server, screen, "see [[Idea]] here"),
            first_by_path_in_another_case=edited_by_following(server, screen, "see [[idea]] here"),
            ending_in_capitals=edited_by_following(server, screen, "see [[README.MD]] here"),
            before=before,
            after=files_below(notes),
        )

    def test_should_open_the_note_spelled_as_the_link_when_follow_selection_finds_one_in_another_case_nearer_the_top(
        self, several: SeveralMatches
    ) -> None:
        assert_that(several.spelled).is_equal_to([str(several.notes / "Deep" / "plan.md")])

    def test_should_open_the_note_nearest_the_top_when_follow_selection_finds_the_name_only_in_another_case(
        self, several: SeveralMatches
    ) -> None:
        assert_that(several.nearest).is_equal_to([str(several.notes / "Plan.md")])

    def test_should_open_the_first_note_by_path_when_follow_selection_finds_equally_deep_notes_of_the_name(
        self, several: SeveralMatches
    ) -> None:
        assert_that(several.first_by_path).is_equal_to([str(several.notes / "Early" / "Idea.md")])

    def test_should_open_the_first_note_by_path_when_follow_selection_finds_equally_deep_notes_in_another_case(
        self, several: SeveralMatches
    ) -> None:
        assert_that(several.first_by_path_in_another_case).is_equal_to([str(several.notes / "Early" / "Idea.md")])

    def test_should_open_the_note_when_follow_selection_is_on_a_wikilink_ending_in_md_in_capitals(
        self, several: SeveralMatches
    ) -> None:
        assert_that(several.ending_in_capitals).is_equal_to([str(several.notes / "Docs" / "README.md")])

    def test_should_make_no_note_when_follow_selection_finds_the_note_of_each_wikilink(
        self, several: SeveralMatches
    ) -> None:
        assert_that(several.after).is_equal_to(several.before)


class TestFollowAWikilinkToANoteOnlyBelowAFolderNamedWithALineBreak:
    @pytest.fixture(scope="class")
    @classmethod
    def existing(cls, server: TmuxServer, screen: Screen) -> Existing:
        notes = server.work / "notes"
        written(notes, f"{LINE_BREAK_NOTE_FOLDER}/{WIKILINK_NOTE}.md")
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        follow_selection(server, screen, f"see [[{WIKILINK_NOTE}]] here")
        return Existing(first_edit(server)[1:], str(notes / f"{WIKILINK_NOTE}.md"))

    def test_should_make_the_note_at_the_top_when_follow_selection_finds_it_only_below_a_folder_named_with_a_line_break(
        self, existing: Existing
    ) -> None:
        assert_that(existing.edit).is_equal_to([existing.note])


@dataclass(frozen=True)
class Embedded:
    picture: str
    opened: list[str]
    files: list[str]


class TestFollowAnEmbedOfAPicture:
    @pytest.fixture(scope="class")
    @classmethod
    def embedded(cls, server: TmuxServer, screen: Screen) -> Embedded:
        notes = server.work / "notes"
        picture = written(notes, ATTACHED_DIAGRAM, PICTURE)
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        opened = opened_by_following(server, screen, f"see ![[{DIAGRAM}]] here")
        return Embedded(str(picture), opened, files_below(notes))

    def test_should_open_the_picture_when_follow_selection_is_on_an_embed_of_it(self, embedded: Embedded) -> None:
        assert_that(embedded.opened).is_equal_to([embedded.picture])

    def test_should_make_no_note_when_follow_selection_is_on_an_embed_of_a_picture(self, embedded: Embedded) -> None:
        assert_that(embedded.files).is_equal_to([ATTACHED_DIAGRAM])


@dataclass(frozen=True)
class Endings:
    notes: Path
    picture: str
    opened: list[str]
    text: list[str]
    missing: list[str]
    capitals: list[str]


class TestFollowWikilinksToNamesWithAnEnding:
    @pytest.fixture(scope="class")
    @classmethod
    def endings(cls, server: TmuxServer, screen: Screen) -> Endings:
        notes = server.work / "notes"
        picture = written(notes, ATTACHED_DIAGRAM, PICTURE)
        written(notes, f"{DIAGRAM}.md")
        written(notes, "Data/data.csv", b"a,b\n1,2\n")
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        return Endings(
            notes=notes,
            picture=str(picture),
            opened=opened_by_following(server, screen, f"see [[{DIAGRAM}]] here"),
            text=edited_by_following(server, screen, "see [[DATA.CSV]] here"),
            missing=edited_by_following(server, screen, "see [[missing.png]] here"),
            capitals=edited_by_following(server, screen, "see [[Draft.MD]] here"),
        )

    def test_should_open_the_file_before_the_note_of_its_name_when_follow_selection_is_on_a_wikilink_to_a_picture(
        self, endings: Endings
    ) -> None:
        assert_that(endings.opened).is_equal_to([endings.picture])

    def test_should_open_the_text_file_in_the_editor_when_follow_selection_is_on_a_wikilink_to_it_in_another_case(
        self, endings: Endings
    ) -> None:
        assert_that(endings.text).is_equal_to([str(endings.notes / "Data" / "data.csv")])

    def test_should_make_a_note_of_the_name_when_follow_selection_is_on_a_wikilink_to_a_missing_file(
        self, endings: Endings
    ) -> None:
        assert_that(endings.missing).is_equal_to([str(endings.notes / "missing.png.md")])

    def test_should_make_the_note_with_one_ending_when_follow_selection_is_on_a_wikilink_ending_in_md_in_capitals(
        self, endings: Endings
    ) -> None:
        assert_that(endings.capitals).is_equal_to([str(endings.notes / "Draft.md")])


@dataclass(frozen=True)
class Escaping:
    message: str
    outside: bool


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAWikilinkOutOfTheNotes:
    @pytest.fixture(scope="class")
    @classmethod
    def escaping(cls, server: TmuxServer, screen: Screen) -> Escaping:
        server.tmux("set-option", "-g", NOTES_DIR, str(server.work / "notes"))
        pane = screen.shown_pane
        show_line(server, pane, server.work, f"see [[{OUTSIDE}]] today")
        put_cursor_on(server, pane, "outside")
        screen.send(FOLLOW_KEY)
        message = screen.wait_for_text(NOT_A_NOTE, WAIT_TIMEOUT)
        return Escaping(message, (server.work / "outside.md").exists())

    def test_should_create_nothing_outside_the_notes_when_follow_cursor_is_on_a_wikilink_that_leaves_them(
        self, escaping: Escaping
    ) -> None:
        assert_that(escaping.outside).is_false()

    def test_should_say_it_is_no_note_name_when_follow_cursor_is_on_a_wikilink_that_leaves_the_notes(
        self, escaping: Escaping
    ) -> None:
        assert_that(escaping.message).contains(NOT_A_NOTE)


@dataclass(frozen=True)
class ShellTest:
    path: str
    from_the_cursor: list[str]
    made_from_the_cursor: list[str]
    on_the_flag: str
    selected: str
    made: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAPathInAShellTest:
    @pytest.fixture(scope="class")
    @classmethod
    def shell_test(cls, server: TmuxServer, screen: Screen) -> ShellTest:
        notes = server.work / "notes"
        notes.mkdir()
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        path = written(server.work, "docs/todo.md")
        from_the_cursor = edited_from_the_cursor(server, screen, SHELL_TEST, "todo")
        made_from_the_cursor = files_below(notes)
        on_the_flag = said_from_the_cursor(server, screen, SHELL_TEST, "f docs", f"{NOTHING_AT} -f")
        return ShellTest(
            path=resolved(str(path)),
            from_the_cursor=from_the_cursor,
            made_from_the_cursor=made_from_the_cursor,
            on_the_flag=on_the_flag,
            selected=shown_after_following(server, screen, SHELL_TEST, SHELL_TEST),
            made=files_below(notes),
        )

    def test_should_open_the_path_when_follow_cursor_is_on_a_path_inside_a_shell_test(
        self, shell_test: ShellTest
    ) -> None:
        assert_that(shell_test.from_the_cursor).is_equal_to([shell_test.path])

    def test_should_make_no_note_when_follow_cursor_is_on_a_path_inside_a_shell_test(
        self, shell_test: ShellTest
    ) -> None:
        assert_that(shell_test.made_from_the_cursor).is_empty()

    def test_should_say_there_is_nothing_to_follow_at_the_flag_when_follow_cursor_is_on_it_inside_a_shell_test(
        self, shell_test: ShellTest
    ) -> None:
        assert_that(shell_test.on_the_flag).contains(f"{NOTHING_AT} -f")

    def test_should_follow_the_text_as_written_when_follow_selection_is_on_a_shell_test(
        self, shell_test: ShellTest
    ) -> None:
        assert_that(shell_test.selected).contains(f"{NOTHING_AT} {SHELL_TEST}")

    def test_should_make_no_note_when_follow_selection_is_on_a_shell_test(self, shell_test: ShellTest) -> None:
        assert_that(shell_test.made).is_empty()


@dataclass(frozen=True)
class CharacterClasses:
    from_the_cursor: str
    selected: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowACharacterClass:
    @pytest.fixture(scope="class")
    @classmethod
    def character_classes(cls, server: TmuxServer, screen: Screen) -> CharacterClasses:
        server.tmux("set-option", "-g", NOTES_DIR, str(server.work / "notes"))
        return CharacterClasses(
            from_the_cursor=said_from_the_cursor(server, screen, SED_LINE, "space", f"{NOTHING_AT} {SED_CLASS}"),
            selected=shown_after_following(server, screen, SELECTED_CLASSES, SELECTED_CLASSES),
        )

    def test_should_follow_the_word_when_follow_cursor_is_inside_a_character_class(
        self, character_classes: CharacterClasses
    ) -> None:
        assert_that(character_classes.from_the_cursor).contains(f"{NOTHING_AT} {SED_CLASS}")

    def test_should_follow_the_text_as_written_when_follow_selection_holds_character_classes(
        self, character_classes: CharacterClasses
    ) -> None:
        assert_that(character_classes.selected).contains(f"{NOTHING_AT} {SELECTED_CLASSES}")


@dataclass(frozen=True)
class BracketedAddresses:
    inside_the_brackets: list[str]
    elsewhere: list[str]
    selected: list[str]
    in_round_brackets: list[str]
    mail: list[str]
    made_in_capitals: list[str]
    made_after_a_key: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAWebAddressHoldingDoubleBrackets:
    @pytest.fixture(scope="class")
    @classmethod
    def addresses(cls, server: TmuxServer, screen: Screen) -> BracketedAddresses:
        notes = server.work / "notes"
        notes.mkdir()
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        line = f"see {BRACKETED_ADDRESS} now"
        inside_the_brackets = opened_from_the_cursor(server, screen, line, "c]]")
        elsewhere = opened_from_the_cursor(server, screen, line, "https")
        selected = opened_by_following(server, screen, BRACKETED_ADDRESS)
        in_round_brackets = opened_from_the_cursor(server, screen, f"see ({BRACKETED_ROUND}) now", "c]]")
        mail = opened_by_following(server, screen, BRACKETED_MAIL)
        follow_selection(server, screen, BRACKETED_CAPITALS)
        made_in_capitals = files_below(notes)
        follow_selection(server, screen, BRACKETED_AFTER_A_KEY)
        return BracketedAddresses(
            inside_the_brackets, elsewhere, selected, in_round_brackets, mail, made_in_capitals, files_below(notes)
        )

    def test_should_open_the_whole_address_when_follow_cursor_is_inside_double_brackets_of_a_web_address(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.inside_the_brackets).is_equal_to([BRACKETED_ADDRESS])

    def test_should_open_the_whole_address_when_follow_cursor_is_on_a_web_address_holding_double_brackets(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.elsewhere).is_equal_to([BRACKETED_ADDRESS])

    def test_should_open_the_address_when_follow_selection_is_on_a_web_address_holding_double_brackets(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.selected).is_equal_to([BRACKETED_ADDRESS])

    def test_should_open_the_address_when_follow_cursor_is_on_double_brackets_of_an_address_in_round_brackets(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.in_round_brackets).is_equal_to([BRACKETED_ROUND])

    def test_should_open_the_mail_link_when_follow_selection_is_on_one_holding_double_brackets(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.mail).is_equal_to([BRACKETED_MAIL])

    def test_should_make_no_note_when_follow_selection_is_on_an_address_in_capitals_holding_double_brackets(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.made_in_capitals).is_empty()

    def test_should_make_no_note_when_follow_selection_is_on_an_address_after_a_key_holding_double_brackets(
        self, addresses: BracketedAddresses
    ) -> None:
        assert_that(addresses.made_after_a_key).is_empty()


@dataclass(frozen=True)
class BracketedHyperlinks:
    from_the_cursor: str
    named: list[str]
    wikilink: str
    edits: list[list[str]]
    markdown: str
    made: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAHyperlinkHoldingDoubleBrackets:
    @pytest.fixture(scope="class")
    @classmethod
    def hyperlinks(cls, server: TmuxServer, screen: Screen) -> BracketedHyperlinks:
        notes = server.work / "notes"
        written(notes, f"{WIKILINK_NOTE}.md")
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        pane = screen.shown_pane
        show_hyperlink(server, pane, server.work, BRACKETED_SEARCH)
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, LINKED)
        screen.send(FOLLOW_KEY)
        from_the_cursor = first_opened(server)
        named = opened_by_link(server, screen, BRACKETED_SEARCH)
        opened_by_link(server, screen, f"[[{WIKILINK_NOTE}]]")
        wikilink = screen.wait_for_text(f"{NOTHING_AT} [[{WIKILINK_NOTE}]]", WAIT_TIMEOUT)
        edits = server.edited()
        opened_by_link(server, screen, MARKDOWN_SHAPED)
        markdown = screen.wait_for_text(f"{NOTHING_AT} {MARKDOWN_SHAPED}", WAIT_TIMEOUT)
        return BracketedHyperlinks(from_the_cursor, named, wikilink, edits, markdown, files_below(notes))

    def test_should_open_the_address_when_follow_cursor_is_on_a_hyperlink_whose_target_holds_double_brackets(
        self, hyperlinks: BracketedHyperlinks
    ) -> None:
        assert_that(hyperlinks.from_the_cursor).is_equal_to(BRACKETED_SEARCH)

    def test_should_open_the_address_when_follow_link_names_an_address_holding_double_brackets(
        self, hyperlinks: BracketedHyperlinks
    ) -> None:
        assert_that(hyperlinks.named).is_equal_to([BRACKETED_SEARCH])

    def test_should_say_there_is_nothing_to_follow_when_follow_link_names_only_a_wikilink(
        self, hyperlinks: BracketedHyperlinks
    ) -> None:
        assert_that(hyperlinks.wikilink).contains(f"{NOTHING_AT} [[{WIKILINK_NOTE}]]")

    def test_should_open_no_note_when_follow_link_names_only_a_wikilink_to_a_note_that_exists(
        self, hyperlinks: BracketedHyperlinks
    ) -> None:
        assert_that(hyperlinks.edits).is_empty()

    def test_should_read_no_markdown_link_when_follow_link_names_a_target_shaped_like_one(
        self, hyperlinks: BracketedHyperlinks
    ) -> None:
        assert_that(hyperlinks.markdown).contains(f"{NOTHING_AT} {MARKDOWN_SHAPED}")

    def test_should_make_no_note_when_follow_link_names_targets_holding_double_brackets(
        self, hyperlinks: BracketedHyperlinks
    ) -> None:
        assert_that(hyperlinks.made).is_equal_to([f"{WIKILINK_NOTE}.md"])


@dataclass(frozen=True)
class SpacedNames:
    note: str
    selected: list[str]
    from_the_cursor: list[str]
    missing_selected: str
    missing_from_the_cursor: str
    notes: str
    one_sided: list[str]
    glued: list[str]
    made: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowANoteNamedBetweenSpacedDoubleBrackets:
    @pytest.fixture(scope="class")
    @classmethod
    def spaced(cls, server: TmuxServer, screen: Screen) -> SpacedNames:
        notes = server.work / "notes"
        note = written(notes, SPACED_NOTE)
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        return SpacedNames(
            note=str(note),
            selected=edited_by_following(server, screen, "see [[ Plan ]] here"),
            from_the_cursor=edited_from_the_cursor(server, screen, "see [[ plan ]] here", "plan"),
            missing_selected=shown_after_following(server, screen, SPACED_MISSING, SPACED_MISSING),
            missing_from_the_cursor=said_from_the_cursor(server, screen, SPACED_MISSING, "Gone", f"{NOTHING_AT} Gone"),
            notes=resolved(str(notes)),
            one_sided=edited_from_the_cursor(server, screen, "see [[ One]] here", "One"),
            glued=edited_from_the_cursor(server, screen, "see:[[Glued]]. now", "Glued"),
            made=files_below(notes),
        )

    def test_should_open_the_note_it_names_when_follow_selection_is_on_a_name_between_spaced_double_brackets(
        self, spaced: SpacedNames
    ) -> None:
        assert_that(spaced.selected).is_equal_to([spaced.note])

    def test_should_open_the_note_it_names_in_another_case_when_follow_cursor_is_between_spaced_double_brackets(
        self, spaced: SpacedNames
    ) -> None:
        assert_that(spaced.from_the_cursor).is_equal_to([resolved(spaced.note)])

    def test_should_follow_the_text_as_written_when_follow_selection_is_on_spaced_double_brackets_naming_no_note(
        self, spaced: SpacedNames
    ) -> None:
        assert_that(spaced.missing_selected).contains(f"{NOTHING_AT} {SPACED_MISSING}")

    def test_should_follow_the_word_when_follow_cursor_is_between_spaced_double_brackets_naming_no_note(
        self, spaced: SpacedNames
    ) -> None:
        assert_that(spaced.missing_from_the_cursor).contains(f"{NOTHING_AT} Gone")

    def test_should_make_the_note_when_follow_cursor_is_on_a_wikilink_with_a_space_on_one_side_of_its_name(
        self, spaced: SpacedNames
    ) -> None:
        assert_that(spaced.one_sided).is_equal_to([f"{spaced.notes}/One.md"])

    def test_should_make_the_note_when_follow_cursor_is_on_a_wikilink_glued_to_text(self, spaced: SpacedNames) -> None:
        assert_that(spaced.glued).is_equal_to([f"{spaced.notes}/Glued.md"])

    def test_should_make_no_note_when_follow_is_on_spaced_double_brackets_naming_no_note(
        self, spaced: SpacedNames
    ) -> None:
        assert_that(spaced.made).is_equal_to(["Glued.md", "One.md", SPACED_NOTE])


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def paths(cls, server: TmuxServer, screen: Screen) -> list[str]:
        folder = server.work / "project"
        (folder / "src").mkdir(parents=True)
        pane = screen.shown_pane
        show_line(server, pane, folder, "cd src")
        put_cursor_on(server, pane, "src")
        screen.send(FOLLOW_KEY)
        server.wait_until(lambda: len(window_paths(server)) == 2, WAIT_TIMEOUT)
        return [resolved(str(folder / "src")), *window_paths(server)]

    def test_should_open_a_window_in_the_folder_when_follow_cursor_finds_a_folder(self, paths: list[str]) -> None:
        assert_that(paths[1:]).contains(paths[0])


class TestFollowAFolderNamedWithStyleMarkup:
    @pytest.fixture(scope="class")
    @classmethod
    def paths(cls, server: TmuxServer, screen: Screen) -> list[str]:
        folder = server.work / STYLED_FOLDER
        folder.mkdir()
        follow_selection(server, screen, str(folder))
        server.wait_until(lambda: len(window_paths(server)) == 2, WAIT_TIMEOUT)
        return [resolved(str(folder)), *window_paths(server)]

    def test_should_open_a_window_in_the_folder_when_follow_selection_names_a_folder_holding_style_markup(
        self, paths: list[str]
    ) -> None:
        assert_that(paths[1:]).contains(paths[0])


@dataclass(frozen=True)
class InBrackets:
    work: str
    named: list[str]
    in_a_folder: list[str]
    in_a_round_bracketed_folder: list[str]
    at_a_line: list[str]
    selected: list[str]
    wrapped: list[str]
    missing: str
    address: list[str]
    windows: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAFileNamedInBrackets:
    @pytest.fixture(scope="class")
    @classmethod
    def in_brackets(cls, server: TmuxServer, screen: Screen) -> InBrackets:
        for name in (BRACKETED_NAME, BRACKETED_FOLDER_FILE, ROUND_BRACKETED_FOLDER_FILE, SLUG_NAME, GUIDE):
            written(server.work, name)
        (server.work / ADDRESS_FOLDER).mkdir()
        named = edited_from_the_cursor(server, screen, f"see {BRACKETED_NAME} here", "[id]")
        in_a_folder = edited_from_the_cursor(server, screen, f"see {BRACKETED_FOLDER_FILE} here", "[id]")
        in_a_round_bracketed_folder = edited_from_the_cursor(
            server, screen, f"see {ROUND_BRACKETED_FOLDER_FILE} here", ROUND_BRACKETED_FOLDER
        )
        at_a_line = edited_from_the_cursor(server, screen, f"see {BRACKETED_FOLDER_FILE}:{FILE_LINE} here", "page")
        selected = edited_by_selecting(server, screen, f"{SLUG_NAME}\n")
        wrapped = edited_from_the_cursor(server, screen, f"see ({GUIDE}). here", "docs")
        missing = said_from_the_cursor(server, screen, "see [gone].tsx here", "gone", f"{NOTHING_AT} gone].tsx")
        address = opened_from_the_cursor(server, screen, f"see {ADDRESS_FOLDER} here", "www")
        follow_selection(server, screen, ROUND_BRACKETED_FOLDER)
        server.wait_until(lambda: len(window_paths(server)) == 2, WAIT_TIMEOUT)
        return InBrackets(
            resolved(str(server.work)),
            named,
            in_a_folder,
            in_a_round_bracketed_folder,
            at_a_line,
            selected,
            wrapped,
            missing,
            address,
            window_paths(server),
        )

    def test_should_open_the_file_when_follow_cursor_is_on_a_name_that_starts_with_a_bracket(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.named).is_equal_to([f"{in_brackets.work}/{BRACKETED_NAME}"])

    def test_should_open_the_file_when_follow_cursor_is_on_a_path_through_a_folder_named_in_square_brackets(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.in_a_folder).is_equal_to([f"{in_brackets.work}/{BRACKETED_FOLDER_FILE}"])

    def test_should_open_the_file_when_follow_cursor_is_on_a_path_through_a_folder_named_in_round_brackets(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.in_a_round_bracketed_folder).is_equal_to(
            [f"{in_brackets.work}/{ROUND_BRACKETED_FOLDER_FILE}"]
        )

    def test_should_open_the_file_at_its_line_when_follow_cursor_is_on_a_path_in_brackets_with_a_line_after_it(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.at_a_line).is_equal_to([f"+{FILE_LINE}", f"{in_brackets.work}/{BRACKETED_FOLDER_FILE}"])

    def test_should_open_the_file_when_follow_selection_is_on_a_name_that_starts_with_a_bracket(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.selected).is_equal_to([f"{in_brackets.work}/{SLUG_NAME}"])

    def test_should_leave_out_the_brackets_and_the_full_stop_when_follow_cursor_is_on_a_path_inside_them(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.wrapped).is_equal_to([f"{in_brackets.work}/{GUIDE}"])

    def test_should_take_off_the_first_bracket_when_follow_cursor_is_on_a_name_in_brackets_that_names_nothing(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.missing).contains(f"{NOTHING_AT} gone].tsx")

    def test_should_open_the_address_when_follow_cursor_is_on_a_name_like_an_address_that_a_folder_has(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.address).is_equal_to([f"https://{ADDRESS_FOLDER}"])

    def test_should_open_a_window_in_the_folder_when_follow_selection_names_a_folder_in_round_brackets(
        self, in_brackets: InBrackets
    ) -> None:
        assert_that(in_brackets.windows).contains(f"{in_brackets.work}/{ROUND_BRACKETED_FOLDER}")


@dataclass(frozen=True)
class FromTheTop:
    top: str
    named: list[str]
    asked_for_a_missing_name: int
    asked_for_a_name_in_the_folder: int


def roots_asked(trace: Path) -> int:
    return trace.read_text(encoding="utf-8").count(ROOT_QUESTION) if trace.exists() else 0


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowANameInBracketsFromTheTopOfItsRepository:
    @pytest.fixture(scope="class")
    @classmethod
    def from_the_top(cls, server: TmuxServer, screen: Screen) -> FromTheTop:
        top = server.work / PROJECT
        inside = top / "src"
        written(top, BRACKETED_FOLDER_FILE)
        written(inside, GUIDE)
        git_run(top, "init", "-q")
        trace = server.work / "git.trace"
        server.tmux("set-environment", "-g", "GIT_TRACE", str(trace))
        named = edited_from_the_cursor(server, screen, f"see {BRACKETED_FOLDER_FILE} here", "[id]", inside)
        already = roots_asked(trace)
        said_from_the_cursor(
            server, screen, "see ((missing.txt)), here", "missing", f"{NOTHING_AT} missing.txt", inside
        )
        asked_for_a_missing_name = roots_asked(trace) - already
        already = roots_asked(trace)
        edited_from_the_cursor(server, screen, f"see {GUIDE} here", "docs", inside)
        return FromTheTop(resolved(str(top)), named, asked_for_a_missing_name, roots_asked(trace) - already)

    def test_should_open_the_file_at_the_top_when_follow_cursor_is_on_a_path_through_a_folder_named_in_brackets(
        self, from_the_top: FromTheTop
    ) -> None:
        assert_that(from_the_top.named).is_equal_to([f"{from_the_top.top}/{BRACKETED_FOLDER_FILE}"])

    def test_should_ask_git_for_the_top_once_when_follow_cursor_takes_brackets_off_a_name_that_names_nothing(
        self, from_the_top: FromTheTop
    ) -> None:
        assert_that(from_the_top.asked_for_a_missing_name).is_equal_to(1)

    def test_should_not_ask_git_for_the_top_when_follow_cursor_is_on_a_path_in_the_folder_of_the_pane(
        self, from_the_top: FromTheTop
    ) -> None:
        assert_that(from_the_top.asked_for_a_name_in_the_folder).is_equal_to(0)


@dataclass(frozen=True)
class ColonAndDigits:
    named: str
    stem: str
    work: str
    from_the_cursor: list[str]
    selected: list[str]
    behind_a_hyperlink: list[str]
    file_link: list[str]
    with_a_column: list[str]
    at_another_line: list[str]
    digits: list[str]
    after_a_hash: list[str]
    missing: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAFileNamedWithAColonAndDigits:
    @pytest.fixture(scope="class")
    @classmethod
    def colon_and_digits(cls, server: TmuxServer, screen: Screen) -> ColonAndDigits:
        named = written(server.work, COLON_NAME)
        for name in (COLON_STEM, DIGITS_NAME, HASH_LINE_NAME):
            written(server.work, name)
        return ColonAndDigits(
            named=resolved(str(named)),
            stem=resolved(str(server.work / COLON_STEM)),
            work=resolved(str(server.work)),
            from_the_cursor=edited_from_the_cursor(server, screen, f"see {COLON_NAME} here", COLON_STEM),
            selected=edited_by_selecting(server, screen, COLON_NAME),
            behind_a_hyperlink=edited_from_a_hyperlink(server, screen, COLON_NAME),
            file_link=edited_by_link(server, screen, f"file://{named}"),
            with_a_column=edited_by_selecting(server, screen, f"{COLON_NAME}:7"),
            at_another_line=edited_by_selecting(server, screen, f"{COLON_STEM}:9"),
            digits=edited_by_selecting(server, screen, f"{DIGITS_NAME}:34:5"),
            after_a_hash=edited_by_selecting(server, screen, f"{HASH_LINE_NAME}#L7"),
            missing=shown_after_following(server, screen, MISSING_AT_A_LINE, MISSING_AT_A_LINE),
        )

    def test_should_open_the_file_without_a_line_when_follow_selection_names_a_file_ending_in_a_colon_and_digits(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.selected).is_equal_to([colon_and_digits.named])

    def test_should_open_the_file_without_a_line_when_follow_cursor_is_on_a_file_ending_in_a_colon_and_digits(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.from_the_cursor).is_equal_to([colon_and_digits.named])

    def test_should_open_the_file_without_a_line_when_follow_cursor_is_on_a_hyperlink_to_a_file_ending_in_digits(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.behind_a_hyperlink).is_equal_to([colon_and_digits.named])

    def test_should_open_the_file_without_a_line_when_follow_link_names_a_file_link_ending_in_a_colon_and_digits(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.file_link).is_equal_to([colon_and_digits.named])

    def test_should_open_the_file_at_the_line_when_follow_selection_names_it_with_a_line_after_its_digits(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.with_a_column).is_equal_to(["+7", colon_and_digits.named])

    def test_should_open_the_shorter_name_at_the_line_when_follow_selection_names_no_file_with_those_digits(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.at_another_line).is_equal_to(["+9", colon_and_digits.stem])

    def test_should_open_the_file_at_the_first_number_when_follow_selection_names_digits_a_line_and_a_column(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.digits).is_equal_to(["+34", f"{colon_and_digits.work}/{DIGITS_NAME}"])

    def test_should_open_the_file_at_the_line_when_follow_selection_names_digits_with_a_line_after_a_hash(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.after_a_hash).is_equal_to(["+7", f"{colon_and_digits.work}/{HASH_LINE_NAME}"])

    def test_should_name_the_text_as_written_when_follow_selection_names_no_file_at_a_line(
        self, colon_and_digits: ColonAndDigits
    ) -> None:
        assert_that(colon_and_digits.missing).contains(f"{NOTHING_AT} {MISSING_AT_A_LINE}")


@dataclass(frozen=True)
class Semicolon:
    named: str
    from_the_cursor: list[str]
    selected: list[str]
    quoted: list[str]
    missing: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAFileNamedWithASemicolonAtItsEnd:
    @pytest.fixture(scope="class")
    @classmethod
    def semicolon(cls, server: TmuxServer, screen: Screen) -> Semicolon:
        named = written(server.work, SEMICOLON_NAME)
        return Semicolon(
            named=resolved(str(named)),
            from_the_cursor=edited_from_the_cursor(server, screen, f"see {SEMICOLON_NAME} here", "semi"),
            selected=edited_by_selecting(server, screen, SEMICOLON_NAME),
            quoted=edited_by_selecting(server, screen, f"'{SEMICOLON_NAME}'"),
            missing=shown_after_following(server, screen, "gone;", "gone"),
        )

    def test_should_open_the_file_when_follow_selection_names_a_file_ending_in_a_semicolon(
        self, semicolon: Semicolon
    ) -> None:
        assert_that(semicolon.selected).is_equal_to([semicolon.named])

    def test_should_open_the_file_when_follow_cursor_is_on_a_file_ending_in_a_semicolon(
        self, semicolon: Semicolon
    ) -> None:
        assert_that(semicolon.from_the_cursor).is_equal_to([semicolon.named])

    def test_should_stop_at_the_name_of_the_file_when_follow_selection_names_it_in_quotes(
        self, semicolon: Semicolon
    ) -> None:
        assert_that(semicolon.quoted).is_equal_to([semicolon.named])

    def test_should_take_off_the_semicolon_when_follow_selection_names_no_file_ending_in_one(
        self, semicolon: Semicolon
    ) -> None:
        assert_that(semicolon.missing).contains(f"{NOTHING_AT} gone")


@dataclass(frozen=True)
class GrepHit:
    listed: str
    work: str
    past_the_first_number: str
    missing: str
    from_the_cursor: list[str]
    selected: list[str]
    in_brackets: list[str]
    in_a_bracketed_folder: list[str]
    compiler_output: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAGrepHit:
    @pytest.fixture(scope="class")
    @classmethod
    def grep_hit(cls, server: TmuxServer, screen: Screen) -> GrepHit:
        for name in (LISTED, BRACKETED_FOLDER_FILE, COLONS_NAME):
            written(server.work, name)
        past = f"{COLONS_NAME}:2:z"
        return GrepHit(
            listed=resolved(str(server.work / LISTED)),
            work=resolved(str(server.work)),
            past_the_first_number=shown_after_following(server, screen, past, past),
            missing=said_from_the_cursor(server, screen, "gone.txt:2:two", "gone", f"{NOTHING_AT} gone.txt:2:two"),
            from_the_cursor=edited_from_the_cursor(server, screen, GREP_HIT, "two"),
            selected=edited_by_selecting(server, screen, f"{GREP_HIT} and three"),
            in_brackets=edited_from_the_cursor(server, screen, f"see ({GREP_HIT}). here", "docs"),
            in_a_bracketed_folder=edited_from_the_cursor(server, screen, f"{BRACKETED_FOLDER_FILE}:2:export", "page"),
            compiler_output=edited_from_the_cursor(server, screen, f"{LISTED}:3:7: error: here", "docs"),
        )

    def test_should_open_the_file_at_the_line_when_follow_cursor_is_on_a_grep_hit_with_text_after_the_number(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.from_the_cursor).is_equal_to(["+2", grep_hit.listed])

    def test_should_open_the_file_at_the_line_when_follow_selection_is_a_whole_line_of_grep_output(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.selected).is_equal_to(["+2", grep_hit.listed])

    def test_should_leave_out_the_brackets_and_the_full_stop_when_follow_cursor_is_on_a_grep_hit_inside_them(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.in_brackets).is_equal_to(["+2", grep_hit.listed])

    def test_should_open_the_file_at_the_line_when_follow_cursor_is_on_a_grep_hit_in_a_folder_named_in_brackets(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.in_a_bracketed_folder).is_equal_to(["+2", f"{grep_hit.work}/{BRACKETED_FOLDER_FILE}"])

    def test_should_open_the_file_at_the_line_when_follow_cursor_is_on_compiler_output_with_a_column(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.compiler_output).is_equal_to(["+3", grep_hit.listed])

    def test_should_name_the_hit_as_written_when_follow_cursor_is_on_a_grep_hit_of_a_file_that_is_not_there(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.missing).contains(f"{NOTHING_AT} gone.txt:2:two")

    def test_should_read_only_the_first_line_number_when_follow_selection_names_a_file_past_it(
        self, grep_hit: GrepHit
    ) -> None:
        assert_that(grep_hit.past_the_first_number).contains(f"{NOTHING_AT} {COLONS_NAME}:2:z")


@dataclass(frozen=True)
class LineRange:
    listed: str
    open_ended: str
    three_numbers: str
    not_last: str
    from_the_cursor: list[str]
    selected: list[str]
    in_brackets: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowARangeOfLines:
    @pytest.fixture(scope="class")
    @classmethod
    def line_range(cls, server: TmuxServer, screen: Screen) -> LineRange:
        written(server.work, LISTED)
        open_ended = f"{LISTED}:2-"
        three_numbers = f"{LISTED}:1-2-3"
        not_last = f"{LINE_RANGE}:7"
        return LineRange(
            listed=resolved(str(server.work / LISTED)),
            open_ended=shown_after_following(server, screen, open_ended, open_ended),
            three_numbers=shown_after_following(server, screen, three_numbers, three_numbers),
            not_last=shown_after_following(server, screen, not_last, not_last),
            from_the_cursor=edited_from_the_cursor(server, screen, f"see {LINE_RANGE} here", "docs"),
            selected=edited_by_selecting(server, screen, LINE_RANGE),
            in_brackets=edited_from_the_cursor(server, screen, f"see ({LINE_RANGE}). here", "docs"),
        )

    def test_should_open_the_file_at_the_first_line_when_follow_cursor_is_on_a_path_with_a_range_of_lines(
        self, line_range: LineRange
    ) -> None:
        assert_that(line_range.from_the_cursor).is_equal_to(["+2", line_range.listed])

    def test_should_open_the_file_at_the_first_line_when_follow_selection_names_a_path_with_a_range_of_lines(
        self, line_range: LineRange
    ) -> None:
        assert_that(line_range.selected).is_equal_to(["+2", line_range.listed])

    def test_should_leave_out_the_brackets_and_the_full_stop_when_follow_cursor_is_on_a_range_of_lines_inside_them(
        self, line_range: LineRange
    ) -> None:
        assert_that(line_range.in_brackets).is_equal_to(["+2", line_range.listed])

    def test_should_name_the_text_as_written_when_follow_selection_ends_in_a_number_and_a_dash(
        self, line_range: LineRange
    ) -> None:
        assert_that(line_range.open_ended).contains(f"{NOTHING_AT} {LISTED}:2-")

    def test_should_name_the_text_as_written_when_follow_selection_ends_in_three_numbers_between_dashes(
        self, line_range: LineRange
    ) -> None:
        assert_that(line_range.three_numbers).contains(f"{NOTHING_AT} {LISTED}:1-2-3")

    def test_should_name_the_text_as_written_when_follow_selection_has_a_range_of_lines_before_another_number(
        self, line_range: LineRange
    ) -> None:
        assert_that(line_range.not_last).contains(f"{NOTHING_AT} {LINE_RANGE}:7")


@dataclass(frozen=True)
class DiffPaths:
    listed: str
    in_a_folder_a: str
    b_and_a_dot: str
    gone: str
    other_prefix: str
    twice: str
    after_b: list[str]
    after_a: list[str]
    at_a_line: list[str]
    selected: list[str]
    real_folder: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAPathInAGitDiff:
    @pytest.fixture(scope="class")
    @classmethod
    def diff_paths(cls, server: TmuxServer, screen: Screen) -> DiffPaths:
        for name in (LISTED, BOTH_SIDES, f"a/{BOTH_SIDES}"):
            written(server.work, name)
        other_prefix = f"i/{LISTED}"
        twice = f"a/b/{LISTED}"
        return DiffPaths(
            listed=resolved(str(server.work / LISTED)),
            in_a_folder_a=resolved(str(server.work / "a" / BOTH_SIDES)),
            b_and_a_dot=said_from_the_cursor(server, screen, "see b/. here", "b/", f"{NOTHING_AT} b/"),
            gone=said_from_the_cursor(server, screen, "--- a/gone.txt", "a/", f"{NOTHING_AT} a/gone.txt"),
            other_prefix=shown_after_following(server, screen, other_prefix, other_prefix),
            twice=shown_after_following(server, screen, twice, twice),
            after_b=edited_from_the_cursor(server, screen, f"+++ b/{LISTED}", "b/"),
            after_a=edited_from_the_cursor(server, screen, f"--- a/{LISTED}", "a/"),
            at_a_line=edited_from_the_cursor(server, screen, f"see b/{LISTED}:2 here", "b/"),
            selected=edited_by_selecting(server, screen, f"a/{LISTED}"),
            real_folder=edited_from_the_cursor(server, screen, f"--- a/{BOTH_SIDES}", "a/"),
        )

    def test_should_open_the_file_when_follow_cursor_is_on_the_new_path_of_a_git_diff(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.after_b).is_equal_to([diff_paths.listed])

    def test_should_open_the_file_when_follow_cursor_is_on_the_old_path_of_a_git_diff(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.after_a).is_equal_to([diff_paths.listed])

    def test_should_open_the_file_at_the_line_when_follow_cursor_is_on_a_path_of_a_git_diff_with_a_line_after_it(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.at_a_line).is_equal_to(["+2", diff_paths.listed])

    def test_should_open_the_file_when_follow_selection_is_a_path_of_a_git_diff(self, diff_paths: DiffPaths) -> None:
        assert_that(diff_paths.selected).is_equal_to([diff_paths.listed])

    def test_should_open_the_file_in_the_folder_a_when_follow_cursor_is_on_a_path_that_a_real_folder_a_starts(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.real_folder).is_equal_to([diff_paths.in_a_folder_a])

    def test_should_name_the_path_as_written_when_follow_cursor_is_on_the_old_path_of_a_file_that_is_gone(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.gone).contains(f"{NOTHING_AT} a/gone.txt")

    def test_should_leave_out_only_a_or_b_when_follow_selection_is_a_path_behind_another_letter(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.other_prefix).contains(f"{NOTHING_AT} i/{LISTED}")

    def test_should_leave_out_a_or_b_once_when_follow_selection_is_a_path_behind_both(
        self, diff_paths: DiffPaths
    ) -> None:
        assert_that(diff_paths.twice).contains(f"{NOTHING_AT} a/b/{LISTED}")

    def test_should_open_nothing_when_follow_cursor_is_on_b_and_a_dot(self, diff_paths: DiffPaths) -> None:
        assert_that(diff_paths.b_and_a_dot).contains(f"{NOTHING_AT} b/")


@dataclass(frozen=True)
class DiffFromInside:
    top: str
    inside: str
    at_the_top: list[str]
    asked_for_the_top: int
    nearer: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAPathInAGitDiffFromInsideItsRepository:
    @pytest.fixture(scope="class")
    @classmethod
    def from_inside(cls, server: TmuxServer, screen: Screen) -> DiffFromInside:
        top = server.work / PROJECT
        inside = top / "src"
        for folder, name in ((top, TOP_ONLY), (top, BOTH_SIDES), (inside, BOTH_SIDES)):
            written(folder, name)
        git_run(top, "init", "-q")
        trace = server.work / "git.trace"
        server.tmux("set-environment", "-g", "GIT_TRACE", str(trace))
        at_the_top = edited_from_the_cursor(server, screen, f"+++ b/{TOP_ONLY}", "b/", inside)
        asked = roots_asked(trace)
        nearer = edited_from_the_cursor(server, screen, f"+++ b/{BOTH_SIDES}", "b/", inside)
        return DiffFromInside(resolved(str(top)), resolved(str(inside)), at_the_top, asked, nearer)

    def test_should_open_the_file_at_the_top_when_follow_cursor_is_on_a_path_of_a_git_diff_from_a_folder_below_it(
        self, from_inside: DiffFromInside
    ) -> None:
        assert_that(from_inside.at_the_top).is_equal_to([f"{from_inside.top}/{TOP_ONLY}"])

    def test_should_ask_git_for_the_top_once_when_follow_cursor_is_on_a_path_of_a_git_diff_found_at_the_top(
        self, from_inside: DiffFromInside
    ) -> None:
        assert_that(from_inside.asked_for_the_top).is_equal_to(1)

    def test_should_open_the_file_below_the_pane_folder_when_follow_cursor_is_on_a_path_of_a_git_diff_found_in_both(
        self, from_inside: DiffFromInside
    ) -> None:
        assert_that(from_inside.nearer).is_equal_to([f"{from_inside.inside}/{BOTH_SIDES}"])


def said_after_selecting(server: TmuxServer, screen: Screen, text: str, message: str) -> str:
    follow_selection(server, screen, text)
    return screen.wait_for_text(message, WAIT_TIMEOUT)


@dataclass(frozen=True)
class AfterAnEqualsSign:
    on_the_address: list[str]
    on_the_name: str
    selected: str
    www: list[str]
    foreign: str
    before_the_brackets: list[str]
    inside_the_brackets: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowALinkAfterAnEqualsSign:
    @pytest.fixture(scope="class")
    @classmethod
    def after_an_equals_sign(cls, server: TmuxServer, screen: Screen) -> AfterAnEqualsSign:
        selected = shown_after_following(server, screen, DOCS_WORD, DOCS_WORD)
        on_the_address = opened_from_the_cursor(server, screen, DOCS_LINE, "example")
        foreign = said_from_the_cursor(server, screen, FOREIGN_AFTER_A_KEY, "host", NOT_FOLLOWING_FTP)
        return AfterAnEqualsSign(
            on_the_address=on_the_address,
            on_the_name=said_from_the_cursor(server, screen, DOCS_LINE, "DOCS", f"{NOTHING_AT} {DOCS_WORD}"),
            selected=selected,
            www=opened_from_the_cursor(server, screen, "site=www.example.com", "example"),
            foreign=foreign,
            before_the_brackets=opened_from_the_cursor(server, screen, ARTICLE_AFTER_A_KEY, "wiki/"),
            inside_the_brackets=said_from_the_cursor(
                server, screen, ARTICLE_AFTER_A_KEY, "software", f"{NOTHING_AT} {ARTICLE_AFTER_A_KEY}"
            ),
        )

    def test_should_open_the_address_when_follow_cursor_is_on_a_link_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.on_the_address).is_equal_to([URL])

    def test_should_name_the_whole_word_when_follow_cursor_is_on_the_name_in_front_of_a_link_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.on_the_name).contains(f"{NOTHING_AT} {DOCS_WORD}")

    def test_should_follow_the_text_as_written_when_follow_selection_holds_a_link_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.selected).contains(f"{NOTHING_AT} {DOCS_WORD}")

    def test_should_open_the_address_when_follow_cursor_is_on_a_name_starting_with_www_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.www).is_equal_to(["https://www.example.com"])

    def test_should_name_the_scheme_of_the_link_when_follow_cursor_is_on_a_link_of_another_kind_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.foreign).contains(NOT_FOLLOWING_FTP)

    def test_should_open_the_whole_address_when_follow_cursor_is_before_the_brackets_of_a_link_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.before_the_brackets).is_equal_to([ARTICLE])

    def test_should_name_the_whole_word_when_follow_cursor_is_inside_the_brackets_of_a_link_after_an_equals_sign(
        self, after_an_equals_sign: AfterAnEqualsSign
    ) -> None:
        assert_that(after_an_equals_sign.inside_the_brackets).contains(f"{NOTHING_AT} {ARTICLE_AFTER_A_KEY}")


@dataclass(frozen=True)
class InsideAWord:
    listed: str
    in_brackets: list[str]
    at_a_line: list[str]
    after_an_option: list[str]
    in_quotes: list[str]
    in_json: list[str]
    address_in_json: list[str]
    on_the_closing_quote: list[str]
    on_the_name: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAPathInsideAWord:
    @pytest.fixture(scope="class")
    @classmethod
    def inside_a_word(cls, server: TmuxServer, screen: Screen) -> InsideAWord:
        listed = written(server.work, LISTED)
        return InsideAWord(
            listed=resolved(str(listed)),
            in_brackets=edited_from_the_cursor(server, screen, READ_LINE, "todo"),
            at_a_line=edited_from_the_cursor(server, screen, f"Read({LISTED}:2)", "todo"),
            after_an_option=edited_from_the_cursor(server, screen, f"--file={LISTED}", "todo"),
            in_quotes=edited_from_the_cursor(server, screen, f'"path":"{LISTED}",', "todo"),
            in_json=edited_from_the_cursor(server, screen, JSON_LINE, "todo"),
            address_in_json=opened_from_the_cursor(server, screen, JSON_LINE, "example"),
            on_the_closing_quote=opened_from_the_cursor(server, screen, JSON_LINE, '"}'),
            on_the_name=said_from_the_cursor(server, screen, READ_LINE, "Read", f"{NOTHING_AT} {READ_WORD}"),
        )

    def test_should_open_the_file_when_follow_cursor_is_on_a_path_in_brackets_after_a_name(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.in_brackets).is_equal_to([inside_a_word.listed])

    def test_should_open_the_file_at_its_line_when_follow_cursor_is_on_a_path_and_line_in_brackets_after_a_name(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.at_a_line).is_equal_to(["+2", inside_a_word.listed])

    def test_should_open_the_file_when_follow_cursor_is_on_a_path_after_an_option_and_an_equals_sign(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.after_an_option).is_equal_to([inside_a_word.listed])

    def test_should_open_the_file_when_follow_cursor_is_on_a_path_in_quotes_after_a_key(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.in_quotes).is_equal_to([inside_a_word.listed])

    def test_should_open_the_file_when_follow_cursor_is_on_a_path_in_a_json_line_that_also_holds_a_link(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.in_json).is_equal_to([inside_a_word.listed])

    def test_should_open_the_address_when_follow_cursor_is_on_a_link_in_a_json_line_that_also_holds_a_path(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.address_in_json).is_equal_to([URL])

    def test_should_open_the_address_when_follow_cursor_is_on_the_quote_that_closes_a_link_in_a_json_line(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.on_the_closing_quote).is_equal_to([URL])

    def test_should_name_the_whole_word_when_follow_cursor_is_on_the_name_in_front_of_a_path_in_brackets(
        self, inside_a_word: InsideAWord
    ) -> None:
        assert_that(inside_a_word.on_the_name).contains(f"{NOTHING_AT} {READ_WORD}")


@dataclass(frozen=True)
class InCapitals:
    listed: str
    from_the_cursor: list[str]
    selected: list[str]
    behind_a_hyperlink: list[str]
    by_link: list[str]
    file_selected: list[str]
    file_by_link: list[str]


@pytest.mark.server_settings(VI_KEYS)
class TestFollowALinkWhoseSchemeIsInCapitals:
    @pytest.fixture(scope="class")
    @classmethod
    def in_capitals(cls, server: TmuxServer, screen: Screen) -> InCapitals:
        listed = written(server.work, LISTED)
        return InCapitals(
            listed=resolved(str(listed)),
            from_the_cursor=opened_from_the_cursor(server, screen, f"see {CAPITAL_LINK} here", "EXAMPLE"),
            selected=opened_by_following(server, screen, MIXED_CASE_WWW),
            behind_a_hyperlink=opened_from_a_hyperlink(server, screen, CAPITAL_MAIL),
            by_link=opened_by_link(server, screen, MIXED_CASE_LINK),
            file_selected=edited_by_selecting(server, screen, f"FILE://{listed}"),
            file_by_link=edited_by_link(server, screen, f"File://localhost{listed}"),
        )

    def test_should_open_the_link_as_written_when_follow_cursor_is_on_a_link_whose_scheme_is_in_capitals(
        self, in_capitals: InCapitals
    ) -> None:
        assert_that(in_capitals.from_the_cursor).is_equal_to([CAPITAL_LINK])

    def test_should_open_the_address_as_written_when_follow_selection_starts_with_www_in_mixed_case(
        self, in_capitals: InCapitals
    ) -> None:
        assert_that(in_capitals.selected).is_equal_to([f"https://{MIXED_CASE_WWW}"])

    def test_should_open_the_mail_link_when_follow_cursor_is_on_a_hyperlink_to_one_written_in_capitals(
        self, in_capitals: InCapitals
    ) -> None:
        assert_that(in_capitals.behind_a_hyperlink).is_equal_to([CAPITAL_MAIL])

    def test_should_open_the_link_as_written_when_follow_link_names_one_whose_scheme_starts_with_a_capital(
        self, in_capitals: InCapitals
    ) -> None:
        assert_that(in_capitals.by_link).is_equal_to([MIXED_CASE_LINK])

    def test_should_open_the_file_when_follow_selection_is_a_file_link_written_in_capitals(
        self, in_capitals: InCapitals
    ) -> None:
        assert_that(in_capitals.file_selected).is_equal_to([in_capitals.listed])

    def test_should_open_the_file_when_follow_link_names_a_file_link_on_localhost_starting_with_a_capital(
        self, in_capitals: InCapitals
    ) -> None:
        assert_that(in_capitals.file_by_link).is_equal_to([in_capitals.listed])


@dataclass(frozen=True)
class OtherKinds:
    listed: str
    source: str
    hit_on_a_comment: list[str]
    hit_on_an_address: list[str]
    real_scheme: str
    scheme_with_symbols: str
    no_scheme: str


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowALinkOfAnotherKind:
    @pytest.fixture(scope="class")
    @classmethod
    def other_kinds(cls, server: TmuxServer, screen: Screen) -> OtherKinds:
        listed = written(server.work, LISTED)
        source = written(server.work, COMMENTED_SOURCE)
        return OtherKinds(
            listed=resolved(str(listed)),
            source=resolved(str(source)),
            hit_on_a_comment=edited_from_the_cursor(server, screen, f"{COMMENTED_SOURCE}:12://comment", "comment"),
            hit_on_an_address=edited_from_the_cursor(server, screen, f"{LISTED}:2:https://example.com/x", "example"),
            real_scheme=said_from_the_cursor(
                server, screen, f"see {SSH_LINK} now", "example", f"Not following ssh links: {SSH_LINK}"
            ),
            scheme_with_symbols=said_after_selecting(
                server, screen, SYMBOLS_SCHEME_LINK, f"Not following git+https links: {SYMBOLS_SCHEME_LINK}"
            ),
            no_scheme=shown_after_following(server, screen, NO_SCHEME, NO_SCHEME),
        )

    def test_should_open_the_file_at_the_line_when_follow_cursor_is_on_a_grep_hit_whose_text_starts_with_two_slashes(
        self, other_kinds: OtherKinds
    ) -> None:
        assert_that(other_kinds.hit_on_a_comment).is_equal_to(["+12", other_kinds.source])

    def test_should_open_the_file_at_the_line_when_follow_cursor_is_on_the_address_in_a_grep_hit(
        self, other_kinds: OtherKinds
    ) -> None:
        assert_that(other_kinds.hit_on_an_address).is_equal_to(["+2", other_kinds.listed])

    def test_should_name_the_scheme_when_follow_cursor_is_on_a_link_of_another_kind(
        self, other_kinds: OtherKinds
    ) -> None:
        assert_that(other_kinds.real_scheme).contains(f"Not following ssh links: {SSH_LINK}")

    def test_should_name_the_whole_scheme_when_follow_selection_is_a_link_whose_scheme_holds_a_plus(
        self, other_kinds: OtherKinds
    ) -> None:
        assert_that(other_kinds.scheme_with_symbols).contains(f"Not following git+https links: {SYMBOLS_SCHEME_LINK}")

    def test_should_read_the_text_as_a_path_when_follow_selection_has_no_scheme_in_front_of_its_slashes(
        self, other_kinds: OtherKinds
    ) -> None:
        assert_that(other_kinds.no_scheme).contains(f"{NOTHING_AT} {NO_SCHEME}")


@dataclass(frozen=True)
class Withheld:
    file: str
    opened: list[str]
    shown: str
    selected: list[str]


@pytest.mark.server_settings(LONG_MESSAGES)
class TestFollowALinkToAPackage:
    @pytest.fixture(scope="class")
    @classmethod
    def withheld(cls, server: TmuxServer, screen: Screen) -> Withheld:
        package = downloaded(server, PACKAGE_NAME, PACKAGE)
        opened = opened_by_link(server, screen, package)
        shown = screen.wait_for_text(WITHHELD_PACKAGE, WAIT_TIMEOUT)
        return Withheld(str(package), opened, shown, opened_by_selection(server, screen, package))

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_names_a_file_that_is_not_media(
        self, withheld: Withheld
    ) -> None:
        assert_that(withheld.opened).is_empty()

    def test_should_name_the_file_it_leaves_unopened_when_follow_link_names_a_file_that_is_not_media(
        self, withheld: Withheld
    ) -> None:
        assert_that(withheld.shown).contains(WITHHELD_PACKAGE)

    def test_should_hand_the_file_to_the_opener_when_follow_selection_names_a_file_that_is_not_media(
        self, withheld: Withheld
    ) -> None:
        assert_that(withheld.selected).is_equal_to([withheld.file])


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowAHyperlinkToAPackageFromTheCursor:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> list[str]:
        package = downloaded(server, PACKAGE_NAME, PACKAGE)
        pane = screen.shown_pane
        show_hyperlink(server, pane, server.work, f"file://{package}")
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, LINKED)
        screen.send(FOLLOW_KEY)
        screen.wait_for_text(WITHHELD_PACKAGE, WAIT_TIMEOUT)
        return server.opened()

    def test_should_not_hand_the_file_to_the_opener_when_follow_cursor_is_on_a_hyperlink_to_a_file_that_is_not_media(
        self, opened: list[str]
    ) -> None:
        assert_that(opened).is_empty()


class TestFollowALinkToAnArchiveBehindAPictureHeader:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> list[str]:
        return opened_by_link(server, screen, downloaded(server, "payload.jar", behind_a_picture()))

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_names_a_picture_with_another_extension(
        self, opened: list[str]
    ) -> None:
        assert_that(opened).is_empty()


class TestFollowALinkToAPackageNamedAsAPicture:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> list[str]:
        return opened_by_link(server, screen, downloaded(server, "holiday.png", PACKAGE))

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_names_a_package_named_as_a_picture(
        self, opened: list[str]
    ) -> None:
        assert_that(opened).is_empty()


@dataclass(frozen=True)
class Pictures:
    named: str
    named_opened: list[str]
    capitals: str
    capitals_opened: list[str]


@needs_file
class TestFollowALinkToAPicture:
    @pytest.fixture(scope="class")
    @classmethod
    def pictures(cls, server: TmuxServer, screen: Screen) -> Pictures:
        named = downloaded(server, "shot.png", PICTURE)
        capitals = downloaded(server, "PHOTO.PNG", PICTURE)
        return Pictures(
            str(named),
            opened_by_link(server, screen, named),
            str(capitals),
            opened_by_link(server, screen, capitals),
        )

    def test_should_hand_the_file_to_the_opener_when_follow_link_names_a_picture_named_as_one(
        self, pictures: Pictures
    ) -> None:
        assert_that(pictures.named_opened).is_equal_to([pictures.named])

    def test_should_hand_the_file_to_the_opener_when_follow_link_names_a_picture_with_its_extension_in_capitals(
        self, pictures: Pictures
    ) -> None:
        assert_that(pictures.capitals_opened).is_equal_to([pictures.capitals])


@pytest.mark.server_without("file")
class TestFollowALinkToAPictureWithoutFile:
    @pytest.fixture(scope="class")
    @classmethod
    def opened(cls, server: TmuxServer, screen: Screen) -> list[str]:
        return opened_by_link(server, screen, downloaded(server, "shot.png", PICTURE))

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_names_a_picture_and_file_is_missing(
        self, opened: list[str]
    ) -> None:
        assert_that(opened).is_empty()


@dataclass(frozen=True)
class Attachments:
    attachment: str
    opened: list[str]
    left_through_dots: list[str]
    left_through_a_linked_folder: list[str]
    left_through_a_linked_file: list[str]
    shortcut: str
    reached_through_a_linked_folder: list[str]


class TestFollowALinkToAFileInTheNotes:
    @pytest.fixture(scope="class")
    @classmethod
    def attachments(cls, server: TmuxServer, screen: Screen) -> Attachments:
        notes = server.home / "Notes"
        server.tmux("set-option", "-g", NOTES_DIR, str(notes))
        attachment = notes / "Attachments" / "drawing.sketch"
        attachment.parent.mkdir(parents=True)
        attachment.write_bytes(PACKAGE)
        package = downloaded(server, PACKAGE_NAME, PACKAGE)
        (notes / "outside").symlink_to(package.parent)
        (notes / "linked.pkg").symlink_to(package)
        shortcut = server.home / "shortcut"
        shortcut.symlink_to(attachment.parent)
        return Attachments(
            str(attachment),
            opened_by_link(server, screen, attachment),
            opened_by_link(server, screen, notes / ".." / "Downloads" / PACKAGE_NAME),
            opened_by_link(server, screen, notes / "outside" / PACKAGE_NAME),
            opened_by_link(server, screen, notes / "linked.pkg"),
            str(shortcut / attachment.name),
            opened_by_link(server, screen, shortcut / attachment.name),
        )

    def test_should_hand_the_file_to_the_opener_when_follow_link_names_a_file_in_the_notes_that_is_not_media(
        self, attachments: Attachments
    ) -> None:
        assert_that(attachments.opened).is_equal_to([attachments.attachment])

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_leaves_the_notes_through_two_dots(
        self, attachments: Attachments
    ) -> None:
        assert_that(attachments.left_through_dots).is_empty()

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_leaves_the_notes_through_a_linked_folder(
        self, attachments: Attachments
    ) -> None:
        assert_that(attachments.left_through_a_linked_folder).is_empty()

    def test_should_not_hand_the_file_to_the_opener_when_follow_link_names_a_link_in_the_notes_to_a_file_elsewhere(
        self, attachments: Attachments
    ) -> None:
        assert_that(attachments.left_through_a_linked_file).is_empty()

    def test_should_hand_the_file_to_the_opener_when_follow_link_reaches_the_notes_through_a_linked_folder(
        self, attachments: Attachments
    ) -> None:
        assert_that(attachments.reached_through_a_linked_folder).is_equal_to([attachments.shortcut])


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowNothing:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        show_line(server, screen.shown_pane, server.work, "a line above the cursor")
        screen.send(FOLLOW_KEY)
        return screen.wait_for_text(NOTHING, WAIT_TIMEOUT)

    def test_should_say_there_is_nothing_to_follow_when_follow_cursor_is_on_a_blank(self, shown: str) -> None:
        assert_that(shown).contains(NOTHING)


def times_said(server: TmuxServer, message: str) -> int:
    return server.tmux("show-messages").count(message)


def said_again(server: TmuxServer, message: str, already: int) -> bool:
    return server.wait_until(lambda: times_said(server, message) > already, WAIT_TIMEOUT)


def nothing_to_follow_in_selecting(server: TmuxServer, screen: Screen, text: str) -> bool:
    already = times_said(server, NOTHING)
    follow_selection(server, screen, text)
    return said_again(server, NOTHING, already)


@dataclass(frozen=True)
class PunctuationAlone:
    on_the_dots: bool
    two_dots: bool
    one_dot: bool
    punctuation: bool
    parent: str
    windows: list[str]


@pytest.mark.server_settings(VI_KEYS, LONG_MESSAGES)
class TestFollowPunctuationAlone:
    @pytest.fixture(scope="class")
    @classmethod
    def alone(cls, server: TmuxServer, screen: Screen) -> PunctuationAlone:
        already = times_said(server, NOTHING)
        follow_from_the_cursor(server, screen, DOTS_LINE, "...")
        on_the_dots = said_again(server, NOTHING, already)
        two_dots = nothing_to_follow_in_selecting(server, screen, "..")
        one_dot = nothing_to_follow_in_selecting(server, screen, ".")
        punctuation = nothing_to_follow_in_selecting(server, screen, ".,;:!?")
        follow_link(server, screen, "..")
        server.wait_until(lambda: len(window_paths(server)) == 2, WAIT_TIMEOUT)
        return PunctuationAlone(
            on_the_dots, two_dots, one_dot, punctuation, resolved(str(server.work.parent)), window_paths(server)
        )

    def test_should_say_there_is_nothing_to_follow_when_follow_cursor_is_on_dots_between_words(
        self, alone: PunctuationAlone
    ) -> None:
        assert_that(alone.on_the_dots).is_true()

    def test_should_say_there_is_nothing_to_follow_when_follow_selection_is_two_dots(
        self, alone: PunctuationAlone
    ) -> None:
        assert_that(alone.two_dots).is_true()

    def test_should_say_there_is_nothing_to_follow_when_follow_selection_is_one_dot(
        self, alone: PunctuationAlone
    ) -> None:
        assert_that(alone.one_dot).is_true()

    def test_should_say_there_is_nothing_to_follow_when_follow_selection_is_only_punctuation(
        self, alone: PunctuationAlone
    ) -> None:
        assert_that(alone.punctuation).is_true()

    def test_should_open_a_window_in_the_folder_above_when_follow_link_names_two_dots(
        self, alone: PunctuationAlone
    ) -> None:
        assert_that(alone.windows).contains(alone.parent)


def shown_after_following(server: TmuxServer, screen: Screen, text: str, shown: str) -> str:
    follow_selection(server, screen, text)
    return screen.wait_for_text(f"{NOTHING_AT} {shown}", WAIT_TIMEOUT)


@dataclass(frozen=True)
class HardToShow:
    styled: str
    two_hashes: str
    unclosed_style: str
    not_utf_8: str


@pytest.mark.server_settings(LONG_MESSAGES)
class TestFollowNothingAtNamesHardToShow:
    @pytest.fixture(scope="class")
    @classmethod
    def hard_to_show(cls, server: TmuxServer, screen: Screen) -> HardToShow:
        return HardToShow(
            shown_after_following(server, screen, STYLED_NAME, STYLED_NAME),
            shown_after_following(server, screen, TWO_HASHES_NAME, TWO_HASHES_NAME),
            shown_after_following(server, screen, UNCLOSED_STYLE_NAME, UNCLOSED_STYLE_NAME),
            shown_after_following(server, screen, NOT_UTF_8_LINK, NOT_UTF_8_SHOWN),
        )

    def test_should_show_the_name_as_written_when_follow_selection_finds_nothing_at_a_name_holding_style_markup(
        self, hard_to_show: HardToShow
    ) -> None:
        assert_that(hard_to_show.styled).contains(f"{NOTHING_AT} {STYLED_NAME}")

    def test_should_show_both_hashes_when_follow_selection_finds_nothing_at_a_name_holding_two_hashes(
        self, hard_to_show: HardToShow
    ) -> None:
        assert_that(hard_to_show.two_hashes).contains(f"{NOTHING_AT} {TWO_HASHES_NAME}")

    def test_should_show_the_message_when_follow_selection_finds_nothing_at_a_name_holding_an_unclosed_style(
        self, hard_to_show: HardToShow
    ) -> None:
        assert_that(hard_to_show.unclosed_style).contains(f"{NOTHING_AT} {UNCLOSED_STYLE_NAME}")

    def test_should_show_the_message_when_follow_selection_finds_nothing_at_a_file_link_naming_a_byte_that_is_not_utf_8(
        self, hard_to_show: HardToShow
    ) -> None:
        assert_that(hard_to_show.not_utf_8).contains(f"{NOTHING_AT} {NOT_UTF_8_SHOWN}")


class TestFollowAFileNamedWithTwoHashes:
    @pytest.fixture(scope="class")
    @classmethod
    def border(cls, server: TmuxServer, screen: Screen) -> str:
        file = server.work / "project" / TWO_HASHES_FILE
        file.parent.mkdir(parents=True)
        file.write_text("text\n", encoding="utf-8")
        server.hold_editor()
        follow_selection(server, screen, str(file))
        editor_pane(server)
        return screen.wait_for_text(f"/{TWO_HASHES_FILE} ", WAIT_TIMEOUT)

    def test_should_title_the_editor_with_both_hashes_when_follow_selection_opens_a_file_named_with_two_hashes(
        self, border: str
    ) -> None:
        assert_that(border).contains(f"/{TWO_HASHES_FILE} ")


@dataclass(frozen=True)
class Clicked:
    opened: list[str]
    remembered: str


class TestFollowALinkHandedOverWithTheFolderByABindingFromBeforeTheUpgrade:
    @pytest.fixture(scope="class")
    @classmethod
    def clicked(cls, server: TmuxServer, screen: Screen) -> Clicked:
        server.set_clock(STOPPED_CLOCK)
        pane = screen.shown_pane
        command = shlex.join([str(plugin.tool_path("follow")), "link", "", pane, str(server.work), LINK])
        server.tmux("run-shell", command)
        server.tmux("run-shell", command)
        return Clicked(server.opened(), server.display(LINK_OPTION, pane))

    def test_should_open_the_link_once_when_tamed_follow_link_holds_it_from_the_same_second(
        self, clicked: Clicked
    ) -> None:
        assert_that(clicked.opened).is_equal_to([LINK])

    def test_should_remember_the_link_and_its_second_when_follow_link_opens_it(self, clicked: Clicked) -> None:
        assert_that(clicked.remembered).is_equal_to(f"{STOPPED_CLOCK} {LINK}")


@dataclass(frozen=True)
class Backslashed:
    edit: list[str]
    file: str
    opened: str


@pytest.mark.server_settings(VI_KEYS, MOUSE)
class TestFollowAHyperlinkHoldingABackslash:
    @pytest.fixture(scope="class")
    @classmethod
    def backslashed(cls, server: TmuxServer, screen: Screen) -> Backslashed:
        file = server.work / BACKSLASHED_FILE
        file.write_text("text\n", encoding="utf-8")
        pane = screen.shown_pane
        show_hyperlink(server, pane, server.work, BACKSLASHED_LINK, CLICKED)
        screen.click(CLICKED)
        opened = first_opened(server)
        show_hyperlink(server, pane, server.work, BACKSLASHED_FILE)
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, LINKED)
        screen.send(FOLLOW_KEY)
        return Backslashed([resolved(path) for path in first_edit(server)[1:]], resolved(str(file)), opened)

    def test_should_open_the_file_named_with_one_backslash_when_follow_cursor_is_on_a_hyperlink_holding_one(
        self, backslashed: Backslashed
    ) -> None:
        assert_that(backslashed.edit).is_equal_to([backslashed.file])

    def test_should_open_the_link_with_one_backslash_when_follow_link_is_clicked_on_a_hyperlink_holding_one(
        self, backslashed: Backslashed
    ) -> None:
        assert_that(backslashed.opened).is_equal_to(BACKSLASHED_LINK)


class TestFollowASelectionHoldingTwoBackslashes:
    @pytest.fixture(scope="class")
    @classmethod
    def edited(cls, server: TmuxServer, screen: Screen) -> Edited:
        file = server.work / TWO_BACKSLASHES_FILE
        file.write_text("text\n", encoding="utf-8")
        follow_selection(server, screen, str(file))
        return Edited(first_edit(server)[1:], str(file))

    def test_should_open_the_file_named_with_both_backslashes_when_follow_selection_names_it(
        self, edited: Edited
    ) -> None:
        assert_that(edited.edit).is_equal_to([edited.file])


@dataclass(frozen=True)
class Exited:
    current_folder: str
    opened: str
    edit: list[str]
    file: str


@pytest.mark.server_settings(VI_KEYS, MOUSE, REMAIN)
class TestFollowInAPaneWhoseProgramHasExited:
    @pytest.fixture(scope="class")
    @classmethod
    def exited(cls, server: TmuxServer, screen: Screen) -> Exited:
        folder = server.work / "project"
        target = folder / "docs" / "todo.md"
        target.parent.mkdir(parents=True)
        target.write_text("one\n", encoding="utf-8")
        pane = screen.shown_pane
        lines = f"printf '%s\\n' 'open docs/todo.md now'; {printed_hyperlink(URL, LINKED)}"
        run_in_pane(server, pane, folder, lines, f"see {LINKED} here")
        server.wait_until(lambda: server.display("#{pane_dead}", pane) == "1", WAIT_TIMEOUT)
        current_folder = server.display("#{pane_current_path}", pane)
        screen.click(LINKED)
        opened = first_opened(server)
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, "todo.md")
        screen.send(FOLLOW_KEY)
        edit = [resolved(path) for path in first_edit(server)[1:]]
        return Exited(current_folder, opened, edit, resolved(str(target)))

    def test_should_report_no_current_folder_when_the_program_of_the_pane_has_exited(self, exited: Exited) -> None:
        assert_that(exited.current_folder).is_empty()

    def test_should_open_the_link_when_follow_link_is_clicked_in_a_pane_whose_program_has_exited(
        self, exited: Exited
    ) -> None:
        assert_that(exited.opened).is_equal_to(URL)

    def test_should_open_a_relative_path_from_the_start_folder_when_follow_cursor_is_in_a_pane_whose_program_has_exited(
        self, exited: Exited
    ) -> None:
        assert_that(exited.edit).is_equal_to([exited.file])


@pytest.mark.server_settings(MOUSE)
class TestFollowAClickedLinkStartingWithAZero:
    @pytest.fixture(scope="class")
    @classmethod
    def edited(cls, server: TmuxServer, screen: Screen) -> Edited:
        return click_a_link_to_a_file(server, screen, ZERO_FILE)

    def test_should_open_the_file_when_follow_link_is_clicked_on_a_target_starting_with_a_zero(
        self, edited: Edited
    ) -> None:
        assert_that(edited.edit).is_equal_to([edited.file])


@pytest.mark.server_settings(MOUSE)
class TestFollowAClickedLinkStartingWithATildeAndAName:
    @pytest.fixture(scope="class")
    @classmethod
    def edited(cls, server: TmuxServer, screen: Screen) -> Edited:
        return click_a_link_to_a_file(server, screen, TILDE_FILE)

    def test_should_open_the_file_in_the_pane_folder_when_follow_link_is_clicked_on_a_target_starting_with_a_tilde(
        self, edited: Edited
    ) -> None:
        assert_that(edited.edit).is_equal_to([edited.file])


@dataclass(frozen=True)
class DoubleClicked:
    opened: list[str]
    remembered: str


@pytest.mark.server_stubs(SLOW_FOLLOW)
@pytest.mark.server_settings(MOUSE)
class TestFollowADoubleClickedLinkWhileTmuxAnswersSlowly:
    @pytest.fixture(scope="class")
    @classmethod
    def double_clicked(cls, server: TmuxServer, screen: Screen) -> DoubleClicked:
        pane = screen.shown_pane
        show_hyperlink(server, pane, server.work, LINK)
        screen.click(LINKED, clicks=2)
        first_opened(server)
        server.wait_until(lambda: len(server.opened()) > 1, SECOND_HELPER_WAIT)
        return DoubleClicked(server.opened(), server.display(LINK_OPTION, pane))

    def test_should_open_the_link_once_when_follow_link_is_double_clicked_while_tmux_answers_slowly(
        self, double_clicked: DoubleClicked
    ) -> None:
        assert_that(double_clicked.opened).is_equal_to([LINK])

    def test_should_keep_the_second_and_the_link_in_tamed_follow_link_when_follow_link_is_double_clicked(
        self, double_clicked: DoubleClicked
    ) -> None:
        assert_that(double_clicked.remembered).matches(rf"^\d+ {re.escape(LINK)}$")


@dataclass(frozen=True)
class PressedTwice:
    said_after_copy_mode: int
    refused_after_copy_mode: bool
    opened: list[str]
    said: int


@pytest.mark.server_settings(VI_KEYS)
class TestFollowTheCursorPressedTwice:
    @pytest.fixture(scope="class")
    @classmethod
    def pressed_twice(cls, server: TmuxServer, screen: Screen) -> PressedTwice:
        pane = screen.shown_pane
        follow_the_link_under_the_cursor(server, screen)
        first_opened(server)
        server.wait_until(lambda: server.display(IN_MODE, pane) == "0", WAIT_TIMEOUT)
        cursor = shlex.join([str(plugin.tool_path("follow")), "cursor", screen.client, pane])
        server.run("run-shell", cursor, check=False)
        said_after_copy_mode = times_said(server, NOTHING)
        refused_after_copy_mode = NOT_IN_A_MODE in server.tmux("show-messages")
        already = len(server.opened())
        server.tmux("copy-mode", "-t", pane)
        put_cursor_on(server, pane, URL)
        screen.send(FOLLOW_KEY, FOLLOW_KEY)
        server.wait_until(lambda: len(server.opened()) > already, WAIT_TIMEOUT)
        server.wait_until(
            lambda: len(server.opened()) > already + 1 or times_said(server, NOTHING) > said_after_copy_mode,
            SECOND_HELPER_WAIT,
        )
        return PressedTwice(
            said_after_copy_mode, refused_after_copy_mode, server.opened()[already:], times_said(server, NOTHING)
        )

    def test_should_say_nothing_when_follow_cursor_runs_after_the_pane_has_left_copy_mode(
        self, pressed_twice: PressedTwice
    ) -> None:
        assert_that(pressed_twice.said_after_copy_mode).is_equal_to(0)

    def test_should_send_no_keys_when_follow_cursor_runs_after_the_pane_has_left_copy_mode(
        self, pressed_twice: PressedTwice
    ) -> None:
        assert_that(pressed_twice.refused_after_copy_mode).is_false()

    def test_should_open_the_link_once_when_follow_cursor_is_pressed_twice_in_a_row(
        self, pressed_twice: PressedTwice
    ) -> None:
        assert_that(pressed_twice.opened).is_equal_to([URL])

    def test_should_say_nothing_when_follow_cursor_is_pressed_twice_in_a_row(self, pressed_twice: PressedTwice) -> None:
        assert_that(pressed_twice.said).is_equal_to(0)


@pytest.mark.server_settings(VI_KEYS)
class TestFollowAPathInAFolderNamedWithALineBreak:
    @pytest.fixture(scope="class")
    @classmethod
    def edited(cls, server: TmuxServer, screen: Screen) -> Edited:
        folder = server.work / LINE_BREAK_FOLDER
        file = folder / "inside.txt"
        folder.mkdir()
        file.write_text("text\n", encoding="utf-8")
        pane = screen.shown_pane
        show_line(server, pane, folder, "see inside.txt here")
        put_cursor_on(server, pane, "inside")
        screen.send(FOLLOW_KEY)
        return Edited([edit_record(server)], resolved(str(file)))

    def test_should_open_the_file_when_follow_cursor_finds_a_relative_path_in_a_folder_named_with_a_line_break(
        self, edited: Edited
    ) -> None:
        assert_that(edited.edit[0]).ends_with(f"{UNIT}{edited.file}\n")


@dataclass(frozen=True)
class FollowKeys:
    chosen: str
    click: str


@pytest.mark.server_settings(
    f"set -g @tamed_follow_key {CHOSEN_FOLLOW_KEY}",
    "set -g @tamed_follow_click_key ''",
)
class TestFollowKeysChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def keys(cls, server: TmuxServer) -> FollowKeys:
        return FollowKeys(
            server.run("list-keys", "-T", "copy-mode-vi", CHOSEN_FOLLOW_KEY, check=False).stdout,
            server.run("list-keys", "-T", "root", CLICK_KEY, check=False).stdout,
        )

    def test_should_bind_the_chosen_key_when_follow_load_reads_tamed_follow_key(self, keys: FollowKeys) -> None:
        assert_that(keys.chosen).contains("tamed-follow cursor ")

    def test_should_bind_no_click_when_tamed_follow_click_key_is_empty(self, keys: FollowKeys) -> None:
        assert_that(keys.click).is_empty()
