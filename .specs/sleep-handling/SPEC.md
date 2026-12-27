# Feature: sleep-handling

## Overview

tmux counts a working pane's silence by the wall clock: the condition tamed subscribes to asks `#{t/d:pane_last_output_time}`, the seconds since the pane last printed. While a Mac sleeps nothing prints, but the wall clock keeps going, so at the wake every working agent has been silent for as long as the Mac slept, longer than any quiet period. Without sleep handling, each of them would be marked waiting a couple of seconds after the wake, often while its model request is still recovering, and would stay waiting until its next hook. With it, a working pane that was quiet across a wake gets the full quiet period after the wake to print again before tamed marks it waiting, and is then marked exactly as any quiet pane is: from its last output, silently.

## User Stories

- As a tmux user running an agent on a Mac that sleeps, I want a working agent to stay marked working after a wake until it has had the quiet period to print again, so that the status line does not send me to agents that are still busy
- As a tmux user whose Mac wakes briefly with the lid closed (a dark wake) before it wakes for good, I want the quiet period to count from the latest wake, so that a brief wake does not use it up
- As a tmux user who sets `@tamed_quiet`, I want the wait after a wake to be the quiet period I chose
- As a tmux user on Linux, or on any machine without `kern.waketime`, I want quiet panes marked as they always were, so that the check costs me nothing
- As a tool reading tamed's state, I want `@agent_waiting` to keep meaning the time the agent last printed, so that the age it shows stays right across a sleep

## Acceptance Criteria

The wake is the `N` that `sysctl -n kern.waketime` prints as `{ sec = N, usec = M } <date>`. Quiet seconds are the effective `@tamed_quiet`, 15 by default. Times are whole seconds, as tmux keeps `pane_last_output_time`.

- [ ] Given a working pane whose last output came before the latest wake, when the pane is found quiet fewer than the quiet seconds after the wake, then `@agent_working` keeps its time until the quiet seconds have passed since the wake
- [ ] Given the same pane, when the quiet seconds after the wake pass with no output, then `@agent_waiting` is the pane's last output time and `@agent_working` is unset, measured no earlier than the quiet seconds after the wake
- [ ] Given the same pane, when it is marked waiting after the wake, then no client shows a message and no bell rings, as for any quiet pane
- [ ] Given the same pane, when the agent prints during the quiet seconds after the wake, then nothing changes: the pane stays working past them, and once it goes quiet again it is marked waiting from the later output
- [ ] Given the same pane, when the Mac wakes again before the quiet seconds after the first wake have passed, then the pane stays working past them and is marked waiting no earlier than the quiet seconds after the second wake, from its last output
- [ ] Given a working pane whose last output came before the wake, when it is found quiet after the quiet seconds since the wake have already passed, then it is marked waiting from its last output without any further wait
- [ ] Given a working pane whose last output came after the latest wake, when it goes quiet, then it is marked waiting from its last output without any further wait, as with no wake at all
- [ ] Given `@tamed_quiet` set to a shorter period, when a pane is quiet across a wake, then the wait after the wake is that period and ends before the default one would
- [ ] Given no `sysctl` on `PATH`, or a `sysctl` that prints nothing for `kern.waketime` (Linux), when a working pane goes quiet, then it is marked waiting from its last output after the quiet seconds, as before
- [ ] Given the stub `sysctl` the scenarios use, when it is asked for `kern.waketime`, then its line has the shape a real Mac prints, so that the scenarios exercise the parsing a real Mac needs

## Out of Scope

- Detecting a suspend on Linux. Linux has no `kern.waketime`; without the command, or with no output from it, tamed behaves as before
- Clock changes that are not wakes, such as a clock set backwards after a wake, which makes the wake look like it lies in the future and the wait correspondingly longer
- The microseconds of the wake: tamed reads whole seconds, as tmux does for the last output, so the wait can be up to a second shorter than the quiet period counted from the exact wake
- Panes marked waiting before the wake: they stay waiting. Panes whose agent runs a hook during the wait: the hook's mark stands, and the wait ends with nothing to do
- Telling a sleep apart from a wake without one, such as a display that only went dark: only `kern.waketime` counts
- A dark wake that turns into a full wake. When the user wakes the Mac during a dark wake, a wake with the screen off, macOS records no new wake: `kern.waketime` stays the dark wake's, and the quiet period counts from it. A silent pane can then be marked before the user is back, or less than the full quiet period after. Neither `sysctl` nor `ioreg` gives the time of the full wake, and reading it from `pmset -g log`, Apple's free-text power log, took over four seconds on the Mac it was checked on

## Platforms

- macOS: every criterion; `sysctl -n kern.waketime` gives the wake
- Linux: the criterion for a machine without `kern.waketime`. tamed asks for the command, not for the system: `woke` runs `sysctl -n kern.waketime` only when `command -v sysctl` finds it, and empty output, which is what procps's `sysctl` gives on standard output for an unknown key, means no wake. So the scenarios run every criterion on both systems through the stub
- Portable forms: `sed -n 's/^{ sec = \([0-9]\{1,\}\),.*/\1/p'` (a basic regular expression whose interval both BSD and GNU `sed` read) and `date +%s`, which BSD and GNU `date` both print as epoch seconds. No `awk`, so mawk's missing intervals do not matter

## Parts Affected

### Core command (`scripts/tamed`)

No change; the behaviour came with the imported command (`1dfbfe6`, "Keep agents working in tmux across sleep"). What the criteria pin:

- `observe quiet` waits two seconds, then loops: `inspect` reads the pane's state, its last output time and the effective quiet seconds (the `silence` format, so a changed `@tamed_quiet` acts at once); for `quiet`, `woke` reads the wake, and when the last output came before it and `woke + quiet - now` is positive, `observe` sleeps that long and looks again; otherwise it calls `mark_quiet` with the last output time
- Looking again re-reads both the state and the wake, so output during the wait ends the loop (`live`), and a later wake starts a new wait
- `mark_quiet` is guarded by `show-options -p -v @agent_working`, then `set-option -p -o @agent_waiting`, so of several `observe` jobs sleeping for one pane, as with grouped sessions, only one marks it, and a pane that stopped working during the wait, as when Ctrl-Z parked its marks, is not marked
- It reads `TMUX_PANE`; it writes no new option

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`, or a new `scripts/tamed-<agent>` with its hook definition)

None. The core does this without the agent's help.

### Plugin entry point (`tamed.tmux`)

None. `@tamed_quiet` is already read and written back as the effective value.

### Contract

None. No command, argument, title, option or format changes.

### Scenario tests (`tests/`)

In `tests/scenarios/test_sleep.py`, whose `Timeline` acts at fixed offsets from the agent's last output and writes the wake through `server.set_wake_time`, which the stub `sysctl` reads:

- `TestSleep` (existing; default quiet): wake 5 s after the output; working at 17 s; marked no earlier than 15 s after the wake, from the output. It now also reads the screen through the `screen` fixture: no message, no bell
- `TestSleepWithLaterOutput` (existing): wake at 5 s, print at 18 s; working at 24 s; then waiting from the later output
- `TestSleepWithShortQuiet` (existing; `@tamed_quiet 10`): working at 12 s, marked no earlier than 10 s after the wake and before 15 s
- `TestSleepWithASecondWake` (new; default quiet): wakes at 12 s and 22 s; working at 32 s, when the wait for the first wake alone would have ended at 27 s; marked no earlier than 15 s after the second wake, from the output
- `TestSleepWithTheQuietPeriodPassedSinceTheWake` (new; `@tamed_quiet 10`): wake 1.2 s after the output; marked within 19 s of the output, where a further full period would take about 23 s
- `TestQuietAfterAWake` (new; `@tamed_quiet 10`): wake a second before the output; marked within 19 s of the output
- `TestShortQuietWithoutSysctl` in `tests/scenarios/test_quiet.py` (existing): no `lsappinfo` or `sysctl` on `PATH`; marked after the quiet seconds. The other quiet scenarios run with the stub and no wake time, so its failing call stands for procps's `sysctl`

Fake agent commands: `print` only, after `claude_code.prompt` marks the pane working. Stub: `sysctl` prints `{ sec = <wake>, usec = 0 } <date>` when a wake time is set and fails otherwise; its date now follows the format a Mac prints (`%a %b %e %H:%M:%S %Y`).

A contract test, `tests/contracts/test_macos.py`, compares the stub's line with a sample a real Mac printed, saved in `tests/contracts/samples/macos/kern.waketime` with its seconds and date replaced, and checks that the sample starts with the seconds where `woke` reads them.

No coverage list entries: no command, observe value, option or hook event is new.

## Documentation

- README: the agent contract section already says that on macOS an agent that was quiet across a sleep gets the full quiet period after the wake, and the Linux section says what happens without `sysctl -n kern.waketime`. No change
- `CHANGELOG.md`: no entry; the behaviour is not new to users of the imported command, and nothing changes for them

## Open Questions

None that block the plan. Two choices stand as the imported command made them, and are listed under Out of Scope: the wake counts in whole seconds, and a wake that looks to lie in the future is waited for in full.
