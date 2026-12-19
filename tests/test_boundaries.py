import re
import shutil
import subprocess
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from functools import partial
from itertools import groupby
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import adapters, plugin, source

ROOT = plugin.ROOT
README = ROOT / "README.md"
TABLE_LINE = re.compile(r"^\|.*\|$")
CELL_BORDER = re.compile(r"(?<!\\)\|")
CODE_SPAN = re.compile(r"`([^`]+)`")
TABLE_BODY = 2
DOCUMENTED: dict[str, tuple[tuple[str, ...], Callable[[], list[str]]]] = {
    "command": (("Command", "Run by", "Effect"), source.commands),
    "option": (("Option", "Default", "Effect"), source.options),
    "format": (("Format", "Shows"), source.formats),
    "pane option": (("Pane option", "Holds"), source.pane_options),
    "hook event": (("Event", "Matcher", "Command"), lambda: adapters.hook_events(adapters.ADAPTERS)),
}
SKILLS = ".claude/skills/"
POSIX_SHEBANG = "#!/bin/sh"
SHELL_SHEBANG = re.compile(r"^#!.*\b(ba|da|k|z)?sh\b")
COMMENT_MARKERS = ("#",)
HCL_COMMENT_MARKERS = ("#", "//")
EXECUTABLE_MODE = "100755"
MACHINE_PATHS = tuple(f"/{folder}/" for folder in ("Users", "home"))
INSTALL_PATHS = ("~/", ".local/", ".tmux/", "/usr/local/")
LISTED_COMMANDS = tuple(adapter.wrapper.name for adapter in adapters.ADAPTERS)
LISTED_LINKS = tuple((adapter.wrapper.name, adapter.wrapper) for adapter in adapters.ADAPTERS)
LISTED_WORDS = tuple(word for adapter in adapters.ADAPTERS for word in adapter.words)
MADE_UP_COMMAND = "tamed-daydream"
MADE_UP_WORDS = ("daydream", "Woolgather")
MADE_UP_HEADER = ("Signal", "Does")
MADE_UP_WRAPPER = plugin.tracked_name(Path(MADE_UP_COMMAND))
MADE_UP_HOOKS = f"{plugin.SHARE_FOLDER}/daydream-hooks"
MADE_UP_DOCUMENT = "daydream.md"
MADE_UP_USAGE = "rehearse [FOLDER]"
MADE_UP_OPTION = "@agent_daydream"
MADE_UP_EVENTS = ("Imagined", "Pondered")
TEXT_WITHOUT_THE_WORD = "first"
TEXT_WITH_THE_WORD = "second"
TEXT_WITH_A_FURTHER_WORD = "third"
MADE_UP_TEXTS = {
    TEXT_WITHOUT_THE_WORD: "marks the pane of an agent",
    TEXT_WITH_THE_WORD: "reads @tamed_DAYDREAM_askers",
    TEXT_WITH_A_FURTHER_WORD: "ends its woolgathering",
}
WRAPPER_LINES = (
    "#!/bin/sh",
    "printf 'usage: %s " + MADE_UP_USAGE + '\\n\' "$0" >&2',
    f"tmux set-option -p {MADE_UP_OPTION} 1",
    "ls ~/",
)


def git(*arguments: str) -> str:
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git is not on PATH")
    return subprocess.run([executable, *arguments], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def tracked_files() -> list[str]:
    return [name for name in git("ls-files", "-z").split("\0") if name]


def tracked_modes() -> dict[str, str]:
    entries = [entry for entry in git("ls-files", "-s", "-z").split("\0") if entry]
    return {entry.split("\t", 1)[1]: entry.split(" ", 1)[0] for entry in entries}


def text_of(name: str) -> str | None:
    try:
        return (ROOT / name).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def text_files() -> Iterator[tuple[str, str]]:
    for name in tracked_files():
        text = text_of(name)
        if text is not None:
            yield name, text


def outside_skills() -> Iterator[tuple[str, str]]:
    return ((name, text) for name, text in text_files() if not name.startswith(SKILLS))


def is_prose(name: str) -> bool:
    path = Path(name)
    return path.suffix == ".md" or path.name.startswith("LICENSE")


def first_line(text: str) -> str:
    return text.partition("\n")[0]


def is_comment(line: str, number: int, markers: tuple[str, ...]) -> bool:
    stripped = line.lstrip()
    if number == 1 and stripped.startswith("#!"):
        return False
    return stripped.startswith(markers)


def comment_lines(name: str, text: str) -> list[str]:
    markers = HCL_COMMENT_MARKERS if name.endswith(".hcl") else COMMENT_MARKERS
    return [f"{name}:{number}" for number, line in enumerate(text.splitlines(), 1) if is_comment(line, number, markers)]


def is_table_line(line: str) -> bool:
    return TABLE_LINE.match(line) is not None


def cells(line: str) -> tuple[str, ...]:
    return tuple(cell.strip() for cell in CELL_BORDER.split(line[1:-1]))


def tables(markdown: str) -> Iterator[list[tuple[str, ...]]]:
    for is_table, lines in groupby(markdown.splitlines(), is_table_line):
        if is_table:
            yield [cells(line) for line in lines]


def table_headed(header: tuple[str, ...]) -> list[tuple[str, ...]]:
    found = [rows for rows in tables(README.read_text(encoding="utf-8")) if rows[0] == header]
    if len(found) != 1:
        raise ValueError(f"{README.name} needs one table headed {' | '.join(header)}, found {len(found)}")
    return found[0][TABLE_BODY:]


def documented(kind: str) -> set[str]:
    header, _ = DOCUMENTED[kind]
    return {span.split()[0] for row in table_headed(header) for span in CODE_SPAN.findall(row[0])}


def defined(kind: str) -> set[str]:
    _, items = DOCUMENTED[kind]
    return set(items())


def core_texts() -> dict[str, str]:
    return {name: (ROOT / name).read_text(encoding="utf-8") for name in plugin.CORE_FILES}


def holds_a_word(text: str, words: Collection[str]) -> bool:
    lowered = text.lower()
    return any(word.lower() in lowered for word in words)


def naming_an_agent(texts: Mapping[str, str], words: Collection[str]) -> list[str]:
    return [name for name, text in texts.items() if holds_a_word(text, words)]


def naming_an_install_path(root: Path, names: Iterable[str]) -> list[str]:
    return [
        name
        for name in plugin.plugin_files(names)
        if any(marker in (root / name).read_text(encoding="utf-8") for marker in INSTALL_PATHS)
    ]


def written(path: Path, lines: Iterable[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return path


def refusal(check: Callable[[], object]) -> str:
    try:
        check()
    except ValueError as refused:
        return str(refused)
    return ""


def events_in(hooks: Path) -> list[str]:
    return hooks.read_text(encoding="utf-8").split()


def no_events() -> list[str]:
    return []


def made_up_adapter(root: Path) -> plugin.Adapter:
    return plugin.Adapter(
        root / MADE_UP_WRAPPER,
        MADE_UP_WORDS,
        partial(events_in, root / MADE_UP_HOOKS),
        MADE_UP_HEADER,
        root / MADE_UP_DOCUMENT,
    )


def listed_events() -> tuple[str, ...]:
    return tuple(event for adapter in adapters.ADAPTERS for event in adapter.hook_events())


def names_of(paths: Iterable[Path]) -> tuple[str, ...]:
    return tuple(path.name for path in paths)


def links_in(home: Path) -> tuple[tuple[str, Path], ...]:
    links = plugin.installed(home).parent.iterdir()
    return tuple(sorted((link.name, link.readlink()) for link in links if link.is_symlink() and link.exists()))


def prepared(home: Path, listed: Iterable[plugin.Adapter]) -> Path:
    plugin.install(home, adapters.links(listed))
    return home


@dataclass(frozen=True)
class MadeUp:
    root: Path
    picked: tuple[str, ...]
    naming_an_install_path: tuple[str, ...]
    links: tuple[str, ...]
    words: tuple[str, ...]
    wrappers: tuple[str, ...]
    events: tuple[str, ...]
    listed_events: tuple[str, ...]
    wordless: str
    eventless: str
    unlisted: tuple[str, ...]
    untracked: tuple[str, ...]
    linked: tuple[tuple[str, Path], ...]
    naming_an_agent: tuple[str, ...]


@pytest.fixture(scope="class")
def made_up(tmp_path_factory: pytest.TempPathFactory) -> MadeUp:
    root = tmp_path_factory.mktemp("made-up")
    written(root / MADE_UP_WRAPPER, WRAPPER_LINES)
    written(root / MADE_UP_HOOKS, MADE_UP_EVENTS)
    written(root / MADE_UP_DOCUMENT, MADE_UP_EVENTS)
    names = (MADE_UP_WRAPPER, MADE_UP_HOOKS, MADE_UP_DOCUMENT)
    adapter = made_up_adapter(root)
    listed = [*adapters.ADAPTERS, adapter]
    return MadeUp(
        root=root,
        picked=tuple(plugin.plugin_files((plugin.ENTRY.name, *names))),
        naming_an_install_path=tuple(naming_an_install_path(root, names)),
        links=tuple(adapters.links(listed)),
        words=tuple(adapters.words(listed)),
        wrappers=names_of(adapters.wrappers(listed)),
        events=tuple(adapters.hook_events(listed)),
        listed_events=listed_events(),
        wordless=refusal(lambda: adapters.words([*adapters.ADAPTERS, replace(adapter, words=())])),
        eventless=refusal(lambda: adapters.hook_events([replace(adapter, hook_events=no_events)])),
        unlisted=tuple(adapters.unlisted_wrappers(adapters.ADAPTERS, [*tracked_files(), MADE_UP_WRAPPER])),
        untracked=tuple(adapters.untracked_wrappers(listed, tracked_files())),
        linked=links_in(prepared(tmp_path_factory.mktemp("made-up-home"), listed)),
        naming_an_agent=tuple(naming_an_agent(MADE_UP_TEXTS, adapters.words(listed))),
    )


def test_should_name_no_agent_when_a_file_belongs_to_the_core() -> None:
    assert_that(naming_an_agent(core_texts(), adapters.words(adapters.ADAPTERS))).is_empty()


def test_should_have_no_comment_when_a_tracked_file_is_code_or_configuration() -> None:
    comments = [line for name, text in outside_skills() if not is_prose(name) for line in comment_lines(name, text)]

    assert_that(comments).is_empty()


def test_should_use_the_posix_shell_when_a_tracked_file_has_a_shell_shebang() -> None:
    offenders = [
        name
        for name, text in outside_skills()
        if SHELL_SHEBANG.match(first_line(text)) and first_line(text) != POSIX_SHEBANG
    ]

    assert_that(offenders).is_empty()


def test_should_be_executable_when_a_tracked_file_has_a_shebang() -> None:
    modes = tracked_modes()
    offenders = [name for name, text in text_files() if text.startswith("#!") and modes[name] != EXECUTABLE_MODE]

    assert_that(offenders).is_empty()


def test_should_mention_no_machine_path_when_a_file_is_tracked() -> None:
    offenders = [name for name, text in outside_skills() if any(marker in text for marker in MACHINE_PATHS)]

    assert_that(offenders).is_empty()


def test_should_name_no_install_path_when_a_file_belongs_to_the_plugin() -> None:
    assert_that(naming_an_install_path(ROOT, tracked_files())).is_empty()


def test_should_list_every_wrapper_when_a_file_is_tracked_under_scripts() -> None:
    assert_that(adapters.unlisted_wrappers(adapters.ADAPTERS, tracked_files())).is_empty()


def test_should_track_every_wrapper_when_an_adapter_is_listed() -> None:
    assert_that(adapters.untracked_wrappers(adapters.ADAPTERS, tracked_files())).is_empty()


def test_should_link_every_listed_wrapper_when_the_home_fixture_prepares_a_fake_home(home: Path) -> None:
    assert_that(links_in(home)).contains(*LISTED_LINKS)


@pytest.mark.parametrize("kind", DOCUMENTED)
def test_should_name_every_item_the_source_defines_when_the_readme_lists_a_kind(kind: str) -> None:
    missing = sorted(defined(kind) - documented(kind))

    assert_that(missing).described_as(f"{kind}s the README does not name").is_empty()


@pytest.mark.parametrize("kind", DOCUMENTED)
def test_should_name_only_items_the_source_defines_when_the_readme_lists_a_kind(kind: str) -> None:
    unknown = sorted(documented(kind) - defined(kind))

    assert_that(unknown).described_as(f"{kind}s the README names but the source does not define").is_empty()


def test_should_show_the_usage_of_the_install_command_when_the_readme_explains_the_hooks() -> None:
    usage = f"{plugin.ADAPTER_COMMAND} {source.adapter_usage()}"

    assert_that(README.read_text(encoding="utf-8")).contains(usage)


class TestAMadeUpAdapter:
    def test_should_link_the_made_up_wrapper_beside_the_listed_ones_when_the_list_holds_it(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.links).contains(*LISTED_COMMANDS, MADE_UP_COMMAND)

    def test_should_hold_the_made_up_word_beside_the_listed_ones_when_the_list_holds_it(self, made_up: MadeUp) -> None:
        assert_that(made_up.words).contains(*LISTED_WORDS, *MADE_UP_WORDS)

    def test_should_hold_the_made_up_wrapper_beside_the_listed_ones_when_the_list_holds_it(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.wrappers).contains(*LISTED_COMMANDS, MADE_UP_COMMAND)

    def test_should_hold_the_made_up_event_beside_the_listed_ones_when_the_list_holds_it(self, made_up: MadeUp) -> None:
        assert_that(made_up.events).contains(*made_up.listed_events, *MADE_UP_EVENTS)

    def test_should_refuse_the_adapter_when_it_declares_no_word(self, made_up: MadeUp) -> None:
        assert_that(made_up.wordless).contains(MADE_UP_COMMAND)

    def test_should_name_the_wrapper_when_its_reader_returns_no_event(self, made_up: MadeUp) -> None:
        assert_that(made_up.eventless).contains(MADE_UP_COMMAND)

    def test_should_report_the_wrapper_when_a_tracked_file_under_scripts_is_no_listed_wrapper(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.unlisted).is_equal_to((MADE_UP_WRAPPER,))

    def test_should_report_the_wrapper_when_a_listed_wrapper_is_not_tracked(self, made_up: MadeUp) -> None:
        assert_that(made_up.untracked).is_equal_to((MADE_UP_WRAPPER,))

    def test_should_link_the_core_and_every_wrapper_when_a_fake_home_is_prepared(self, made_up: MadeUp) -> None:
        assert_that(made_up.linked).contains(
            *plugin.LINKS.items(), *LISTED_LINKS, (MADE_UP_COMMAND, made_up.root / MADE_UP_WRAPPER)
        )

    def test_should_report_the_text_when_it_holds_an_agents_word_inside_a_longer_one_in_another_letter_case(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.naming_an_agent).is_equal_to((TEXT_WITH_THE_WORD, TEXT_WITH_A_FURTHER_WORD))

    def test_should_pick_the_entry_and_the_files_under_scripts_and_share_when_names_are_handed_in(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.picked).is_equal_to((plugin.ENTRY.name, MADE_UP_WRAPPER, MADE_UP_HOOKS))

    def test_should_report_the_file_when_a_file_under_scripts_names_an_install_path(self, made_up: MadeUp) -> None:
        assert_that(made_up.naming_an_install_path).is_equal_to((MADE_UP_WRAPPER,))
