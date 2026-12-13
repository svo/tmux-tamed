import json
import os
import shlex
import shutil
import stat
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin
from tests.support.agent import EPOCH, WINDOW
from tests.support.claude_code import LABEL
from tests.support.tmux import TmuxServer

INSTALL = "install"
REMOVE = "--remove"
SETTINGS_NAME = "settings.json"
CONFIG_VARIABLE = "CLAUDE_CONFIG_DIR"
HIDDEN_VARIABLES = frozenset({"TMUX", "TMUX_PANE", CONFIG_VARIABLE})
IN_HOME = "home"
CONFIGURED = "config"
CONFIG_FOLDER = "claude config"
INSTALLED = "Installed the tamed hooks in {}\n"
ALREADY_INSTALLED = "The tamed hooks are already installed in {}\n"
USAGE = "usage:"
KEPT_MODE = 0o640
EARLIER = 1_000_000_000 * 1_000_000_000
STOP_HOOK = f"waiting '{LABEL}'"
OTHER_STOP = {"hooks": [{"type": "command", "command": "say done"}]}
OTHER_COMPACT = {"matcher": "auto", "hooks": [{"type": "command", "command": "notify compacting"}]}
USER_SETTINGS = {
    "model": "opus",
    "permissions": {"allow": ["Bash(git status)"]},
    "hooks": {"Stop": [OTHER_STOP], "PreCompact": [OTHER_COMPACT]},
}
INVALID_SETTINGS = b'{"model": "opus",\n'
SEVERAL_VALUES = b'{"model": "opus"}\n{"hooks": {}}\n'
TRAILING_TEXT = b'{"model": "opus"}\nopus\n'
PREVIOUS_INSTALL = Path("/opt/previous agents/bin")
PREVIOUS_WRAPPER = PREVIOUS_INSTALL / plugin.OLD_ADAPTER_COMMAND
PREVIOUS_CORE = PREVIOUS_INSTALL / plugin.OLD_CORE_COMMAND
LINKED_NAME = "claude-settings.json"
SESSION_ID = "55555555-5555-4555-8555-555555555555"
QUOTED_FOLDER = "agent's tools"
SHELL = "/bin/sh"
HOOK_INPUT = b"{}"
RESOLVED_CORE = str(plugin.SCRIPT)
INSTALL_TIMEOUT = 10.0
LOOPING_NAME = "loop.json"
UNSUFFIXED_NAME = "agent-hooks"


@dataclass(frozen=True)
class Place:
    home: Path
    environment: Mapping[str, str]
    settings: Path
    unnamed: Path

    @property
    def wrapper(self) -> Path:
        return plugin.installed(self.home, plugin.ADAPTER_COMMAND)

    @property
    def old_wrapper(self) -> Path:
        return plugin.installed(self.home, plugin.OLD_ADAPTER_COMMAND)

    @property
    def old_core(self) -> Path:
        return plugin.installed(self.home, plugin.OLD_CORE_COMMAND)


@dataclass(frozen=True)
class Run:
    status: int
    output: str
    errors: str


@dataclass(frozen=True)
class SettingsFile:
    content: bytes | None
    mode: int | None
    modified: int | None
    folder: bool
    neighbours: tuple[str, ...]
    linked: bool

    @classmethod
    def read(cls, path: Path) -> Self:
        folder = path.parent.is_dir()
        neighbours = tuple(sorted(entry.name for entry in path.parent.iterdir())) if folder else ()
        if not path.exists():
            return cls(None, None, None, folder, neighbours, path.is_symlink())
        status = path.stat()
        mode = stat.S_IMODE(status.st_mode)
        return cls(path.read_bytes(), mode, status.st_mtime_ns, folder, neighbours, path.is_symlink())

    @property
    def text(self) -> str:
        return (self.content or b"").decode("utf-8")

    @property
    def settings(self) -> dict[str, Any]:
        loaded: dict[str, Any] = json.loads(self.text)
        return loaded


@dataclass(frozen=True)
class Installed:
    run: Run
    before: SettingsFile
    after: SettingsFile
    expected: bytes
    hook: Path
    removed: tuple[str, ...]


def environment_for(home: Path, config: Path | None) -> dict[str, str]:
    environment = {name: value for name, value in os.environ.items() if name not in HIDDEN_VARIABLES}
    environment["HOME"] = str(home)
    if config is not None:
        environment[CONFIG_VARIABLE] = str(config)
    return environment


def place_for(kind: str, factory: pytest.TempPathFactory) -> Place:
    home = factory.mktemp("home")
    plugin.install(home)
    in_home = home / ".claude" / SETTINGS_NAME
    configured = factory.mktemp("config") / CONFIG_FOLDER / SETTINGS_NAME
    if kind == CONFIGURED:
        return Place(home, environment_for(home, configured.parent), configured, in_home)
    return Place(home, environment_for(home, None), in_home, configured)


@pytest.fixture(scope="class", params=(IN_HOME, CONFIGURED))
def place(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Place:
    return place_for(str(request.param), tmp_path_factory)


def require_jq() -> str:
    found = shutil.which("jq")
    if found is None:
        raise FileNotFoundError("jq is not on PATH")
    return found


def filtered(source: bytes | None, hook: Path, removed: Sequence[str] = ()) -> bytes:
    script = str(hook).removesuffix("-claude")
    arguments = ["--null-input", "--arg", "script", script, "--arg", "hook", str(hook)]
    removal = ["--args", "--", *removed]
    completed = subprocess.run(
        [require_jq(), *arguments, "--from-file", str(plugin.HOOK_FILTER), *removal],
        input=source or b"",
        check=True,
        capture_output=True,
    )
    return completed.stdout


def write_settings(path: Path, content: bytes, mode: int = KEPT_MODE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    path.chmod(mode)


def as_json(settings: Mapping[str, object]) -> bytes:
    return f"{json.dumps(settings, indent=2)}\n".encode("utf-8")


def run_install(place: Place, command: str, arguments: Sequence[str], cwd: Path | None = None) -> Run:
    completed = subprocess.run(
        [command, INSTALL, *arguments],
        env=dict(place.environment),
        cwd=cwd,
        check=False,
        capture_output=True,
        encoding="utf-8",
        timeout=INSTALL_TIMEOUT,
    )
    return Run(completed.returncode, completed.stdout, completed.stderr)


def removal_arguments(removed: Sequence[str]) -> list[str]:
    return [word for path in removed for word in (REMOVE, path)]


def install(
    place: Place,
    hook: Path,
    removed: Sequence[str] = (),
    settings: Path | None = None,
    command: str | None = None,
    cwd: Path | None = None,
) -> Installed:
    path = settings or place.settings
    arguments = [*removal_arguments(removed), *([] if settings is None else [str(settings)])]
    before = SettingsFile.read(path)
    expected = filtered(before.content, hook, (*removed, RESOLVED_CORE))
    run = run_install(place, command or str(hook), arguments, cwd)
    return Installed(run, before, SettingsFile.read(path), expected, hook, tuple(removed))


def attempt_install(place: Place, arguments: Sequence[str] = (), wrapper: Path | None = None) -> Installed:
    hook = wrapper or place.wrapper
    before = SettingsFile.read(place.settings)
    run = run_install(place, str(hook), arguments)
    return Installed(run, before, SettingsFile.read(place.settings), b"", hook, ())


def lone_link_to_the_wrapper(factory: pytest.TempPathFactory, name: str = plugin.ADAPTER_COMMAND) -> Path:
    link = factory.mktemp("lone") / name
    link.symlink_to(plugin.ADAPTER)
    return link


def wrapper_link_beside_a_folder_named_like_the_core(factory: pytest.TempPathFactory) -> Path:
    link = lone_link_to_the_wrapper(factory)
    (link.parent / plugin.CORE_COMMAND).mkdir()
    return link


def wrapper_link_beside_a_core_that_is_the_wrapper(factory: pytest.TempPathFactory) -> Path:
    link = lone_link_to_the_wrapper(factory)
    (link.parent / plugin.CORE_COMMAND).symlink_to(plugin.ADAPTER)
    return link


def wrapper_link_beside_a_copy_of_the_wrapper(factory: pytest.TempPathFactory) -> Path:
    link = lone_link_to_the_wrapper(factory)
    shutil.copy2(plugin.ADAPTER, link.parent / plugin.CORE_COMMAND)
    return link


def wrapper_in_a_linked_folder_of_relative_links(factory: pytest.TempPathFactory) -> Path:
    dots = factory.mktemp("dots")
    (dots / "plugin").symlink_to(plugin.ROOT, target_is_directory=True)
    (dots / "bin").mkdir()
    for target in (plugin.SCRIPT, plugin.ADAPTER):
        (dots / "bin" / target.name).symlink_to(Path("..") / "plugin" / target.relative_to(plugin.ROOT))
    linked = factory.mktemp("linked") / "bin"
    linked.symlink_to(dots / "bin", target_is_directory=True)
    return linked / plugin.ADAPTER_COMMAND


def wrapper_status(place: Place, wrapper: Path, *arguments: str) -> int | None:
    try:
        completed = subprocess.run(
            [str(wrapper), *arguments],
            input=HOOK_INPUT,
            env=dict(place.environment),
            check=False,
            capture_output=True,
            timeout=INSTALL_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return None
    return completed.returncode


def old_paths_of(place: Place) -> tuple[str, str]:
    return str(place.old_core), str(PREVIOUS_CORE)


def event_commands(settings: Mapping[str, Any], event: str) -> list[str]:
    groups = settings.get("hooks", {}).get(event, [])
    return [str(hook["command"]) for group in groups for hook in group.get("hooks", []) if "command" in hook]


def commands_in(settings: Mapping[str, Any]) -> list[str]:
    return [command for event in settings.get("hooks", {}) for command in event_commands(settings, event)]


def invoked_paths(settings: Mapping[str, Any]) -> set[str]:
    return {shlex.split(command)[0] for command in commands_in(settings)}


def calling(settings: Mapping[str, Any], paths: Sequence[str]) -> list[str]:
    return [command for command in commands_in(settings) if any(path in command for path in paths)]


def without_hooks(settings: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in settings.items() if key != "hooks"}


def wrapper_in_quoted_folder(factory: pytest.TempPathFactory) -> Path:
    folder = factory.mktemp("links") / QUOTED_FOLDER
    plugin.install(folder)
    return plugin.installed(folder, plugin.ADAPTER_COMMAND)


def relative_link_to_the_plugin(factory: pytest.TempPathFactory) -> Path:
    folder = factory.mktemp("relative")
    for command, target in ((plugin.CORE_COMMAND, plugin.SCRIPT), (plugin.ADAPTER_COMMAND, plugin.ADAPTER)):
        (folder / command).symlink_to(os.path.relpath(target, folder))
    return folder / plugin.ADAPTER_COMMAND


def hook_status(place: Place, command: str) -> int:
    completed = subprocess.run(
        [SHELL, "-c", command], input=HOOK_INPUT, env=dict(place.environment), check=False, capture_output=True
    )
    return completed.returncode


def previous_settings(place: Place) -> bytes:
    merged: dict[str, Any] = json.loads(filtered(as_json(USER_SETTINGS), place.old_wrapper))
    elsewhere = {"hooks": [{"type": "command", "command": f"{PREVIOUS_WRAPPER} working"}]}
    merged["hooks"]["UserPromptSubmit"].append(elsewhere)
    return as_json(merged)


class TestInstallingWithoutSettings:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        return install(place, place.wrapper)

    @pytest.fixture(scope="class")
    @classmethod
    def unnamed(cls, place: Place, installed: Installed) -> SettingsFile:
        return SettingsFile.read(place.unnamed)

    def test_should_create_the_settings_folder_when_it_is_missing(self, installed: Installed) -> None:
        assert_that(installed.after.folder).is_true()

    def test_should_create_the_settings_file_when_it_is_missing(self, installed: Installed) -> None:
        assert_that(installed.after.content).is_not_none()

    def test_should_write_the_merged_hooks_when_the_settings_file_is_missing(self, installed: Installed) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)

    def test_should_call_the_wrapper_through_its_link_when_the_install_runs_through_the_link(
        self, installed: Installed
    ) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(installed.hook)})

    def test_should_say_the_hooks_were_installed_when_the_settings_file_is_missing(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_equal_to(INSTALLED.format(place.settings))

    def test_should_exit_successfully_when_the_settings_file_is_missing(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(0)

    def test_should_report_no_error_when_the_settings_file_is_missing(self, installed: Installed) -> None:
        assert_that(installed.run.errors).is_empty()

    def test_should_leave_no_temporary_file_when_the_settings_file_is_created(self, installed: Installed) -> None:
        assert_that(installed.after.neighbours).is_equal_to((SETTINGS_NAME,))

    def test_should_leave_the_settings_the_environment_does_not_name_alone_when_the_hooks_are_installed(
        self, unnamed: SettingsFile
    ) -> None:
        assert_that(unnamed.folder).is_false()


class TestInstallingIntoExistingSettings:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        write_settings(place.settings, as_json(USER_SETTINGS))
        return install(place, place.wrapper)

    def test_should_write_the_merged_hooks_when_the_settings_file_exists(self, installed: Installed) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)

    def test_should_keep_the_other_settings_when_the_hooks_are_installed(self, installed: Installed) -> None:
        assert_that(without_hooks(installed.after.settings)).is_equal_to(without_hooks(USER_SETTINGS))

    def test_should_keep_another_hook_of_an_event_tamed_hooks_when_the_hooks_are_installed(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.settings["hooks"]["Stop"]).contains(OTHER_STOP)

    def test_should_keep_the_hooks_of_an_event_tamed_does_not_hook_when_the_hooks_are_installed(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.settings["hooks"]["PreCompact"]).is_equal_to([OTHER_COMPACT])

    def test_should_add_the_stop_hook_when_the_hooks_are_installed(self, installed: Installed) -> None:
        assert_that(event_commands(installed.after.settings, "Stop")).contains(f"{installed.hook} {STOP_HOOK}")

    def test_should_keep_the_mode_of_the_settings_file_when_the_hooks_are_installed(self, installed: Installed) -> None:
        assert_that(installed.after.mode).is_equal_to(KEPT_MODE)

    def test_should_say_the_hooks_were_installed_when_the_settings_file_exists(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_equal_to(INSTALLED.format(place.settings))

    def test_should_exit_successfully_when_the_settings_file_exists(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(0)

    def test_should_leave_no_temporary_file_when_the_settings_file_is_replaced(self, installed: Installed) -> None:
        assert_that(installed.after.neighbours).is_equal_to((SETTINGS_NAME,))


class TestInstallingTwice:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        install(place, place.wrapper)
        os.utime(place.settings, ns=(EARLIER, EARLIER))
        return install(place, place.wrapper)

    def test_should_say_the_hooks_are_already_installed_when_the_install_runs_again(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_equal_to(ALREADY_INSTALLED.format(place.settings))

    def test_should_exit_successfully_when_the_install_runs_again(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(0)

    def test_should_leave_the_settings_file_byte_for_byte_when_the_install_runs_again(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.before.content)

    def test_should_leave_the_modification_time_when_the_install_runs_again(self, installed: Installed) -> None:
        assert_that(installed.after.modified).is_equal_to(EARLIER)

    def test_should_leave_no_temporary_file_when_the_install_runs_again(self, installed: Installed) -> None:
        assert_that(installed.after.neighbours).is_equal_to((SETTINGS_NAME,))


class TestInstallingIntoInvalidSettings:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        write_settings(place.settings, INVALID_SETTINGS)
        os.utime(place.settings, ns=(EARLIER, EARLIER))
        return attempt_install(place)

    def test_should_fail_when_the_settings_file_is_not_json(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_not_equal_to(0)

    def test_should_leave_the_settings_file_as_it_was_when_it_is_not_json(self, installed: Installed) -> None:
        assert_that(installed.after.content).is_equal_to(INVALID_SETTINGS)

    def test_should_leave_no_empty_settings_file_when_it_is_not_json(self, installed: Installed) -> None:
        assert_that(installed.after.text).is_not_empty()

    def test_should_keep_the_mode_of_the_settings_file_when_it_is_not_json(self, installed: Installed) -> None:
        assert_that(installed.after.mode).is_equal_to(KEPT_MODE)

    def test_should_leave_the_modification_time_when_the_settings_file_is_not_json(self, installed: Installed) -> None:
        assert_that(installed.after.modified).is_equal_to(EARLIER)

    def test_should_name_the_settings_file_in_the_error_when_it_is_not_json(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(str(place.settings))

    def test_should_print_nothing_on_standard_output_when_the_settings_file_is_not_json(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_empty()

    def test_should_leave_no_temporary_file_when_the_settings_file_is_not_json(self, installed: Installed) -> None:
        assert_that(installed.after.neighbours).is_equal_to((SETTINGS_NAME,))


class TestInstallingIntoSettingsThatGoOnAfterTheFirstValue:
    @pytest.fixture(scope="class", params=(SEVERAL_VALUES, TRAILING_TEXT), ids=("second_value", "trailing_text"))
    @classmethod
    def installed(cls, request: pytest.FixtureRequest, place: Place) -> Installed:
        write_settings(place.settings, request.param)
        return attempt_install(place)

    def test_should_fail_when_more_follows_the_first_json_value(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_leave_the_settings_file_as_it_was_when_more_follows_the_first_json_value(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.before.content)

    def test_should_name_the_settings_file_in_the_error_when_more_follows_the_first_json_value(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(str(place.settings))

    def test_should_print_nothing_on_standard_output_when_more_follows_the_first_json_value(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_empty()


class TestRemovingTheOldCommandNames:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        write_settings(place.settings, previous_settings(place))
        return install(place, place.wrapper, old_paths_of(place))

    def test_should_find_hooks_calling_the_old_names_when_the_previous_setup_installed_them(
        self, installed: Installed
    ) -> None:
        assert_that(calling(installed.before.settings, installed.removed)).is_not_empty()

    def test_should_leave_no_hook_calling_an_old_name_when_the_old_paths_are_removed(
        self, installed: Installed
    ) -> None:
        assert_that(calling(installed.after.settings, installed.removed)).is_empty()

    def test_should_write_the_merged_hooks_when_the_old_paths_are_removed(self, installed: Installed) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)

    def test_should_keep_another_hook_when_the_old_paths_are_removed(self, installed: Installed) -> None:
        assert_that(installed.after.settings["hooks"]["Stop"]).contains(OTHER_STOP)

    def test_should_add_the_stop_hook_through_the_new_name_when_the_old_paths_are_removed(
        self, installed: Installed
    ) -> None:
        assert_that(event_commands(installed.after.settings, "Stop")).contains(f"{installed.hook} {STOP_HOOK}")

    def test_should_keep_the_other_settings_when_the_old_paths_are_removed(self, installed: Installed) -> None:
        assert_that(without_hooks(installed.after.settings)).is_equal_to(without_hooks(USER_SETTINGS))

    def test_should_exit_successfully_when_the_old_paths_are_removed(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(0)


class TestKeepingTheOldCommandNames:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        write_settings(place.settings, previous_settings(place))
        return install(place, place.wrapper)

    def test_should_keep_the_hooks_calling_the_old_names_when_no_path_is_removed(
        self, place: Place, installed: Installed
    ) -> None:
        old_paths = old_paths_of(place)

        assert_that(calling(installed.after.settings, old_paths)).is_equal_to(
            calling(installed.before.settings, old_paths)
        )


class TestInstallingThroughTheCheckout:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        named = place.home / "named" / SETTINGS_NAME
        command = f"./{plugin.ADAPTER.relative_to(plugin.ROOT)}"
        return install(place, plugin.ADAPTER, settings=named, command=command, cwd=plugin.ROOT)

    @pytest.fixture(scope="class")
    @classmethod
    def environment_settings(cls, place: Place, installed: Installed) -> SettingsFile:
        return SettingsFile.read(place.settings)

    def test_should_call_the_checkout_path_when_the_install_runs_from_the_checkout(self, installed: Installed) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(plugin.ADAPTER)})

    def test_should_write_the_settings_file_it_is_given_when_a_settings_file_is_named(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)

    def test_should_leave_the_settings_of_the_environment_alone_when_a_settings_file_is_named(
        self, environment_settings: SettingsFile
    ) -> None:
        assert_that(environment_settings.folder).is_false()

    def test_should_exit_successfully_when_the_install_runs_from_the_checkout(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(0)


class TestInstallingThroughAChainOfLinks:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        folder = tmp_path_factory.mktemp("links")
        for command in (plugin.CORE_COMMAND, plugin.ADAPTER_COMMAND):
            (folder / command).symlink_to(os.path.relpath(plugin.installed(place.home, command), folder))
        return install(place, folder / plugin.ADAPTER_COMMAND)

    def test_should_call_the_first_link_when_the_install_runs_through_a_chain_of_links(
        self, installed: Installed
    ) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(installed.hook)})

    def test_should_find_the_hook_filter_when_the_install_runs_through_a_chain_of_links(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)

    def test_should_exit_successfully_when_the_install_runs_through_a_chain_of_links(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.status).is_equal_to(0)


class TestInstallingThroughAFolderThatNeedsQuoting:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return install(place, wrapper_in_quoted_folder(tmp_path_factory))

    @pytest.fixture(scope="class")
    @classmethod
    def stop_status(cls, place: Place, installed: Installed) -> int:
        return hook_status(place, event_commands(installed.after.settings, "Stop")[0])

    def test_should_call_the_wrapper_as_one_shell_word_when_its_folder_needs_quoting(
        self, installed: Installed
    ) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(installed.hook)})

    def test_should_run_the_installed_hook_when_the_wrapper_folder_needs_quoting(self, stop_status: int) -> None:
        assert_that(stop_status).is_equal_to(0)

    def test_should_write_the_merged_hooks_when_the_wrapper_folder_needs_quoting(self, installed: Installed) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)


class TestInstallingTwiceThroughAFolderThatNeedsQuoting:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        wrapper = wrapper_in_quoted_folder(tmp_path_factory)
        install(place, wrapper)
        return install(place, wrapper)

    def test_should_say_the_hooks_are_already_installed_when_the_install_runs_again_through_a_folder_that_needs_quoting(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_equal_to(ALREADY_INSTALLED.format(place.settings))

    def test_should_leave_the_settings_file_byte_for_byte_when_the_install_runs_again_through_a_folder_that_needs_quoting(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.before.content)


def install_through_a_link_after_the_plugin_folder(place: Place, link: Path) -> Installed:
    install(place, plugin.ADAPTER)
    return install(place, link)


class LinkAfterThePluginFolderBehaviour:
    def test_should_find_the_hooks_of_the_plugin_folder_when_the_install_runs_through_a_link_after_it(
        self, installed: Installed
    ) -> None:
        assert_that(calling(installed.before.settings, [RESOLVED_CORE])).is_not_empty()

    def test_should_call_only_the_link_when_the_install_runs_through_it_after_the_plugin_folder(
        self, installed: Installed
    ) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(installed.hook)})

    def test_should_write_the_merged_hooks_when_the_install_runs_through_a_link_after_the_plugin_folder(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)


class TestInstallingThroughALinkAfterThePluginFolder(LinkAfterThePluginFolderBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        return install_through_a_link_after_the_plugin_folder(place, place.wrapper)


class TestInstallingThroughARelativeLinkAfterThePluginFolder(LinkAfterThePluginFolderBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return install_through_a_link_after_the_plugin_folder(place, relative_link_to_the_plugin(tmp_path_factory))


class TestInstallingThroughThePluginFolderAfterALink:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        install(place, place.wrapper)
        return install(place, plugin.ADAPTER, (str(plugin.installed(place.home)),))

    def test_should_call_only_the_plugin_folder_when_the_link_is_removed_after_installing_through_it(
        self, installed: Installed
    ) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(plugin.ADAPTER)})


class TestInstallingIntoLinkedSettings:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        target = place.home / "dotfiles" / LINKED_NAME
        write_settings(target, as_json(USER_SETTINGS))
        place.settings.parent.mkdir(parents=True, exist_ok=True)
        place.settings.symlink_to(target)
        return install(place, place.wrapper)

    @pytest.fixture(scope="class")
    @classmethod
    def target(cls, place: Place, installed: Installed) -> SettingsFile:
        return SettingsFile.read(place.home / "dotfiles" / LINKED_NAME)

    def test_should_keep_the_link_when_the_settings_file_is_a_link(self, installed: Installed) -> None:
        assert_that(installed.after.linked).is_true()

    def test_should_write_the_merged_hooks_into_the_target_when_the_settings_file_is_a_link(
        self, installed: Installed, target: SettingsFile
    ) -> None:
        assert_that(target.content).is_equal_to(installed.expected)

    def test_should_keep_the_mode_of_the_target_when_the_settings_file_is_a_link(self, target: SettingsFile) -> None:
        assert_that(target.mode).is_equal_to(KEPT_MODE)

    def test_should_leave_no_temporary_file_next_to_the_target_when_the_settings_file_is_a_link(
        self, target: SettingsFile
    ) -> None:
        assert_that(target.neighbours).is_equal_to((LINKED_NAME,))


class TestInstallingIntoSettingsThatLinkInALoop:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        place.settings.parent.mkdir(parents=True, exist_ok=True)
        place.settings.symlink_to(LOOPING_NAME)
        (place.settings.parent / LOOPING_NAME).symlink_to(SETTINGS_NAME)
        return attempt_install(place)

    def test_should_fail_when_the_settings_file_is_a_link_in_a_loop(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_name_the_settings_file_in_the_error_when_it_is_a_link_in_a_loop(
        self, place: Place, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(str(place.settings))

    def test_should_keep_the_link_when_the_settings_file_is_a_link_in_a_loop(self, installed: Installed) -> None:
        assert_that(installed.after.linked).is_true()

    def test_should_leave_the_folder_as_it_was_when_the_settings_file_is_a_link_in_a_loop(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.neighbours).is_equal_to((LOOPING_NAME, SETTINGS_NAME))

    def test_should_print_nothing_on_standard_output_when_the_settings_file_is_a_link_in_a_loop(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_empty()


class TestInstallingThroughALinkWithoutTheCoreNextToIt:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return attempt_install(place, wrapper=lone_link_to_the_wrapper(tmp_path_factory))

    def test_should_fail_when_no_core_is_next_to_the_wrapper_link(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_name_the_missing_core_in_the_error_when_no_core_is_next_to_the_wrapper_link(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(str(installed.hook.parent / plugin.CORE_COMMAND))

    def test_should_create_no_settings_folder_when_no_core_is_next_to_the_wrapper_link(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.folder).is_false()

    def test_should_print_nothing_on_standard_output_when_no_core_is_next_to_the_wrapper_link(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_empty()


class TestInstallingThroughALinkBesideAFolderNamedLikeTheCore:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return attempt_install(place, wrapper=wrapper_link_beside_a_folder_named_like_the_core(tmp_path_factory))

    def test_should_fail_when_the_core_beside_the_wrapper_link_is_a_folder(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_name_the_core_in_the_error_when_the_core_beside_the_wrapper_link_is_a_folder(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(str(installed.hook.parent / plugin.CORE_COMMAND))

    def test_should_create_no_settings_folder_when_the_core_beside_the_wrapper_link_is_a_folder(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.folder).is_false()


class TestInstallingThroughALinkBesideACoreThatIsTheWrapper:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return attempt_install(place, wrapper=wrapper_link_beside_a_core_that_is_the_wrapper(tmp_path_factory))

    def test_should_fail_when_the_core_beside_the_wrapper_link_is_the_wrapper(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_name_the_core_in_the_error_when_the_core_beside_the_wrapper_link_is_the_wrapper(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(str(installed.hook.parent / plugin.CORE_COMMAND))

    def test_should_create_no_settings_folder_when_the_core_beside_the_wrapper_link_is_the_wrapper(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.folder).is_false()


class TestInstallingThroughALinkBesideACopyOfTheWrapper:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return attempt_install(place, wrapper=wrapper_link_beside_a_copy_of_the_wrapper(tmp_path_factory))

    def test_should_fail_when_the_core_beside_the_wrapper_link_is_a_copy_of_the_wrapper(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_create_no_settings_folder_when_the_core_beside_the_wrapper_link_is_a_copy_of_the_wrapper(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.folder).is_false()


class TestInstallingThroughRelativeLinksInALinkedFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return install(place, wrapper_in_a_linked_folder_of_relative_links(tmp_path_factory))

    def test_should_exit_successfully_when_the_links_are_relative_in_a_linked_folder(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.status).is_equal_to(0)

    def test_should_write_the_merged_hooks_when_the_links_are_relative_in_a_linked_folder(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.content).is_equal_to(installed.expected)

    def test_should_call_the_link_when_the_links_are_relative_in_a_linked_folder(self, installed: Installed) -> None:
        assert_that(invoked_paths(installed.after.settings)).is_equal_to({str(installed.hook)})


class TestRunningTheWrapperUnderANameWithoutTheClaudeSuffix:
    @pytest.fixture(scope="class")
    @classmethod
    def status(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> int | None:
        return wrapper_status(place, lone_link_to_the_wrapper(tmp_path_factory, UNSUFFIXED_NAME), "working")

    def test_should_stop_with_an_error_when_the_wrapper_runs_under_a_name_without_the_claude_suffix(
        self, status: int | None
    ) -> None:
        assert_that(status).is_equal_to(1)


class TestInstallingThroughALinkWhoseNameLacksTheClaudeSuffix:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place, tmp_path_factory: pytest.TempPathFactory) -> Installed:
        return attempt_install(place, wrapper=lone_link_to_the_wrapper(tmp_path_factory, UNSUFFIXED_NAME))

    def test_should_fail_when_the_wrapper_link_lacks_the_claude_suffix(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_equal_to(1)

    def test_should_name_the_link_in_the_error_when_the_wrapper_link_lacks_the_claude_suffix(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.errors).contains(UNSUFFIXED_NAME)

    def test_should_create_no_settings_folder_when_the_wrapper_link_lacks_the_claude_suffix(
        self, installed: Installed
    ) -> None:
        assert_that(installed.after.folder).is_false()

    def test_should_print_nothing_on_standard_output_when_the_wrapper_link_lacks_the_claude_suffix(
        self, installed: Installed
    ) -> None:
        assert_that(installed.run.output).is_empty()


class TestInstallingWithoutAPathToRemove:
    @pytest.fixture(scope="class")
    @classmethod
    def installed(cls, place: Place) -> Installed:
        return attempt_install(place, [REMOVE])

    def test_should_fail_when_remove_has_no_path(self, installed: Installed) -> None:
        assert_that(installed.run.status).is_not_equal_to(0)

    def test_should_show_the_usage_when_remove_has_no_path(self, installed: Installed) -> None:
        assert_that(installed.run.errors).starts_with(USAGE)

    def test_should_create_no_settings_folder_when_remove_has_no_path(self, installed: Installed) -> None:
        assert_that(installed.after.folder).is_false()


@dataclass(frozen=True)
class OldNameHooks:
    waiting: str
    label: str
    resume: str
    working: str


class TestHooksThroughTheOldWrapperName:
    @pytest.fixture(scope="class")
    @classmethod
    def hooked(cls, server: TmuxServer) -> OldNameHooks:
        fake = agent.start_in_window(server, WINDOW, plugin.installed(server.home, plugin.OLD_ADAPTER_COMMAND))
        fake.session(SESSION_ID)
        waiting = claude_code.start_session(fake)
        label = fake.option("@agent_label")
        resume = fake.option("@agent_resume")
        return OldNameHooks(waiting, label, resume, claude_code.prompt(fake))

    def test_should_mark_the_pane_waiting_when_the_old_wrapper_name_starts_the_session(
        self, hooked: OldNameHooks
    ) -> None:
        assert_that(hooked.waiting).matches(EPOCH)

    def test_should_label_the_pane_when_the_old_wrapper_name_starts_the_session(self, hooked: OldNameHooks) -> None:
        assert_that(hooked.label).is_equal_to(LABEL)

    def test_should_record_the_session_when_the_old_wrapper_name_starts_the_session(self, hooked: OldNameHooks) -> None:
        assert_that(hooked.resume).is_equal_to(claude_code.resume_command(SESSION_ID))

    def test_should_mark_the_pane_working_when_the_old_wrapper_name_submits_a_prompt(
        self, hooked: OldNameHooks
    ) -> None:
        assert_that(hooked.working).matches(EPOCH)
