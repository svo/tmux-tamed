# Plan: sleep-handling

## Implementation Strategy

The behaviour already exists: the imported command gained it in `1dfbfe6` ("Keep agents working in tmux across sleep"), before tamed was split out, and the behaviour tests pinned three of its cases. Since then, the plugin made the quiet period an option (`@tamed_quiet`), which `inspect` reads through the same `silence` format as the condition, so the wait after a wake follows the option. This plan therefore adds no code to the plugin. It closes the gaps between the specification and the tests, so that each acceptance criterion has a test that fails when the behaviour it names is removed:

- edit `tests/scenarios/test_sleep.py`: three new scenario classes, and the screen read in `TestSleep`
- edit `tests/support/stubs/sysctl`: print the date in the format a Mac prints
- create `tests/contracts/test_macos.py` and `tests/contracts/samples/macos/kern.waketime`: tamed as a user of macOS, next to `test_claude_code.py`, tamed as a user of Claude Code. A new file, since no existing contract module is about the system's commands

Hard-won facts it leans on: 8 (the quiet period is read when tmux evaluates the condition, and `inspect` reads the same format), 1 and 2 (`start_waiting`'s `set-option -o` lock, so several sleeping `observe` jobs for one pane mark it once), and the scenario rule that a bare `sleep` may act at a fixed offset on a scenario's clock, which `Timeline.at` does.

## Changes by Part

### Scenario tests (`tests/`)

- `TestSleep`: the fixture takes the `screen` fixture too and, once the pane is marked, reads the screen for a message and counts bells; `test_should_show_no_message_when_the_quiet_period_after_the_wake_passes`, `test_should_ring_no_bell_when_the_quiet_period_after_the_wake_passes`. `TestSleepWithShortQuiet` shares the fixture function, so it reads the screen as well
- `Timeline.wake(offset)` takes the offset at which to write the wake, so that a scenario can wake more than once
- `TestSleepWithASecondWake`, default quiet: wakes at 12 s and 22 s after the output. The pane is found quiet at about 17 to 19 s, after the first wake and before the second, and waits until 27 s; the second wake comes during that wait. Tests: working at 32 s (`test_should_keep_the_pane_working_past_the_quiet_period_after_the_first_wake_when_a_second_wake_comes_during_it`), marked no earlier than 15 s after the second wake, from the output, and no longer working
- `TestSleepWithTheQuietPeriodPassedSinceTheWake`, `@tamed_quiet 10`: wake 1.2 s after the output, so the wake lies after the output and at most 2 s after it in whole seconds; the pane is found quiet no earlier than 13 s after the output (more than 10 s of silence, the monitor's one-second sampling and the two seconds `observe` waits), when 10 s have passed since the wake. Tests: marked within 19 s of the output, where a further full period would take about 23 s; waiting from the output; no longer working
- `TestQuietAfterAWake`, `@tamed_quiet 10`: the wake written a second before the agent prints. The same three tests, for a last output after the wake
- Stub: `sysctl` prints `{ sec = <wake>, usec = 0 } <date '+%a %b %e %H:%M:%S %Y'>`, the date as a Mac prints it, where it printed `date`'s default
- Contract: `TestWakeTimeOnMacOS` in `tests/contracts/test_macos.py`. A class-scoped fixture runs the stub once with a wake time set and `LC_ALL=C`; `test_should_print_the_wake_time_in_the_shape_macos_prints_it_when_a_wake_time_is_set` compares its line with the sample after replacing every run of digits, every capitalised name and every run of white space; `test_should_start_with_the_wake_seconds_when_macos_prints_the_wake_time` checks that the sample starts with `{ sec = <digits>,`, which is what `woke` reads
- Coverage list: nothing new

### Core command (`scripts/tamed`)

- No change. The tests are checked against the existing `woke` and `observe quiet` by removing each part of the behaviour in turn and watching the tests for it fail (see the task list)

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`, new adapters)

- No change

### Plugin entry point (`tamed.tmux`)

- No change

### Contract and compatibility

- None

### Documentation

- `.specs/sleep-handling/SPEC.md` and this plan
- README: no change; the agent contract section and the Linux section already describe the behaviour. `CHANGELOG.md`: no entry, since nothing changes for users

## Task List

1. [ ] specification and plan: `.specs/sleep-handling/SPEC.md`, `.specs/sleep-handling/PLAN.md`
2. [ ] scenario tests: the three new classes in `tests/scenarios/test_sleep.py`, and the screen in `TestSleep`. Each new test is shown to catch the change it guards against, by running it against a copy of `scripts/tamed` with that change:
   - no second look after the wait (mark once the wait ends): `TestSleepWithASecondWake` fails
   - a full quiet period after any wake that followed the output, whatever has passed since: `TestSleepWithTheQuietPeriodPassedSinceTheWake` fails
   - a full quiet period whenever a wake time is known: `TestQuietAfterAWake` fails
   - `start_waiting` called with `announce`'s bell and message: `TestSleep`'s screen tests fail
3. [ ] contract: the stub's date format, `tests/contracts/test_macos.py` and the sample taken from `sysctl -n kern.waketime` on macOS 26, its seconds and date replaced
4. [ ] `./test.sh` passes; `bin/test` passes on macOS. No live check: the behaviour is unchanged, and a real one would need the Mac to sleep

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, under a temporary `TMUX_TMPDIR`, killed afterwards
- The wake time goes through the stub's file, written by `server.set_wake_time`; the offsets leave at least three seconds between each event and the moment a test reads its effect, and the time bounds leave at least four seconds between the behaviour and the change each guards against
- Tests pass under `--random-order --random-order-bucket=class`; no test depends on another
- Verify with `./test.sh` (not pytest, not tox alone), and with `bin/test` on macOS, where the stub stands in for the real `sysctl` as it does in the image

## Risks and Mitigations

- Risk: the scenarios depend on timing, and the Docker VM's clock is stepped under heavy load → Mitigation: margins of three seconds or more around every offset and bound; a failed run is checked against the VM's journal before anything else
- Risk: the suite gets slower → Mitigation: the two at-once classes use a 10-second quiet period; the second-wake class needs the default period to leave room between the two wakes, and adds about 40 s
- Risk: the stub drifts from what a Mac prints → Mitigation: the contract test against a sample from a real Mac
- Risk: a function exceeds xenon grade A → Mitigation: small fixtures that call `Timeline` helpers
