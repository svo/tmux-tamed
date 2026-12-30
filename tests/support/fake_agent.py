import argparse
import json
import os
import shlex
import subprocess
import sys
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOOK_TIMEOUT_SECONDS = 5
BUSY_FOOTER = "Working... (esc to interrupt)\n"
ERASE_PREVIOUS_LINE = "\033[1A\033[2K\r"
DIALOG = (
    "Permission required\n"
    "Run the command: ./build.sh\n"
    "1. Yes\n"
    "2. Yes, and do not ask again for this command\n"
    "3. No, and tell the agent what to do instead\n"
)


def number(arguments: list[str], default: int) -> int:
    try:
        return int(arguments[0])
    except (IndexError, ValueError):
        return default


def split_hook(arguments: list[str]) -> tuple[str, list[str], list[str]]:
    if "--" in arguments:
        separator = arguments.index("--")
        head, command = arguments[:separator], arguments[separator + 1 :]
    else:
        head, command = arguments, []
    event = head[0] if head else ""
    return event, head[1:], command


def background_task(argument: str) -> dict[str, str]:
    kind, _, status = argument.rpartition(":")
    return {"type": kind, "status": status}


class FakeAgent:
    def __init__(self, hook_command: str, session: str) -> None:
        self.hook_command = hook_command
        self.session = session
        self.title = ""
        self.tasks: list[dict[str, str]] | None = None
        self.prompt: str | None = None
        self.said: str | None = None
        self.handlers: dict[str, Callable[[list[str]], None]] = {
            "print": self.print_lines,
            "title": self.set_title,
            "symbol": self.set_symbol,
            "busy": self.set_busy,
            "dialog": self.show_dialog,
            "hook": self.fire_hook,
            "together": self.fire_hooks_together,
            "session": self.set_session,
            "tasks": self.set_tasks,
            "prompt": self.set_prompt,
            "said": self.set_said,
            "exit": self.quit,
        }

    def write(self, text: str) -> None:
        sys.stdout.write(text)
        sys.stdout.flush()

    def run(self, line: str) -> None:
        try:
            words = shlex.split(line)
        except ValueError:
            words = []
        if not words:
            return
        handler = self.handlers.get(words[0])
        if handler is None:
            self.write(f"unknown command: {words[0]}\n")
            return
        handler(words[1:])

    def print_lines(self, arguments: list[str]) -> None:
        for line in range(1, number(arguments, 1) + 1):
            self.write(f"line {line}\n")

    def set_title(self, arguments: list[str]) -> None:
        self.title = " ".join(arguments)
        self.write(f"\033]2;{self.title}\033\\")

    def set_symbol(self, arguments: list[str]) -> None:
        symbol = arguments[0] if arguments else ""
        text = self.title.partition(" ")[2] or self.title
        self.set_title([symbol, text])

    def set_busy(self, arguments: list[str]) -> None:
        if arguments[:1] == ["off"]:
            self.write(ERASE_PREVIOUS_LINE)
        elif arguments:
            self.write(" ".join(arguments) + "\n")
        else:
            self.write(BUSY_FOOTER)

    def show_dialog(self, arguments: list[str]) -> None:
        self.write(DIALOG)

    def set_session(self, arguments: list[str]) -> None:
        self.session = arguments[0] if arguments else self.session

    def set_tasks(self, arguments: list[str]) -> None:
        self.tasks = [background_task(argument) for argument in arguments]

    def set_prompt(self, arguments: list[str]) -> None:
        self.prompt = "\n".join(arguments) if arguments else None

    def set_said(self, arguments: list[str]) -> None:
        self.said = "\n".join(arguments) if arguments else None

    def payload(self, event: str, agent_id: str) -> str:
        fields: dict[str, object] = {"session_id": self.session, "hook_event_name": event}
        if agent_id:
            fields["agent_id"] = agent_id
        if self.tasks is not None:
            fields["background_tasks"] = self.tasks
        if self.prompt is not None:
            fields["prompt"] = self.prompt
        if self.said is not None:
            fields["last_assistant_message"] = self.said
        return json.dumps(fields)

    def run_hook(self, event: str, agent_id: str, command: list[str]) -> None:
        try:
            subprocess.run(
                [self.hook_command, *command],
                input=self.payload(event, agent_id),
                text=True,
                check=False,
                timeout=HOOK_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired) as failure:
            self.write(f"hook failed: {failure}\n")

    def fire_hook(self, arguments: list[str]) -> None:
        event, agent_ids, command = split_hook(arguments)
        self.run_hook(event, next(iter(agent_ids), ""), command)

    def fire_hooks_together(self, arguments: list[str]) -> None:
        event, agent_ids, command = split_hook(arguments)
        with ThreadPoolExecutor(max_workers=max(len(agent_ids), 1)) as pool:
            list(pool.map(lambda agent_id: self.run_hook(event, agent_id, command), agent_ids))

    def quit(self, arguments: list[str]) -> None:
        sys.exit(number(arguments, 0))


def commands(control: Path | None) -> Iterator[str]:
    if control is None:
        yield from sys.stdin
        return
    with os.fdopen(os.open(control, os.O_RDWR), encoding="utf-8") as stream:
        yield from stream


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="A fake coding agent for tmux panes")
    parser.add_argument("--control", type=Path, help="fifo to read commands from instead of stdin")
    parser.add_argument("--hook-command", default="tamed-claude", help="command that hook runs")
    parser.add_argument("--session", default=str(uuid.uuid4()), help="session_id sent to hooks")
    parser.add_argument("--pid-file", type=Path, help="file that receives the process id at start")
    return parser.parse_args(argv)


def main() -> None:
    options = parse_arguments(sys.argv[1:])
    if options.pid_file is not None:
        options.pid_file.write_text(f"{os.getpid()}\n", encoding="utf-8")
    agent = FakeAgent(options.hook_command, options.session)
    for line in commands(options.control):
        agent.run(line)


if __name__ == "__main__":
    main()
