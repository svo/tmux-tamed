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
- `tamed.tmux`, `scripts/tamed`, `scripts/tamed-claude`, the tools `scripts/tamed-<tool>`, `bin/*` and `*.sh`, `share/lib/*.sh` among them, start with `#!/bin/sh` and use nothing beyond POSIX sh
- They run under dash on Debian (the builder image, the development box) and under bash-as-sh on macOS. A bashism that works on the Mac fails in `./test.sh`
- macOS's `sh` is bash 3.2, which ends a `$(...)` at the `)` of a `case` pattern inside it, so the whole script fails to parse there while dash and later bash read it: 4a7348d's `agent` in `tamed-workspaces` stopped every workspaces command on a Mac. A `case` that a command substitution runs goes in a function that the substitution calls, as `parked_without_their_agent` does. `test_should_parse_under_the_systems_shell_when_a_tracked_file_has_the_posix_shebang` in `tests/test_boundaries.py` runs `/bin/sh -n` on every such file, so only the macOS job catches it
- `ps`, `sed`, `awk` and `date` differ between BSD and GNU; use only the forms both accept. Debian's `awk` is mawk 1.3.4 20200120, which takes the braces of an interval expression such as `{3}` as plain characters, so a regular expression for `awk` has none. mawk and macOS's `awk` alike compare two values that both look like numbers, fields and `ENVIRON` entries among them, as numbers, so `01`, `1e0` and `+1` equal `1`; a value compared as text gets `""` appended, as the switcher's typed name does (`TestSwitchCreatesASessionForANumberWrittenUnlikeAnOpenOne`)
- In a UTF-8 locale macOS's `cut`, `tr` and a `sed` that matches a regular expression stop at the first byte that is not UTF-8, with `illegal byte sequence`, and print nothing from that byte on, and macOS's `awk` exits 2 with `towc: multibyte conversion failure` once `sub`, `gsub`, `match`, `~` or another regular expression meets such a byte, and with `illegal byte sequence` in `toupper` and `tolower`; GNU `sed`, `cut` and `tr` and mawk pass the byte through. So `today` in `tamed-notes` fills in `Templates/Daily.md` under `LC_ALL=C`, and `TestDailyNoteFromATemplateWithALatin1Byte` in `tests/scenarios/test_notes.py` fails without it on macOS alone; `format_text` in `share/lib/tmux.sh`, which doubles the `#` of every tool's message, runs its `sed` under it too (hard-won fact 35); and the stages that carry project and note names to `fzf`, the `tr` of `project_roots` and the `sed` of `project_folders`, the `cut` and `tr` of the notes finder and the `awk` of the switcher's `choices`, run under it, since a project folder or note whose path held such a byte, as on a share from Linux, hid itself and every name listed after it. APFS refuses such a name and Linux's tools pass the byte, so no scenario fails without these; the boundary tests check them (Other test kinds)
- Every shell file passes `shellcheck -x` and is formatted exactly as `shfmt -i 4 -ln posix` wants (4-space indent, `case` labels not indented)

### 4. NO HARD-CODED INSTALL PATHS
- `tamed.tmux` finds its own folder and calls `scripts/tamed` from there, for example through a global option that `run-shell` expands
- `scripts/tamed` calls itself back through `$0`, so a link in `~/.local/bin` keeps working across upgrades
- Nothing in the repository names a home folder, a user, a machine, an employer, an internal tool or a private host

### 5. THE CONTRACT NEVER CHANGES WITHOUT A COMPATIBILITY PATH
Other tools read tamed's state, and containers built from other projects drive it through the title protocol. The contract is:
- the commands and their arguments: `waiting [label]`, `asking <label> <depth> <pattern>`, `working`, `ready [label]`, `clear`, `watch [session]`, `check [session]`, `observe <value>`, `next <client>`, `sessions <client>`
- the title protocol: a pane title of `tamed waiting <label>`, `tamed working` or `tamed clear` runs that command for the pane, and `tamed resume <agent> <id>` records a conversation held elsewhere in `@agent_remote_resume`, which only this prefix does. The old prefix, `tmux-agent-status waiting <label>`, `tmux-agent-status working` and `tmux-agent-status clear`, stays accepted with no end date
- the `@agent_*` pane options and the `@agent_*` global formats, under their current names
- the old command names `tmux-agent-status` and `tmux-agent-status-claude`, which keep working through links for one release

Change any of these only with a path that keeps existing users working: accept the old form next to the new one, migrate state, note the deprecation in `CHANGELOG.md`, and add a contract test for both forms.

### 6. NEVER SPLIT OR REORDER THE LOCK SEQUENCES
- tmux runs a `\;` command sequence until the first command fails
- `set-option -o` fails when the option is already set; `show-options -v` fails when it is unset; `show-environment` fails when the variable is unset
- `scripts/tamed` puts one of them first in a sequence so that the rest of the sequence runs at most once, even when several `observe` jobs act on the same pane, or several `check` jobs on the same session, at the same time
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

How it works, what was learnt the hard way and how the tests are built live in `.claude/rules/`, one file per topic. Claude Code loads a file by itself when you read or change a file that its `paths` name. When you plan, review or answer without opening those files, read the ones the change touches first.

| File in `.claude/rules/` | Holds |
| --- | --- |
| `core.md` | State per pane, the commands, what `observe` acts on, the settings the plugin applies, loading, sleep handling |
| `claude-code-adapter.md` | The Claude Code adapter: its hooks, its wrapper and its install command, and hard-won facts 5, 6, 17 and 40 |
| `facts-tmux.md` | Hard-won facts 1 to 4, 7 to 16, 18, 19, 21, 22, 27, 33 to 37 and 41: locks, process names, redraws, hooks, messages, grouped sessions, background jobs |
| `facts-menus-and-popups.md` | Hard-won facts 20, 23, 24, 28, 29 and 39: menu widths, key bindings, keys typed before a menu or popup opens |
| `facts-finders-and-workspaces.md` | Hard-won facts 25, 26, 30, 31, 32 and 38: the pane search, following links and paths, saved workspaces |
| `options.md` | Every `@tamed_*` option |
| `limitations.md` | Known limitations, which the README documents too |
| `testing.md` | The test framework, naming, scenarios, the fake agent and the stubs, reading outcomes, coverage, other test kinds |

- The facts keep their numbers, and every file cites them by number; `grep -rn -F '**20. ' .claude/rules` finds fact 20
- What a change teaches goes into the file of its topic, a new fact with the next free number, never into this file, which every session loads in full
- Keep each of these files, and this one, under 40,000 characters, where Claude Code starts to warn about its size; split a file by topic before it gets there

## Layout

| Path | Purpose |
| --- | --- |
| `tamed.tmux` | Entry point. TPM runs it, or `run-shell <dir>/tamed.tmux` does. Checks the version, reads the options, sources `share/tamed.conf`, adds to the formats, starts `watch`, binds the keys |
| `scripts/tamed` | The core command with all subcommands |
| `scripts/tamed-claude` | The Claude Code hook wrapper and its `install` command |
| `share/tamed.conf` | The `@agent_*` formats and the hooks, sourced by `tamed.tmux` |
| `share/claude-code-hooks.jq` | Merges tamed's hooks into Claude Code's `settings.json` |
| `scripts/tamed-<tool>` | The tools, `palette`, `search`, `switch`, `bookmarks`, `notes`, `follow`, `workspaces` and `macos`: one command each, with `load` and the actions its keys run. `tamed-workspaces load` also sets its autosave hooks at index 43, beside the core's at 42, nine that save on every event, `window-renamed`, which saves on every rename but tmux's own to and from `[tmux]`, and `after-set-option` and `after-resize-pane`, which save only for a bookmark, a new conversation and `-Z` (hard-won fact 34), and with `@tamed_workspaces` `off` unsets those it set before, leaving any other hook at 43, and restarts an agent with what `tamed-<agent> resume <id>` prints, so the tool names no agent. `tamed-notes load` and `tamed-follow load` each set the editors' fit hooks at index 44 on `window-resized` and `window-unzoomed` (hard-won fact 29) |
| `share/lib/*.sh` | Functions the tools share, `tmux.sh` first; a tool sources each by the literal path `${0%/*}/../share/lib/<module>.sh`, which `shellcheck -x` follows through `source-path=SCRIPTDIR` in `.shellcheckrc`. A module holds functions only and sources no other module; it may call the functions of the modules its tools source before it, as `projects.sh` calls `setting` from `tmux.sh` and `expanded` from `paths.sh` |
| `tests/` | pytest suite: scenarios, contracts, boundaries, coverage, the hook filter's properties; `tests/support/` holds the helpers, the fake agent and the stubs |
| `bin/` | Development scripts: `test` (the one quality gate), `create-image`, `setup-image-requirements`, `run-local` |
| `*.sh` | Run the development scripts in the builder image: `test.sh`, `build.sh`, `push.sh`, `create-latest.sh` |
| `infrastructure/` | Packer templates and Ansible playbooks and roles for the builder and development images |
| `Vagrantfile` | The development box, Vagrant's docker provider, ssh on port 2327 only |
| `.claude/` | This file, the rules by topic (`rules/`) and the project skills (`skills/README.md`) |
| `.github/workflows/` | `test.yml`, `builder.yml`, `development.yml` |
| `tox.ini`, `requirements.txt` | The Python test tools; there is no Python package to build |
| `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` | Documentation and the MIT licence |

The commands live in `scripts/`, as in most TPM plugins, so a user who puts them on `PATH` does not get `bin/test` with them.

The four imported files moved with their history: `tmux-agent-status` to `scripts/tamed`, `tmux-agent-status-claude` to `scripts/tamed-claude`, `claude-code-hooks.jq` to `share/claude-code-hooks.jq` and `tmux-agent-status.conf` to `share/tamed.conf`. The configuration as it was imported stays in `tests/support/previous/tmux-agent-status.conf` for the upgrade scenarios. Tests reach the plugin's files only through `tests/support/plugin.py`, the one place that changes with the layout.

## Development Workflow

### Before Starting Work
1. Specify before building: a new feature first gets `.specs/<feature>/SPEC.md` through `/specify <feature-description>` and `.specs/<feature>/PLAN.md` through `/plan <feature>`
2. Read `scripts/tamed`, `tamed.tmux` and `share/tamed.conf` in full before changing behaviour
3. Find the scenario class the change belongs to, and the existing files to edit rather than new ones to create

### During Development
1. Write the failing scenario test first (`test-driven-development`)
2. Implement in POSIX sh, one `tmux` call per state change, lock first
3. Keep the core agent-free; put agent knowledge in the adapter
4. Give every new command, observe value, option and hook event a test, every new command, option, format and pane option a row in the README's tables, and every new hook event a row in the table of its adapter's document; the coverage and documentation tests read them from the source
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
7. **Redraw storms**: every `set-option` redraws every client; update marks and titles only when their value changes. `@tamed_redraw` is the exception: its hooks write the same value on purpose, once per event, to redraw the clients that event leaves stale (hard-won fact 22), so do not skip that write when the value is unchanged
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
- [ ] The README's tables of commands, options, formats and pane options, and the table of hook events in each adapter's document, match the source
