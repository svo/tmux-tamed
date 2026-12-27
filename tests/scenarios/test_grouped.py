import time
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest
from assertpy import assert_that

from tests.support import agent, claude_code, plugin, processes, tmux
from tests.support.agent import EPOCH, WINDOW, AgentState, FakeAgent
from tests.support.claude_code import LABEL, MESSAGE, REQUEST
from tests.support.screen import GRACE, REDRAW_TIMEOUT, Screen
from tests.support.tmux import TmuxServer

GROUPED = ("g1", "g2", "g3")
OTHER = "other"
SESSIONS = frozenset((tmux.SESSION, *GROUPED, OTHER))
STATE_FORMAT = "#{@agent_waiting}|#{@agent_working}"
MARKS_FORMAT = "#{@agent_waiting}|#{@agent_label}|#{@agent_command}"
SUBSCRIBE_TIMEOUT = 10.0
REACTION_TIMEOUT = 10.0
QUIET_TIMEOUT = 25.0
SETTLE = 4.0
CHECK_MARGIN = 1.5
FIRST_SAMPLE_DELAY = 1.5
FRONT_POLL = 0.02
SECOND_WATCHER_WINDOW = 1.5
AWAY = "away"
RENAMED = "renamed"
WAITING_AWAY = f"waiting: {AWAY}"
WAITING_RENAMED = f"waiting: {RENAMED}"
WAITING_OTHER = f"waiting: {OTHER}"
WAITING_AWAY_AND_OTHER = f"{WAITING_AWAY} · {OTHER}"
NEW_WINDOW = "new"
WORKSPACES_OFF = "set -g @tamed_workspaces off"


@dataclass(frozen=True)
class CheckHook:
    name: str
    window_scope: bool = False

    def fired(self, server: TmuxServer) -> int:
        return server.global_hook_fire_count(self.name, self.window_scope)


PANE_MOVED = CheckHook("pane-moved", window_scope=True)
AFTER_SWAP_WINDOW = CheckHook("after-swap-window")
WINDOW_LINKED = CheckHook("window-linked")
WINDOW_UNLINKED = CheckHook("window-unlinked")


def value(server: TmuxServer, name: str, target: str) -> str:
    return server.display(f"#{{{name}}}", target)


def in_main(target: str) -> str:
    return f"{tmux.SESSION}:{target}"


def subscribed(server: TmuxServer, session: str) -> bool:
    return plugin.watch_hooks(server, session) > 0


def holders(server: TmuxServer, window: str) -> frozenset[str]:
    return frozenset(value(server, "window_linked_sessions_list", window).split(","))


def group_sessions(server: TmuxServer) -> None:
    for name in GROUPED:
        server.tmux("new-session", "-d", "-t", tmux.SESSION, "-s", name)
    server.tmux("new-session", "-d", "-s", OTHER)
    server.wait_until(lambda: all(subscribed(server, session) for session in SESSIONS), SUBSCRIBE_TIMEOUT)


def link_into_other(server: TmuxServer, window: str) -> None:
    server.tmux("link-window", "-d", "-s", in_main(window), "-t", f"{OTHER}:")


def let_the_new_subscriptions_take_their_first_sample() -> None:
    time.sleep(FIRST_SAMPLE_DELAY)


def share(server: TmuxServer, window: str, linked: bool) -> None:
    group_sessions(server)
    if linked:
        link_into_other(server, window)
    let_the_new_subscriptions_take_their_first_sample()


def mark(fake: FakeAgent, act: Callable[[], str]) -> str:
    before = plugin.observation_counts(fake.server, holders(fake.server, fake.window))
    marked = act()
    plugin.observers_since(fake.server, before)
    return marked


def shared_agent(server: TmuxServer, linked: bool = True) -> FakeAgent:
    fake = agent.start_in_window(server, WINDOW)
    share(server, fake.window, linked)
    return fake


def waiting_agent(server: TmuxServer, linked: bool = True) -> FakeAgent:
    fake = shared_agent(server, linked)
    mark(fake, lambda: claude_code.start_session(fake))
    return fake


def waiting_through(server: TmuxServer, window: str) -> frozenset[str]:
    return frozenset(value(server, "@agent_waiting", f"{session}:{window}") for session in holders(server, window))


@dataclass(frozen=True)
class Stopped:
    waiting: str
    working: str
    shown: str
    bells: int
    holders: frozenset[str]
    observers: frozenset[str]
    waiting_through_sessions: frozenset[str]


def stop(screen: Screen, fake: FakeAgent) -> Stopped:
    server = fake.server
    held_by = holders(server, fake.window)
    before = plugin.observation_counts(server, held_by)
    waiting = claude_code.stop(fake)
    shown = screen.wait_for_text(MESSAGE)
    bells = screen.settled_bells(1)
    observers = plugin.observers_since(server, before)
    working = value(server, "@agent_working", fake.pane)
    return Stopped(waiting, working, shown, bells, held_by, observers, waiting_through(server, fake.window))


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestGroupedStop:
    @pytest.fixture(scope="class")
    @classmethod
    def stopped(cls, server: TmuxServer, screen: Screen) -> Stopped:
        fake = shared_agent(server)
        screen.show(in_main(fake.window))
        mark(fake, lambda: claude_code.start_session(fake))
        mark(fake, lambda: claude_code.prompt(fake))
        return stop(screen, fake)

    def test_should_share_the_window_with_every_session_when_the_sessions_are_grouped_and_linked(
        self, stopped: Stopped
    ) -> None:
        assert_that(stopped.holders).is_equal_to(SESSIONS)

    def test_should_mark_the_pane_waiting_when_the_agent_stops_in_a_shared_window(self, stopped: Stopped) -> None:
        assert_that(stopped.waiting).matches(EPOCH)

    def test_should_stop_working_when_the_agent_stops_in_a_shared_window(self, stopped: Stopped) -> None:
        assert_that(stopped.working).is_empty()

    def test_should_ring_exactly_one_bell_when_the_agent_stops_in_a_shared_window(self, stopped: Stopped) -> None:
        assert_that(stopped.bells).is_equal_to(1)

    def test_should_show_the_waiting_message_when_the_agent_stops_in_a_shared_window(self, stopped: Stopped) -> None:
        assert_that(stopped.shown).contains(MESSAGE)

    def test_should_be_observed_by_every_holding_session_when_the_agent_stops_in_a_shared_window(
        self, stopped: Stopped
    ) -> None:
        assert_that(stopped.observers).is_equal_to(stopped.holders)

    def test_should_read_one_waiting_time_through_every_session_when_the_agent_stops_in_a_shared_window(
        self, stopped: Stopped
    ) -> None:
        assert_that(stopped.waiting_through_sessions).is_equal_to({stopped.waiting})


@dataclass
class Watch:
    fake: FakeAgent
    screen: Screen
    states: list[str] = field(default_factory=list)
    announcements: int = 0

    def sample(self) -> str:
        state = self.fake.server.display(STATE_FORMAT, self.fake.pane)
        if self.states[-1:] != [state]:
            self.states.append(state)
        if plugin.MESSAGE_MARK in self.screen.status_line():
            self.announcements += 1
        return state

    def marked_waiting(self) -> bool:
        return not self.sample().startswith("|")

    def keep_sampling(self) -> bool:
        self.sample()
        return False


@dataclass(frozen=True)
class Quieted:
    working: str
    last_output: str
    waiting: str
    transitions: tuple[str, ...]
    announcements: int
    bells: int
    holders: frozenset[str]
    observers: frozenset[str]
    waiting_through_sessions: frozenset[str]


def go_quiet(screen: Screen, fake: FakeAgent) -> Quieted:
    server = fake.server
    working = mark(fake, lambda: claude_code.prompt(fake))
    last_output = fake.print_and_wait()
    held_by = holders(server, fake.window)
    before = plugin.observation_counts(server, held_by)
    watch = Watch(fake, screen)
    server.wait_until(watch.marked_waiting, QUIET_TIMEOUT)
    server.wait_until(watch.keep_sampling, SETTLE)
    bells = screen.wait_for_bells(1, GRACE)
    waiting = value(server, "@agent_waiting", fake.pane)
    observers = plugin.observers_since(server, before)
    through = waiting_through(server, fake.window)
    return Quieted(
        working, last_output, waiting, tuple(watch.states), watch.announcements, bells, held_by, observers, through
    )


@pytest.mark.server_environment(FAKE_FRONT_PID="1")
class TestGroupedQuiet:
    @pytest.fixture(scope="class")
    @classmethod
    def quieted(cls, server: TmuxServer, screen: Screen) -> Quieted:
        fake = waiting_agent(server)
        screen.show(in_main(fake.window))
        return go_quiet(screen, fake)

    def test_should_share_the_window_with_every_session_when_the_sessions_are_grouped_and_linked(
        self, quieted: Quieted
    ) -> None:
        assert_that(quieted.holders).is_equal_to(SESSIONS)

    def test_should_mark_the_pane_waiting_from_its_last_output_when_a_shared_window_goes_quiet(
        self, quieted: Quieted
    ) -> None:
        assert_that(quieted.waiting).is_equal_to(quieted.last_output)

    def test_should_go_from_working_to_waiting_without_flapping_when_a_shared_window_goes_quiet(
        self, quieted: Quieted
    ) -> None:
        assert_that(quieted.transitions).is_equal_to((f"|{quieted.working}", f"{quieted.last_output}|"))

    def test_should_be_observed_by_every_holding_session_when_a_shared_window_goes_quiet(
        self, quieted: Quieted
    ) -> None:
        assert_that(quieted.observers).is_equal_to(quieted.holders)

    def test_should_read_one_waiting_time_through_every_session_when_a_shared_window_goes_quiet(
        self, quieted: Quieted
    ) -> None:
        assert_that(quieted.waiting_through_sessions).is_equal_to({quieted.last_output})

    def test_should_ring_no_bell_when_a_shared_window_goes_quiet(self, quieted: Quieted) -> None:
        assert_that(quieted.bells).is_equal_to(0)

    def test_should_show_no_message_when_a_shared_window_goes_quiet(self, quieted: Quieted) -> None:
        assert_that(quieted.announcements).is_equal_to(0)


@dataclass(frozen=True)
class Resumption:
    pid: int
    asked: AgentState
    parked: AgentState
    resumed: AgentState
    most_watchers: int
    holders: frozenset[str]
    observers: frozenset[str]


@dataclass
class Sampler:
    counted: Callable[[], int]
    most: int = 0

    def count(self) -> int:
        count = self.counted()
        self.most = max(self.most, count)
        return count

    def keep_sampling(self) -> bool:
        self.count()
        return False


def back_in_front(fake: FakeAgent) -> bool:
    return fake.command == fake.option("@agent_command")


def request_restored(fake: FakeAgent, sampler: Sampler) -> bool:
    return sampler.count() > 0 and fake.option("@agent_suspended") == "" and fake.option("@agent_asking") != ""


def ask_in_shared_shell(server: TmuxServer) -> FakeAgent:
    fake = agent.start_in_shell(server, WINDOW)
    share(server, fake.window, linked=True)
    mark(fake, lambda: claude_code.prompt(fake))
    fake.dialog()
    mark(fake, lambda: claude_code.ask_permission(fake))
    plugin.wait_for_watchers(server, 1)
    return fake


def suspend(fake: FakeAgent) -> AgentState:
    server = fake.server
    before = plugin.observation_counts(server, holders(server, fake.window))
    parked = fake.suspend_until_parked()
    plugin.observers_since(server, before)
    return parked


def resume(fake: FakeAgent) -> tuple[AgentState, int, frozenset[str]]:
    server = fake.server
    held_by = holders(server, fake.window)
    before = plugin.observation_counts(server, held_by)
    sampler = Sampler(lambda: len(plugin.watcher_pids(server)))
    fake.foreground()
    server.wait_until(lambda: back_in_front(fake), REACTION_TIMEOUT, FRONT_POLL)
    plugin.run_together(server, len(held_by), "observe", "resumed", pane=fake.pane)
    server.wait_until(lambda: request_restored(fake, sampler), REACTION_TIMEOUT)
    server.wait_until(sampler.keep_sampling, SECOND_WATCHER_WINDOW)
    observers = plugin.observers_since(server, before)
    return fake.state(), sampler.most, observers


class TestGroupedResume:
    @pytest.fixture(scope="class")
    @classmethod
    def resumption(cls, server: TmuxServer) -> Resumption:
        fake = ask_in_shared_shell(server)
        asked = fake.state()
        parked = suspend(fake)
        resumed, most_watchers, observers = resume(fake)
        return Resumption(fake.pid, asked, parked, resumed, most_watchers, holders(server, fake.window), observers)

    def test_should_share_the_window_with_every_session_when_the_sessions_are_grouped_and_linked(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.holders).is_equal_to(SESSIONS)

    def test_should_start_one_watcher_when_permission_is_asked_in_a_shared_window(self, resumption: Resumption) -> None:
        assert_that(resumption.asked.watchers).is_equal_to(1)

    def test_should_park_the_waiting_record_when_the_asking_agent_is_suspended_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.parked.suspended).is_equal_to(
            f"{resumption.pid} waiting {resumption.asked.waiting} {LABEL}"
        )

    def test_should_keep_the_open_request_when_the_asking_agent_is_suspended_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.parked.asking).is_equal_to(resumption.asked.asking)

    def test_should_stop_the_watcher_when_the_asking_agent_is_suspended_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.parked.watchers).is_equal_to(0)

    def test_should_restore_the_waiting_time_when_the_asking_agent_is_resumed_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.resumed.waiting).is_equal_to(resumption.asked.waiting)

    def test_should_set_the_request_again_when_the_asking_agent_is_resumed_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.resumed.asking).matches(REQUEST)

    def test_should_give_the_request_a_new_token_when_the_asking_agent_is_resumed_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.resumed.token).is_not_equal_to(resumption.asked.token)

    def test_should_restart_exactly_one_watcher_when_the_asking_agent_is_resumed_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.most_watchers).is_equal_to(1)

    def test_should_hand_the_new_request_token_to_the_one_watcher_when_the_asking_agent_is_resumed_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.resumed.watched_tokens).is_equal_to((resumption.resumed.token,))

    def test_should_be_observed_by_every_holding_session_when_the_asking_agent_is_resumed_in_a_shared_window(
        self, resumption: Resumption
    ) -> None:
        assert_that(resumption.observers).is_equal_to(resumption.holders)


@dataclass(frozen=True)
class Arrangement:
    origin: str
    marks: str
    fired: int


@dataclass(frozen=True)
class Rearranged:
    origin: str
    before: str
    after: str
    flapped: bool
    window: str
    index: str
    suffix: str
    holders: frozenset[str]
    windows: tuple[str, ...]
    checks: int


def snapshot(server: TmuxServer, pane: str) -> str:
    return server.display(MARKS_FORMAT, pane)


def arrangement(fake: FakeAgent, hook: CheckHook) -> Arrangement:
    return Arrangement(fake.window, snapshot(fake.server, fake.pane), hook.fired(fake.server))


def rearranged(fake: FakeAgent, hook: CheckHook, before: Arrangement) -> Rearranged:
    server = fake.server
    flapped = server.wait_until(lambda: snapshot(server, fake.pane) != before.marks, plugin.CHECK_DELAY + CHECK_MARGIN)
    window = value(server, "window_id", fake.pane)
    windows = tuple(server.tmux("list-windows", "-a", "-F", "#{window_id}").split())
    index = value(server, "window_index", in_main(window))
    suffix = server.expand(plugin.WINDOW_SUFFIX, window)
    checks = hook.fired(server) - before.fired
    return Rearranged(
        before.origin,
        before.marks,
        snapshot(server, fake.pane),
        flapped,
        window,
        index,
        suffix,
        holders(server, window),
        windows,
        checks,
    )


class TestMovePane:
    @pytest.fixture(scope="class")
    @classmethod
    def moved(cls, server: TmuxServer) -> Rearranged:
        fake = waiting_agent(server)
        before = arrangement(fake, PANE_MOVED)
        server.tmux("move-pane", "-d", "-s", fake.pane, "-t", value(server, "pane_id", in_main("0")))
        return rearranged(fake, PANE_MOVED, before)

    def test_should_keep_the_marks_unchanged_when_the_pane_is_moved_to_another_window(self, moved: Rearranged) -> None:
        assert_that(moved.after).is_equal_to(moved.before)

    def test_should_not_flap_the_marks_when_the_pane_is_moved_to_another_window(self, moved: Rearranged) -> None:
        assert_that(moved.flapped).is_false()

    def test_should_say_waiting_for_the_window_holding_the_pane_when_the_pane_is_moved_to_another_window(
        self, moved: Rearranged
    ) -> None:
        assert_that(moved.suffix).is_equal_to(plugin.WAITING_SUFFIX)

    def test_should_run_the_pane_moved_hook_once_when_the_pane_is_moved_to_another_window(
        self, moved: Rearranged
    ) -> None:
        assert_that(moved.checks).is_equal_to(1)

    def test_should_hold_the_pane_in_the_first_window_when_the_pane_is_moved_to_another_window(
        self, moved: Rearranged
    ) -> None:
        assert_that(moved.index).is_equal_to("0")

    def test_should_close_the_emptied_window_when_the_pane_is_moved_to_another_window(self, moved: Rearranged) -> None:
        assert_that(moved.windows).does_not_contain(moved.origin)


class TestSwapWindow:
    @pytest.fixture(scope="class")
    @classmethod
    def swapped(cls, server: TmuxServer) -> Rearranged:
        fake = waiting_agent(server)
        before = arrangement(fake, AFTER_SWAP_WINDOW)
        server.tmux("swap-window", "-s", in_main(fake.window), "-t", in_main("0"))
        return rearranged(fake, AFTER_SWAP_WINDOW, before)

    def test_should_keep_the_marks_unchanged_when_the_window_is_swapped(self, swapped: Rearranged) -> None:
        assert_that(swapped.after).is_equal_to(swapped.before)

    def test_should_not_flap_the_marks_when_the_window_is_swapped(self, swapped: Rearranged) -> None:
        assert_that(swapped.flapped).is_false()

    def test_should_say_waiting_for_the_window_holding_the_pane_when_the_window_is_swapped(
        self, swapped: Rearranged
    ) -> None:
        assert_that(swapped.suffix).is_equal_to(plugin.WAITING_SUFFIX)

    def test_should_run_the_after_swap_window_hook_once_when_the_window_is_swapped(self, swapped: Rearranged) -> None:
        assert_that(swapped.checks).is_equal_to(1)

    def test_should_keep_the_pane_in_its_window_when_the_window_is_swapped(self, swapped: Rearranged) -> None:
        assert_that(swapped.window).is_equal_to(swapped.origin)

    def test_should_move_the_window_to_the_first_index_when_the_window_is_swapped(self, swapped: Rearranged) -> None:
        assert_that(swapped.index).is_equal_to("0")


class TestLinkWindow:
    @pytest.fixture(scope="class")
    @classmethod
    def linked(cls, server: TmuxServer) -> Rearranged:
        fake = waiting_agent(server, linked=False)
        before = arrangement(fake, WINDOW_LINKED)
        link_into_other(server, fake.window)
        return rearranged(fake, WINDOW_LINKED, before)

    def test_should_keep_the_marks_unchanged_when_the_window_is_linked_into_another_session(
        self, linked: Rearranged
    ) -> None:
        assert_that(linked.after).is_equal_to(linked.before)

    def test_should_not_flap_the_marks_when_the_window_is_linked_into_another_session(self, linked: Rearranged) -> None:
        assert_that(linked.flapped).is_false()

    def test_should_say_waiting_for_the_window_holding_the_pane_when_the_window_is_linked_into_another_session(
        self, linked: Rearranged
    ) -> None:
        assert_that(linked.suffix).is_equal_to(plugin.WAITING_SUFFIX)

    def test_should_run_the_window_linked_hook_once_when_the_window_is_linked_into_another_session(
        self, linked: Rearranged
    ) -> None:
        assert_that(linked.checks).is_equal_to(1)

    def test_should_share_the_window_with_the_other_session_when_the_window_is_linked_into_another_session(
        self, linked: Rearranged
    ) -> None:
        assert_that(linked.holders).is_equal_to(SESSIONS)


class TestUnlinkWindow:
    @pytest.fixture(scope="class")
    @classmethod
    def unlinked(cls, server: TmuxServer) -> Rearranged:
        fake = waiting_agent(server)
        before = arrangement(fake, WINDOW_UNLINKED)
        server.tmux("unlink-window", "-t", f"{OTHER}:{fake.window}")
        return rearranged(fake, WINDOW_UNLINKED, before)

    def test_should_keep_the_marks_unchanged_when_the_window_is_unlinked_from_another_session(
        self, unlinked: Rearranged
    ) -> None:
        assert_that(unlinked.after).is_equal_to(unlinked.before)

    def test_should_not_flap_the_marks_when_the_window_is_unlinked_from_another_session(
        self, unlinked: Rearranged
    ) -> None:
        assert_that(unlinked.flapped).is_false()

    def test_should_say_waiting_for_the_window_holding_the_pane_when_the_window_is_unlinked_from_another_session(
        self, unlinked: Rearranged
    ) -> None:
        assert_that(unlinked.suffix).is_equal_to(plugin.WAITING_SUFFIX)

    def test_should_run_the_window_unlinked_hook_once_when_the_window_is_unlinked_from_another_session(
        self, unlinked: Rearranged
    ) -> None:
        assert_that(unlinked.checks).is_equal_to(1)

    def test_should_leave_the_window_with_the_grouped_sessions_when_the_window_is_unlinked_from_another_session(
        self, unlinked: Rearranged
    ) -> None:
        assert_that(unlinked.holders).is_equal_to(SESSIONS - {OTHER})


@dataclass(frozen=True)
class Burst:
    holders: frozenset[str]
    held: bool
    fired: int
    created: int
    closed: int
    by_hand: int


def held_looks(server: TmuxServer) -> int:
    return len(processes.pids_matching(processes.literal(f"cat {server.ps_gate_file}")))


def looks_after(server: TmuxServer, sampler: Sampler, act: Callable[[], object], expected: int) -> int:
    before = sampler.count()
    act()
    server.wait_until(lambda: sampler.count() >= before + expected, plugin.CHECK_DELAY + REACTION_TIMEOUT)
    server.wait_until(sampler.keep_sampling, CHECK_MARGIN)
    return sampler.most - before


def gone_before_grouping(server: TmuxServer) -> tuple[FakeAgent, Sampler]:
    fake = agent.start_in_shell(server, WINDOW)
    mark(fake, lambda: claude_code.start_session(fake))
    server.hold_ps()
    fake.exit()
    return fake, Sampler(lambda: held_looks(server))


def burst_while_held(fake: FakeAgent, sampler: Sampler, held: bool) -> Burst:
    server = fake.server
    looks_after(server, sampler, lambda: share(server, fake.window, linked=False), len(GROUPED))
    held_by = holders(server, fake.window)
    linked = WINDOW_LINKED.fired(server)
    create = ("new-window", "-d", "-t", in_main(""), "-n", NEW_WINDOW)
    created = looks_after(server, sampler, lambda: server.tmux(*create), len(held_by))
    fired = WINDOW_LINKED.fired(server) - linked
    closed = looks_after(server, sampler, lambda: server.tmux("kill-window", "-t", in_main(NEW_WINDOW)), len(held_by))
    by_hand = looks_after(server, sampler, lambda: plugin.run_together(server, 1, "check", tmux.SESSION), 1)
    return Burst(held_by, held, fired, created, closed, by_hand)


@pytest.mark.server_settings(WORKSPACES_OFF)
class TestNewWindowInAGroupedSession:
    @pytest.fixture(scope="class")
    @classmethod
    def burst(cls, server: TmuxServer) -> Burst:
        fake, sampler = gone_before_grouping(server)
        with server.ps_held() as held:
            return burst_while_held(fake, sampler, held)

    def test_should_share_the_window_with_the_grouped_sessions_when_a_window_is_created_in_a_grouped_session(
        self, burst: Burst
    ) -> None:
        assert_that(burst.holders).is_equal_to(SESSIONS - {OTHER})

    def test_should_hold_the_look_at_the_gone_agent_when_a_window_is_created_in_a_grouped_session(
        self, burst: Burst
    ) -> None:
        assert_that(burst.held).is_true()

    def test_should_link_windows_more_often_than_there_are_sessions_when_a_window_is_created_in_a_grouped_session(
        self, burst: Burst
    ) -> None:
        assert_that(burst.fired).is_greater_than(len(burst.holders))

    def test_should_check_each_session_once_when_a_window_is_created_in_a_grouped_session(self, burst: Burst) -> None:
        assert_that(burst.created).is_equal_to(len(burst.holders))

    def test_should_check_each_session_once_again_when_a_window_is_closed_while_the_earlier_checks_still_run(
        self, burst: Burst
    ) -> None:
        assert_that(burst.closed).is_equal_to(len(burst.holders))

    def test_should_check_a_session_named_by_hand_when_its_hooks_have_just_checked_it(self, burst: Burst) -> None:
        assert_that(burst.by_hand).is_equal_to(1)


@dataclass(frozen=True)
class Redrawn:
    before: str
    after: str


@dataclass(frozen=True)
class AwayAndOther:
    fake: FakeAgent
    other_pane: str


def session_with_one_pane(server: TmuxServer, name: str) -> str:
    pane = server.tmux("new-session", "-d", "-P", "-F", "#{pane_id}", "-s", name)
    server.wait_until(lambda: subscribed(server, name), SUBSCRIBE_TIMEOUT)
    return pane


def waiting_away(server: TmuxServer, beside: bool) -> AwayAndOther:
    first = session_with_one_pane(server, AWAY)
    fake = (
        agent.start_in_split(server, first, WINDOW) if beside else agent.start_in_window(server, WINDOW, session=AWAY)
    )
    claude_code.start_session(fake)
    return AwayAndOther(fake, session_with_one_pane(server, OTHER))


def redrawn_after(screen: Screen, act: Callable[[], object], accepted: Callable[[str], bool]) -> Redrawn:
    before = screen.wait_for_text(WAITING_AWAY)
    screen.restart_status_timer()
    act()
    return Redrawn(before, screen.wait_for_capture(accepted, REDRAW_TIMEOUT))


def showing(text: str) -> Callable[[str], bool]:
    return lambda capture: text in capture


def without(text: str) -> Callable[[str], bool]:
    return lambda capture: text not in capture


class SeenFromAnotherSession:
    def test_should_show_the_waiting_session_to_a_client_on_another_session_when_the_agent_waits(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.before).contains(WAITING_AWAY)


class TestRenameSessionOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        waiting_away(server, beside=False)
        return redrawn_after(
            screen, lambda: server.tmux("rename-session", "-t", AWAY, RENAMED), showing(WAITING_RENAMED)
        )

    def test_should_drop_the_old_name_at_once_from_the_status_line_of_a_client_on_another_session_when_the_session_is_renamed(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).does_not_contain(WAITING_AWAY)

    def test_should_show_the_new_name_at_once_in_the_status_line_of_a_client_on_another_session_when_the_session_is_renamed(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).contains(WAITING_RENAMED)


class TestJoinPaneOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        away = waiting_away(server, beside=True)
        join = ("join-pane", "-d", "-s", away.fake.pane, "-t", away.other_pane)
        return redrawn_after(screen, lambda: server.tmux(*join), showing(WAITING_OTHER))

    def test_should_move_the_waiting_session_at_once_in_the_status_line_of_a_client_on_another_session_when_the_pane_is_joined(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).contains(WAITING_OTHER)


class TestSwapPaneOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        away = waiting_away(server, beside=True)
        swap = ("swap-pane", "-d", "-s", away.fake.pane, "-t", away.other_pane)
        return redrawn_after(screen, lambda: server.tmux(*swap), showing(WAITING_OTHER))

    def test_should_move_the_waiting_session_at_once_in_the_status_line_of_a_client_on_another_session_when_the_pane_is_swapped(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).contains(WAITING_OTHER)


class TestKillWindowOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        away = waiting_away(server, beside=False)
        return redrawn_after(screen, lambda: server.tmux("kill-window", "-t", away.fake.window), without(WAITING_AWAY))

    def test_should_drop_the_session_at_once_from_the_status_line_of_a_client_on_another_session_when_the_window_is_killed(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).does_not_contain(WAITING_AWAY)


class TestMoveWindowOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        away = waiting_away(server, beside=False)
        move = ("move-window", "-d", "-s", away.fake.window, "-t", f"{OTHER}:")
        return redrawn_after(screen, lambda: server.tmux(*move), showing(WAITING_OTHER))

    def test_should_move_the_waiting_session_at_once_in_the_status_line_of_a_client_on_another_session_when_the_window_is_moved(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).contains(WAITING_OTHER)


class TestLinkWindowOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        away = waiting_away(server, beside=False)
        link = ("link-window", "-d", "-s", away.fake.window, "-t", f"{OTHER}:")
        return redrawn_after(screen, lambda: server.tmux(*link), showing(WAITING_AWAY_AND_OTHER))

    def test_should_add_the_linking_session_at_once_to_the_status_line_of_a_client_on_another_session_when_the_window_is_linked(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).contains(WAITING_AWAY_AND_OTHER)


class TestSwapWindowOfAWaitingAgentSeenFromAnotherSession(SeenFromAnotherSession):
    @pytest.fixture(scope="class")
    @classmethod
    def redrawn(cls, server: TmuxServer, screen: Screen) -> Redrawn:
        away = waiting_away(server, beside=False)
        swap = ("swap-window", "-d", "-s", away.fake.window, "-t", value(server, "window_id", away.other_pane))
        return redrawn_after(screen, lambda: server.tmux(*swap), showing(WAITING_OTHER))

    def test_should_move_the_waiting_session_at_once_in_the_status_line_of_a_client_on_another_session_when_the_window_is_swapped(
        self, redrawn: Redrawn
    ) -> None:
        assert_that(redrawn.after).contains(WAITING_OTHER)


ANNOUNCER = "announcer"
ONE_OTHER = plugin.OTHERS_WAITING.format(1)


@dataclass(frozen=True)
class SharedCount:
    waiting_holders: frozenset[str]
    announcer_holders: frozenset[str]
    message: str


def announce_beside(screen: Screen, waiting: FakeAgent) -> SharedCount:
    server = waiting.server
    announcer = agent.start_in_window(server, ANNOUNCER, session=tmux.SESSION)
    claude_code.stop(announcer)
    message = screen.wait_for_line(f" › {ANNOUNCER}", ONE_OTHER)
    return SharedCount(holders(server, waiting.window), holders(server, announcer.window), message)


class TestWaitingMessageCountInSharedWindows:
    @pytest.fixture(scope="class")
    @classmethod
    def shared_count(cls, server: TmuxServer, screen: Screen) -> SharedCount:
        return announce_beside(screen, waiting_agent(server))

    def test_should_share_the_waiting_window_with_every_session_when_the_sessions_are_grouped_and_linked(
        self, shared_count: SharedCount
    ) -> None:
        assert_that(shared_count.waiting_holders).is_equal_to(SESSIONS)

    def test_should_share_the_announcing_window_with_the_grouped_sessions_when_the_sessions_are_grouped(
        self, shared_count: SharedCount
    ) -> None:
        assert_that(shared_count.announcer_holders).is_equal_to(SESSIONS - {OTHER})

    def test_should_count_a_waiting_agent_once_in_the_waiting_message_when_several_sessions_list_its_pane(
        self, shared_count: SharedCount
    ) -> None:
        assert_that(shared_count.message).ends_with(ONE_OTHER)


PATTERN_SESSION = f"{tmux.SESSION}*"
PATTERN_HOLDERS = frozenset((tmux.SESSION, PATTERN_SESSION))


def waiting_beside_a_pattern_session(server: TmuxServer) -> FakeAgent:
    fake = agent.start_in_window(server, WINDOW)
    server.tmux("new-session", "-d", "-t", tmux.SESSION, "-s", PATTERN_SESSION)
    server.wait_until(lambda: subscribed(server, PATTERN_SESSION), SUBSCRIBE_TIMEOUT)
    let_the_new_subscriptions_take_their_first_sample()
    mark(fake, lambda: claude_code.start_session(fake))
    return fake


class TestWaitingMessageCountBesideASessionNamedAsAPattern:
    @pytest.fixture(scope="class")
    @classmethod
    def shared_count(cls, server: TmuxServer, screen: Screen) -> SharedCount:
        return announce_beside(screen, waiting_beside_a_pattern_session(server))

    def test_should_share_the_waiting_window_with_the_session_named_as_a_pattern_when_that_session_is_grouped(
        self, shared_count: SharedCount
    ) -> None:
        assert_that(shared_count.waiting_holders).is_equal_to(PATTERN_HOLDERS)

    def test_should_share_the_announcing_window_with_the_session_named_as_a_pattern_when_that_session_is_grouped(
        self, shared_count: SharedCount
    ) -> None:
        assert_that(shared_count.announcer_holders).is_equal_to(PATTERN_HOLDERS)

    def test_should_count_a_waiting_agent_once_in_the_waiting_message_when_a_session_name_matches_others_as_a_pattern(
        self, shared_count: SharedCount
    ) -> None:
        assert_that(shared_count.message).ends_with(ONE_OTHER)
