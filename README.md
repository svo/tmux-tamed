# tmux-tamed

**TMUX Agents Marked Everywhere, Dependably**

[![Test](https://github.com/svo/tmux-tamed/actions/workflows/test.yml/badge.svg)](https://github.com/svo/tmux-tamed/actions/workflows/test.yml)
[![Build Builder](https://github.com/svo/tmux-tamed/actions/workflows/builder.yml/badge.svg)](https://github.com/svo/tmux-tamed/actions/workflows/builder.yml)
[![Build Development](https://github.com/svo/tmux-tamed/actions/workflows/development.yml/badge.svg)](https://github.com/svo/tmux-tamed/actions/workflows/development.yml)

tamed marks the panes where coding agents such as Claude Code are working or waiting, and shows the marks in the status line, window names, trees and a sessions menu. It needs tmux 3.8 or later and runs on macOS and Linux.

## What tamed Shows

An agent's pane is either working or waiting for you. The agent's hooks tell tamed which, and tamed notices by itself when a working agent goes quiet, exits or is stopped with Ctrl-Z.

- **Status line**: `status-right` starts with ` waiting: <sessions> ` in black on orange, naming every session with a waiting agent in the order the sessions were created, the same order as the session tree on `prefix s`, followed by `<n> working`. A ` · ` stands between the names, as in ` waiting: api · docs `, so that a session whose name holds a space, such as `api docs`, reads as one session. On a client narrower than 100 columns it counts the agents instead, as in ` 3 waiting ` in black on orange followed by `2 working`, so that the window list keeps its room. It counts them on a wider client too when the names, as the line shows them, would take more than 60 columns, or leave less than 100 columns of the client beside them, so that the working count, your own part, such as the clock, and the window list keep theirs (see [The Status Line on a Narrow Client](#the-status-line-on-a-narrow-client))
- **Window names**: a window with a waiting agent shows ` (<title> waiting...)` after its name, or ` (2 waiting...)` when two of its panes wait. A title longer than 32 columns shows its first 32 and `…`, so that a long title leaves the window's number and name, and `waiting...)`, in the window list
- **Trees** on `prefix s` and `prefix w`: every pane shows its agent's state and age, such as `(waiting 3m)` or `(working 1h05m)`, and `0m` while the time the agent was marked lies ahead of the clock, as after the system clock is set back. Every session lists the titles of its waiting agents, then those of its working ones, as in `mix: 1 windows (Alpha waiting 0m) (Ask waiting 0m) (Kilo working 0m)`, and is orange while an agent in it waits, otherwise green while one works. Every window lists the titles of its waiting agents; a window that also has working agents lists theirs at the end of its row, after its flags, as in `trio (Alpha waiting 0m) (Ask waiting 0m)* (Kilo working 0m)`. A window whose agents all work lists none of them, so that a window with one pane, which already shows that pane's title, does not show it twice. Choosing a session or window line goes where tmux goes, to that session's or window's current pane, not to its agent: choose the agent's pane line, or use `prefix S` or `prefix a`, to reach the agent
- **Sessions menu** on `prefix S`: the sessions with waiting agents first, longest waiting first, then those with working agents, then the rest; picking one closes the tree under the menu and switches to the session, onto the pane of its agent, keeping a zoomed window zoomed, now on that pane, as tmux's own trees do. A row names the session's longest waiting, or working, agent with its age, as the trees show it, and each of the session's other agents has a row of its own beneath it, marked `├`, or `└` for the last, in its state's colours: the waiting agents first, then the working ones, each longest first, so that a session with two agents waiting and two working reads `mix  (Alpha waiting 3m)`, then `├  (Ask waiting 1m)`, `├  (Lima working 5m)` and `└  (Kilo working 2m)`. Picking a row beneath a session goes to that agent's pane. Of agents that started waiting, or working, in the same second, the one whose pane was created first, with the lowest pane number (`%9` before `%10`), counts as the longer waiting or working: its session comes first, its session's row names it and leads to it, and beneath a session it comes first. That is the order the panes were created, which is not necessarily the order the agents' hooks arrived in. Sessions that show the same agent, as grouped sessions and a window linked into several sessions do, come in the order the sessions were created. `(attached)` marks every session a client is showing, as tmux's own session tree does. With tmux's default `status-left`, your own session is the one in brackets at the left of your status line, and the menu opens with its row selected, even while agents wait in other sessions; `g` moves to the top row, the longest waiting, and `prefix a` goes straight to its agent. On a client too short for every row, the rows drop from the bottom, the sessions without agents first, then those with working agents, the rows beneath a session before the session's own, and `All sessions` shows below the last row listed. Each row, a session's or an agent's, fits the client's width: the agent's title is shortened with `…`, or left out, so that the row fits; when the name and state alone are too wide to show, the `(attached)` mark, then the state give way, and the end of a name is cut, with `…`, only when the name alone is wider than the client. A name counts as wide as it shows, so a name of accented letters or wide characters loses its state or its end no sooner than a name of plain letters as wide
- **Next waiting agent** on `prefix a`: goes through the waiting agents in the order they started waiting, skipping the current pane. Agents that started waiting in the same second go in the order their panes were created, lowest pane number first, as in the sessions menu, and not necessarily in the order their hooks arrived in. From a pane that is not waiting it goes to the agent that has waited longest, from a waiting one to the agent that started waiting after it, and from the newest back to the longest waiting. Each press goes one agent further, even when the presses come faster than a move, as when `prefix a` is typed twice in a row: tmux handles a press only once the press before it has moved the client. With no other agent waiting, it says `No other agents waiting` and changes nothing. It closes the pickers left open in the pane it leaves, those opened over one another included, with the zoom they added to a split window: the trees on `prefix s` and `prefix w`, and tmux's client, buffer and option pickers on `prefix D`, `prefix =` and `prefix C`. Copy mode and view mode stay open, since you may be reading back, together with anything opened before them, and a zoom you set before opening a picker stays. The session and window finder that tmux 3.8 opens in a floating pane on `prefix Tab` and `prefix BTab` stays open too; Escape closes it. A zoomed window stays zoomed, as in tmux's own trees: going to an agent hidden behind the zoom moves the zoom onto it, and going to the zoomed pane keeps it
- **Messages and bells**: when an agent's hook says it is waiting, every client shows `<label> waiting: <session> › <window>`, followed by ` › <title>` when the window has more than one pane and, when other agents are waiting too, by ` (+<n> waiting)`, which counts each of them once however many sessions show its pane, and rings its terminal's bell. A message shows for five seconds, until a key is pressed in that client, or until the next message replaces it: tmux shows one message at a time, so when agents start waiting close together each message replaces the one before and only the last can be read. tmux also cuts a message at the client's width, so on a narrow client the count is the first part lost. tmux's message log (`prefix ~`) shows recent messages in full: it keeps the last `message-limit` entries, 1000 by default, and the commands tmux logs there count among them. tamed rings the bell for each agent, though a terminal may merge bells that arrive together. While a message shows it covers the status line, which once the message closes names every session with a waiting agent, or counts the waiting agents on a client narrower than 100 columns and when the names would take more than 60 columns or leave less than 100 beside them; `prefix S` lists the sessions with a waiting agent, window names mark their windows, and `prefix a` goes to each waiting agent in turn. The panes under the message keep updating, and the keys pressed reach the pane. A terminal that has stopped reading, such as an ssh session from a laptop that went to sleep, gets its bell once it reads again and holds up nothing meanwhile. A client that is already looking at the pane gets no bell: it shows the pane's window, the pane is not hidden behind a zoomed pane, and on macOS its terminal is the frontmost application. An agent that has just started, or that went quiet, is marked waiting without a message or a bell. A pane that closes before its message shows, as when a program exits right after setting a `tamed waiting` title, gives no client a message or a bell

## Requirements

- `tmux`: 3.8 or later
- macOS or Linux, with `/bin/sh`, `ps`, `sed`, `awk` and `date` as the system provides them
- `jq`: 1.6 or later, for the Claude Code hooks
- `fzf`: 0.60 or later, for the palette, the pane search, the switcher and the notes finder; without it their keys say `fzf is not installed`
- `ripgrep` (`rg`), for the notes finder; without it its key says `rg is not installed`
- `git`, for the notes' history; without it the notes keep none
- `xdg-open` on Linux, or `open` on macOS, for the links and files that following a link opens outside tmux; without either, following one says `xdg-open is not installed`
- `file`, for following a terminal hyperlink to a picture, a sound, a film or a PDF; without it such a link opens only files of the notes, and says `Not opening the hyperlinked file <path>` for the others
- `vagrant`, only to resume a conversation that an agent held inside a project's Vagrant machine

## Installation

### With TPM

Add tamed to the plugins in `~/.tmux.conf`, with any options before TPM's `run` line:

```
set -g @plugin 'svo/tmux-tamed'
```

Then press `prefix I` to fetch and load it.

### Without TPM

Clone the repository into any folder:

```bash
git clone https://github.com/svo/tmux-tamed ~/.tmux/plugins/tmux-tamed
```

and run its entry point from `~/.tmux.conf`, after any options:

```
run-shell '~/.tmux/plugins/tmux-tamed/tamed.tmux'
```

Keep the single quotes. As it reads the file, tmux puts the home folder in place of a `~` that is not between single quotes, and `run-shell` hands the command to `sh`, which would split the path at a space in the home folder's name, so tamed would not load. Between single quotes the `~` reaches `sh`, which expands it as one word.

tamed finds its own folder, so its hooks and keys work wherever it is. Sourcing `~/.tmux.conf` again adds nothing twice. On a tmux server older than 3.8, tamed changes nothing and shows `tamed needs tmux 3.8 or later, found tmux <version>`. When it loads as the server starts, before any client is attached, the message waits up to a minute for the first client. The version is the running server's, so after upgrading tmux, restart the server with `tmux kill-server` before tamed can load.

### The Claude Code Hooks

```
tamed-claude install [--remove PATH]... [SETTINGS]
```

merges one hook per event, and two for `Notification`, into Claude Code's settings, `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json` unless `SETTINGS` names another file:

```bash
~/.tmux/plugins/tmux-tamed/scripts/tamed-claude install
```

- Other hooks and settings stay as they are. The hooks of an earlier install through the same path are replaced, and so are those of an install through the plugin's folder when you install through a link to it
- A missing file is created, with its folder
- The hooks run the `tamed` next to the path you ran `tamed-claude` as, the name without `-claude`. When that is not an executable file, or is `tamed-claude` itself through a link or a copy, or the name does not end in `-claude`, it changes nothing and exits with an error, since the hooks would fail where nobody sees them
- When the hooks are already there, it says so and leaves the file untouched
- It writes a temporary file next to the settings and moves it into place, keeping the file's mode; when the settings are not valid JSON, hold more than one JSON value, or lie behind more than 40 links, as a loop of links does, it changes nothing and exits with an error. It never leaves the file empty
- `--remove PATH` also removes every hook whose command contains `PATH`, such as the hooks of an earlier name (see [Upgrading from tmux-agent-status](#upgrading-from-tmux-agent-status))

The hooks call `tamed-claude` by the path you ran it as, quoted when that path has spaces or other characters the shell would split or expand. To keep them working when the plugin's folder changes, link both commands into a folder of your own and install through the link; `tamed-claude` runs the `tamed` next to it, and the install replaces the hooks you installed through the plugin's folder:

```bash
ln -s ~/.tmux/plugins/tmux-tamed/scripts/tamed ~/.local/bin/tamed
ln -s ~/.tmux/plugins/tmux-tamed/scripts/tamed-claude ~/.local/bin/tamed-claude
~/.local/bin/tamed-claude install
```

The other way round, an install through the plugin's folder cannot tell which links lead to it, so it keeps the hooks you installed through a link; name the link to replace them:

```bash
~/.tmux/plugins/tmux-tamed/scripts/tamed-claude install --remove ~/.local/bin/tamed
```

| Event | Matcher | Command |
| --- | --- | --- |
| `SessionStart` | `startup\|resume\|clear\|fork` | `ready 'Claude Code'` |
| `UserPromptSubmit` | | `working` |
| `PreToolUse` | `AskUserQuestion\|ExitPlanMode` | `waiting 'Claude Code'` |
| `PermissionRequest` | | `asking 'Claude Code' 3 'esc to interrupt'` |
| `PostToolBatch` | | `working` |
| `Notification` | `permission_prompt` | `asking 'Claude Code' 3 'esc to interrupt'` |
| `Notification` | `idle_prompt\|elicitation_dialog\|elicitation_url_dialog` | `waiting 'Claude Code'` |
| `Stop`, `StopFailure`, `Interrupt` | | `waiting 'Claude Code'` |
| `SessionEnd` | | `clear` |

Claude Code runs no `PermissionRequest` hook for a sandboxed command's network request, so its `permission_prompt` notification runs `asking` too: it is the only sign of that prompt, and with `waiting` nothing saw the prompt approved, so the pane showed waiting until the approved command had run. When a `PermissionRequest` came first, the notification finds the pane already waiting on the same prompt: it keeps the waiting time, rings no second bell, and its watcher takes over from the one the request started.

Claude Code runs no `Stop` hook for a turn you stop with Esc. From Claude Code 2.1.335 it runs `Interrupt` instead, which marks the pane waiting at once and shows the waiting message, as `Stop` does; the terminal you pressed Esc in shows the pane, so it gets no bell. Without that hook the pane stayed working until it had been quiet for `@tamed_quiet` seconds, was then marked waiting without a message, and Claude Code's `idle_prompt` notification brought the message and the bell about a minute later.

A conversation you fork, with `claude --continue --fork-session` or `/branch`, starts with the source `fork` under a session id of its own, so the pane is marked waiting as for a new conversation and `@agent_resume` names the fork from the start. Without `fork` in the matcher the pane showed no state, and `@agent_resume` kept the conversation it was forked from, until your first prompt. The copy that `/fork` or `/background` sends to the background runs its hooks with neither `TMUX` nor `TMUX_PANE` set, so `tamed-claude` changes no pane for it: after `/fork` the pane goes on with the conversation you stayed in, and after `/background` it is cleared, as when Claude Code exits.

Each hook runs `tamed-claude <command>` with a five-second timeout. On `SessionStart` and `UserPromptSubmit` of the main agent, `tamed-claude` also records the session in `@agent_resume` and drops `@agent_remote_resume`. In four cases it runs something other than the hook's command:

- A turn that ends while a background subagent or workflow is running, a `Stop` whose `background_tasks` lists one with the status `running`, runs `working` instead of `waiting`, unless an agent of the session still has a request open (see below) or the turn ends with a question. Claude Code starts a turn of its own once the work reports, and the bell rings when that turn ends. A turn that ends with only background shells or monitors running still marks the pane waiting, since they may be servers or watchers that never end. A turn whose last message, `last_assistant_message` in the `Stop` input, ends in a question mark, followed by nothing but spaces, tabs, line breaks, `*`, `_` and closing parentheses, asks you something even while a background subagent or workflow runs: it runs `waiting`, so the pane shows the waiting message and rings, and the main agent stays in `@tamed_claude_askers` (see below) as if it had asked with `AskUserQuestion`, so the subagent's tool batches leave the pane waiting until you answer or Claude Code starts a turn to report the work. A question mark earlier in the message, as in `Why? Because …` or a link's `?id=1`, is no question at the end, and neither is one followed by a quote or a backtick, as at the end of a quoted title, of inline code or of a code block's last line
- `PostToolBatch` runs `working` only when no other agent of the session, the main agent or a subagent, whose input names an `agent_id`, still has a question or a permission request open. So a background subagent's tools do not end a request the main agent is waiting on, answering the main agent's question does not hide a subagent's request, and a subagent whose own request you approved is seen working again once its tools have run. `tamed-claude` keeps the agents with a request open in the pane option `@tamed_claude_askers`: an agent is added by its `PreToolUse` or `PermissionRequest`, and the main agent by a `Stop` that ends with a question while a background subagent or workflow runs, removed by its own `PostToolBatch` or the task notification that reports it, or the main agent's other `Stop`, `Interrupt` or any task notification (see below), and the list is emptied by a prompt you type and when a session starts or ends. Each change of the list is one `tmux` call, so when two agents ask at the same moment, the list keeps both
- A subagent that asks again while it is still in that list, and no other agent is, has had its earlier request answered, since an agent's requests come one at a time; a subagent can run several tools in one batch, so no `PostToolBatch` may have come in between. `tamed-claude` then runs `working` before `asking`, so the new request shows its message and rings like any other
- A `UserPromptSubmit` whose prompt starts with `<task-notification>` is Claude Code starting a turn of its own to report a background subagent or shell that has finished, not a prompt you typed. It takes the main agent and the finished agent, which the prompt names in its first `<task-id>`, off `@tamed_claude_askers`, and while another subagent still has a request open there it runs nothing, so the pane stays waiting on that request, its watcher still runs, and that subagent's own `PostToolBatch` or task notification marks the pane working once you have answered. With no request open it runs `working`, as a prompt you type does

A conversation holds its pane while the pane is waiting or working and `@agent_resume` names it. `tamed-claude` drops the hooks of every other conversation in such a pane: they run nothing and change neither `@agent_resume` nor `@tamed_claude_askers`. A Claude Code started from the pane, such as a `claude -p` that the conversation's Bash tool runs, inherits its `TMUX_PANE` and reports to it; its hooks would otherwise forget the pane's marks, ring the bell when its turn ends, clear the pane while the first conversation still works and put its own conversation in `@agent_resume`, which a workspace saved meanwhile would record. Only the main agent's `SessionStart` or `UserPromptSubmit` of another conversation takes over a pane that is not working, as `/clear` and `/resume` start another conversation while Claude Code waits for you. A pane that a title marked, which has no `@agent_resume`, a pane with no marks and one whose agent is stopped with Ctrl-Z take every conversation's hooks, as before.

## Options

tamed reads its options when `tamed.tmux` runs, so set them before it loads:

```
set -g @tamed_quiet 30
set -g @tamed_next_key N
set -g @tamed_trees off
```

| Option | Default | Effect |
| --- | --- | --- |
| `@tamed_quiet` | `15` | Seconds without output after which a working agent counts as waiting; a change acts at once. Anything but a positive whole number without a leading zero counts as `15`, and tamed writes back the value it uses when it loads |
| `@tamed_next_key` | `a` | Prefix key for the next waiting agent; empty binds no key |
| `@tamed_menu_key` | `S` | Prefix key for the sessions menu; empty binds no key |
| `@tamed_trees` | `on` | `off` leaves `s` and `w` as they are instead of binding them to the trees with agent states |
| `@tamed_status` | `on` | `off` leaves `status-right` and `status-right-length` as they are |
| `@tamed_window_names` | `on` | `off` leaves `window-status-format` and `window-status-current-format` as they are |
| `@tamed_palette` | `on` | `off` loads no command palette |
| `@tamed_palette_key` | `P` | Prefix key for the command palette; empty binds no key |
| `@tamed_palette_pick_` followed by a client's process id | unset | Not meant to be set: a server option that holds the binding chosen in the command palette, as the tmux commands that press its key, from Enter until the client that chose it runs them once the palette has closed; the first of them unsets it. `prefix P` unsets one that an earlier client with the same process id left behind, as when its terminal closed in that moment, so that it is never run |
| `@tamed_search` | `on` | `off` loads no pane search |
| `@tamed_search_key` | `F` | Prefix key for the pane search; empty binds no key |
| `@tamed_switch` | `on` | `off` loads no switcher |
| `@tamed_switch_key` | `O` | Prefix key for the switcher; empty binds no key |
| `@tamed_project_roots` | empty | Folders, separated by `:`, whose projects the switcher lists: each folder one or two levels below a root that holds a `.git`. A folder whose path holds a control character, such as a tab or a line break, in its own name, in a folder above it or in the root, is left out, by the notes finder's Ctrl-T too. A root may start with `~/`. A folder under two roots, or under a root given twice, is listed once, named after its folders below the first. Empty lists no projects, only sessions |
| `@tamed_bookmarks` | `on` | `off` loads no bookmarks |
| `@tamed_bookmarks_toggle_key` | `B` | Prefix key that bookmarks the active pane, or removes its bookmark; empty binds no key |
| `@tamed_bookmarks_menu_key` | `b` | Prefix key for the bookmarks menu; empty binds no key |
| `@tamed_bookmark` | unset | A pane option, not a global one: a whole number that orders the bookmarks: the time, in seconds since the epoch, when the pane was bookmarked or, when another bookmark already holds that second or a later one, one more than the highest, so that bookmarks made within one second keep the order they were made in; `prefix B` sets and unsets it |
| `@tamed_bookmark_pane_flag` | set by tamed | A format that shows `★ ` for a bookmarked pane |
| `@tamed_bookmark_window_flag` | set by tamed | A format that shows `★ ` for a window with a bookmarked pane |
| `@tamed_bookmark_session_flag` | set by tamed | A format that shows `★ ` for a session with a bookmarked pane |
| `@tamed_tree_pane_prefix` | `#{E:@tamed_bookmark_pane_flag}` | A format shown in front of every pane in the trees; empty when the bookmarks are `off` |
| `@tamed_tree_window_prefix` | `#{E:@tamed_bookmark_window_flag}` | A format shown in front of every window in the trees; empty when the bookmarks are `off` |
| `@tamed_tree_session_prefix` | `#{E:@tamed_bookmark_session_flag}` | A format shown in front of every session in the trees; empty when the bookmarks are `off` |
| `@tamed_notes` | `on` | `off` loads no notes |
| `@tamed_notes_daily_key` | `N` | Prefix key for today's note; empty binds no key |
| `@tamed_notes_find_key` | `J` | Prefix key for the notes finder; empty binds no key |
| `@tamed_notes_clip_key` | `C` | Key in copy mode with vi keys that clips the selection, or the cursor's line, to today's note; empty binds no key |
| `@tamed_notes_dir` | `~/Notes` | The folder of the notes, one for every session: a path that does not start with `/` is taken from the home folder, with or without `~/` in front, so `Vault` and `~/Vault` are the same folder whatever folder a session started in. Empty is `~/Notes` |
| `@tamed_notes_history` | `on` | `on` gives a notes folder that tamed creates a git repository and commits every note written through tamed to a repository marked for it; `off` creates no repository and commits nothing |
| `@tamed_project_skip` | empty | Folders, separated by `:`, that the notes finder leaves out of the projects wherever they are, such as `vendor:third_party` |
| `@tamed_follow` | `on` | `off` loads no link following |
| `@tamed_follow_key` | `O` | Key in copy mode with vi keys that follows the selection, or what is under the cursor; empty binds no key |
| `@tamed_follow_click_key` | `MouseUp1Pane` | Key in the root table that follows the terminal hyperlink under the mouse; empty binds no key |
| `@tamed_follow_link` | unset | Not meant to be set: a pane option holding the second and the link of the last click on a hyperlink that was followed, which the click's binding compares and sets before it starts following, so that a double click opens the link once |
| `@tamed_editor_file` | unset | Not meant to be set: a pane option holding the real path of the file that the editor in that pane, opened by the notes or by following, has open, so that the file is not opened twice; unset once the editor exits |
| `@tamed_editor_title` | unset | Not meant to be set: a pane option holding the file's name that the border of an editor's pane shows |
| `@tamed_workspaces` | `on` | `off` loads no workspaces: no key and no autosave. Set on a running server, it stops the autosave at once, and the next load removes the autosave's hooks |
| `@tamed_workspaces_key` | `W` | Prefix key for the workspaces menu; empty binds no key |
| `@tamed_workspaces_current` | unset | The name of the workspace last saved or opened, which the save prompt starts with |
| `@tamed_workspaces_name` | unset | Not meant to be set: the name typed at the save prompt, which the save reads and unsets |
| `@tamed_workspaces_restored` | unset | Not meant to be set: a session option on each session named only by a number that a restore made, holding the start time of the server that saved it, a tab and the number it had there, so that a later restore knows it is open, renumbered or renamed |
| `@tamed_workspaces_resume` | unset | Not meant to be set: a pane option holding the conversation of `@agent_resume` that last started an automatic save in the pane, so that an agent that reports the same conversation again while it waits or works starts none |
| `@tamed_macos` | `on` | `off` starts no Documents watcher, and once tamed loads again ends one already running, at once; it starts only where `tccutil` is found, so only on macOS |
| `@tamed_macos_watch` | unset | Not meant to be set: the process id of the Documents watcher, so that a reload ends the earlier watcher at once, before it starts the one that replaces it |
| `@tamed_macos_em_dash_key` | empty | Key in the root table that types an em dash, `—`, such as `M-_`; empty binds no key |
| `@tamed_macos_en_dash_key` | empty | Key in the root table that types an en dash, `–`, such as `M--`; empty binds no key |
| `@tamed_macos_ellipsis_key` | empty | Key in the root table that types an ellipsis, `…`, such as `M-;`; empty binds no key |
| `@tamed_command` | set by tamed | Read-only: the absolute path of `scripts/tamed`, which tamed's hooks and keys run |
| `@tamed_redraw` | set by tamed | Not meant to be set: tamed's hooks write it, always `1`, because writing an option redraws every client. They do so when a session is killed or renamed, a pane is killed with `kill-pane`, a window is killed, a pane's program exits, a pane or window is moved or swapped into another session, or a window is linked into another session, so that the status line and any open tree of every client show the change at once instead of at their next `status-interval`. Known Limitations lists the changes tmux fires no hook for |

Turning a part off or emptying a key never unbinds or resets anything you set yourself. A changed key takes effect the next time tamed loads; the key it bound before stays bound until the server restarts or you unbind it. A key tmux does not know, such as `Ctrl-s` for `C-s`, binds nothing: the rest of tamed still loads, and tmux's messages (`prefix ~`) name the key.

### Keys

| Key | Opens | Option |
| --- | --- | --- |
| `prefix a` | The next waiting agent | `@tamed_next_key` |
| `prefix S` | The session tree with the sessions menu over it | `@tamed_menu_key` |
| `prefix s` | The session tree with agent states | `@tamed_trees` |
| `prefix w` | The window tree with agent states | `@tamed_trees` |
| `prefix P` | The command palette | `@tamed_palette_key` |
| `prefix F` | The pane search | `@tamed_search_key` |
| `prefix O` | The switcher | `@tamed_switch_key` |
| `prefix B` | Bookmarks the active pane, or removes its bookmark | `@tamed_bookmarks_toggle_key` |
| `prefix b` | The window tree with the bookmarks menu over it | `@tamed_bookmarks_menu_key` |
| `prefix N` | Today's note | `@tamed_notes_daily_key` |
| `prefix J` | The notes finder | `@tamed_notes_find_key` |
| `prefix W` | The session tree with the workspaces menu over it | `@tamed_workspaces_key` |
| `C` in copy mode with vi keys | Clips the selection, or the cursor's line, to today's note | `@tamed_notes_clip_key` |
| `O` in copy mode with vi keys | Follows the selection, or the link, path or word under the cursor | `@tamed_follow_key` |
| A click on a terminal hyperlink | Follows the link | `@tamed_follow_click_key` |
| The keys you name, none by default | Type `—`, `–` or `…` into the pane | `@tamed_macos_em_dash_key`, `@tamed_macos_en_dash_key`, `@tamed_macos_ellipsis_key` |

`prefix ?`, tmux's own list of keys, shows the prefix keys and the click among tmux's keys, each with its note. tmux puts the prefix in front of every row, so with its default prefix the click's row reads `C-b MouseUp1Pane`, although a click needs none. That list leaves out copy mode, and so does the palette, so `C` and `O` are in neither: `tmux list-keys -N -P '' -T copy-mode-vi` lists them with their notes, without the prefix that tmux would put in front of them too.

A tool's key is left alone when something else is bound to it already, so a key you set yourself wins over a tool's default; a key bound to the setup script the tool replaces, `tmux-palette`, `tmux-search`, `tmux-switch`, `tmux-bookmark`, `tmux-notes`, `tmux-follow` or `tmux-workspace`, counts as the tool's own. A key already bound to type `—`, `–` or `…` with `send-keys -l`, as a setup may have bound it, counts as the macOS tool's own when its option names it for that same character.

### Tools

Each tool is a command of its own under `scripts/`, `tamed-<tool>`, which `tamed.tmux` loads after the rest of tamed. Each is on unless its option is `off`. The palette, the pane search, the switcher and the notes finder need `fzf`, and the finder `ripgrep` too. The notes and following open files in `$VISUAL`, or `$EDITOR`, or `vi`, at the line they name when the editor is `vi`, `vim`, `nvim` or `view`; when the editor's command is missing, they say that it is not installed instead, and create and commit nothing. They read `$VISUAL` and `$EDITOR` in tmux's environment, which tmux hands to the commands its keys run, and not in the shell of the pane: a value exported in a shell after tmux started counts only once tmux is started again with it, or once `tmux set-environment -g VISUAL nvim` sets it. The value is split into words as `sh` splits a command, so quotes group words and `''` is an empty word, as in `emacsclient -t -a ''`, but `*` and `?` are not expanded. The editor runs in a floating pane of tmux 3.8, 85% of the window wide and high and in its middle, with the file's name on its border, and gets the keys. It is a pane like any other, so tmux's keys and tamed's work in it: `prefix [` scrolls it back, `O` on a `[[wikilink]]` in it opens that note in a further pane in front of it, and `C` clips from it. Keys typed straight after `prefix N` reach the editor. Closing the editor closes its pane, gives the keys back to the pane they came from and, for a note, commits it. A file open in an editor already is not opened again: `prefix N`, `prefix J`, `O` or a click on it goes to that editor's pane, in whatever window or session it is, and not to a line the link names. tmux makes a floating pane smaller with its window but never larger again, so tamed's hooks at index 44 on `window-resized` and `window-unzoomed` give each editor's pane its share of the window and the middle again; they replace any hook already at that index on those events, and leave a window of one row or one column alone. Floating panes are not part of a saved workspace, so an open editor is not saved. A tool's message, such as `Nothing to clip` or `Saved the workspace <name>`, shows for five seconds, or until the next key, and the panes keep being drawn under it; a restore's `Restoring…` shows until the restore ends, and the bookmarks' messages show for tmux's `display-time`. The tools' messages, like the editor's border, show a name as it is written, a `##` or style markup such as `#[fg=red]` in it included.

- **Command palette** (`prefix P`, `tamed-palette`): a searchable list of the key bindings in the prefix and root tables, each by its note, or its command when it has none, with its key beside it, a prefix key after the prefix of the session the palette was opened in, so a session given a prefix of its own with `set-option -t <session> prefix C-a` shows `C-a Y` where the others show `C-b Y`. Typing narrows the list to the rows that hold every word typed as it was typed, in any order, the key at the end of a row included, so a word that no row holds lists nothing and Enter then runs nothing; a word without capitals matches either case. `prefix P` opens the palette at once, so text typed straight after it goes to the palette, not to the pane. The palette is 70% of the client's width and 60% of its height, but at least 80 columns and 12 lines, and never larger than the client, so on an 80-column terminal the rows of tmux's and tamed's own bindings show whole, with their keys; on a client of fewer than 6 lines, which would have no room for a row, `prefix P` says `The terminal is too short to list the key bindings` and opens nothing. Enter runs the chosen binding as if its key had been pressed in the client it was chosen in, once the palette has closed: a prefix key works from the palette whatever the prefix is, what the binding prints opens in view mode, its errors show as messages, and its prompts, menus and popups open in that client. Copy-mode keys and mouse keys are left out, since they cannot run from the palette. Keys that reach tmux together with `prefix P`, as from a paste, are dropped once the palette closes instead of being typed into the pane
- **Pane search** (`prefix F`, `tamed-search`): searches the text of every pane, its scrollback included, and previews the lines around each match. `prefix F` opens the search at once, so words typed straight after it go to the search, not to the pane. Each line comes after the session, window and, in a split window, pane it is from, and the lines start in one column, as wide as the widest of these names up to 32 columns: accented and wide characters take the columns they show, and so does a name holding `#` or style markup such as `#[dim]`. A longer name is shown whole and pushes only its own lines along. The list starts with the pane you are in, then the other panes, the one whose window was active last first, each pane's lines newest first. The panes are read in that order and their lines reach the list in it, so from the moment the first lines show, the newest line of your pane is on top and stays there while the other panes load: Enter pressed at once goes to it, and what a word typed early matches in a pane read later is added below the matches shown. Once Enter or Escape has closed the list, no further pane is read. Enter goes to the match's pane, in copy mode with the cursor on the matched row, on the first word typed that the row holds as tmux's own search finds it, a word that starts with `-` included: a word typed without capitals matches the letters A to Z in either case, any other word only as typed. That row can be the second or a later row of a line too long for the pane. The cursor is placed before the client switches to the pane, so a window that the switch resizes, such as one of a session made in the background or last shown by a terminal of another size, keeps it on the same text. A zoomed window stays zoomed, as with `prefix a`: a line of a pane hidden behind the zoom moves the zoom onto that pane. Before it goes to the line, Enter closes the pickers left open in the pane the search was opened over, those opened over one another included, with the zoom they added to a split window, as `prefix a` does: the trees on `prefix s` and `prefix w`, and tmux's client, buffer and option pickers on `prefix D`, `prefix =` and `prefix C`. So a line of the pane under a tree is shown in copy mode with no tree beneath it, a line of another pane of the tree's window does not take over the zoom the tree added, and a zoom you set before opening the picker stays. Copy mode in the pane left stays open, and Escape closes only the search. A pane left in copy mode is brought up to date first, which drops a selection left in it. A row that moved after the list was read, as when a pane with a full scrollback drops its oldest lines, is found again by its text and the five rows above and below it. Keys that reach tmux together with `prefix F`, as from a paste, are dropped once the search closes instead of being typed into the pane, or, after Enter, moving the cursor off the line it went to
- **Switcher** (`prefix O`, `tamed-switch`): lists the other sessions, the most recently used first, with their agents' states, then the projects under `@tamed_project_roots` that have no session yet, each once, named after its folders below the first root that holds it, with a preview of the session's pane or the project's last commit and files. The preview of a session shows the end of its pane's screen: it leaves out the blank rows at the bottom and, when the rows left are more than the preview holds, shows only the last of them, so the latest output and the question an agent is waiting on are in view; a shorter screen shows from its top. A session named after a project, or started in its folder, whether or not that folder was written with a `/` at its end, keeps the project off the list. `prefix O` opens the switcher at once, so a name typed straight after it goes to the switcher, not to the pane. The switcher is 70% of the client's width and 60% of its height, but at least 80 columns and 12 lines, and never larger than the client, so an 80-column terminal shows the whole help line; on a client of fewer than 8 lines, which would have no room for a row above the preview, `prefix O` says `The terminal is too short to list the sessions` and opens nothing. Enter switches to the session the typed name matches best, or creates one for the project, in its folder, matching the name against the whole list, the same way the list ranks it, even when the list has not finished loading or has not caught up with the last keys typed; with the pointer moved down from the top row, Enter takes the row under it. Enter on a name that matches nothing, or Alt-Enter on any name, goes to the session of exactly that name, or creates a session with the name as typed, in the current pane's folder: with a session `1` open, `01` creates a session `01`. When it takes you to a session, the switcher closes the pickers left open in the pane it was opened over, those opened over one another included, with the zoom they added to a split window, as `prefix a` does: the trees on `prefix s` and `prefix w`, and tmux's client, buffer and option pickers on `prefix D`, `prefix =` and `prefix C`. It does so for a session, a project and a typed name alike, even the name of the session you are in, so a tree from `prefix s` is not left open and zoomed in the window you leave. Copy mode under the pickers stays, and so does a zoom you set before opening them; Escape, and a pick of a session that closed while the switcher was open, leave them open. Keys that reach tmux together with `prefix O`, as from a paste, are dropped once the switcher closes instead of being typed into the pane
- **Bookmarks** (`prefix B`, `prefix b`, `tamed-bookmarks`): `prefix B` bookmarks the active pane, or removes its bookmark, in the pane option `@tamed_bookmark`, and says which, as in `Bookmarked main › zsh`: as on the menu's rows, the window goes by the program in the pane while tmux names the window, and by its own name once you have given it one, so a pane in copy mode, whose window tmux calls `[tmux]` meanwhile, still names its program. `prefix b` opens the window tree with a menu of the bookmarked panes over it, oldest first, the first nine numbered; picking one closes the tree and goes there. When the client has lines for every bookmark the menu lists them all; on a shorter client it lists the first ones and then `and <n> more` for the others, so that its last rows, `Close` among them, stay on screen. The rows fit the client's width and keep their start: on a narrow client a row shortens the pane's title at its end with `…`, or leaves it out, and cuts the end of the session's and window's names only when they alone are too wide to show. `No bookmarked panes` and the row that bookmarks the pane or removes its bookmark are cut at their end with `…` too, so on an empty menu Enter still bookmarks the pane. A zoomed window stays zoomed, as with `prefix a`: a bookmark hidden behind the zoom moves the zoom onto it, even when the zoomed pane is the one you opened the menu from. The zoom the tree gives a split window goes with the tree, so a bookmark beside the pane you opened the menu from is shown in a window that is not zoomed. Bookmarks made within one second keep the order they were made in, and two that hold the same number, as a bookmark set by hand can, are listed by pane number, the lower first. A bookmark in a window that several sessions hold, linked into another session or shared by a session group, is listed once, under your own session when it holds the window and otherwise under the one of them used last, with the window's number in that session; picking it goes to the pane in that session, whatever was typed meanwhile in a terminal of another, and leaves the other sessions on the windows they show. The trees show `★ ` in front of a bookmarked pane and of its window and session, through the tree prefixes. A bookmark that the setup script `tmux-bookmark` made, in `@bookmark`, moves to `@tamed_bookmark` when tamed loads, and a tree prefix set to exactly the script's flag, such as `#{E:@bookmark_pane_flag}`, is replaced by tamed's; any other prefix you set stays
- **Notes** (`prefix N`, `prefix J`, `C` in copy mode, `tamed-notes`): Markdown files under `@tamed_notes_dir`. `prefix N` opens today's note, `Daily/<date>.md`, made from `Templates/Daily.md` when the folder has one that can be read, with `{{date}}`, `{{title}}` and `{{time}}` filled in and every other byte kept as it is, in UTF-8 or not, and otherwise headed with the date. `C` in copy mode adds the selection, or the cursor's line, to the end of today's note, in a fenced block under the time, the pane and its whole folder, with a space for each line break in the folder's name, and says how many lines it clipped; on an empty line, or a selection of nothing but line breaks, it says `Nothing to clip` and makes no note. The entry starts an empty note at its top, and otherwise stands one blank line below what the note holds, adding no second one to a note that ends in a blank line. `prefix J` opens the finder over every note, the most recently changed first, and every line in them, with a preview of the lines around the match; it opens at once, so a name typed straight after it goes to the finder, not to the pane. Enter opens the chosen note at the chosen line, or creates a note named as typed when nothing matches, waiting for the list to finish loading before it creates one; Alt-Enter creates one as typed in any case; Ctrl-T adds the Markdown files of the projects under `@tamed_project_roots`, less the folders `@tamed_project_skip` names. Keys that reach tmux together with `prefix J`, as from a paste, are dropped once the finder closes instead of being typed into the pane, and so are keys typed straight after Enter while the finder opens the note. With `@tamed_notes_history` on, a notes folder that tamed creates gets mode 0700 and a git repository marked for commits, `tamed-notes.commit` set to `true`, and every note written through tamed is committed as `Add`, `Edit` or `Clip` with its name. A folder that exists keeps what it has: tamed commits to its repository only when it is marked, by `tamed-notes.commit` or by the setup script's `tmux-notes.commit`, and not during a merge, rebase, cherry-pick or revert, nor on a detached head
- **Following** (`O` in copy mode, a click, `tamed-follow`): follows the selection, or what is under the cursor. A wikilink, `[[name]]`, or an embed, `![[name]]`, opens the note `<name>.md` anywhere under `@tamed_notes_dir`, or first the file of that name when the name ends in anything but `.md`, such as `diagram.png`, and creates the note when there is neither, recorded as the notes are, under the rules of a note the finder creates: a name with a `.` or `..` part, a part that starts with a dot or starts or ends with a space, or any of `[ ] \ : * ? " < > | # ^` creates nothing and says why; a Markdown link, `[text](target)`, follows its target, round brackets in pairs included, as in `[the article](https://en.wikipedia.org/wiki/Tmux_(software))`, without a title after it in double or single quotes, as in `[text](target "title")`, and, when the target has no scheme, with its percent escapes decoded, so `[the file](My%20File.txt)`, as Obsidian links a name with a space, opens `My File.txt`, while a web, mail or other link keeps its escapes as written; an `http`, `https` or `mailto` link, or a name that starts with `www.`, in upper or lower case, opens as it is written, a `www.` name after `https://`, so `Www.Example.com` opens `https://Www.Example.com`, with `xdg-open` where it is installed and `open` otherwise; a link of another kind, one that starts with a scheme, a letter followed by letters, digits, `+`, `.` or `-`, before `://`, as `ftp://` or `git+ssh://` do, says `Not following <scheme> links: <link>` and opens nothing; a path, relative to the pane's folder or to its repository's top, from `~/` or absolute, or a `file://` link, in upper or lower case, opens in the editor, at the line that a `:<line>` or `#L<line>` after it names, or at the first line of a range at its end, `:<first>-<last>` as `#L<first>-L<last>`, so `docs/guide.md:42-50` opens at line 42; when the text names nothing in those readings, a `grep -n` hit, such as `docs/guide.md:42:the matched text`, opens the file at the line that its first `:<number>:` names; a relative path that starts with `a/` or `b/`, git's default prefixes, as the headers of a git diff print `--- a/docs/guide.md` and `+++ b/docs/guide.md`, and that is found neither in the pane's folder nor at its repository's top is looked for once more in both without those two characters, so a folder `a` or `b` that holds the path still wins; a relative path is taken from the folder the pane was started in when tmux cannot tell the pane's folder, as on macOS while a pager reads from a pipe, or once the pane's program has exited with `remain-on-exit` on; a folder opens in a new window; a file that is not text opens with `xdg-open` or `open`, unless it is executable or the target of a terminal hyperlink that is neither media nor a file of the notes (see below). A file or folder that exists under the name as written wins: `notes:42` opens the file `notes:42` when there is one, and `notes:42:7` opens it at line 7, while `notes:9` opens `notes` at line 9 when there is no `notes:9`. Punctuation and brackets around a word are left out one character at a time, the brackets and quotes in front first, and the taking off stops at the first text that names a file or folder, with or without a line after it, so `[id].tsx`, `[id]/page.tsx`, `(group)/layout.tsx` and a file named `semi;` open from the cursor or selected, and `(docs/guide.md).` still opens `docs/guide.md`; a lone `.` or `..` stops nothing, and when nothing is left, as on the dots of `wait ... then`, it says `Nothing to follow under the cursor`. A wikilink finds its note or file as Obsidian does, by its name compared as text, the letters `A` to `Z` in either case and every other character as it is written, anywhere in the notes but in a file or folder whose name starts with a dot or holds a line break, and a name with folders, such as `[[Projects/Plan]]`, matches whole folders. Of several matches it takes one spelled as the link before one in another case, then the one with the fewest folders above it, then the first by its path, byte by byte, and opens it under the name it has on disk. A name that ends in `.md`, in either case, is the note's own, so `[[README.MD]]` finds `README.md` and, when there is none, creates `README.md`, not `README.MD.md`. A file that a wikilink finds opens as a path does: text in the editor, any other file with `xdg-open` or `open`, unless it is executable. Without such a file the name is a note's, as in Obsidian, so `[[missing.png]]` creates `missing.png.md`. Only the first `[[` of the text and the first `]]` after it are looked at, and they are no wikilink when what is between them starts and ends with a colon, as a character class such as `[[:space:]]` does, or when the characters right in front of the `[[`, up to a space, hold `://`, `www.` or `mailto:` in any case, as in `https://example.com/?q=[[c]]`; nor when what is between them starts and ends with a space or a tab, as a shell test such as `[[ -f ~/docs/guide.md ]]` does, unless the name between them, as a wikilink reads it, finds a note or file in the notes, which then opens as Obsidian opens `[[ Plan ]]`. Such text is followed as any other, the word under the cursor or the whole selection, and makes no note. `O` finds what is under the cursor wherever on it the cursor sits, after a tab, a wide character or an emoji too, and follows the whole of a link or path that is too long for the pane and runs on to the next row, from any of its rows. It reads no further than eight rows above and below the screen and about 7,000 bytes around the cursor, so for a link or path that reaches past that it says `Too long to follow from the cursor: select it and press O`, with the key `@tamed_follow_key` names, and follows nothing; selected, it is followed whole. Reading what is under the cursor copies nothing into tmux's paste buffers and needs a folder it can write in under `$TMPDIR`, or `/tmp`; without one it says there is nothing to follow. When the word under the cursor is no link and names nothing in any of the readings above, the part of it that the cursor is on is followed in its place, when that part is a link or names something: the part starts after the nearest `=`, `(`, quote or backtick in front of the cursor and ends before the next quote or backtick, so with the cursor on the address of `export DOCS_URL=https://example.com/page` or of `{"level":"info","url":"https://example.com/page"}`, on the quote that closes it, or on the path of `⏺ Read(docs/guide.md)`, `Read(docs/guide.md:12)` or `--file=docs/guide.md`, `O` follows that address or path, while on `DOCS_URL`, on `Read` or on the `=` or `(` it says `Nothing to follow at` the whole word. A text with `://` in it that does not start with a scheme, as a `grep -n` hit on a comment line, `src/main.c:12://comment`, is read as a path, so it opens `src/main.c` at line 12. A selection, a terminal hyperlink and a click are followed as they are, never in part. `O` pressed twice in a row follows once: the second press finds the pane out of copy mode and ends without a word. A click on a terminal hyperlink, as `ls --hyperlink` prints, follows its link as it is, outside copy mode, with `mouse` on, and a double click follows it once. A hyperlink's target, by click or by `O`, is followed as the program wrote it, a backslash or a leading `0` or `~` included, and as the address or path it is, never as a wikilink or a Markdown link, so `https://example.com/search?q=[[1,2]]` opens in the browser and a target that is only `[[Plan]]` is a path that is not there and makes no note. Since the screen need not show that target, and `xdg-open` and `open` choose the program by the file's name, a hyperlink's file that is neither text nor executable opens only when it lies in `@tamed_notes_dir`, once the links of its folders are resolved, and is not itself a link, or when it is a picture, a sound, a film or a PDF both by its name, which ends in `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.heic`, `.heif`, `.tif`, `.tiff`, `.bmp`, `.pdf`, `.mp3`, `.m4a`, `.wav`, `.aif`, `.aiff`, `.flac`, `.mp4`, `.m4v`, `.mov`, `.mkv` or `.webm` in any case, and by what `file --mime-type` finds in it, `image/…`, `audio/…`, `video/…` or `application/pdf`. Any other says `Not opening the hyperlinked file <path>` and opens nothing, so that a click cannot hand an installer, a disk image or an archive behind a picture's first bytes to the program that would run it; selected, or named on screen under the cursor, such a file opens as before
- **Workspaces** (`prefix W`, `tamed-workspaces`): `prefix W` opens the session tree with a menu over it. `Save as…` saves every session, window and pane, with its folder, layout, zoom and bookmark, and the conversation of each agent that is waiting or working there, or stopped with Ctrl-Z while its process is still there, under a name of letters, digits, spaces, dots, dashes and underscores that does not start with a dot, in `${XDG_DATA_HOME:-~/.local/share}/tmux/workspaces/<name>.tsv`, and says `Saved the workspace <name>`. A name it cannot take gets `Workspace names cannot start with a dot` or `Workspace names can use letters, digits, spaces, dots, dashes and underscores`, and a file it cannot write, as in a folder it may not write to or under a name too long for a file name, `Could not save the workspace <name>`, with no part of the file left behind and the name that the next `Save as…` starts with as it was. The first nine saved workspaces are numbered, and picking one restores the sessions it holds that are not open, then goes to the one used last. As soon as a restore has found the workspace's file, before it makes the first session, it says `Restoring…`, and that message stays, however long the restore takes, until the restore says what it restored, as in `Restored 2 sessions and restarted 1 agent`, or `Restored 0 sessions; 3 were already open`; a key clears it, as it clears any message, and the restore goes on. A workspace whose file is not there says only `There is no workspace to restore`. `Delete…` deletes one after asking. The rows of both menus fit the client: on a narrow client a row leaves out the number of sessions, then the time it was saved, and then the end of the name, with `…`, so the start of the name stays and every row can still be picked; on a short client the menu lists the first workspaces that fit, then `and <n> more` for the rest, so that its last rows, `Close` among them, stay on screen. tamed also saves the open sessions, five seconds after a session or a window is created, closed or renamed, a window is split or a pane closes, a pane is bookmarked or loses its bookmark, a window is zoomed or unzoomed with `prefix z` or another `resize-pane -Z`, an agent starts a conversation in a pane or the pane goes over to another one, or a client detaches, in `${XDG_STATE_HOME:-~/.local/state}/tmux/workspace.tsv` for the server on tmux's default socket, and in `workspace-<socket>.tsv` beside it for a server started with `-L <socket>`, or `-S` and a path ending in `<socket>`, each character of the name other than a letter, a digit, `.`, `_` or `-` written as `_`, so that servers running side by side keep a file each. A conversation counts as new when its adapter sets `@agent_resume` to a conversation other than the one that last started a save in that pane, or in a pane that is neither waiting nor working, as when the agent starts again in the pane where it ended, so an agent that reports the same conversation at every prompt starts no save. A change of folder, layout or active pane, a zoom made in another way, such as by a tree opened with `-Z`, and a conversation recorded by a `tamed resume` title start no save of their own and are saved with the next of those events. Opening and closing a tree, as `prefix s`, `prefix w` and the menus over one do, and entering and leaving copy mode start none either, although tmux names the window `[tmux]` meanwhile and names it back after; a window you rename, even to `[tmux]`, and one that tmux names after the program in front still start one. A save that falls while a tree, or tmux's list of clients, buffers or options, is open saves that window as not zoomed, since the tree zoomed it; copy mode keeps the window's zoom. A save waits those five seconds so that the events in them make one save, and while it waits it holds the folder `workspace.lock`, or `workspace-<socket>.lock`, beside its file; the saves that those events start find the folder and leave it be. A folder left behind by a save that was stopped, as when tmux exits during the five seconds, does not hold up the next server: its first save takes the folder over at once, and any save takes over a folder that is a minute old. The first save of a new server keeps the last server's file, when it held more than one pane, or a single pane with a bookmark or a conversation, as `workspace-before-restart.tsv`, or `workspace-<socket>-before-restart.tsv`, which the menu offers to restore. It keeps it as soon as it starts, before its five seconds, so that `prefix W` pressed in the first seconds after a restart already offers the sessions of the server that has just stopped. The file of a single plain pane, as a new terminal's shell leaves after a reboot, is not kept, so that it does not push out sessions kept before it and not yet restored. The menu offers them while a session in the file is not open, by the rules a restore uses to skip a session as already open, below: once every session in it is open again, the menu leaves the offer out and Enter opens the first saved workspace, and when one of those sessions is closed, the offer comes back and brings it back. The offer counts every session in the file, open or not, and the file is never removed. tmux names a session it is given no name for by a number, and the first terminal after a restart gets a session `0` again, so a saved session named only by a number counts as open only when a session that a restore made from it is open, renamed or not, or when the server that saved it is the one running and holds that number. Otherwise it comes back under its number or, when an open session holds that number, under the lowest number that neither an open session nor the file uses, and the message names it, as in `Restored 1 session (0 as 2)`, or counts such sessions, as in `(8 renumbered)`, when naming them would take the message past 80 characters. A numbered session that was only a new terminal's shell, one window with one pane in the home folder, its window named by tmux and holding no bookmark and no conversation, does not come back while an open session holds its number, and counts as already open. An agent comes back with the command its adapter prints for `resume <id>`, typed into its pane, so Claude Code comes back as `claude --resume <id>`; an agent whose adapter cannot resume it comes back as a shell. A conversation that an open pane holds, waiting, working or stopped with Ctrl-Z, is not resumed a second time. A conversation that a `tamed resume` title recorded in a pane running `vagrant` comes back inside that project's Vagrant machine, through `tamed-workspaces connect <agent> <id>`, which runs `vagrant up` and `vagrant ssh` and never resumes it on the host. That needs the project's `Vagrantfile` to set `config.ssh.extra_args` to end in a remote command that starts a login shell, as tamed's own does with `["-t", "cd /vagrant; bash --login"]`: `vagrant ssh` puts what `connect` passes it, `-c` and the command that resumes the conversation, after those arguments, so that the login shell runs the command. Without such a remote command `ssh` reads `-c` as its cipher option and exits, and the pane is left at the host's shell, although the restore counts the agent as restarted. `connect` names no machine, so a project with several machines also marks the one to reach `primary: true`; `vagrant up` then starts the project's machines, and `vagrant ssh` goes to the primary one. A folder whose name holds a tab, a line break or another control character is saved as octal escapes, `\0057\0150…` for `/h…`, so that its name can neither move a row's other fields nor add a row of its own, and comes back as it was; every other folder is saved as it is. Session and window names are saved as tmux lists them, with each backslash doubled, as `a\\b` for `a\b`, and a restore hands tmux each pair as one backslash, so the names come back as they were saved, however often they are saved and restored; a lone backslash, which only a file edited by hand can hold, is handed over as it is. A restore reads only rows of 13 fields, as the setup script writes them, or 14, as tamed does, and leaves out any other, such as the parts of a row that an earlier save split at a line break in a folder's name. The files of the setup script `tmux-workspace` open as they are, its octal folders included, a bookmark in them coming back as `@tamed_bookmark`
- **macOS** (`tamed-macos`): what tmux needs from macOS's Terminal. Where `tccutil` is found, a watcher looks at `~/Documents` every 30 seconds, but only while a pane's current folder lies inside it, so that macOS never asks a user who does not work there for access. When macOS has blocked the folder, it resets Terminal's access, `tccutil reset SystemPolicyDocumentsFolder`, for the application tmux was started from, Terminal unless `__CFBundleIdentifier` names another, once for each time it finds the folder blocked, logs it, and tells every client. Loading tamed again ends the running watcher at once and starts a new one, so one watcher per server remains. The watcher replaces the one of the setup script `tmux-documents-access`: with the tool on, loading tamed unsets that script's `@documents_access_watch` when it is set, and so does the watcher's first look, for a script started just before tamed, so that the script's watcher ends at its next look. `tamed-macos option-as-meta`, which tamed never runs itself, turns on "Use Option as Meta key" in Terminal's default and startup profiles, so that tmux's `M-` keys work. It prints which profiles it changed and that Terminal must be reopened, and prints nothing when there was nothing to change. A profile that Terminal has not saved yet, as on a Mac where Terminal has never saved its preferences, it leaves alone and names, as in `Terminal has no Basic profile yet`. It exits 1 when it cannot read or write Terminal's preferences or the system has no `defaults` and `plutil`, and 0 otherwise:

  ```bash
  ~/.tmux/plugins/tmux-tamed/scripts/tamed-macos option-as-meta
  ```

  With Meta on, Option no longer types the characters that the keyboard layout puts on it: Option-Shift-hyphen arrives as `Esc _`, which zsh reads as `insert-last-word`, instead of `—`. `@tamed_macos_em_dash_key`, `@tamed_macos_en_dash_key` and `@tamed_macos_ellipsis_key` each name a key in the root table that types `—`, `–` or `…` into the pane. They are empty, and bind nothing, until you set them, since a key tmux binds no longer reaches the programs in the panes. Apple's U.S. and Dvorak layouts put `—` on Option-Shift-hyphen, `–` on Option-hyphen and `…` on Option-semicolon, so with either of them:

  ```
  set -g @tamed_macos_em_dash_key M-_
  set -g @tamed_macos_en_dash_key M--
  set -g @tamed_macos_ellipsis_key 'M-;'
  ```

  `M-;` is quoted because tmux reads a bare `;` as the end of a command. Leave `M-[` and `M-]` unbound, although those layouts put the opening curly quotes there: `Esc [` and `Esc ]` begin the escape sequences that terminals send for other keys. The keys are bound on Linux too, for a tmux reached from a Mac over ssh, and not with `@tamed_macos` off.

On the sessions menu, `q` or `Close` closes the menu and the tree under it, and so does a pick. Escape, `C-c` and `C-g` close only the menu and leave the tree, which a second Escape or `q` closes. While the menu is open it takes every key, so `prefix a` does nothing until it closes. The sessions, bookmarks and workspaces menus are picked with the keyboard: with `mouse` on, a click on a row closes only the menu, as Escape does, and picks nothing.

`prefix S`, `prefix b` and `prefix W` hold what you type until their menu is open, so a key typed together with the menu's key reaches the menu and never the tree's own keys under it: `prefix W 1` restores the first workspace and `prefix b 2` goes to the second bookmark, and neither a number nor `x` `y` can pick a line of the tree or kill its session. The first key typed before the menu opens goes to the menu and the others are dropped. `Delete…` on the workspaces menu holds keys in the same way until its own menu is open, but drops the keys that arrive together with `d`, so a paste of `d 1 y` opens the Delete menu and deletes nothing. Until the menu is open the client acts on no key, and then it is back in the `root` key table.

### What tamed Adds to Your Formats

- `status-right` gets `#{?#{e|>:#{w:#{s/· $//:#{S:#{?#{E:@agent_session_waiting},#{q/h:session_name} · ,}}}},#{?#{e|<:#{client_width},160},#{e|-:#{client_width},100},60}},#{E:@agent_status_right_compact},#{E:@agent_status_right}}` in front, which shows `@agent_status_right_compact` when the names of the sessions with waiting agents, ` · ` between them and a space after the last, take more than the client's width less 100 columns, or more than 60 columns, and so on any client narrower than 100 columns, and `@agent_status_right` otherwise, unless it already names `@agent_status_right` or `@agent_session_waiting`. `status-right-length` grows to 120 when it is shorter and never shrinks
- `window-status-format` and `window-status-current-format` get `#{E:@agent_window_suffix}` right after their first `#W` or `#{window_name}`, or at the end when they have neither, unless they already contain it

To place tamed's parts yourself, put `#{E:@agent_status_right}` and `#{E:@agent_window_suffix}` where you want them before tamed loads, and it leaves them there. `#{E:@agent_status_right}` names the sessions at every width; put the whole `#{?...}` text above in its place to get the counts on a narrow client and in place of names that do not fit. The [formats](#formats) below build other layouts.

### The Status Line on a Narrow Client

tmux gives `status-left` and `status-right` their room first, and the window list gets what is left. tmux's own `status-right-length` of 40 keeps the window list whole down to about 60 columns. tamed raises it to 120 so that its part and yours fit, and that raise is what crowds out the window list: with three sessions waiting and tmux's default `status-right`, their names cut the window list at 100 columns and leave none of it at 80.

So on a client narrower than 100 columns, tamed's part counts the agents instead of naming their sessions:

```
[main] 0:shell* 1:editor  2:logs   3 waiting  2 working "laptop" 09:41 18-Dec-26
```

` 3 waiting ` is in black on orange, as the names are on a wider client. It counts the waiting agents as `2 working` counts the working ones: two waiting agents in one session count as two, and an agent in a window that several sessions share counts once. Nothing shows while no agent waits or works. tmux draws the status line for each client, so a wide and a narrow client of the same session each get the form for their own width. The limit of 100 columns is fixed. In the example the window list stays whole down to 80 columns; a long pane title, of which tmux's default `status-right` shows up to 21 characters, takes room from it. `@agent_status_right` itself still names every session, for tools that read it.

From 100 columns up, the names give way to the counts as well once they would leave less than 100 columns of the client beside them, so that the rest of the line keeps the room a 100-column client gives it: a 120-column client names the sessions only while their names take at most 20 columns, ` · ` between them and a space after the last, and two sessions whose names take 60 are named from 160 columns up. tmux gives the right of the line its room before the window list and, on a client too narrow for both, keeps the end of the right and cuts its start, so those two names on a 120-column client left none of the window list and cut ` waiting: ` down to `g: `. The names give way, too, once they would take more than 60 columns, as four sessions named like `customer-portal-dashboard` take 110. tmux cuts `status-right` to `status-right-length` and keeps its start, whatever the client's width, so names that filled the 120 columns would leave out the clock, then the pane title, then the working count, with no sign of the cut. The other 60 columns are for ` waiting: `, the working count and your own part, of which tmux's default `status-right` takes up to 39 with a long pane title. Like the limit of 100 columns, the room of 60 is fixed: it does not grow on a client wider than 160 columns or with a longer `status-right-length`, and a part of your own longer than tmux's default can still lose its end.

A server that already ran tamed 0.1.0, or the tmux-agent-status configuration, keeps the names at every width after a reload. Its `status-right` still holds the part that names the sessions: the `#{E:@agent_status_right}` that tamed added, or the same text written out in full by tmux-agent-status, which also keeps a plain space between the names. A server that ran tamed 0.2.0 to 0.4.0 keeps that version's part, which counts the agents only on a client narrower than 100 columns, so from 100 columns up it still names the sessions however long their names are. tamed leaves a `status-right` that names `@agent_status_right` or `@agent_session_waiting` alone, as it does when you placed the part yourself. A configuration that sets `status-right` before tamed loads picks the counts up with the next reload; otherwise restart the server, or run `tmux set -gu status-right` and reload.

To keep the names on a narrow client, and long names on a wide one, give tamed's part a line of its own. Set `@tamed_status` to `off` before tamed loads, above TPM's `run` line or tamed's `run-shell` line, since tamed reads it as it loads; tamed then leaves `status-right` and `status-right-length` alone. Put the part on the second line:

```
set -g @tamed_status off
set -g status 2
set -g status-format[1] '#[align=right]#{E:@agent_status_right}'
```

The first line keeps tmux's own layout and its whole window list, and the second names the waiting sessions at every width, with the whole line for their names. It costs a row of the screen, and `status-format[1]` replaces tmux's own second line.

From 100 columns up the names show while they fit in their 60 columns and leave 100 columns of the client beside them. tmux's default `status-left` and `status-right` and the rest of tamed's part take up to 70 of those, so a window list longer than about 30 columns can still be cut beside the names. A window with a waiting agent can take that much alone, since its agent's title takes up to 33 columns of its name, the first 32 and `…`. To keep the whole window list beside them, make `status-right` shorter. Set `status-right-length` after tamed loads, below TPM's `run` line or tamed's `run-shell` line, since tamed raises a shorter value that it finds when it loads:

```
run '~/.tmux/plugins/tpm/tpm'
set -g status-right-length 60
```

tmux then cuts `status-right` to 60 cells and keeps its start, so the end of the line goes first: your own part, such as the clock, then the working count, then the last names. Below 100 columns, and in place of names that would take more than 60 columns or leave less than 100 beside them, the counts show either way.

## For Adapters and Other Tools

tamed's core names no agent. An adapter tells it what an agent is doing by running its commands from the agent's hooks; `scripts/tamed-claude` and `share/claude-code-hooks.jq` are the adapter for Claude Code. The commands, the title protocol, the pane options and the formats below are the contract: they change only with a way for existing users to keep working, noted in [`CHANGELOG.md`](CHANGELOG.md).

### Resuming an Agent

An adapter can also answer `resume <id>` with the command that resumes its agent's conversation, so that workspaces bring the agent back. `tamed-workspaces` runs `tamed-<agent> resume <id>` from the plugin's `scripts/` folder for the `<agent> <id>` that `@agent_resume` holds, or `@agent_remote_resume` behind `vagrant`, when `<agent>` is a lowercase letter followed by lowercase letters, digits and `-`, and types what it prints into the restored pane. An adapter that is missing, fails or prints nothing leaves the pane a shell. Setting `@agent_resume` to a conversation other than the one that last started a save in that pane, or in a pane that is neither waiting nor working, starts the workspaces' automatic save, which looks at the pane five seconds later, so an adapter sets it before it marks the pane, and with a `tmux set-option` of its own: tmux runs no hook for an option that a hook sets. A command run inside a Vagrant machine may hold only letters, digits, spaces and `_./:=@%+,-`, and reaches the machine only when the project's `Vagrantfile` sets `config.ssh.extra_args` to end in a login shell, such as `["-t", "cd /vagrant; bash --login"]`, as the Workspaces tool above describes.

```
tamed-claude resume <id>
```

prints `claude --resume <id>` for an id of at most 128 letters, digits, `-` and `_` that starts with a letter or a digit, and prints nothing and exits 1 for any other, so that no id reads as an option or reaches the shell as anything but one word.

### Commands

Commands run as `tamed <command>`, which is `scripts/tamed`. They act on the pane in `TMUX_PANE`, need `TMUX` and, except for `watch` and `check`, `TMUX_PANE`, and print nothing.

| Command | Run by | Effect |
| --- | --- | --- |
| `waiting [label]` | the agent's hooks | Marks the pane waiting, keeping an earlier waiting time. When the pane starts waiting, it shows the message and rings the bell described above. The label names the agent in the message; a label that is left out, empty or only spaces is `Agent` |
| `asking <label> <depth> <pattern>` | the agent's hooks | Does what `waiting` does, then watches the pane for the request to be answered |
| `working` | the agent's hooks | Marks the pane working, keeping an earlier start time |
| `ready [label]` | the agent's hooks | Forgets the pane, then marks it waiting, with the label as `waiting` takes it, without a message or a bell |
| `clear` | the agent's hooks | Forgets the pane |
| `watch [session]` | `tamed.tmux` and the `session-created` hook | Subscribes the session, or every session, to the state of its panes, so that every change runs `observe`; without a session it also runs `check` two seconds later |
| `check [session]` | `watch` and tmux's hooks when windows are linked, unlinked or swapped | Runs `observe` for every marked pane of the session, or of the server, all at once, so that a pane waiting out the quiet period after a wake holds up none of the others, and ends once every one has finished. Of the checks of one session that tmux's hooks start together, as a new window in a grouped session starts one for every window of the group, only the first looks: the hooks start each check with `TAMED_CHECK_DUE=1` and set the hidden global variable `TAMED_CHECK_DUE_<session id>`, such as `TAMED_CHECK_DUE_$3` (`show-environment -g -h`), and such a check looks only when it can unset that variable. A check started otherwise, as by hand, always looks |
| `observe <value>` | the subscriptions, `check` and the `pane-moved` hook | Acts on a pane's state: forgets a pane whose agent has gone, parks the marks of an agent stopped with Ctrl-Z and restores them with their times when it is back in front, and marks a working pane that has been quiet for `@tamed_quiet` seconds waiting from its last output, or from the start of its work when it has printed nothing, without a message or a bell. Such a pane stays waiting, even if it prints again, until a hook marks it working; a `waiting` or `asking` before then keeps the quiet mark's time and, since the quiet mark set no label, shows the message and rings the bell |
| `answered <token>` | `asking` | The watcher `asking` starts; not for adapters |
| `next <client>` | the next key | Switches the client to the next waiting agent |
| `sessions <client>` | the menu key | Opens the sessions menu on the client |

### An Agent's Life

| When the agent | Run |
| --- | --- |
| starts, or clears or resumes its conversation | `ready <label>` |
| receives a prompt | `working` |
| asks a question or presents a plan | `waiting <label>` |
| asks for permission | `asking <label> <depth> <pattern>` |
| carries on after its tools have run | `working` |
| needs attention, finishes its turn or fails | `waiting <label>` |
| ends its session | `clear` |

tamed handles the rest itself: a working agent that prints nothing for `@tamed_quiet` seconds counts as waiting, even one that has never printed at all, an agent that exits or is killed is forgotten, and one stopped with Ctrl-Z keeps its marks out of sight until `fg` brings it back, even when it is stopped just as tamed marks it waiting for its quiet period; an `fg` that comes before tamed has put them away leaves them as they were. A pane marked waiting by a quiet period stays waiting, even if it prints again, until a hook marks it working. A later `waiting` or `asking`, as on Claude Code's `Stop`, keeps the quiet mark's time and, since the quiet mark set no label, shows the message and rings the bell. On macOS, a working agent that was quiet across a sleep gets the quiet period counted from the latest wake macOS records (`kern.waketime`). A Mac can also wake with the screen off, a dark wake. When you wake it during one, the latest wake recorded is that dark wake, so a silent agent can be marked waiting before you open the lid, or less than the full quiet period after you do.

### Depth and Pattern

Agents often run no hook when a request is approved, and Claude Code runs none. `asking <label> <depth> <pattern>` therefore starts a watcher. While the pane waits on that request, the watcher looks at it every second for the first minute and every five seconds after that. Each time, it takes the last `depth` lines of the pane, counted up from the last line that is not blank, and when one of them matches `pattern`, an extended regular expression as the system's `awk` reads it, it runs `working`. The pattern counts whole, a space at its start or end included, so `busy ` does not match `busybody`. Keep to what every `awk` reads alike: the `awk` of Debian 12, mawk 1.3.4 20200120, takes the braces of an interval expression such as `{3}` as plain characters, so a pattern with one matches on macOS and never on Debian.

Choose a pattern the agent shows only while it works and hides while it asks, and a depth that reaches it but no further. The Claude Code adapter uses `esc to interrupt`, which Claude Code's footer shows while it is busy, and a depth of `3`. The footer is not always the last line: Claude Code can show two lines under it, such as a notice about the weekly usage limit and, when run with `--debug`, a `Debug` marker. With more lines than that under the footer, the watcher misses the approval and the pane shows waiting until the approved tool has run. A larger depth is not safer: an open permission dialog shows the command or the diff you are asked to approve, which can itself contain `esc to interrupt`, and a watcher that looks too far up would mark the pane working while the request still waits for you. The watcher stops once the pane no longer waits, or when a newer `asking` takes over. A depth of `0` or an empty pattern makes `asking` the same as `waiting`.

### The Title Protocol

A process that cannot run tamed's commands, such as an agent inside a container, can set its pane's title instead. A title of `tamed waiting <label>`, `tamed working` or `tamed clear` runs that command for the pane; the label is letters, digits and spaces, and a label of spaces alone, as in a title that ends in `waiting` and a few spaces, names the agent `Agent`. The old prefix works the same, as `tmux-agent-status waiting <label>`, `tmux-agent-status working` and `tmux-agent-status clear`, and stays accepted with no end date. A `waiting` or `working` title also drops the pane's `@agent_resume`, which an agent that ran on the host earlier may have left.

Saving the title before and restoring it afterwards gives the pane its own title back:

```bash
printf '\033[22;2t\033]2;tamed waiting %s\033\\\033[23;2t' 'Container Agent'
```

A title of `tamed resume <agent> <id>` records the conversation such an agent holds in `@agent_remote_resume`, so that other tools can resume it where the agent runs. It marks nothing and drops `@agent_resume`, since that conversation is not on the host. The agent's name is lower-case letters, digits and dashes and starts with a letter; the id is letters, digits, `-` and `_` and starts with a letter or a digit; the whole title is at most 160 characters. tamed ignores any other, because a tool puts the id into a command and a title can come from any machine the pane shows. The old prefix has no such title. Send it before `tamed working` at each prompt, and after `tamed clear` when a session starts, since `clear` drops the conversation:

```bash
printf '\033[22;2t\033]2;tamed resume claude %s\033\\\033[23;2t' "$session_id"
```

### Pane Options

Read them with `tmux display-message -p -t <pane> '#{@agent_waiting}'`.

| Pane option | Holds |
| --- | --- |
| `@agent_waiting` | Epoch seconds since the pane has been waiting; only one of `@agent_waiting` and `@agent_working` is set |
| `@agent_working` | Epoch seconds since the pane has been working |
| `@agent_label` | Who is waiting, such as `Claude Code` |
| `@agent_title` | The agent's title without its leading symbol, taken from the pane's title when that starts with a symbol, as in `✳ Fix the tests`, each time tamed marks the pane and when the title changes while the agent runs. It can be a title an earlier program left in the pane (see [Known Limitations](#known-limitations)) |
| `@agent_command` | The pane's command when it was marked; a shell in front instead means the agent has gone |
| `@agent_asking` | `<token> <depth> <pattern>` while the watcher of `asking` runs |
| `@agent_suspended` | `<pid> <working\|waiting> <since> [label]` while the agent is stopped with Ctrl-Z |
| `@agent_resume` | `claude <session id>`, written by the Claude Code adapter, so that other tools can resume the conversation. It stays on the pane after the agent has gone, so a tool that should resume only the agents still running checks `@agent_waiting`, `@agent_working` or `@agent_suspended` as well. A `waiting` or `working` title drops it, since the agent that sends titles is another one, such as an agent in a container, whose conversation this is not |
| `@agent_remote_resume` | `<agent> <id>`, such as `claude <session id>`, from a `tamed resume` title: the conversation of an agent that does not run on the host, such as one in a container. Resume it there, not on the host. It stays after the agent has gone, as `@agent_resume` does, until a `clear` title, or until Claude Code starts or gets a prompt on the host in that pane. At most one of the two is set |

### Formats

Global options to expand with `#{E:...}`, as in `#{E:@agent_window_suffix}`.

| Format | Shows |
| --- | --- |
| `@agent_status_right` | tamed's part of `status-right` while the names take at most 60 columns and leave at least 100 columns of the client beside them: the sessions with waiting agents, ` · ` between their names, and the number of working ones |
| `@agent_status_right_compact` | tamed's part of `status-right` on a client narrower than 100 columns, and on a wider one when the names would take more than 60 columns or leave less than 100 beside them: ` <n> waiting ` in black on orange and `<n> working`, counting agents instead of naming sessions |
| `@agent_window_suffix` | ` (<title> waiting...)`, the title cut to its first 32 columns and `…` when it is longer, or ` (<n> waiting...)` when several panes of the window wait; tamed puts it after window names |
| `@agent_session_waiting` | Not empty when the session has a waiting agent |
| `@agent_session_working` | Not empty when the session has a working agent |
| `@agent_window_waiting` | The number of waiting agents in the window |
| `@agent_working_count` | The number of working agents on the server, counting a window that several sessions share once |
| `@agent_waiting_count` | The number of waiting agents on the server, counting a window that several sessions share once |
| `@agent_minutes` | Whole minutes since the pane started waiting or working, `0` while that start lies ahead of the clock |
| `@agent_age` | Those minutes as `5m` or `1h05m` |
| `@agent_tree_state` | ` (waiting <age>)` or ` (working <age>)` for the pane |
| `@agent_tree_waiting` | ` (<title> waiting <age>)` for a waiting pane |
| `@agent_tree_working` | ` (<title> working <age>)` for a working pane |
| `@agent_session_tree_format` | The format of tamed's trees, for `choose-tree -F '#{E:@agent_session_tree_format}'` |

## Linux

tamed behaves the same on Linux, apart from two checks that ask macOS, the `awk` that reads `asking`'s pattern and the program that opens links. For the checks, tamed looks for the commands rather than at the system, so the same holds wherever they are missing:

- Without `lsappinfo`, a client that shows the pane's window counts as looking at the pane, so it gets no bell even when its terminal is in the background
- Without `sysctl -n kern.waketime`, there is no wake to account for: a working agent that printed nothing across a sleep counts as waiting soon after the wake, instead of getting the full quiet period

Without `tccutil`, `tamed-macos` starts no Documents watcher, and `tamed-macos option-as-meta` says that it needs macOS.

Following a link, or a file that is not text, opens it with `xdg-open` where it is installed and `open` otherwise, since on Linux `open` can be another program, such as `openvt`. A terminal hyperlink to a picture, a sound, a film or a PDF opens only where `file` is installed, as it is on macOS but not on every Linux, such as Debian's slim images.

The approval watcher matches `asking`'s pattern with the system's `awk`. On Debian 12 that is mawk 1.3.4 20200120, which reads no interval expressions such as `{3}`, so a pattern without them is the one that works the same everywhere (see [Depth and Pattern](#depth-and-pattern)).

## Known Limitations

- After a denied request, the watcher keeps checking until the next prompt you type, the next tool batch or the task notification that reports the agent that asked, or until the agent exits
- A turn of Claude Code that asks you something while a background subagent or workflow runs, but whose last message does not end in a question mark, as when a statement follows the question or the question is put as a request, leaves the pane working, without a bell, until the work has reported and that turn has ended. The other way round, a last message that ends in a question mark without asking anything, as a title or a line of output given without quotes or code marks can, marks the pane waiting and rings, and the pane stays waiting through the subagent's tool batches until the work has reported or you type a prompt
- After you approve a background subagent's request, the pane shows waiting until the subagent's tool batch ends or it asks again: Claude Code's footer shows no busy text while only a background agent works, so the watcher cannot see the approval
- A subagent's request that ends without a tool batch, as when the subagent is stopped, counts as open until the next prompt you type or the task notification that reports that subagent, and until then no tool batch, and no turn that Claude Code starts to report other background work, marks the pane working
- A second Claude Code started in the same shell while one is suspended takes over the suspended one's marks
- A Claude Code started from a pane whose Claude Code is waiting, as by a background shell of its conversation or with `!` at its prompt, takes the pane over, as `/clear` and `/resume` do, since tamed cannot tell it from them: the pane shows its states, rings when its turn ends and records its conversation, and while it works the first conversation's hooks change nothing. Your next prompt once it has stopped records your conversation again
- An agent brought back with `fg` less than a second after another program of the same name that sends tamed nothing has exited in its pane, as when the two are typed on one line, `<program>; fg`, or `fg` is typed while that program still runs, shows neither waiting nor working until its next hook marks it afresh, or until tamed next looks at the pane, as it does two seconds after a window is opened or closed in its session, a window is swapped or the pane is moved, and when tamed loads again. tmux looks at a pane's command once a second and finds the agent's name in front both before and after, so nothing tells tamed that the agent is back
- `esc to interrupt` is Claude Code's footer text; if Claude Code changes it, the pattern in `share/claude-code-hooks.jq` changes with it
- Each Claude Code hook has the five seconds its timeout gives it. On a machine so loaded that a hook's `tmux` calls take longer, as only a load average many times the number of cores has shown, the hook may not finish, so the pane can miss that event's mark or bell until the next hook. The limit stays, since it also stops a hung tmux server from holding Claude Code up
- Not ringing the bell for a pane on screen relies on macOS `lsappinfo`; on Linux, a client that shows the pane counts as looking at it
- A popup that covers the whole client, the status line included, hides the waiting message. If the client shows the agent's window, tamed counts it as looking at the pane, so it gets no bell either; on macOS, only while its terminal is the frontmost application. A popup that leaves the status line visible, such as one 80% high, still shows the message; the switcher and the palette take the whole height of a client of fewer than 12 lines, and so hide it there
- A client suspended with `prefix C-z` gets neither the message nor the bell. After `fg`, its status line shows the waiting agent, naming its session or, on a client narrower than 100 columns or in place of names that do not fit, counting it
- tamed sets the global `pane-title-changed` hook, which replaces any `pane-title-changed` hooks set before it loads; its other hooks use index 42 and leave yours alone
- tmux keeps a pane's title after its program exits, so the trees show an exited agent's last title, with no state
- An agent that starts in a pane, or that clears or resumes its conversation, takes the title the pane has then, when that starts with a symbol as Claude Code's titles do, until it sets its own. So a new agent can show the previous agent's title at first, and an agent that clears or resumes its conversation can show the old conversation's title. A shell that sets the title, such as zsh or fish with a title hook, avoids the previous agent's title and the leftover title in the trees. It does not help after Claude Code's `/clear` or `/resume`, since the shell does not run while the agent does
- A title or a name holding tmux style markup, such as `#[bg=red]`, shows as text in what tamed adds: the titles in window names, the states in the trees, the waiting sessions in the status line, the sessions menu and the messages. Where the pane's title, a window's name or a session's name itself is shown, it is styled. The trees show them as tmux's own trees do, so there the title after a pane or window, a window's name in its row and the group a grouped session belongs to are styled, and so is a session's name at the start of its row, which tmux draws itself. The same goes for the trees' preview, pane borders and tmux's default `status-right` and window list
- tmux's message log (`prefix ~`) shows each `#` in the tools' messages twice. tmux draws a message as it draws the status line, `##` as one `#` and `#[fg=red]` as a style, even a message it does not expand as a format, so tamed doubles each `#` for the message to read as written, and the log keeps the doubled text, as it does for the bookmarks' messages
- On a narrow client a row of the sessions menu can end in `>` although nothing in it is cut: tmux counts the colours of the row's note, and every byte of an accented letter or a wide character, toward the menu's width, and only the agent's title gives way to avoid the mark. A row of the bookmarks menu whose session or window name holds accented letters or wide characters can end in `>` the same way, since tamed cuts the end of a name only when the name is too wide to show
- On a client too short for every saved workspace, the workspaces menu and its Delete menu list the first ones and `and <n> more`; the others can be restored or deleted only from a taller client, or once fewer are saved
- On a client too short for every bookmark, the bookmarks menu lists the first ones and `and <n> more`; the others can be reached from it only on a taller client, or once fewer are bookmarked
- In the trees, a session's working agents show beside a waiting one only as far as the client's width allows. The trees cut each row at the client's right edge, and the working agents, listed last, go first, so on an 80-column client a waiting agent's long title can leave no room for them. The sessions menu lists them on rows of their own instead, where the colours count toward the width: on an 80-column client the title of an agent beneath a session keeps at most 14 characters while the agent has worked under ten minutes and 19 while it has waited as long, fewer when it holds accented or wide characters or a `#`, and is shortened with `…` beyond that
- On a client too short for every row of the sessions menu, the rows beneath the last session listed can drop while the session's own row stays, and nothing on it says that it holds more agents than it shows: only `├` on its last row listed, where `└` would end its rows, and the `All sessions` row below. The tree under the menu, `prefix s` and `prefix w` show every agent, and `prefix a` reaches each waiting one
- The waiting message closes at the first key pressed in a client, as every tmux message does, so while you type in another pane it shows only briefly; the bell, the status line and the window name keep showing the waiting agent. tmux can keep a message open through key presses only by discarding those keys
- A window linked twice into one session can count each of its agents twice, in the waiting message's ` (+<n> waiting)` as in the status line's `<n> working` and, where the status line counts the waiting agents, its ` <n> waiting `, and so can a window shared by sessions whose names hold a comma, such as `a,b` and `a`
- tmux keeps one current window per session, so `prefix a` or a pick from the sessions menu also changes the window that every other client of that session shows. Grouped sessions, made with `new-session -t`, give each client a view of its own
- A menu or a tree belongs to the window it opens in, not to the client: it shows on every client that shows that window and any of them can use it, so when one client closes it, it closes for all, and the keys the others type next reach the pane
- The sessions menu shows the sessions as they were when it opened, since tmux cannot change a menu while it is open. An agent that starts waiting meanwhile still shows its message and rings the bell beneath the menu, and the menu lists it the next time it opens
- Only the first key typed before the sessions, bookmarks or workspaces menu opens reaches the menu; the others are dropped, and so are the keys that arrive together with `d` on the workspaces menu. Only the client that pressed the menu's key is held: what another client showing the same window types before the menu opens still reaches the tree. Once the menu is open, the client is back in the `root` key table even when the `key-table` option names another
- With `mouse` on, a click on a row of the sessions, bookmarks or workspaces menu closes the menu without picking the row and leaves the tree under it, which `q` or Escape then closes. tmux lets a menu opened from a key take the mouse only when it is opened with `display-menu -M`, and such a menu opens with no row selected, so the sessions menu could no longer open with your own session selected
- tmux fires no hook when `x` in a tree kills a pane that shares its window with other panes, when `respawn-window -k` kills a window's other panes, or for anything a command run inside another hook does, such as a `kill-session` in a `client-detached` hook. A client attached to another session keeps showing the agent or session that went until its next `status-interval` tick, or with `status-interval` at `0` until something redraws every client, such as an agent changing state
- Keys that reach tmux together with `prefix O`, as from a paste or a macro that sends them in one go, never reach the switcher: tmux gives a popup only the keys it reads once the popup is open, and holds the others until it closes, when tamed drops them. A prefix key among them still acts as the prefix once the switcher closes, and the keys after the one that follows it reach the pane. When tmux finds no bracketed paste in the terminal's description, it takes keys that arrive together as a paste and hands them to the pane whatever the key table, so most of them still reach it. Once the switcher has closed, the client is back in the `root` key table even when the `key-table` option names another. An Enter that reaches the switcher before `fzf` has started in it takes the top row, as an Enter pressed once the list shows does: the switcher's first step stops the terminal from turning Enter into a line feed, which `fzf` reads as `Ctrl-J`. Only an Enter in the few milliseconds before that step, while the popup's shell starts, still arrives as `Ctrl-J`: it is lost, or, when the list is already there, moves down a row, so that the next Enter takes the second row. A `Ctrl-J` you type still moves down a row, as `fzf` binds it
- Keys that reach tmux together with `prefix P` never reach the palette and are dropped once it closes, as with `prefix O`: a prefix key among them still acts as the prefix once the palette closes, a terminal without bracketed paste in its description hands most of them to the pane, and an Enter in the few milliseconds before the palette's first step, while the popup's shell starts, still arrives as `Ctrl-J`, which is lost or, when the list is already there, moves down a row, so that the next Enter runs the second binding. A later Enter that reaches the palette before `fzf` has started in it runs the binding on the top row, the first of the list when nothing has been typed, when `fzf` has listed the bindings by the time it reads the key, and otherwise closes the palette and runs nothing; it never runs the second row. Once the palette has closed, the client is back in the `root` key table even when the `key-table` option names another. Keys typed straight after Enter in the palette are dropped while it closes; the few that tmux reads after that and before the chosen binding has opened its prompt, menu or popup wait until that closes and then reach the pane, as keys typed together with the binding's own key do
- Keys that reach tmux together with `prefix F` never reach the search and are dropped once it closes, as with `prefix O`: a prefix key among them still acts as the prefix once the search closes, a terminal without bracketed paste in its description hands most of them to the pane, and an Enter in the few milliseconds before the search's first step, while the popup's shell starts, still arrives as `Ctrl-J`, which is lost or, when the list is already there, moves down a row, so that the next Enter goes to the second row. A later Enter that reaches the search before `fzf` has started in it goes to the top row, the newest line of the pane you are in when nothing has been typed, when `fzf` has listed the lines by the time it reads the key, and otherwise closes the search; it never goes to the second row. Once the search has closed, the client is back in the `root` key table even when the `key-table` option names another
- Keys that reach tmux together with `prefix J` never reach the notes finder and are dropped once it closes, as with `prefix O`: a prefix key among them still acts as the prefix once the finder closes, and a terminal without bracketed paste in its description hands most of them to the pane. Once the finder has closed, the client is back in the `root` key table even when the `key-table` option names another. An Enter that reaches the finder before `fzf` has started in it opens the note on the top row, as an Enter pressed once the list shows does, and waits for the list first when no row is listed yet: the finder's first step stops the terminal from turning Enter into a line feed, which `fzf` reads as `Ctrl-J`. Only an Enter in the few milliseconds before that step, while the popup's shell starts, still arrives as `Ctrl-J`: it is lost, or, when the list is already there, moves down a row, so that the next Enter opens the note on the second row. Keys typed straight after Enter in the finder, before the note's editor has opened, are dropped rather than reaching the editor
- A click on a terminal hyperlink follows the link's target, which the text on screen need not show, as in any terminal that opens hyperlinks; with `@tamed_follow_click_key` empty, links are followed only from copy mode, where `O` on a hyperlink follows its target too
- A hyperlink's file that is not text opens only when it is a picture, a sound, a film or a PDF named like one, or lies in the notes folder, even when the link's text shows the file's name, as `ls --hyperlink` prints it, since tamed cannot tell that text from any other; select the name and press `O` to open such a file. A picture or a PDF without one of the listed extensions, or with another one, does not open from a hyperlink. A link counts as no file of the notes, wherever it points, and a file under a folder of the notes that is a link counts as lying where that link leads
- `O` follows a link or path under the cursor only as far as eight rows beyond the screen and about 7,000 bytes around the cursor; past that it says to select it first. It joins the rows that tmux wrapped, not lines that a program broke itself, and a name whose wide character did not fit in the last column of a row reads as two words, since the terminal leaves that column empty
- A name that starts with a bracket or a quote and is itself wrapped in punctuation or followed by it, as in `"[id].tsx"` or `[id].tsx,`, loses its first character before its last and is not found; select the name and press `O` to open it
- A word is read as a `grep -n` hit before the punctuation at its end is taken off, so with files named both `notes` and `notes:42`, the word `notes:42:7:`, as a compiler prints a line and a column, opens `notes` at line 42, while `notes:42:7` opens `notes:42` at line 7; select `notes:42:7` and press `O` to open the second
- `O` follows a link or path inside a longer word only with the cursor on it, and only when the whole word is no link and names nothing: with the cursor on `DOCS_URL` in `DOCS_URL=https://example.com`, or inside the round brackets at the end of `url=https://en.wikipedia.org/wiki/Tmux_(software)`, it follows nothing, and the `grep -n` hit `docs/guide.md:12:https://example.com/x` opens the file at line 12 wherever the cursor is in it. The part ends only at a quote, a backtick or the end of the word, so a link that a `,`, `|` or `>` ends inside the word, as in HTML, is not found; select the link and press `O` to open it
- A Markdown link's target ends at the first `)` that closes no pair of round brackets, and only pairs one level deep count, so `[text](a(b(c)))` follows `a(b(c`; a title in round brackets, `[text](target (title))`, stays part of the target
- A wikilink written straight after a web address, with no space between, as in `[site](https://example.com)[[Plan]]`, is taken for part of the address: `O` on it follows the address and makes no note. Select `[[Plan]]` and press `O` to open the note
- A restore knows the numbered sessions it brought back only while that server runs, since `@tamed_workspaces_restored` is a session option and the saved files do not hold it: after the next restart, a workspace saved by the server before the last one brings its numbered sessions back again, beside the same sessions restored from the automatic save. A new terminal's shell is told apart by its folder as text, so a shell in the home folder reached through a link, or written with a trailing `/`, comes back under a free number
- When tmux cannot tell a pane's folder, as on macOS while a pager reads from a pipe or a program run as another user is in front, following a relative path takes it from the folder the pane was started in, which is not where the shell is once it has changed folder
- The pane search puts the cursor on a typed word only where tmux's own search finds it in the chosen row, so a word that fzf matched by folding an accent, as `cafe` for `café`, or by the case of an accented letter, as `école` for `ÉCOLE`, leaves the cursor at the start of the row unless a later word typed is in it
- The pane search looks for the chosen row again only when the row at its old place reads differently, so a row that moved, with a row of the same text now at its old place, is missed. Of rows that read the same and have the same five rows above and below, it takes the one nearest the old place. A row of a line that wraps differently because the terminal changed size while the search was open, or because Enter closed a tree that had zoomed the row's pane, is reached by its old place
- tmux 3.8 cuts a selection of whole lines in copy mode, made with `V`, back to the cursor whenever a user option changes before you copy it, so `Enter`, or `C` for a clip, takes the last line only up to the cursor. The workspaces' automatic save changes no option, and the note of a new conversation, `@tamed_workspaces_resume`, is set only in the same moment as the agent's own `@agent_resume`, but tamed still sets one when an agent changes state and when sessions, windows or panes close or move
- A window you zoomed yourself, with `prefix z`, and then opened a tree in, as with `prefix s`, is saved as not zoomed when an automatic save falls while the tree is open, as one that a session made elsewhere starts, and stays so in the file until the next automatic save: a tree zooms a window too, and tmux does not tell whose zoom it is
- A folder whose name ends in a line break is saved without it, since the shell drops a command's last line breaks, so its pane comes back in the home folder
- A workspace saved by tamed 0.4.0, or by the setup script before it wrote such folders in octal, holds every folder as it is. Opening it leaves out a pane whose folder's name holds a tab and the parts of a row that a line break in a folder's name split, but a folder's name that lays out a whole row after a line break still comes back as that row, and a row of the setup script's whose folder holds one tab has tamed's 14 fields and comes back with its fields moved along, until the workspace is saved again
- The editor of the notes and of following is a pane of its window, not a popup of one client: every client that shows the window sees it, it stays open when the terminal closes, and `prefix N`, `O` or a click on its file goes back to it. A clip made while today's note is open in it is added to the file, but the editor shows the clip only once it reads the file again, as `:e` does in vim, and saving before that can write over the clip. The second click of a double click on a hyperlink to a file reaches tmux's own double-click binding, which a popup used to swallow: it selects the pane under the mouse, the editor's or the one behind it, and, unless the program there reads the mouse, copies the word under it

## Upgrading from tmux-agent-status

tamed grew out of a configuration with the commands `tmux-agent-status` and `tmux-agent-status-claude` in `~/.local/bin` and the settings of `tmux-agent-status.conf` in `~/.tmux.conf`. A setup wrote those settings there as a block between `# BEGIN ANSIBLE MANAGED BLOCK FOR TMUX-AGENT-STATUS` and `# END ANSIBLE MANAGED BLOCK FOR TMUX-AGENT-STATUS`; a configuration made by hand may source the file instead. To move to tamed:

1. Remove those settings from `~/.tmux.conf`, the whole block or the line that sources `tmux-agent-status.conf`, and stop whatever wrote the block from writing it again. Load tamed through TPM or `run-shell` instead, and reload. On a running server tamed replaces the old configuration's hooks and subscriptions and keeps the marks. It leaves the old `status-right`, which names the waiting sessions at every width; to get tamed's, which counts the agents on a client narrower than 100 columns and in place of names that do not fit, run `tmux set -gu status-right` before you reload, or restart the server (see [The Status Line on a Narrow Client](#the-status-line-on-a-narrow-client))

   The old tree format showed `@bookmark_pane_flag`, `@bookmark_window_flag` and `@bookmark_session_flag` in front of each pane, window and session, where tamed's shows `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix`. tamed's [bookmarks](#tools) show their own flags there and take over the bookmarks the old flags showed, so the stars stay in the trees without any setting. A prefix set to exactly an old flag, as 0.2.0's README advised, is replaced by tamed's, so those lines can go

2. Install the hooks under the new name, through the links described in [The Claude Code Hooks](#the-claude-code-hooks), and remove the old ones. `--remove` matches any part of a command, so the old core's path also removes the hooks that call `tmux-agent-status-claude`; give the path as your settings spell it:

   ```bash
   ~/.local/bin/tamed-claude install --remove ~/.local/bin/tmux-agent-status
   ```

3. Point the old names at the new commands, for anything else that still calls them. They keep working through links for this release:

   ```bash
   ln -sf ~/.tmux/plugins/tmux-tamed/scripts/tamed ~/.local/bin/tmux-agent-status
   ln -sf ~/.tmux/plugins/tmux-tamed/scripts/tamed-claude ~/.local/bin/tmux-agent-status-claude
   ```

Containers that set titles with the `tmux-agent-status` prefix need no change. See [`CHANGELOG.md`](CHANGELOG.md) for everything that changed.

## Development

### Prerequisites

- `tmux`: 3.8
- `docker`: 29 (any engine, for example colima)
- `vagrant`: 2.4.9, for the development box
- `ansible`: 2.21 (`ansible-core` with `community.general`), for provisioning the development box
- `packer`: 1.16, only for building the images by hand

### Quick Start

```bash
vagrant up
vagrant ssh
bin/test
```

The box has every tool `bin/test` needs. On the host, `./test.sh` runs the same gate in the builder image and needs only Docker.

### Run the Quality Gate

`./test.sh` runs `bin/test` in the builder image, with the checkout mounted. Work is finished when it passes.

```bash
./test.sh
```

On macOS, `bin/test` also runs directly and covers the macOS-only parts:

```bash
bin/test
```

### Run Tests

Watch mode for development:

```bash
tox -e watch
```

### Format Code

```bash
tox -e format
```

### Run Locally

A private tmux server with the plugin loaded from the checkout and a fake agent in a pane; `-c` first removes what earlier runs left behind:

```bash
bin/run-local -c
```

### Lint Infrastructure

Shell scripts:

```bash
shellcheck -x ./*.sh bin/*
shfmt -d -i 4 -ln posix ./*.sh bin/*
```

`bin/test` runs the same two checks on every tracked file whose first line is `#!/bin/sh`, the plugin's own scripts included.

Ansible playbooks:

```bash
ansible-lint -p infrastructure/ansible/playbook-*.yml
```

For the rules, how tamed works and the test conventions, see [`.claude/CLAUDE.md`](.claude/CLAUDE.md).

## Claude Code Skills

This project includes custom [Claude Code](https://docs.anthropic.com/en/docs/claude-code) skills to help with common development tasks. Use these slash commands in Claude Code:

| Command | Purpose |
|---------|---------|
| `/specify <feature-description>` | Write a feature specification to `.specs/<feature-name>/SPEC.md` |
| `/plan <spec-name>` | Turn a specification into a TDD task list by part of the plugin |
| `/test-generator` | Generate scenario tests following the one-assertion-per-test rule |
| `/self-documenting-refactor` | Refactor shell, tmux formats and Python to eliminate comments |
| `/test-driven-development` | Follow the TDD red-green-refactor cycle |
| `/systematic-debugging` | Find the root cause before fixing |
| `/verification-before-completion` | Run `./test.sh` before claiming completion |
| `/sequential-thinking` | Break down complex problems into sequential reasoning steps |

These skills can also be triggered by natural language (for example "add a scenario for", "remove comments from"). See [`.claude/skills/README.md`](.claude/skills/README.md) for full details.

## Contributing

When contributing to this project:

1. Review [`CONTRIBUTING.md`](CONTRIBUTING.md) for the workflow and [`.claude/CLAUDE.md`](.claude/CLAUDE.md) for the rules
2. Specify a new feature first with `/specify` and `/plan`
3. Write the failing scenario test first
4. Keep the plugin POSIX sh, free of comments and of hard-coded paths
5. Follow the one-assertion-per-test rule
6. Finish with `./test.sh`

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

The MIT License allows you to freely use, modify, and distribute this project in your own projects, including commercial applications, with minimal restrictions.
