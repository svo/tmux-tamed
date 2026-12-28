# Plan: tools

## Implementation Strategy

Each helper of svo/my-macos-setup becomes a command under `scripts/`, ported from the setup's `main` at the merge of svo/my-macos-setup#11 (fe76a48), which also holds #10's Vagrant restores. The port keeps each helper's behaviour and changes only what the spec lists. A tool's code moves into the shared modules where another tool needs the same thing, and stays in the tool otherwise. The core, `share/tamed.conf` and `share/claude-code-hooks.jq` do not change.

Every tool has the same shape:

```sh
#!/bin/sh

[ -n "$TMUX" ] || exit 0

. "${0%/*}/../share/lib/tmux.sh"

case $1 in
load) ... ;;
<action>) ... ;;
*) exit 1 ;;
esac
```

Only `tamed-workspaces` and `tamed-macos` put the module first and handle one action before the check, `connect` and `option-as-meta`, which a restored pane or a person runs and which print.

- Modules are sourced with the literal `"${0%/*}/../share/lib/<module>.sh"`, which `shellcheck -x` follows once `.shellcheckrc` holds `source-path=SCRIPTDIR`. A path held in a variable is not followed, so a module never sources another module; each tool names every module it uses, which also keeps each tool's dependencies in plain sight. Modules hold functions and no state, so that no variable crosses a file and `shellcheck` never meets a variable it cannot see assigned
- Modules start with `#!/bin/sh` and are executable, so the boundary checks, `shellcheck` and `shfmt` hold them as they hold the commands
- `load` binds through one function of the tmux module, `bind_tool_key <table> <key> <note> <tool> <helper> <command...>`. An empty key binds nothing. A key that `list-keys -T <table> <key>` shows bound to a command naming neither `tamed-<tool>` nor the helper it replaces keeps its binding. Otherwise the key is bound with `-N <note>`, its command calling `#{q;d:@tamed_command}/tamed-<tool>` and passing the key through `literal` (hard-won fact 10). tmux's message for a key it does not know reaches `tamed.tmux` as it does for `@tamed_menu_key`. The `Any` keys of the tables that pass on or drop the keys typed before a popup or a menu opens are bound without that check, the menus' through `hold_keys` (hard-won facts 24 and 28)
- `tamed.tmux` keeps a list of tools after its last binding: `for tool in palette search switch bookmarks notes follow workspaces macos`, then `"$root/scripts/tamed-$tool" load || exit_status=1`; each tool's `load` starts with `switched_on @tamed_<tool>` and exits 0 when it is off, the bookmarks first unsetting the tree prefixes that name their flags, the workspaces their autosave hooks, and the macOS tool ending its watcher and unsetting `@tamed_macos_watch`. `@tamed_command` is set by then, though bindings read it only when a key runs
- Long-running work starts as a tmux job, `run-shell -b`, never as a child of `load`, so that `run-shell` for `tamed.tmux` does not wait for it (hard-won fact 13): the Documents watcher and the autosave hooks
- The palette's, the pane search's, the switcher's and the notes finder's keys open their popups from the binding, with `display-popup -E` in a `run-shell -C` whose command names `#{q;d:@tamed_command}/tamed-<tool>`, so that the keys typed after the key reach the popup; once it closes, the binding puts the client in the tool's key table `tamed-<tool>-type-ahead`, whose `Any` drops the keys sent together with the key, and a `run-shell -bC` puts it back in `root` (hard-won fact 28). Their `open` actions, and the notes finder's `find`, which the bindings of 0.4.0 run until tamed loads again, open the popup from the script. The notes finder opens the chosen note in a floating pane, not a popup, before its popup closes (hard-won fact 29)
- Portable forms for what the helpers did the BSD way: a file's modification time through `stat -c %Y`, falling back to `stat -f %m` when that fails, and a saved time shown through `date -d @<seconds>` when `date --version` answers, as only GNU's does, and through `date -r <seconds>` otherwise, both by trying a command, as `announce` and `woke` look for theirs
- Web links and other files open with `xdg-open` when `command -v` finds it and `open` otherwise, since on Debian `open` can be `openvt`

Files created, all needed because each is a new command, module or tool test: `scripts/tamed-palette`, `scripts/tamed-search`, `scripts/tamed-switch`, `scripts/tamed-bookmarks`, `scripts/tamed-notes`, `scripts/tamed-follow`, `scripts/tamed-workspaces`, `scripts/tamed-macos`; `share/lib/tmux.sh`, `share/lib/paths.sh`, `share/lib/projects.sh`, `share/lib/editor.sh`, `share/lib/notes.sh`, `share/lib/opener.sh`; `tests/scenarios/test_tools.py` and one `tests/scenarios/test_<tool>.py` per tool; `tests/support/stubs/xdg-open`, `open`, `tccutil`, `defaults`; the Ansible roles `fzf` and `ripgrep`. Files edited: `tamed.tmux`, `scripts/tamed-claude`, `.shellcheckrc`, `tests/support/plugin.py`, `tests/support/source.py`, `tests/support/screen.py`, `tests/test_boundaries.py`, `tests/test_coverage.py`, `tests/conftest.py`, the playbooks, `.github/workflows/test.yml`, `README.md`, `CHANGELOG.md`, `.claude/CLAUDE.md`.

Hard-won facts it leans on:

- 4: every `set-option` redraws every client, so `load` writes an option only when its value changes, apart from the bookmarks' three flags, which it writes in one call on every load, and the bookmark migration runs once
- 9: the workspace hooks take index 43, tamed's take 42, so neither replaces the other, and the helper's hooks at 43 are replaced in place
- 10: every key and every text from the user goes through `literal`
- 13: background work runs as a tmux job
- 14: bindings and menu rows name `@tamed_command` and hold no path, the `#` in front of it doubled once for each expansion it passes before the `run-shell` that expands it, as the menus' `##` and `####` are; a script that opens a popup or a pane hands it a tool's path as an argument of its own, and a restore types `tamed-workspaces connect` into a pane quoted for `sh`
- 15: no tool hands `source-file` a path

## Changes by Part

### Scenario tests (`tests/`)

Support:

- `tests/support/plugin.py`: `TOOLS`, the tools' names in the order `tamed.tmux` loads them; `tool_path(name)`; `tool_names(names)`, the tracked files under `scripts/` that are listed tools; `wrapper_names` leaves the listed tools out; `LIB_FOLDER`; `plugin_files` already covers `share/lib/`
- `tests/support/source.py`: `actions(path)`, the `case $1 in` labels of any script, which `commands()` uses for the core; `tool_actions()`, each tool's actions as `<tool>_<action>`, a hyphen read as `_`; `OPTION_FILES` gains the tools and the modules
- `tests/support/screen.py`: waits for a popup's text and types into it through `send`, which it already has
- `tests/conftest.py`: a marker `server_stubs(folder)` that puts one more folder of stubs first on the server's `PATH`, for the stubs no other class should meet, such as an `ls` that reports a blocked Documents folder
- Stubs: `xdg-open` and `open` append their arguments to the file `FAKE_OPENED_FILE` names, which every `TmuxServer` points into its work folder; `tccutil` records its arguments the same way; `defaults` keeps Terminal's preferences in a plist in the work folder, through the real `plutil` on macOS
- A fake editor that records its arguments, for notes and follow
- fzf runs for real inside the popups the screen shows; the scenarios wait for its prompt before they type. The notes finder takes keys while its list loads: an Enter that matches nothing yet sets its border label to `pending`, and its `load` event then accepts the match or prints the query, so a scenario need not wait for the list

Boundaries (`tests/test_boundaries.py`):

- The wrapper check reads `TOOLS`: every tracked file under `scripts/` is the core, a listed adapter's wrapper or a listed tool, and every listed tool is tracked. A made-up tool, built in a temporary folder as the made-up adapter is, is reported when unlisted and when untracked
- The check that the core names no agent reads the tools and the modules too
- `INSTALL_PATHS` becomes `.local/bin`, `.tmux/` and `/usr/local/`: `~/` stops counting, since a tool turns an option's `~/` into `$HOME/`, and `.local/` stops counting, since the workspaces keep their files under the XDG defaults `$HOME/.local/share` and `$HOME/.local/state`. The made-up wrapper's line becomes `ls ~/.local/bin`, so its test still finds an install path
- The README's options table must name the new options, which `OPTION_FILES` now reads

Coverage (`tests/test_coverage.py`): a kind `tool-action` with every `<tool>_<action>`, named by a test as an option is, between underscores, as in `test_should_open_the_popup_when_palette_open_runs`.

Scenarios, one module per tool and one for loading, each class acting once in a class-scoped fixture:

- `tests/scenarios/test_tools.py`: every tool's keys with their notes after a plain load; `@tamed_<tool> off` binding and hooking nothing; a key option set to another key and to empty; a key the user bound before the load keeping its binding; a key bound to the helper's command taken over; a key tmux does not know failing only its binding and the exit status; a second load leaving one binding and one hook each; the linked plugin folder with quotes, a hash, a dollar, a backslash and glob characters, one key per tool pressed through it; a tool run outside tmux, and an action it does not know; a tool whose `fzf` or `rg` is missing, through `server_without`
- One module per tool for the behaviours its pull request adds to the spec, with the changes the spec lists
- Existing scenarios load the tools, as a user's tmux does. Any that reads a whole key table or hook list reads tamed's own entries instead

### Core command (`scripts/tamed`)

No change.

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`)

- `resume <id>`, handled before the wrapper reads its standard input: prints `claude --resume <id>` for an id of letters, digits, `-` and `_` that starts with a letter or a digit, at most 128 characters, and exits 1, printing nothing, for any other
- A contract test in `tests/contracts/test_claude_code.py` for both outcomes, and one that the printed command is the one `tests/support/claude_code.py` names
- The hook filter does not change

### Plugin entry point (`tamed.tmux`)

- The list of tools and their switches `@tamed_palette`, `@tamed_search`, `@tamed_switch`, `@tamed_bookmarks`, `@tamed_notes`, `@tamed_follow`, `@tamed_workspaces`, `@tamed_macos`, on unless `off`
- Every other option is read by the tool that uses it, with its default, when it loads or when a key runs:

| Option | Default |
| --- | --- |
| `@tamed_palette_key` | `P` |
| `@tamed_search_key` | `F` |
| `@tamed_switch_key` | `O` |
| `@tamed_bookmarks_toggle_key`, `@tamed_bookmarks_menu_key` | `B`, `b` |
| `@tamed_notes_daily_key`, `@tamed_notes_find_key`, `@tamed_notes_clip_key` | `N`, `J`, `C` in `copy-mode-vi` |
| `@tamed_follow_key`, `@tamed_follow_click_key` | `O` in `copy-mode-vi`, `MouseUp1Pane` in the root table |
| `@tamed_workspaces_key` | `W` |
| `@tamed_notes_dir` | `~/Notes` |
| `@tamed_notes_history` | on |
| `@tamed_project_roots` | empty; folders separated by `:`, as the setup writes them |
| `@tamed_project_skip` | empty; paths the notes' project search leaves out |
| `@tamed_bookmark_pane_flag`, `@tamed_bookmark_window_flag`, `@tamed_bookmark_session_flag` | written by `tamed-bookmarks load`: `★ ` for a bookmarked pane, and for its window and session |

- The state the helpers kept in options of their own moves under `@tamed_<tool>_`: `@follow_link`, `@workspace_name` and `@workspace_current`, and `@documents_access_watch`, which becomes `@tamed_macos_watch`. `@follow_line` and `@workspace_saving` have none: `O` reads the text under the cursor from two selections that tmux hands to jobs (hard-won fact 30), and the autosave's lock is the folder `workspace.lock`, or `workspace-<socket>.lock`, beside its file, since a change of any user option cuts a selection of whole lines (hard-won fact 31). The README lists `@tamed_follow_link`, `@tamed_workspaces_name` and `@tamed_macos_watch` as not meant to be set, as `@tamed_redraw` is, and `@tamed_workspaces_current` as the name the save prompt starts with
- `tamed-bookmarks load` sets `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix` to the bookmark flags where each is unset or names exactly the helper's flag, such as `#{E:@bookmark_pane_flag}`, so the trees show the stars and any other prefix the user set stays; with the bookmarks `off` it unsets, in one `tmux` call, each that names exactly its own flag, such as `#{E:@tamed_bookmark_pane_flag}`

### Contract and compatibility

The contract only grows: new commands, new options and the adapters' optional `resume`. The tools replace the setup's helpers, so their compatibility paths are:

- Keys bound to the helpers' commands are taken over by the tools, and the workspace hooks replace the helper's at index 43
- `load` of bookmarks copies every pane's `@bookmark` to `@tamed_bookmark` and unsets `@bookmark`, once, in one `tmux` call per pane that has one; a saved workspace's bookmark column restores as `@tamed_bookmark`
- notes commit to a repository marked by `tamed-notes.commit` or by the helper's `tmux-notes.commit`
- `tamed-macos load`, with the tool on, and its watcher's first look unset the helper's `@documents_access_watch` when it is set, so that the helper's watcher ends at its next look and tamed's replaces it
- workspaces read the files the helper wrote, with or without #10's column for a remote conversation, under the same header, and keep writing that header
- A `CHANGELOG.md` entry names each migration, and each has a scenario for the helper's form beside the tool's

### Documentation

- README: a Tools section under Options, after Keys, with one part per tool, its keys and what it does; how to turn a tool off; the new rows of the options table; the adapters' `resume` under For Adapters and Other Tools; Requirements naming `fzf`, `ripgrep` and `git` for the tools that use them; the tools' limitations under Known Limitations, among them that a plain click on a link with `@tamed_follow_click_key` opens a target the text may not show
- `CHANGELOG.md`, Unreleased: an Added entry per tool, and Changed for the install-path check
- `.claude/CLAUDE.md`: non-negotiable 3 names the tools and the modules; the layout table; how a tool loads, binds and sources modules; the options table; the boundary checks

## Task List

Each pull request ends with `./test.sh` and `bin/test` on macOS passing. Within one, each task starts with failing tests and ends green.

Pull request 1, the images:

1. [ ] roles `fzf`, a pinned release with its checksums per architecture as the `yq` role pins its own, and `ripgrep`, Debian's package, which has `--field-match-separator`; both playbooks list them; the macOS job installs `fzf ripgrep` with Homebrew; README's Prerequisites. The linux job rebuilds the builder within the pull request

Pull request 2, the mechanism, palette and search:

2. [ ] test support: `TOOLS` with a made-up tool, `tool_names`, the wrapper check and its tests for a made-up tool, the agent check over tools and modules, `INSTALL_PATHS`, `actions`, `tool_actions` and the `tool-action` coverage kind, each with the failing test that asks for it
3. [ ] `share/lib/tmux.sh` and `.shellcheckrc`'s `source-path`: `literal`, `format_text`, `shell_quoted`, `setting`, `say`, `needs` and `bind_tool_key`, driven by `tests/scenarios/test_tools.py` through palette, the smallest tool
4. [ ] the loader in `tamed.tmux`, with the remaining classes of `test_tools.py`
5. [ ] `tamed-palette`: failing scenarios for its behaviours, then the port
6. [ ] `tamed-search`: the same
7. [ ] the whole suite with every tool loaded, adjusting the scenarios that read whole tables; README, `CHANGELOG.md`, `.claude/CLAUDE.md`

Pull request 3, switch and bookmarks:

8. [ ] `share/lib/paths.sh` and `share/lib/projects.sh`, then `tamed-switch` with `@tamed_project_roots`, empty and set
9. [ ] `tamed-bookmarks`: the toggle, the menu, the flags in the trees, and the migration from `@bookmark`

Pull request 4, notes and follow:

10. [ ] `share/lib/editor.sh` and `share/lib/notes.sh`, then `tamed-notes`: daily, clip, the finder with Option-Enter and Ctrl-T, `@tamed_project_skip`, the history created only in a new folder, `@tamed_notes_history off`, the helper's marker, the portable modification time
11. [ ] `share/lib/opener.sh`, then `tamed-follow`: each kind of target in its order, `xdg-open` before `open`, a wikilink's note recorded, the click

Pull request 5, workspaces:

12. [ ] `resume` in `scripts/tamed-claude`, with its contract tests
13. [ ] `tamed-workspaces`: save, autosave through the hooks at 43, restore, the menu, an agent restarted through its adapter, one without an adapter left out, a remote conversation through the Vagrant connector with a stub `vagrant`, the helper's files, the portable time

Pull request 6, macos:

14. [ ] `tamed-macos`: the watcher only where `tccutil` is found, looking only while a pane's folder is inside Documents, one reset per block, one watcher per server; `option-as-meta` against the stub `defaults`, on the macOS job, and its message on Linux

Pull request 7, the release, asked for first:

15. [ ] `CHANGELOG.md`'s release section and the tag, then the setup's pull request: tamed's new version, the tools' options in place of the helpers' (`@tamed_project_roots`, `@tamed_project_skip '.claude/skills'`, `@tamed_notes_dir`), `tamed-macos option-as-meta` in place of its own script, and the helpers, their `.conf` files and the notes' `git init` removed

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class, under a temporary `TMUX_TMPDIR`, killed afterwards; popups read through the second server
- Asynchronous work, the popups, fzf's loading, the hooks and the watcher, is awaited with `wait_until` and a deadline; the watcher's interval is an argument of `watch` that the scenarios shorten
- Nothing reads or writes the user's notes, preferences or Documents folder: every path is under the fake home, and the macOS commands are stubs
- Tests pass under `--random-order --random-order-bucket=class`; no test depends on another
- Verify with `./test.sh` (not pytest, not tox alone), and `bin/test` on macOS for `open`, `stat -f`, `date -r`, `tccutil` and `plutil`

## Risks and Mitigations

- Risk: a bashism works on macOS and fails under dash → Mitigation: `./test.sh` runs the suite in the builder image
- Risk: a scenario depends on timing, above all fzf in a popup → Mitigation: `wait_until` on the screen's text and fzf's `load` event, never a sleep that stands for loading
- Risk: a function exceeds xenon grade A → Mitigation: extract well-named helpers
- Risk: eight `load`s slow every server start, the user's and every scenario's → Mitigation: none yet. Each `load` asks tmux about each of its keys with its own `list-keys -T <table> <key>` and binds each key in a call of its own, and `setting` reads each option with one or two `show-options` calls. Measured on a Mac, a fresh server's load takes about 0.3 to 0.4 s with every tool `off` and 0.6 to 0.7 s with all of them on, so the tools add about 250 to 300 ms to each load. Reading each key table and the options once and binding each tool's keys in one call would cut that; it waits until the cost matters
- Risk: on by default, a tool takes a key the user bound → Mitigation: `bind_tool_key` leaves any key bound to something else, with its scenario
- Risk: `shellcheck` stops following a module that a variable names → Mitigation: the literal source line and `source-path=SCRIPTDIR`, checked by `bin/test`'s `shellcheck -x`
- Risk: fzf's actions differ between the pinned release and Homebrew's newer one → Mitigation: the tools use only actions the pinned release has, and the macOS job runs the same scenarios on Homebrew's
- Risk: the Documents watcher makes macOS ask for access on a Mac whose user never works there → Mitigation: it looks only while a pane's current folder is inside Documents
- Risk: a click opens a link whose target the text hides → Mitigation: only the kinds the helper opens are opened, and the README says so; `@tamed_follow_click_key` empty turns the click off
