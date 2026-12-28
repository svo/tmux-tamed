import json
import shlex
import shutil
import string
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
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
FOLDER = str(INSTALL)
SCRIPT = str(INSTALL / plugin.CORE_COMMAND)
HOOK = str(INSTALL / plugin.ADAPTER_COMMAND)
PREVIOUS_INSTALL = Path("/opt/previous agents/bin")
OLD_PATHS = (str(INSTALL / plugin.OLD_CORE_COMMAND), str(PREVIOUS_INSTALL / plugin.OLD_CORE_COMMAND))
REMOVAL = ("--args", "--")
TIMEOUT = 5
TABLE: tuple[tuple[str, str | None, str], ...] = (
    ("Stop", None, f"waiting '{LABEL}'"),
    ("StopFailure", None, f"waiting '{LABEL}'"),
    ("Interrupt", None, f"waiting '{LABEL}'"),
    ("PermissionRequest", None, f"asking '{LABEL}' {DEPTH} '{PATTERN}'"),
    ("PreToolUse", "AskUserQuestion|ExitPlanMode", f"waiting '{LABEL}'"),
    ("Notification", "permission_prompt", f"asking '{LABEL}' {DEPTH} '{PATTERN}'"),
    ("Notification", "idle_prompt|elicitation_dialog|elicitation_url_dialog", f"waiting '{LABEL}'"),
    ("UserPromptSubmit", None, "working"),
    ("PostToolBatch", None, "working"),
    ("SessionStart", "startup|resume|clear|fork", f"ready '{LABEL}'"),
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
    "Interrupt",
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


def our_groups(event: str) -> list[JsonObject]:
    return [our_group(matcher, arguments) for named, matcher, arguments in TABLE if named == event]


OURS = {event: our_groups(event) for event, _, _ in TABLE}
OUR_COMMANDS = sorted((event, f"{HOOK} {arguments}") for event, _, arguments in TABLE)


def paths_in(folder: str) -> tuple[str, str]:
    return f"{folder}/{plugin.CORE_COMMAND}", f"{folder}/{plugin.ADAPTER_COMMAND}"


def spellings(path: str) -> tuple[str, str]:
    return path, path.replace("'", "'\\''")


def require_jq() -> str:
    if JQ is None:
        raise FileNotFoundError("jq is not on PATH")
    return JQ


def removal_of(removed: Sequence[str]) -> list[str]:
    return [*REMOVAL, *removed] if removed else []


def filter_output(document: JsonObject, removed: Sequence[str] = (), folder: str = FOLDER) -> str:
    script, hook = paths_in(folder)
    arguments = ["--null-input", "--arg", "script", script, "--arg", "hook", hook, "--from-file", str(HOOK_FILTER)]
    completed = subprocess.run(
        [require_jq(), *arguments, *removal_of(removed)],
        input=json.dumps(document),
        check=True,
        capture_output=True,
        encoding="utf-8",
    )
    return completed.stdout


def as_object(value: object) -> JsonObject:
    return value if isinstance(value, dict) else {}


def merged(document: JsonObject, removed: Sequence[str] = (), folder: str = FOLDER) -> JsonObject:
    output = filter_output(document, removed, folder)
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


def calls_any(hook: object, paths: Sequence[str]) -> bool:
    return any(calls(command_of(hook), path) for path in paths)


def calls(command: str, path: str) -> bool:
    return any(spelling in command for spelling in spellings(path))


def others_in(groups: list[object], removed: Sequence[str]) -> list[HookPair]:
    replaced = (SCRIPT, *removed)
    return [(matcher_of(group), hook) for group in groups for hook in hooks_in(group) if not calls_any(hook, replaced)]


def other_hooks_of(document: JsonObject, removed: Sequence[str] = ()) -> dict[str, list[HookPair]]:
    kept = {event: others_in(groups, removed) for event, groups in table_of(document).items()}
    return {event: pairs for event, pairs in kept.items() if pairs}


def commands_of(document: JsonObject) -> list[tuple[str, str]]:
    table = table_of(document)
    return [
        (event, command_of(hook)) for event, groups in table.items() for group in groups for hook in hooks_in(group)
    ]


def script_commands_of(document: JsonObject) -> list[tuple[str, str]]:
    return sorted(pair for pair in commands_of(document) if SCRIPT in pair[1])


def old_commands_of(document: JsonObject, removed: Sequence[str]) -> list[tuple[str, str]]:
    return [pair for pair in commands_of(document) if any(calls(pair[1], path) for path in removed)]


def invocations_of(document: JsonObject, folder: str) -> list[tuple[str, list[str]]]:
    script, _ = paths_in(folder)
    return sorted((event, shlex.split(command)) for event, command in commands_of(document) if calls(command, script))


def first_words_of(document: JsonObject, folder: str) -> set[str]:
    return {words[0] for _, words in invocations_of(document, folder)}


def table_invocations(folder: str) -> list[tuple[str, list[str]]]:
    _, hook = paths_in(folder)
    return sorted((event, [hook, *shlex.split(arguments)]) for event, _, arguments in TABLE)


def last_groups_of(document: JsonObject) -> dict[str, list[object]]:
    table = table_of(document)
    return {event: groups[-len(OURS[event]) :] for event, groups in table.items() if event in OURS and groups}


def empty_events_of(document: JsonObject) -> set[str]:
    return {event for event, groups in table_of(document).items() if not groups}


def without_hooks(document: JsonObject) -> JsonObject:
    return {key: value for key, value in document.items() if key != "hooks"}


def words(max_size: int = 24, min_size: int = 0) -> SearchStrategy[str]:
    return st.text(alphabet=TEXT, min_size=min_size, max_size=max_size)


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


def outside_our_commands(path: str) -> bool:
    return not any(calls(command, path) for _, command in OUR_COMMANDS)


def old_paths() -> SearchStrategy[str]:
    return st.one_of(st.sampled_from(OLD_PATHS), words(min_size=4)).filter(outside_our_commands)


def old_path_commands(removed: Sequence[str]) -> SearchStrategy[str]:
    around = st.tuples(words(12), st.sampled_from(removed), words(12)).map("".join)
    previous = st.tuples(st.sampled_from(removed), st.sampled_from(PREVIOUS_ARGUMENTS)).map(
        lambda parts: f"{parts[0]}-claude {parts[1]}"
    )
    return st.one_of(around, previous)


@dataclass(frozen=True)
class Placement:
    folder: str
    document: JsonObject


def install_folders() -> SearchStrategy[str]:
    return words(min_size=1).map(lambda folder: f"/{folder}")


def placements_in(folder: str) -> SearchStrategy[Placement]:
    script, hook = paths_in(folder)
    others = command_hooks(words(48).filter(lambda command: not calls(command, script)))
    stale = command_hooks(st.sampled_from(PREVIOUS_ARGUMENTS).map(lambda arguments: f"{hook} {arguments}"))
    return st.builds(Placement, st.just(folder), documents(st.one_of(others, prompt_hooks(), stale)))


def placements() -> SearchStrategy[Placement]:
    return install_folders().flatmap(placements_in)


@dataclass(frozen=True)
class Upgrade:
    document: JsonObject
    removed: tuple[str, ...]


def upgrades_from(removed: list[str]) -> SearchStrategy[Upgrade]:
    hooks = st.one_of(other_hooks(), stale_hooks(), command_hooks(old_path_commands(removed)))
    return st.builds(Upgrade, documents(hooks), st.just(tuple(removed)))


def upgrades() -> SearchStrategy[Upgrade]:
    return st.lists(old_paths(), min_size=1, max_size=3, unique=True).flatmap(upgrades_from)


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

    @PROPERTY
    @given(upgrade=upgrades())
    def test_should_leave_no_hook_calling_an_old_path_when_old_paths_are_removed(self, upgrade: Upgrade) -> None:
        assert_that(old_commands_of(merged(upgrade.document, upgrade.removed), upgrade.removed)).is_empty()

    @PROPERTY
    @given(upgrade=upgrades())
    def test_should_leave_the_other_hooks_as_they_were_when_old_paths_are_removed(self, upgrade: Upgrade) -> None:
        after = merged(upgrade.document, upgrade.removed)

        assert_that(other_hooks_of(after, upgrade.removed)).is_equal_to(
            other_hooks_of(upgrade.document, upgrade.removed)
        )

    @PROPERTY
    @given(upgrade=upgrades())
    def test_should_keep_the_other_settings_when_old_paths_are_removed(self, upgrade: Upgrade) -> None:
        after = merged(upgrade.document, upgrade.removed)

        assert_that(without_hooks(after)).is_equal_to(without_hooks(upgrade.document))

    @PROPERTY
    @given(upgrade=upgrades())
    def test_should_add_every_hook_of_the_table_when_old_paths_are_removed(self, upgrade: Upgrade) -> None:
        assert_that(last_groups_of(merged(upgrade.document, upgrade.removed))).is_equal_to(OURS)

    @PROPERTY
    @given(upgrade=upgrades())
    def test_should_give_the_same_settings_when_the_filter_runs_twice_with_old_paths(self, upgrade: Upgrade) -> None:
        once = merged(upgrade.document, upgrade.removed)

        assert_that(merged(once, upgrade.removed)).is_equal_to(once)

    @PROPERTY
    @given(upgrade=upgrades())
    def test_should_print_nothing_when_the_filter_runs_again_with_the_same_old_paths(self, upgrade: Upgrade) -> None:
        once = merged(upgrade.document, upgrade.removed)

        assert_that(filter_output(once, upgrade.removed)).is_empty()

    @PROPERTY
    @given(placement=placements())
    def test_should_call_the_wrapper_as_the_first_shell_word_when_the_install_folder_is_generated(
        self, placement: Placement
    ) -> None:
        once = merged(placement.document, folder=placement.folder)

        assert_that(first_words_of(once, placement.folder)).is_equal_to({paths_in(placement.folder)[1]})

    @PROPERTY
    @given(placement=placements())
    def test_should_run_only_the_table_through_the_wrapper_when_the_install_folder_is_generated(
        self, placement: Placement
    ) -> None:
        once = merged(placement.document, folder=placement.folder)

        assert_that(invocations_of(once, placement.folder)).is_equal_to(table_invocations(placement.folder))

    @PROPERTY
    @given(placement=placements())
    def test_should_print_nothing_when_the_filter_runs_again_for_a_generated_install_folder(
        self, placement: Placement
    ) -> None:
        once = merged(placement.document, folder=placement.folder)

        assert_that(filter_output(once, folder=placement.folder)).is_empty()

    @PROPERTY
    @given(document=documents_with_stale_hooks())
    def test_should_merge_as_without_old_paths_when_a_removed_path_is_empty(self, document: JsonObject) -> None:
        assert_that(merged(document, ("",))).is_equal_to(merged(document))
