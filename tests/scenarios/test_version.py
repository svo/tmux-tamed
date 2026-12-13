from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin, tmux
from tests.support.tmux import TmuxServer

OLDER_VERSIONS = ("3.7", "3.3a", "2.4", "next-3.7")
NEW_ENOUGH_VERSIONS = ("3.8", "3.8a", "3.10", "next-3.9", "4.0", "master")
VERSION_WITHOUT_THE_FORMAT = "2.3"
OLDER = "3.7"
NEW_ENOUGH = "3.8"
REFUSAL = "tamed needs tmux 3.8 or later, found tmux {}"
MESSAGE_COMMAND = "display-message "
MESSAGE = MESSAGE_COMMAND + REFUSAL
CONTROL_MESSAGE = "%message "
LOADING = "set-option -g @tamed_command "
TAMED_COMMAND = "#{@tamed_command}"
ATTACHED_CLIENTS = 1
CALL_TIMEOUT = 10.0
MESSAGE_TIMEOUT = 10.0


@dataclass(frozen=True)
class Loaded:
    version: str
    status: int
    calls: tuple[str, ...]

    @property
    def messages(self) -> tuple[str, ...]:
        return tuple(call for call in self.calls if call.startswith(MESSAGE_COMMAND))

    @property
    def other_calls(self) -> tuple[str, ...]:
        return tuple(call for call in self.calls if not call.startswith(MESSAGE_COMMAND))

    @property
    def loads(self) -> tuple[str, ...]:
        return tuple(call for call in self.calls if call.startswith(LOADING))


def recorded(calls: Path) -> tuple[str, ...]:
    return tuple(calls.read_text(encoding="utf-8").splitlines()) if calls.exists() else ()


def load_with(factory: pytest.TempPathFactory, client: str, server: str | None = None) -> Loaded:
    calls = factory.mktemp("tmux-calls") / "calls"
    completed = plugin.run_entry(tmux.recording_environment(calls, client, server, ATTACHED_CLIENTS))
    tmux.wait_until(lambda: bool(recorded(calls)), CALL_TIMEOUT)
    return Loaded(server or client, completed.returncode, recorded(calls))


class OlderTmuxBehaviour:
    def test_should_show_one_message_when_tmux_is_older_than_3_8(self, loaded: Loaded) -> None:
        assert_that(loaded.messages).is_length(1)

    def test_should_name_the_version_it_found_when_tmux_is_older_than_3_8(self, loaded: Loaded) -> None:
        assert_that(loaded.messages).contains(MESSAGE.format(loaded.version))

    def test_should_set_nothing_when_tmux_is_older_than_3_8(self, loaded: Loaded) -> None:
        assert_that(loaded.other_calls).is_empty()

    def test_should_exit_successfully_when_tmux_is_older_than_3_8(self, loaded: Loaded) -> None:
        assert_that(loaded.status).is_equal_to(0)


class TestOlderTmux(OlderTmuxBehaviour):
    @pytest.fixture(scope="class", params=OLDER_VERSIONS)
    @classmethod
    def loaded(cls, request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Loaded:
        return load_with(tmp_path_factory, str(request.param))


class TestTmuxWithoutTheVersionFormat(OlderTmuxBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def loaded(cls, tmp_path_factory: pytest.TempPathFactory) -> Loaded:
        return load_with(tmp_path_factory, VERSION_WITHOUT_THE_FORMAT, "")


class TestServerOlderThanItsClient(OlderTmuxBehaviour):
    @pytest.fixture(scope="class")
    @classmethod
    def loaded(cls, tmp_path_factory: pytest.TempPathFactory) -> Loaded:
        return load_with(tmp_path_factory, NEW_ENOUGH, OLDER)


class TestServerNewerThanItsClient:
    @pytest.fixture(scope="class")
    @classmethod
    def loaded(cls, tmp_path_factory: pytest.TempPathFactory) -> Loaded:
        return load_with(tmp_path_factory, OLDER, NEW_ENOUGH)

    def test_should_load_the_plugin_once_when_the_server_is_3_8_or_later_and_its_client_is_older(
        self, loaded: Loaded
    ) -> None:
        assert_that(loaded.loads).is_length(1)

    def test_should_show_no_message_when_the_server_is_3_8_or_later_and_its_client_is_older(
        self, loaded: Loaded
    ) -> None:
        assert_that(loaded.messages).is_empty()


class TestNewEnoughTmux:
    @pytest.fixture(scope="class", params=NEW_ENOUGH_VERSIONS)
    @classmethod
    def loaded(cls, request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Loaded:
        return load_with(tmp_path_factory, str(request.param))

    def test_should_load_the_plugin_once_when_tmux_is_3_8_or_later(self, loaded: Loaded) -> None:
        assert_that(loaded.loads).is_length(1)

    def test_should_show_no_message_when_tmux_is_3_8_or_later(self, loaded: Loaded) -> None:
        assert_that(loaded.messages).is_empty()


@dataclass(frozen=True)
class Attached:
    output: str
    tamed_command: str

    @property
    def messages(self) -> tuple[str, ...]:
        return tuple(line for line in self.output.splitlines() if line.startswith(CONTROL_MESSAGE))


@pytest.mark.server_environment(**tmux.reporting_environment(OLDER))
@pytest.mark.loaded_at_start
class TestOlderServerStartedWithoutAClient:
    @pytest.fixture(scope="class")
    @classmethod
    def attached(cls, server: TmuxServer) -> Attached:
        output = server.control_output(REFUSAL.format(OLDER), MESSAGE_TIMEOUT)
        return Attached(output, server.display(TAMED_COMMAND))

    def test_should_show_the_message_to_a_client_that_attaches_later_when_the_server_is_older_than_3_8(
        self, attached: Attached
    ) -> None:
        assert_that(attached.messages).contains(CONTROL_MESSAGE + REFUSAL.format(OLDER))

    def test_should_set_nothing_when_the_server_is_older_than_3_8_and_no_client_is_attached(
        self, attached: Attached
    ) -> None:
        assert_that(attached.tamed_command).is_empty()
