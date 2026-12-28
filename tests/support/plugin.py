import re
import shlex
import subprocess
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from itertools import chain
from pathlib import Path

from tests.support import processes
from tests.support.tmux import SESSION, TmuxServer

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_FOLDER = "scripts"
SHARE_FOLDER = "share"
LIB_FOLDER = f"{SHARE_FOLDER}/lib"
TOOL_PREFIX = "tamed-"
TOOLS = ("palette", "search", "switch", "bookmarks", "notes", "follow", "workspaces", "macos")
TITLE_SIGNAL = r"\033]2;tamed %s\033\\"
BACKGROUND_JOB = re.compile(r"run-shell -b(?![A-Za-z])(?:(?!run-shell).)*")
SILENT_JOB = " >/dev/null 2>&1 || :"


def unsilenced_jobs(text: str) -> list[re.Match[str]]:
    return [job for job in BACKGROUND_JOB.finditer(text) if SILENT_JOB not in job[0]]


def script_path(name: str) -> Path:
    return ROOT / SCRIPTS_FOLDER / name


def share_path(name: str) -> Path:
    return ROOT / SHARE_FOLDER / name


def tool_path(tool: str) -> Path:
    return script_path(f"{TOOL_PREFIX}{tool}")


def lib_paths() -> list[Path]:
    return sorted((ROOT / LIB_FOLDER).glob("*.sh"))


CORE_COMMAND = "tamed"
ADAPTER_COMMAND = "tamed-claude"
OLD_CORE_COMMAND = "tmux-agent-status"
OLD_ADAPTER_COMMAND = "tmux-agent-status-claude"
ENTRY = ROOT / "tamed.tmux"
README = ROOT / "README.md"
ENTRY_COMMAND = shlex.quote(str(ENTRY))
README_ENTRY_PREFIX = "run-shell "
README_CLONE = Path(".tmux", "plugins", "tmux-tamed")
TMUX_QUOTE_ESCAPES = {ord(char): "\\" + char for char in '\\"$'}
SCRIPT = script_path(CORE_COMMAND)
ADAPTER = script_path(ADAPTER_COMMAND)
CONF = share_path("tamed.conf")
HOOK_FILTER = share_path("claude-code-hooks.jq")
PREVIOUS_CONF = Path(__file__).resolve().parent / "previous" / "tmux-agent-status.conf"
CORE_FILES = tuple(str(path.relative_to(ROOT)) for path in (ENTRY, SCRIPT, CONF))
LINKS = {CORE_COMMAND: SCRIPT, ADAPTER_COMMAND: ADAPTER, OLD_CORE_COMMAND: SCRIPT, OLD_ADAPTER_COMMAND: ADAPTER}
WATCH_HOOK = "@agent-watch"
TITLE_HOOK = "pane-title-changed"
WINDOW_SUFFIX = "#{E:@agent_window_suffix}"
WAITING_SUFFIX = " (waiting...)"
WAITING_SESSION = f"waiting: {SESSION}"
MESSAGE_MARK = f"{WAITING_SESSION} ›"
OTHERS_WAITING = " (+{} waiting)"
WATCHER = "answered"
QUIET_SECONDS = 15
CHECK_DELAY = 2.0
OBSERVE_TIMEOUT = 5.0
WATCHER_TIMEOUT = 10.0
LINKED_FOLDER = 'it\'s #S "$HOME" \\ [a]*?'


@dataclass(frozen=True)
class Adapter:
    wrapper: Path
    words: tuple[str, ...]
    hook_events: Callable[[], list[str]]
    events_header: tuple[str, ...]
    document: Path = README


def plugin_files(names: Iterable[str]) -> list[str]:
    folders = (f"{SCRIPTS_FOLDER}/", f"{SHARE_FOLDER}/")
    return [name for name in names if name == ENTRY.name or name.startswith(folders)]


def tracked_name(script: Path) -> str:
    return f"{SCRIPTS_FOLDER}/{script.name}"


def tool_names(tools: Iterable[str]) -> list[str]:
    return [tracked_name(tool_path(tool)) for tool in tools]


def untracked_tools(tools: Iterable[str], tracked: Collection[str]) -> list[str]:
    return [name for name in tool_names(tools) if name not in tracked]


def wrapper_names(names: Iterable[str], tools: Iterable[str] = TOOLS) -> list[str]:
    left_out = {tracked_name(SCRIPT), *tool_names(tools)}
    return [name for name in names if name.startswith(f"{SCRIPTS_FOLDER}/") and name not in left_out]


def agent_free_files(names: Iterable[str], tools: Iterable[str] = TOOLS) -> list[str]:
    tool_files = set(tool_names(tools))
    shared = [name for name in names if name in tool_files or name.startswith(f"{LIB_FOLDER}/")]
    return [*CORE_FILES, *shared]


def installed(home: Path, command: str = CORE_COMMAND) -> Path:
    return home / ".local" / "bin" / command


def install(home: Path, further: Mapping[str, Path] | None = None) -> None:
    for command, target in chain(LINKS.items(), (further or {}).items()):
        link = installed(home, command)
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.is_symlink():
            link.symlink_to(target)


def load(server: TmuxServer) -> None:
    server.tmux("run-shell", ENTRY_COMMAND)


def run_shell_word(path: Path) -> str:
    return shlex.quote(str(path)).replace("#", "##")


def linked_root(server: TmuxServer) -> Path:
    return server.work / LINKED_FOLDER


def through_link(server: TmuxServer, path: Path) -> Path:
    return linked_root(server) / path.relative_to(ROOT)


def load_through_link(server: TmuxServer) -> None:
    linked_root(server).symlink_to(ROOT, target_is_directory=True)
    server.tmux("run-shell", run_shell_word(through_link(server, ENTRY)))


def configuration_line() -> str:
    return f'run-shell "{ENTRY_COMMAND.translate(TMUX_QUOTE_ESCAPES)}"'


def readme_entry_line() -> str:
    lines = README.read_text(encoding="utf-8").splitlines()
    return next((line for line in lines if line.startswith(README_ENTRY_PREFIX) and ENTRY.name in line), "")


def clone_as_the_readme_does(home: Path) -> None:
    clone = home / README_CLONE
    clone.parent.mkdir(parents=True)
    clone.symlink_to(ROOT, target_is_directory=True)


def try_load(server: TmuxServer) -> subprocess.CompletedProcess[str]:
    return server.run("run-shell", ENTRY_COMMAND, check=False)


def load_previous(server: TmuxServer) -> None:
    server.source(PREVIOUS_CONF)


def run_entry(environment: Mapping[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(ENTRY)], env=dict(environment), check=False, capture_output=True, encoding="utf-8")


def shell_command(server: TmuxServer, arguments: Iterable[str], pane: str | None) -> str:
    command = shlex.join([str(installed(server.home)), *arguments])
    return command if pane is None else f"TMUX_PANE={pane} {command}"


def run(server: TmuxServer, *arguments: str, pane: str | None = None) -> None:
    server.tmux("run-shell", shell_command(server, arguments, pane))


def run_together(server: TmuxServer, copies: int, *arguments: str, pane: str | None = None) -> None:
    job = ("run-shell", "-b", shell_command(server, arguments, pane))
    sequence = [word for _ in range(copies) for word in (*job, ";")]
    server.tmux(*sequence[:-1])


def signal_by_title(server: TmuxServer, pane: str, signal: str) -> None:
    server.tmux("send-keys", "-t", pane, f"printf '{TITLE_SIGNAL}' {shlex.quote(signal)}", "Enter")


def title_hook_fires(server: TmuxServer) -> int:
    return server.global_hook_fire_count(TITLE_HOOK, window_scope=True)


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


def subscriptions(server: TmuxServer, session: str = SESSION) -> list[str]:
    lines = server.tmux("show-hooks", "-B", "-t", session).splitlines()
    return [line for line in lines if line.startswith(f"{WATCH_HOOK}:")]


def subscription_command(server: TmuxServer, session: str = SESSION) -> str:
    lines = server.tmux("show-hooks", "-t", session).splitlines()
    return "\n".join(line for line in lines if line.startswith(f"{WATCH_HOOK} "))


def old_core_paths(server: TmuxServer) -> tuple[Path, ...]:
    return (installed(Path("~"), OLD_CORE_COMMAND), installed(server.home, OLD_CORE_COMMAND))


def core_paths(server: TmuxServer) -> tuple[Path, ...]:
    return (installed(server.home), installed(server.home, OLD_CORE_COMMAND), SCRIPT, through_link(server, SCRIPT))


def job_parents(server: TmuxServer) -> tuple[int, ...]:
    server_pid = int(server.display("#{pid}"))
    return (server_pid, *processes.children_of(server_pid))


def pids_running_as(server: TmuxServer, paths: Iterable[Path], subcommand: str) -> list[int]:
    parents = job_parents(server)
    return [
        pid for path in paths for pid in processes.pids_matching(processes.literal(f"{path} {subcommand}"), parents)
    ]


def pids_running(server: TmuxServer, subcommand: str) -> list[int]:
    return pids_running_as(server, core_paths(server), subcommand)


def watcher_pids(server: TmuxServer) -> list[int]:
    return pids_running(server, WATCHER)


def watched_tokens(pids: Iterable[int]) -> tuple[str, ...]:
    return tuple(processes.command_of(pid).rpartition(f" {WATCHER} ")[2] for pid in pids)


def wait_for_watchers(server: TmuxServer, count: int, timeout: float = WATCHER_TIMEOUT) -> int:
    server.wait_until(lambda: len(watcher_pids(server)) == count, timeout)
    return len(watcher_pids(server))
