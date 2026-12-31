import re
from itertools import takewhile

from tests.support import plugin, source
from tests.support.agent import WINDOW, FakeAgent

LABEL = "Claude Code"
DEPTH = "3"
PATTERN = "esc to interrupt"
REQUEST = rf"^\d+ {re.escape(DEPTH)} {re.escape(PATTERN)}$"
SYMBOL = "✳"
RUNNING = "running"
REPORTING_TYPES = ("subagent", "workflow")
SHELL = "shell"
MONITOR = "monitor"
AGENT_NOUN = "agent"
TASK_NOUN = "task"
PLURAL = "s"
BETWEEN_KINDS = ", "
COUNTED = r"\(.) \($kind)"
TASK_NOTIFICATION = "<task-notification>"
TASK_ID = r"<task-id>([^<\n]+)</task-id>"
QUESTION_END = r"[?][ \t\n*_)]*$"
TYPED_PROMPT = "Run ./build.sh and report its last line."
MESSAGE = f"{LABEL} {plugin.MESSAGE_MARK} {WINDOW}"
ASKERS = "@tamed_claude_askers"
MAIN_AGENT = "main"
WORD = "claude"
EVENTS_HEADER = ("Event", "Matcher", "Command")
OURS = "def ours:"
TABLE_MARK = re.compile(r"[{}]|\w+(?=\s*:)")
BRACES = ("{", "}")


def opens_brace(mark: str) -> bool:
    return mark == "{"


def closes_brace(mark: str) -> bool:
    return mark == "}"


def hook_events() -> list[str]:
    filter_source = source.text_of(plugin.HOOK_FILTER)
    marks: list[str] = TABLE_MARK.findall(source.text_after(filter_source, OURS, plugin.HOOK_FILTER))
    table = takewhile(lambda entry: entry[0] > 0, source.nesting(marks, opens_brace, closes_brace))
    return [mark for depth, mark in table if depth == 1 and mark not in BRACES]


DESCRIPTION = plugin.Adapter(plugin.ADAPTER, (WORD,), hook_events, EVENTS_HEADER)


def titled(text: str) -> str:
    return f"{SYMBOL} {text}"


def resume_command(session_id: str) -> str:
    return f"claude {session_id}"


def resumed_by(session_id: str) -> str:
    return f"claude --resume {session_id}"


def start_session(fake: FakeAgent, label: str = LABEL) -> str:
    fake.hook("SessionStart", "ready", label)
    return fake.wait_for_option("@agent_waiting")


def prompt(fake: FakeAgent, agent_id: str | None = None) -> str:
    fake.hook("UserPromptSubmit", "working", agent_id=agent_id)
    return fake.wait_for_option("@agent_working")


def submit(fake: FakeAgent, *lines: str) -> None:
    fake.prompt(*lines)
    fake.hook("UserPromptSubmit", "working")
    fake.prompt()


def task_notification(task_id: str) -> tuple[str, ...]:
    return (TASK_NOTIFICATION, f"<task-id>{task_id}</task-id>", "<status>completed</status>", "</task-notification>")


def report_task(fake: FakeAgent, task_id: str) -> None:
    submit(fake, *task_notification(task_id))


def background_task(kind: str, status: str = RUNNING) -> str:
    return f"{kind}:{status}"


def end_turn(fake: FakeAgent, label: str = LABEL) -> None:
    fake.hook("Stop", "waiting", label)


def end_turn_with(fake: FakeAgent, *tasks: str) -> None:
    fake.tasks(*tasks)
    end_turn(fake)


def end_turn_saying(fake: FakeAgent, *lines: str) -> None:
    fake.said(*lines)
    end_turn(fake)
    fake.said()


def stop(fake: FakeAgent, label: str = LABEL) -> str:
    end_turn(fake, label)
    return fake.wait_for_option("@agent_waiting")


def interrupt(fake: FakeAgent) -> None:
    fake.hook("Interrupt", "waiting", LABEL)


def fail_turn(fake: FakeAgent) -> None:
    fake.hook("StopFailure", "waiting", LABEL)


def tool_batch(fake: FakeAgent, agent_id: str | None = None) -> None:
    fake.hook("PostToolBatch", "working", agent_id=agent_id)


def ask_permission(fake: FakeAgent, label: str = LABEL, pattern: str = PATTERN, agent_id: str | None = None) -> str:
    fake.hook("PermissionRequest", "asking", label, DEPTH, pattern, agent_id=agent_id)
    return fake.wait_for_option("@agent_asking")


def ask_permission_together(fake: FakeAgent, *agent_ids: str) -> None:
    fake.hooks_together("PermissionRequest", agent_ids, "asking", LABEL, DEPTH, PATTERN)


def notify_permission(fake: FakeAgent) -> str:
    fake.hook("Notification", "asking", LABEL, DEPTH, PATTERN)
    return fake.wait_for_option("@agent_asking")


def notify_idle(fake: FakeAgent) -> None:
    fake.hook("Notification", "waiting", LABEL)


def end_session(fake: FakeAgent) -> None:
    fake.hook("SessionEnd", "clear")


def ask_question(fake: FakeAgent, agent_id: str | None = None) -> str:
    fake.hook("PreToolUse", "waiting", LABEL, agent_id=agent_id)
    return fake.wait_for_option("@agent_waiting")
