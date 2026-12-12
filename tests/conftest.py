import shutil
import tempfile
from pathlib import Path

import pytest

from tests.support import plugin, tmux
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer

SERVER_ENVIRONMENT = "server_environment"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", f"{SERVER_ENVIRONMENT}(**variables): extra environment variables for the class's tmux server"
    )


def environment_of(request: pytest.FixtureRequest) -> dict[str, str]:
    marker: pytest.Mark | None = request.node.get_closest_marker(SERVER_ENVIRONMENT)
    if marker is None:
        return {}
    return {name: str(value) for name, value in marker.kwargs.items()}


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
    plugin.install(home)
    return home


@pytest.fixture(scope="class")
def server(request: pytest.FixtureRequest, tmux_executable: str, home: Path) -> TmuxServer:
    work = Path(tempfile.mkdtemp())
    request.addfinalizer(lambda: shutil.rmtree(work, ignore_errors=True))
    server = TmuxServer(work, home, environment_of(request))
    server.start()
    request.addfinalizer(server.kill)
    plugin.load(server)
    return server


@pytest.fixture(scope="class")
def screen(request: pytest.FixtureRequest, server: TmuxServer) -> Screen:
    screen = Screen.attach(server)
    request.addfinalizer(screen.kill)
    return screen
