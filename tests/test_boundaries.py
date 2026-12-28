import re
import shutil
import subprocess
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import groupby
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import adapters, plugin, source

ROOT = plugin.ROOT
TABLE_LINE = re.compile(r"^\|.*\|$")
CELL_BORDER = re.compile(r"(?<!\\)\|")
CODE_SPAN = re.compile(r"`([^`]+)`")
TABLE_BODY = 2
SKILLS = ".claude/skills/"
POSIX_SHEBANG = "#!/bin/sh"
POSIX_SHELL = "/bin/sh"
SHELL_SHEBANG = re.compile(r"^#!.*\b(ba|da|k|z)?sh\b")
COMMENT_MARKERS = ("#",)
HCL_COMMENT_MARKERS = ("#", "//")
EXECUTABLE_MODE = "100755"
MACHINE_PATHS = tuple(f"/{folder}/" for folder in ("Users", "home"))
INSTALL_PATHS = (".local/bin", ".tmux/", "/usr/local/")
LOGICAL_LINE = re.compile(r"^(?:.*[|\\][ \t]*\n)*.*", re.MULTILINE)
SHELL_FUNCTION = re.compile(r"^(\w+)\(\) \{\n.*?^\}$", re.MULTILINE | re.DOTALL)
FILE_NAME_SOURCES = (r"find\s", r"xargs -0\s")
PROJECT_LIST = "project_folders"
LOCALE_BOUND_TOOLS = ("sed", "tr", "cut", "grep", "sort")
AWK = "awk"
TEXT_STAGE = re.compile(rf"(?:\A|\||\$\()\s*((?:\w+=\S*\s+)*)({'|'.join((*LOCALE_BOUND_TOOLS, AWK))})\b")
AWK_PROGRAM = re.compile(r"awk[^'\n]*?(?:-F\s*'[^']*'[^'\n]*?)?'([^']*)'")
AWK_LOCALE_WORK = re.compile(r"\b(?:g?sub|match|tolower|toupper)\(|[\w)\]]\s*!?~")
C_LOCALE = "LC_ALL=C"
LISTED_COMMANDS = tuple(adapter.wrapper.name for adapter in adapters.ADAPTERS)
LISTED_LINKS = tuple((adapter.wrapper.name, adapter.wrapper) for adapter in adapters.ADAPTERS)
LISTED_WORDS = tuple(word for adapter in adapters.ADAPTERS for word in adapter.words)
LISTED_KINDS = tuple((f"{adapter.wrapper.name} hook event", adapter.document.name) for adapter in adapters.ADAPTERS)
MADE_UP_COMMAND = "tamed-daydream"
MADE_UP_JOBS = (
    'tmux run-shell -b "$command daydream"',
    'tmux run-shell -b -d 2 "$command daydream >/dev/null 2>&1 || :"',
    "tmux run-shell -bC 'display-message daydream'",
    'tmux run-shell "$command daydream"',
    'tmux bind-key D run-shell -b "$command wake" \\; run-shell -b "$command daydream >/dev/null 2>&1 || :"',
)
MADE_UP_TOOL = "reverie"
MADE_UP_TOOL_FILE = plugin.tracked_name(plugin.tool_path(MADE_UP_TOOL))
MADE_UP_MODULE = f"{plugin.LIB_FOLDER}/reverie.sh"
MADE_UP_PROSE = "reverie.md"
MADE_UP_WORDS = ("daydream", "Woolgather")
MADE_UP_HEADER = ("Signal", "Does")
MADE_UP_WRAPPER = plugin.tracked_name(Path(MADE_UP_COMMAND))
MADE_UP_HOOKS = f"{plugin.SHARE_FOLDER}/daydream-hooks"
MADE_UP_DOCUMENT = "daydream.md"
MADE_UP_USAGE = "rehearse [FOLDER]"
MADE_UP_OPTION = "@agent_daydream"
MADE_UP_EVENTS = ("Imagined", "Pondered")
LEFT_OUT_EVENT = "Pondered"
FURTHER_EVENT = "Wondered"
TWO_TABLES = f"{MADE_UP_DOCUMENT} needs one table headed Signal | Does, found 2"
TEXT_WITHOUT_THE_WORD = "first"
TEXT_WITH_THE_WORD = "second"
TEXT_WITH_A_FURTHER_WORD = "third"
MADE_UP_TEXTS = {
    TEXT_WITHOUT_THE_WORD: "marks the pane of an agent",
    TEXT_WITH_THE_WORD: "reads @tamed_DAYDREAM_askers",
    TEXT_WITH_A_FURTHER_WORD: "ends its woolgathering",
}
MADE_UP_PIPELINES = (
    POSIX_SHEBANG,
    "find . -name '*.md' 2>/dev/null |",
    "    sed 's|^\\./||' | LC_ALL=C sort |",
    "    cut -f 1",
    "folders=$(project_folders | cut -f 1)",
    "rg --files | tr '\\n' '\\0' | xargs -0 ls",
    "rg --files | LC_ALL=C tr '\\n' '\\0' | xargs -0 ls",
    "date | tr ':' ' '",
    "listed() {",
    "    project_folders | awk -F '\\t' '!seen[$1]++'",
    "}",
    "rows() {",
    "    {",
    "        date",
    "        listed",
    "    } | awk -F '\\t' '{ gsub(/\\//, \"-\") } 1' | sort",
    "}",
    "shown() {",
    "    rows | awk '$0 ~ /-/' | LC_ALL=C awk '{ sub(/-/, \"/\") } 1'",
    "}",
    "dated() {",
    "    date | awk '{ sub(/:/, \"-\") } 1'",
    "}",
)
MADE_UP_USAGE_LINE = f"{MADE_UP_COMMAND} {MADE_UP_USAGE}"
USAGE_PRINTING_LINE = "printf 'usage: %s " + MADE_UP_USAGE + '\\n\' "$0" >&2'
WRAPPER_LINES = (POSIX_SHEBANG, USAGE_PRINTING_LINE, f"tmux set-option -p {MADE_UP_OPTION} 1", "ls ~/.local/bin")
SILENT_WRAPPER_LINES = tuple(line for line in WRAPPER_LINES if line != USAGE_PRINTING_LINE)
USAGE_PARAGRAPH = (f"Run `{MADE_UP_USAGE_LINE}` once.", "")
WITHOUT_USAGE = "without-usage"
WITHOUT_AN_EVENT = "without-an-event"
WITH_A_FURTHER_EVENT = "with-a-further-event"
WITH_TWO_TABLES = "with-two-tables"
WITHOUT_TABLE = "without-table"
SILENT = "silent"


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


def table_headed(document: Path, header: tuple[str, ...]) -> list[tuple[str, ...]]:
    found = [rows for rows in tables(document.read_text(encoding="utf-8")) if rows[0] == header]
    if len(found) != 1:
        raise ValueError(f"{document.name} needs one table headed {' | '.join(header)}, found {len(found)}")
    return found[0][TABLE_BODY:]


def without_table(markdown: str, header: tuple[str, ...]) -> str:
    kept: list[str] = []
    for is_table, group in groupby(markdown.splitlines(), is_table_line):
        lines = list(group)
        if not (is_table and cells(lines[0]) == header):
            kept.extend(lines)
    return "".join(f"{line}\n" for line in kept)


@dataclass(frozen=True)
class Documented:
    kind: str
    document: Path
    header: tuple[str, ...]
    items: Callable[[], list[str]]


def kind_of(documented: Documented) -> str:
    return documented.kind


def named(documented: Documented) -> set[str]:
    rows = table_headed(documented.document, documented.header)
    return {span.split()[0] for row in rows for span in CODE_SPAN.findall(row[0])}


def unnamed(documented: Documented) -> list[str]:
    return sorted(set(documented.items()) - named(documented))


def undefined(documented: Documented) -> list[str]:
    return sorted(named(documented) - set(documented.items()))


def not_named(documented: Documented) -> str:
    return f"{documented.kind}s {documented.document.name} does not name"


def not_defined(documented: Documented) -> str:
    return f"{documented.kind}s {documented.document.name} names but the source does not define"


def agent_free_texts() -> dict[str, str]:
    return {name: (ROOT / name).read_text(encoding="utf-8") for name in plugin.agent_free_files(tracked_files())}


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


def plugin_shell_texts() -> Iterator[tuple[str, str]]:
    names = set(plugin.plugin_files(tracked_files()))
    return ((name, text) for name, text in text_files() if name in names and first_line(text) == POSIX_SHEBANG)


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def plugin_texts() -> Iterator[tuple[str, str]]:
    names = set(plugin.plugin_files(tracked_files()))
    return ((name, text) for name, text in text_files() if name in names)


def unsilenced_job_lines(name: str, text: str) -> list[str]:
    return [f"{name}:{line_of(text, job.start())}" for job in plugin.unsilenced_jobs(text)]


def calling(names: Iterable[str]) -> str:
    return rf"(?<![\w./-])(?:{'|'.join(sorted(names))})(?![\w-])"


def project_list_readers(functions: Sequence[re.Match[str]], names: frozenset[str]) -> frozenset[str]:
    more = names | {function[1] for function in functions if re.search(calling(names), function[0])}
    return names if more == names else project_list_readers(functions, more)


def reader_bodies(text: str) -> tuple[frozenset[str], list[tuple[int, int]]]:
    functions = list(SHELL_FUNCTION.finditer(text))
    readers = project_list_readers(functions, frozenset((PROJECT_LIST,)))
    return readers, [function.span() for function in functions if function[1] in readers]


def inside(position: int, spans: Iterable[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in spans)


def carrying_pipelines(text: str) -> Iterator[re.Match[str]]:
    readers, bodies = reader_bodies(text)
    carrying = re.compile(rf"(?<![\w./-])(?:{'|'.join(FILE_NAME_SOURCES)})|{calling(readers)}")
    return (
        pipeline
        for pipeline in LOGICAL_LINE.finditer(text)
        if carrying.search(pipeline[0]) or inside(pipeline.start(), bodies)
    )


def locale_work_in_awk(text: str, position: int) -> bool:
    program = AWK_PROGRAM.match(text, position)
    return program is not None and AWK_LOCALE_WORK.search(program[1]) is not None


def locale_bound(stage: re.Match[str], text: str, position: int) -> bool:
    return C_LOCALE not in stage[1].split() and (stage[2] != AWK or locale_work_in_awk(text, position))


def reading_file_names_in_the_users_locale(name: str, text: str) -> list[str]:
    return [
        f"{name}:{line_of(text, pipeline.start() + stage.start(2))} {stage[2]}"
        for pipeline in carrying_pipelines(text)
        for stage in TEXT_STAGE.finditer(pipeline[0])
        if locale_bound(stage, text, pipeline.start() + stage.start(2))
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


def wrapper_name(adapter: plugin.Adapter) -> str:
    return adapter.wrapper.name


def pane_option_files(listed: Iterable[plugin.Adapter]) -> list[Path]:
    return [plugin.SCRIPT, plugin.CONF, *adapters.wrappers(listed)]


def events_kind(adapter: plugin.Adapter) -> Documented:
    return Documented(
        f"{wrapper_name(adapter)} hook event", adapter.document, adapter.events_header, adapter.hook_events
    )


def documented_kinds(listed: Sequence[plugin.Adapter]) -> list[Documented]:
    return [
        Documented("command", plugin.README, ("Command", "Run by", "Effect"), source.commands),
        Documented("option", plugin.README, ("Option", "Default", "Effect"), source.options),
        Documented("format", plugin.README, ("Format", "Shows"), source.formats),
        Documented(
            "pane option",
            plugin.README,
            ("Pane option", "Holds"),
            partial(source.pane_options, pane_option_files(listed)),
        ),
        *(events_kind(adapter) for adapter in listed),
    ]


def events_table(events: Iterable[str]) -> tuple[str, ...]:
    return (
        f"| {' | '.join(MADE_UP_HEADER)} |",
        "| --- | --- |",
        *(f"| `{event}` | marks the pane |" for event in events),
        "",
    )


def without(event: str) -> tuple[str, ...]:
    return tuple(kept for kept in MADE_UP_EVENTS if kept != event)


def usage_line(adapter: plugin.Adapter) -> str:
    return f"{wrapper_name(adapter)} {source.adapter_usage(adapter.wrapper)}"


def unshown_usage(adapter: plugin.Adapter) -> list[str]:
    usage = usage_line(adapter)
    return [] if usage in adapter.document.read_text(encoding="utf-8") else [usage]


def not_shown(adapter: plugin.Adapter) -> str:
    return f"the usage {adapter.document.name} does not show"


def with_document(adapter: plugin.Adapter, folder: str, lines: Iterable[str]) -> plugin.Adapter:
    document = adapter.document.parent / folder / adapter.document.name
    return replace(adapter, document=written(document, lines))


def rewritten(adapter: plugin.Adapter, folder: Path, rewrite: Callable[[str], str]) -> plugin.Adapter:
    document = folder / adapter.document.name
    document.write_text(rewrite(adapter.document.read_text(encoding="utf-8")), encoding="utf-8")
    return replace(adapter, document=document)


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
    kinds: tuple[tuple[str, str], ...]
    wordless: str
    eventless: str
    unlisted: tuple[str, ...]
    untracked: tuple[str, ...]
    linked: tuple[tuple[str, Path], ...]
    naming_an_agent: tuple[str, ...]
    pane_options: tuple[str, ...]
    unshown_usage: tuple[str, ...]
    shown_usage: tuple[str, ...]
    usageless: str
    not_shown: str
    unnamed: tuple[str, ...]
    undefined: tuple[str, ...]
    not_named: str
    not_defined: str
    two_tables: str


@pytest.fixture(scope="class")
def made_up(tmp_path_factory: pytest.TempPathFactory) -> MadeUp:
    root = tmp_path_factory.mktemp("made-up")
    written(root / MADE_UP_WRAPPER, WRAPPER_LINES)
    written(root / MADE_UP_HOOKS, MADE_UP_EVENTS)
    table = events_table(MADE_UP_EVENTS)
    written(root / MADE_UP_DOCUMENT, (*USAGE_PARAGRAPH, *table))
    names = (MADE_UP_WRAPPER, MADE_UP_HOOKS, MADE_UP_DOCUMENT)
    adapter = made_up_adapter(root)
    listed = [*adapters.ADAPTERS, adapter]
    without_usage = with_document(adapter, WITHOUT_USAGE, table)
    silent = replace(adapter, wrapper=written(root / SILENT / MADE_UP_WRAPPER, SILENT_WRAPPER_LINES))
    without_an_event = events_kind(with_document(adapter, WITHOUT_AN_EVENT, events_table(without(LEFT_OUT_EVENT))))
    with_a_further_event = events_kind(
        with_document(adapter, WITH_A_FURTHER_EVENT, events_table((*MADE_UP_EVENTS, FURTHER_EVENT)))
    )
    with_two_tables = events_kind(with_document(adapter, WITH_TWO_TABLES, (*table, *table)))
    return MadeUp(
        root=root,
        picked=tuple(plugin.plugin_files((plugin.ENTRY.name, *names))),
        naming_an_install_path=tuple(naming_an_install_path(root, names)),
        links=tuple(adapters.links(listed)),
        words=tuple(adapters.words(listed)),
        wrappers=names_of(adapters.wrappers(listed)),
        events=tuple(adapters.hook_events(listed)),
        listed_events=listed_events(),
        kinds=tuple((kind.kind, kind.document.name) for kind in documented_kinds(listed)),
        wordless=refusal(lambda: adapters.words([*adapters.ADAPTERS, replace(adapter, words=())])),
        eventless=refusal(lambda: adapters.hook_events([replace(adapter, hook_events=no_events)])),
        unlisted=tuple(adapters.unlisted_wrappers(adapters.ADAPTERS, [*tracked_files(), MADE_UP_WRAPPER])),
        untracked=tuple(adapters.untracked_wrappers(listed, tracked_files())),
        linked=links_in(prepared(tmp_path_factory.mktemp("made-up-home"), listed)),
        naming_an_agent=tuple(naming_an_agent(MADE_UP_TEXTS, adapters.words(listed))),
        pane_options=tuple(source.pane_options(pane_option_files(listed))),
        unshown_usage=tuple(unshown_usage(without_usage)),
        shown_usage=tuple(unshown_usage(adapter)),
        usageless=refusal(lambda: usage_line(silent)),
        not_shown=not_shown(without_usage),
        unnamed=tuple(unnamed(without_an_event)),
        undefined=tuple(undefined(with_a_further_event)),
        not_named=not_named(without_an_event),
        not_defined=not_defined(with_a_further_event),
        two_tables=refusal(lambda: unnamed(with_two_tables)),
    )


@dataclass(frozen=True)
class Stripped:
    usage: str
    unshown_usage: tuple[str, ...]
    document: str
    header: str
    without_table: str


@pytest.fixture(scope="class", params=adapters.ADAPTERS, ids=wrapper_name)
def stripped(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Stripped:
    adapter: plugin.Adapter = request.param
    usage = usage_line(adapter)
    without_usage = rewritten(adapter, tmp_path_factory.mktemp(WITHOUT_USAGE), lambda text: text.replace(usage, ""))
    tableless = rewritten(
        adapter, tmp_path_factory.mktemp(WITHOUT_TABLE), partial(without_table, header=adapter.events_header)
    )
    return Stripped(
        usage=usage,
        unshown_usage=tuple(unshown_usage(without_usage)),
        document=adapter.document.name,
        header=" | ".join(adapter.events_header),
        without_table=refusal(lambda: unnamed(events_kind(tableless))),
    )


def test_should_name_no_agent_when_a_file_belongs_to_the_core_or_a_tool() -> None:
    assert_that(naming_an_agent(agent_free_texts(), adapters.words(adapters.ADAPTERS))).is_empty()


def test_should_pick_the_core_the_tool_and_the_module_when_the_agent_free_files_are_picked() -> None:
    picked = plugin.agent_free_files((MADE_UP_TOOL_FILE, MADE_UP_MODULE, MADE_UP_PROSE), (MADE_UP_TOOL,))

    assert_that(picked).is_equal_to([*plugin.CORE_FILES, MADE_UP_TOOL_FILE, MADE_UP_MODULE])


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


def unparsed_by_the_systems_shell(names: Iterable[str]) -> list[str]:
    return [
        name for name in names if subprocess.run([POSIX_SHELL, "-n", name], cwd=ROOT, capture_output=True).returncode
    ]


def test_should_parse_under_the_systems_shell_when_a_tracked_file_has_the_posix_shebang() -> None:
    offenders = unparsed_by_the_systems_shell(
        name for name, text in outside_skills() if first_line(text) == POSIX_SHEBANG
    )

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


def test_should_run_each_text_tool_under_the_c_locale_when_a_pipeline_of_the_plugin_carries_file_names() -> None:
    offenders = [
        stage for name, text in plugin_shell_texts() for stage in reading_file_names_in_the_users_locale(name, text)
    ]

    assert_that(offenders).is_empty()


def test_should_report_each_text_tool_in_the_users_locale_when_a_pipeline_carries_file_names() -> None:
    offenders = reading_file_names_in_the_users_locale(MADE_UP_MODULE, "\n".join(MADE_UP_PIPELINES))

    assert_that(offenders).is_equal_to(
        [
            f"{MADE_UP_MODULE}:{line} {tool}"
            for line, tool in ((3, "sed"), (4, "cut"), (5, "cut"), (6, "tr"), (16, "awk"), (16, "sort"), (19, "awk"))
        ]
    )


def test_should_silence_each_background_job_when_the_plugin_starts_one() -> None:
    offenders = [line for name, text in plugin_texts() for line in unsilenced_job_lines(name, text)]

    assert_that(offenders).is_empty()


def test_should_report_each_background_job_that_can_print_when_a_module_starts_one() -> None:
    offenders = unsilenced_job_lines(MADE_UP_MODULE, "\n".join(MADE_UP_JOBS))

    assert_that(offenders).is_equal_to([f"{MADE_UP_MODULE}:{line}" for line in (1, 5)])


def test_should_list_every_wrapper_when_a_file_is_tracked_under_scripts() -> None:
    assert_that(adapters.unlisted_wrappers(adapters.ADAPTERS, tracked_files())).is_empty()


def test_should_track_every_wrapper_when_an_adapter_is_listed() -> None:
    assert_that(adapters.untracked_wrappers(adapters.ADAPTERS, tracked_files())).is_empty()


def test_should_track_every_tool_when_a_tool_is_listed() -> None:
    assert_that(plugin.untracked_tools(plugin.TOOLS, tracked_files())).is_empty()


def test_should_report_the_tool_when_a_listed_tool_is_not_tracked() -> None:
    assert_that(plugin.untracked_tools((*plugin.TOOLS, MADE_UP_TOOL), tracked_files())).is_equal_to([MADE_UP_TOOL_FILE])


def test_should_report_the_tool_when_a_tracked_file_under_scripts_is_no_listed_tool() -> None:
    assert_that(adapters.unlisted_wrappers(adapters.ADAPTERS, [*tracked_files(), MADE_UP_TOOL_FILE])).is_equal_to(
        [MADE_UP_TOOL_FILE]
    )


def test_should_report_nothing_when_a_tracked_file_under_scripts_is_a_listed_tool() -> None:
    tools = (*plugin.TOOLS, MADE_UP_TOOL)

    assert_that(adapters.unlisted_wrappers(adapters.ADAPTERS, [*tracked_files(), MADE_UP_TOOL_FILE], tools)).is_empty()


def test_should_link_every_listed_wrapper_when_the_home_fixture_prepares_a_fake_home(home: Path) -> None:
    assert_that(links_in(home)).contains(*LISTED_LINKS)


@pytest.mark.parametrize("kind", documented_kinds(adapters.ADAPTERS), ids=kind_of)
def test_should_name_every_item_the_source_defines_when_the_readme_lists_a_kind(kind: Documented) -> None:
    assert_that(unnamed(kind)).described_as(not_named(kind)).is_empty()


@pytest.mark.parametrize("kind", documented_kinds(adapters.ADAPTERS), ids=kind_of)
def test_should_name_only_items_the_source_defines_when_the_readme_lists_a_kind(kind: Documented) -> None:
    assert_that(undefined(kind)).described_as(not_defined(kind)).is_empty()


@pytest.mark.parametrize("adapter", adapters.ADAPTERS, ids=wrapper_name)
def test_should_show_the_usage_of_the_install_command_when_the_readme_explains_the_hooks(
    adapter: plugin.Adapter,
) -> None:
    assert_that(unshown_usage(adapter)).described_as(not_shown(adapter)).is_empty()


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

    def test_should_hold_the_made_up_events_kind_beside_the_listed_ones_when_the_list_holds_it(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.kinds).contains(*LISTED_KINDS, (f"{MADE_UP_COMMAND} hook event", MADE_UP_DOCUMENT))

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

    def test_should_read_the_pane_option_when_a_wrapper_sets_it(self, made_up: MadeUp) -> None:
        assert_that(made_up.pane_options).contains(MADE_UP_OPTION)

    def test_should_report_the_usage_when_the_document_does_not_show_it(self, made_up: MadeUp) -> None:
        assert_that(made_up.unshown_usage).is_equal_to((MADE_UP_USAGE_LINE,))

    def test_should_report_nothing_when_the_document_shows_the_usage(self, made_up: MadeUp) -> None:
        assert_that(made_up.shown_usage).is_empty()

    def test_should_name_the_wrapper_when_it_prints_no_usage(self, made_up: MadeUp) -> None:
        assert_that(made_up.usageless).contains(MADE_UP_COMMAND)

    def test_should_name_the_document_when_it_does_not_show_the_usage(self, made_up: MadeUp) -> None:
        assert_that(made_up.not_shown).contains(MADE_UP_DOCUMENT)

    def test_should_report_the_event_when_the_document_does_not_name_it(self, made_up: MadeUp) -> None:
        assert_that(made_up.unnamed).is_equal_to((LEFT_OUT_EVENT,))

    def test_should_report_the_event_when_the_document_names_one_the_reader_does_not_return(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.undefined).is_equal_to((FURTHER_EVENT,))

    def test_should_name_the_document_when_it_does_not_name_an_event(self, made_up: MadeUp) -> None:
        assert_that(made_up.not_named).contains(MADE_UP_DOCUMENT)

    def test_should_name_the_document_when_it_names_an_event_the_reader_does_not_return(self, made_up: MadeUp) -> None:
        assert_that(made_up.not_defined).contains(MADE_UP_DOCUMENT)

    def test_should_refuse_the_document_when_it_has_two_events_tables(self, made_up: MadeUp) -> None:
        assert_that(made_up.two_tables).is_equal_to(TWO_TABLES)

    def test_should_pick_the_entry_and_the_files_under_scripts_and_share_when_names_are_handed_in(
        self, made_up: MadeUp
    ) -> None:
        assert_that(made_up.picked).is_equal_to((plugin.ENTRY.name, MADE_UP_WRAPPER, MADE_UP_HOOKS))

    def test_should_report_the_file_when_a_file_under_scripts_names_an_install_path(self, made_up: MadeUp) -> None:
        assert_that(made_up.naming_an_install_path).is_equal_to((MADE_UP_WRAPPER,))


class TestADocumentWithoutItsAdaptersParts:
    def test_should_refuse_the_document_when_it_has_no_events_table(self, stripped: Stripped) -> None:
        assert_that(stripped.without_table).is_equal_to(
            f"{stripped.document} needs one table headed {stripped.header}, found 0"
        )

    def test_should_report_the_usage_when_the_document_has_lost_it(self, stripped: Stripped) -> None:
        assert_that(stripped.unshown_usage).is_equal_to((stripped.usage,))
