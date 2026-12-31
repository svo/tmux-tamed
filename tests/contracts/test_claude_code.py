import json
import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import adapters, plugin, tmux
from tests.support.claude_code import (
    AGENT_NOUN,
    BETWEEN_KINDS,
    COUNTED,
    DEPTH,
    DESCRIPTION,
    LABEL,
    MONITOR,
    PATTERN,
    PLURAL,
    QUESTION_END,
    REPORTING_TYPES,
    RUNNING,
    SHELL,
    TASK_ID,
    TASK_NOTIFICATION,
    TASK_NOUN,
    resumed_by,
)

SAMPLES = Path(__file__).resolve().parent / "samples" / "claude_code"
FILTER = plugin.HOOK_FILTER
WRAPPER = plugin.ADAPTER
SESSION_FIELD = "session_id"
EVENT_FIELD = "hook_event_name"
AGENT_FIELD = "agent_id"
TASKS_FIELD = "background_tasks"
TASK_TYPE_FIELD = "type"
TASK_STATUS_FIELD = "status"
PROMPT_FIELD = "prompt"
LAST_MESSAGE_FIELD = "last_assistant_message"
WRAPPER_FIELDS = frozenset(
    {
        SESSION_FIELD,
        EVENT_FIELD,
        AGENT_FIELD,
        TASKS_FIELD,
        TASK_TYPE_FIELD,
        TASK_STATUS_FIELD,
        PROMPT_FIELD,
        LAST_MESSAGE_FIELD,
    }
)
COMPARED_STRINGS = frozenset({RUNNING, *REPORTING_TYPES, SHELL, MONITOR, TASK_NOTIFICATION, TASK_ID, QUESTION_END})
PRINTED_STRINGS = frozenset({AGENT_NOUN, TASK_NOUN, PLURAL, BETWEEN_KINDS, COUNTED})
TASK_NOTIFICATION_SAMPLE = "UserPromptSubmit-task_notification"
REPORTED_SUBAGENT_SAMPLE = "PostToolBatch-reported-subagent"
STOP = "Stop"
SUBAGENT_TYPE = REPORTING_TYPES[0]
SUBAGENT_SUFFIX = "-subagent"
INTERRUPT = "Interrupt"
UNCAPTURED_EVENTS = frozenset({"StopFailure", INTERRUPT})
NOTIFICATION = "Notification"
PERMISSION_PROMPT = "permission_prompt"
UNASKED_NOTIFICATIONS = ("idle_prompt", "elicitation_dialog", "elicitation_url_dialog")
SESSION_START = "SessionStart"
MARKED_SOURCES = ("startup", "resume", "clear", "fork")
COMPACT = "compact"
MATCHED_FIELDS = {SESSION_START: "source", NOTIFICATION: "notification_type", "PreToolUse": "tool_name"}
MATCHER_FIELD = "matcher"
EVERY_QUALIFIER = ("", "*")
NO_SETTINGS = "{}"
OURS_TABLE = re.compile(r"def ours:\s*\{(.*?)\};", re.DOTALL)
HOOKED_EVENT = re.compile(r"^\s*(\w+):\s*\[", re.MULTILINE)
MATCHER = re.compile(r"matcher:\s*\"([^\"]*)\"")
RESUMED_ID = "4f8a2c1e-9b7d-4e3a-8c6f-2d1b0a9e8f7c"
LONGEST_ID = "a" * 128
REFUSED_IDS = ("", "-option", "_hidden", "has space", "semi;colon", "dollar$sign", "a" * 129)
PRIVATE_VARIABLES = ("TMUX", "TMUX_PANE")
PANE_VARIABLES = {"TMUX": "/nowhere,1,0", "TMUX_PANE": "%0"}
UNSET_VARIABLES = (("TMUX", "TMUX_PANE"), ("TMUX",), ("TMUX_PANE",))
UNSET_IDS = ("without_tmux_or_its_pane", "without_tmux", "without_its_pane")
BACKGROUND_FORK = SAMPLES / "SessionStart-fork-background.json"
TMUX_VERSION = "3.8"
TMUX_CALLS = "tmux-calls"
HOOK_TIMEOUT = 10.0
JQ_PROGRAM = re.compile(r"jq -r '([^']*)'")
JQ_FIELD = re.compile(r"\.(\w+)")
JQ_STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')
HOOK_DEFINITION = re.compile(r"^def (\w+): run\(\"([^\"]*)\"\);$", re.MULTILINE)
ASKING = "asking"
WAITING = "waiting"
READY = "ready"
LABELLED_COMMANDS = (WAITING, ASKING, READY)

InstalledHooks = Mapping[str, list[Mapping[str, object]]]


def ours_table(filter_source: str) -> str:
    match = OURS_TABLE.search(filter_source)
    if match is None:
        raise ValueError("the hook filter defines no ours table")
    return match.group(1)


def wrapper_fields(wrapper_source: str) -> frozenset[str]:
    return frozenset(field for program in JQ_PROGRAM.findall(wrapper_source) for field in JQ_FIELD.findall(program))


def wrapper_strings(wrapper_source: str) -> frozenset[str]:
    return frozenset(
        text for program in JQ_PROGRAM.findall(wrapper_source) for text in JQ_STRING.findall(program) if text
    )


def hook_arguments(filter_source: str) -> dict[str, list[str]]:
    return {name: shlex.split(arguments) for name, arguments in HOOK_DEFINITION.findall(filter_source)}


def compiles(matcher: str) -> bool:
    try:
        re.compile(matcher)
    except re.error:
        return False
    return True


def matches_any(matcher: str, qualifiers: list[str]) -> bool:
    return compiles(matcher) and any(re.fullmatch(matcher, qualifier) for qualifier in qualifiers)


def objects_in(value: object) -> list[Mapping[str, object]]:
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


def installed_hooks() -> InstalledHooks:
    jq = shutil.which("jq")
    if jq is None:
        raise FileNotFoundError("jq is not on PATH")
    paths = ["--arg", "script", str(plugin.SCRIPT), "--arg", "hook", str(WRAPPER), "--from-file", str(FILTER)]
    completed = subprocess.run(
        [jq, "--null-input", *paths], input=NO_SETTINGS, check=True, capture_output=True, encoding="utf-8"
    )
    hooks = json.loads(completed.stdout).get("hooks", {})
    return {str(event): objects_in(groups) for event, groups in hooks.items()}


def installed_matchers(installed: InstalledHooks) -> tuple[tuple[str, str], ...]:
    return tuple(
        (event, str(group[MATCHER_FIELD]))
        for event, groups in installed.items()
        for group in groups
        if MATCHER_FIELD in group
    )


def runs_for(group: Mapping[str, object], qualifier: str) -> bool:
    matcher = group.get(MATCHER_FIELD, "")
    return matcher in EVERY_QUALIFIER or (isinstance(matcher, str) and matches_any(matcher, [qualifier]))


def arguments_of(hook: Mapping[str, object]) -> tuple[str, ...]:
    return tuple(shlex.split(str(hook.get("command", "")))[1:])


@dataclass(frozen=True)
class Sample:
    name: str
    fields: Mapping[str, object]

    @classmethod
    def read(cls, path: Path) -> Self:
        fields = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(fields, dict):
            raise TypeError(f"{path} does not hold a JSON object")
        return cls(path.stem, fields)

    @property
    def event(self) -> str:
        return str(self.fields.get(EVENT_FIELD, ""))

    @property
    def named_event(self) -> str:
        return self.name.partition("-")[0]

    @property
    def from_subagent(self) -> bool:
        return self.name.endswith(SUBAGENT_SUFFIX)

    @property
    def tasks(self) -> tuple[Mapping[str, object], ...]:
        entries = self.fields.get(TASKS_FIELD, [])
        if not isinstance(entries, list):
            return ()
        return tuple(entry for entry in entries if isinstance(entry, dict))

    @property
    def task_fields(self) -> frozenset[str]:
        return frozenset(field for task in self.tasks for field in task)

    @property
    def task_kinds(self) -> frozenset[tuple[object, object]]:
        return frozenset((task.get(TASK_TYPE_FIELD), task.get(TASK_STATUS_FIELD)) for task in self.tasks)

    @property
    def prompt(self) -> str:
        prompt = self.fields.get(PROMPT_FIELD, "")
        return prompt if isinstance(prompt, str) else ""

    @property
    def first_task_id(self) -> str | None:
        found = re.search(TASK_ID, self.prompt)
        return found.group(1) if found else None

    @property
    def agent(self) -> object:
        return self.fields.get(AGENT_FIELD)

    def carries(self, field: str) -> bool:
        return field in self.fields

    def qualifier(self, event: str) -> str:
        return str(self.fields.get(MATCHED_FIELDS.get(event, ""), ""))


@dataclass(frozen=True)
class ClaudeCodeContract:
    samples: tuple[Sample, ...]
    hooked_events: frozenset[str]
    installed: InstalledHooks
    matcher_strings: tuple[str, ...]
    wrapper_fields: frozenset[str]
    wrapper_strings: frozenset[str]
    hook_arguments: Mapping[str, list[str]]

    @classmethod
    def read(cls) -> Self:
        filter_source = FILTER.read_text(encoding="utf-8")
        table = ours_table(filter_source)
        return cls(
            tuple(Sample.read(path) for path in sorted(SAMPLES.glob("*.json"))),
            frozenset(HOOKED_EVENT.findall(table)),
            installed_hooks(),
            tuple(MATCHER.findall(filter_source)),
            wrapper_fields(WRAPPER.read_text(encoding="utf-8")),
            wrapper_strings(WRAPPER.read_text(encoding="utf-8")),
            hook_arguments(filter_source),
        )

    @property
    def sampled_events(self) -> frozenset[str]:
        return frozenset(sample.event for sample in self.samples)

    @property
    def sampled_fields(self) -> frozenset[str]:
        top = frozenset(field for sample in self.samples for field in sample.fields)
        return top | frozenset(field for sample in self.samples for field in sample.task_fields)

    @property
    def stopped_task_kinds(self) -> frozenset[tuple[object, object]]:
        return frozenset(kind for sample in self.samples if sample.event == STOP for kind in sample.task_kinds)

    @property
    def asking_arguments(self) -> tuple[str, ...]:
        return tuple(self.hook_arguments.get(ASKING, [])[1:])

    @property
    def labels(self) -> frozenset[str]:
        return frozenset(label for name in LABELLED_COMMANDS for label in self.hook_arguments.get(name, [])[1:2])

    def sample(self, name: str) -> Sample:
        return {sample.name: sample for sample in self.samples}[name]

    def lacking(self, field: str) -> list[str]:
        return [sample.name for sample in self.samples if not sample.carries(field)]

    def stops_without(self, field: str) -> list[str]:
        return [sample.name for sample in self.samples if sample.event == STOP and not sample.carries(field)]

    def misnamed(self) -> list[str]:
        return [sample.name for sample in self.samples if sample.event != sample.named_event]

    def subagent_samples_without_agent(self) -> list[str]:
        return [sample.name for sample in self.samples if sample.from_subagent and not sample.carries(AGENT_FIELD)]

    def main_agent_samples_with_agent(self) -> list[str]:
        return [sample.name for sample in self.samples if not sample.from_subagent and sample.carries(AGENT_FIELD)]

    def invalid_matchers(self) -> list[str]:
        return [matcher for matcher in self.matcher_strings if not compiles(matcher)]

    def qualifiers(self, event: str) -> list[str]:
        return [sample.qualifier(event) for sample in self.samples if sample.event == event]

    def unmatched_matchers(self) -> list[str]:
        matchers = installed_matchers(self.installed)
        return [matcher for event, matcher in matchers if not matches_any(matcher, self.qualifiers(event))]

    def commands_run(self, event: str, qualifier: str) -> list[tuple[str, ...]]:
        groups = [group for group in self.installed.get(event, []) if runs_for(group, qualifier)]
        return [arguments_of(hook) for group in groups for hook in objects_in(group.get("hooks"))]


class TestClaudeCodeHooks:
    @pytest.fixture(scope="class")
    @classmethod
    def contract(cls) -> ClaudeCodeContract:
        return ClaudeCodeContract.read()

    def test_should_carry_a_session_id_when_claude_code_fires_a_hook(self, contract: ClaudeCodeContract) -> None:
        assert_that(contract.lacking(SESSION_FIELD)).is_empty()

    def test_should_carry_the_event_name_when_claude_code_fires_a_hook(self, contract: ClaudeCodeContract) -> None:
        assert_that(contract.lacking(EVENT_FIELD)).is_empty()

    def test_should_name_the_sample_after_its_event_when_a_hook_input_is_saved(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.misnamed()).is_empty()

    def test_should_carry_an_agent_id_when_a_hook_fires_for_a_subagent(self, contract: ClaudeCodeContract) -> None:
        assert_that(contract.subagent_samples_without_agent()).is_empty()

    def test_should_carry_no_agent_id_when_a_hook_fires_for_the_main_agent(self, contract: ClaudeCodeContract) -> None:
        assert_that(contract.main_agent_samples_with_agent()).is_empty()

    def test_should_have_a_sample_for_every_hooked_event_when_the_event_can_be_captured(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.hooked_events - contract.sampled_events).is_equal_to(UNCAPTURED_EVENTS)

    def test_should_compile_every_matcher_when_the_filter_is_read_as_regular_expressions(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.invalid_matchers()).is_empty()

    def test_should_match_a_sampled_qualifier_when_the_filter_gives_an_event_a_matcher(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.unmatched_matchers()).is_empty()

    def test_should_read_only_fields_the_samples_carry_when_the_wrapper_parses_the_hook_input(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.wrapper_fields - contract.sampled_fields).is_empty()

    def test_should_read_the_session_the_event_and_the_agent_when_the_wrapper_parses_the_hook_input(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.wrapper_fields).is_equal_to(WRAPPER_FIELDS)

    def test_should_list_the_background_tasks_when_the_main_agent_stops(self, contract: ClaudeCodeContract) -> None:
        assert_that(contract.stops_without(TASKS_FIELD)).is_empty()

    def test_should_carry_the_last_message_when_the_main_agent_stops(self, contract: ClaudeCodeContract) -> None:
        assert_that(contract.stops_without(LAST_MESSAGE_FIELD)).is_empty()

    def test_should_describe_a_running_subagent_by_its_type_and_status_when_the_main_agent_stops_while_it_works(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.stopped_task_kinds).contains((SUBAGENT_TYPE, RUNNING))

    def test_should_compare_only_what_claude_code_sends_and_print_only_the_counts_when_the_wrapper_reads_the_hook_input(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.wrapper_strings).is_equal_to(COMPARED_STRINGS | PRINTED_STRINGS)

    def test_should_describe_a_running_shell_by_its_type_and_status_when_the_main_agent_stops_while_it_runs(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.stopped_task_kinds).contains((SHELL, RUNNING))

    def test_should_start_the_prompt_with_the_task_notification_tag_when_claude_code_reports_a_finished_subagent(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.sample(TASK_NOTIFICATION_SAMPLE).prompt).starts_with(TASK_NOTIFICATION)

    def test_should_name_the_finished_subagent_by_its_agent_id_in_the_first_task_id_when_claude_code_reports_it(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.sample(TASK_NOTIFICATION_SAMPLE).first_task_id).is_equal_to(
            contract.sample(REPORTED_SUBAGENT_SAMPLE).agent
        )

    def test_should_watch_the_footer_for_the_busy_text_when_the_filter_defines_the_asking_hook(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.asking_arguments).is_equal_to((LABEL, DEPTH, PATTERN))

    def test_should_watch_the_footer_when_the_filter_hooks_the_permission_prompt_notification(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.commands_run(NOTIFICATION, PERMISSION_PROMPT)).is_equal_to(
            [(ASKING, LABEL, DEPTH, PATTERN)]
        )

    @pytest.mark.parametrize("notification_type", UNASKED_NOTIFICATIONS)
    def test_should_mark_the_pane_waiting_when_the_filter_hooks_a_notification_that_asks_no_permission(
        self, contract: ClaudeCodeContract, notification_type: str
    ) -> None:
        assert_that(contract.commands_run(NOTIFICATION, notification_type)).is_equal_to([(WAITING, LABEL)])

    def test_should_mark_the_pane_waiting_when_the_filter_hooks_a_turn_stopped_with_escape(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.commands_run(INTERRUPT, "")).is_equal_to([(WAITING, LABEL)])

    @pytest.mark.parametrize("source", MARKED_SOURCES)
    def test_should_mark_the_pane_ready_when_the_filter_hooks_a_session_that_starts_resumes_clears_or_forks(
        self, contract: ClaudeCodeContract, source: str
    ) -> None:
        assert_that(contract.commands_run(SESSION_START, source)).is_equal_to([(READY, LABEL)])

    def test_should_run_nothing_when_the_filter_hooks_a_session_start_after_a_compaction(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.commands_run(SESSION_START, COMPACT)).is_empty()

    def test_should_name_claude_code_when_the_filter_defines_a_hook_that_marks_the_pane_waiting(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.labels).is_equal_to({LABEL})


class TestClaudeCodeDescription:
    def test_should_be_listed_when_the_suite_reads_its_adapters(self) -> None:
        assert_that(adapters.ADAPTERS).contains(DESCRIPTION)

    def test_should_describe_its_wrapper_when_the_adapter_is_listed(self) -> None:
        assert_that(DESCRIPTION.wrapper).is_equal_to(WRAPPER)

    def test_should_declare_its_agents_word_when_the_adapter_is_listed(self) -> None:
        assert_that(DESCRIPTION.words).contains("claude")

    def test_should_read_the_events_the_filter_hooks_when_the_adapter_is_listed(self) -> None:
        hooked = HOOKED_EVENT.findall(ours_table(FILTER.read_text(encoding="utf-8")))

        assert_that(DESCRIPTION.hook_events()).is_equal_to(hooked)

    def test_should_head_its_events_table_as_the_readme_does_when_the_adapter_is_listed(self) -> None:
        assert_that(DESCRIPTION.events_header).is_equal_to(("Event", "Matcher", "Command"))

    def test_should_keep_its_usage_and_events_in_the_readme_when_the_adapter_is_listed(self) -> None:
        assert_that(DESCRIPTION.document).is_equal_to(plugin.README)


def resume(session_id: str) -> subprocess.CompletedProcess[str]:
    environment = {name: value for name, value in os.environ.items() if name not in PRIVATE_VARIABLES}
    return subprocess.run(
        [str(WRAPPER), "resume", session_id], check=False, capture_output=True, encoding="utf-8", env=environment
    )


class TestClaudeCodeResume:
    def test_should_print_the_command_that_resumes_the_conversation_when_the_wrapper_is_asked_to_resume_it(
        self,
    ) -> None:
        assert_that(resume(RESUMED_ID).stdout).is_equal_to(f"{resumed_by(RESUMED_ID)}\n")

    def test_should_succeed_when_the_wrapper_is_asked_to_resume_a_plain_id(self) -> None:
        assert_that(resume(RESUMED_ID).returncode).is_zero()

    def test_should_take_an_id_of_128_characters_when_the_wrapper_is_asked_to_resume_it(self) -> None:
        assert_that(resume(LONGEST_ID).stdout).is_equal_to(f"{resumed_by(LONGEST_ID)}\n")

    @pytest.mark.parametrize("session_id", REFUSED_IDS)
    def test_should_fail_when_the_wrapper_is_asked_to_resume_an_id_it_refuses(self, session_id: str) -> None:
        assert_that(resume(session_id).returncode).is_equal_to(1)

    @pytest.mark.parametrize("session_id", REFUSED_IDS)
    def test_should_print_nothing_when_the_wrapper_is_asked_to_resume_an_id_it_refuses(self, session_id: str) -> None:
        refused = resume(session_id)

        assert_that(refused.stdout + refused.stderr).is_empty()


def tmux_calls_outside_a_pane(calls: Path, unset: tuple[str, ...]) -> list[str]:
    kept = {name: value for name, value in PANE_VARIABLES.items() if name not in unset}
    subprocess.run(
        [str(WRAPPER), READY, LABEL],
        input=BACKGROUND_FORK.read_text(encoding="utf-8"),
        env={**tmux.recording_environment(calls, TMUX_VERSION), **kept},
        check=False,
        capture_output=True,
        encoding="utf-8",
        timeout=HOOK_TIMEOUT,
    )
    return calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []


class TestClaudeCodeOutsideAPane:
    @pytest.mark.parametrize("unset", UNSET_VARIABLES, ids=UNSET_IDS)
    def test_should_run_no_tmux_command_when_a_background_copy_of_the_conversation_starts_outside_a_pane(
        self, tmp_path: Path, unset: tuple[str, ...]
    ) -> None:
        assert_that(tmux_calls_outside_a_pane(tmp_path / TMUX_CALLS, unset)).is_empty()
