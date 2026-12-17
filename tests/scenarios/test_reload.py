from dataclasses import dataclass
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import EPOCH, WINDOW, FakeAgent
from tests.support.screen import STATUS_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

LATER_SESSION = "other"
WATCH = "watch"
WATCH_TIMEOUT = 10.0
NEXT_KEY = "a"
MENU_KEY = "S"
UPGRADE_QUIET_SECONDS = 3
CHANGED_QUIET = "7"
QUIET_OBSERVE = "observe quiet"
QUIET_TIMEOUT = 15.0
HOOK_SCOPES = (("-g",), ("-g", "-w"), ("-g", "-p"))
REDRAW_OPTION = "@tamed_redraw"
REDRAW_EVENTS = (
    "after-kill-pane",
    "after-swap-window",
    "pane-exited",
    "pane-moved",
    "session-closed",
    "session-renamed",
    "window-linked",
    "window-unlinked",
)
EARLIER_CONDITION = "#{?@agent_working,#{?#{e|>:#{t/d:pane_last_output_time},15},quiet,live},}"
EARLIER_STATUS_PART = "#{E:@agent_status_right}"
NARROW_CLIENT = "80"
ONE_WAITING = " 1 waiting "


@dataclass(frozen=True)
class Formats:
    status_right: str
    window_status_format: str
    window_status_current_format: str

    @classmethod
    def read(cls, server: TmuxServer) -> Self:
        return cls(
            server.global_option("status-right"),
            server.global_option("window-status-format"),
            server.global_option("window-status-current-format"),
        )


@dataclass(frozen=True)
class Marks:
    waiting: str
    working: str
    label: str
    command: str

    @classmethod
    def read(cls, fake: FakeAgent) -> Self:
        return cls(
            fake.option("@agent_waiting"),
            fake.option("@agent_working"),
            fake.option("@agent_label"),
            fake.option("@agent_command"),
        )


@dataclass(frozen=True)
class Reload:
    first: Formats
    second: Formats
    first_session_watch_hooks: int
    later_session_watch_hooks: int
    next_bindings: int
    menu_bindings: int
    title_hooks: int
    redraw_hooks: tuple[str, ...]
    before: Marks
    after: Marks


def bindings(server: TmuxServer, key: str) -> int:
    return len(server.binding(key).splitlines())


def title_hooks(server: TmuxServer) -> int:
    lines = server.tmux("show-hooks", "-g", "-w").splitlines()
    return sum(1 for line in lines if line.startswith(f"{plugin.TITLE_HOOK}["))


def redraw_hooks(server: TmuxServer) -> tuple[str, ...]:
    lines = [line for scope in HOOK_SCOPES for line in server.tmux("show-hooks", *scope).splitlines()]
    return tuple(sorted(line.split("[", 1)[0] for line in lines if REDRAW_OPTION in line))


def watch_running(server: TmuxServer) -> bool:
    return plugin.pids_running(server, WATCH) != []


def settle(server: TmuxServer) -> None:
    server.wait_until(lambda: not watch_running(server), WATCH_TIMEOUT)


def source_again(server: TmuxServer) -> None:
    plugin.load(server)
    server.wait_until(lambda: watch_running(server), WATCH_TIMEOUT)
    settle(server)


def add_session(server: TmuxServer, name: str) -> None:
    server.tmux("new-session", "-d", "-s", name)
    server.wait_until(lambda: plugin.watch_hooks(server, name) > 0, WATCH_TIMEOUT)


class TestReload:
    @pytest.fixture(scope="class")
    @classmethod
    def reloaded(cls, server: TmuxServer) -> Reload:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        add_session(server, LATER_SESSION)
        settle(server)
        first = Formats.read(server)
        before = Marks.read(fake)
        source_again(server)
        return Reload(
            first,
            Formats.read(server),
            plugin.watch_hooks(server, tmux.SESSION),
            plugin.watch_hooks(server, LATER_SESSION),
            bindings(server, NEXT_KEY),
            bindings(server, MENU_KEY),
            title_hooks(server),
            redraw_hooks(server),
            before,
            Marks.read(fake),
        )

    def test_should_keep_one_watch_hook_on_the_first_session_when_the_conf_is_sourced_twice(
        self, reloaded: Reload
    ) -> None:
        assert_that(reloaded.first_session_watch_hooks).is_equal_to(1)

    def test_should_keep_one_watch_hook_on_a_later_session_when_the_conf_is_sourced_twice(
        self, reloaded: Reload
    ) -> None:
        assert_that(reloaded.later_session_watch_hooks).is_equal_to(1)

    def test_should_keep_one_binding_for_the_next_key_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.next_bindings).is_equal_to(1)

    def test_should_keep_one_binding_for_the_menu_key_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.menu_bindings).is_equal_to(1)

    def test_should_keep_one_title_hook_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.title_hooks).is_equal_to(1)

    def test_should_keep_one_tamed_redraw_hook_for_each_redrawing_event_when_the_conf_is_sourced_twice(
        self, reloaded: Reload
    ) -> None:
        assert_that(reloaded.redraw_hooks).is_equal_to(REDRAW_EVENTS)

    def test_should_keep_the_status_right_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.second.status_right).is_equal_to(reloaded.first.status_right)

    def test_should_keep_the_window_status_format_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.second.window_status_format).is_equal_to(reloaded.first.window_status_format)

    def test_should_keep_the_current_window_status_format_when_the_conf_is_sourced_twice(
        self, reloaded: Reload
    ) -> None:
        assert_that(reloaded.second.window_status_current_format).is_equal_to(
            reloaded.first.window_status_current_format
        )

    def test_should_keep_the_waiting_time_of_a_waiting_pane_when_the_conf_is_sourced_twice(
        self, reloaded: Reload
    ) -> None:
        assert_that(reloaded.after.waiting).is_equal_to(reloaded.before.waiting)

    def test_should_keep_the_label_of_a_waiting_pane_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.after.label).is_equal_to(reloaded.before.label)

    def test_should_keep_the_agent_command_of_a_waiting_pane_when_the_conf_is_sourced_twice(
        self, reloaded: Reload
    ) -> None:
        assert_that(reloaded.after.command).is_equal_to(reloaded.before.command)

    def test_should_not_mark_a_waiting_pane_working_when_the_conf_is_sourced_twice(self, reloaded: Reload) -> None:
        assert_that(reloaded.after.working).is_empty()


@dataclass(frozen=True)
class Subscribed:
    count: int
    command: str

    @classmethod
    def read(cls, server: TmuxServer, session: str) -> Self:
        return cls(len(plugin.subscriptions(server, session)), plugin.subscription_command(server, session))


@dataclass(frozen=True)
class QuietObservers:
    new_path: frozenset[int]
    old_path: frozenset[int]
    waiting: str


@dataclass(frozen=True)
class Upgrade:
    old_path: str
    hooks_before: tuple[str, ...]
    first_before: Subscribed
    first: Subscribed
    later: Subscribed
    hooks: tuple[str, ...]
    keys: tuple[str, ...]
    before: Marks
    after: Marks
    observers: QuietObservers


def every_hook(server: TmuxServer) -> str:
    sessions = server.tmux("list-sessions", "-F", "#{session_name}").split()
    scopes = [*HOOK_SCOPES, *(("-t", session) for session in sessions)]
    return "\n".join(server.tmux("show-hooks", *scope) for scope in scopes)


def old_paths_in(server: TmuxServer, text: str) -> tuple[str, ...]:
    return tuple(str(path) for path in plugin.old_core_paths(server) if str(path) in text)


def settle_first_load(server: TmuxServer) -> None:
    server.wait_until(lambda: plugin.watch_hooks(server) > 0, WATCH_TIMEOUT)
    settle(server)


def observe_going_quiet(server: TmuxServer, fake: FakeAgent) -> QuietObservers:
    old_core = plugin.installed(server.home, plugin.OLD_CORE_COMMAND)
    new_path: set[int] = set()
    old_path: set[int] = set()

    def marked_waiting() -> bool:
        new_path.update(plugin.pids_running_as(server, (plugin.SCRIPT,), QUIET_OBSERVE))
        old_path.update(plugin.pids_running_as(server, (old_core,), QUIET_OBSERVE))
        return fake.option("@agent_waiting") != ""

    fake.print_and_wait()
    claude_code.prompt(fake)
    fake.print_and_wait(2)
    server.wait_until(marked_waiting, QUIET_TIMEOUT)
    return QuietObservers(frozenset(new_path), frozenset(old_path), fake.option("@agent_waiting"))


@pytest.mark.previous_setup
@pytest.mark.server_settings(f"set -g @tamed_quiet {UPGRADE_QUIET_SECONDS}")
class TestUpgrade:
    @pytest.fixture(scope="class")
    @classmethod
    def upgraded(cls, server: TmuxServer) -> Upgrade:
        settle_first_load(server)
        fake = agent.start_in_window(server, WINDOW, plugin.installed(server.home, plugin.OLD_ADAPTER_COMMAND))
        claude_code.start_session(fake)
        add_session(server, LATER_SESSION)
        settle(server)
        hooks_before = old_paths_in(server, every_hook(server))
        first_before = Subscribed.read(server, tmux.SESSION)
        before = Marks.read(fake)
        source_again(server)
        return Upgrade(
            str(plugin.installed(server.home, plugin.OLD_CORE_COMMAND)),
            hooks_before,
            first_before,
            Subscribed.read(server, tmux.SESSION),
            Subscribed.read(server, LATER_SESSION),
            old_paths_in(server, every_hook(server)),
            old_paths_in(server, server.bindings()),
            before,
            Marks.read(fake),
            observe_going_quiet(server, fake),
        )

    def test_should_subscribe_through_the_old_path_when_the_previous_setup_is_loaded(self, upgraded: Upgrade) -> None:
        assert_that(upgraded.first_before.command).contains(upgraded.old_path)

    def test_should_have_hooks_calling_the_old_path_when_the_previous_setup_is_loaded(self, upgraded: Upgrade) -> None:
        assert_that(upgraded.hooks_before).is_not_empty()

    def test_should_keep_one_subscription_on_the_first_session_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.first.count).is_equal_to(1)

    def test_should_keep_one_subscription_on_a_later_session_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.later.count).is_equal_to(1)

    def test_should_subscribe_the_first_session_through_the_new_path_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.first.command).contains(str(plugin.SCRIPT))

    def test_should_subscribe_a_later_session_through_the_new_path_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.later.command).contains(str(plugin.SCRIPT))

    def test_should_leave_no_hook_calling_the_old_path_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.hooks).is_empty()

    def test_should_leave_no_key_calling_the_old_path_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.keys).is_empty()

    def test_should_observe_a_quiet_pane_once_through_the_new_path_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.observers.new_path).is_length(1)

    def test_should_never_observe_a_quiet_pane_through_the_old_path_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.observers.old_path).is_empty()

    def test_should_mark_a_quiet_pane_waiting_when_the_previous_setup_is_upgraded(self, upgraded: Upgrade) -> None:
        assert_that(upgraded.observers.waiting).matches(EPOCH)

    def test_should_keep_the_waiting_time_of_a_waiting_pane_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.after.waiting).is_equal_to(upgraded.before.waiting)

    def test_should_keep_the_label_of_a_waiting_pane_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.after.label).is_equal_to(upgraded.before.label)

    def test_should_keep_the_agent_command_of_a_waiting_pane_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.after.command).is_equal_to(upgraded.before.command)

    def test_should_not_mark_a_waiting_pane_working_when_the_previous_setup_is_upgraded(
        self, upgraded: Upgrade
    ) -> None:
        assert_that(upgraded.after.working).is_empty()


@dataclass(frozen=True)
class QuietReload:
    first_session_subscriptions: int
    later_session_subscriptions: int
    quiet: str


class TestReloadWithChangedQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def reloaded(cls, server: TmuxServer) -> QuietReload:
        add_session(server, LATER_SESSION)
        settle(server)
        server.tmux("set-option", "-g", "@tamed_quiet", CHANGED_QUIET)
        source_again(server)
        return QuietReload(
            len(plugin.subscriptions(server, tmux.SESSION)),
            len(plugin.subscriptions(server, LATER_SESSION)),
            server.global_option("@tamed_quiet"),
        )

    def test_should_keep_one_subscription_on_the_first_session_when_the_plugin_loads_again_with_another_quiet_period(
        self, reloaded: QuietReload
    ) -> None:
        assert_that(reloaded.first_session_subscriptions).is_equal_to(1)

    def test_should_keep_one_subscription_on_a_later_session_when_the_plugin_loads_again_with_another_quiet_period(
        self, reloaded: QuietReload
    ) -> None:
        assert_that(reloaded.later_session_subscriptions).is_equal_to(1)

    def test_should_keep_the_changed_quiet_period_when_the_plugin_loads_again_with_another_quiet_period(
        self, reloaded: QuietReload
    ) -> None:
        assert_that(reloaded.quiet).is_equal_to(CHANGED_QUIET)


@dataclass(frozen=True)
class Resubscribed:
    own: tuple[str, ...]
    earlier: tuple[str, ...]
    after: tuple[str, ...]
    command: str


def subscribe_with_earlier_condition(server: TmuxServer) -> None:
    old_core = plugin.installed(server.home, plugin.OLD_CORE_COMMAND)
    command = f"run-shell -b \"TMUX_PANE=#{{hook_pane}} '{old_core}' observe #{{hook_value}}\""
    server.tmux("set-hook", "-t", tmux.SESSION, "-B", f"{plugin.WATCH_HOOK}:%*:{EARLIER_CONDITION}", command)


class TestEarlierCondition:
    @pytest.fixture(scope="class")
    @classmethod
    def resubscribed(cls, server: TmuxServer) -> Resubscribed:
        settle_first_load(server)
        own = tuple(plugin.subscriptions(server))
        subscribe_with_earlier_condition(server)
        earlier = tuple(plugin.subscriptions(server))
        source_again(server)
        return Resubscribed(own, earlier, tuple(plugin.subscriptions(server)), plugin.subscription_command(server))

    def test_should_hold_only_the_earlier_condition_when_an_earlier_version_subscribed_the_session(
        self, resubscribed: Resubscribed
    ) -> None:
        assert_that(resubscribed.earlier).is_equal_to((f"{plugin.WATCH_HOOK}:%*:{EARLIER_CONDITION}",))

    def test_should_keep_one_subscription_when_the_plugin_loads_after_an_earlier_condition(
        self, resubscribed: Resubscribed
    ) -> None:
        assert_that(resubscribed.after).is_length(1)

    def test_should_replace_the_earlier_condition_with_its_own_when_the_plugin_loads_after_it(
        self, resubscribed: Resubscribed
    ) -> None:
        assert_that(resubscribed.after).is_equal_to(resubscribed.own)

    def test_should_subscribe_through_the_new_path_when_the_plugin_loads_after_an_earlier_condition(
        self, resubscribed: Resubscribed
    ) -> None:
        assert_that(resubscribed.command).contains(str(plugin.SCRIPT))


class TestReloadOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, server: TmuxServer, screen: Screen) -> str:
        fake = agent.start_in_session(server, LATER_SESSION)
        claude_code.start_session(fake)
        source_again(server)
        screen.resize(NARROW_CLIENT)
        return screen.wait_for_text(ONE_WAITING, STATUS_TIMEOUT).rsplit("\n", 1)[-1]

    def test_should_show_the_waiting_count_once_when_the_plugin_loads_again_on_a_narrow_client(
        self, shown: str
    ) -> None:
        assert_that(shown.count(ONE_WAITING)).is_equal_to(1)


@dataclass(frozen=True)
class EarlierStatusPart:
    earlier: str
    after: str


class TestReloadOverAnEarlierStatusPart:
    @pytest.fixture(scope="class")
    @classmethod
    def reloaded(cls, server: TmuxServer) -> EarlierStatusPart:
        earlier = EARLIER_STATUS_PART + server.default_option("status-right")
        server.tmux("set-option", "-g", "status-right", earlier)
        source_again(server)
        return EarlierStatusPart(earlier, server.global_option("status-right"))

    def test_should_keep_the_status_part_an_earlier_version_added_when_the_plugin_loads_over_it(
        self, reloaded: EarlierStatusPart
    ) -> None:
        assert_that(reloaded.after).is_equal_to(reloaded.earlier)
