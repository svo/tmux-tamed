from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support.screen import Screen
from tests.support.tmux import SESSION, TmuxServer, argument

PREFIX = "C-b"
SWITCH_KEY = "O"
CHOSEN_KEY = "H"
PROMPT = "Session:"
ONE_MATCH = " 1/"
NO_MATCH = " 0/"
WAIT_TIMEOUT = 10.0
OTHER_SESSION = "orchard"
OTHER_SESSION_TEXT = "plum-tree"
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
SLASHED_PROJECT = "epsilon"


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def client_format(server: TmuxServer, screen: Screen, fmt: str) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, fmt)


def make_project(folder: Path) -> Path:
    (folder / ".git").mkdir(parents=True)
    return folder


def switched_to(server: TmuxServer, screen: Screen, name: str) -> str:
    server.wait_until(lambda: client_format(server, screen, "#{session_name}") == name, WAIT_TIMEOUT)
    return client_format(server, screen, "#{session_name}")


def opened(screen: Screen) -> None:
    press(screen, SWITCH_KEY)
    screen.wait_for_text(PROMPT, WAIT_TIMEOUT)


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
        return CreatedForAProject(
            listed, session, client_format(server, screen, "#{session_path}"), str(expected.resolve())
        )

    def test_should_name_a_nested_project_by_its_folders_when_tamed_project_roots_is_set(
        self, created: CreatedForAProject
    ) -> None:
        assert_that(created.listed).contains(NESTED_PROJECT)

    def test_should_create_a_session_named_after_the_project_when_switch_open_has_listed_it(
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
        return Placed(client_format(server, screen, "#{session_path}"), resolved(str(styled)))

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
            lambda: resolved(client_format(server, screen, "#{pane_current_path}")) == resolved(str(here)), WAIT_TIMEOUT
        )
        opened(screen)
        screen.send(TYPED_IN_SEMICOLON_FOLDER)
        screen.wait_for_text(NO_MATCH, WAIT_TIMEOUT)
        screen.send("M-Enter")
        switched_to(server, screen, TYPED_IN_SEMICOLON_FOLDER)
        return Placed(client_format(server, screen, "#{session_path}"), resolved(str(here)))

    def test_should_start_the_session_in_the_panes_folder_when_switch_open_runs_in_a_folder_ending_in_a_semicolon(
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
    server.wait_until(lambda: client_format(server, screen, "#{session_id}") == expected, WAIT_TIMEOUT)
    screen.wait_for_text_gone(PROMPT, WAIT_TIMEOUT)
    return client_format(server, screen, "#{session_id}")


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


@pytest.mark.server_settings(f"set -g @tamed_switch_key {CHOSEN_KEY}")
class TestSwitchKeyChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def binding(cls, server: TmuxServer) -> str:
        return server.binding(CHOSEN_KEY)

    def test_should_bind_the_chosen_key_when_switch_load_reads_tamed_switch_key(self, binding: str) -> None:
        assert_that(binding).contains("tamed-switch open ")
