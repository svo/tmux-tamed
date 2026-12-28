import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from assertpy import assert_that

from tests.support import plugin
from tests.support.screen import Screen
from tests.support.tmux import TmuxServer


@dataclass(frozen=True)
class ToolKey:
    tool: str
    key: str
    note: str
    action: str = "open"
    table: str = "prefix"


PALETTE = ToolKey("palette", "P", "Run a key binding from a searchable list", "choose")
SEARCH = ToolKey("search", "F", "Search the text of every pane", "choose")
SWITCH = ToolKey("switch", "O", "Switch to a session, or create one for a project folder", "choose")
BOOKMARK = ToolKey("bookmarks", "B", "Bookmark or unbookmark the active pane", "toggle")
BOOKMARKS_MENU = ToolKey("bookmarks", "b", "Choose a bookmarked pane from a menu", "menu")
DAILY_NOTE = ToolKey("notes", "N", "Open today's daily note", "daily")
FIND_NOTE = ToolKey("notes", "J", "Find a note by name or text, or create one", "choose")
CLIP = ToolKey("notes", "C", "Clip the selection or line to today's daily note", "clip", "copy-mode-vi")
FOLLOW = ToolKey("follow", "O", "Follow the link, path or selection under the cursor", "selection", "copy-mode-vi")
FOLLOW_CLICK = ToolKey("follow", "MouseUp1Pane", "Follow the terminal hyperlink under the mouse", "link", "root")
WORKSPACES = ToolKey("workspaces", "W", "Save, restore or delete workspaces", "menu")
TOOL_KEYS = (
    PALETTE,
    SEARCH,
    SWITCH,
    BOOKMARK,
    BOOKMARKS_MENU,
    DAILY_NOTE,
    FIND_NOTE,
    CLIP,
    FOLLOW,
    FOLLOW_CLICK,
    WORKSPACES,
)
CORE_NOTES = {
    "a": "Go to the next waiting agent",
    "S": "Choose a session from a menu with waiting agents first",
    "s": "Choose a session from a tree showing agent states",
    "w": "Choose a window from a tree showing agent states",
}
PREFIX_NOTES = {**CORE_NOTES, **{tool_key.key: tool_key.note for tool_key in TOOL_KEYS if tool_key.table == "prefix"}}
COPY_MODE_KEYS = tuple(tool_key for tool_key in TOOL_KEYS if tool_key.table == "copy-mode-vi")
KEY_LIST_KEY = "?"
KEY_LIST = ("list-keys", "-N")
VIEW_MODE = "view-mode"
COPY_MODE_KEY_LIST = ("list-keys", "-N", "-P", "", "-T", "copy-mode-vi")
AUTOSAVE_EVENTS = (
    "session-created",
    "session-closed",
    "session-renamed",
    "window-linked",
    "window-unlinked",
    "window-renamed",
    "after-split-window",
    "after-kill-pane",
    "pane-exited",
    "client-detached",
    "after-set-option",
    "after-resize-pane",
)
AUTOSAVE = "tamed-workspaces autosave"
EDITOR_EVENTS = ("window-resized", "window-unzoomed")
EDITOR_FIT = "-P centre"
CHOSEN_KEY = "K"
USER_BINDING = "display-message mine"
HELPER_BINDING = "run-shell -b '~/.local/bin/tmux-search open #{q:client_name}'"
REJECTED_KEY = "Ctrl-s"
REJECTED_WORKSPACES_KEY = "Ctrl-q"
PREFIX = "C-b"
POPUP_TIMEOUT = 10.0
OUTSIDE = (0, "", "")
UNKNOWN = (1, "", "")
MADE_UP_ACTION = "daydream"
PANE_LINES = "printf 'before-line\\nmarmalade\\nafter-line\\n'; sleep 600"
QUERY = "marmalade"
NEIGHBOUR = "after-line"
ONE_MATCH = " 1/"
ESCAPE = "Escape"
PALETTE_PROMPT = "Command:"
SEARCH_PROMPT = "Search:"
SWITCH_PROMPT = "Session:"
PALETTE_TITLE = " Commands "
SEARCH_TITLE = " Search panes "
SWITCH_TITLE = " Switch session "
PALETTE_QUERY = "every pane"
MISSING_FZF = "fzf is not installed"
WORKSPACES_MENU = "Save as"
REMOVAL_MENU = "Delete a workspace"
SAVED_WORKSPACE = "kept"
REMOVAL_PROMPT = f"Delete the workspace {SAVED_WORKSPACE}?"
WORKSPACE_HEADER = "#tmux-workspace\t1\t0\t0\n"


def tool_command(tool_key: ToolKey) -> str:
    return f"tamed-{tool_key.tool} {tool_key.action} "


def key_name(tool_key: ToolKey) -> str:
    return f"{tool_key.tool}-{tool_key.action}"


def place(tool_key: ToolKey) -> str:
    return f"{tool_key.table} {tool_key.key}"


def binding_of(server: TmuxServer, tool_key: ToolKey) -> str:
    return server.run("list-keys", "-T", tool_key.table, tool_key.key, check=False).stdout


def note_of(server: TmuxServer, tool_key: ToolKey) -> str:
    return server.run("list-keys", "-N", "-T", tool_key.table, tool_key.key, check=False).stdout


def bindings(server: TmuxServer) -> dict[str, str]:
    return {place(tool_key): binding_of(server, tool_key) for tool_key in TOOL_KEYS}


def notes(server: TmuxServer) -> dict[str, str]:
    return {place(tool_key): note_of(server, tool_key) for tool_key in TOOL_KEYS}


def prefixed_row(key: str, note: str) -> str:
    return rf"(?m)^{re.escape(PREFIX)} {re.escape(key)} +{re.escape(note)}$"


def unprefixed_row(key: str, note: str) -> str:
    return rf"(?m)^ *{re.escape(key)} +{re.escape(note)}$"


def run_tool(tool: str, environment: dict[str, str], *arguments: str) -> tuple[int, str, str]:
    finished = subprocess.run(
        [str(plugin.tool_path(tool)), *arguments], env=environment, check=False, capture_output=True, encoding="utf-8"
    )
    return finished.returncode, finished.stdout, finished.stderr


def outside_tmux() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if name not in ("TMUX", "TMUX_PANE")}


def inside_tmux() -> dict[str, str]:
    return {**outside_tmux(), "TMUX": "/nowhere,1,0"}


def press(screen: Screen, key: str) -> None:
    screen.send(PREFIX, key)


def close_popup(screen: Screen, title: str) -> None:
    screen.send(ESCAPE)
    screen.wait_for_text_gone(title, POPUP_TIMEOUT)


def saved_workspace(server: TmuxServer) -> Path:
    workspace = server.home / ".local" / "share" / "tmux" / "workspaces" / f"{SAVED_WORKSPACE}.tsv"
    workspace.parent.mkdir(parents=True, exist_ok=True)
    workspace.write_text(WORKSPACE_HEADER, encoding="utf-8")
    return workspace


def delete_through_the_menus(server: TmuxServer, screen: Screen) -> bool:
    workspace = saved_workspace(server)
    press(screen, WORKSPACES.key)
    screen.wait_for_text(WORKSPACES_MENU, POPUP_TIMEOUT)
    screen.send("d")
    screen.wait_for_text(REMOVAL_MENU, POPUP_TIMEOUT)
    screen.send("1")
    screen.wait_for_text(REMOVAL_PROMPT, POPUP_TIMEOUT)
    screen.send("y")
    server.wait_until(lambda: not workspace.exists(), POPUP_TIMEOUT)
    return workspace.exists()


def shown_key_list(server: TmuxServer, screen: Screen) -> str:
    pane = screen.shown_pane
    press(screen, KEY_LIST_KEY)
    server.wait_until(lambda: server.display("#{pane_mode}", pane) == VIEW_MODE, POPUP_TIMEOUT)
    return server.run("capture-pane", "-p", "-M", "-S", "-", "-E", "-", "-t", pane).stdout


@dataclass(frozen=True)
class Loaded:
    bindings: dict[str, str]
    notes: dict[str, str]
    hooks: str
    jobs: str


def every_hook(server: TmuxServer) -> str:
    return "\n".join((server.tmux("show-hooks", "-g"), server.tmux("show-hooks", "-g", "-w")))


def background_jobs(server: TmuxServer) -> str:
    server.wait_until(lambda: plugin.subscription_command(server) != "")
    return "\n".join((server.tmux("list-keys"), every_hook(server), plugin.subscription_command(server)))


def hooks_at(hooks: str, event: str, index: int) -> str:
    return "\n".join(line for line in hooks.splitlines() if line.startswith(f"{event}[{index}] "))


def autosave_hooks(hooks: str, event: str) -> int:
    return sum(1 for line in hooks.splitlines() if line.startswith(f"{event}[") and AUTOSAVE in line)


class TestToolsLoaded:
    @pytest.fixture(scope="class")
    @classmethod
    def loaded(cls, server: TmuxServer) -> Loaded:
        return Loaded(bindings(server), notes(server), every_hook(server), background_jobs(server))

    @pytest.mark.parametrize("tool_key", TOOL_KEYS, ids=key_name)
    def test_should_bind_the_tool_to_its_key_when_tamed_loads(self, loaded: Loaded, tool_key: ToolKey) -> None:
        assert_that(loaded.bindings[place(tool_key)]).contains(tool_command(tool_key))

    @pytest.mark.parametrize("tool_key", TOOL_KEYS, ids=key_name)
    def test_should_note_what_the_key_does_when_tamed_loads(self, loaded: Loaded, tool_key: ToolKey) -> None:
        assert_that(loaded.notes[place(tool_key)]).contains(tool_key.note)

    @pytest.mark.parametrize("event", AUTOSAVE_EVENTS)
    def test_should_hook_the_autosave_at_index_43_when_workspaces_load_runs(self, loaded: Loaded, event: str) -> None:
        assert_that(hooks_at(loaded.hooks, event, 43)).contains(AUTOSAVE)

    def test_should_silence_each_background_job_when_tamed_loads(self, loaded: Loaded) -> None:
        assert_that([job[0] for job in plugin.unsilenced_jobs(loaded.jobs)]).is_empty()

    @pytest.mark.parametrize("event", EDITOR_EVENTS)
    def test_should_hook_the_fit_of_the_editors_at_index_44_when_notes_load_runs(
        self, loaded: Loaded, event: str
    ) -> None:
        assert_that(hooks_at(loaded.hooks, event, 44)).contains(EDITOR_FIT)


@dataclass(frozen=True)
class KeyLists:
    binding: str
    keys: str
    copy_mode_keys: str


class TestKeysListedByTmux:
    @pytest.fixture(scope="class")
    @classmethod
    def lists(cls, server: TmuxServer, screen: Screen) -> KeyLists:
        return KeyLists(
            server.binding(KEY_LIST_KEY), shown_key_list(server, screen), server.run(*COPY_MODE_KEY_LIST).stdout
        )

    def test_should_leave_prefix_question_mark_to_the_key_list_of_tmux_when_tamed_loads(self, lists: KeyLists) -> None:
        assert_that(lists.binding).ends_with(f" {KEY_LIST_KEY} {' '.join(KEY_LIST)}")

    @pytest.mark.parametrize(("key", "note"), tuple(PREFIX_NOTES.items()), ids=tuple(PREFIX_NOTES))
    def test_should_list_the_prefix_key_with_its_note_when_prefix_question_mark_lists_the_keys(
        self, lists: KeyLists, key: str, note: str
    ) -> None:
        assert_that(lists.keys).matches(prefixed_row(key, note))

    def test_should_put_the_prefix_in_front_of_the_click_when_prefix_question_mark_lists_the_keys(
        self, lists: KeyLists
    ) -> None:
        assert_that(lists.keys).matches(prefixed_row(FOLLOW_CLICK.key, FOLLOW_CLICK.note))

    @pytest.mark.parametrize("tool_key", COPY_MODE_KEYS, ids=key_name)
    def test_should_leave_the_copy_mode_key_out_when_prefix_question_mark_lists_the_keys(
        self, lists: KeyLists, tool_key: ToolKey
    ) -> None:
        assert_that(lists.keys).does_not_contain(tool_key.note)

    @pytest.mark.parametrize("tool_key", COPY_MODE_KEYS, ids=key_name)
    def test_should_list_the_copy_mode_key_with_its_note_when_the_copy_mode_vi_table_is_listed_with_an_empty_prefix(
        self, lists: KeyLists, tool_key: ToolKey
    ) -> None:
        assert_that(lists.copy_mode_keys).matches(unprefixed_row(tool_key.key, tool_key.note))


@pytest.mark.server_settings("set -g @tamed_notes off")
class TestEditorsFittedWithTheNotesOff:
    @pytest.fixture(scope="class")
    @classmethod
    def hooks(cls, server: TmuxServer) -> str:
        return every_hook(server)

    @pytest.mark.parametrize("event", EDITOR_EVENTS)
    def test_should_hook_the_fit_of_the_editors_when_follow_load_runs_with_tamed_notes_off(
        self, hooks: str, event: str
    ) -> None:
        assert_that(hooks_at(hooks, event, 44)).contains(EDITOR_FIT)


@pytest.mark.server_settings(
    "set -g @tamed_palette off",
    "set -g @tamed_search off",
    "set -g @tamed_switch off",
    "set -g @tamed_bookmarks off",
    "set -g @tamed_notes off",
    "set -g @tamed_follow off",
    "set -g @tamed_workspaces off",
)
class TestToolsTurnedOff:
    @pytest.fixture(scope="class")
    @classmethod
    def every_key(cls, server: TmuxServer) -> str:
        return server.tmux("list-keys") + every_hook(server)

    def test_should_bind_no_palette_key_when_tamed_palette_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{PALETTE.tool}")

    def test_should_bind_no_search_key_when_tamed_search_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{SEARCH.tool}")

    def test_should_bind_no_switch_key_when_tamed_switch_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{SWITCH.tool}")

    def test_should_bind_no_bookmarks_key_when_tamed_bookmarks_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{BOOKMARK.tool}")

    def test_should_bind_no_notes_key_when_tamed_notes_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{DAILY_NOTE.tool}")

    def test_should_bind_no_follow_key_when_tamed_follow_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{FOLLOW.tool}")

    def test_should_bind_no_workspaces_key_and_set_no_hook_when_tamed_workspaces_is_off(self, every_key: str) -> None:
        assert_that(every_key).does_not_contain(f"tamed-{WORKSPACES.tool}")

    @pytest.mark.parametrize("event", EDITOR_EVENTS)
    def test_should_hook_no_fit_of_the_editors_when_tamed_notes_and_tamed_follow_are_off(
        self, every_key: str, event: str
    ) -> None:
        assert_that(hooks_at(every_key, event, 44)).is_empty()


@dataclass(frozen=True)
class Chosen:
    chosen_key: str
    default_key: str
    emptied_key: str


@pytest.mark.server_settings(f"set -g @tamed_palette_key {CHOSEN_KEY}", "set -g @tamed_search_key ''")
class TestToolKeysChosen:
    @pytest.fixture(scope="class")
    @classmethod
    def chosen(cls, server: TmuxServer) -> Chosen:
        return Chosen(server.binding(CHOSEN_KEY), server.binding(PALETTE.key), server.binding(SEARCH.key))

    def test_should_bind_the_chosen_key_when_tamed_palette_key_is_set(self, chosen: Chosen) -> None:
        assert_that(chosen.chosen_key).contains(tool_command(PALETTE))

    def test_should_leave_the_default_key_unbound_when_tamed_palette_key_is_set(self, chosen: Chosen) -> None:
        assert_that(chosen.default_key).is_empty()

    def test_should_bind_nothing_when_tamed_search_key_is_empty(self, chosen: Chosen) -> None:
        assert_that(chosen.emptied_key).is_empty()


@pytest.mark.server_settings(f"bind-key P {USER_BINDING}", f'bind-key F "{HELPER_BINDING}"')
class TestKeysBoundBeforeTamedLoads:
    @pytest.fixture(scope="class")
    @classmethod
    def kept(cls, server: TmuxServer) -> dict[str, str]:
        return bindings(server)

    def test_should_keep_the_users_binding_when_the_users_key_is_the_palette_key(self, kept: dict[str, str]) -> None:
        assert_that(kept[place(PALETTE)]).contains(USER_BINDING)

    def test_should_take_over_the_key_when_the_helper_the_search_replaces_holds_it(self, kept: dict[str, str]) -> None:
        assert_that(kept[place(SEARCH)]).contains(tool_command(SEARCH))


@dataclass(frozen=True)
class Rejected:
    status: int
    output: str
    other_key: str


@pytest.mark.server_settings(f"set -g @tamed_palette_key {REJECTED_KEY}")
@pytest.mark.plugin_load_may_fail
class TestToolKeyThatTmuxRejects:
    @pytest.fixture(scope="class")
    @classmethod
    def rejected(cls, server: TmuxServer) -> Rejected:
        loading = plugin.try_load(server)
        return Rejected(loading.returncode, loading.stdout, server.binding(SEARCH.key))

    def test_should_report_the_failure_when_tamed_palette_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.status).is_not_equal_to(0)

    def test_should_name_the_rejected_key_when_tamed_palette_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.output).contains(REJECTED_KEY)

    def test_should_still_bind_the_other_tools_when_tamed_palette_key_is_not_a_key(self, rejected: Rejected) -> None:
        assert_that(rejected.other_key).contains(tool_command(SEARCH))


@pytest.mark.server_settings(f"set -g @tamed_workspaces_key {REJECTED_WORKSPACES_KEY}")
@pytest.mark.plugin_load_may_fail
class TestWorkspacesKeyThatTmuxRejects:
    @pytest.fixture(scope="class")
    @classmethod
    def output(cls, server: TmuxServer) -> str:
        return plugin.try_load(server).stdout

    def test_should_name_the_rejected_key_when_tamed_workspaces_key_is_not_a_key(self, output: str) -> None:
        assert_that(output).contains(REJECTED_WORKSPACES_KEY)


@dataclass(frozen=True)
class Twice:
    keys: str
    hooks: str


class TestToolsLoadedTwice:
    @pytest.fixture(scope="class")
    @classmethod
    def twice(cls, server: TmuxServer) -> Twice:
        plugin.load(server)
        return Twice(server.tmux("list-keys"), every_hook(server))

    @pytest.mark.parametrize("tool_key", TOOL_KEYS, ids=key_name)
    def test_should_bind_the_tool_once_when_tamed_loads_twice(self, twice: Twice, tool_key: ToolKey) -> None:
        assert_that(twice.keys.count(tool_command(tool_key))).is_equal_to(1)

    @pytest.mark.parametrize("event", AUTOSAVE_EVENTS)
    def test_should_hook_the_autosave_once_when_tamed_loads_twice(self, twice: Twice, event: str) -> None:
        assert_that(autosave_hooks(twice.hooks, event)).is_equal_to(1)


@dataclass(frozen=True)
class Linked:
    palette: str
    search: str
    switch: str
    workspace_kept: bool


@pytest.mark.loaded_through_link
class TestToolsThroughALinkedFolder:
    @pytest.fixture(scope="class")
    @classmethod
    def linked(cls, server: TmuxServer, screen: Screen) -> Linked:
        server.tmux("new-window", "-d", PANE_LINES)
        press(screen, PALETTE.key)
        screen.wait_for_text(PALETTE_PROMPT, POPUP_TIMEOUT)
        screen.send(PALETTE_QUERY)
        palette = screen.wait_for_text(SEARCH.note, POPUP_TIMEOUT)
        close_popup(screen, PALETTE_TITLE)
        press(screen, SEARCH.key)
        screen.wait_for_text(SEARCH_PROMPT, POPUP_TIMEOUT)
        screen.send(QUERY)
        search = screen.wait_for_capture(lambda capture: ONE_MATCH in capture and NEIGHBOUR in capture, POPUP_TIMEOUT)
        close_popup(screen, SEARCH_TITLE)
        press(screen, SWITCH.key)
        switch = screen.wait_for_text(SWITCH_PROMPT, POPUP_TIMEOUT)
        close_popup(screen, SWITCH_TITLE)
        return Linked(palette, search, switch, delete_through_the_menus(server, screen))

    def test_should_list_the_key_bindings_when_palette_choose_runs_through_a_linked_folder(
        self, linked: Linked
    ) -> None:
        assert_that(linked.palette).contains(SEARCH.note)

    def test_should_preview_the_lines_around_a_match_when_search_preview_runs_through_a_linked_folder(
        self, linked: Linked
    ) -> None:
        assert_that(linked.search).contains(NEIGHBOUR)

    def test_should_open_the_switcher_when_switch_choose_runs_through_a_linked_folder(self, linked: Linked) -> None:
        assert_that(linked.switch).contains(SWITCH_PROMPT)

    def test_should_delete_the_workspace_when_workspaces_remove_is_confirmed_through_a_linked_folder(
        self, linked: Linked
    ) -> None:
        assert_that(linked.workspace_kept).is_false()


@pytest.mark.server_without("fzf")
@pytest.mark.server_settings("set -g display-time 10000")
class TestToolsWithoutFzf:
    @pytest.fixture(scope="class")
    @classmethod
    def shown(cls, screen: Screen) -> str:
        press(screen, PALETTE.key)
        return screen.wait_for_text(MISSING_FZF, POPUP_TIMEOUT)

    def test_should_say_that_fzf_is_missing_when_the_palette_key_is_pressed_without_it(self, shown: str) -> None:
        assert_that(shown).contains(MISSING_FZF)


@pytest.mark.parametrize("tool", plugin.TOOLS)
def test_should_do_nothing_when_a_tool_runs_outside_tmux(tool: str) -> None:
    assert_that(run_tool(tool, outside_tmux(), "load")).is_equal_to(OUTSIDE)


@pytest.mark.parametrize("tool", plugin.TOOLS)
def test_should_fail_quietly_when_a_tool_is_given_an_action_it_does_not_know(tool: str) -> None:
    assert_that(run_tool(tool, inside_tmux(), MADE_UP_ACTION)).is_equal_to(UNKNOWN)
