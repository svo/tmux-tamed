import os
import platform
import re
import secrets
import shutil
import subprocess
import time
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

TMUX = shutil.which("tmux")
MINIMUM_VERSION = (3, 8)
VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)")
STUBS = Path(__file__).resolve().parent / "stubs"
FAKES = Path(__file__).resolve().parent / "fakes"
MACOS_STUBS = Path(__file__).resolve().parent / "macos"
RECORDING = Path(__file__).resolve().parent / "recording"
LATE_FZF = Path(__file__).resolve().parent / "late_fzf"
LATE_FZF_NOTICE = "fzf starts once a key waits"
PRIVATE_VARIABLES = ("TMUX", "TMUX_PANE")
EDITOR_VARIABLES = ("VISUAL", "EDITOR")
DATA_VARIABLES = ("XDG_DATA_HOME", "XDG_STATE_HOME")
APPLICATION_VARIABLES = ("__CFBundleIdentifier",)
STUB_EDITOR = "vi"
FRONT_PID_FILE_VARIABLE = "FAKE_FRONT_PID_FILE"
FRONT_GATE_FILE_VARIABLE = "FAKE_FRONT_GATE_FILE"
PS_GATE_FILE_VARIABLE = "FAKE_PS_GATE_FILE"
WAKE_FILE_VARIABLE = "FAKE_WAKE_FILE"
WAKE_GATE_FILE_VARIABLE = "FAKE_WAKE_GATE_FILE"
CLOCK_FILE_VARIABLE = "FAKE_CLOCK_FILE"
OPENED_FILE_VARIABLE = "FAKE_OPENED_FILE"
EDITED_FILE_VARIABLE = "FAKE_EDITED_FILE"
TYPED_FILE_VARIABLE = "FAKE_TYPED_FILE"
VAGRANT_FILE_VARIABLE = "FAKE_VAGRANT_FILE"
AGENT_FILE_VARIABLE = "FAKE_AGENT_FILE"
MACOS_FILE_VARIABLE = "FAKE_MACOS_FILE"
BLOCKED_FILE_VARIABLE = "FAKE_BLOCKED_FILE"
DEFAULTS_FILE_VARIABLE = "FAKE_DEFAULTS_FILE"
CAPTURED_FILE_VARIABLE = "FAKE_CAPTURED_FILE"
UNIT = "\x1f"
VERSION_VARIABLE = "FAKE_TMUX_VERSION"
FORMAT_VERSION_VARIABLE = "FAKE_TMUX_FORMAT_VERSION"
CALLS_VARIABLE = "FAKE_TMUX_CALLS"
ATTACHED_VARIABLE = "FAKE_TMUX_ATTACHED"
REAL_TMUX_VARIABLE = "FAKE_TMUX_REAL"
MACOS_ONLY_COMMANDS = ("lsappinfo", "sysctl")
DEFAULT_SHELL = "set -g default-shell /bin/sh"
NO_DOCUMENTS_WATCHER = "set -g @tamed_macos off"
SESSION = "main"
WIDTH = "200"
HEIGHT = "50"
FIRE_COUNTS = "#{option_name} #{hook_fire_count}"


def require_tmux() -> str:
    if TMUX is None:
        raise FileNotFoundError("tmux is not on PATH")
    return TMUX


def version_of(executable: str) -> tuple[int, int]:
    output = subprocess.run([executable, "-V"], check=True, capture_output=True, text=True).stdout
    match = VERSION_PATTERN.search(output)
    if match is None:
        raise ValueError(f"cannot read a tmux version from {output!r}")
    return int(match.group(1)), int(match.group(2))


def locale_for(system: str) -> str:
    return "en_US.UTF-8" if system == "Darwin" else "C.UTF-8"


def wait_until(predicate: Callable[[], bool], timeout: float = 10.0, interval: float = 0.1) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        if predicate():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval)


def recording_path() -> str:
    return os.pathsep.join([str(RECORDING), os.environ["PATH"]])


def recording_environment(
    calls: Path, version: str, format_version: str | None = None, attached: int = 0
) -> dict[str, str]:
    environment = {name: value for name, value in os.environ.items() if name not in PRIVATE_VARIABLES}
    environment["PATH"] = recording_path()
    environment[VERSION_VARIABLE] = version
    environment[CALLS_VARIABLE] = str(calls)
    environment[ATTACHED_VARIABLE] = str(attached)
    if format_version is not None:
        environment[FORMAT_VERSION_VARIABLE] = format_version
    return environment


def reporting_environment(version: str) -> dict[str, str]:
    return {"PATH": recording_path(), VERSION_VARIABLE: version, REAL_TMUX_VARIABLE: TMUX or ""}


def provides(directory: str, commands: Collection[str]) -> bool:
    return any(shutil.which(command, path=directory) for command in commands)


def mirror_without(directory: str, commands: Collection[str], mirror: Path) -> str:
    mirror.mkdir(parents=True)
    for entry in os.scandir(directory):
        if entry.name not in commands:
            (mirror / entry.name).symlink_to(entry.path)
    return str(mirror)


def path_without(directories: Sequence[str], commands: Collection[str], mirrors: Path) -> list[str]:
    return [
        mirror_without(directory, commands, mirrors / str(index)) if provides(directory, commands) else directory
        for index, directory in enumerate(directories)
    ]


def writers_of(fifo: Path) -> list[int]:
    try:
        return [os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)]
    except OSError:
        return []


@contextmanager
def gate_held(gate: Path, timeout: float) -> Iterator[bool]:
    writers: list[int] = []

    def asked() -> bool:
        writers.extend(writers_of(gate))
        return bool(writers)

    held = wait_until(asked, timeout)
    try:
        yield held
    finally:
        gate.unlink(missing_ok=True)
        for writer in writers:
            os.close(writer)


def display_arguments(fmt: str, target: str | None) -> list[str]:
    arguments = ["display-message", "-p"]
    if target is not None:
        arguments += ["-t", target]
    return [*arguments, fmt]


def argument(word: str) -> str:
    return word.removesuffix(";") + "\\;" if word.endswith(";") else word


def recorded_calls(record: Path) -> list[list[str]]:
    if not record.exists():
        return []
    return [line.split(UNIT) for line in record.read_text(encoding="utf-8").splitlines()]


class TmuxServer:
    def __init__(
        self,
        work: Path,
        home: Path,
        variables: Mapping[str, str] | None = None,
        missing: Collection[str] = (),
        stubs: Collection[Path] = (),
        name: str | None = None,
    ) -> None:
        self.executable = require_tmux()
        self.work = work
        self.home = home
        self.missing = tuple(missing)
        self.stubs = tuple(stubs)
        self.sockets = work / "sockets"
        self.sockets.mkdir(parents=True, exist_ok=True)
        self.name = name or f"tamed-{secrets.token_hex(4)}"
        self.front_pid_file = work / "front_pid"
        self.front_gate_file = work / "front_gate"
        self.ps_gate_file = work / "ps_gate"
        self.wake_file = work / "wake"
        self.wake_gate_file = work / "wake_gate"
        self.clock_file = work / "clock"
        self.opened_file = work / "opened"
        self.edited_file = work / "edited"
        self.typed_file = work / "typed"
        self.vagrant_file = work / "vagrant"
        self.agent_file = work / "agent_calls"
        self.macos_file = work / "macos"
        self.blocked_file = work / "blocked"
        self.defaults_file = work / "defaults.plist"
        self.captured_file = work / "captured"
        self.environment = self.build_environment(dict(variables or {}))

    def build_environment(self, variables: dict[str, str]) -> dict[str, str]:
        hidden = (*PRIVATE_VARIABLES, *EDITOR_VARIABLES, *DATA_VARIABLES, *APPLICATION_VARIABLES)
        environment = {name: value for name, value in os.environ.items() if name not in hidden}
        environment["HOME"] = str(self.home)
        environment["VISUAL"] = STUB_EDITOR
        environment["TMUX_TMPDIR"] = str(self.sockets)
        directories = [
            *(str(stub) for stub in self.stubs),
            str(STUBS),
            str(FAKES),
            str(self.home / ".local" / "bin"),
            *os.environ["PATH"].split(os.pathsep),
        ]
        environment["PATH"] = os.pathsep.join(path_without(directories, self.missing, self.work / "path"))
        environment["LC_ALL"] = locale_for(platform.system())
        environment[FRONT_PID_FILE_VARIABLE] = str(self.front_pid_file)
        environment[FRONT_GATE_FILE_VARIABLE] = str(self.front_gate_file)
        environment[PS_GATE_FILE_VARIABLE] = str(self.ps_gate_file)
        environment[WAKE_FILE_VARIABLE] = str(self.wake_file)
        environment[WAKE_GATE_FILE_VARIABLE] = str(self.wake_gate_file)
        environment[CLOCK_FILE_VARIABLE] = str(self.clock_file)
        environment[OPENED_FILE_VARIABLE] = str(self.opened_file)
        environment[EDITED_FILE_VARIABLE] = str(self.edited_file)
        environment[TYPED_FILE_VARIABLE] = str(self.typed_file)
        environment[VAGRANT_FILE_VARIABLE] = str(self.vagrant_file)
        environment[AGENT_FILE_VARIABLE] = str(self.agent_file)
        environment[MACOS_FILE_VARIABLE] = str(self.macos_file)
        environment[BLOCKED_FILE_VARIABLE] = str(self.blocked_file)
        environment[DEFAULTS_FILE_VARIABLE] = str(self.defaults_file)
        environment[CAPTURED_FILE_VARIABLE] = str(self.captured_file)
        environment.update(variables)
        return environment

    def start(self, command: str | None = None, settings: Sequence[str] = ()) -> None:
        conf = self.work / f"{self.name}.conf"
        conf.write_text(
            "".join(f"{line}\n" for line in (DEFAULT_SHELL, NO_DOCUMENTS_WATCHER, *settings)), encoding="utf-8"
        )
        arguments = ["-f", str(conf), "new-session", "-d", "-x", WIDTH, "-y", HEIGHT, "-s", SESSION]
        if command is not None:
            arguments.append(command)
        self.tmux(*arguments)

    def run(self, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.executable, "-L", self.name, *arguments],
            env=self.environment,
            check=check,
            capture_output=True,
            encoding="utf-8",
        )

    def tmux(self, *arguments: str) -> str:
        return self.run(*arguments).stdout.strip()

    def display(self, fmt: str, target: str | None = None) -> str:
        return self.tmux(*display_arguments(fmt, target))

    def expand(self, fmt: str, target: str | None = None) -> str:
        return self.run(*display_arguments(fmt, target)).stdout.removesuffix("\n")

    def source(self, path: Path) -> None:
        self.tmux("source-file", str(path))

    def global_option(self, name: str) -> str:
        return self.run("show-options", "-g", "-v", name).stdout.removesuffix("\n")

    def binding(self, key: str) -> str:
        try:
            return self.tmux("list-keys", "-T", "prefix", argument(key))
        except subprocess.CalledProcessError:
            return ""

    def bindings(self) -> str:
        return self.tmux("list-keys", "-T", "prefix")

    def default_option(self, name: str) -> str:
        bare = TmuxServer(self.work, self.home)
        output = bare.run("-f", os.devnull, "start-server", ";", "show-options", "-g", "-v", name).stdout
        return output.removesuffix("\n")

    def wait_until(self, predicate: Callable[[], bool], timeout: float = 10.0, interval: float = 0.1) -> bool:
        return wait_until(predicate, timeout, interval)

    def control_output(self, until: str, timeout: float = 10.0) -> str:
        log = self.work / f"{self.name}.control"
        arguments = [self.executable, "-L", self.name, "-C", "attach-session"]
        with log.open("w", encoding="utf-8") as output, subprocess.Popen(
            arguments, env=self.environment, stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT
        ) as client:
            self.wait_until(lambda: until in log.read_text(encoding="utf-8"), timeout)
            client.communicate(timeout=timeout)
        return log.read_text(encoding="utf-8")

    def finds(self, command: str) -> bool:
        return shutil.which(command, path=self.environment["PATH"]) is not None

    def fire_count(self, hook: str, *scope: str) -> int:
        lines = self.tmux("show-hooks", *scope, "-F", FIRE_COUNTS).splitlines()
        counts = [int(line.split()[1]) for line in lines if line.startswith(f"{hook} ")]
        return counts[0] if counts else 0

    def hook_fire_count(self, hook: str, session: str = SESSION) -> int:
        return self.fire_count(hook, "-t", session)

    def global_hook_fire_count(self, hook: str, window_scope: bool = False) -> int:
        return self.fire_count(hook, "-g", *(("-w",) if window_scope else ()))

    def set_front_pid(self, pid: int | None) -> None:
        self.front_pid_file.write_text("" if pid is None else f"{pid}\n", encoding="utf-8")

    def hold_front(self) -> None:
        os.mkfifo(self.front_gate_file)

    @contextmanager
    def front_held(self, timeout: float = 10.0) -> Iterator[bool]:
        with gate_held(self.front_gate_file, timeout) as held:
            yield held

    def hold_ps(self) -> None:
        os.mkfifo(self.ps_gate_file)

    @contextmanager
    def ps_held(self, timeout: float = 10.0) -> Iterator[bool]:
        with gate_held(self.ps_gate_file, timeout) as held:
            yield held

    def set_wake_time(self, seconds: int | None) -> None:
        self.wake_file.write_text("" if seconds is None else f"{seconds}\n", encoding="utf-8")

    def hold_wake(self) -> None:
        os.mkfifo(self.wake_gate_file)

    @contextmanager
    def wake_held(self, timeout: float = 10.0) -> Iterator[bool]:
        with gate_held(self.wake_gate_file, timeout) as held:
            yield held

    def set_clock(self, seconds: int | None) -> None:
        self.clock_file.write_text("" if seconds is None else f"{seconds}\n", encoding="utf-8")

    def opened(self) -> list[str]:
        if not self.opened_file.exists():
            return []
        return self.opened_file.read_text(encoding="utf-8").splitlines()

    def edited(self) -> list[list[str]]:
        return [call[1:] for call in recorded_calls(self.edited_file)]

    def editor_panes(self) -> list[str]:
        return [call[0] for call in recorded_calls(self.edited_file)]

    def hold_editor(self) -> None:
        self.typed_file.touch()

    def typed(self) -> list[str]:
        if not self.typed_file.exists():
            return []
        return self.typed_file.read_text(encoding="utf-8").splitlines()

    def vagrant_calls(self) -> list[list[str]]:
        return recorded_calls(self.vagrant_file)

    def agent_calls(self) -> list[list[str]]:
        return recorded_calls(self.agent_file)

    def macos_calls(self, command: str) -> list[list[str]]:
        return [call[1:] for call in recorded_calls(self.macos_file) if call[0] == command]

    def captured(self) -> list[str]:
        if not self.captured_file.exists():
            return []
        return self.captured_file.read_text(encoding="utf-8").splitlines()

    def block_documents(self, blocked: bool = True) -> None:
        if blocked:
            self.blocked_file.touch()
        else:
            self.blocked_file.unlink(missing_ok=True)

    def kill(self) -> None:
        subprocess.run(
            [self.executable, "-L", self.name, "kill-server"],
            env=self.environment,
            check=False,
            capture_output=True,
            encoding="utf-8",
        )
