# Changelog

All notable changes to tamed are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- tamed loads tools, each a command of its own under `scripts/` that binds its own key, on unless its option is `off`. The first two come from a setup that installed them as separate scripts: a command palette on `prefix P` (`tamed-palette`, `@tamed_palette`, `@tamed_palette_key`), which lists the key bindings by their notes and runs the chosen one, and a pane search on `prefix F` (`tamed-search`, `@tamed_search`, `@tamed_search_key`), which searches the text of every pane with a preview and goes to the chosen line in copy mode. Both need `fzf` 0.60 or later and say so when it is missing. A tool never takes a key that something else holds, except a key bound to the script it replaces, so a setup that bound `tmux-palette` or `tmux-search` hands its key over when tamed loads. The tools share their tmux helpers through `share/lib/tmux.sh`
- A switcher on `prefix O` (`tamed-switch`, `@tamed_switch`, `@tamed_switch_key`) lists the other sessions with their agents' states, and the projects under the folders `@tamed_project_roots` names, and switches to the chosen session or creates one for the project. `@tamed_project_roots` is empty by default, so it lists only sessions until it is set; the setup script it replaces looked in a fixed folder
- Bookmarks (`tamed-bookmarks`, `@tamed_bookmarks`): `prefix B` (`@tamed_bookmarks_toggle_key`) bookmarks the active pane, or removes its bookmark, and `prefix b` (`@tamed_bookmarks_menu_key`) opens a menu of the bookmarked panes over the window tree. The bookmark is the pane option `@tamed_bookmark`, and the formats `@tamed_bookmark_pane_flag`, `@tamed_bookmark_window_flag` and `@tamed_bookmark_session_flag` show it as `★ `

### Changed

- `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix` default to the bookmark flags while the bookmarks are on, so the trees show bookmarks. A prefix you set stays, except one set to exactly the old `#{E:@bookmark_pane_flag}`, `#{E:@bookmark_window_flag}` or `#{E:@bookmark_session_flag}`, as the README advised in 0.2.0, which tamed replaces with its own flag; the bookmarks that the setup script `tmux-bookmark` kept in `@bookmark` move to `@tamed_bookmark` when tamed loads, so they keep their stars

## [0.3.0] - 2026-12-25

### Added

- A pane title of `tamed resume <agent> <id>` records the conversation of an agent that does not run on the host, such as one in a container, in the new pane option `@agent_remote_resume`, so that a tool that restores a workspace can resume it where it runs. The id has an option of its own because tools written for `@agent_resume` would resume it on the host. An earlier tamed ignores the title, so a container can send it to any version, and the titles that exist do not change

### Deprecated

- The command names `tmux-agent-status` and `tmux-agent-status-claude` still work through links in this release, although 0.2.0 said they would go after it. Nothing in this release changes them

### Fixed

- A `waiting` or `working` title now drops the pane's `@agent_resume`. An agent in a container marks its pane through titles, which carry no session id, so when an agent had run on the host in the same pane before, the pane was marked again beside the host agent's old conversation, and a tool that resumes the marked panes, as the README describes, started that conversation, or failed to, in place of the container's. `@agent_resume` still stays on the pane after its agent has gone, until such a title arrives, and an agent on the host that runs its hooks through `tamed-claude` keeps it as before

## [0.2.0] - 2026-12-22

### Changed

- The README's steps for upgrading from `tmux-agent-status` say how to keep the flags that the old tree format showed in front of each pane, window and session: set `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix` to `#{E:@bookmark_pane_flag}`, `#{E:@bookmark_window_flag}` and `#{E:@bookmark_session_flag}`. In 0.1.0 only this file said that the tree format had stopped reading those flags, so an upgrade that followed the README's steps lost them from the trees
- The README's row for `@agent_resume` says that the option stays on the pane after the agent has gone, so a tool that should resume only the agents still running checks `@agent_waiting`, `@agent_working` or `@agent_suspended` as well
- The waiting message ends in ` (+<n> waiting)` when other agents are waiting too, counting each of them once however many sessions show its pane. tmux shows one message at a time, so when agents start waiting close together each message replaces the one before and only the last could be read, while it covered the status line, which names the sessions of the others, or counts them on a client narrower than 100 columns; the count now says that more are waiting. The README no longer says that every message shows for five seconds: it says that only the last message of a burst can be read, that a narrow client cuts the end of a message, the count first, and that tmux's message log (`prefix ~`) keeps the recent ones in full
- A session where one agent waits while another works now shows in every first view that work is still running there, as far as the client's width allows. In the trees on `prefix s` and `prefix w`, its row lists the working agents after the waiting ones, as in `mix: 1 windows (Alpha waiting 0m) (Ask waiting 0m) (Kilo working 0m)`, and so does the row of a window that holds both, after the window's flags; a window whose agents all work shows as before, so a window with one working agent does not show its title twice. In the sessions menu, the note of a session with a waiting agent counts its working agents, as in `mix  (Alpha waiting 0m +1, 1 working)`, whenever the row has room for the count: the count gives way before the agent's title and is left out whole, so no row shows less than before. On an 80-column client that room is rare: the working agents come last in a tree's row, which the client's right edge cuts, and the menu has room for the count only beside a very short session name and title, and never on the row of a session that a client is attached to, the client's own included. The session stays orange, sorts among the waiting sessions and leads to its longest waiting agent. `@agent_session_tree_format` keeps its name and shows the working agents in those rows; `@agent_tree_waiting`, `@agent_tree_working` and `@agent_tree_state` do not change
- On a client narrower than 100 columns, tamed's part of the status line counts the agents instead of naming their sessions, as in ` 3 waiting ` in black on orange followed by `2 working`. tmux gives `status-left` and `status-right` their room before the window list, and tamed raises `status-right-length` to 120, so with a few sessions waiting their names cut the window list on a client of about 120 columns or less and left none of it at 80. With tmux's default `status-right`, a short pane title and three sessions waiting, the counts keep the whole window list down to 80 columns. Each client gets the form for its own width, and the limit is fixed. The new formats `@agent_waiting_count`, which counts the waiting agents as `@agent_working_count` counts the working ones, and `@agent_status_right_compact` hold the counts; `@agent_status_right` still names every session, for tools that read it. The README shows how to keep the names, with tamed's part on a second status line, and how to keep the whole window list beside them from 100 columns up, with a shorter `status-right-length`. A server that already runs tamed, or still has the `status-right` of tmux-agent-status, keeps the names at every width after a reload, since tamed leaves a `status-right` that already names `@agent_status_right` or `@agent_session_waiting` alone, as it leaves a part you placed yourself. It picks the counts up when it restarts, or with a reload when `status-right` is set again before tamed loads, as it is when your configuration sets it, or when you run `tmux set -gu status-right` first
- The Claude Code hook for permission requests looks for `esc to interrupt` in the last 3 lines of the pane instead of the last 2. Claude Code can show two lines under its footer, such as a notice about the weekly usage limit and the `Debug` marker of `--debug`, and with them an approval went unseen, so the pane showed waiting through the whole approved tool run. Run `tamed-claude install` again to update the hook in Claude Code's settings; until then the installed hook keeps looking at 2 lines
- `prefix a` and a pick from the sessions menu keep a zoomed window zoomed, as tmux's own trees do: going to an agent hidden behind the zoom moves the zoom onto it, and going to the zoomed pane keeps it. They used to unzoom a window zoomed on another pane, so it showed all its panes again
- A turn of Claude Code that ends while a background subagent or workflow is running leaves the pane working instead of marking it waiting, unless a question or a permission request is still open, so the bell rings once, when Claude Code has reported the work, and not also when it handed the work off. A turn that ends with only background shells or monitors running still marks the pane waiting, since tamed cannot tell a build from a server that never ends. Hooks installed by 0.1.0 need no new install for this change

### Deprecated

- The command names `tmux-agent-status` and `tmux-agent-status-claude` keep working through links in this release too, and go after it. 0.1.0 said they would go after 0.1.0; they stay one more release so that a setup that moves to tamed at this release still has a release in which both names work

### Fixed

- Every client now shows at once a change that tamed does not write itself: a session that is killed or renamed, an agent that exits, an agent's pane killed with `kill-pane`, an agent's window that is killed, an agent's pane or window moved or swapped into another session, and an agent's window linked into another session. A client attached to another session kept naming such a session as waiting, and an open tree kept showing such an agent, until that client's next `status-interval` tick, up to 15 seconds later, or until tamed next wrote an option when `status-interval` is `0`. tamed's hooks for those events now write the option `@tamed_redraw`, which redraws every client, once per event. The README now also says that the sessions menu shows the sessions as they were when it opened, since tmux cannot change an open menu, and which changes tmux fires no hook for, so that other clients still show them only at their next tick: a pane killed with `x` in a tree while other panes stay in its window, the panes `respawn-window -k` kills, and anything a command run inside another hook does
- `prefix a` pressed in a picker now closes it on the way out, along with any picker it was opened over: the trees on `prefix s` and `prefix w`, and tmux's client, buffer and option pickers on `prefix D`, `prefix =` and `prefix C`, together with the zoom the picker added to a split window. The picker stayed open in the pane left behind, its window still zoomed, so coming back found it there. Copy mode and view mode stay open, a zoom set before the picker opened stays, and with no other agent waiting the picker stays open, as before
- The sessions menu and `prefix a` now agree on which agent comes first when agents started waiting in the same second, as several agents ending their turns together or restored sessions starting together do: both take the agent whose pane was created first, the lowest pane number, so `%9` comes before `%10`, and sessions that show the same agent, grouped or through a linked window, come in the order they were created. The menu went to the pane listed last in a session and, across sessions, followed the sessions' ids compared as text, in an order that could differ between macOS and Linux, while `prefix a` compared pane ids as text and put `%10` before `%9`. The README now also says that the status line names the sessions in the order they were created, the same order as the session tree on `prefix s`
- A working agent that has never printed anything now counts as waiting once it has been quiet for `@tamed_quiet` seconds from the start of its work. Its pane had no output time, so it stayed working for ever. Claude Code always draws its screen, so only an agent that never writes to its terminal was affected
- The sessions menu no longer cuts the start of a session's name on a narrow client. A row wider than tmux allows, at 80 columns as soon as an agent had a long title, lost the start of its name and gained a stray `>`. The agent's title is now shortened with `…`, or left out, so that the row fits; the `(attached)` mark and the state give way only when they could not be shown, and the end of a name is cut only when the name alone is wider than the client
- A client whose terminal has stopped reading, such as an ssh session from a laptop that went to sleep, no longer holds tamed up. Its bell was written in the foreground, so the hook announcing a waiting agent hung until its timeout, the clients after it got no message and no bell, and a waiting signal through the title protocol held up the hooks of every tmux event, the other panes' signals among them, until that terminal read again. The bell now waits in the background until the terminal reads
- The waiting message no longer stops the panes of every client from updating: tmux holds a client's panes still while it shows a message, so an agent that started waiting froze every terminal for up to five seconds, or until a key was pressed. The message still closes at the first key press, as every tmux message does
- A tool batch no longer marks the pane working while another agent of the Claude Code session waits on a question or a permission request: a subagent's batch hid the main agent's request and stopped the watcher that sees its approval, and the main agent's batch hid a subagent's request. A subagent whose own request was approved still marks the pane working once its tools have run, and its next request rings again, even when it comes in the same tool batch

## [0.1.0] - 2026-12-15

### Added

- `tamed.tmux`, the entry point that TPM runs, or `run-shell <folder>/tamed.tmux`; it finds its own folder, so the plugin works wherever it is installed
- The options `@tamed_quiet`, `@tamed_next_key`, `@tamed_menu_key`, `@tamed_trees`, `@tamed_status` and `@tamed_window_names`, whose defaults keep the earlier behaviour, and `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix` for the trees
- A change to `@tamed_quiet` acts at once, and a key that tmux does not know binds nothing without keeping the rest of tamed from loading
- `@tamed_command`, which holds the absolute path of `scripts/tamed` that the hooks and keys run
- The `@agent_status_right` format, tamed's part of `status-right`, for users who place it themselves
- `tamed-claude install [--remove PATH]... [SETTINGS]`, which merges the Claude Code hooks into `settings.json` without ever leaving it empty; run through a link, it also replaces the hooks of an install through the plugin's folder. It keeps the hooks of the earlier setup, which call `tmux-agent-status-claude`, unless `--remove` names the old core's path as the settings spell it, as in `tamed-claude install --remove ~/.local/bin/tmux-agent-status`; without it, both sets of hooks run on every event
- The hook filter, `share/claude-code-hooks.jq`, also removes the hooks of the paths given after `--args`
- The title protocol accepts the prefix `tamed`: `tamed waiting <label>`, `tamed working` and `tamed clear`
- One message, and nothing else, on a tmux server older than 3.8, shown to the first client that attaches within a minute of loading
- Linux support: where `lsappinfo` or `sysctl` is missing, a client that shows the pane counts as looking at it, and there is no wake to account for

### Changed

- Moving from `tmux-agent-status` takes three steps, given in full in [Upgrading from tmux-agent-status](https://github.com/svo/tmux-tamed/blob/v0.1.0/README.md#upgrading-from-tmux-agent-status): replace its settings in `~/.tmux.conf` by loading tamed, install the Claude Code hooks with `--remove` and the old core's path, and link the old command names to the new commands if anything else still calls them
- The commands are `scripts/tamed` and `scripts/tamed-claude`, from `tmux-agent-status` and `tmux-agent-status-claude`, and the hook filter is `share/claude-code-hooks.jq`
- `tmux-agent-status.conf` is gone: `tamed.tmux`, which TPM or `run-shell` loads, applies its settings, and `share/tamed.conf`, the part `tamed.tmux` sources, is not meant to be sourced on its own
- tamed adds its parts to `status-right` and to both window-status formats instead of replacing them, and only raises `status-right-length`
- The keys are bound only when their options allow it, and turning an option off leaves the user's own bindings and formats as they are
- `@agent_session_tree_format` reads `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix` where it read `@bookmark_pane_flag`, `@bookmark_window_flag` and `@bookmark_session_flag`
- The hooks and keys call the command through `@tamed_command` instead of `~/.local/bin/tmux-agent-status`
- The title prefix `tmux-agent-status` stays accepted next to `tamed`, with no end date
- The hook filter needs jq 1.6 or later, since it reads the paths given after `--args` from `$ARGS.positional`
- The hook filter quotes the wrapper's path for the shell when the path holds a space or another character the shell would split or expand, so that such a path works
- The hook filter stops with an error, and `tamed-claude install` changes nothing, when the settings hold more than one JSON value; it used to keep the first value and drop the rest

### Deprecated

- The command names `tmux-agent-status` and `tmux-agent-status-claude` keep working through links to `scripts/tamed` and `scripts/tamed-claude` for this release, and go after it. tamed makes no links: until they are made, the old names run whatever the earlier setup installed

### Removed

- The cleanup of state left by earlier versions of the setup: marks kept as window options, which `scripts/tamed` moved to their pane; the `@agent_orphans` and `@agent_now` formats and the `window-layout-changed[0]` hook that used them; and the window names kept in `@agent_name` and `@agent_auto`, which loading the configuration restored. No running server held such state any more. A server that still holds some keeps it until it restarts: marks kept as window options show on every pane of their window, a window renamed by such a version keeps that name, and the old `window-layout-changed` hook keeps running `tmux-agent-status clear`. To clear it without a restart, first give each renamed window back the name in its `@agent_name` with `rename-window` and, unless its `@agent_auto` is `off`, unset its `automatic-rename`; then unset the window options with `set-option -wu` and the hook with `set-hook -gu window-layout-changed[0]`

### Fixed

- The subscriptions and the approval watcher run when the core's path holds a `'`, `#`, `$`, `"` or `\`; before, the panes stopped changing state and approvals went unnoticed, with no error
- On Linux, an agent whose command name is longer than 15 characters keeps its marks when it is suspended with Ctrl-Z, instead of losing them
- A label or an `asking` pattern that ends in `;` keeps the `;`, when the pane is marked and when a suspended agent is resumed; tmux read it as the end of its command and dropped it, so messages showed the label without it and the watcher looked for the pattern without it. The sessions menu opens when it lists a session whose name ends in `;` and that has neither a client nor an agent, so that nothing follows the name; before, nothing opened and no error showed

[Unreleased]: https://github.com/svo/tmux-tamed/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/svo/tmux-tamed/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/svo/tmux-tamed/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/svo/tmux-tamed/releases/tag/v0.1.0
