import subprocess
from dataclasses import dataclass
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import WINDOW, FakeAgent
from tests.support.tmux import TmuxServer

LATER_SESSION = "other"
WATCH = "watch"
WATCH_TIMEOUT = 10.0
NEXT_KEY = "a"
MENU_KEY = "S"


@dataclass(frozen=True)
class Formats:
    status_right: str
    window_status_format: str
    window_status_current_format: str

    @classmethod
    def read(cls, server: TmuxServer) -> Self:
        return cls(
            global_option(server, "status-right"),
            global_option(server, "window-status-format"),
            global_option(server, "window-status-current-format"),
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
    before: Marks
    after: Marks


def global_option(server: TmuxServer, name: str) -> str:
    return server.tmux("show-options", "-g", "-v", name)


def bindings(server: TmuxServer, key: str) -> int:
    try:
        return len(server.tmux("list-keys", "-T", "prefix", key).splitlines())
    except subprocess.CalledProcessError:
        return 0


def title_hooks(server: TmuxServer) -> int:
    lines = server.tmux("show-hooks", "-g", "-w").splitlines()
    return sum(1 for line in lines if line.startswith(f"{plugin.TITLE_HOOK}["))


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
