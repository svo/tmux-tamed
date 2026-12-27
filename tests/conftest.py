import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.support import adapters, plugin, tmux
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

SERVER_ENVIRONMENT = "server_environment"
SERVER_SETTINGS = "server_settings"
PREVIOUS_SETUP = "previous_setup"
SERVER_WITHOUT = "server_without"
SERVER_STUBS = "server_stubs"
PLUGIN_LOAD_MAY_FAIL = "plugin_load_may_fail"
LOADED_AT_START = "loaded_at_start"
LOADED_THROUGH_LINK = "loaded_through_link"
SERVER_NAMED = "server_named"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", f"{SERVER_ENVIRONMENT}(**variables): extra environment variables for the class's tmux server"
    )
    config.addinivalue_line(
        "markers",
        f"{SERVER_SETTINGS}(*lines): configuration lines the class's tmux server reads before the plugin loads",
    )
    config.addinivalue_line(
        "markers", f"{PREVIOUS_SETUP}: the class's tmux server loads the configuration tamed replaces, not the plugin"
    )
    config.addinivalue_line(
        "markers",
        f"{SERVER_WITHOUT}(*commands): commands the PATH of the class's tmux server leaves out, stubs included",
    )
    config.addinivalue_line(
        "markers", f"{SERVER_STUBS}(*folders): folders of stubs first on the PATH of the class's tmux server"
    )
    config.addinivalue_line(
        "markers", f"{PLUGIN_LOAD_MAY_FAIL}: the class's tmux server keeps running when loading the plugin fails"
    )
    config.addinivalue_line(
        "markers",
        f"{LOADED_AT_START}(line=None): the class's tmux server loads the plugin from its startup configuration, "
        "after the settings, with the line given or else tamed's run-shell line",
    )
    config.addinivalue_line(
        "markers",
        f"{LOADED_THROUGH_LINK}: the class's tmux server loads the plugin through a link to its folder whose name holds "
        "quotes, a hash, a dollar, a backslash and the characters of a glob pattern",
    )
    config.addinivalue_line(
        "markers", f"{SERVER_NAMED}(name): the socket name of the class's tmux server, in place of a random one"
    )


def environment_of(request: pytest.FixtureRequest) -> dict[str, str]:
    marker: pytest.Mark | None = request.node.get_closest_marker(SERVER_ENVIRONMENT)
    if marker is None:
        return {}
    return {name: str(value) for name, value in marker.kwargs.items()}


def settings_of(request: pytest.FixtureRequest) -> tuple[str, ...]:
    marker: pytest.Mark | None = request.node.get_closest_marker(SERVER_SETTINGS)
    if marker is None:
        return ()
    return tuple(str(line) for line in marker.args)


def loading_line_of(marker: pytest.Mark) -> str:
    return str(marker.args[0]) if marker.args else plugin.configuration_line()


def startup_of(request: pytest.FixtureRequest) -> tuple[str, ...]:
    marker: pytest.Mark | None = request.node.get_closest_marker(LOADED_AT_START)
    if marker is None:
        return settings_of(request)
    return (*settings_of(request), loading_line_of(marker))


def missing_of(request: pytest.FixtureRequest) -> tuple[str, ...]:
    marker: pytest.Mark | None = request.node.get_closest_marker(SERVER_WITHOUT)
    if marker is None:
        return ()
    return tuple(str(command) for command in marker.args)


def stubs_of(request: pytest.FixtureRequest) -> tuple[Path, ...]:
    marker: pytest.Mark | None = request.node.get_closest_marker(SERVER_STUBS)
    if marker is None:
        return ()
    return tuple(Path(folder) for folder in marker.args)


def name_of(request: pytest.FixtureRequest) -> str | None:
    marker: pytest.Mark | None = request.node.get_closest_marker(SERVER_NAMED)
    if marker is None:
        return None
    return str(marker.args[0])


def loaded_already(server: TmuxServer) -> None:
    return None


def loader_of(request: pytest.FixtureRequest) -> Callable[[TmuxServer], object]:
    if request.node.get_closest_marker(PREVIOUS_SETUP) is not None:
        return plugin.load_previous
    if request.node.get_closest_marker(LOADED_AT_START) is not None:
        return loaded_already
    if request.node.get_closest_marker(LOADED_THROUGH_LINK) is not None:
        return plugin.load_through_link
    if request.node.get_closest_marker(PLUGIN_LOAD_MAY_FAIL) is not None:
        return plugin.try_load
    return plugin.load


@pytest.fixture(scope="session")
def tmux_executable() -> str:
    if tmux.TMUX is None:
        pytest.fail("tmux 3.8 or later is required, but tmux is not on PATH")
    major, minor = tmux.version_of(tmux.TMUX)
    if (major, minor) < tmux.MINIMUM_VERSION:
        pytest.fail(f"tmux 3.8 or later is required, found tmux {major}.{minor}")
    return tmux.TMUX


@pytest.fixture(scope="class")
def home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    home = tmp_path_factory.mktemp("home")
    plugin.install(home, adapters.links(adapters.ADAPTERS))
    return home


@pytest.fixture(scope="class")
def server(request: pytest.FixtureRequest, tmux_executable: str, home: Path) -> TmuxServer:
    work = Path(tempfile.mkdtemp())
    request.addfinalizer(lambda: shutil.rmtree(work, ignore_errors=True))
    server = TmuxServer(work, home, environment_of(request), missing_of(request), stubs_of(request), name_of(request))
    server.start(settings=startup_of(request))
    request.addfinalizer(server.kill)
    loader_of(request)(server)
    return server


@pytest.fixture(scope="class")
def screen(request: pytest.FixtureRequest, server: TmuxServer) -> Screen:
    screen = Screen.attach(server)
    request.addfinalizer(screen.kill)
    return screen
