import os
import re
import shlex
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from tests.support import plugin, processes
from tests.support.tmux import TmuxServer, argument

FAKE_AGENT = Path(__file__).resolve().with_name("fake_agent.py")
PYTHON = "python3"
SHELL = re.compile(r"^-?(ba|da|fi|k|tc|z|c)?sh$")
WINDOW = "agent"
WAITING_WINDOW = f"{WINDOW}{plugin.WAITING_SUFFIX}"
EPOCH = r"^\d+$"
START_TIMEOUT = 10.0
WAIT_TIMEOUT = 10.0
PROMPT_ENDINGS = ("$", "#")
BACKGROUND = "@agent_background"
MARKS = (
    "@agent_waiting",
    "@agent_working",
    "@agent_label",
    "@agent_title",
    "@agent_command",
    "@agent_asking",
    "@agent_suspended",
    BACKGROUND,
)


def is_shell(command: str) -> bool:
    return command == "" or SHELL.match(command) is not None


def control_files(server: TmuxServer, name: str) -> tuple[Path, Path]:
    control = server.work / f"{name}.control"
    os.mkfifo(control)
    return control, server.work / f"{name}.pid"


def command_line(
    server: TmuxServer, control: Path, pid_file: Path, adapter: Path | None = None, program: str | Path = PYTHON
) -> str:
    hook_command = adapter if adapter is not None else plugin.installed(server.home, plugin.ADAPTER_COMMAND)
    words = [str(program), str(FAKE_AGENT), "--control", str(control), "--pid-file", str(pid_file)]
    return shlex.join([*words, "--hook-command", str(hook_command)])


def python_named(server: TmuxServer, name: str) -> Path:
    link = server.work / name
    link.symlink_to(os.path.realpath(processes.executable(PYTHON)))
    return link


def shows_prompt(server: TmuxServer, pane: str) -> bool:
    lines = [line for line in server.tmux("capture-pane", "-p", "-t", pane).splitlines() if line]
    return bool(lines) and lines[-1].endswith(PROMPT_ENDINGS)


def new_shell_window(server: TmuxServer, name: str) -> str:
    pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-n", name)
    if not server.wait_until(lambda: shows_prompt(server, pane), START_TIMEOUT):
        raise TimeoutError(f"no shell prompt appeared in pane {pane} within {START_TIMEOUT} seconds")
    return pane


def marks_of(server: TmuxServer, pane: str) -> dict[str, str]:
    values = {name: server.display(f"#{{{name}}}", pane) for name in MARKS}
    return {name: value for name, value in values.items() if value}


@dataclass(frozen=True)
class AgentState:
    waiting: str
    working: str
    label: str
    asking: str
    suspended: str
    watchers: int
    watched_tokens: tuple[str, ...]

    @property
    def token(self) -> str:
        return self.asking.split(" ", 1)[0]


@dataclass(frozen=True)
class FakeAgent:
    server: TmuxServer
    pane: str
    control: Path
    pid_file: Path

    @classmethod
    def running(cls, server: TmuxServer, pane: str, control: Path, pid_file: Path) -> Self:
        agent = cls(server, pane, control, pid_file)
        if not server.wait_until(lambda: pid_file.exists() and not is_shell(agent.command), START_TIMEOUT):
            raise TimeoutError(f"the fake agent did not start in pane {pane} within {START_TIMEOUT} seconds")
        return agent

    @property
    def command(self) -> str:
        return self.option("pane_current_command")

    @property
    def window(self) -> str:
        return self.option("window_id")

    @property
    def pid(self) -> int:
        return int(self.pid_file.read_text(encoding="utf-8"))

    def option(self, name: str) -> str:
        return self.server.display(f"#{{{name}}}", self.pane)

    def wait_for_option(self, name: str, timeout: float = WAIT_TIMEOUT) -> str:
        self.server.wait_until(lambda: self.option(name) != "", timeout)
        return self.option(name)

    def expanded(self, name: str) -> str:
        return self.server.expand(f"#{{E:{name}}}", self.pane)

    def marks(self) -> dict[str, str]:
        return marks_of(self.server, self.pane)

    def state(self) -> AgentState:
        pids = plugin.watcher_pids(self.server)
        return AgentState(
            waiting=self.option("@agent_waiting"),
            working=self.option("@agent_working"),
            label=self.option("@agent_label"),
            asking=self.option("@agent_asking"),
            suspended=self.option("@agent_suspended"),
            watchers=len(pids),
            watched_tokens=plugin.watched_tokens(pids),
        )

    def shows(self, text: str) -> bool:
        return text in self.server.tmux("capture-pane", "-p", "-t", self.pane)

    def send(self, line: str) -> None:
        with self.control.open("w", encoding="utf-8") as stream:
            stream.write(f"{line}\n")

    def hook(self, event: str, *arguments: str, agent_id: str | None = None) -> None:
        head = [event] if agent_id is None else [event, agent_id]
        self.send(shlex.join(["hook", *head, "--", *arguments]))

    def hooks_together(self, event: str, agent_ids: Sequence[str], *arguments: str) -> None:
        self.send(shlex.join(["together", event, *agent_ids, "--", *arguments]))

    def print(self, lines: int = 1) -> None:
        self.send(f"print {lines}")

    def print_and_wait(self, lines: int = 1) -> str:
        self.print(lines)
        self.server.wait_until(lambda: self.shows(f"line {lines}"), WAIT_TIMEOUT)
        return self.option("pane_last_output_time")

    def title(self, text: str) -> None:
        self.send(shlex.join(["title", text]))

    def retitle(self, title: str) -> None:
        self.title(title)
        self.server.wait_until(lambda: self.option("pane_title") == title, WAIT_TIMEOUT)

    def symbol(self, char: str) -> None:
        self.send(shlex.join(["symbol", char]))

    def busy(self, on: bool = True, text: str = "") -> None:
        words = ["off"] if not on else text.split(" ") if text else []
        self.send(shlex.join(["busy", *words]))

    def dialog(self) -> None:
        self.send("dialog")

    def exit(self, code: int = 0) -> None:
        self.send(f"exit {code}")

    def session(self, session_id: str) -> None:
        self.send(shlex.join(["session", session_id]))

    def tasks(self, *tasks: str) -> None:
        self.send(shlex.join(["tasks", *tasks]))

    def prompt(self, *lines: str) -> None:
        self.send(shlex.join(["prompt", *lines]))

    def said(self, *lines: str) -> None:
        self.send(shlex.join(["said", *lines]))

    def suspend(self) -> None:
        self.server.tmux("send-keys", "-t", self.pane, "C-z")

    def suspend_until_parked(self) -> AgentState:
        self.suspend()
        self.wait_for_option("@agent_suspended")
        plugin.wait_for_watchers(self.server, 0)
        return self.state()

    def foreground(self) -> None:
        self.server.tmux("send-keys", "-t", self.pane, "fg", "Enter")


def describe_background(fake: FakeAgent, text: str) -> None:
    fake.server.tmux("set-option", "-p", "-t", fake.pane, BACKGROUND, argument(text))


def start_in_window(
    server: TmuxServer, name: str = WINDOW, adapter: Path | None = None, session: str | None = None
) -> FakeAgent:
    control, pid_file = control_files(server, name)
    command = f"exec {command_line(server, control, pid_file, adapter)}"
    placement = () if session is None else ("-t", f"{session}:")
    pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", *placement, "-n", name, command)
    return FakeAgent.running(server, pane, control, pid_file)


def start_in_session(server: TmuxServer, session: str, adapter: Path | None = None) -> FakeAgent:
    control, pid_file = control_files(server, session)
    command = f"exec {command_line(server, control, pid_file, adapter)}"
    pane = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", session, "-n", session, command)
    return FakeAgent.running(server, pane, control, pid_file)


def start_in_split(server: TmuxServer, target: str, name: str = WINDOW, adapter: Path | None = None) -> FakeAgent:
    control, pid_file = control_files(server, name)
    command = f"exec {command_line(server, control, pid_file, adapter)}"
    pane = server.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", target, command)
    return FakeAgent.running(server, pane, control, pid_file)


def start_in_shell(
    server: TmuxServer,
    name: str = WINDOW,
    pane: str | None = None,
    program: str | Path = PYTHON,
    adapter: Path | None = None,
) -> FakeAgent:
    control, pid_file = control_files(server, name)
    target = pane if pane is not None else new_shell_window(server, name)
    typed = (
        f"PATH={shlex.quote(server.environment['PATH'])} {command_line(server, control, pid_file, adapter, program)}"
    )
    server.tmux("send-keys", "-t", target, typed, "Enter")
    return FakeAgent.running(server, target, control, pid_file)
