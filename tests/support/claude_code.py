import re

from tests.support import plugin
from tests.support.agent import WINDOW, FakeAgent

LABEL = "Claude Code"
DEPTH = "2"
PATTERN = "esc to interrupt"
REQUEST = rf"^\d+ {re.escape(DEPTH)} {re.escape(PATTERN)}$"
SYMBOL = "✳"
MESSAGE = f"{LABEL} {plugin.MESSAGE_MARK} {WINDOW}"


def titled(text: str) -> str:
    return f"{SYMBOL} {text}"


def resume_command(session_id: str) -> str:
    return f"claude {session_id}"


def start_session(fake: FakeAgent, label: str = LABEL) -> str:
    fake.hook("SessionStart", "ready", label)
    return fake.wait_for_option("@agent_waiting")


def prompt(fake: FakeAgent, agent_id: str | None = None) -> str:
    fake.hook("UserPromptSubmit", "working", agent_id=agent_id)
    return fake.wait_for_option("@agent_working")


def stop(fake: FakeAgent, label: str = LABEL) -> str:
    fake.hook("Stop", "waiting", label)
    return fake.wait_for_option("@agent_waiting")


def ask_permission(fake: FakeAgent, label: str = LABEL, pattern: str = PATTERN) -> str:
    fake.hook("PermissionRequest", "asking", label, DEPTH, pattern)
    return fake.wait_for_option("@agent_asking")


def ask_question(fake: FakeAgent) -> str:
    fake.hook("PreToolUse", "waiting", LABEL)
    return fake.wait_for_option("@agent_waiting")
