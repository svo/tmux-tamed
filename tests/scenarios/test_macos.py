import os
import plistlib
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Any

import pytest
from assertpy import assert_that

from tests.support import plugin, processes
from tests.support.screen import Screen
from tests.support.tmux import MACOS_STUBS, SESSION, TmuxServer, argument

WAIT_TIMEOUT = 10.0
INTERVAL = 1
LOOKS_WITHOUT_ACTING = 3.5
WATCHER_START = 3.0
AT_ONCE = 3.0
BYSTANDER = "sleep 600"
TURNED_ON = "set -g @tamed_macos on"
TURNED_OFF = "set -g @tamed_macos off"
LEFT_UNSET = "set -gu @tamed_macos"
SETUP_WATCHER = MACOS_STUBS / "tmux-documents-access"
LONG_MESSAGES = "set -g display-time 10000"
APPLICATION = "com.apple.Terminal"
RESET = ["reset", "SystemPolicyDocumentsFolder", APPLICATION]
RESET_MESSAGE = f"so tmux reset {APPLICATION}'s access to it"
LOGGED = f"tamed-macos: macOS blocked ~/Documents, so reset SystemPolicyDocumentsFolder for {APPLICATION}"
CHANGED = "changed: Basic Pro; quit and reopen Terminal.app to use it\n"
NO_BASIC_PROFILE = "Terminal has no Basic profile yet\n"
NEEDS_MACOS = "option-as-meta needs macOS's defaults and plutil"
WINDOW_SETTINGS = "Window Settings"
OPTION_AS_META = "useOptionAsMetaKey"
EM_DASH = "\N{EM DASH}"
EN_DASH = "\N{EN DASH}"
ELLIPSIS = "\N{HORIZONTAL ELLIPSIS}"
EM_DASH_KEY = "M-_"
EN_DASH_KEY = "M--"
ELLIPSIS_KEY = "M-;"
CHARACTER_KEYS = (
    f"set -g @tamed_macos_em_dash_key {EM_DASH_KEY}",
    f"set -g @tamed_macos_en_dash_key {EN_DASH_KEY}",
    f"set -g @tamed_macos_ellipsis_key '{ELLIPSIS_KEY}'",
)
EM_DASH_NOTE = "Type an em dash"
EN_DASH_NOTE = "Type an en dash"
ELLIPSIS_NOTE = "Type an ellipsis"
TYPING = "cat"
USER_BINDING = "display-message mine"
REJECTED_KEY = "Ctrl-s"

needs_plutil = pytest.mark.skipif(shutil.which("plutil") is None, reason="option-as-meta edits plists with plutil")


def watcher(server: TmuxServer) -> str:
    return server.tmux("show-options", "-gqv", "@tamed_macos_watch")


def watcher_after_start(server: TmuxServer) -> str:
    server.wait_until(lambda: watcher(server) != "", WATCHER_START)
    return watcher(server)


def setup_watcher(server: TmuxServer) -> str:
    return server.tmux("show-options", "-gqv", "@documents_access_watch")


def start_setup_watcher(server: TmuxServer) -> str:
    server.tmux("run-shell", "-b", shlex.join([str(SETUP_WATCHER), "watch", str(INTERVAL)]))
    server.wait_until(lambda: setup_watcher(server) != "", WAIT_TIMEOUT)
    return setup_watcher(server)


def start_quick_watcher(server: TmuxServer) -> str:
    server.wait_until(lambda: watcher(server) != "", WAIT_TIMEOUT)
    before = watcher(server)
    server.tmux("run-shell", "-b", shlex.join([str(plugin.tool_path("macos")), "watch", str(INTERVAL)]))
    server.wait_until(lambda: watcher(server) not in ("", before), WAIT_TIMEOUT)
    return watcher(server)


def running(pid: str) -> bool:
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    return True


def has_died(pid: int) -> bool:
    state = processes.state_of(pid)
    return state == "" or state.startswith("Z")


def naps_of(pid: str) -> list[int]:
    return processes.pids_matching("^sleep ", [int(pid)])


def watching(server: TmuxServer) -> tuple[str, int]:
    server.wait_until(lambda: watcher(server) != "", WAIT_TIMEOUT)
    earlier = watcher(server)
    server.wait_until(lambda: naps_of(earlier) != [], WAIT_TIMEOUT)
    return earlier, naps_of(earlier)[0]


def ended_at_once(server: TmuxServer, pid: int) -> bool:
    return server.wait_until(lambda: has_died(pid), AT_ONCE)


def work_in_documents(server: TmuxServer) -> None:
    project = server.home / "Documents" / "project"
    project.mkdir(parents=True, exist_ok=True)
    server.tmux("new-window", "-d", "-c", str(project))


@dataclass(frozen=True)
class Blocked:
    first: list[str]
    resets_while_blocked: int
    resets_after_blocked_again: int
    message: str
    logged: list[list[str]]


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON, LONG_MESSAGES)
class TestDocumentsWatcherWhileBlocked:
    @pytest.fixture(scope="class")
    @classmethod
    def blocked(cls, server: TmuxServer, screen: Screen) -> Blocked:
        work_in_documents(server)
        server.block_documents()
        start_quick_watcher(server)
        message = screen.wait_for_text(RESET_MESSAGE, WAIT_TIMEOUT)
        first = server.macos_calls("tccutil")[0]
        time.sleep(LOOKS_WITHOUT_ACTING)
        while_blocked = len(server.macos_calls("tccutil"))
        server.block_documents(False)
        looked = len(server.macos_calls("ls"))
        server.wait_until(lambda: len(server.macos_calls("ls")) >= looked + 2, WAIT_TIMEOUT)
        server.block_documents()
        server.wait_until(lambda: len(server.macos_calls("tccutil")) > while_blocked, WAIT_TIMEOUT)
        return Blocked(first, while_blocked, len(server.macos_calls("tccutil")), message, server.macos_calls("logger"))

    def test_should_reset_terminals_access_when_tamed_macos_watch_finds_documents_blocked(
        self, blocked: Blocked
    ) -> None:
        assert_that(blocked.first).is_equal_to(RESET)

    def test_should_reset_once_when_tamed_macos_watch_finds_documents_still_blocked(self, blocked: Blocked) -> None:
        assert_that(blocked.resets_while_blocked).is_equal_to(1)

    def test_should_reset_again_when_tamed_macos_watch_finds_documents_blocked_once_more(
        self, blocked: Blocked
    ) -> None:
        assert_that(blocked.resets_after_blocked_again).is_equal_to(2)

    def test_should_tell_the_clients_when_tamed_macos_watch_resets_the_access(self, blocked: Blocked) -> None:
        assert_that(blocked.message).contains(RESET_MESSAGE)

    def test_should_log_the_reset_when_tamed_macos_watch_resets_the_access(self, blocked: Blocked) -> None:
        assert_that(blocked.logged[0]).is_equal_to([LOGGED])


@dataclass(frozen=True)
class Elsewhere:
    listed: int
    resets: int


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestDocumentsWatcherWithNoPaneInDocuments:
    @pytest.fixture(scope="class")
    @classmethod
    def elsewhere(cls, server: TmuxServer) -> Elsewhere:
        server.block_documents()
        start_quick_watcher(server)
        time.sleep(LOOKS_WITHOUT_ACTING)
        return Elsewhere(len(server.macos_calls("ls")), len(server.macos_calls("tccutil")))

    def test_should_never_list_documents_when_tamed_macos_watch_finds_no_pane_inside_it(
        self, elsewhere: Elsewhere
    ) -> None:
        assert_that(elsewhere.listed).is_equal_to(0)

    def test_should_reset_nothing_when_tamed_macos_watch_finds_no_pane_inside_documents(
        self, elsewhere: Elsewhere
    ) -> None:
        assert_that(elsewhere.resets).is_equal_to(0)


@dataclass(frozen=True)
class Replaced:
    earlier_ended: bool
    later_running: bool


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestOneDocumentsWatcherPerServer:
    @pytest.fixture(scope="class")
    @classmethod
    def replaced(cls, server: TmuxServer) -> Replaced:
        earlier = start_quick_watcher(server)
        later = start_quick_watcher(server)
        ended = server.wait_until(lambda: not running(earlier), WAIT_TIMEOUT)
        return Replaced(ended, running(later))

    def test_should_end_the_earlier_watcher_when_tamed_macos_watch_starts_again(self, replaced: Replaced) -> None:
        assert_that(replaced.earlier_ended).is_true()

    def test_should_keep_the_later_watcher_when_tamed_macos_watch_starts_again(self, replaced: Replaced) -> None:
        assert_that(replaced.later_running).is_true()


@dataclass(frozen=True)
class Superseded:
    earlier_ended: bool
    nap_ended: bool
    later_running: bool


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestDocumentsWatcherAfterAReload:
    @pytest.fixture(scope="class")
    @classmethod
    def superseded(cls, server: TmuxServer) -> Superseded:
        earlier, nap = watching(server)
        plugin.load(server)
        earlier_ended = ended_at_once(server, int(earlier))
        nap_ended = ended_at_once(server, nap)
        server.wait_until(lambda: watcher(server) not in ("", earlier), WAIT_TIMEOUT)
        return Superseded(earlier_ended, nap_ended, running(watcher(server)))

    def test_should_end_the_earlier_watcher_at_once_when_tamed_loads_again(self, superseded: Superseded) -> None:
        assert_that(superseded.earlier_ended).is_true()

    def test_should_end_the_earlier_watchers_sleep_at_once_when_tamed_loads_again(self, superseded: Superseded) -> None:
        assert_that(superseded.nap_ended).is_true()

    def test_should_keep_the_watcher_the_reload_starts_when_tamed_loads_again(self, superseded: Superseded) -> None:
        assert_that(superseded.later_running).is_true()


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestDocumentsWatcherOptionNamingAnotherProcess:
    @pytest.fixture(scope="class")
    @classmethod
    def bystander_kept(cls, server: TmuxServer) -> bool:
        server.wait_until(lambda: watcher(server) != "", WAIT_TIMEOUT)
        bystander = server.tmux("new-window", "-d", "-P", "-F", "#{pane_pid}", BYSTANDER)
        server.tmux("set-option", "-g", "@tamed_macos_watch", bystander)
        plugin.load(server)
        server.wait_until(lambda: watcher(server) not in ("", bystander), WAIT_TIMEOUT)
        return not has_died(int(bystander))

    def test_should_leave_the_process_alone_when_tamed_loads_again_and_tamed_macos_watch_names_no_watcher(
        self, bystander_kept: bool
    ) -> None:
        assert_that(bystander_kept).is_true()


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(LEFT_UNSET)
class TestMacosLoadWithTccutil:
    @pytest.fixture(scope="class")
    @classmethod
    def started(cls, server: TmuxServer) -> bool:
        return server.wait_until(lambda: watcher(server) != "", WAIT_TIMEOUT) and running(watcher(server))

    def test_should_start_a_watcher_when_tamed_macos_load_finds_tccutil_and_tamed_macos_is_unset(
        self, started: bool
    ) -> None:
        assert_that(started).is_true()


@pytest.mark.server_without("tccutil")
@pytest.mark.server_settings(TURNED_ON)
class TestMacosLoadWithoutTccutil:
    @pytest.fixture(scope="class")
    @classmethod
    def started(cls, server: TmuxServer) -> str:
        return watcher_after_start(server)

    def test_should_start_no_watcher_when_tamed_macos_load_finds_no_tccutil(self, started: str) -> None:
        assert_that(started).is_empty()


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_OFF)
class TestMacosTurnedOff:
    @pytest.fixture(scope="class")
    @classmethod
    def started(cls, server: TmuxServer) -> str:
        return watcher_after_start(server)

    def test_should_start_no_watcher_when_tamed_macos_is_off(self, started: str) -> None:
        assert_that(started).is_empty()


class TestMacosWithTheSuitesSettings:
    @pytest.fixture(scope="class")
    @classmethod
    def started(cls, server: TmuxServer) -> str:
        return watcher_after_start(server)

    def test_should_start_no_watcher_when_a_server_keeps_the_suites_settings(self, started: str) -> None:
        assert_that(started).is_empty()


@dataclass(frozen=True)
class Stopped:
    ended: bool
    option: str


@dataclass(frozen=True)
class TurnedOff:
    ended: bool
    nap_ended: bool
    option: str


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestMacosTurnedOffWhileItWatches:
    @pytest.fixture(scope="class")
    @classmethod
    def turned_off(cls, server: TmuxServer) -> TurnedOff:
        earlier, nap = watching(server)
        server.tmux("set-option", "-g", "@tamed_macos", "off")
        plugin.load(server)
        ended = ended_at_once(server, int(earlier))
        nap_ended = ended_at_once(server, nap)
        return TurnedOff(ended, nap_ended, server.tmux("show-options", "-gq", "@tamed_macos_watch"))

    def test_should_end_the_watcher_at_once_when_tamed_macos_is_turned_off_and_tamed_loads_again(
        self, turned_off: TurnedOff
    ) -> None:
        assert_that(turned_off.ended).is_true()

    def test_should_end_the_watchers_sleep_at_once_when_tamed_macos_is_turned_off_and_tamed_loads_again(
        self, turned_off: TurnedOff
    ) -> None:
        assert_that(turned_off.nap_ended).is_true()

    def test_should_unset_tamed_macos_watch_when_tamed_macos_is_turned_off_and_tamed_loads_again(
        self, turned_off: TurnedOff
    ) -> None:
        assert_that(turned_off.option).is_empty()


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestSetupsDocumentsWatcherWhenTamedLoads:
    @pytest.fixture(scope="class")
    @classmethod
    def stopped(cls, server: TmuxServer) -> Stopped:
        earlier = start_setup_watcher(server)
        plugin.load(server)
        ended = server.wait_until(lambda: not running(earlier), WAIT_TIMEOUT)
        return Stopped(ended, server.tmux("show-options", "-gq", "@documents_access_watch"))

    def test_should_end_the_setups_watcher_when_tamed_macos_load_finds_it_running(self, stopped: Stopped) -> None:
        assert_that(stopped.ended).is_true()

    def test_should_unset_documents_access_watch_when_tamed_macos_load_finds_it_set(self, stopped: Stopped) -> None:
        assert_that(stopped.option).is_empty()


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestSetupsDocumentsWatcherStartedAfterTamedLoads:
    @pytest.fixture(scope="class")
    @classmethod
    def ended(cls, server: TmuxServer) -> bool:
        later = start_setup_watcher(server)
        start_quick_watcher(server)
        return server.wait_until(lambda: not running(later), WAIT_TIMEOUT)

    def test_should_end_the_setups_watcher_when_tamed_macos_watch_takes_its_first_look(self, ended: bool) -> None:
        assert_that(ended).is_true()


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_OFF)
class TestSetupsDocumentsWatcherWithTamedMacosOff:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer) -> bool:
        earlier = start_setup_watcher(server)
        plugin.load(server)
        time.sleep(LOOKS_WITHOUT_ACTING)
        return running(earlier)

    def test_should_keep_the_setups_watcher_when_tamed_macos_is_off(self, kept: bool) -> None:
        assert_that(kept).is_true()


@dataclass(frozen=True)
class Meta:
    status: int
    output: str
    errors: str
    preferences: dict[str, Any]


def profile(meta: bool | None = None) -> dict[str, Any]:
    return {"name": "kept"} if meta is None else {"name": "kept", OPTION_AS_META: meta}


def preferences_with(profiles: dict[str, dict[str, Any]], default: str = "Basic") -> dict[str, Any]:
    return {"Default Window Settings": default, "Startup Window Settings": "Pro", WINDOW_SETTINGS: profiles}


def option_as_meta(server: TmuxServer, preferences: dict[str, Any] | None) -> Meta:
    if preferences is not None:
        server.defaults_file.write_bytes(plistlib.dumps(preferences))
    finished = subprocess.run(
        [str(plugin.tool_path("macos")), "option-as-meta"],
        env=server.environment,
        check=False,
        capture_output=True,
        encoding="utf-8",
    )
    written = plistlib.loads(server.defaults_file.read_bytes()) if server.defaults_file.is_file() else {}
    return Meta(finished.returncode, finished.stdout, finished.stderr, written)


def meta_of(meta: Meta, name: str) -> object:
    return meta.preferences[WINDOW_SETTINGS][name].get(OPTION_AS_META)


@needs_plutil
@pytest.mark.server_stubs(str(MACOS_STUBS))
class TestOptionAsMeta:
    @pytest.fixture(scope="class")
    @classmethod
    def meta(cls, server: TmuxServer) -> Meta:
        return option_as_meta(server, preferences_with({"Basic": profile(), "Pro": profile(False)}))

    def test_should_say_which_profiles_changed_when_tamed_macos_option_as_meta_changes_them(self, meta: Meta) -> None:
        assert_that(meta.output).is_equal_to(CHANGED)

    def test_should_turn_on_the_default_profile_when_tamed_macos_option_as_meta_runs(self, meta: Meta) -> None:
        assert_that(meta_of(meta, "Basic")).is_true()

    def test_should_turn_on_the_startup_profile_when_tamed_macos_option_as_meta_runs(self, meta: Meta) -> None:
        assert_that(meta_of(meta, "Pro")).is_true()

    def test_should_keep_the_rest_of_the_profile_when_tamed_macos_option_as_meta_runs(self, meta: Meta) -> None:
        assert_that(meta.preferences[WINDOW_SETTINGS]["Pro"]["name"]).is_equal_to("kept")

    def test_should_exit_0_when_tamed_macos_option_as_meta_changes_the_profiles(self, meta: Meta) -> None:
        assert_that(meta.status).is_equal_to(0)


@needs_plutil
@pytest.mark.server_stubs(str(MACOS_STUBS))
class TestOptionAsMetaAlreadyOn:
    @pytest.fixture(scope="class")
    @classmethod
    def meta(cls, server: TmuxServer) -> Meta:
        return option_as_meta(server, preferences_with({"Basic": profile(True), "Pro": profile(True)}))

    def test_should_print_nothing_when_tamed_macos_option_as_meta_finds_nothing_to_change(self, meta: Meta) -> None:
        assert_that(meta.output).is_empty()

    def test_should_exit_0_when_tamed_macos_option_as_meta_finds_nothing_to_change(self, meta: Meta) -> None:
        assert_that(meta.status).is_equal_to(0)


@needs_plutil
@pytest.mark.server_stubs(str(MACOS_STUBS))
class TestOptionAsMetaWithAMissingProfile:
    @pytest.fixture(scope="class")
    @classmethod
    def meta(cls, server: TmuxServer) -> Meta:
        return option_as_meta(server, preferences_with({"Pro": profile()}, default="Homebrew"))

    def test_should_name_the_missing_profile_when_tamed_macos_option_as_meta_cannot_find_it(self, meta: Meta) -> None:
        assert_that(meta.output).starts_with("Terminal has no Homebrew profile yet\n")

    def test_should_still_turn_on_the_other_profile_when_tamed_macos_option_as_meta_misses_one(
        self, meta: Meta
    ) -> None:
        assert_that(meta_of(meta, "Pro")).is_true()


@needs_plutil
@pytest.mark.server_stubs(str(MACOS_STUBS))
class TestOptionAsMetaWithoutPreferences:
    @pytest.fixture(scope="class")
    @classmethod
    def meta(cls, server: TmuxServer) -> Meta:
        return option_as_meta(server, None)

    def test_should_say_terminal_has_no_basic_profile_when_tamed_macos_option_as_meta_finds_no_preferences(
        self, meta: Meta
    ) -> None:
        assert_that(meta.output).is_equal_to(NO_BASIC_PROFILE)

    def test_should_write_nothing_when_tamed_macos_option_as_meta_finds_no_preferences(self, meta: Meta) -> None:
        assert_that(meta.preferences).is_empty()

    def test_should_exit_0_when_tamed_macos_option_as_meta_finds_no_preferences(self, meta: Meta) -> None:
        assert_that(meta.status).is_equal_to(0)


@needs_plutil
@pytest.mark.server_stubs(str(MACOS_STUBS))
class TestOptionAsMetaWithUnreadablePreferences:
    @pytest.fixture(scope="class")
    @classmethod
    def meta(cls, server: TmuxServer) -> Meta:
        server.defaults_file.mkdir()
        return option_as_meta(server, None)

    def test_should_print_nothing_when_tamed_macos_option_as_meta_cannot_read_the_preferences(self, meta: Meta) -> None:
        assert_that(meta.output).is_empty()

    def test_should_exit_1_when_tamed_macos_option_as_meta_cannot_read_the_preferences(self, meta: Meta) -> None:
        assert_that(meta.status).is_equal_to(1)


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_without("plutil")
class TestOptionAsMetaWithoutPlutil:
    @pytest.fixture(scope="class")
    @classmethod
    def meta(cls, server: TmuxServer) -> Meta:
        return option_as_meta(server, None)

    def test_should_say_it_needs_macos_when_tamed_macos_option_as_meta_finds_no_plutil(self, meta: Meta) -> None:
        assert_that(meta.errors).contains(NEEDS_MACOS)

    def test_should_exit_1_when_tamed_macos_option_as_meta_finds_no_plutil(self, meta: Meta) -> None:
        assert_that(meta.status).is_equal_to(1)


def typing(character: str) -> str:
    return f"send-keys -l {character}"


def root_keys(server: TmuxServer) -> str:
    return server.tmux("list-keys", "-T", "root")


def root_binding(server: TmuxServer, key: str) -> str:
    return server.run("list-keys", "-T", "root", argument(key), check=False).stdout


def root_note(server: TmuxServer, key: str) -> str:
    return server.run("list-keys", "-N", "-T", "root", argument(key), check=False).stdout


@dataclass(frozen=True)
class Typed:
    shown: str
    notes: dict[str, str]


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON, *CHARACTER_KEYS)
class TestOptionCharacters:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> Typed:
        server.tmux("new-window", "-t", SESSION, TYPING)
        server.wait_until(lambda: screen.client_format("#{pane_current_command}") == TYPING, WAIT_TIMEOUT)
        screen.send(EM_DASH_KEY, EN_DASH_KEY, argument(ELLIPSIS_KEY))
        shown = screen.wait_for_text(EM_DASH + EN_DASH + ELLIPSIS, WAIT_TIMEOUT)
        return Typed(shown, {key: root_note(server, key) for key in (EM_DASH_KEY, EN_DASH_KEY, ELLIPSIS_KEY)})

    def test_should_type_an_em_dash_when_tamed_macos_em_dash_key_is_pressed(self, typed: Typed) -> None:
        assert_that(typed.shown).contains(EM_DASH)

    def test_should_type_an_en_dash_when_tamed_macos_en_dash_key_is_pressed(self, typed: Typed) -> None:
        assert_that(typed.shown).contains(EN_DASH)

    def test_should_type_an_ellipsis_when_tamed_macos_ellipsis_key_is_pressed(self, typed: Typed) -> None:
        assert_that(typed.shown).contains(ELLIPSIS)

    def test_should_note_the_em_dash_key_when_tamed_macos_em_dash_key_is_set(self, typed: Typed) -> None:
        assert_that(typed.notes[EM_DASH_KEY]).contains(EM_DASH_NOTE)

    def test_should_note_the_en_dash_key_when_tamed_macos_en_dash_key_is_set(self, typed: Typed) -> None:
        assert_that(typed.notes[EN_DASH_KEY]).contains(EN_DASH_NOTE)

    def test_should_note_the_ellipsis_key_when_tamed_macos_ellipsis_key_is_set(self, typed: Typed) -> None:
        assert_that(typed.notes[ELLIPSIS_KEY]).contains(ELLIPSIS_NOTE)


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON)
class TestOptionCharactersUnset:
    @pytest.fixture(scope="class")
    @classmethod
    def bound(cls, server: TmuxServer) -> str:
        return root_keys(server)

    def test_should_bind_no_key_to_an_em_dash_when_tamed_macos_em_dash_key_is_unset(self, bound: str) -> None:
        assert_that(bound).does_not_contain(typing(EM_DASH))

    def test_should_bind_no_key_to_an_en_dash_when_tamed_macos_en_dash_key_is_unset(self, bound: str) -> None:
        assert_that(bound).does_not_contain(typing(EN_DASH))

    def test_should_bind_no_key_to_an_ellipsis_when_tamed_macos_ellipsis_key_is_unset(self, bound: str) -> None:
        assert_that(bound).does_not_contain(typing(ELLIPSIS))


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_OFF, *CHARACTER_KEYS)
class TestOptionCharactersWithTamedMacosOff:
    @pytest.fixture(scope="class")
    @classmethod
    def bound(cls, server: TmuxServer) -> str:
        return root_keys(server)

    def test_should_bind_no_key_to_an_em_dash_when_tamed_macos_is_off(self, bound: str) -> None:
        assert_that(bound).does_not_contain(typing(EM_DASH))


@dataclass(frozen=True)
class KeptCharacterKeys:
    em_dash_binding: str
    en_dash_note: str
    ellipsis_binding: str


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(
    TURNED_ON,
    *CHARACTER_KEYS,
    f"bind-key -n {EM_DASH_KEY} {USER_BINDING}",
    f"bind-key -N Mine -n {EN_DASH_KEY} send-keys -l {EN_DASH}",
)
class TestOptionCharacterKeysBoundBeforeTamedLoads:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer) -> KeptCharacterKeys:
        return KeptCharacterKeys(
            root_binding(server, EM_DASH_KEY), root_note(server, EN_DASH_KEY), root_binding(server, ELLIPSIS_KEY)
        )

    def test_should_keep_the_users_binding_when_tamed_macos_em_dash_key_names_a_bound_key(
        self, kept: KeptCharacterKeys
    ) -> None:
        assert_that(kept.em_dash_binding).contains(USER_BINDING)

    def test_should_take_over_the_key_when_tamed_macos_en_dash_key_names_a_key_that_types_an_en_dash(
        self, kept: KeptCharacterKeys
    ) -> None:
        assert_that(kept.en_dash_note).contains(EN_DASH_NOTE)

    def test_should_bind_the_ellipsis_key_when_another_character_key_is_bound_already(
        self, kept: KeptCharacterKeys
    ) -> None:
        assert_that(kept.ellipsis_binding).contains(typing(ELLIPSIS))


@dataclass(frozen=True)
class RejectedCharacterKey:
    status: int
    output: str
    other_key: str


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(
    TURNED_ON, f"set -g @tamed_macos_em_dash_key {REJECTED_KEY}", f"set -g @tamed_macos_en_dash_key {EN_DASH_KEY}"
)
@pytest.mark.plugin_load_may_fail
class TestOptionCharacterKeyThatTmuxRejects:
    @pytest.fixture(scope="class")
    @classmethod
    def rejected(cls, server: TmuxServer) -> RejectedCharacterKey:
        loading = plugin.try_load(server)
        return RejectedCharacterKey(loading.returncode, loading.stdout, root_binding(server, EN_DASH_KEY))

    def test_should_report_the_failure_when_tamed_macos_em_dash_key_is_not_a_key(
        self, rejected: RejectedCharacterKey
    ) -> None:
        assert_that(rejected.status).is_not_equal_to(0)

    def test_should_name_the_rejected_key_when_tamed_macos_em_dash_key_is_not_a_key(
        self, rejected: RejectedCharacterKey
    ) -> None:
        assert_that(rejected.output).contains(REJECTED_KEY)

    def test_should_still_bind_the_en_dash_key_when_tamed_macos_em_dash_key_is_not_a_key(
        self, rejected: RejectedCharacterKey
    ) -> None:
        assert_that(rejected.other_key).contains(typing(EN_DASH))


@dataclass(frozen=True)
class ReloadedCharacterKey:
    binding: str
    note: str


@pytest.mark.server_stubs(str(MACOS_STUBS))
@pytest.mark.server_settings(TURNED_ON, *CHARACTER_KEYS)
class TestOptionCharactersLoadedTwice:
    @pytest.fixture(scope="class")
    @classmethod
    def reloaded(cls, server: TmuxServer) -> ReloadedCharacterKey:
        plugin.load(server)
        return ReloadedCharacterKey(root_binding(server, EM_DASH_KEY), root_note(server, EM_DASH_KEY))

    def test_should_keep_the_em_dash_key_when_tamed_loads_twice(self, reloaded: ReloadedCharacterKey) -> None:
        assert_that(reloaded.binding).contains(typing(EM_DASH))

    def test_should_keep_the_em_dash_keys_note_when_tamed_loads_twice(self, reloaded: ReloadedCharacterKey) -> None:
        assert_that(reloaded.note).contains(EM_DASH_NOTE)
