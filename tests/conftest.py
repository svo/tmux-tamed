import shutil
import tempfile
from pathlib import Path

import pytest

from tests.support import plugin, tmux
from tests.support.tmux import TmuxServer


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
    server = TmuxServer(work, home)
    server.start()
    request.addfinalizer(server.kill)
    plugin.load(server)
    return server
