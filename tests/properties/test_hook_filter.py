import json
import shutil
import string
import subprocess
from pathlib import Path

from assertpy import assert_that
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy

from tests.support import plugin
from tests.support.claude_code import DEPTH, LABEL, PATTERN

JsonObject = dict[str, object]
HookTable = dict[str, list[JsonObject]]
HookPair = tuple[object, object]

HOOK_FILTER = plugin.HOOK_FILTER
JQ = shutil.which("jq")
INSTALL = Path("/opt/agents/bin")
SCRIPT = str(INSTALL / plugin.CORE_COMMAND)
HOOK = str(INSTALL / plugin.ADAPTER_COMMAND)
TIMEOUT = 5
TABLE: tuple[tuple[str, str | None, str], ...] = (
    ("Stop", None, f"waiting '{LABEL}'"),
    ("StopFailure", None, f"waiting '{LABEL}'"),
    ("PermissionRequest", None, f"asking '{LABEL}' {DEPTH} '{PATTERN}'"),
    ("PreToolUse", "AskUserQuestion|ExitPlanMode", f"waiting '{LABEL}'"),
    ("Notification", "permission_prompt|idle_prompt|elicitation_dialog|elicitation_url_dialog", f"waiting '{LABEL}'"),
    ("UserPromptSubmit", None, "working"),
    ("PostToolBatch", None, "working"),
    ("SessionStart", "startup|resume|clear", f"ready '{LABEL}'"),
    ("SessionEnd", None, "clear"),
)
EVENTS = (
    "SessionStart",
    "SessionEnd",
    "UserPromptSubmit",
    "PreToolUse",
    "PostToolUse",
    "PostToolBatch",
    "PermissionRequest",
    "Notification",
    "Stop",
    "StopFailure",
    "SubagentStart",
    "SubagentStop",
    "PreCompact",
)
PREVIOUS_ARGUMENTS = ("clear", "working", f"waiting '{LABEL}'", "waiting")
TEXT = string.ascii_letters + string.digits + " '\"\\/-_.|$&;:~›é"
MATCHER_TEXT = string.ascii_letters + "|*_"
PROPERTY = settings(deadline=None, max_examples=40)


def our_group(matcher: str | None, arguments: str) -> JsonObject:
    group: JsonObject = {"hooks": [{"type": "command", "command": f"{HOOK} {arguments}", "timeout": TIMEOUT}]}
    return group if matcher is None else {"matcher": matcher, **group}


OURS = {event: our_group(matcher, arguments) for event, matcher, arguments in TABLE}
OUR_COMMANDS = sorted((event, f"{HOOK} {arguments}") for event, _, arguments in TABLE)


def require_jq() -> str:
    if JQ is None:
        raise FileNotFoundError("jq is not on PATH")
    return JQ


def filter_output(document: JsonObject) -> str:
    arguments = ["--null-input", "--arg", "script", SCRIPT, "--arg", "hook", HOOK, "--from-file", str(HOOK_FILTER)]
    completed = subprocess.run(
        [require_jq(), *arguments], input=json.dumps(document), check=True, capture_output=True, encoding="utf-8"
    )
    return completed.stdout


def as_object(value: object) -> JsonObject:
    return value if isinstance(value, dict) else {}


def merged(document: JsonObject) -> JsonObject:
    output = filter_output(document)
    return as_object(json.loads(output)) if output else document


def table_of(document: JsonObject) -> dict[str, list[object]]:
    table = document.get("hooks")
    if not isinstance(table, dict):
        return {}
    return {str(event): list(groups) for event, groups in table.items() if isinstance(groups, list)}


def hooks_in(group: object) -> list[object]:
    hooks = group.get("hooks") if isinstance(group, dict) else None
    return list(hooks) if isinstance(hooks, list) else []


def matcher_of(group: object) -> object:
    return group.get("matcher") if isinstance(group, dict) else None


def command_of(hook: object) -> str:
    command = hook.get("command") if isinstance(hook, dict) else None
    return command if isinstance(command, str) else ""


def calls_script(hook: object) -> bool:
    return SCRIPT in command_of(hook)


def others_in(groups: list[object]) -> list[HookPair]:
    return [(matcher_of(group), hook) for group in groups for hook in hooks_in(group) if not calls_script(hook)]


def other_hooks_of(document: JsonObject) -> dict[str, list[HookPair]]:
    kept = {event: others_in(groups) for event, groups in table_of(document).items()}
    return {event: pairs for event, pairs in kept.items() if pairs}


def commands_of(document: JsonObject) -> list[tuple[str, str]]:
    table = table_of(document)
    return [
        (event, command_of(hook)) for event, groups in table.items() for group in groups for hook in hooks_in(group)
    ]


def script_commands_of(document: JsonObject) -> list[tuple[str, str]]:
    return sorted(pair for pair in commands_of(document) if SCRIPT in pair[1])


def last_groups_of(document: JsonObject) -> dict[str, object]:
    return {event: groups[-1] for event, groups in table_of(document).items() if event in OURS and groups}


def empty_events_of(document: JsonObject) -> set[str]:
    return {event for event, groups in table_of(document).items() if not groups}


def without_hooks(document: JsonObject) -> JsonObject:
    return {key: value for key, value in document.items() if key != "hooks"}


def words(max_size: int = 24) -> SearchStrategy[str]:
    return st.text(alphabet=TEXT, max_size=max_size)


def other_commands() -> SearchStrategy[str]:
    return words(48).filter(lambda command: SCRIPT not in command)


def stale_commands() -> SearchStrategy[str]:
    around = st.tuples(words(12), words(12)).map(lambda parts: f"{parts[0]}{SCRIPT}{parts[1]}")
    previous = st.sampled_from(PREVIOUS_ARGUMENTS).map(lambda arguments: f"{HOOK} {arguments}")
    return st.one_of(around, previous)


def command_hooks(commands: SearchStrategy[str]) -> SearchStrategy[JsonObject]:
    required: dict[str, SearchStrategy[object]] = {"type": st.just("command"), "command": commands}
    optional: dict[str, SearchStrategy[object]] = {
        "timeout": st.integers(min_value=1, max_value=600),
        "async": st.booleans(),
    }
    return st.fixed_dictionaries(required, optional=optional)


def prompt_hooks() -> SearchStrategy[JsonObject]:
    required: dict[str, SearchStrategy[object]] = {"type": st.just("prompt"), "prompt": words(40)}
    return st.fixed_dictionaries(required)


def other_hooks() -> SearchStrategy[JsonObject]:
    return st.one_of(command_hooks(other_commands()), prompt_hooks())


def stale_hooks() -> SearchStrategy[JsonObject]:
    return command_hooks(stale_commands())


def matchers() -> SearchStrategy[str]:
    return st.text(alphabet=MATCHER_TEXT, max_size=24)


def groups_of(hooks: SearchStrategy[JsonObject]) -> SearchStrategy[JsonObject]:
    required: dict[str, SearchStrategy[object]] = {"hooks": st.lists(hooks, max_size=3)}
    optional: dict[str, SearchStrategy[object]] = {"matcher": matchers()}
    return st.fixed_dictionaries(required, optional=optional)


def hook_tables(hooks: SearchStrategy[JsonObject]) -> SearchStrategy[HookTable]:
    return st.dictionaries(st.sampled_from(EVENTS), st.lists(groups_of(hooks), max_size=3), max_size=6)


def other_settings() -> SearchStrategy[JsonObject]:
    keys = st.text(alphabet=string.ascii_lowercase, min_size=1, max_size=12).filter(lambda key: key != "hooks")
    values: SearchStrategy[object] = st.one_of(
        st.booleans(),
        st.integers(min_value=-1000, max_value=1000),
        words(),
        st.lists(words(8), max_size=3),
        st.dictionaries(keys, words(8), max_size=2),
    )
    return st.dictionaries(keys, values, max_size=4)


def with_hooks(document: JsonObject, table: HookTable | None) -> JsonObject:
    return document if table is None else {**document, "hooks": table}


def documents(hooks: SearchStrategy[JsonObject]) -> SearchStrategy[JsonObject]:
    return st.builds(with_hooks, other_settings(), st.one_of(st.none(), hook_tables(hooks)))


def documents_with_stale_hooks() -> SearchStrategy[JsonObject]:
    return documents(st.one_of(other_hooks(), stale_hooks()))


def documents_without_script_hooks() -> SearchStrategy[JsonObject]:
    return documents(other_hooks())


class TestHookFilter:
    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_give_the_same_settings_when_the_filter_runs_twice(self, document: JsonObject) -> None:
        once = merged(document)

        assert_that(merged(once)).is_equal_to(once)

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_leave_the_other_hooks_as_they_were_when_the_settings_are_merged(self, document: JsonObject) -> None:
        assert_that(other_hooks_of(merged(document))).is_equal_to(other_hooks_of(document))

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_keep_the_other_settings_when_the_hooks_are_merged(self, document: JsonObject) -> None:
        assert_that(without_hooks(merged(document))).is_equal_to(without_hooks(document))

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_print_nothing_when_the_settings_already_hold_the_merged_hooks(self, document: JsonObject) -> None:
        assert_that(filter_output(merged(document))).is_empty()

    @PROPERTY
    @given(document=documents_without_script_hooks())
    def test_should_print_the_merged_settings_when_none_of_its_hooks_is_present(self, document: JsonObject) -> None:
        assert_that(filter_output(document)).is_not_empty()

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_add_every_hook_of_the_table_when_the_settings_are_merged(self, document: JsonObject) -> None:
        assert_that(last_groups_of(merged(document))).is_equal_to(OURS)

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_leave_only_its_own_hooks_calling_the_script_when_the_settings_are_merged(
        self, document: JsonObject
    ) -> None:
        assert_that(script_commands_of(merged(document))).is_equal_to(OUR_COMMANDS)

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_leave_no_empty_event_behind_when_it_removes_stale_hooks(self, document: JsonObject) -> None:
        assert_that(empty_events_of(merged(document))).is_subset_of(empty_events_of(document))
