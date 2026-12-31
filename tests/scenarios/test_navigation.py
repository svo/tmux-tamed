import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import takewhile

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, tmux
from tests.support.agent import WINDOW, FakeAgent
from tests.support.screen import (
    BLACK_TEXT,
    LIGHT_BACKGROUND,
    Screen,
    colours_before,
    foreground_before,
    styled_line,
)
from tests.support.tmux import TmuxServer

AGENT_SESSIONS = ("alpha", "beta", "gamma")
WAITING_ORDER = ("gamma", "alpha", "beta")
WORKING_SESSION = "busy"
IDLE_SESSION = "idle"
SPARE_SESSION = "spare"
SEMICOLON_SESSION = "idle;"
TITLES = {"alpha": "Planning", "beta": "Testing", "gamma": "Reviewing", WORKING_SESSION: "Building"}
MENU_TITLE = " Sessions "
MENU_BORDER = "│"
NOTE_GAP = "  "
CLOSE = "Close"
NO_OTHERS = "No other agents waiting"
DISPLAY_TIME = "2000"
CLOCK_TIMEOUT = 3.0
MESSAGE_TIMEOUT = 5.0
WIDTH_TIMEOUT = 5.0
NARROW_WIDTH = "80"
VERY_NARROW_WIDTH = "40"
NARROWEST_WIDTH = "21"
TINY_WIDTH = "10"
ON_A_SHELL = (claude_code.background_task(claude_code.SHELL),)
ON_A_MONITOR = (claude_code.background_task(claude_code.MONITOR),)
ON_AN_AGENT = (claude_code.background_task("subagent"),)
ON_AGENTS_AND_A_SHELL = (*ON_A_SHELL, *ON_AN_AGENT, *ON_AN_AGENT)
MANY_SESSION = "many"
MANY_AGENTS = (("Fix", ON_A_SHELL), ("Watch", ON_A_MONITOR), ("Plain", ()), ("Map", ON_AGENTS_AND_A_SHELL))
DELEGATING_SESSION = "delegating"
FITTING_SESSION = "api"
FITTING_BACKGROUND_TITLE = "Fix test"
PASSING_BACKGROUND_TITLE = "Fix tests"
UNTITLED_SESSION = "frontend"
FULL_SESSION = "frontend-api"
HASH_SESSION = "customer-docs"
HASH_TEXT = "job #1"
CREWED_SESSION = "crewed"
CREWED_AGENTS = (("Lead", ()), ("Fix", ON_AN_AGENT), ("Ship", ON_AN_AGENT))
EMOJI_SESSION = "\U0001f642\U0001f642\U0001f642"
PORTAL_SESSION = "customer-portal-site"
PORTAL_TITLE = "Investigate flaky integration tests in CI pipeline"
API_SESSION = "api-edge"
API_TITLE = "Refactor #12 #34 in the authentication middleware"
DOCS_SESSION = "docs-site"
DOCS_TITLE = "Rédiger éléments du café"
WEB_SESSION = "web"
WEB_TITLE = "Build"
STAGING_SESSION = "customer-portal-staging"
WIDE_SESSION = "a-session-whose-name-is-wider-than-the-client-" * 3
WIDE_PREFIX_LENGTH = 20
WIDE_CHARACTER_SESSION = "\u8a9e" * 26
WIDER_CHARACTER_SESSION = "\u5b57" * 40
ACCENTED_SESSION = "\u00e9" * 32
ACCENTED_TITLE = "Fix"
STYLE_MARKUP = "#[fg=red]"
STYLED_SESSION = STYLE_MARKUP * 9
ELLIPSIS = "…"
MORE = ">"
ATTACHED = "(attached)"
FIRST_TITLE = "First"
SECOND_TITLE = "Second"
PAIR_SESSION = "pair"
SECOND_WINDOW = "second"
OLDER_SESSION = "xray"
NEWER_SESSION = "yank"
NINE_SESSION = "nine"
TEN_SESSION = "ten"
NINE_AND_TEN = ("%9", "%10")
LATER_SESSION = "later"
SHARING_SESSIONS = ("zulu", "alfa", "mike")
SESSIONS_EIGHT_TO_TEN = ("$8", "$9", "$10")
A_MINUTE = 60
PREFIX = "C-b"
NEXT_KEY = "a"
MENU_KEY = "S"
SESSION_TREE_KEY = "s"
WINDOW_TREE_KEY = "w"
CLIENT_LIST_KEY = "D"
BUFFER_LIST_KEY = "="
OPTIONS_KEY = "C"
COPY_MODE_KEY = "["
VIEW_KEY = "?"
PICKERS_UNDER_THE_TREE = (CLIENT_LIST_KEY, BUFFER_LIST_KEY, OPTIONS_KEY)
TREE_MODE = "tree-mode"
CLIENT_MODE = "client-mode"
BUFFER_MODE = "buffer-mode"
OPTIONS_MODE = "options-mode"
COPY_MODE = "copy-mode"
VIEW_MODE = "view-mode"
NO_MODE = ""
ROOT_TABLE = "root"
MOUSE_ON = "set -g mouse on"
ZOOMED = "1"
UNZOOMED = "0"
COPIED_TEXT = "copied"
NEWER_AGENT = "newer"
SOLO_SESSION = "solo"
GONE_CLIENT = "gone"
PICKER_TIMEOUT = 5.0
LEAVE_TIMEOUT = 2.0
PRESSES_TIMEOUT = 5.0
UNHURRIED_QUIET = "600"
ALPHA = "Alpha"
ASK = "Ask"
KILO = "Kilo"
LIMA = "Lima"
MIXED_SESSION = "mix"
MIXED_WINDOW = "trio"
JOBS_WINDOW = "jobs"
SOLO_TITLE = "Wait"
SOLO_WAITING = f"({SOLO_TITLE} waiting"
SOLO_SESSION_NAME = f"{SOLO_SESSION}: "
ONE_WINDOW = "1 windows"
LONE_SESSION = "lone"
LONE_TITLE = "Solo"
CREW_SESSION = "crew"
CREW_WINDOW = "duo"
OSCAR = "Oscar"
PAPA = "Papa"
MARKED_SESSION = "marked"
MARKED_WINDOW = "flagged"
QUEBEC = "Quebec"
ROMEO = "Romeo"
MARKED_WORKING = f"({ROMEO} working 0m)"
STYLE = re.compile(r"\x1b\[[0-9;]*m")
SELECTED_STYLE = "bg=colour201"
SELECTED_MARK = "\x1b[48;5;201m"
FIRST_ENTRY = "g"
MIXED_WAITING = f"({ALPHA} waiting 0m) ({ASK} waiting 0m)"
MIXED_WORKING = f"({KILO} working 0m)"
MIXED_SESSION_ROW = f"{MIXED_SESSION}: 2 windows {MIXED_WAITING} ({LIMA} working 0m) {MIXED_WORKING}"
MIXED_WINDOW_ROW = f"{MIXED_WINDOW} {MIXED_WAITING}* {MIXED_WORKING}"
JOBS_WINDOW_ROW = f'{JOBS_WINDOW}-: "{claude_code.titled(LIMA)}"'
SOLO_WINDOW_ROW = f'{SOLO_SESSION} ({SOLO_TITLE} waiting 0m)*: "{claude_code.titled(SOLO_TITLE)}"'
LONE_SESSION_ROW = f"{LONE_SESSION}: 1 windows ({LONE_TITLE} working 0m)"
CREW_WINDOW_ROW = f"{CREW_WINDOW}*"
BRANCH = "├"
LAST_BRANCH = "└"
NESTED_MARKS = (BRANCH, LAST_BRANCH)
MIXED_BLOCK = (
    (MIXED_SESSION, f"({ALPHA} waiting 0m)"),
    (BRANCH, f"({ASK} waiting 0m)"),
    (BRANCH, f"({LIMA} working 0m)"),
    (LAST_BRANCH, f"({KILO} working 0m)"),
)
CREW_BLOCK = ((CREW_SESSION, f"({OSCAR} working 0m)"), (LAST_BRANCH, f"({PAPA} working 0m)"))
SOLO_BLOCK = ((SOLO_SESSION, f"({SOLO_TITLE} waiting 0m)"),)
LONE_BLOCK = ((LONE_SESSION, f"({LONE_TITLE} working 0m)"),)
WAITING_PAST_THE_LIMIT = f"(waiting 0m){MORE}"
WORKING_PAST_THE_LIMIT = f"(working 0m){MORE}"
NARROWEST_ROWS_BENEATH = ((BRANCH, WAITING_PAST_THE_LIMIT), (LAST_BRANCH, WORKING_PAST_THE_LIMIT))
NARROWEST_BLOCKS = {
    "21": ((MIXED_SESSION, ""), *NARROWEST_ROWS_BENEATH),
    **dict.fromkeys(("22", "23", "24"), ((MIXED_SESSION, WAITING_PAST_THE_LIMIT), *NARROWEST_ROWS_BENEATH)),
}
FRONTEND_SESSION = "frontend-shop"
FRONTEND_TITLE = "Fix login"
EXACT_FIT_SESSION = "checkout"
EXACT_FIT_TITLE = "Fix"
FILLING_TITLE = "Update the API"
PASSING_TITLE = "Update the APIs"
FILLING_ROW = (LAST_BRANCH, f"({FILLING_TITLE} working 0m)")
PASSING_ROW = (LAST_BRANCH, f"(Update the{ELLIPSIS} working 0m)")
SHORTENED_ROW = (BRANCH, f"(Investigate flak{ELLIPSIS} waiting 0m)")
NARROWEST_WIDTHS = ("21", "22", "23", "24")
QUEUE_SESSION = "queue"
WRITE = "Write"
TEST = "Test"
LINT = "Lint"
SHIP = "Ship"
TWICE_SESSION = "twice"
ECHO = "Echo"
AGAIN_AT = "5"
BUILD_SESSION = "build"
PACK = "Pack"
MAKE = "Make"
OWN_WINDOW = "own"
READ = "Read"
PLAN = "Plan"
WAITING = claude_code.start_session
WORKING = claude_code.prompt
QUEUE_AGENTS = ((WRITE, 120, WORKING), (TEST, 60, WAITING), (LINT, 180, WAITING), (SHIP, 300, WORKING))
BUILD_AGENTS = ((PACK, 120, WORKING), (MAKE, 240, WORKING))
OWN_AGENTS = ((READ, 30, WAITING), (PLAN, 30, WORKING))
ECHO_WAITING_FOR = 90
QUEUE_BLOCK = (
    (QUEUE_SESSION, f"({LINT} waiting 3m)"),
    (BRANCH, f"({TEST} waiting 1m)"),
    (BRANCH, f"({SHIP} working 5m)"),
    (LAST_BRANCH, f"({WRITE} working 2m)"),
)
BUILD_BLOCK = ((BUILD_SESSION, f"({MAKE} working 4m)"), (LAST_BRANCH, f"({PACK} working 2m)"))
TWICE_BLOCK = ((TWICE_SESSION, f"({ECHO} waiting 1m)"),)
OWN_BLOCK = ((tmux.SESSION, f"{ATTACHED} ({READ} waiting 0m)"), (LAST_BRANCH, f"({PLAN} working 0m)"))
DOWN = "Down"
TO_THE_THIRD_ROW = (DOWN, DOWN)
STACK_SESSION = "stack"
LEAD = "Lead"
STACKED = ("One", "Two", "Three")
SHORT_HEIGHT = "9"
ALL_SESSIONS = "All sessions"
SHORT_MENU = (tmux.SESSION, STACK_SESSION, BRANCH, ALL_SESSIONS, CLOSE)
AHEAD_SESSION = "ahead"
BEHIND_SESSION = "behind"
AHEAD_BY = 10 * A_MINUTE
BEHIND_BY = 65 * A_MINUTE + A_MINUTE // 2
MINUTES = "@agent_minutes"
TREE_STATE = "@agent_tree_state"


@dataclass(frozen=True)
class Hops:
    oldest: str
    middle: str
    newest: str
    from_shell: str
    from_oldest: str
    from_middle: str
    from_newest: str


@dataclass(frozen=True)
class Menu:
    screen: str
    names: tuple[str, ...]
    notes: dict[str, str]
    selected: str
    picked: str
    closed: str


@dataclass(frozen=True)
class Listing:
    screen: str
    names: tuple[str, ...]


@dataclass(frozen=True)
class NarrowMenu:
    rows: tuple[str, ...]
    names: tuple[str, ...]
    notes: dict[str, str]


@dataclass(frozen=True)
class MixedSessions:
    session_tree: str
    window_tree: str
    styled_window_tree: str
    menu: tuple[str, ...]


@dataclass(frozen=True)
class SeveralAgents:
    menu: tuple[str, ...]
    styled: str
    selected: str
    picked: str
    ship: str


@dataclass(frozen=True)
class Navigation:
    hops: Hops
    menu: Menu


@dataclass(frozen=True)
class Tie:
    second: str
    waiting: frozenset[str]
    first: str
    later: str
    from_shell: str
    from_first: str
    menu: Menu


@dataclass(frozen=True)
class SharedTie:
    sessions: tuple[str, ...]
    menu: Menu


@dataclass(frozen=True)
class Ties:
    windows: Tie
    sessions: Tie
    nine_and_ten: Tie
    shared: SharedTie


@dataclass(frozen=True)
class Ages:
    minutes_ahead: str
    state_ahead: str
    state_behind: str
    notes: dict[str, str]


@dataclass(frozen=True)
class Reaction:
    screen: str
    shown: str


@dataclass(frozen=True)
class LoneAgent:
    shell: str
    agent: str
    without_agents: Reaction
    from_shell: str
    from_agent: Reaction


@dataclass(frozen=True)
class Departure:
    landed: str
    modes: tuple[str, str]
    zooms: tuple[str, str]


@dataclass(frozen=True)
class Departures:
    agent: str
    session_tree: Departure
    window_tree: Departure
    client_list: Departure
    buffer_list: Departure
    options: Departure
    copy_mode: Departure
    view_mode: Departure
    tree_over_a_zoom: Departure
    tree_over_pickers: Departure


@dataclass(frozen=True)
class KeptTree:
    screen: str
    modes: tuple[str, str]


@dataclass(frozen=True)
class Hop:
    landed: str
    zooms: tuple[str, str]


@dataclass(frozen=True)
class ZoomedHops:
    hidden: str
    neighbour: str
    zoomed: str
    into_the_zoom: Hop
    on_to_the_neighbour: Hop
    onto_the_zoomed_agent: Hop
    left_behind: tuple[str, str]


@dataclass(frozen=True)
class ZoomedPick:
    hidden: str
    landed: str
    zooms: tuple[str, str]
    tree: tuple[str, str]


def entitle(fake: FakeAgent, title: str) -> None:
    fake.retitle(claude_code.titled(title))


def wait_for_a_later_second(server: TmuxServer, mark: int) -> None:
    server.wait_until(lambda: int(time.time()) > mark, CLOCK_TIMEOUT)


def start_session_after(fake: FakeAgent, title: str, after: int) -> int:
    entitle(fake, title)
    wait_for_a_later_second(fake.server, after)
    return int(claude_code.start_session(fake))


def start_sessions_in_order(fakes: dict[str, FakeAgent]) -> None:
    mark = 0
    for name in WAITING_ORDER:
        mark = start_session_after(fakes[name], TITLES[name], mark)


def start_working_session(server: TmuxServer) -> FakeAgent:
    fake = agent.start_in_session(server, WORKING_SESSION)
    entitle(fake, TITLES[WORKING_SESSION])
    claude_code.prompt(fake)
    return fake


def next_from(server: TmuxServer, screen: Screen, pane: str) -> str:
    screen.show(pane)
    plugin.run(server, "next", screen.client, pane=pane)
    return screen.shown_pane


def tour(server: TmuxServer, screen: Screen, shell: str, fakes: dict[str, FakeAgent]) -> Hops:
    oldest, middle, newest = [fakes[name].pane for name in WAITING_ORDER]
    return Hops(
        oldest,
        middle,
        newest,
        next_from(server, screen, shell),
        next_from(server, screen, oldest),
        next_from(server, screen, middle),
        next_from(server, screen, newest),
    )


def rows_of(capture: str) -> list[str]:
    return [line.strip(f"{MENU_BORDER} ") for line in capture.splitlines() if MENU_BORDER in line]


def block_of(rows: Sequence[str], session: str) -> tuple[tuple[str, str], ...]:
    entries = [(name, note.strip()) for name, _, note in (row.partition(NOTE_GAP) for row in rows)]
    start = next((index for index, (name, _) in enumerate(entries) if name == session), len(entries))
    beneath = takewhile(lambda entry: entry[0] in NESTED_MARKS, entries[start + 1 :])
    return (*entries[start : start + 1], *beneath)


def entries_of(capture: str) -> tuple[tuple[str, ...], dict[str, str]]:
    entries = [row.partition(NOTE_GAP) for row in rows_of(capture)]
    return tuple(name for name, _, _ in entries), {name: note.strip() for name, _, note in entries}


def open_menu(server: TmuxServer, screen: Screen) -> str:
    plugin.run(server, "sessions", screen.client, pane=screen.shown_pane)
    return screen.wait_for_text(CLOSE)


def client_width(server: TmuxServer, screen: Screen) -> str:
    return server.tmux("display-message", "-p", "-c", screen.client, "#{client_width}")


def narrow(server: TmuxServer, screen: Screen, width: str) -> None:
    screen.outer.tmux("resize-window", "-t", screen.pane, "-x", width)
    server.wait_until(lambda: client_width(server, screen) == width, WIDTH_TIMEOUT)


def waiting_in_session(server: TmuxServer, session: str, title: str) -> None:
    fake = agent.start_in_session(server, session)
    entitle(fake, title)
    claude_code.start_session(fake)


def working_in_session(server: TmuxServer, session: str, title: str) -> None:
    fake = agent.start_in_session(server, session)
    entitle(fake, title)
    claude_code.prompt(fake)


def row_starting(rows: tuple[str, ...], start: str) -> str:
    return next((row for row in rows if row.startswith(start)), "")


def narrow_menu(server: TmuxServer, screen: Screen, shell: str, width: str) -> NarrowMenu:
    narrow(server, screen, width)
    screen.show(shell)
    shown = open_menu(server, screen)
    names, notes = entries_of(shown)
    return NarrowMenu(tuple(rows_of(shown)), names, notes)


def close_menu(screen: Screen) -> None:
    screen.send("q")
    screen.wait_for_text_gone(CLOSE)


def narrow_menu_closed(server: TmuxServer, screen: Screen, shell: str, width: str) -> NarrowMenu:
    menu = narrow_menu(server, screen, shell, width)
    close_menu(screen)
    return menu


def menus_at(server: TmuxServer, screen: Screen, shell: str, widths: Sequence[str]) -> dict[str, NarrowMenu]:
    return {width: narrow_menu_closed(server, screen, shell, width) for width in widths}


def panes_beside(server: TmuxServer, first: FakeAgent, name: str, count: int) -> list[FakeAgent]:
    fakes = [first]
    for index in range(1, count):
        fakes.append(agent.start_in_split(server, fakes[-1].pane, f"{name}-{index}"))
    return fakes


def working_then_waiting(
    server: TmuxServer, first: FakeAgent, name: str, waiting: Sequence[str], working: Sequence[str]
) -> FakeAgent:
    fakes = panes_beside(server, first, name, len(working) + len(waiting))
    for fake, title in zip(fakes, (*working, *waiting), strict=True):
        entitle(fake, title)
    for fake in fakes[: len(working)]:
        claude_code.prompt(fake)
    for fake in fakes[len(working) :]:
        claude_code.start_session(fake)
    return first


def marked_at(fake: FakeAgent, title: str, second: int, mark: Callable[[FakeAgent], str]) -> FakeAgent:
    entitle(fake, title)
    fake.server.set_clock(second)
    mark(fake)
    return fake


def agents_marked_before(
    server: TmuxServer,
    first: FakeAgent,
    name: str,
    now: int,
    marks: Sequence[tuple[str, int, Callable[[FakeAgent], str]]],
) -> list[FakeAgent]:
    fakes = panes_beside(server, first, name, len(marks))
    return [marked_at(fake, title, now - ago, mark) for fake, (title, ago, mark) in zip(fakes, marks, strict=True)]


def mixed_session(server: TmuxServer, session: str, waiting: Sequence[str], working: Sequence[str]) -> FakeAgent:
    return working_then_waiting(server, agent.start_in_session(server, session), session, waiting, working)


def mixed_window(
    server: TmuxServer, session: str, window: str, waiting: Sequence[str], working: Sequence[str]
) -> FakeAgent:
    first = agent.start_in_window(server, window, session=session)
    return working_then_waiting(server, first, window, waiting, working)


def press_tree_key(server: TmuxServer, screen: Screen, key: str) -> tuple[str, str]:
    pane = screen.shown_pane
    screen.send(PREFIX, key)
    shown = screen.wait_for_text(LONE_SESSION_ROW)
    styled = screen.styled_capture()
    screen.send("q")
    server.wait_until(lambda: mode_of(server, pane) == NO_MODE)
    return shown, styled


def tree_row(capture: str, pattern: str) -> str:
    found = (re.search(pattern, line) for line in capture.splitlines())
    return next((match.group(0).rstrip() for match in found if match), "")


def session_row(capture: str, session: str) -> str:
    return tree_row(capture, rf"(?<= ){re.escape(session)}: .*")


def window_row(capture: str, window: str) -> str:
    return tree_row(capture, rf"(?<=\d: ){re.escape(window)}\b.*")


def styled_window_row(capture: str, window: str) -> str:
    return next((line for line in capture.splitlines() if window_row(STYLE.sub("", line), window)), "")


def style_at(line: str, text: str) -> str:
    before, found, _ = line.partition(text)
    if not found:
        return f"missing {text}"
    styles = STYLE.findall(before)
    return styles[-1] if styles else ""


def selected_entry(styled: str) -> str:
    rows = (STYLE.sub("", line) for line in styled.splitlines() if SELECTED_MARK in line and MENU_BORDER in line)
    return next((row.strip(f"{MENU_BORDER} ").partition(NOTE_GAP)[0] for row in rows), "")


def pick_first_entry(server: TmuxServer, screen: Screen) -> tuple[str, str]:
    before = screen.shown_pane
    screen.send(FIRST_ENTRY)
    screen.send("Enter")
    server.wait_until(lambda: screen.shown_pane != before)
    return screen.shown_pane, screen.wait_for_text_gone(CLOSE)


def pick_row(server: TmuxServer, screen: Screen, moves: Sequence[str]) -> str:
    before = screen.shown_pane
    screen.send(FIRST_ENTRY)
    for move in moves:
        screen.send(move)
    screen.send("Enter")
    server.wait_until(lambda: screen.shown_pane != before)
    return screen.shown_pane


def browse_sessions(server: TmuxServer, screen: Screen) -> Menu:
    shown = open_menu(server, screen)
    names, notes = entries_of(shown)
    selected = selected_entry(screen.styled_capture())
    picked, closed = pick_first_entry(server, screen)
    return Menu(shown, names, notes, selected, picked, closed)


def next_without_others(server: TmuxServer, screen: Screen, pane: str) -> Reaction:
    plugin.run(server, "next", screen.client, pane=pane)
    reaction = Reaction(screen.wait_for_text(NO_OTHERS, MESSAGE_TIMEOUT), screen.shown_pane)
    screen.wait_for_text_gone(NO_OTHERS, MESSAGE_TIMEOUT)
    return reaction


def press_next_key(server: TmuxServer, screen: Screen) -> str:
    before = screen.shown_pane
    screen.send("C-b", "a")
    server.wait_until(lambda: screen.shown_pane != before)
    return screen.shown_pane


def two_windows_of_one_session(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    first = agent.start_in_session(server, PAIR_SESSION)
    return first, agent.start_in_window(server, SECOND_WINDOW, session=PAIR_SESSION)


def the_newer_pane_in_the_older_session(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    server.tmux("new-session", "-d", "-s", OLDER_SESSION)
    first = agent.start_in_session(server, NEWER_SESSION)
    return first, agent.start_in_window(server, OLDER_SESSION, session=OLDER_SESSION)


def pane_number(pane: str) -> int:
    return int(pane.removeprefix("%"))


def highest_pane_number(server: TmuxServer) -> int:
    return max(pane_number(pane) for pane in server.tmux("list-panes", "-a", "-F", "#{pane_id}").split())


def panes_nine_and_ten(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    for _ in range(pane_number(NINE_AND_TEN[0]) - 1 - highest_pane_number(server)):
        server.tmux("new-window", "-d", "-t", f"{tmux.SESSION}:")
    return agent.start_in_session(server, NINE_SESSION), agent.start_in_session(server, TEN_SESSION)


def session_number(session: str) -> int:
    return int(session.removeprefix("$"))


def highest_session_number(server: TmuxServer) -> int:
    return max(session_number(session) for session in server.tmux("list-sessions", "-F", "#{session_id}").split())


def one_pane_in_sessions_eight_to_ten(server: TmuxServer) -> FakeAgent:
    for _ in range(session_number(SESSIONS_EIGHT_TO_TEN[0]) - 1 - highest_session_number(server)):
        server.tmux("new-session", "-d")
    first, *grouped = SHARING_SESSIONS
    fake = agent.start_in_session(server, first)
    for name in grouped:
        server.tmux("new-session", "-d", "-t", first, "-s", name)
    return fake


def wait_after_every_tie(server: TmuxServer, second: int) -> None:
    fake = agent.start_in_session(server, LATER_SESSION)
    server.set_clock(second)
    claude_code.start_session(fake)


def waiting_since(server: TmuxServer, session: str, second: int) -> FakeAgent:
    fake = agent.start_in_session(server, session)
    server.set_clock(second)
    claude_code.start_session(fake)
    return fake


def wait_from(second: int, first: FakeAgent, later: FakeAgent) -> frozenset[str]:
    entitle(first, FIRST_TITLE)
    entitle(later, SECOND_TITLE)
    first.server.set_clock(second)
    return frozenset((claude_code.start_session(later), claude_code.start_session(first)))


def tie(server: TmuxServer, screen: Screen, shell: str, second: int, agents: tuple[FakeAgent, FakeAgent]) -> Tie:
    first, later = agents
    waiting = wait_from(second, first, later)
    from_shell = next_from(server, screen, shell)
    from_first = next_from(server, screen, first.pane)
    screen.show(shell)
    return Tie(str(second), waiting, first.pane, later.pane, from_shell, from_first, browse_sessions(server, screen))


def shared_tie(server: TmuxServer, screen: Screen, shell: str, second: int, fake: FakeAgent) -> SharedTie:
    server.set_clock(second)
    claude_code.start_session(fake)
    screen.show(shell)
    sessions = tuple(server.display("#{session_id}", f"{name}:") for name in SHARING_SESSIONS)
    return SharedTie(sessions, browse_sessions(server, screen))


def mode_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{pane_mode}", pane)


def zoom_of(server: TmuxServer, pane: str) -> str:
    return server.display("#{window_zoomed_flag}", pane)


def capture_of(server: TmuxServer, pane: str) -> str:
    return server.tmux("capture-pane", "-p", "-t", pane)


def follow_the_next_key(server: TmuxServer, screen: Screen) -> str:
    before = screen.shown_pane
    screen.send(PREFIX, NEXT_KEY)
    server.wait_until(lambda: screen.shown_pane != before)
    return screen.shown_pane


def split_window(server: TmuxServer) -> str:
    pane = server.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", f"{tmux.SESSION}:")
    server.tmux("split-window", "-d", "-t", pane)
    return pane


def zoomed_split_window(server: TmuxServer) -> str:
    pane = split_window(server)
    server.tmux("resize-pane", "-Z", "-t", pane)
    return pane


def open_picker(server: TmuxServer, screen: Screen, pane: str, key: str) -> str:
    before = mode_of(server, pane)
    screen.show(pane)
    screen.send(PREFIX, key)
    server.wait_until(lambda: mode_of(server, pane) != before, PICKER_TIMEOUT)
    return mode_of(server, pane)


def open_pickers(server: TmuxServer, screen: Screen, pane: str, keys: tuple[str, ...]) -> str:
    for key in keys:
        open_picker(server, screen, pane, key)
    return pane


def leave_picker(server: TmuxServer, screen: Screen, pane: str, key: str) -> Departure:
    opened = open_picker(server, screen, pane, key)
    zoomed = zoom_of(server, pane)
    landed = follow_the_next_key(server, screen)
    server.wait_until(lambda: mode_of(server, pane) != opened, LEAVE_TIMEOUT)
    return Departure(landed, (opened, mode_of(server, pane)), (zoomed, zoom_of(server, pane)))


def keep_tree(server: TmuxServer, screen: Screen, pane: str) -> KeptTree:
    opened = open_picker(server, screen, pane, SESSION_TREE_KEY)
    screen.send(PREFIX, NEXT_KEY)
    shown = screen.wait_for_text(NO_OTHERS, MESSAGE_TIMEOUT)
    return KeptTree(shown, (opened, mode_of(server, pane)))


def next_for_a_gone_client(server: TmuxServer, screen: Screen, pane: str) -> tuple[str, str]:
    opened = open_picker(server, screen, pane, SESSION_TREE_KEY)
    plugin.run(server, "next", GONE_CLIENT, pane=pane)
    return opened, mode_of(server, pane)


def wait_in_turn(server: TmuxServer, fakes: tuple[FakeAgent, ...]) -> None:
    now = int(time.time())
    for minutes_ago, fake in zip(range(len(fakes), 0, -1), fakes):
        server.set_clock(now - minutes_ago * A_MINUTE)
        claude_code.start_session(fake)


def two_agents_zoomed_on_the_newer(server: TmuxServer) -> tuple[FakeAgent, FakeAgent]:
    older = agent.start_in_session(server, PAIR_SESSION)
    newer = agent.start_in_split(server, older.pane, NEWER_AGENT)
    server.tmux("resize-pane", "-Z", "-t", newer.pane)
    return older, newer


def an_agent_zoomed_beside_a_shell(server: TmuxServer) -> FakeAgent:
    server.tmux("new-session", "-d", "-s", SOLO_SESSION)
    fake = agent.start_in_split(server, f"{SOLO_SESSION}:", SOLO_SESSION)
    server.tmux("resize-pane", "-Z", "-t", fake.pane)
    return fake


def hop(server: TmuxServer, screen: Screen, expected: str) -> Hop:
    zoomed = zoom_of(server, expected)
    landed = follow_the_next_key(server, screen)
    return Hop(landed, (zoomed, screen.client_format("#{window_zoomed_flag}")))


def pick_from_the_menu_key(server: TmuxServer, screen: Screen, shell: str, hidden: str) -> ZoomedPick:
    zoomed = zoom_of(server, hidden)
    screen.send(PREFIX, MENU_KEY)
    screen.wait_for_text(CLOSE)
    opened = mode_of(server, shell)
    screen.send(FIRST_ENTRY)
    screen.send("Enter")
    server.wait_until(lambda: screen.shown_pane != shell)
    landed = screen.shown_pane
    after = screen.client_format("#{window_zoomed_flag}")
    server.wait_until(lambda: mode_of(server, shell) != opened, LEAVE_TIMEOUT)
    return ZoomedPick(hidden, landed, (zoomed, after), (opened, mode_of(server, shell)))


@pytest.mark.server_settings(f"set -g menu-selected-style {SELECTED_STYLE}")
class TestNavigationAcrossSessions:
    @pytest.fixture(scope="class")
    @classmethod
    def navigation(cls, server: TmuxServer, screen: Screen) -> Navigation:
        shell = screen.shown_pane
        fakes = {name: agent.start_in_session(server, name) for name in AGENT_SESSIONS}
        start_working_session(server)
        server.tmux("new-session", "-d", "-s", IDLE_SESSION)
        start_sessions_in_order(fakes)
        hops = tour(server, screen, shell, fakes)
        screen.show(shell)
        return Navigation(hops, browse_sessions(server, screen))

    def test_should_go_to_the_longest_waiting_agent_when_next_runs_from_a_pane_without_an_agent(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_shell).is_equal_to(navigation.hops.oldest)

    def test_should_go_to_the_next_longest_waiting_agent_when_next_runs_from_the_longest_waiting_one(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_oldest).is_equal_to(navigation.hops.middle)

    def test_should_go_to_the_newest_waiting_agent_when_next_runs_from_the_middle_one(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_middle).is_equal_to(navigation.hops.newest)

    def test_should_wrap_around_to_the_longest_waiting_agent_when_next_runs_from_the_newest_one(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.hops.from_newest).is_equal_to(navigation.hops.oldest)

    def test_should_title_the_menu_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.screen).contains(MENU_TITLE)

    def test_should_list_the_longest_waiting_session_first_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[0]).is_equal_to(WAITING_ORDER[0])

    def test_should_list_waiting_sessions_by_waiting_time_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[:3]).is_equal_to(WAITING_ORDER)

    def test_should_show_the_agent_title_and_waiting_age_when_a_listed_session_has_a_waiting_agent(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.notes[WAITING_ORDER[0]]).is_equal_to(f"({TITLES[WAITING_ORDER[0]]} waiting 0m)")

    def test_should_list_the_working_session_after_the_waiting_ones_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[3]).is_equal_to(WORKING_SESSION)

    def test_should_show_the_agent_title_and_working_age_when_a_listed_session_has_a_working_agent(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.notes[WORKING_SESSION]).is_equal_to(f"({TITLES[WORKING_SESSION]} working 0m)")

    def test_should_list_sessions_without_agents_last_in_index_order_when_the_sessions_menu_opens(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.names[4:6]).is_equal_to((tmux.SESSION, IDLE_SESSION))

    def test_should_mark_the_attached_session_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.notes[tmux.SESSION]).is_equal_to("(attached)")

    def test_should_show_no_note_when_a_listed_session_has_neither_agents_nor_clients(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.notes[IDLE_SESSION]).is_empty()

    def test_should_end_with_a_close_entry_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.names[-1]).is_equal_to(CLOSE)

    def test_should_offer_q_to_close_when_the_sessions_menu_opens(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.notes[CLOSE]).is_equal_to("(q)")

    def test_should_select_the_clients_own_session_when_the_sessions_menu_opens_while_agents_wait(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.selected).is_equal_to(tmux.SESSION)

    def test_should_switch_the_client_to_the_longest_waiting_agent_when_the_first_entry_is_picked(
        self, navigation: Navigation
    ) -> None:
        assert_that(navigation.menu.picked).is_equal_to(navigation.hops.oldest)

    def test_should_close_the_menu_when_an_entry_is_picked(self, navigation: Navigation) -> None:
        assert_that(navigation.menu.closed).does_not_contain(CLOSE)


class TestNavigationWithAgentsWaitingFromTheSameSecond:
    @pytest.fixture(scope="class")
    @classmethod
    def ties(cls, server: TmuxServer, screen: Screen) -> Ties:
        shell = screen.shown_pane
        now = int(time.time())
        wait_after_every_tie(server, now)
        windows = tie(server, screen, shell, now - A_MINUTE, two_windows_of_one_session(server))
        sessions = tie(server, screen, shell, now - 2 * A_MINUTE, the_newer_pane_in_the_older_session(server))
        nine_and_ten = tie(server, screen, shell, now - 3 * A_MINUTE, panes_nine_and_ten(server))
        shared = shared_tie(server, screen, shell, now - 4 * A_MINUTE, one_pane_in_sessions_eight_to_ten(server))
        return Ties(windows, sessions, nine_and_ten, shared)

    def test_should_mark_both_windows_waiting_from_one_second_when_the_clock_stands_still(self, ties: Ties) -> None:
        assert_that(ties.windows.waiting).is_equal_to({ties.windows.second})

    def test_should_go_to_the_window_created_first_when_next_runs_and_two_windows_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.from_shell).is_equal_to(ties.windows.first)

    def test_should_go_on_to_the_window_created_second_when_next_runs_from_the_first_of_two_waiting_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.from_first).is_equal_to(ties.windows.later)

    def test_should_switch_to_the_window_created_first_when_the_first_entry_is_picked_and_two_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.menu.picked).is_equal_to(ties.windows.first)

    def test_should_name_the_agent_of_the_window_created_first_when_two_windows_of_a_session_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.windows.menu.notes[PAIR_SESSION]).is_equal_to(f"({FIRST_TITLE} waiting 0m)")

    def test_should_list_the_agent_of_the_window_created_second_beneath_the_session_when_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        beneath = block_of(rows_of(ties.windows.menu.screen), PAIR_SESSION)[1:]
        assert_that(beneath).is_equal_to(((LAST_BRANCH, f"({SECOND_TITLE} waiting 0m)"),))

    def test_should_mark_both_sessions_waiting_from_one_second_when_the_clock_stands_still(self, ties: Ties) -> None:
        assert_that(ties.sessions.waiting).is_equal_to({ties.sessions.second})

    def test_should_go_to_the_pane_created_first_when_next_runs_and_two_sessions_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.from_shell).is_equal_to(ties.sessions.first)

    def test_should_go_on_to_the_pane_created_second_when_next_runs_from_the_first_of_two_sessions_waiting_together(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.from_first).is_equal_to(ties.sessions.later)

    def test_should_list_the_newer_session_first_when_it_holds_the_pane_created_first_and_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.menu.names[0]).is_equal_to(NEWER_SESSION)

    def test_should_switch_to_the_pane_created_first_when_the_first_entry_is_picked_and_two_sessions_wait_together(
        self, ties: Ties
    ) -> None:
        assert_that(ties.sessions.menu.picked).is_equal_to(ties.sessions.first)

    def test_should_number_the_tied_panes_nine_and_ten_when_nine_panes_were_opened_before_them(
        self, ties: Ties
    ) -> None:
        assert_that((ties.nine_and_ten.first, ties.nine_and_ten.later)).is_equal_to(NINE_AND_TEN)

    def test_should_mark_panes_nine_and_ten_waiting_from_one_second_when_the_clock_stands_still(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.waiting).is_equal_to({ties.nine_and_ten.second})

    def test_should_go_to_pane_nine_before_pane_ten_when_next_runs_and_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.from_shell).is_equal_to(ties.nine_and_ten.first)

    def test_should_go_on_to_pane_ten_when_next_runs_from_pane_nine_and_both_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.from_first).is_equal_to(ties.nine_and_ten.later)

    def test_should_switch_to_pane_nine_when_the_first_entry_is_picked_and_panes_nine_and_ten_wait_from_one_second(
        self, ties: Ties
    ) -> None:
        assert_that(ties.nine_and_ten.menu.picked).is_equal_to(ties.nine_and_ten.first)

    def test_should_number_the_sessions_sharing_the_pane_eight_to_ten_when_eight_sessions_were_opened_before_them(
        self, ties: Ties
    ) -> None:
        assert_that(ties.shared.sessions).is_equal_to(SESSIONS_EIGHT_TO_TEN)

    def test_should_list_the_sessions_sharing_a_waiting_pane_in_the_order_they_were_created_when_numbered_eight_to_ten(
        self, ties: Ties
    ) -> None:
        assert_that(ties.shared.menu.names[: len(SHARING_SESSIONS)]).is_equal_to(SHARING_SESSIONS)


class TestMarkAheadOfTheClock:
    @pytest.fixture(scope="class")
    @classmethod
    def ages(cls, server: TmuxServer, screen: Screen) -> Ages:
        now = int(time.time())
        ahead = waiting_since(server, AHEAD_SESSION, now + AHEAD_BY)
        behind = waiting_since(server, BEHIND_SESSION, now - BEHIND_BY)
        server.set_clock(None)
        _, notes = entries_of(open_menu(server, screen))
        close_menu(screen)
        return Ages(ahead.expanded(MINUTES), ahead.expanded(TREE_STATE), behind.expanded(TREE_STATE), notes)

    def test_should_count_0_minutes_when_the_mark_is_ahead_of_the_clock(self, ages: Ages) -> None:
        assert_that(ages.minutes_ahead).is_equal_to("0")

    def test_should_show_an_age_of_0m_in_the_tree_when_the_mark_is_ahead_of_the_clock(self, ages: Ages) -> None:
        assert_that(ages.state_ahead).is_equal_to(" (waiting 0m)")

    def test_should_show_an_age_of_0m_in_the_sessions_menu_when_the_mark_is_ahead_of_the_clock(
        self, ages: Ages
    ) -> None:
        assert_that(ages.notes.get(AHEAD_SESSION, "")).is_equal_to("(waiting 0m)")

    def test_should_show_hours_and_minutes_in_the_tree_when_the_mark_is_over_an_hour_old(self, ages: Ages) -> None:
        assert_that(ages.state_behind).is_equal_to(" (waiting 1h05m)")

    def test_should_show_hours_and_minutes_in_the_sessions_menu_when_the_mark_is_over_an_hour_old(
        self, ages: Ages
    ) -> None:
        assert_that(ages.notes.get(BEHIND_SESSION, "")).is_equal_to("(waiting 1h05m)")


class TestNavigationWithOneWaitingAgent:
    @pytest.fixture(scope="class")
    @classmethod
    def lone_agent(cls, server: TmuxServer, screen: Screen) -> LoneAgent:
        server.tmux("set-option", "-g", "display-time", DISPLAY_TIME)
        shell = screen.shown_pane
        without_agents = next_without_others(server, screen, shell)
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        from_shell = press_next_key(server, screen)
        return LoneAgent(shell, fake.pane, without_agents, from_shell, next_without_others(server, screen, fake.pane))

    def test_should_say_no_other_agents_waiting_when_next_runs_with_no_waiting_agent(
        self, lone_agent: LoneAgent
    ) -> None:
        assert_that(lone_agent.without_agents.screen).contains(NO_OTHERS)

    def test_should_stay_on_the_pane_when_next_runs_with_no_waiting_agent(self, lone_agent: LoneAgent) -> None:
        assert_that(lone_agent.without_agents.shown).is_equal_to(lone_agent.shell)

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_a_pane_without_an_agent(
        self, lone_agent: LoneAgent
    ) -> None:
        assert_that(lone_agent.from_shell).is_equal_to(lone_agent.agent)

    def test_should_say_no_other_agents_waiting_when_next_runs_from_the_only_waiting_pane(
        self, lone_agent: LoneAgent
    ) -> None:
        assert_that(lone_agent.from_agent.screen).contains(NO_OTHERS)

    def test_should_stay_on_the_pane_when_next_runs_from_the_only_waiting_pane(self, lone_agent: LoneAgent) -> None:
        assert_that(lone_agent.from_agent.shown).is_equal_to(lone_agent.agent)


@dataclass(frozen=True)
class PressedTwice:
    second_longest: str
    landed: str


def press_the_next_key_twice(server: TmuxServer, screen: Screen, expected: str) -> str:
    screen.send(PREFIX, NEXT_KEY, PREFIX, NEXT_KEY)
    server.wait_until(lambda: screen.shown_pane == expected, PRESSES_TIMEOUT)
    return screen.shown_pane


class TestNextKeyPressedTwiceInARow:
    @pytest.fixture(scope="class")
    @classmethod
    def pressed(cls, server: TmuxServer, screen: Screen) -> PressedTwice:
        fakes = tuple(agent.start_in_session(server, name) for name in AGENT_SESSIONS)
        wait_in_turn(server, fakes)
        second_longest = fakes[1].pane
        return PressedTwice(second_longest, press_the_next_key_twice(server, screen, second_longest))

    def test_should_reach_the_second_longest_waiting_agent_when_the_next_key_is_pressed_twice_in_a_row(
        self, pressed: PressedTwice
    ) -> None:
        assert_that(pressed.landed).is_equal_to(pressed.second_longest)


class TestNextKeyFromAnOpenPicker:
    @pytest.fixture(scope="class")
    @classmethod
    def departures(cls, server: TmuxServer, screen: Screen) -> Departures:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        server.tmux("set-buffer", COPIED_TEXT)
        return Departures(
            fake.pane,
            leave_picker(server, screen, split_window(server), SESSION_TREE_KEY),
            leave_picker(server, screen, split_window(server), WINDOW_TREE_KEY),
            leave_picker(server, screen, split_window(server), CLIENT_LIST_KEY),
            leave_picker(server, screen, split_window(server), BUFFER_LIST_KEY),
            leave_picker(server, screen, split_window(server), OPTIONS_KEY),
            leave_picker(server, screen, split_window(server), COPY_MODE_KEY),
            leave_picker(server, screen, split_window(server), VIEW_KEY),
            leave_picker(server, screen, zoomed_split_window(server), SESSION_TREE_KEY),
            leave_picker(
                server,
                screen,
                open_pickers(server, screen, split_window(server), PICKERS_UNDER_THE_TREE),
                SESSION_TREE_KEY,
            ),
        )

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_an_open_session_tree(
        self, departures: Departures
    ) -> None:
        assert_that(departures.session_tree.landed).is_equal_to(departures.agent)

    def test_should_close_the_session_tree_when_the_next_key_leaves_it(self, departures: Departures) -> None:
        assert_that(departures.session_tree.modes).is_equal_to((TREE_MODE, NO_MODE))

    def test_should_remove_the_zoom_the_session_tree_added_when_the_next_key_leaves_it_in_a_split_window(
        self, departures: Departures
    ) -> None:
        assert_that(departures.session_tree.zooms).is_equal_to((ZOOMED, UNZOOMED))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_an_open_window_tree(
        self, departures: Departures
    ) -> None:
        assert_that(departures.window_tree.landed).is_equal_to(departures.agent)

    def test_should_close_the_window_tree_when_the_next_key_leaves_it(self, departures: Departures) -> None:
        assert_that(departures.window_tree.modes).is_equal_to((TREE_MODE, NO_MODE))

    def test_should_remove_the_zoom_the_window_tree_added_when_the_next_key_leaves_it_in_a_split_window(
        self, departures: Departures
    ) -> None:
        assert_that(departures.window_tree.zooms).is_equal_to((ZOOMED, UNZOOMED))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_an_open_client_list(
        self, departures: Departures
    ) -> None:
        assert_that(departures.client_list.landed).is_equal_to(departures.agent)

    def test_should_close_the_client_list_when_the_next_key_leaves_it(self, departures: Departures) -> None:
        assert_that(departures.client_list.modes).is_equal_to((CLIENT_MODE, NO_MODE))

    def test_should_remove_the_zoom_the_client_list_added_when_the_next_key_leaves_it_in_a_split_window(
        self, departures: Departures
    ) -> None:
        assert_that(departures.client_list.zooms).is_equal_to((ZOOMED, UNZOOMED))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_an_open_buffer_list(
        self, departures: Departures
    ) -> None:
        assert_that(departures.buffer_list.landed).is_equal_to(departures.agent)

    def test_should_close_the_buffer_list_when_the_next_key_leaves_it(self, departures: Departures) -> None:
        assert_that(departures.buffer_list.modes).is_equal_to((BUFFER_MODE, NO_MODE))

    def test_should_remove_the_zoom_the_buffer_list_added_when_the_next_key_leaves_it_in_a_split_window(
        self, departures: Departures
    ) -> None:
        assert_that(departures.buffer_list.zooms).is_equal_to((ZOOMED, UNZOOMED))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_open_customize_mode(
        self, departures: Departures
    ) -> None:
        assert_that(departures.options.landed).is_equal_to(departures.agent)

    def test_should_close_customize_mode_when_the_next_key_leaves_it(self, departures: Departures) -> None:
        assert_that(departures.options.modes).is_equal_to((OPTIONS_MODE, NO_MODE))

    def test_should_remove_the_zoom_customize_mode_added_when_the_next_key_leaves_it_in_a_split_window(
        self, departures: Departures
    ) -> None:
        assert_that(departures.options.zooms).is_equal_to((ZOOMED, UNZOOMED))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_copy_mode(
        self, departures: Departures
    ) -> None:
        assert_that(departures.copy_mode.landed).is_equal_to(departures.agent)

    def test_should_leave_copy_mode_open_when_the_next_key_leaves_a_pane_in_copy_mode(
        self, departures: Departures
    ) -> None:
        assert_that(departures.copy_mode.modes).is_equal_to((COPY_MODE, COPY_MODE))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_view_mode(
        self, departures: Departures
    ) -> None:
        assert_that(departures.view_mode.landed).is_equal_to(departures.agent)

    def test_should_leave_view_mode_open_when_the_next_key_leaves_a_pane_in_view_mode(
        self, departures: Departures
    ) -> None:
        assert_that(departures.view_mode.modes).is_equal_to((VIEW_MODE, VIEW_MODE))

    def test_should_close_the_session_tree_when_the_next_key_leaves_it_in_a_window_zoomed_before_it_opened(
        self, departures: Departures
    ) -> None:
        assert_that(departures.tree_over_a_zoom.modes).is_equal_to((TREE_MODE, NO_MODE))

    def test_should_keep_the_zoom_set_before_the_tree_opened_when_the_next_key_leaves_the_tree(
        self, departures: Departures
    ) -> None:
        assert_that(departures.tree_over_a_zoom.zooms).is_equal_to((ZOOMED, ZOOMED))

    def test_should_go_to_the_waiting_agent_when_the_next_key_is_pressed_in_a_tree_opened_over_other_pickers(
        self, departures: Departures
    ) -> None:
        assert_that(departures.tree_over_pickers.landed).is_equal_to(departures.agent)

    def test_should_close_every_picker_stacked_in_the_pane_when_the_next_key_leaves_them(
        self, departures: Departures
    ) -> None:
        assert_that(departures.tree_over_pickers.modes).is_equal_to((TREE_MODE, NO_MODE))

    def test_should_remove_the_zoom_the_first_picker_added_when_the_next_key_leaves_a_stack_of_pickers(
        self, departures: Departures
    ) -> None:
        assert_that(departures.tree_over_pickers.zooms).is_equal_to((ZOOMED, UNZOOMED))


class TestNextKeyInAnOpenTreeWithNoOtherAgent:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer, screen: Screen) -> KeptTree:
        server.tmux("set-option", "-g", "display-time", DISPLAY_TIME)
        return keep_tree(server, screen, split_window(server))

    def test_should_say_no_other_agents_waiting_when_the_next_key_is_pressed_in_an_open_tree_with_none_waiting(
        self, kept: KeptTree
    ) -> None:
        assert_that(kept.screen).contains(NO_OTHERS)

    def test_should_keep_the_tree_open_when_the_next_key_is_pressed_in_it_with_no_agent_waiting(
        self, kept: KeptTree
    ) -> None:
        assert_that(kept.modes).is_equal_to((TREE_MODE, TREE_MODE))


class TestNextFromAnOpenTreeForAClientThatHasGone:
    @pytest.fixture(scope="class")
    @classmethod
    def modes(cls, server: TmuxServer, screen: Screen) -> tuple[str, str]:
        fake = agent.start_in_window(server, WINDOW)
        claude_code.start_session(fake)
        return next_for_a_gone_client(server, screen, split_window(server))

    def test_should_keep_the_tree_open_when_next_cannot_switch_the_client_that_has_gone(
        self, modes: tuple[str, str]
    ) -> None:
        assert_that(modes).is_equal_to((TREE_MODE, TREE_MODE))


class TestNextKeyIntoZoomedWindows:
    @pytest.fixture(scope="class")
    @classmethod
    def hops(cls, server: TmuxServer, screen: Screen) -> ZoomedHops:
        shell = screen.shown_pane
        hidden, neighbour = two_agents_zoomed_on_the_newer(server)
        zoomed = an_agent_zoomed_beside_a_shell(server)
        wait_in_turn(server, (hidden, neighbour, zoomed))
        before = capture_of(server, shell)
        into_the_zoom = hop(server, screen, hidden.pane)
        server.wait_until(lambda: capture_of(server, shell) != before, LEAVE_TIMEOUT)
        left_behind = (before, capture_of(server, shell))
        on_to_the_neighbour = hop(server, screen, neighbour.pane)
        onto_the_zoomed_agent = hop(server, screen, zoomed.pane)
        return ZoomedHops(
            hidden.pane,
            neighbour.pane,
            zoomed.pane,
            into_the_zoom,
            on_to_the_neighbour,
            onto_the_zoomed_agent,
            left_behind,
        )

    def test_should_go_to_the_agent_hidden_by_the_zoom_when_the_next_key_leads_into_a_window_zoomed_on_another_pane(
        self, hops: ZoomedHops
    ) -> None:
        assert_that(hops.into_the_zoom.landed).is_equal_to(hops.hidden)

    def test_should_keep_the_window_zoomed_when_the_next_key_leads_to_an_agent_hidden_by_the_zoom(
        self, hops: ZoomedHops
    ) -> None:
        assert_that(hops.into_the_zoom.zooms).is_equal_to((ZOOMED, ZOOMED))

    def test_should_go_on_to_the_other_agent_of_the_window_when_the_next_key_is_pressed_on_the_zoomed_agent(
        self, hops: ZoomedHops
    ) -> None:
        assert_that(hops.on_to_the_neighbour.landed).is_equal_to(hops.neighbour)

    def test_should_keep_the_window_zoomed_when_the_next_key_goes_on_to_the_other_agent_of_that_window(
        self, hops: ZoomedHops
    ) -> None:
        assert_that(hops.on_to_the_neighbour.zooms).is_equal_to((ZOOMED, ZOOMED))

    def test_should_go_to_the_zoomed_agent_when_the_next_key_leads_to_the_pane_its_window_is_zoomed_on(
        self, hops: ZoomedHops
    ) -> None:
        assert_that(hops.onto_the_zoomed_agent.landed).is_equal_to(hops.zoomed)

    def test_should_keep_the_zoom_when_the_next_key_leads_to_the_pane_its_window_is_zoomed_on(
        self, hops: ZoomedHops
    ) -> None:
        assert_that(hops.onto_the_zoomed_agent.zooms).is_equal_to((ZOOMED, ZOOMED))

    def test_should_type_nothing_into_the_pane_it_leaves_when_that_pane_shows_no_picker(self, hops: ZoomedHops) -> None:
        assert_that(hops.left_behind[1]).is_equal_to(hops.left_behind[0])


class TestSessionsMenuIntoAZoomedWindow:
    @pytest.fixture(scope="class")
    @classmethod
    def pick(cls, server: TmuxServer, screen: Screen) -> ZoomedPick:
        shell = screen.shown_pane
        hidden, neighbour = two_agents_zoomed_on_the_newer(server)
        wait_in_turn(server, (hidden, neighbour))
        return pick_from_the_menu_key(server, screen, shell, hidden.pane)

    def test_should_go_to_the_agent_hidden_by_the_zoom_when_its_session_is_picked_from_the_menu(
        self, pick: ZoomedPick
    ) -> None:
        assert_that(pick.landed).is_equal_to(pick.hidden)

    def test_should_keep_the_window_zoomed_when_a_menu_pick_leads_to_an_agent_hidden_by_the_zoom(
        self, pick: ZoomedPick
    ) -> None:
        assert_that(pick.zooms).is_equal_to((ZOOMED, ZOOMED))

    def test_should_close_the_session_tree_under_the_menu_when_an_entry_is_picked(self, pick: ZoomedPick) -> None:
        assert_that(pick.tree).is_equal_to((TREE_MODE, NO_MODE))


@dataclass(frozen=True)
class TypedTogether:
    session: str
    table: str


def key_table_of(screen: Screen) -> str:
    return screen.client_format("#{client_key_table}")


class TestNumberTypedTogetherWithTheSessionsMenuKey:
    @pytest.fixture(scope="class")
    @classmethod
    def typed(cls, server: TmuxServer, screen: Screen) -> TypedTogether:
        server.tmux("new-session", "-d", "-s", SPARE_SESSION)
        screen.send(PREFIX, MENU_KEY, "1")
        screen.wait_for_text(CLOSE)
        server.wait_until(lambda: key_table_of(screen) == ROOT_TABLE)
        return TypedTogether(screen.client_format("#{session_name}"), key_table_of(screen))

    def test_should_stay_in_the_session_when_a_number_is_typed_together_with_the_sessions_menu_key(
        self, typed: TypedTogether
    ) -> None:
        assert_that(typed.session).is_equal_to(tmux.SESSION)

    def test_should_go_back_to_the_root_table_when_a_key_typed_together_with_the_sessions_menu_key_has_reached_it(
        self, typed: TypedTogether
    ) -> None:
        assert_that(typed.table).is_equal_to(ROOT_TABLE)


@pytest.mark.server_settings(f"set -g menu-selected-style {SELECTED_STYLE}")
class TestMenuKeyTypedTogetherWithTheSessionsMenuKey:
    @pytest.fixture(scope="class")
    @classmethod
    def selected(cls, server: TmuxServer, screen: Screen) -> str:
        shell = screen.shown_pane
        waiting = AGENT_SESSIONS[0]
        waiting_in_session(server, waiting, TITLES[waiting])
        screen.show(shell)
        screen.send(PREFIX, MENU_KEY, FIRST_ENTRY)
        screen.wait_for_text(CLOSE)
        server.wait_until(lambda: selected_entry(screen.styled_capture()) == waiting)
        return selected_entry(screen.styled_capture())

    def test_should_pass_the_key_on_to_the_sessions_menu_when_it_is_typed_together_with_the_menu_key(
        self, selected: str
    ) -> None:
        assert_that(selected).is_equal_to(AGENT_SESSIONS[0])


@dataclass(frozen=True)
class ClickedRow:
    screen: str
    session: str
    mode: str


def click_the_row_of(server: TmuxServer, screen: Screen, session: str) -> ClickedRow:
    shell = screen.shown_pane
    screen.send(PREFIX, MENU_KEY)
    screen.wait_for_text(CLOSE)
    server.wait_until(lambda: key_table_of(screen) == ROOT_TABLE)
    screen.click(f"{MENU_BORDER} {session}")
    closed = screen.wait_for_text_gone(CLOSE)
    server.wait_until(lambda: screen.client_format("#{session_name}") != tmux.SESSION, LEAVE_TIMEOUT)
    return ClickedRow(closed, screen.client_format("#{session_name}"), mode_of(server, shell))


@pytest.mark.server_settings(MOUSE_ON)
class TestClickOnARowOfTheSessionsMenu:
    @pytest.fixture(scope="class")
    @classmethod
    def clicked(cls, server: TmuxServer, screen: Screen) -> ClickedRow:
        shell = screen.shown_pane
        waiting = AGENT_SESSIONS[0]
        waiting_in_session(server, waiting, TITLES[waiting])
        screen.show(shell)
        return click_the_row_of(server, screen, waiting)

    def test_should_close_the_sessions_menu_when_a_row_of_it_is_clicked(self, clicked: ClickedRow) -> None:
        assert_that(clicked.screen).does_not_contain(CLOSE)

    def test_should_stay_in_the_session_when_a_row_of_the_sessions_menu_is_clicked(self, clicked: ClickedRow) -> None:
        assert_that(clicked.session).is_equal_to(tmux.SESSION)

    def test_should_leave_the_session_tree_open_when_a_row_of_the_sessions_menu_is_clicked(
        self, clicked: ClickedRow
    ) -> None:
        assert_that(clicked.mode).is_equal_to(TREE_MODE)


class TestSessionsMenuWithASessionNameEndingInASemicolon:
    @pytest.fixture(scope="class")
    @classmethod
    def listing(cls, server: TmuxServer, screen: Screen) -> Listing:
        shell = screen.shown_pane
        server.tmux("new-session", "-d", "-s", tmux.argument(SEMICOLON_SESSION))
        screen.show(shell)
        shown = open_menu(server, screen)
        names, _ = entries_of(shown)
        return Listing(shown, names)

    def test_should_open_the_sessions_menu_when_a_session_name_ends_in_a_semicolon(self, listing: Listing) -> None:
        assert_that(listing.screen).contains(MENU_TITLE)

    def test_should_list_the_session_with_its_trailing_semicolon_when_its_name_ends_in_a_semicolon(
        self, listing: Listing
    ) -> None:
        assert_that(listing.names).contains(SEMICOLON_SESSION)


class TestSessionsMenuOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        waiting_in_session(server, PORTAL_SESSION, PORTAL_TITLE)
        waiting_in_session(server, API_SESSION, API_TITLE)
        waiting_in_session(server, DOCS_SESSION, DOCS_TITLE)
        working_in_session(server, WEB_SESSION, WEB_TITLE)
        server.tmux("new-session", "-d", "-s", WIDE_SESSION)
        return narrow_menu(server, screen, shell, NARROW_WIDTH)

    def test_should_end_no_row_in_the_more_marker_when_the_client_is_narrow(self, menu: NarrowMenu) -> None:
        assert_that([row for row in menu.rows if row.endswith(MORE)]).is_empty()

    def test_should_keep_the_whole_session_name_when_a_long_title_does_not_fit(self, menu: NarrowMenu) -> None:
        assert_that(menu.names).contains(PORTAL_SESSION)

    def test_should_keep_the_waiting_state_when_the_title_gives_way(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(PORTAL_SESSION, "")).matches(r"^\(waiting \d+m\)$")

    def test_should_shorten_a_long_title_with_an_ellipsis_when_the_client_is_narrow(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(API_SESSION, "")).matches(rf"^\(Refactor[^)]*{ELLIPSIS} waiting \d+m\)$")

    def test_should_keep_a_short_title_whole_when_the_client_is_narrow(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(WEB_SESSION, "")).matches(rf"^\({WEB_TITLE} working \d+m\)$")

    def test_should_shorten_a_title_between_characters_when_it_holds_multibyte_characters(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(DOCS_SESSION, "")).matches(rf"^\(Rédiger{ELLIPSIS} waiting \d+m\)$")

    def test_should_cut_the_end_of_a_session_name_when_the_name_alone_is_wider_than_the_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(row_starting(menu.rows, WIDE_SESSION[:WIDE_PREFIX_LENGTH])).ends_with(ELLIPSIS)


class TestSessionsMenuOnAVeryNarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        waiting_in_session(server, PORTAL_SESSION, PORTAL_TITLE)
        waiting_in_session(server, STAGING_SESSION, PORTAL_TITLE)
        return narrow_menu(server, screen, shell, VERY_NARROW_WIDTH)

    def test_should_keep_the_whole_session_name_when_only_the_markup_makes_the_row_too_long(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.names).contains(PORTAL_SESSION)

    def test_should_keep_the_state_when_only_the_markup_makes_the_row_too_long(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(PORTAL_SESSION, "")).matches(r"^\(waiting \d+m\)")

    def test_should_keep_the_whole_session_name_when_the_state_would_be_cut(self, menu: NarrowMenu) -> None:
        assert_that(menu.names).contains(STAGING_SESSION)

    def test_should_drop_the_state_when_it_would_be_cut(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(STAGING_SESSION)).is_equal_to("")


class TestSessionsMenuOnTheNarrowestClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        fake = agent.start_in_window(server, WINDOW)
        entitle(fake, PORTAL_TITLE)
        claude_code.start_session(fake)
        return narrow_menu(server, screen, shell, NARROWEST_WIDTH)

    def test_should_keep_the_attached_mark_when_the_state_gives_way(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(tmux.SESSION, "")).starts_with(ATTACHED)


class TestSessionsMenuOnATinyClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        server.tmux("new-session", "-d", "-s", EMOJI_SESSION)
        return narrow_menu(server, screen, shell, TINY_WIDTH)

    def test_should_open_the_sessions_menu_when_a_name_cannot_be_shortened_to_fit(self, menu: NarrowMenu) -> None:
        assert_that(menu.names).contains(CLOSE)


class TestSessionsMenuWithWideCharacterNames:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        waiting_in_session(server, ACCENTED_SESSION, ACCENTED_TITLE)
        server.tmux("new-session", "-d", "-s", WIDE_CHARACTER_SESSION)
        server.tmux("new-session", "-d", "-s", WIDER_CHARACTER_SESSION)
        server.tmux("new-session", "-d", "-s", STYLED_SESSION)
        return narrow_menu(server, screen, shell, NARROW_WIDTH)

    def test_should_keep_the_whole_name_when_a_name_of_wide_characters_fits_the_client(self, menu: NarrowMenu) -> None:
        assert_that(row_starting(menu.rows, WIDE_CHARACTER_SESSION[0])).starts_with(WIDE_CHARACTER_SESSION)

    def test_should_show_the_waiting_state_when_a_name_of_accented_letters_fits_the_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(ACCENTED_SESSION, "")).matches(r"^\(waiting \d+m\)")

    def test_should_cut_the_end_of_a_name_of_wide_characters_when_it_is_wider_than_the_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(row_starting(menu.rows, WIDER_CHARACTER_SESSION[0])).ends_with(ELLIPSIS)

    def test_should_cut_the_end_of_a_name_holding_style_markup_when_it_is_wider_than_the_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(row_starting(menu.rows, STYLE_MARKUP)).ends_with(ELLIPSIS)


@dataclass(frozen=True)
class LightRows:
    menu: str
    tree: str


def styled_menu_row(server: TmuxServer, screen: Screen, text: str) -> str:
    open_menu(server, screen)
    row = styled_line(screen.styled_capture(), MENU_BORDER, text)
    screen.send("Escape")
    screen.wait_for_text_gone(CLOSE)
    return row


def styled_tree_row(server: TmuxServer, screen: Screen, key: str, *texts: str) -> str:
    pane = screen.shown_pane
    screen.send(PREFIX, key)
    screen.wait_for_text(texts[-1])
    row = styled_line(screen.styled_capture(), *texts)
    screen.send("q")
    server.wait_until(lambda: mode_of(server, pane) == NO_MODE)
    return row


@pytest.mark.server_settings(LIGHT_BACKGROUND)
class TestWaitingSessionOnALightBackground:
    @pytest.fixture(scope="class")
    @classmethod
    def rows(cls, server: TmuxServer, screen: Screen) -> LightRows:
        shell = screen.shown_pane
        waiting_in_session(server, SOLO_SESSION, SOLO_TITLE)
        screen.show(shell)
        menu = styled_menu_row(server, screen, SOLO_WAITING)
        return LightRows(menu, styled_tree_row(server, screen, SESSION_TREE_KEY, SOLO_SESSION_NAME, SOLO_WAITING))

    def test_should_write_the_waiting_note_in_black_in_the_sessions_menu_when_the_terminal_background_is_light(
        self, rows: LightRows
    ) -> None:
        assert_that(foreground_before(rows.menu, SOLO_WAITING)).is_equal_to(BLACK_TEXT)

    def test_should_write_the_waiting_session_row_in_black_in_the_session_tree_when_the_terminal_background_is_light(
        self, rows: LightRows
    ) -> None:
        assert_that(foreground_before(rows.tree, ONE_WINDOW)).is_equal_to(BLACK_TEXT)


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsWithWaitingAndWorkingAgents:
    @pytest.fixture(scope="class")
    @classmethod
    def mixed(cls, server: TmuxServer, screen: Screen) -> MixedSessions:
        working_in_session(server, MIXED_SESSION, LIMA)
        server.tmux("rename-window", "-t", f"{MIXED_SESSION}:", JOBS_WINDOW)
        trio = mixed_window(server, MIXED_SESSION, MIXED_WINDOW, (ALPHA, ASK), (KILO,))
        server.tmux("select-window", "-t", trio.pane)
        waiting_in_session(server, SOLO_SESSION, SOLO_TITLE)
        crew = mixed_session(server, CREW_SESSION, (), (OSCAR, PAPA))
        server.tmux("rename-window", "-t", crew.pane, CREW_WINDOW)
        marked = mixed_session(server, MARKED_SESSION, (QUEBEC,), (ROMEO,))
        server.tmux("rename-window", "-t", marked.pane, MARKED_WINDOW)
        server.tmux("select-pane", "-m", "-t", marked.pane)
        working_in_session(server, LONE_SESSION, LONE_TITLE)
        session_tree, _ = press_tree_key(server, screen, SESSION_TREE_KEY)
        window_tree, styled_window_tree = press_tree_key(server, screen, WINDOW_TREE_KEY)
        menu = tuple(rows_of(open_menu(server, screen)))
        return MixedSessions(session_tree, window_tree, styled_window_tree, menu)

    def test_should_list_the_working_agents_after_the_waiting_ones_when_the_session_tree_shows_a_session_with_both(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(session_row(mixed.session_tree, MIXED_SESSION)).is_equal_to(MIXED_SESSION_ROW)

    def test_should_list_the_working_agents_after_the_waiting_ones_when_the_window_tree_shows_a_session_with_both(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(session_row(mixed.window_tree, MIXED_SESSION)).is_equal_to(MIXED_SESSION_ROW)

    def test_should_list_the_working_agent_after_the_waiting_ones_and_the_window_flags_when_a_window_holds_both(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(window_row(mixed.window_tree, MIXED_WINDOW)).is_equal_to(MIXED_WINDOW_ROW)

    def test_should_draw_the_working_agents_in_the_colour_of_the_window_name_when_a_window_holds_both(
        self, mixed: MixedSessions
    ) -> None:
        row = styled_window_row(mixed.styled_window_tree, MIXED_WINDOW)
        assert_that(style_at(row, MIXED_WORKING)).is_equal_to(style_at(row, MIXED_WINDOW))

    def test_should_draw_the_working_agents_in_the_colour_of_the_window_name_when_a_marked_window_holds_both(
        self, mixed: MixedSessions
    ) -> None:
        row = styled_window_row(mixed.styled_window_tree, MARKED_WINDOW)
        assert_that(style_at(row, MARKED_WORKING)).is_equal_to(style_at(row, MARKED_WINDOW))

    def test_should_show_only_the_pane_title_in_the_window_row_when_the_windows_only_agent_works(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(window_row(mixed.window_tree, JOBS_WINDOW)).is_equal_to(JOBS_WINDOW_ROW)

    def test_should_list_no_agent_in_the_window_row_when_all_agents_of_a_window_with_several_panes_work(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(window_row(mixed.window_tree, CREW_WINDOW)).is_equal_to(CREW_WINDOW_ROW)

    def test_should_list_the_waiting_agent_and_the_pane_title_when_a_single_pane_window_waits(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(window_row(mixed.window_tree, SOLO_SESSION)).is_equal_to(SOLO_WINDOW_ROW)

    def test_should_list_only_the_working_agents_in_the_session_row_when_all_agents_of_a_session_work(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(session_row(mixed.session_tree, LONE_SESSION)).is_equal_to(LONE_SESSION_ROW)

    def test_should_list_the_other_waiting_agents_then_the_working_ones_beneath_the_session_when_it_has_both(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(block_of(mixed.menu, MIXED_SESSION)).is_equal_to(MIXED_BLOCK)

    def test_should_list_the_other_working_agent_beneath_the_session_when_all_its_agents_work(
        self, mixed: MixedSessions
    ) -> None:
        assert_that(block_of(mixed.menu, CREW_SESSION)).is_equal_to(CREW_BLOCK)

    def test_should_list_nothing_beneath_the_session_when_its_only_agent_waits(self, mixed: MixedSessions) -> None:
        assert_that(block_of(mixed.menu, SOLO_SESSION)).is_equal_to(SOLO_BLOCK)

    def test_should_list_nothing_beneath_the_session_when_its_only_agent_works(self, mixed: MixedSessions) -> None:
        assert_that(block_of(mixed.menu, LONE_SESSION)).is_equal_to(LONE_BLOCK)


def styled_row(styled: str, text: str) -> str:
    return styled_line(styled, MENU_BORDER, text)


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}", f"set -g menu-selected-style {SELECTED_STYLE}")
class TestSessionsMenuWithSeveralAgentsInASession:
    @pytest.fixture(scope="class")
    @classmethod
    def agents(cls, server: TmuxServer, screen: Screen) -> SeveralAgents:
        shell = screen.shown_pane
        now = int(time.time())
        queue = agents_marked_before(
            server, agent.start_in_session(server, QUEUE_SESSION), QUEUE_SESSION, now, QUEUE_AGENTS
        )
        echo = marked_at(agent.start_in_session(server, TWICE_SESSION), ECHO, now - ECHO_WAITING_FOR, WAITING)
        window = server.display("#{window_id}", echo.pane)
        server.tmux("link-window", "-d", "-s", window, "-t", f"{TWICE_SESSION}:{AGAIN_AT}")
        agents_marked_before(server, agent.start_in_session(server, BUILD_SESSION), BUILD_SESSION, now, BUILD_AGENTS)
        own = agent.start_in_window(server, OWN_WINDOW, session=tmux.SESSION)
        agents_marked_before(server, own, OWN_WINDOW, now, OWN_AGENTS)
        server.set_clock(now)
        screen.show(shell)
        shown = open_menu(server, screen)
        styled = screen.styled_capture()
        picked = pick_row(server, screen, TO_THE_THIRD_ROW)
        return SeveralAgents(tuple(rows_of(shown)), styled, selected_entry(styled), picked, queue[-1].pane)

    def test_should_list_the_other_agents_beneath_the_session_waiting_first_and_each_longest_first_when_it_has_several(
        self, agents: SeveralAgents
    ) -> None:
        assert_that(block_of(agents.menu, QUEUE_SESSION)).is_equal_to(QUEUE_BLOCK)

    def test_should_name_the_longest_working_agent_and_list_the_other_beneath_it_when_all_agents_of_a_session_work(
        self, agents: SeveralAgents
    ) -> None:
        assert_that(block_of(agents.menu, BUILD_SESSION)).is_equal_to(BUILD_BLOCK)

    def test_should_give_an_agent_only_the_session_row_when_its_window_is_linked_into_the_session_twice(
        self, agents: SeveralAgents
    ) -> None:
        assert_that(block_of(agents.menu, TWICE_SESSION)).is_equal_to(TWICE_BLOCK)

    def test_should_mark_only_the_session_row_attached_when_the_clients_own_session_holds_several_agents(
        self, agents: SeveralAgents
    ) -> None:
        assert_that(block_of(agents.menu, tmux.SESSION)).is_equal_to(OWN_BLOCK)

    def test_should_open_on_the_row_of_the_clients_own_session_when_that_session_holds_several_agents(
        self, agents: SeveralAgents
    ) -> None:
        assert_that(agents.selected).is_equal_to(tmux.SESSION)

    def test_should_go_to_the_pane_of_the_agent_when_a_row_beneath_a_session_is_picked(
        self, agents: SeveralAgents
    ) -> None:
        assert_that(agents.picked).is_equal_to(agents.ship)

    def test_should_draw_the_row_of_a_waiting_agent_in_the_colours_of_a_waiting_session_when_it_is_beneath_one(
        self, agents: SeveralAgents
    ) -> None:
        waiting = colours_before(styled_row(agents.styled, f"({LINT} "), f"({LINT} ")
        assert_that(colours_before(styled_row(agents.styled, f"({TEST} "), f"({TEST} ")).is_equal_to(waiting)

    def test_should_draw_the_row_of_a_working_agent_in_the_colours_of_a_working_session_when_it_is_beneath_one(
        self, agents: SeveralAgents
    ) -> None:
        working = colours_before(styled_row(agents.styled, f"({MAKE} "), f"({MAKE} ")
        assert_that(colours_before(styled_row(agents.styled, f"({SHIP} "), f"({SHIP} ")).is_equal_to(working)


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuWithSeveralAgentsOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        mixed_session(server, EXACT_FIT_SESSION, (EXACT_FIT_TITLE,), (FILLING_TITLE,))
        mixed_session(server, FRONTEND_SESSION, (FRONTEND_TITLE, PORTAL_TITLE), (PASSING_TITLE,))
        return narrow_menu(server, screen, shell, NARROW_WIDTH)

    def test_should_keep_the_whole_title_beneath_a_session_when_its_row_fills_the_byte_limit_exactly(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(block_of(menu.rows, EXACT_FIT_SESSION)[1:]).is_equal_to((FILLING_ROW,))

    def test_should_shorten_the_title_beneath_a_session_when_its_row_passes_the_byte_limit_by_one_byte(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(block_of(menu.rows, FRONTEND_SESSION)[-1]).is_equal_to(PASSING_ROW)

    def test_should_shorten_a_long_title_beneath_a_session_and_keep_its_state_when_the_client_is_narrow(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(block_of(menu.rows, FRONTEND_SESSION)[1]).is_equal_to(SHORTENED_ROW)

    def test_should_end_no_row_in_the_more_marker_when_rows_beneath_sessions_fit_a_narrow_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that([row for row in menu.rows if row.endswith(MORE)]).is_empty()


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuWithSeveralAgentsOnTheNarrowestClients:
    @pytest.fixture(scope="class")
    @classmethod
    def blocks(cls, server: TmuxServer, screen: Screen) -> dict[str, tuple[tuple[str, str], ...]]:
        shell = screen.shown_pane
        mixed_session(server, MIXED_SESSION, (ALPHA, ASK), (KILO,))
        menus = menus_at(server, screen, shell, NARROWEST_WIDTHS)
        return {width: block_of(menu.rows, MIXED_SESSION) for width, menu in menus.items()}

    def test_should_show_each_rows_state_whole_or_leave_it_out_when_the_client_is_at_its_narrowest(
        self, blocks: dict[str, tuple[tuple[str, str], ...]]
    ) -> None:
        assert_that(blocks).is_equal_to(NARROWEST_BLOCKS)


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuOnAClientTooShortForEveryRow:
    @pytest.fixture(scope="class")
    @classmethod
    def names(cls, server: TmuxServer, screen: Screen) -> tuple[str, ...]:
        shell = screen.shown_pane
        own = agent.start_in_window(server, OWN_WINDOW, session=tmux.SESSION)
        marked_at(own, READ, int(time.time()) - A_MINUTE, WAITING)
        server.set_clock(None)
        mixed_session(server, STACK_SESSION, (LEAD,), STACKED)
        screen.resize_height(SHORT_HEIGHT)
        screen.show(shell)
        names, _ = entries_of(open_menu(server, screen))
        return names

    def test_should_drop_rows_from_the_bottom_and_show_all_sessions_when_the_client_is_too_short_for_every_row(
        self, names: tuple[str, ...]
    ) -> None:
        assert_that(names).is_equal_to(SHORT_MENU)


@dataclass(frozen=True)
class BackgroundNotes:
    hashes: str
    styled: str
    semicolon: str
    zero: str
    broken: str
    unreadable: str


@dataclass(frozen=True)
class AttachedNotes:
    full: str
    passing: str


def end_turn_in(fake: FakeAgent, title: str, tasks: Sequence[str]) -> FakeAgent:
    entitle(fake, title)
    claude_code.prompt(fake)
    claude_code.end_turn_with(fake, *tasks)
    fake.print_and_wait()
    return fake


def turn_ended_in_session(server: TmuxServer, session: str, title: str, tasks: Sequence[str]) -> FakeAgent:
    return end_turn_in(agent.start_in_session(server, session), title, tasks)


def turns_ended_in_session(server: TmuxServer, session: str, agents: Sequence[tuple[str, Sequence[str]]]) -> None:
    fakes = panes_beside(server, agent.start_in_session(server, session), session, len(agents))
    for fake, (title, tasks) in zip(fakes, agents, strict=True):
        end_turn_in(fake, title, tasks)


def described_in_session(server: TmuxServer, session: str, text: str) -> None:
    fake = agent.start_in_session(server, session)
    claude_code.start_session(fake)
    agent.describe_background(fake, text)


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuWithBackgroundWork:
    @pytest.fixture(scope="class")
    @classmethod
    def rows(cls, server: TmuxServer, screen: Screen) -> tuple[str, ...]:
        shell = screen.shown_pane
        turns_ended_in_session(server, MANY_SESSION, MANY_AGENTS)
        turn_ended_in_session(server, DELEGATING_SESSION, "Dig", ON_AN_AGENT)
        screen.show(shell)
        return tuple(rows_of(open_menu(server, screen)))

    def test_should_name_the_background_work_of_each_agent_when_a_session_holds_several(
        self, rows: tuple[str, ...]
    ) -> None:
        assert_that(block_of(rows, MANY_SESSION)).is_equal_to(
            (
                (MANY_SESSION, "(Fix waiting 0m · 1 shell)"),
                (BRANCH, "(Watch waiting 0m · 1 monitor)"),
                (BRANCH, "(Plain waiting 0m)"),
                (LAST_BRANCH, "(Map working 0m · 2 agents, 1 shell)"),
            )
        )

    def test_should_name_the_background_work_in_the_session_row_when_its_only_agent_is_working(
        self, rows: tuple[str, ...]
    ) -> None:
        assert_that(block_of(rows, DELEGATING_SESSION)).is_equal_to(
            ((DELEGATING_SESSION, "(Dig working 0m · 1 agent)"),)
        )


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuWithBackgroundWorkOnANarrowClient:
    @pytest.fixture(scope="class")
    @classmethod
    def menu(cls, server: TmuxServer, screen: Screen) -> NarrowMenu:
        shell = screen.shown_pane
        turn_ended_in_session(server, FITTING_SESSION, FITTING_BACKGROUND_TITLE, ON_A_SHELL)
        for session in (WEB_SESSION, UNTITLED_SESSION, FULL_SESSION, FRONTEND_SESSION):
            turn_ended_in_session(server, session, PASSING_BACKGROUND_TITLE, ON_A_SHELL)
        described_in_session(server, HASH_SESSION, HASH_TEXT)
        turns_ended_in_session(server, CREWED_SESSION, CREWED_AGENTS)
        return narrow_menu(server, screen, shell, NARROW_WIDTH)

    def test_should_keep_the_title_and_the_background_work_when_their_row_fills_the_byte_limit_exactly(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(FITTING_SESSION)).is_equal_to("(Fix test waiting 0m · 1 shell)")

    def test_should_shorten_the_title_beside_the_background_work_when_their_row_passes_the_byte_limit_by_one_byte(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(WEB_SESSION)).is_equal_to(f"(Fix t{ELLIPSIS} waiting 0m · 1 shell)")

    def test_should_leave_the_title_out_beside_the_background_work_when_no_character_of_it_fits(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(UNTITLED_SESSION)).is_equal_to("(waiting 0m · 1 shell)")

    def test_should_keep_the_background_work_when_the_row_without_a_title_fills_the_byte_limit_exactly(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(FULL_SESSION)).is_equal_to("(waiting 0m · 1 shell)")

    def test_should_leave_the_background_work_out_and_show_the_title_when_the_row_passes_the_limit_without_a_title(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(menu.notes.get(FRONTEND_SESSION)).is_equal_to("(Fix tests waiting 0m)")

    def test_should_count_a_hash_twice_when_the_background_text_holds_one(self, menu: NarrowMenu) -> None:
        assert_that(menu.notes.get(HASH_SESSION)).is_equal_to("(waiting 0m)")

    def test_should_keep_or_leave_out_the_title_at_the_byte_limit_when_rows_beneath_a_session_name_background_work(
        self, menu: NarrowMenu
    ) -> None:
        assert_that(block_of(menu.rows, CREWED_SESSION)[1:]).is_equal_to(
            ((BRANCH, "(Fix working 0m · 1 agent)"), (LAST_BRANCH, "(working 0m · 1 agent)"))
        )

    def test_should_end_no_row_in_the_more_marker_when_rows_with_background_work_fit_a_narrow_client(
        self, menu: NarrowMenu
    ) -> None:
        assert_that([row for row in menu.rows if row.endswith(MORE)]).is_empty()


def attached_note(server: TmuxServer, screen: Screen, session: str) -> str:
    fake = turn_ended_in_session(server, session, "T", ON_A_SHELL)
    return narrow_menu_closed(server, screen, fake.pane, NARROW_WIDTH).notes.get(session, "")


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuWithBackgroundWorkInTheAttachedSession:
    @pytest.fixture(scope="class")
    @classmethod
    def notes(cls, server: TmuxServer, screen: Screen) -> AttachedNotes:
        return AttachedNotes(attached_note(server, screen, "a"), attached_note(server, screen, "ab"))

    def test_should_keep_the_background_work_when_the_row_with_the_attached_mark_fills_the_byte_limit_exactly(
        self, notes: AttachedNotes
    ) -> None:
        assert_that(notes.full).is_equal_to("(attached) (waiting 0m · 1 shell)")

    def test_should_leave_the_background_work_out_when_the_attached_mark_takes_the_row_past_the_byte_limit(
        self, notes: AttachedNotes
    ) -> None:
        assert_that(notes.passing).is_equal_to("(attached) (T waiting 0m)")


@pytest.mark.server_settings(f"set -g @tamed_quiet {UNHURRIED_QUIET}")
class TestSessionsMenuWithBackgroundTextsHardToShow:
    @pytest.fixture(scope="class")
    @classmethod
    def notes(cls, server: TmuxServer, screen: Screen) -> BackgroundNotes:
        described_in_session(server, "hashes", "3 jobs #12 ##34")
        described_in_session(server, "styled", f"{STYLE_MARKUP}2 jobs")
        described_in_session(server, "semicolon", "2 jobs;")
        described_in_session(server, "zero", "0")
        described_in_session(server, "broken", "1 build\tof 2\r\nand 1 test")
        described_in_session(server, "unreadable", "1 caf\udce9\tand 1 test")
        _, notes = entries_of(open_menu(server, screen))
        return BackgroundNotes(
            *(notes.get(session, "") for session in ("hashes", "styled", "semicolon", "zero", "broken", "unreadable"))
        )

    def test_should_show_each_hash_in_the_menu_when_the_background_text_holds_them(
        self, notes: BackgroundNotes
    ) -> None:
        assert_that(notes.hashes).is_equal_to("(waiting 0m · 3 jobs #12 ##34)")

    def test_should_show_style_markup_as_written_in_the_menu_when_the_background_text_holds_it(
        self, notes: BackgroundNotes
    ) -> None:
        assert_that(notes.styled).is_equal_to(f"(waiting 0m · {STYLE_MARKUP}2 jobs)")

    def test_should_keep_the_trailing_semicolon_in_the_menu_when_the_background_text_ends_in_one(
        self, notes: BackgroundNotes
    ) -> None:
        assert_that(notes.semicolon).is_equal_to("(waiting 0m · 2 jobs;)")

    def test_should_show_the_background_text_in_the_menu_when_it_is_zero(self, notes: BackgroundNotes) -> None:
        assert_that(notes.zero).is_equal_to("(waiting 0m · 0)")

    def test_should_show_a_space_for_a_tab_and_a_line_break_when_the_background_text_holds_them(
        self, notes: BackgroundNotes
    ) -> None:
        assert_that(notes.broken).is_equal_to("(waiting 0m · 1 build of 2 and 1 test)")

    def test_should_leave_the_background_text_out_of_the_menu_when_it_holds_a_byte_that_is_not_utf_8(
        self, notes: BackgroundNotes
    ) -> None:
        assert_that(notes.unreadable).is_equal_to("(waiting 0m)")
