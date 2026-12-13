from pathlib import Path

from tests.support.tmux import TmuxServer

ROOT = Path(__file__).resolve().parents[2]
CORE_FILES = ("tmux-agent-status", "tmux-agent-status.conf")
ADAPTER_FILES = ("tmux-agent-status-claude", "claude-code-hooks.jq")
COMMANDS = ("tmux-agent-status", "tmux-agent-status-claude")
CONF = ROOT / "tmux-agent-status.conf"


def install(home: Path) -> None:
    commands = home / ".local" / "bin"
    commands.mkdir(parents=True, exist_ok=True)
    for command in COMMANDS:
        link = commands / command
        if not link.is_symlink():
            link.symlink_to(ROOT / command)


def load(server: TmuxServer) -> None:
    server.source(CONF)
