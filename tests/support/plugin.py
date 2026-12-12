import shlex
from collections.abc import Iterable, Mapping
from pathlib import Path

from tests.support import processes
from tests.support.tmux import SESSION, TmuxServer

ROOT = Path(__file__).resolve().parents[2]
CORE_COMMAND = "tmux-agent-status"
ADAPTER_COMMAND = "tmux-agent-status-claude"
SCRIPT = ROOT / CORE_COMMAND
CONF = ROOT / "tmux-agent-status.conf"
ADAPTER = ROOT / ADAPTER_COMMAND
HOOK_FILTER = ROOT / "claude-code-hooks.jq"
CORE_FILES = (SCRIPT.name, CONF.name)
COMMANDS = (CORE_COMMAND, ADAPTER_COMMAND)
WATCH_HOOK = "@agent-watch"
TITLE_HOOK = "pane-title-changed"
WINDOW_SUFFIX = "#{E:@agent_window_suffix}"
WAITING_SUFFIX = " (waiting...)"
WAITING_SESSION = f"waiting: {SESSION}"
MESSAGE_MARK = f"{WAITING_SESSION} ›"
WATCHER = "answered"
QUIET_SECONDS = 15
CHECK_DELAY = 2.0
OBSERVE_TIMEOUT = 5.0
WATCHER_TIMEOUT = 10.0


def installed(home: Path, command: str = CORE_COMMAND) -> Path:
    return home / ".local" / "bin" / command


def install(home: Path) -> None:
    for command in COMMANDS:
        link = installed(home, command)
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.is_symlink():
            link.symlink_to(ROOT / command)


def load(server: TmuxServer) -> None:
    server.source(CONF)


def shell_command(server: TmuxServer, arguments: Iterable[str], pane: str | None) -> str:
    command = shlex.join([str(installed(server.home)), *arguments])
    return command if pane is None else f"TMUX_PANE={pane} {command}"


def run(server: TmuxServer, *arguments: str, pane: str | None = None) -> None:
    server.tmux("run-shell", shell_command(server, arguments, pane))


def run_together(server: TmuxServer, copies: int, *arguments: str, pane: str | None = None) -> None:
    job = ("run-shell", "-b", shell_command(server, arguments, pane))
    sequence = [word for _ in range(copies) for word in (*job, ";")]
    server.tmux(*sequence[:-1])


def observations(server: TmuxServer, session: str = SESSION) -> int:
    return server.hook_fire_count(WATCH_HOOK, session)


def observation_counts(server: TmuxServer, sessions: Iterable[str] = (SESSION,)) -> dict[str, int]:
    return {session: observations(server, session) for session in sessions}


def observers_since(server: TmuxServer, before: Mapping[str, int], timeout: float = OBSERVE_TIMEOUT) -> frozenset[str]:
    def observed() -> frozenset[str]:
        return frozenset(session for session, count in before.items() if observations(server, session) > count)

    server.wait_until(lambda: len(observed()) == len(before), timeout)
    return observed()


def watch_hooks(server: TmuxServer, session: str = SESSION) -> int:
    return server.tmux("show-hooks", "-t", session, "-F", "#{option_name}").split().count(WATCH_HOOK)


def pids_running(server: TmuxServer, subcommand: str) -> list[int]:
    return processes.pids_matching(f"{installed(server.home)} {subcommand}")


def watcher_pids(server: TmuxServer) -> list[int]:
    return pids_running(server, WATCHER)


def watched_tokens(pids: Iterable[int]) -> tuple[str, ...]:
    return tuple(processes.command_of(pid).rpartition(f" {WATCHER} ")[2] for pid in pids)


def wait_for_watchers(server: TmuxServer, count: int, timeout: float = WATCHER_TIMEOUT) -> int:
    server.wait_until(lambda: len(watcher_pids(server)) == count, timeout)
    return len(watcher_pids(server))
