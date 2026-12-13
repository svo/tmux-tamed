import os
import platform
import re
import secrets
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

TMUX = shutil.which("tmux")
MINIMUM_VERSION = (3, 8)
VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)")
STUBS = Path(__file__).resolve().parent / "stubs"
PRIVATE_VARIABLES = ("TMUX", "TMUX_PANE")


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


class TmuxServer:
    def __init__(self, work: Path, home: Path) -> None:
        self.executable = require_tmux()
        self.work = work
        self.home = home
        self.sockets = work / "sockets"
        self.sockets.mkdir(parents=True, exist_ok=True)
        self.name = f"tamed-{secrets.token_hex(4)}"
        self.environment = self.build_environment()

    def build_environment(self) -> dict[str, str]:
        environment = {name: value for name, value in os.environ.items() if name not in PRIVATE_VARIABLES}
        environment["HOME"] = str(self.home)
        environment["TMUX_TMPDIR"] = str(self.sockets)
        environment["PATH"] = os.pathsep.join([str(STUBS), str(self.home / ".local" / "bin"), os.environ["PATH"]])
        environment["LC_ALL"] = locale_for(platform.system())
        return environment

    def start(self) -> None:
        conf = self.work / f"{self.name}.conf"
        conf.write_text("set -g default-shell /bin/sh\n")
        self.tmux("-f", str(conf), "new-session", "-d", "-x", "200", "-y", "50", "-s", "main")

    def tmux(self, *arguments: str) -> str:
        completed = subprocess.run(
            [self.executable, "-L", self.name, *arguments],
            env=self.environment,
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()

    def display(self, fmt: str, target: str | None = None) -> str:
        arguments = ["display-message", "-p"]
        if target is not None:
            arguments += ["-t", target]
        return self.tmux(*arguments, fmt)

    def source(self, path: Path) -> None:
        self.tmux("source-file", str(path))

    def wait_until(self, predicate: Callable[[], bool], timeout: float = 10.0, interval: float = 0.1) -> bool:
        deadline = time.monotonic() + timeout
        while True:
            if predicate():
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(interval)

    def kill(self) -> None:
        subprocess.run(
            [self.executable, "-L", self.name, "kill-server"],
            env=self.environment,
            check=False,
            capture_output=True,
            text=True,
        )
