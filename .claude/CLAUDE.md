# tmux-tamed - Claude Code Instructions

tamed ("TMUX Agents Marked Everywhere, Dependably") is a tmux plugin that marks the panes where coding agents are working or waiting and shows those marks in the status line, window names, trees and a sessions menu. The plugin is POSIX shell plus tmux formats; the tests are Python. It runs on macOS and Linux with tmux 3.8 or later.

## Absolute Non-Negotiables

These rules are **MANDATORY** and violations will break the project:

### 1. NO COMMENTS
- No comments in any code or configuration file: shell, Python, YAML, HCL, Ruby, jq, tmux, `tox.ini`, `setup.cfg`, `pyproject.toml`, `.gitignore`
- No suppression comments either: no `# shellcheck disable`, `# noqa`, `# type: ignore`, `# nosec`, `# pragma`. Fix the finding, or turn the check off in the tool's own configuration file (`.shellcheckrc`, `setup.cfg`, `pyproject.toml`)
- A shebang line is not a comment. Markdown is prose and is the exception
- Explain *what* through names and *why* in the commit message and the pull request description
- The boundary tests fail on any comment; `python3 .claude/skills/self-documenting-refactor/scripts/find_comments.py` finds them first

### 2. PREFER EDITING OVER CREATING
- ALWAYS prefer editing existing files to creating new ones
- Only create new files when absolutely necessary
- Do NOT create documentation files unless explicitly requested

### 3. POSIX SH FOR THE PLUGIN
- `tamed.tmux`, `scripts/tamed`, `scripts/tamed-claude`, `bin/*` and `*.sh` start with `#!/bin/sh` and use nothing beyond POSIX sh
- They run under dash on Debian (the builder image, the development box) and under bash-as-sh on macOS. A bashism that works on the Mac fails in `./test.sh`
- `ps`, `sed`, `awk` and `date` differ between BSD and GNU; use only the forms both accept
- Every shell file passes `shellcheck -x` and is formatted exactly as `shfmt -i 4 -ln posix` wants (4-space indent, `case` labels not indented)

### 4. NO HARD-CODED INSTALL PATHS
- `tamed.tmux` finds its own folder and calls `scripts/tamed` from there, for example through a global option that `run-shell` expands
- `scripts/tamed` calls itself back through `$0`, so a link in `~/.local/bin` keeps working across upgrades
- Nothing in the repository names a home folder, a user, a machine, an employer, an internal tool or a private host

### 5. THE CONTRACT NEVER CHANGES WITHOUT A COMPATIBILITY PATH
Other tools read tamed's state, and containers built from other projects drive it through the title protocol. The contract is:
- the commands and their arguments: `waiting [label]`, `asking <label> <depth> <pattern>`, `working`, `ready [label]`, `clear`, `watch [session]`, `check [session]`, `observe <value>`, `next <client>`, `sessions <client>`
- the title protocol: a pane title of `tamed waiting <label>`, `tamed working` or `tamed clear` runs that command for the pane. The old prefix, `tmux-agent-status waiting <label>`, `tmux-agent-status working` and `tmux-agent-status clear`, stays accepted with no end date
- the `@agent_*` pane options and the `@agent_*` global formats, under their current names
- the old command names `tmux-agent-status` and `tmux-agent-status-claude`, which keep working through links for one release

Change any of these only with a path that keeps existing users working: accept the old form next to the new one, migrate state, note the deprecation in `CHANGELOG.md`, and add a contract test for both forms.

### 6. NEVER SPLIT OR REORDER THE LOCK SEQUENCES
- tmux runs a `\;` command sequence until the first command fails
- `set-option -o` fails when the option is already set; `show-options -v` fails when it is unset
- `scripts/tamed` puts one of them first in a sequence so that the rest of the sequence runs at most once, even when several `observe` jobs act on the same pane at the same time
- Keep each such sequence as one `tmux` call, in its order. A split sequence is a race

### 7. ONE ASSERTION PER TEST
- Each test function MUST contain exactly ONE assertion
- MUST use assertpy (`assert_that`), never bare `assert`
- Do NOT use pytest subtests or multiple assertions; split them into separate test functions
- **Example:**
  ```python
  def test_should_mark_the_pane_waiting_when_the_session_starts(self, observations: HookObservations) -> None:
      assert_that(observations.waiting).matches(r"^\d+$")

  def test_should_label_the_pane_when_the_session_starts(self, observations: HookObservations) -> None:
      assert_that(observations.label).is_equal_to("Claude Code")
  ```

## How tamed Works

### State, per pane

| Pane option | Holds |
| --- | --- |
| `@agent_waiting` / `@agent_working` | Epoch seconds since the pane has been waiting or working. Only one of the two is ever set |
| `@agent_label` | Who is waiting, such as `Claude Code`; used in messages |
| `@agent_title` | The agent's title without its leading symbol; shown in trees, window names and messages |
| `@agent_command` | `pane_current_command` when the pane was marked; a shell in front that differs from it means the agent has gone |
| `@agent_asking` | `<token> <depth> <pattern>` while an approval watcher runs |
| `@agent_suspended` | `<pid> <working\|waiting> <since> [label]` while the agent is stopped with Ctrl-Z |
| `@agent_resume` | `claude <session id>`, written by the Claude Code adapter so that other tools can restore the conversation |

### Commands

Commands run as `tamed <command>`. They need `TMUX`, and `TMUX_PANE` for everything except `watch` and `check`, and they print nothing (`exec >/dev/null 2>&1`).

**Called by agent hooks:**

| Command | Effect |
| --- | --- |
| `waiting [label]` | Marks the pane waiting, keeping an earlier waiting time. When the pane becomes waiting it announces it: every client gets a five-second message, `<label> waiting: <session> › <window>[ › <title>]`, and every client's terminal gets a bell, unless that client shows the window, the pane is not hidden behind a zoomed pane, and the client runs inside the frontmost application (macOS `lsappinfo`) |
| `asking <label> <depth> <pattern>` | Does what `waiting` does, then starts an approval watcher (`answered`). The watcher checks every second for the first minute, then every five seconds; each time it looks for `pattern` in the last `depth` lines, counted up from the last non-blank one. It runs `working` as soon as the pattern shows, and stops once the pane is no longer waiting on that request |
| `working` | Marks the pane working, keeping an earlier start time |
| `ready [label]` | Forgets the pane, then marks it waiting without announcing |
| `clear` | Forgets the pane |

**Called by tmux:**

| Command | Effect |
| --- | --- |
| `watch [session]` | Subscribes each session to the condition format with `set-hook -B '@agent-watch:%*:<condition>'`; every change of the condition's value runs `observe <value>` for the pane. Runs when the plugin loads and on `session-created`. Without a session it also runs `check` after two seconds |
| `check [session]` | Re-observes every marked pane. Runs two seconds after `window-linked`, `window-unlinked` and `after-swap-window`; `pane-moved` re-observes just the moved pane after two seconds |
| `observe <value>` | Acts on the condition's value for `TMUX_PANE`; see the table below |

**Behind key bindings:**

| Command | Key | Effect |
| --- | --- | --- |
| `next <client>` | `prefix a` | Goes to the next waiting pane: longest waiting first, skipping the current pane, wrapping around; says `No other agents waiting` when there is none |
| `sessions <client>` | `prefix S` | Opens a menu of sessions: those with waiting agents first, then those with working agents, then the rest. Picking one switches to its agent pane |

### What observe acts on

The condition format evaluates, per pane, to one of these values. `observe` receives the new value whenever it changes.

| Value | Meaning | What `observe` does |
| --- | --- | --- |
| `gone` | The pane is dead, or a shell other than the agent's recorded command is in front | If the agent's process is stopped on the pane's terminal, parks the marks in `@agent_suspended`; otherwise forgets the pane |
| `quiet` | Working, but no output for the quiet period (15 seconds today) | Waits two seconds, looks again, then marks the pane waiting from its last output time, without announcing |
| `live` | Working, with recent output | Nothing |
| `waiting` | Waiting, with the agent still in front | Nothing |
| `suspended` | Parked, with the shell still in front | Forgets the pane if the parked process has died; otherwise nothing |
| `resumed` | Parked, with the agent's command back in front | Restores the marks with their original times, without announcing, and restarts the approval watcher if a request was still open |
| (empty) | Unmarked | Nothing |

### The settings the plugin applies

Today these live in the imported conf; `tamed.tmux` will apply them.

- **Formats**, as global options other tools read: `@agent_session_waiting`, `@agent_session_working`, `@agent_window_waiting`, `@agent_window_suffix`, `@agent_working_count`, `@agent_minutes`, `@agent_age`, `@agent_tree_waiting`, `@agent_tree_working`, `@agent_tree_state`, `@agent_session_tree_format`
- **Window names**: both window-status formats carry `#{E:@agent_window_suffix}` after `#W`, which shows ` (<title> waiting...)` or ` (2 waiting...)`
- **Status line**: `status-right` starts with the sessions that have waiting agents (orange) and the working count; `status-right-length` leaves room for it
- **Key bindings**: `s` and `w` open session and window trees that show agent states, `S` opens the sessions menu, `a` goes to the next waiting agent
- **Hooks**: `pane-title-changed` implements the title protocol and tracks the agent's title; `session-created` runs `watch`; `pane-created` clears marks a new pane inherits; `pane-moved` re-observes the moved pane after two seconds; `window-linked`, `window-unlinked` and `after-swap-window` run `check` after two seconds
- A few lines clean up state left by earlier versions (`migrate`, `@agent_orphans`, `@agent_now`, `@agent_name`, `@agent_auto`, the `window-layout-changed[0]` cleanup); they go once no running server needs them

### The Claude Code adapter

`share/claude-code-hooks.jq` merges one command hook per event into Claude Code's `settings.json`. Each runs `<wrapper> <arguments>` with a five-second timeout:

| Event | Matcher | Command |
| --- | --- | --- |
| `SessionStart` | `startup\|resume\|clear` | `ready 'Claude Code'` |
| `UserPromptSubmit` | | `working` |
| `PreToolUse` | `AskUserQuestion\|ExitPlanMode` | `waiting 'Claude Code'` |
| `PermissionRequest` | | `asking 'Claude Code' 2 'esc to interrupt'` |
| `PostToolBatch` | | `working` |
| `Notification` | `permission_prompt\|idle_prompt\|elicitation_dialog\|elicitation_url_dialog` | `waiting 'Claude Code'` |
| `Stop`, `StopFailure` | | `waiting 'Claude Code'` |
| `SessionEnd` | | `clear` |

The filter is idempotent: it removes earlier hooks whose command contains the script's path, adds its own, leaves other hooks alone, and prints nothing when the result equals the input. Any install command must therefore never replace `settings.json` with empty output.

The wrapper, `scripts/tamed-claude`, reads `session_id`, `hook_event_name` and `agent_id` from the JSON on stdin when it runs inside tmux. On `SessionStart` and `UserPromptSubmit` from the main agent (no `agent_id`) it sets `@agent_resume` to `claude <session id>`. It then runs the core command with the same arguments, finding it by dropping `-claude` from its own path, so links under the old names keep working.

The core (`scripts/tamed`, `tamed.tmux`) names no agent. Anything agent-specific lives in an adapter.

### Hard-won facts

1. **Locks.** tmux stops a `\;` sequence at the first failing command. `set-option -o` fails when the option is set and `show-options -v` fails when it is unset, so either one guards the rest of its sequence. See non-negotiable 6.
2. **Several observes at once.** The session subscription fires separately for every session. Grouped sessions and linked windows therefore start several `observe` jobs for one pane at the same time; the locks make sure only one of them acts.
3. **Process names.** `pane_current_command` is the name of the foreground process-group leader, cut to 15 characters; on macOS `ps -o ucomm` shows 16. Stopped processes are therefore matched by prefix.
4. **Every `set-option` redraws every client.** While busy, Claude Code animates the symbol in front of its title about once a second, so `@agent_title` is updated only when the text after the symbol changes, and the update happens inside tmux without starting a shell: inside `pane-title-changed`, `if -F` and `set-option -p` without `-t` act on the hook pane.
5. **Claude Code's hooks and screen.** No hook fires when a permission request is approved: `PermissionRequest` fires when the dialog opens and `PostToolBatch` only once the tool has finished. `esc to interrupt` is in the last two lines (the footer) only while Claude Code is busy and is hidden while the dialog is open; that is what `asking`'s depth and pattern look for. The `Notification` hook's `permission_prompt` does not fire after a quick approval. After `claude --resume` the title appears only once the session has started.
6. **Output activity cannot detect an approval.** The permission dialog redraws about twice a second, so output alone cannot tell an open dialog from work. Hence the footer pattern.
7. **Ctrl-Z looks like an exit.** It brings the shell to the front, exactly as the agent exiting does. The difference shows only as a stopped process-group leader on the pane's terminal, which is what `gone` checks before parking the marks.

### Known limitations

Keep these documented in the README rather than working around them in the core:

- After a denied request the watcher keeps checking until the next prompt or tool batch, or until the agent exits
- A second Claude Code started in the same shell while one is suspended takes over the suspended one's marks
- The busy text is Claude Code's footer text; if it changes, the pattern in the hook table changes with it. It is data, not code
- Not ringing the bell for a pane that is on screen relies on macOS `lsappinfo`; Linux treats a client that shows the pane as looking at it

### Target design

- **Options**, read when `tamed.tmux` runs, with today's behaviour as the defaults; an empty key turns its binding off:

  | Setting | Default | Option |
  | --- | --- | --- |
  | Quiet seconds | `15` | `@tamed_quiet` |
  | Key for the next waiting agent | `a` | `@tamed_next_key` |
  | Key for the sessions menu | `S` | `@tamed_menu_key` |
  | Agent trees on `s` and `w` | on | `@tamed_trees` |
  | Add tamed to `status-right` | on | `@tamed_status` |
  | Add tamed to window names | on | `@tamed_window_names` |
- **Add to the user's formats instead of overwriting them**: tamed's part goes at the start of `status-right` and after `#W` in both window-status formats, idempotently, so sourcing `~/.tmux.conf` again adds nothing twice; the formats stay exposed for users who place them themselves
- **One subscription**: `watch` removes earlier `@agent-watch` subscriptions whose condition differs, so two never run at once after the quiet option changes or an upgrade
- **Version check**: on tmux older than 3.8, show one message and do nothing else
- **Linux**: skip `lsappinfo` and the wake check; everything else behaves the same
- **Sleep handling**: a pane that is quiet across a wake gets the full quiet period after the wake (`sysctl -n kern.waketime` on macOS; where it does not exist, behave as before)
- **Hook filter**: it also removes hooks that call other given paths, such as the old command names, so an upgrade never leaves both

## Layout

| Path | Purpose |
| --- | --- |
| `tamed.tmux` | Entry point. TPM runs it, or `run-shell <dir>/tamed.tmux` does. Reads the options, applies formats, keys and hooks, starts `watch` |
| `scripts/tamed` | The core command with all subcommands |
| `scripts/tamed-claude` | The Claude Code hook wrapper |
| `share/claude-code-hooks.jq` | Merges tamed's hooks into Claude Code's `settings.json` |
| `tests/` | pytest suite: scenarios, contracts, boundaries, the hook filter's properties; `tests/support/` holds the helpers, the fake agent and the stubs |
| `bin/` | Development scripts: `test` (the one quality gate), `create-image`, `setup-image-requirements`, `run-local` |
| `*.sh` | Run the development scripts in the builder image: `test.sh`, `build.sh`, `push.sh`, `create-latest.sh` |
| `infrastructure/` | Packer templates and Ansible playbooks and roles for the builder and development images |
| `Vagrantfile` | The development box, Vagrant's docker provider, ssh on port 2327 only |
| `.claude/` | This file and the project skills (`skills/README.md`) |
| `.github/workflows/` | `test.yml`, `builder.yml`, `development.yml` |
| `tox.ini`, `requirements.txt` | The Python test tools; there is no Python package to build |
| `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` | Documentation and the MIT licence |

The commands live in `scripts/`, as in most TPM plugins, so a user who puts them on `PATH` does not get `bin/test` with them.

Until the layout change lands, the four imported files sit at the repository root under their old names: `tmux-agent-status` (becomes `scripts/tamed`), `tmux-agent-status.conf` (the settings `tamed.tmux` applies), `tmux-agent-status-claude` (becomes `scripts/tamed-claude`) and `claude-code-hooks.jq` (becomes `share/claude-code-hooks.jq`). Tests reach them only through `tests/support/plugin.py`, the one place that changes with the layout.

## Testing Requirements

### Framework

- pytest, run through tox; `tox` is the only way to run the Python checks, `pytest` alone skips the gates
- Each scenario class gets its own tmux server (`TmuxServer` in `tests/support/tmux.py`, the class-scoped `server` fixture in `tests/conftest.py`): a random `-L` name under a temporary `TMUX_TMPDIR`, `TMUX` and `TMUX_PANE` removed, a fake `HOME`, killed afterwards; `@pytest.mark.server_environment(...)` on the class adds environment variables to it. Tests never touch the user's own tmux server
- `tests/support/plugin.py` is the only place that knows where the plugin's files are: `install(home)` links the commands into the fake home's `.local/bin` and `load(server)` sources the conf, because the imported conf calls `~/.local/bin/tmux-agent-status`. When the layout changes, that module changes and nothing else does
- The other support modules: `agent.py` runs the fake agent in a pane (`start_in_window`, `start_in_session`, `start_in_split`, `start_in_shell`, `FakeAgent` and the `AgentState` it reads), `screen.py` reads the screen through a second server (`Screen`, the class-scoped `screen` fixture), `processes.py` wraps `ps` and `pgrep`, and `claude_code.py` holds everything the tests know about Claude Code: the label, depth and pattern of its `asking` hook, which a contract test checks against the hook filter, its title symbol, its resume command, and the events `start_session`, `prompt`, `stop`, `ask_permission` and `ask_question`. As in the plugin, the generic modules name no agent; `plugin.py` names the adapter only by its files

### Test Naming Convention

```
test_should_<expected_behaviour>_when_<condition>
```

- `test_should_mark_pane_waiting_when_session_starts()`
- `test_should_keep_earlier_time_when_waiting_is_repeated()`
- `test_should_ring_bell_when_waiting_pane_is_not_on_screen()`
- `test_should_restore_marks_when_suspended_agent_is_resumed()`

### Scenarios

- Scenarios are slow: they start servers and wait for hooks. Run each scenario once in a **class-scoped fixture** and give each outcome its own one-assertion test. Tests only read; the fixture does all the acting
- Tests are independent of each other and of their order: `pytest --random-order --random-order-bucket=class` shuffles within a class, so no test may depend on another test having run
- Wait for asynchronous hooks with a `wait_until` that polls with a deadline. A bare `sleep` serves three purposes only: a check that nothing happened, sized from the delay it waits out; letting a new `@agent-watch` subscription take its first sample, which only sets the baseline and which tmux gives no sign of; and acting at a fixed offset on a scenario's clock, as `Timeline.at` in `tests/scenarios/test_sleep.py` does to write the wake time and to print during the quiet period
- The quiet option does not exist yet, so `quiet` and `sleep` scenarios wait the real 15-second period; once it exists, keep the quiet period short through it so that they take seconds, not minutes

### The fake agent and the stubs

- The fake agent, `tests/support/fake_agent.py`, is a Python 3 program that runs in a pane and reads commands from a fifo (`--control`; `--pid-file` receives its pid, `--hook-command` names the wrapper): `print [n]`, `title <words>` (OSC 2, the first word is the symbol), `symbol <s>`, `busy` and `busy off` (the footer line), `dialog`, `session <id>` (the `session_id` later hooks send), `hook <event> [agent_id] -- <wrapper arguments>` (runs the hook command with the JSON Claude Code would send: `session_id`, `hook_event_name`, `agent_id`), `exit [code]`. It stops on SIGTSTP and continues on SIGCONT like any process
- It is Python because of `pane_current_command`: on macOS a `#!/bin/sh` script shows as `bash`, which tamed reads as a shell in front (agent gone). Python shows as `Python` on macOS and `python3` on Linux
- Stubs for `lsappinfo` and `sysctl` live in `tests/support/stubs/` and go first on the server's `PATH`. They read the frontmost application's pid and the last wake time from the files `FAKE_FRONT_PID_FILE` and `FAKE_WAKE_FILE` name, which every `TmuxServer` points into its work folder and `set_front_pid` and `set_wake_time` write, and otherwise from `FAKE_FRONT_PID` and `FAKE_WAKE_SEC` in the environment the server was started with; unset or empty, they behave as Linux and a machine without `kern.waketime` do

### Reading outcomes

- Pane and global options: `tmux display-message -p -t <pane> '#{@agent_waiting}'`, or the formats through `#{E:@agent_window_suffix}`
- What only shows on screen (status line, window names, menus, messages, bells): the `screen` fixture (`tests/support/screen.py`) attaches a client from a second tmux server to the first one and `capture-pane`s it, logging bells with `bell-action any`, `monitor-bell on` and an `alert-bell` hook on the second server

### Coverage

There is no line-coverage target: most of the logic is tmux formats that tmux evaluates, and the scripts run from tmux's hooks. Instead:

- every command, every value of the observe condition, every option and every hook event has at least one test
- `tests/test_coverage.py` reads that list from the source (the core's `case $1 in` labels, the words of its `condition` format, the keys of `ours` in the hook filter; options join once `tamed.tmux` reads them) and fails when no other test module names an item in a test function's name or a string constant

### Other test kinds

- **Boundaries**: the core names no agent; no file has comments; nothing in the plugin has a hard-coded install path; every command, option and format in the README exists and the other way round
- **Contracts**: tamed as a user of Claude Code (hook input fields, event names, matchers, checked against saved samples with home paths, folder names and session IDs replaced) and as a provider (the title protocol's exact bytes, the options and formats other tools read)
- **Properties of the hook filter**, with Hypothesis: idempotent, leaves other hooks alone, prints nothing when nothing changes, leaves no hook calling an old path; still one assertion per test

## Development Workflow

### Before Starting Work
1. Specify before building: a new feature first gets `.specs/<feature>/SPEC.md` through `/specify <feature-description>` and `.specs/<feature>/PLAN.md` through `/plan <feature>`
2. Read `scripts/tamed` and `tamed.tmux` (today: the imported files) in full before changing behaviour
3. Find the scenario class the change belongs to, and the existing files to edit rather than new ones to create

### During Development
1. Write the failing scenario test first (`test-driven-development`)
2. Implement in POSIX sh, one `tmux` call per state change, lock first
3. Keep the core agent-free; put agent knowledge in the adapter
4. Add every new command, observe value, option and hook event to the coverage list and give it a test
5. No comments; names carry the what, the commit message carries the why

### Before Completing Work
Work is finished only when `./test.sh` passes. It runs `bin/test` in the builder image: ansible-lint on the playbooks, `shellcheck -x` and `shfmt -d -i 4 -ln posix` on every tracked file whose first line is `#!/bin/sh`, then tox (flake8, black, bandit, semgrep, pip-audit, radon, xenon, mypy, pytest in random order with warnings as errors). On macOS, `bin/test` also runs directly and is the only way to exercise the macOS-only parts: `lsappinfo`, the wake check, BSD `ps`, `sed` and `date`. Run both when those parts change. Changes to behaviour also get a live check with a real agent before the pull request.

### Running the Checks

```bash
./test.sh
bin/test
tox
tox -- tests/<one test file>
tox -e format
tox -e watch
bin/run-local -c
```

`bin/run-local` starts a private tmux server with the plugin loaded from the checkout and the fake agent in a pane, then attaches; `-c` first removes servers and folders earlier runs left behind. It never touches your own tmux server.

## When Uncertain

### ASK rather than guess when:
- A change touches the contract and the compatibility path is unclear
- A behaviour differs between macOS and Linux and the right fallback is unclear
- A test would need to observe something only a real agent produces
- Unsure whether creating a new file is necessary

### DO NOT:
- Add comments or suppression comments
- Split, reorder or "simplify" a lock sequence
- Rename an `@agent_*` option or format, or change a command's arguments, without the compatibility path
- Put agent-specific knowledge into `scripts/tamed` or `tamed.tmux`
- Write tests with multiple assertions or bare `assert`
- Finish on `pytest` or `tox` alone when `./test.sh` has not run

## Common Pitfalls to Avoid

1. **Bashisms** (`[[`, `local`, arrays, `echo -e`, `$'...'`): the suite runs under dash in the builder image
2. **GNU-only flags** to `ps`, `sed`, `awk` or `date`: the macOS job runs BSD versions
3. **A `#!/bin/sh` fake agent**: macOS reports it as `bash`, which the plugin treats as the agent having gone
4. **Sleeping instead of waiting**: hooks are asynchronous; poll a condition with a deadline
5. **Acting inside tests**: the class-scoped fixture acts once; tests read, so random order within the class stays safe
6. **Reading the screen through the same server**: attach a second server, or read the format with `display-message -p`
7. **Redraw storms**: every `set-option` redraws every client; update options only when the value changes
8. **Forgetting the old title prefix**: `tmux-agent-status …` titles must keep working forever
9. **Replacing `settings.json` with empty output**: the hook filter prints nothing when nothing changes
10. **Multiple assertions or bare `assert`**: one assertpy assertion per test
11. **Finishing on `pytest` or `tox` alone**: `./test.sh` is the gate

## Success Criteria

Work is complete when:
- [ ] `./test.sh` passes, and `bin/test` passes on macOS when macOS-only parts changed
- [ ] Every shell file is POSIX sh, passes `shellcheck -x` and is `shfmt -i 4 -ln posix` clean
- [ ] The Python test code passes flake8, black, bandit, semgrep, pip-audit, radon, xenon (grade A) and mypy strict
- [ ] Each test has exactly one assertpy assertion and a `test_should_<behaviour>_when_<condition>` name
- [ ] Tests pass in random order; scenarios act once in a class-scoped fixture
- [ ] Every command, observe value, option and hook event is in the coverage list with a test
- [ ] No comments exist in any code or configuration file
- [ ] No hard-coded install paths; the core names no agent
- [ ] Contract changes come with a compatibility path, a contract test and a `CHANGELOG.md` entry
- [ ] A new feature has `.specs/<feature>/SPEC.md` and `PLAN.md`
- [ ] The README's commands, options and formats match the source
