import re
import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Self

from tests.support.tmux import SESSION, TmuxServer

BELL = "bell"
ATTACH_TIMEOUT = 10.0
GRACE = 2.0
STATUS_TIMEOUT = 10.0
REDRAW_TIMEOUT = 3.0
WIDTH_TIMEOUT = 5.0
HEIGHT_TIMEOUT = 5.0
LOOKS_AT_A_MOVING_SCREEN = 3
CLICK_GAP = "0.2"
STYLE = re.compile(r"\x1b\[[0-9;]*m")
FOREGROUND = re.compile(r"\x1b\[(?:0|3[0-9][0-9;]*)m")
BACKGROUND = re.compile(r"\x1b\[(?:0|4[0-9][0-9;]*)m")
BLACK_TEXT = "\x1b[30m"
LIGHT_BACKGROUND = "set -s theme light"


def attach_command(inner: TmuxServer, session: str) -> str:
    client = [inner.executable, "-u", "-L", inner.name, "attach-session", "-t", session]
    return shlex.join(["env", "-u", "TMUX", "-u", "TMUX_PANE", *client])


def settings_for(bells_file: Path) -> list[str]:
    return [
        "set -g status off",
        "set -g monitor-bell on",
        "set -g bell-action any",
        f"set-hook -g alert-bell 'run-shell \"echo {BELL} >> {bells_file}\"'",
    ]


def mouse_click(column: int, row: int) -> str:
    return f"\x1b[<0;{column};{row}M\x1b[<0;{column};{row}m"


def styled_line(styled: str, *texts: str) -> str:
    return next((line for line in styled.splitlines() if all(text in STYLE.sub("", line) for text in texts)), "")


def last_line_with(mark: str, capture: str) -> str:
    lines = [line.rstrip() for line in capture.splitlines() if mark in line]
    return lines[-1] if lines else ""


def last_before(pattern: re.Pattern[str], line: str, text: str) -> str:
    before, found, _ = line.partition(text)
    if not found:
        return f"missing {text}"
    colours = pattern.findall(before)
    return colours[-1] if colours else ""


def foreground_before(line: str, text: str) -> str:
    return last_before(FOREGROUND, line, text)


def colours_before(line: str, text: str) -> tuple[str, str]:
    return last_before(FOREGROUND, line, text), last_before(BACKGROUND, line, text)


class Screen:
    def __init__(self, inner: TmuxServer, outer: TmuxServer, pane: str, client: str, bells_file: Path) -> None:
        self.inner = inner
        self.outer = outer
        self.pane = pane
        self.client = client
        self.bells_file = bells_file

    @classmethod
    def attach(cls, inner: TmuxServer, session: str = SESSION) -> Self:
        outer = TmuxServer(inner.work, inner.home)
        bells_file = inner.work / f"{outer.name}.bells"
        outer.start(attach_command(inner, session), settings_for(bells_file))
        pane = outer.display("#{pane_id}")
        client = outer.display("#{pane_tty}", pane)
        if not inner.wait_until(lambda: client in inner.tmux("list-clients", "-F", "#{client_name}"), ATTACH_TIMEOUT):
            raise TimeoutError(f"no client attached to {inner.name} from {client} within {ATTACH_TIMEOUT} seconds")
        return cls(inner, outer, pane, client, bells_file)

    @property
    def terminal_pid(self) -> int:
        return int(self.outer.display("#{pid}"))

    def client_format(self, fmt: str) -> str:
        return self.inner.tmux("list-clients", "-f", f"#{{==:#{{client_name}},{self.client}}}", "-F", fmt)

    @property
    def shown_pane(self) -> str:
        return self.client_format("#{pane_id}")

    @property
    def width(self) -> str:
        return self.inner.tmux("display-message", "-p", "-c", self.client, "#{client_width}")

    def resize(self, width: str) -> None:
        self.outer.tmux("resize-window", "-t", self.pane, "-x", width)
        self.inner.wait_until(lambda: self.width == width, WIDTH_TIMEOUT)

    @property
    def height(self) -> str:
        return self.inner.tmux("display-message", "-p", "-c", self.client, "#{client_height}")

    def resize_height(self, height: str) -> None:
        self.outer.tmux("resize-window", "-t", self.pane, "-y", height)
        self.inner.wait_until(lambda: self.height == height, HEIGHT_TIMEOUT)

    def show(self, target: str) -> None:
        self.inner.tmux("switch-client", "-c", self.client, "-t", target)

    @property
    def shown_session(self) -> str:
        return self.client_format("#{session_id}")

    def restart_status_timer(self) -> None:
        self.show(self.shown_session)

    def capture(self) -> str:
        return "\n".join(self.outer.run("capture-pane", "-p", "-t", self.pane).stdout.splitlines())

    def styled_capture(self) -> str:
        return "\n".join(self.outer.run("capture-pane", "-e", "-p", "-t", self.pane).stdout.splitlines())

    def status_line(self) -> str:
        return self.capture().rsplit("\n", 1)[-1]

    def bells(self) -> int:
        if not self.bells_file.exists():
            return 0
        return len(self.bells_file.read_text(encoding="utf-8").splitlines())

    def wait_for_capture(self, accepted: Callable[[str], bool], timeout: float) -> str:
        captures: list[str] = []
        drawn: list[str] = []

        def settled() -> bool:
            latest = self.capture()
            if drawn and (latest == drawn[-1] or not accepted(latest)):
                return True
            captures.append(latest)
            if accepted(latest):
                drawn.append(latest)
            return len(drawn) == LOOKS_AT_A_MOVING_SCREEN

        self.outer.wait_until(settled, timeout)
        return captures[-1]

    def wait_for_text(self, text: str, timeout: float = 10.0) -> str:
        return self.wait_for_capture(lambda capture: text in capture, timeout)

    def wait_for_text_gone(self, text: str, timeout: float = 10.0) -> str:
        return self.wait_for_capture(lambda capture: text not in capture, timeout)

    def wait_for_line(self, mark: str, ending: str = "", timeout: float = 10.0) -> str:
        lines = [""]

        def ended() -> bool:
            latest = last_line_with(mark, self.capture())
            if latest not in ("", lines[-1]):
                lines.append(latest)
                return False
            return lines[-1] != "" and lines[-1].endswith(ending)

        self.outer.wait_until(ended, timeout)
        return lines[-1]

    def wait_for_bells(self, count: int, timeout: float = 10.0) -> int:
        self.outer.wait_until(lambda: self.bells() >= count, timeout)
        return self.bells()

    def settled_bells(self, expected: int, timeout: float = 10.0, grace: float = GRACE) -> int:
        self.wait_for_bells(expected, timeout)
        return self.wait_for_bells(expected + 1, grace)

    def send(self, *keys: str) -> None:
        self.outer.tmux("send-keys", "-t", self.pane, *keys)

    def position_of(self, text: str, timeout: float = 10.0) -> tuple[int, int]:
        lines = self.wait_for_text(text, timeout).splitlines()
        found = [(line.index(text) + 1, row + 1) for row, line in enumerate(lines) if text in line]
        return found[0] if found else (0, 0)

    def click(self, text: str, clicks: int = 1) -> None:
        column, row = self.position_of(text)
        keys = ("send-keys", "-t", self.pane, "-l", mouse_click(column + 1, row))
        arguments = list(keys)
        for _ in range(clicks - 1):
            arguments += [";", "run-shell", "-d", CLICK_GAP, ";", *keys]
        self.outer.tmux(*arguments)

    def kill(self) -> None:
        self.outer.kill()
