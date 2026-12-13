import os
import re
import subprocess
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support.tmux import STUBS

WAKE_TIME_SAMPLE = Path(__file__).resolve().parent / "samples" / "macos" / "kern.waketime"
WAKE_SECONDS = "1767225600"
DIGITS = re.compile(r"[0-9]+")
NAMES = re.compile(r"[A-Z][a-z]+")
SPACES = re.compile(r"\s+")
WAKE_SECONDS_FIRST = r"^\{ sec = [0-9]+, "


def shape(line: str) -> str:
    return SPACES.sub(" ", NAMES.sub("A", DIGITS.sub("N", line))).strip()


class TestWakeTimeOnMacOS:
    @pytest.fixture(scope="class")
    @classmethod
    def printed(cls) -> str:
        environment = {"PATH": os.environ["PATH"], "LC_ALL": "C", "FAKE_WAKE_SEC": WAKE_SECONDS}
        command = [str(STUBS / "sysctl"), "-n", "kern.waketime"]
        return subprocess.run(command, env=environment, check=True, capture_output=True, text=True).stdout

    @pytest.fixture(scope="class")
    @classmethod
    def sample(cls) -> str:
        return WAKE_TIME_SAMPLE.read_text(encoding="utf-8")

    def test_should_print_the_wake_time_in_the_shape_macos_prints_it_when_a_wake_time_is_set(
        self, printed: str, sample: str
    ) -> None:
        assert_that(shape(printed)).is_equal_to(shape(sample))

    def test_should_start_with_the_wake_seconds_when_macos_prints_the_wake_time(self, sample: str) -> None:
        assert_that(sample).matches(WAKE_SECONDS_FIRST)
