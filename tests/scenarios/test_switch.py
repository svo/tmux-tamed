from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import LATE_FZF, LATE_FZF_NOTICE, SESSION, TmuxServer, argument

PREFIX = "C-b"
SWITCH_KEY = "O"
CHOSEN_KEY = "H"
EARLIER_KEY = "Y"
EARLIER_BINDING = "#{q;d:@tamed_command}/tamed-switch open #{q:client_name} #{q:pane_current_path}"
PROMPT = "Session:"
TITLE = " Switch session "
ONE_MATCH = " 1/"
NO_MATCH = " 0/"
BOTH_LISTED = " 2/2"
WAIT_TIMEOUT = 10.0
HELD_KEYS_TIMEOUT = 2.0
SLOW_FIND = Path(__file__).resolve().parents[1] / "support" / "slow_find"
HELD_TEXT = "echo held-$((6 * 7))"
HELD_MARK = "held-"
ROOT_TABLE = "root"
MISSING_FZF = "fzf is not installed"
DECOY_SESSION = "second"
TARGET_SESSION = "third"
TARGET_QUERY = "thi"
OTHER_SESSION_START = "orch"
LINE_BREAK_FOLDER = "line\nbreak"
TYPED_IN_LINE_BREAK_FOLDER = "broken-idea"
OTHER_SESSION = "orchard"
OTHER_SESSION_TEXT = "plum-tree"
LATEST_LINE = "latest-line"
FULL_SCREEN = f"printf 'line-%d\\n' $(seq 1 60); echo {LATEST_LINE}; printf '\\n\\n\\n'; sleep 600"
POPUP_BORDER = "│"
PROJECTS = "projects"
NESTED_PROJECT = "nested-beta"
HOME_PROJECT = "gamma"
TYPED_NAME = "fresh-idea"
OLD_DEFAULT_PROJECT = "delta"
STYLED_PROJECT = "tag#[x]"
STYLED_SESSION = "tag_[x]"
STYLED_QUERY = "tag"
SEMICOLON_FOLDER = "semi;"
TYPED_IN_SEMICOLON_FOLDER = "colon-idea"
BACKSLASHED_SESSION = "a\\b"
LISTED_BACKSLASHED_SESSION = "a\\\\b"
NUMBERED_SESSION = "1"
NUMBER_WRITTEN_OTHERWISE = "01"
SLASHED_PROJECT = "epsilon"
SOLO_PROJECT = "solo"
LAST_PROJECT = "zeta"
LATER_ROOT = "later"
INNER_ROOT = "nested"
INNER_PROJECT = "beta"
TAB_PROJECT = "tab\there"
AFTER_THE_TAB = "here"
LINE_BREAK_PROJECT = "split\nrow"
BEFORE_THE_LINE_BREAK = "split"
AFTER_THE_LINE_BREAK = "row"
TAB_FOLDER = "org\tx"
BELOW_THE_TAB_FOLDER = "repo"
AFTER_THE_TAB_FOLDER = "x-repo"
TAB_ROOT = "odd\troot"
IN_THE_TAB_ROOT = "inside"
AFTER_THE_TAB_ROOT = "root-inside"
EMOJI_PROJECT = "emoji\U0001f469\u200d\U0001f4bb"
EMOJI_ROW_START = "+ emoji"
SLEEPING = "sleep 600"
SESSION_TREE_KEY = "s"
WINDOW_TREE_KEY = "w"
PICKERS_UNDER_THE_TREE = ("D", "=", "C", SESSION_TREE_KEY)
COPIED_TEXT = "copied"
TREE_MODE = "tree-mode"
COPY_MODE = "copy-mode"
NO_MODE = ""
ZOOMED = "1"
UNZOOMED = "0"
TREE_TIMEOUT = 5.0
TREE_PROJECT = "theta"
CLOSING_SESSION = "fading"
YONDER_SESSION = "yonder"
HELP_LINE = "Enter switches or creates · Alt-Enter creates as typed"
LISTED_ROW = "1 window"
NARROW_WIDTH = "80"
SHORTEST_HEIGHT = "8"
TOO_SHORT_HEIGHT = "7"
TOO_SHORT = "The terminal is too short to list the sessions"


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def make_project(folder: Path) -> Path:
    (folder / ".git").mkdir(parents=True)
    return folder


def project_row(name: str) -> str:
    return f"+ {name} "


def switched_to(server: TmuxServer, screen: Screen, name: str) -> str:
    server.wait_until(lambda: screen.client_format("#{session_name}") == name, WAIT_TIMEOUT)
    return screen.client_format("#{session_name}")


def opened(screen: Screen) -> None:
    press(screen, SWITCH_KEY)
    screen.wait_for_text(PROMPT, WAIT_TIMEOUT)


def closed(screen: Screen) -> None:
    screen.send("Escape")
    screen.wait_for_text_gone(TITLE, WAIT_TIMEOUT)


def pane_text(server: TmuxServer, pane: str) -> str:
    return server.tmux("capture-pane", "-p", "-t", pane)


def held_in(server: TmuxServer, pane: str) -> str:
    server.wait_until(lambda: HELD_MARK in pane_text(server, pane), HELD_KEYS_TIMEOUT)
    return pane_text(server, pane)


def client_value(server: TmuxServer, screen: Screen, fmt: str) -> str:
    return server.tmux("list-clients", "-f", f"#{{==:#{{client_name}},{screen.client}}}", "-F", fmt)


def key_table(server: TmuxServer, screen: Screen) -> str:
    server.wait_until(lambda: client_value(server, screen, "#{client_key_table}") == ROOT_TABLE, WAIT_TIMEOUT)
    return client_value(server, screen, "#{client_key_table}")


def last_popup_row(capture: str) -> str:
    rows = [row.split(POPUP_BORDER)[1] for row in capture.splitlines() if POPUP_BORDER in row]
    return rows[-1].strip() if rows else ""


def mode_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{pane_mode}", pane)


def zoom_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{window_zoomed_flag}", pane)


def split_window(server: TmuxServer) -> str:
    left = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{SESSION}:", SLEEPING)
    server.tmux("split-window", "-d", "-h", "-t", left, SLEEPING)
    return left


def open_picker(server: TmuxServer, screen: Screen, pane: str, key: str) -> None:
    before = mode_of(server, pane)
    press(screen, key)
    server.wait_until(lambda: mode_of(server, pane) != before, TREE_TIMEOUT)


def open_tree(server: TmuxServer, screen: Screen, pane: str, keys: tuple[str, ...]) -> None:
    screen.show(pane)
    for key in keys:
        open_picker(server, screen, pane, key)


@dataclass(frozen=True)
class SwitchedToASession:
    preview: str
    session: str


class TestSwitchToAnotherSession:
    @pytest.fixture(scope="class")
    @classmethod
    def switched(cls, server: TmuxServer, screen: Screen) -> SwitchedToASession:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION, f"echo {OTHER_SESSION_TEXT}; sleep 600")
        opened(screen)
        screen.send(OTHER_SESSION)
        preview = screen.wait_for_capture(
            lambda capture: ONE_MATCH in capture and OTHER_SESSION_TEXT in capture, WAIT_TIMEOUT
        )
        screen.send("Enter")
        return SwitchedToASession(preview, switched_to(server, screen, OTHER_SESSION))

    def test_should_preview_the_sessions_pane_when_switch_preview_runs_for_a_session(
        self, switched: SwitchedToASession
    ) -> None:
        assert_that(switched.preview).contains(OTHER_SESSION_TEXT)

    def test_should_switch_to_the_chosen_session_when_switch_choose_returns_it(
        self, switched: SwitchedToASession
    ) -> None:
        assert_that(switched.session).is_equal_to(OTHER_SESSION)


class TestSwitchPreviewOfAFullScreen:
    @pytest.fixture(scope="class")
    @classmethod
    def preview(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION, FULL_SCREEN)
        server.wait_until(lambda: LATEST_LINE in pane_text(server, OTHER_SESSION), WAIT_TIMEOUT)
        opened(screen)
        screen.send(OTHER_SESSION)
        return screen.wait_for_capture(lambda capture: ONE_MATCH in capture and LATEST_LINE in capture, WAIT_TIMEOUT)

    def test_should_show_the_latest_line_of_the_screen_when_switch_preview_runs_for_a_session(
        self, preview: str
    ) -> None:
        assert_that(preview).contains(LATEST_LINE)

    def test_should_end_the_preview_with_the_latest_line_when_the_screen_ends_in_blank_rows(self, preview: str) -> None:
        assert_that(last_popup_row(preview)).is_equal_to(LATEST_LINE)


@dataclass(frozen=True)
class CreatedForAProject:
    listed: str
    session: str
    path: str
    expected_path: str


class TestSwitchCreatesASessionForAProject:
    @pytest.fixture(scope="class")
    @classmethod
    def created(cls, server: TmuxServer, screen: Screen) -> CreatedForAProject:
        projects = server.work / PROJECTS
        make_project(projects / "nested" / "beta")
        expected = make_project(server.home / "code" / HOME_PROJECT)
        server.tmux("set-option", "-g", "@tamed_project_roots", f"{projects}:~/code")
        opened(screen)
        screen.send("beta")
        listed = screen.wait_for_text(NESTED_PROJECT, WAIT_TIMEOUT)
        screen.send("C-u", HOME_PROJECT)
        screen.wait_for_capture(lambda capture: ONE_MATCH in capture and HOME_PROJECT in capture, WAIT_TIMEOUT)
        screen.send("Enter")
        session = switched_to(server, screen, HOME_PROJECT)
        return CreatedForAProject(listed, session, screen.client_format("#{session_path}"), str(expected.resolve()))

    def test_should_name_a_nested_project_by_its_folders_when_tamed_project_roots_is_set(
        self, created: CreatedForAProject
    ) -> None:
        assert_that(created.listed).contains(NESTED_PROJECT)

    def test_should_create_a_session_named_after_the_project_when_switch_choose_has_listed_it(
        self, created: CreatedForAProject
    ) -> None:
        assert_that(created.session).is_equal_to(HOME_PROJECT)

    def test_should_start_the_session_in_the_project_folder_when_a_root_starts_with_a_tilde(
        self, created: CreatedForAProject
    ) -> None:
        assert_that(str(Path(created.path).resolve())).is_equal_to(created.expected_path)


class TestSwitchWithoutProjectRoots:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        make_project(server.home / "Documents" / "workspace" / OLD_DEFAULT_PROJECT)
        opened(screen)
        screen.send(OLD_DEFAULT_PROJECT)
        return screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)

    def test_should_list_no_project_folder_when_tamed_project_roots_is_unset(self, shown: str) -> None:
        assert_that(shown).contains(NO_MATCH)


class TestSwitchCreatesASessionAsTyped:
    @pytest.fixture(scope="class")
    @classmethod
    def session(cls, server: TmuxServer, screen: Screen) -> str:
        opened(screen)
        screen.send(TYPED_NAME)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("M-Enter")
        return switched_to(server, screen, TYPED_NAME)

    def test_should_create_a_session_with_the_typed_name_when_alt_enter_is_pressed(self, session: str) -> None:
        assert_that(session).is_equal_to(TYPED_NAME)


@dataclass(frozen=True)
class Placed:
    path: str
    expected_path: str


def resolved(path: str) -> str:
    return str(Path(path).resolve())


class TestSwitchCreatesASessionInAFolderHoldingStyleMarkup:
    @pytest.fixture(scope="class")
    @classmethod
    def placed(cls, server: TmuxServer, screen: Screen) -> Placed:
        projects = server.work / PROJECTS
        styled = make_project(projects / STYLED_PROJECT)
        server.tmux("set-option", "-g", "@tamed_project_roots", str(projects))
        opened(screen)
        screen.send(STYLED_QUERY)
        screen.wait_for_capture(lambda capture: ONE_MATCH in capture and STYLED_PROJECT in capture, WAIT_TIMEOUT)
        screen.send("Enter")
        switched_to(server, screen, STYLED_SESSION)
        return Placed(screen.client_format("#{session_path}"), resolved(str(styled)))

    def test_should_start_the_session_in_a_project_folder_holding_style_markup_when_switch_choose_creates_it(
        self, placed: Placed
    ) -> None:
        assert_that(resolved(placed.path)).is_equal_to(placed.expected_path)


class TestSwitchCreatesASessionAsTypedInAFolderEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def placed(cls, server: TmuxServer, screen: Screen) -> Placed:
        here = server.work / SEMICOLON_FOLDER
        here.mkdir()
        server.tmux("new-window", "-c", argument(str(here)))
        server.wait_until(
            lambda: resolved(screen.client_format("#{pane_current_path}")) == resolved(str(here)), WAIT_TIMEOUT
        )
        opened(screen)
        screen.send(TYPED_IN_SEMICOLON_FOLDER)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("M-Enter")
        switched_to(server, screen, TYPED_IN_SEMICOLON_FOLDER)
        return Placed(screen.client_format("#{session_path}"), resolved(str(here)))

    def test_should_start_the_session_in_the_panes_folder_when_switch_choose_runs_in_a_folder_ending_in_a_semicolon(
        self, placed: Placed
    ) -> None:
        assert_that(resolved(placed.path)).is_equal_to(placed.expected_path)


class TestSwitchCreatesASessionAsTypedInAFolderHoldingALineBreak:
    @pytest.fixture(scope="class")
    @classmethod
    def placed(cls, server: TmuxServer, screen: Screen) -> Placed:
        here = server.work / LINE_BREAK_FOLDER
        here.mkdir()
        server.tmux("new-window", "-c", str(here))
        server.wait_until(
            lambda: resolved(screen.client_format("#{pane_current_path}")) == resolved(str(here)), WAIT_TIMEOUT
        )
        opened(screen)
        screen.send(TYPED_IN_LINE_BREAK_FOLDER)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("M-Enter")
        switched_to(server, screen, TYPED_IN_LINE_BREAK_FOLDER)
        return Placed(screen.client_format("#{session_path}"), resolved(str(here)))

    def test_should_start_the_session_in_the_panes_folder_when_switch_choose_runs_in_a_folder_holding_a_line_break(
        self, placed: Placed
    ) -> None:
        assert_that(resolved(placed.path)).is_equal_to(placed.expected_path)


@dataclass(frozen=True)
class FoundByName:
    existing: str
    as_given: str
    as_listed: str


def chosen_as_typed(server: TmuxServer, screen: Screen, name: str, expected: str) -> str:
    screen.show(SESSION)
    opened(screen)
    screen.send(name)
    screen.wait_for_text(f"{PROMPT} {name}", WAIT_TIMEOUT)
    screen.send("M-Enter")
    server.wait_until(lambda: screen.client_format("#{session_id}") == expected, WAIT_TIMEOUT)
    screen.wait_for_text_gone(PROMPT, WAIT_TIMEOUT)
    return screen.client_format("#{session_id}")


class TestSwitchToASessionWhoseNameHoldsABackslash:
    @pytest.fixture(scope="class")
    @classmethod
    def found(cls, server: TmuxServer, screen: Screen) -> FoundByName:
        existing = server.tmux("new-session", "-d", "-P", "-F", "#{session_id}", "-s", BACKSLASHED_SESSION)
        return FoundByName(
            existing,
            chosen_as_typed(server, screen, BACKSLASHED_SESSION, existing),
            chosen_as_typed(server, screen, LISTED_BACKSLASHED_SESSION, existing),
        )

    def test_should_switch_to_the_session_when_switch_choose_is_given_its_name_with_a_backslash(
        self, found: FoundByName
    ) -> None:
        assert_that(found.as_given).is_equal_to(found.existing)

    def test_should_switch_to_the_session_when_switch_choose_is_given_its_name_as_tmux_lists_it(
        self, found: FoundByName
    ) -> None:
        assert_that(found.as_listed).is_equal_to(found.existing)


@dataclass(frozen=True)
class TypedBesideANumberedSession:
    created: str
    numbered: str
    found: str


class TestSwitchCreatesASessionForANumberWrittenUnlikeAnOpenOne:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedBesideANumberedSession:
        numbered = server.tmux("new-session", "-d", "-P", "-F", "#{session_id}", "-s", NUMBERED_SESSION)
        opened(screen)
        screen.send(NUMBER_WRITTEN_OTHERWISE)
        screen.wait_for_text(f"{PROMPT} {NUMBER_WRITTEN_OTHERWISE}", WAIT_TIMEOUT)
        screen.send("M-Enter")
        created = switched_to(server, screen, NUMBER_WRITTEN_OTHERWISE)
        screen.wait_for_text_gone(PROMPT, WAIT_TIMEOUT)
        return TypedBesideANumberedSession(
            created, numbered, chosen_as_typed(server, screen, NUMBERED_SESSION, numbered)
        )

    def test_should_create_a_session_named_as_typed_when_a_session_of_the_same_number_is_open(
        self, typed: TypedBesideANumberedSession
    ) -> None:
        assert_that(typed.created).is_equal_to(NUMBER_WRITTEN_OTHERWISE)

    def test_should_switch_to_the_numbered_session_when_its_number_is_typed_as_it_is_named(
        self, typed: TypedBesideANumberedSession
    ) -> None:
        assert_that(typed.found).is_equal_to(typed.numbered)


class TestSwitchWithARootEndingInASlash:
    @pytest.fixture(scope="class")
    @classmethod
    def session(cls, server: TmuxServer, screen: Screen) -> str:
        projects = server.work / PROJECTS
        make_project(projects / SLASHED_PROJECT)
        server.tmux("set-option", "-g", "@tamed_project_roots", f"{projects}/")
        opened(screen)
        screen.send(SLASHED_PROJECT)
        screen.wait_for_capture(lambda capture: ONE_MATCH in capture and SLASHED_PROJECT in capture, WAIT_TIMEOUT)
        screen.send("Enter")
        return switched_to(server, screen, SLASHED_PROJECT)

    def test_should_name_the_session_after_the_project_when_tamed_project_roots_ends_in_a_slash(
        self, session: str
    ) -> None:
        assert_that(session).is_equal_to(SLASHED_PROJECT)


class TestSwitchWithASessionStartedInAProjectFolderWrittenWithASlash:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        projects = server.work / PROJECTS
        solo = make_project(projects / SOLO_PROJECT)
        make_project(projects / LAST_PROJECT)
        server.tmux("new-session", "-d", "-s", OTHER_SESSION, "-c", f"{solo}/")
        server.tmux("set-option", "-g", "@tamed_project_roots", str(projects))
        opened(screen)
        return screen.wait_for_text(project_row(LAST_PROJECT), WAIT_TIMEOUT)

    def test_should_leave_out_the_project_when_a_session_started_in_its_folder_written_with_a_slash(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(SOLO_PROJECT))


class TestSwitchWithOverlappingRoots:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        projects = server.work / PROJECTS
        make_project(projects / INNER_ROOT / INNER_PROJECT)
        make_project(server.work / LATER_ROOT / LAST_PROJECT)
        roots = [projects, projects / INNER_ROOT, projects, server.work / LATER_ROOT]
        server.tmux("set-option", "-g", "@tamed_project_roots", ":".join(str(root) for root in roots))
        opened(screen)
        return screen.wait_for_text(project_row(LAST_PROJECT), WAIT_TIMEOUT)

    def test_should_name_a_project_after_its_folders_below_the_first_root_when_a_later_root_holds_it_too(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(INNER_PROJECT))

    def test_should_list_a_project_once_when_tamed_project_roots_names_its_root_twice(self, shown: str) -> None:
        assert_that(shown.count(project_row(NESTED_PROJECT))).is_equal_to(1)


class TestSwitchWithProjectFoldersHoldingControlCharacters:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        projects = server.work / PROJECTS
        make_project(projects / TAB_PROJECT)
        make_project(projects / LINE_BREAK_PROJECT)
        make_project(projects / TAB_FOLDER / BELOW_THE_TAB_FOLDER)
        make_project(projects / EMOJI_PROJECT)
        make_project(server.work / TAB_ROOT / IN_THE_TAB_ROOT)
        make_project(server.work / LATER_ROOT / LAST_PROJECT)
        roots = [projects, server.work / TAB_ROOT, server.work / LATER_ROOT]
        server.tmux("set-option", "-g", "@tamed_project_roots", ":".join(str(root) for root in roots))
        opened(screen)
        return screen.wait_for_text(project_row(LAST_PROJECT), WAIT_TIMEOUT)

    def test_should_leave_out_a_project_whose_folder_holds_a_tab_when_tamed_project_roots_is_set(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(AFTER_THE_TAB))

    def test_should_leave_out_a_project_whose_folder_holds_a_line_break_when_tamed_project_roots_is_set(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(BEFORE_THE_LINE_BREAK))

    def test_should_list_no_row_for_the_part_after_a_line_break_in_a_project_folder_when_tamed_project_roots_is_set(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(AFTER_THE_LINE_BREAK))

    def test_should_leave_out_a_project_below_a_folder_holding_a_tab_when_tamed_project_roots_is_set(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(AFTER_THE_TAB_FOLDER))

    def test_should_leave_out_the_projects_of_a_root_holding_a_tab_when_tamed_project_roots_names_it(
        self, shown: str
    ) -> None:
        assert_that(shown).does_not_contain(project_row(AFTER_THE_TAB_ROOT))

    def test_should_list_a_project_named_with_a_joined_emoji_when_switch_choose_leaves_out_control_characters(
        self, shown: str
    ) -> None:
        assert_that(shown).contains(EMOJI_ROW_START)


@dataclass(frozen=True)
class TypedStraightAfterTheKey:
    prompt: str
    pane: str
    sessions: list[str]


class TestSwitchTakesANameTypedStraightAfterTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedStraightAfterTheKey:
        pane = server.display("#{pane_id}", SESSION)
        press(screen, SWITCH_KEY)
        screen.send(TYPED_NAME)
        prompt = screen.wait_for_text(f"{PROMPT} {TYPED_NAME}", WAIT_TIMEOUT)
        closed(screen)
        sessions = server.tmux("list-sessions", "-F", "#{session_name}").splitlines()
        return TypedStraightAfterTheKey(prompt, pane_text(server, pane), sessions)

    def test_should_type_the_name_into_the_switcher_when_it_follows_the_switch_key_at_once(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.prompt).contains(f"{PROMPT} {TYPED_NAME}")

    def test_should_leave_the_pane_without_the_name_when_it_follows_the_switch_key_at_once(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.pane).does_not_contain(TYPED_NAME)

    def test_should_create_no_session_when_escape_closes_the_switcher_after_a_name(
        self, typed: TypedStraightAfterTheKey
    ) -> None:
        assert_that(typed.sessions).does_not_contain(TYPED_NAME)


@pytest.mark.server_stubs(SLOW_FIND)
class TestSwitchEnterBeforeTheProjectsAreListed:
    @pytest.fixture(scope="class")
    @classmethod
    def session(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION)
        projects = server.work / PROJECTS
        make_project(projects / "nested" / "beta")
        server.tmux("set-option", "-g", "@tamed_project_roots", str(projects))
        opened(screen)
        screen.send(OTHER_SESSION_START, "Enter")
        return switched_to(server, screen, OTHER_SESSION)

    def test_should_switch_to_the_matching_session_when_enter_comes_before_switch_choose_has_listed_the_projects(
        self, session: str
    ) -> None:
        assert_that(session).is_equal_to(OTHER_SESSION)


@pytest.mark.server_stubs(LATE_FZF)
class TestSwitchEnterBeforeFzfHasSetUpTheTerminal:
    @pytest.fixture(scope="class")
    @classmethod
    def session(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION)
        projects = server.work / PROJECTS
        make_project(projects / SOLO_PROJECT)
        server.tmux("set-option", "-g", "@tamed_project_roots", str(projects))
        press(screen, SWITCH_KEY)
        screen.wait_for_text(LATE_FZF_NOTICE, WAIT_TIMEOUT)
        screen.send("Enter")
        return switched_to(server, screen, OTHER_SESSION)

    def test_should_switch_to_the_top_row_when_enter_reaches_switch_choose_before_fzf_has_set_up_the_terminal(
        self, session: str
    ) -> None:
        assert_that(session).is_equal_to(OTHER_SESSION)


class TestSwitchEnterStraightAfterAName:
    @pytest.fixture(scope="class")
    @classmethod
    def session(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("new-session", "-d", "-s", DECOY_SESSION)
        server.tmux("new-session", "-d", "-s", TARGET_SESSION)
        screen.show(DECOY_SESSION)
        screen.show(SESSION)
        opened(screen)
        screen.wait_for_text(BOTH_LISTED, WAIT_TIMEOUT)
        screen.send(TARGET_QUERY, "Enter")
        return switched_to(server, screen, TARGET_SESSION)

    def test_should_switch_to_the_session_the_name_matches_when_enter_follows_the_name_at_once(
        self, session: str
    ) -> None:
        assert_that(session).is_equal_to(TARGET_SESSION)


@dataclass(frozen=True)
class Dropped:
    pane: str
    table: str


class TestSwitchDropsKeysSentWithTheKey:
    @pytest.fixture(scope="class")
    @classmethod
    def dropped(cls, server: TmuxServer, screen: Screen) -> Dropped:
        pane = server.display("#{pane_id}", SESSION)
        screen.send(PREFIX, SWITCH_KEY, HELD_TEXT, "Enter")
        screen.wait_for_text(PROMPT, WAIT_TIMEOUT)
        closed(screen)
        return Dropped(held_in(server, pane), key_table(server, screen))

    def test_should_leave_the_pane_without_the_held_text_when_the_switcher_closes(self, dropped: Dropped) -> None:
        assert_that(dropped.pane).does_not_contain(HELD_MARK)

    def test_should_put_the_client_back_in_the_root_table_when_the_switcher_closes(self, dropped: Dropped) -> None:
        assert_that(dropped.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class DroppedOnASwitch:
    left: str
    arrived: str
    table: str


class TestSwitchDropsKeysSentWithTheKeyWhenItSwitches:
    @pytest.fixture(scope="class")
    @classmethod
    def dropped(cls, server: TmuxServer, screen: Screen) -> DroppedOnASwitch:
        arrived = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", OTHER_SESSION)
        left = server.display("#{pane_id}", SESSION)
        screen.send(PREFIX, SWITCH_KEY, HELD_TEXT, "Enter")
        screen.wait_for_text(PROMPT, WAIT_TIMEOUT)
        screen.send(OTHER_SESSION)
        screen.wait_for_text(ONE_MATCH, WAIT_TIMEOUT)
        screen.send("Enter")
        switched_to(server, screen, OTHER_SESSION)
        screen.wait_for_text_gone(TITLE, WAIT_TIMEOUT)
        return DroppedOnASwitch(held_in(server, left), held_in(server, arrived), key_table(server, screen))

    def test_should_leave_the_pane_left_without_the_held_text_when_the_switcher_switches(
        self, dropped: DroppedOnASwitch
    ) -> None:
        assert_that(dropped.left).does_not_contain(HELD_MARK)

    def test_should_leave_the_pane_arrived_at_without_the_held_text_when_the_switcher_switches(
        self, dropped: DroppedOnASwitch
    ) -> None:
        assert_that(dropped.arrived).does_not_contain(HELD_MARK)

    def test_should_put_the_client_back_in_the_root_table_when_the_switcher_switches(
        self, dropped: DroppedOnASwitch
    ) -> None:
        assert_that(dropped.table).is_equal_to(ROOT_TABLE)


@dataclass(frozen=True)
class Departure:
    shown: str
    mode: str
    zoomed: str


@dataclass(frozen=True)
class TreeDepartures:
    to_a_session: Departure
    to_a_project: Departure
    as_typed: Departure
    over_copy_mode: Departure
    over_pickers: Departure
    over_a_zoom: Departure
    escaped: Departure
    to_a_closed_session: Departure


def departure(server: TmuxServer, screen: Screen, left: str) -> Departure:
    return Departure(client_value(server, screen, "#{session_name}"), mode_of(server, left), zoom_of(server, left))


def picked_over_a_tree(
    server: TmuxServer, screen: Screen, left: str, name: str, keys: tuple[str, ...] = (SESSION_TREE_KEY,)
) -> Departure:
    open_tree(server, screen, left, keys)
    opened(screen)
    screen.send(name)
    screen.wait_for_text(ONE_MATCH, WAIT_TIMEOUT)
    screen.send("Enter")
    switched_to(server, screen, name)
    return departure(server, screen, left)


def typed_over_a_tree(server: TmuxServer, screen: Screen, left: str) -> Departure:
    open_tree(server, screen, left, (WINDOW_TREE_KEY,))
    opened(screen)
    screen.send(TYPED_NAME)
    screen.wait_for_text(f"{PROMPT} {TYPED_NAME}", WAIT_TIMEOUT)
    screen.send("M-Enter")
    switched_to(server, screen, TYPED_NAME)
    return departure(server, screen, left)


def escaped_over_a_tree(server: TmuxServer, screen: Screen, left: str) -> Departure:
    open_tree(server, screen, left, (SESSION_TREE_KEY,))
    opened(screen)
    closed(screen)
    return departure(server, screen, left)


def picked_closed_session_over_a_tree(server: TmuxServer, screen: Screen, left: str) -> Departure:
    open_tree(server, screen, left, (SESSION_TREE_KEY,))
    opened(screen)
    screen.send(CLOSING_SESSION)
    screen.wait_for_text(ONE_MATCH, WAIT_TIMEOUT)
    server.tmux("kill-session", "-t", CLOSING_SESSION)
    screen.send("Enter")
    screen.wait_for_text_gone(TITLE, WAIT_TIMEOUT)
    return departure(server, screen, left)


class TestSwitchFromAnOpenTree:
    @pytest.fixture(scope="class")
    @classmethod
    def departures(cls, server: TmuxServer, screen: Screen) -> TreeDepartures:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION)
        server.tmux("new-session", "-d", "-s", CLOSING_SESSION)
        projects = server.work / PROJECTS
        make_project(projects / TREE_PROJECT)
        server.tmux("set-option", "-g", "@tamed_project_roots", str(projects))
        server.tmux("set-buffer", COPIED_TEXT)
        in_copy_mode = split_window(server)
        server.tmux("copy-mode", "-t", in_copy_mode)
        zoomed = split_window(server)
        server.tmux("resize-pane", "-Z", "-t", zoomed)
        return TreeDepartures(
            picked_over_a_tree(server, screen, split_window(server), OTHER_SESSION),
            picked_over_a_tree(server, screen, split_window(server), TREE_PROJECT),
            typed_over_a_tree(server, screen, split_window(server)),
            picked_over_a_tree(server, screen, in_copy_mode, OTHER_SESSION),
            picked_over_a_tree(server, screen, split_window(server), OTHER_SESSION, PICKERS_UNDER_THE_TREE),
            picked_over_a_tree(server, screen, zoomed, OTHER_SESSION),
            escaped_over_a_tree(server, screen, split_window(server)),
            picked_closed_session_over_a_tree(server, screen, split_window(server)),
        )

    def test_should_close_the_tree_in_the_pane_left_when_switch_choose_switches_to_a_session(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_session.mode).is_equal_to(NO_MODE)

    def test_should_remove_the_zoom_the_tree_added_when_switch_choose_switches_to_a_session(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_session.zoomed).is_equal_to(UNZOOMED)

    def test_should_show_the_chosen_session_when_switch_choose_is_opened_over_a_tree(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_session.shown).is_equal_to(OTHER_SESSION)

    def test_should_close_the_tree_in_the_pane_left_when_switch_choose_creates_a_session_for_a_project(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_project.mode).is_equal_to(NO_MODE)

    def test_should_close_the_window_tree_in_the_pane_left_when_switch_choose_creates_a_session_as_typed(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.as_typed.mode).is_equal_to(NO_MODE)

    def test_should_leave_the_pane_left_in_copy_mode_when_switch_choose_closes_a_tree_opened_over_it(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_copy_mode.mode).is_equal_to(COPY_MODE)

    def test_should_close_every_picker_stacked_in_the_pane_left_when_switch_choose_switches_to_a_session(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_pickers.mode).is_equal_to(NO_MODE)

    def test_should_remove_the_zoom_the_first_picker_added_when_switch_choose_leaves_a_stack_of_pickers(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_pickers.zoomed).is_equal_to(UNZOOMED)

    def test_should_close_the_tree_when_switch_choose_leaves_a_window_zoomed_before_the_tree_opened(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_a_zoom.mode).is_equal_to(NO_MODE)

    def test_should_keep_the_zoom_set_before_the_tree_opened_when_switch_choose_switches_to_a_session(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.over_a_zoom.zoomed).is_equal_to(ZOOMED)

    def test_should_keep_the_tree_open_when_switch_choose_is_closed_with_escape(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.escaped.mode).is_equal_to(TREE_MODE)

    def test_should_keep_the_zoom_of_the_tree_when_switch_choose_is_closed_with_escape(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.escaped.zoomed).is_equal_to(ZOOMED)

    def test_should_keep_the_tree_open_when_switch_choose_picks_a_session_that_has_closed(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_closed_session.mode).is_equal_to(TREE_MODE)

    def test_should_stay_in_the_session_left_when_switch_choose_picks_a_session_that_has_closed(
        self, departures: TreeDepartures
    ) -> None:
        assert_that(departures.to_a_closed_session.shown).is_equal_to(SESSION)


@dataclass(frozen=True)
class TreesInTwoTerminals:
    shown: str
    target: str
    left: str
    theirs: str


class TestSwitchFromAnOpenTreeWhileAnotherTerminalOpensOne:
    @pytest.fixture(scope="class")
    @classmethod
    def trees(cls, request: pytest.FixtureRequest, server: TmuxServer, screen: Screen) -> TreesInTwoTerminals:
        target = server.tmux("new-session", "-d", "-P", "-F", "#{session_id}", "-s", OTHER_SESSION)
        theirs = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", YONDER_SESSION, SLEEPING)
        other = Screen.attach(server, YONDER_SESSION)
        request.addfinalizer(other.kill)
        left = split_window(server)
        open_tree(server, screen, left, (SESSION_TREE_KEY,))
        opened(screen)
        screen.send(OTHER_SESSION)
        screen.wait_for_text(ONE_MATCH, WAIT_TIMEOUT)
        open_picker(server, other, theirs, SESSION_TREE_KEY)
        screen.send("Enter")
        server.wait_until(lambda: screen.shown_session == target, WAIT_TIMEOUT)
        return TreesInTwoTerminals(screen.shown_session, target, mode_of(server, left), mode_of(server, theirs))

    def test_should_switch_the_terminal_that_opened_switch_choose_when_another_terminal_was_used_since(
        self, trees: TreesInTwoTerminals
    ) -> None:
        assert_that(trees.shown).is_equal_to(trees.target)

    def test_should_close_the_tree_in_the_pane_left_when_another_terminal_opened_a_tree_since_switch_choose_opened(
        self, trees: TreesInTwoTerminals
    ) -> None:
        assert_that(trees.left).is_equal_to(NO_MODE)

    def test_should_keep_the_tree_of_another_terminal_open_when_switch_choose_switches_the_terminal_that_opened_it(
        self, trees: TreesInTwoTerminals
    ) -> None:
        assert_that(trees.theirs).is_equal_to(TREE_MODE)


class TestSwitchFromTheKeyAnEarlierReleaseBound:
    @pytest.fixture(scope="class")
    @classmethod
    def session(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("bind-key", EARLIER_KEY, "run-shell", "-b", EARLIER_BINDING)
        press(screen, EARLIER_KEY)
        screen.wait_for_text(PROMPT, WAIT_TIMEOUT)
        screen.send(TYPED_NAME)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("M-Enter")
        return switched_to(server, screen, TYPED_NAME)

    def test_should_open_the_switcher_when_switch_open_runs_from_the_key_an_earlier_release_bound(
        self, session: str
    ) -> None:
        assert_that(session).is_equal_to(TYPED_NAME)


@pytest.mark.server_without("fzf")
@pytest.mark.server_settings("set -g display-time 10000")
class TestSwitchWithoutFzf:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> str:
        press(screen, SWITCH_KEY)
        return screen.wait_for_text(MISSING_FZF, WAIT_TIMEOUT)

    def test_should_say_that_fzf_is_missing_when_switch_choose_runs_without_it(self, shown: str) -> None:
        assert_that(shown).contains(MISSING_FZF)


class TestSwitchOnTheShortestClientItFits:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        server.tmux("new-session", "-d", "-s", OTHER_SESSION)
        screen.resize(NARROW_WIDTH)
        screen.resize_height(SHORTEST_HEIGHT)
        press(screen, SWITCH_KEY)
        return screen.wait_for_capture(lambda capture: LISTED_ROW in capture and HELP_LINE in capture, WAIT_TIMEOUT)

    def test_should_show_a_row_of_the_list_when_the_client_is_eight_lines_high(self, shown: str) -> None:
        assert_that(shown).contains(LISTED_ROW)

    def test_should_show_the_whole_help_line_when_the_client_is_eighty_columns_wide(self, shown: str) -> None:
        assert_that(shown).contains(HELP_LINE)


@dataclass(frozen=True)
class Refused:
    shown: str
    pane: str


@pytest.mark.server_settings("set -g display-time 10000")
class TestSwitchOnAClientTooShortForARow:
    @pytest.fixture(scope="class")
    @classmethod
    def refused(cls, server: TmuxServer, screen: Screen) -> Refused:
        pane = server.display("#{pane_id}", SESSION)
        screen.resize(NARROW_WIDTH)
        screen.resize_height(TOO_SHORT_HEIGHT)
        press(screen, SWITCH_KEY)
        shown = screen.wait_for_text(TOO_SHORT, WAIT_TIMEOUT)
        screen.send(HELD_TEXT, "Enter")
        return Refused(shown, held_in(server, pane))

    def test_should_say_the_terminal_is_too_short_when_the_client_is_seven_lines_high(self, refused: Refused) -> None:
        assert_that(refused.shown).contains(TOO_SHORT)

    def test_should_hand_the_keys_typed_next_to_the_pane_when_the_client_is_too_short_for_the_switcher(
        self, refused: Refused
    ) -> None:
        assert_that(refused.pane).contains(HELD_MARK)


@pytest.mark.server_settings(f"set -g @tamed_switch_key {CHOSEN_KEY}")
class TestSwitchKeyChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def binding(cls, server: TmuxServer) -> str:
        return server.binding(CHOSEN_KEY)

    def test_should_bind_the_chosen_key_when_switch_load_reads_tamed_switch_key(self, binding: str) -> None:
        assert_that(binding).contains("tamed-switch choose ")
