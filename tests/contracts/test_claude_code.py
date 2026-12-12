import json
import re
import shlex
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.claude_code import DEPTH, LABEL, PATTERN

SAMPLES = Path(__file__).resolve().parent / "samples" / "claude_code"
FILTER = plugin.HOOK_FILTER
WRAPPER = plugin.ADAPTER
SESSION_FIELD = "session_id"
EVENT_FIELD = "hook_event_name"
AGENT_FIELD = "agent_id"
WRAPPER_FIELDS = frozenset({SESSION_FIELD, EVENT_FIELD, AGENT_FIELD})
SUBAGENT_SUFFIX = "-subagent"
UNCAPTURED_EVENTS = frozenset({"StopFailure"})
MATCHED_FIELDS = {"SessionStart": "source", "Notification": "notification_type", "PreToolUse": "tool_name"}
OURS_TABLE = re.compile(r"def ours:\s*\{(.*?)\};", re.DOTALL)
HOOKED_EVENT = re.compile(r"^\s*(\w+):\s*\[", re.MULTILINE)
EVENT_MATCHER = re.compile(r"(\w+):\s*\[\s*\{matcher:\s*\"([^\"]*)\"\}")
MATCHER = re.compile(r"matcher:\s*\"([^\"]*)\"")
JQ_PROGRAM = re.compile(r"jq -r '([^']*)'")
JQ_FIELD = re.compile(r"\.(\w+)")
HOOK_DEFINITION = re.compile(r"^def (\w+): run\(\"([^\"]*)\"\);$", re.MULTILINE)
ASKING = "asking"
LABELLED_COMMANDS = ("waiting", ASKING, "ready")


def ours_table(filter_source: str) -> str:
    match = OURS_TABLE.search(filter_source)
    if match is None:
        raise ValueError("the hook filter defines no ours table")
    return match.group(1)


def wrapper_fields(wrapper_source: str) -> frozenset[str]:
    return frozenset(field for program in JQ_PROGRAM.findall(wrapper_source) for field in JQ_FIELD.findall(program))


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

    def carries(self, field: str) -> bool:
        return field in self.fields

    def qualifier(self, event: str) -> str:
        return str(self.fields.get(MATCHED_FIELDS.get(event, ""), ""))


@dataclass(frozen=True)
class ClaudeCodeContract:
    samples: tuple[Sample, ...]
    hooked_events: frozenset[str]
    matchers: Mapping[str, str]
    matcher_strings: tuple[str, ...]
    wrapper_fields: frozenset[str]
    hook_arguments: Mapping[str, list[str]]

    @classmethod
    def read(cls) -> Self:
        filter_source = FILTER.read_text(encoding="utf-8")
        table = ours_table(filter_source)
        return cls(
            tuple(Sample.read(path) for path in sorted(SAMPLES.glob("*.json"))),
            frozenset(HOOKED_EVENT.findall(table)),
            dict(EVENT_MATCHER.findall(table)),
            tuple(MATCHER.findall(filter_source)),
            wrapper_fields(WRAPPER.read_text(encoding="utf-8")),
            hook_arguments(filter_source),
        )

    @property
    def sampled_events(self) -> frozenset[str]:
        return frozenset(sample.event for sample in self.samples)

    @property
    def sampled_fields(self) -> frozenset[str]:
        return frozenset(field for sample in self.samples for field in sample.fields)

    @property
    def asking_arguments(self) -> tuple[str, ...]:
        return tuple(self.hook_arguments.get(ASKING, [])[1:])

    @property
    def labels(self) -> frozenset[str]:
        return frozenset(label for name in LABELLED_COMMANDS for label in self.hook_arguments.get(name, [])[1:2])

    def lacking(self, field: str) -> list[str]:
        return [sample.name for sample in self.samples if not sample.carries(field)]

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
        return [matcher for event, matcher in self.matchers.items() if not matches_any(matcher, self.qualifiers(event))]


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

    def test_should_watch_the_footer_for_the_busy_text_when_the_filter_defines_the_asking_hook(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.asking_arguments).is_equal_to((LABEL, DEPTH, PATTERN))

    def test_should_name_claude_code_when_the_filter_defines_a_hook_that_marks_the_pane_waiting(
        self, contract: ClaudeCodeContract
    ) -> None:
        assert_that(contract.labels).is_equal_to({LABEL})
