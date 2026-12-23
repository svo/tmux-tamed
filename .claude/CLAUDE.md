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
- `ps`, `sed`, `awk` and `date` differ between BSD and GNU; use only the forms both accept. Debian's `awk` is mawk 1.3.4 20200120, which takes the braces of an interval expression such as `{3}` as plain characters, so a regular expression for `awk` has none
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
| `@agent_title` | The agent's title without its leading symbol; shown in trees, window names and messages. `start_waiting`, `working` and the `pane-title-changed` hook take it from a `pane_title` that starts with a symbol and a space, so a title the pane still holds from an earlier program counts until the agent sets its own |
| `@agent_command` | `pane_current_command` when the pane was marked; a shell in front that differs from it means the agent has gone |
| `@agent_asking` | `<token> <depth> <pattern>` while an approval watcher runs |
| `@agent_suspended` | `<pid> <working\|waiting> <since> [label]` while the agent is stopped with Ctrl-Z |
| `@agent_resume` | `claude <session id>`, written by the Claude Code adapter so that other tools can restore the conversation. `forget` leaves it, so it stays after the agent has gone (`test_should_keep_the_resume_id_when_the_agent_is_gone`). A `waiting` or `working` title unsets it, since the agent behind a title is not the one that wrote it (`TestTitleAfterAHostAgentHasGone`) |
| `@tamed_claude_askers` | The Claude Code adapter's own, not part of the contract: the agents with a question or a permission request open, `main` or a subagent's `agent_id`, separated by spaces |

### Commands

Commands run as `tamed <command>`. They need `TMUX`, and `TMUX_PANE` for everything except `watch` and `check`, and they print nothing (`exec >/dev/null 2>&1`).

**Called by agent hooks:**

| Command | Effect |
| --- | --- |
| `waiting [label]` | Marks the pane waiting, keeping an earlier waiting time. When the pane becomes waiting it announces it: every client gets a message, `<label> waiting: <session> › <window>[ › <title>][ (+<n> waiting)]`, for five seconds, until its next key press or until the next message replaces it, shown with `-C` so that its panes keep updating (hard-won fact 18), and every client's terminal gets a bell, unless that client shows the window, the pane is not hidden behind a zoomed pane, and the client runs inside the frontmost application (macOS `lsappinfo`). `<n>` counts the other waiting panes inside the message's own format, so that no process joins the title protocol's foreground path (hard-won fact 16): each pane once, in the first session of its `window_linked_sessions_list`, by the rule `@agent_working_count` and `@agent_waiting_count` use, that session's name quoted with `q:` so that a name holding a glob character, such as `main*`, matches only itself (`TestWaitingMessageCountBesideASessionNamedAsAPattern`), less the announced pane when it is marked waiting, so that the count stays right when the pane stops waiting before the message shows (`TestWaitingMessageOfAnAgentWorkingAgainBeforeItShows`); nothing is shown when `<n>` is 0. `scripts/tamed` spells the rule out again because it reads none of the formats `share/tamed.conf` sets, so a change to the rule must be made in all three places. On a Mac the count added about 0.7 ms per client with 20 sessions holding a waiting agent, and 2.7 ms with 100. tmux shows one message per client, so when panes start waiting close together only the last message can be read; the count, the bells, the message log (`prefix ~`) and, once the message closes, the status line tell of the others. tmux cuts a message at the client's width, so the count is the first part a narrow client loses; the message log keeps the whole text, but only among its last `message-limit` entries, 1000 by default, which the commands tmux logs share |
| `asking <label> <depth> <pattern>` | Does what `waiting` does, then starts an approval watcher (`answered`). The watcher checks every second for the first minute, then every five seconds; each time it looks for `pattern`, an extended regular expression as the system's `awk` reads it, in the last `depth` lines, counted up from the last non-blank one. It runs `working` as soon as the pattern shows, and stops once the pane is no longer waiting on that request |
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
| `next <client>` | `prefix a` | Goes through the waiting panes in the order they started waiting, skipping the current pane: from a pane that is not waiting to the longest waiting, from a waiting pane to the one that started waiting after it, from the newest back to the longest waiting; says `No other agents waiting` when there is none. Panes that started waiting in the same second go in the order they were created, lowest pane number first, compared as numbers (`%9` before `%10`): `sort -t %` and `awk` read the number after the `%`, so neither tmux format changes (`display-message` passes its template through `strftime`, where a `%` would need doubling). It switches with `switch-client -Z`, which keeps a zoomed window zoomed and moves the zoom onto a hidden agent, as tmux's own trees do; without `-Z` a window zoomed on another pane lost its zoom. In the same `tmux` call, after the switch, `if -F` sends `q` to the pane it leaves when that pane's `pane_mode` matches `^(tree|client|buffer|options)-mode$`, tmux's pickers on `s`, `w`, `D`, `=` and `C`; `q` closes each, and a picker opened with `-Z` removes on exit the zoom it added, which it adds only to a split window that is not zoomed already, so a zoom set before it opened stays. The check comes four times, once for each of those modes, since tmux keeps a mode at most once in a pane's stack of modes and pops it at once on `q`, so pickers opened over one another all close. Copy and view mode stay open, with whatever lies under them, and a pane in no mode never gets the `q`. tmux 3.8's `switch-mode` on `Tab` and `BTab`, in a floating pane, stays open too: `q` only narrows its list, and Escape closes it. The switch comes first so that a failed switch, as when the agent's pane or the client has gone, leaves the picker open (`TestNextFromAnOpenTreeForAClientThatHasGone`). With no target it only shows the message |
| `sessions <client>` | `prefix S` | Opens a menu of sessions: those with waiting agents first, then those with working agents, each longest first, then the rest in index order. Picking one runs `leave`, which sends `q` to the pane when it is in `tree-mode`, closing the tree `prefix S` opened under the menu, then `switch-client -Z` to its agent pane, keeping a zoomed window zoomed as `next` does. The `Close` row is keyed `q`, so `q` closes the menu and the tree; Escape, `C-c` and `C-g` are tmux's own menu keys and close only the menu. A session stands for its longest waiting, or working, agent; of agents that started in the same second, within a session or across sessions, the pane created first, the lowest pane number, counts first, as in `next`. `earliest` keeps that number, and the rows are sorted under `LC_ALL=C` by group, time, pane number and the row's place in `list-sessions -O index`, so that the sessions that list one pane, grouped or through a linked window, come in the order they were created, the same on macOS and Linux; without that last key, `sort` fell back to comparing their whole lines, and so their session ids as text (`$10` before `$8`). A row's note names the agent the session stands for, its age and `+<n>` for its other agents in the same state; `agents` counts them. The note of a session with a waiting agent also ends in `, <n> working` when the session has working agents, counted by the same `agents`. Each row fits the client's width: the working count gives way first, then the agent's title, so that tmux never cuts the session's name (hard-won fact 20). `(attached)` is `session_attached`, so it marks every session a client shows, not only the requesting client's, as tmux's own session tree does and the tree format copies; with tmux's default `status-left`, `[#{session_name}] `, the client's own session is the one in brackets at the left of its status line, since tamed's ` waiting: ` part, from 100 columns up, names sessions too, and the menu opens on it (`-C`) when no agent waits |

### What observe acts on

The condition format evaluates, per pane, to one of these values. `observe` receives the new value whenever it changes.

| Value | Meaning | What `observe` does |
| --- | --- | --- |
| `gone` | The pane is dead, or a shell other than the agent's recorded command is in front | If the agent's process is stopped on the pane's terminal, parks the marks in `@agent_suspended`; otherwise forgets the pane |
| `quiet` | Working, but no output for `@tamed_quiet` seconds (15 by default), counted from the start of work when the pane has never printed (hard-won fact 21) | Waits two seconds, looks again, then marks the pane waiting from its last output time, or from the start of work when it has never printed, without announcing. The pane then stays waiting, even if it prints again, until a hook runs `working`, since a waiting pane's value is only `waiting` or `gone`. A `waiting` or `asking` before then keeps the quiet mark's time and, finding no `@agent_label`, sets it and announces |
| `live` | Working, with recent output | Nothing |
| `waiting` | Waiting, with the agent still in front | Nothing |
| `suspended` | Parked, with the shell still in front | Forgets the pane if the parked process has died; otherwise nothing |
| `resumed` | Parked, with the agent's command back in front | Restores the marks with their original times, without announcing, and restarts the approval watcher if a request was still open |
| (empty) | Unmarked | Nothing |

### The settings the plugin applies

`tamed.tmux` checks the server's version and reads the options and the user's formats, then, in one `tmux` call, writes `@tamed_command` (the absolute path of `scripts/tamed`) and the effective `@tamed_quiet`, sources `share/tamed.conf`, adds tamed's parts to the user's formats, binds `s` and `w` and starts `watch`. It binds `@tamed_menu_key` and `@tamed_next_key` afterwards, each in a call of its own, so that a key tmux does not know costs only its own binding. `share/tamed.conf` holds what depends on no option: the formats and the hooks. Hooks and keys call the command as `#{q:@tamed_command}`, which `run-shell` expands and quotes when it runs.

- **Formats**, as global options other tools read: `@agent_session_waiting`, `@agent_session_working`, `@agent_window_waiting`, `@agent_window_suffix`, `@agent_working_count`, `@agent_waiting_count`, `@agent_status_right`, `@agent_status_right_compact`, `@agent_minutes`, `@agent_age`, `@agent_tree_waiting`, `@agent_tree_working`, `@agent_tree_state`, `@agent_session_tree_format`. The tree format shows `#{E:@tamed_tree_pane_prefix}`, `#{E:@tamed_tree_window_prefix}` and `#{E:@tamed_tree_session_prefix}` in front of each pane, window and session. Its session row lists `@agent_tree_waiting` for every pane of every window, then `@agent_tree_working` for every pane of every window, so that every waiting agent comes before every working one, whatever its window; a window row lists `@agent_tree_working` at its end, after its flags, only when `@agent_window_waiting` is not `0`, since a window with one pane already shows that pane's title after its flags and would otherwise show it twice. There the row's style goes back to `#[default]`, or the marked window's colour, so that the working titles look like the waiting ones, and the right edge of a narrow client cuts them before the flags
- **Window names**: unless `@tamed_window_names` is `off`, both window-status formats get `#{E:@agent_window_suffix}` right after their first `#W` or `#{window_name}`, or at the end, unless they already contain it; it shows ` (<title> waiting...)` or ` (2 waiting...)`
- **Status line**: unless `@tamed_status` is `off`, `status-right` gets `#{?#{e|<:#{client_width},100},#{E:@agent_status_right_compact},#{E:@agent_status_right}}` in front, unless it already names `@agent_status_right` or `@agent_session_waiting`; `status-right-length` is raised to 120 when it is lower. tmux gives `status-left` and `status-right` their room before the window list, so that raise, not tmux, crowds out the window list: with a few sessions waiting, their names cut it on a client of about 120 columns or less and leave none of it at 80. On a client narrower than 100 columns, a fixed limit, the part therefore shows `@agent_status_right_compact`, the number of waiting agents (orange) and the working count, and otherwise `@agent_status_right`, the sessions that have waiting agents (orange) and the working count. tmux expands `status-right` for each client, so `client_width` is the width of the client the line is drawn for. The choice lives in the text put into `status-right`, not in `@agent_status_right`, so tools that read the format still get every name, and a reload finds `@agent_status_right` and adds nothing. For the same reason a reload leaves the `#{E:@agent_status_right}` an earlier tamed put in front, which cannot be told from a part the user placed: a running server picks the counts up when it restarts, or when `status-right` is set again before tamed loads
- **Key bindings**: unless `@tamed_trees` is `off`, `s` and `w` open session and window trees that show agent states; `@tamed_menu_key` (`S`) opens the sessions menu and `@tamed_next_key` (`a`) goes to the next waiting agent, and an empty key binds nothing. Nothing the user set is ever unbound or reset
- **Hooks**: `pane-title-changed` implements the title protocol and tracks the agent's title; before a `waiting` or `working` title marks the pane it unsets `@agent_resume` when that is set, so that no tool sees the mark beside a host agent's old conversation; `session-created` runs `watch`; `pane-created` clears marks a new pane inherits; `pane-moved` re-observes the moved pane after two seconds; `window-linked`, `window-unlinked` and `after-swap-window` run `check` after two seconds. To redraw every client at once, `pane-moved`, `window-unlinked` and `after-swap-window` then write `@tamed_redraw`, `window-linked` writes it when the window is now linked into more than one session, and `session-closed`, `session-renamed`, `after-kill-pane` and `pane-exited` only write it (hard-won fact 22). All but `pane-title-changed` sit at index 42

### The Claude Code adapter

`share/claude-code-hooks.jq` merges one command hook per event into Claude Code's `settings.json`. Each runs `<wrapper> <arguments>` with a five-second timeout:

| Event | Matcher | Command |
| --- | --- | --- |
| `SessionStart` | `startup\|resume\|clear` | `ready 'Claude Code'` |
| `UserPromptSubmit` | | `working` |
| `PreToolUse` | `AskUserQuestion\|ExitPlanMode` | `waiting 'Claude Code'` |
| `PermissionRequest` | | `asking 'Claude Code' 3 'esc to interrupt'` |
| `PostToolBatch` | | `working` |
| `Notification` | `permission_prompt\|idle_prompt\|elicitation_dialog\|elicitation_url_dialog` | `waiting 'Claude Code'` |
| `Stop`, `StopFailure` | | `waiting 'Claude Code'` |
| `SessionEnd` | | `clear` |

The filter is idempotent: it removes earlier hooks whose command contains the script's path or any path given after `--args`, as given or as `@sh` writes it between its quotes, adds its own, leaves other hooks alone, and prints nothing when the result equals the input. Any install command must therefore never replace `settings.json` with empty output. It writes the wrapper's path as it is when it holds only `A-Za-z0-9_./+:,@%-`, so ordinary paths keep their bytes, and through `@sh` otherwise, so that a folder with a space or a quote still gives the shell one word. It reads every value of its input and fails when there is more than one, as jq fails on input that is not JSON, so nothing after the first value is lost.

The wrapper, `scripts/tamed-claude`, reads `session_id`, `hook_event_name` and `agent_id` from the JSON on stdin when it runs inside tmux, and whether `background_tasks` lists an entry whose `type` is `subagent` or `workflow` and whose `status` is `running`. On `SessionStart` and `UserPromptSubmit` from the main agent (no `agent_id`) it sets `@agent_resume` to `claude <session id>`. It keeps the agents with a request open in `@tamed_claude_askers`, writing it only when it changes: `PreToolUse` and `PermissionRequest` add the agent (`main` when there is no `agent_id`), `PostToolBatch` removes it, the main agent's `Stop` and `StopFailure` remove `main`, and `UserPromptSubmit`, `SessionStart` and `SessionEnd` empty the list, so a request denied without a tool batch does not stay open for ever. On `Stop` with a running background subagent or workflow and an empty list it runs the core's `working` instead of the command it was given, on `PostToolBatch` it runs nothing while the list, without the agent whose batch ended, is not empty, and on a subagent's `PreToolUse` or `PermissionRequest` while that subagent is already the only one in the list it runs the core's `working` before the command it was given, so the new request announces (hard-won fact 17). Otherwise it runs the core command with the same arguments, finding it by dropping `-claude` from its own path, so links under the old names keep working.

`tamed-claude install [--remove PATH]... [SETTINGS]` runs the filter for the user and is the only part of the wrapper that prints. The hooks call the wrapper by the absolute path it was run as, links kept; the filter is found next to its resolved location. Since the wrapper runs that path without `-claude`, install refuses, changing nothing, when the path's name does not end in `-claude`, where the wrapper would run itself for ever, or when what sits next to it under the core's name is not an executable file, where every hook would fail unseen, or has the wrapper's own content (`cmp`), as a link, a hard link or a copy of it does, where the wrapper would again run itself. Whatever the setup, the wrapper exits 1 at run time instead of running itself when its name lacks `-claude`. Besides the `--remove` paths it removes the hooks of the core next to that resolved location, its folder spelled by `cd` and `pwd`, which drop a relative link's `..` but keep the links of the folders above, as a path typed by hand does. An install through a link therefore replaces one through the plugin's folder; the other way round it cannot know the links and needs `--remove`. It reads a missing file as `{}`, says the hooks are already installed when the filter prints nothing, writes through a temporary file next to the settings that keeps their mode, and changes nothing and exits 1 when jq fails, or when the settings lie behind more than 40 links: it follows links itself, to write through a linked `settings.json`, and a loop of links would otherwise keep it following them for ever.

The core (`scripts/tamed`, `tamed.tmux`) names no agent. Anything agent-specific lives in an adapter.

### Hard-won facts

1. **Locks.** tmux stops a `\;` sequence at the first failing command. `set-option -o` fails when the option is set and `show-options -v` fails when it is unset, so either one guards the rest of its sequence. See non-negotiable 6.
2. **Several observes at once.** The session subscription fires separately for every session. Grouped sessions and linked windows therefore start several `observe` jobs for one pane at the same time; the locks make sure only one of them acts.
3. **Process names.** `pane_current_command` is the name of the foreground process-group leader, and `ps -o ucomm` the name `stopped` reads, but each system cuts them differently. On macOS `pane_current_command` is cut to 15 characters and `ucomm` to 16. On Linux `pane_current_command` is the base name of the leader's first argument, from `/proc/<pid>/cmdline`, and is not cut, while `ucomm` is the kernel's name, cut to 15. So whichever of the two is shorter is a prefix of the other: `stopped` takes a stopped leader whose `ucomm` starts with `@agent_command`, as on macOS, or whose `ucomm` is at least 15 characters long, and so may have been cut, and is how `@agent_command` starts, as on Linux. Matching only the first way forgot, on Linux, the marks of an agent whose name is longer than 15 characters instead of parking them.
4. **Every `set-option` redraws every client.** While busy, Claude Code animates the symbol in front of its title about once a second, so `@agent_title` is updated only when the text after the symbol changes, and the update happens inside tmux without starting a shell: inside `pane-title-changed`, `if -F` and `set-option -p` without `-t` act on the hook pane. The one option written for its redraw alone is `@tamed_redraw`, once per tmux event that tamed would otherwise leave stale on other clients (hard-won fact 22).
5. **Claude Code's hooks and screen.** No hook fires when a permission request is approved: `PermissionRequest` fires when the dialog opens and `PostToolBatch` only once the tool has finished. `esc to interrupt` is in the footer only while Claude Code is busy and is hidden while the dialog is open; that is what `asking`'s depth and pattern look for. The footer is not always the last line: a live check saw two lines under it, a notice about the weekly usage limit and the `Debug` marker of `--debug`, which made the busy text the third line counted up from the last non-blank one, out of reach of a depth of 2; hence the adapter's depth of 3. Looking further up is not safer, because the dialog's own text, the Bash command or the Edit diff being approved, can contain the pattern: in synthetic compact dialogs at 80 columns a depth of 5 matched it, so 3 keeps two lines of margin. The real dialogs' heights are unverified. The `Notification` hook's `permission_prompt` does not fire after a quick approval. After `claude --resume` the title appears only once the session has started.
6. **Output activity cannot detect an approval.** The permission dialog redraws about twice a second, so output alone cannot tell an open dialog from work. Hence the footer pattern.
7. **Ctrl-Z looks like an exit.** It brings the shell to the front, exactly as the agent exiting does. The difference shows only as a stopped process-group leader on the pane's terminal, which is what `gone` checks before parking the marks.
8. **One subscription name.** Subscribing a session again under `@agent-watch` replaces both the condition and the command, so `watch` keeps exactly one subscription per session across reloads and upgrades from the old command path. The condition reads the quiet period as `#{?#{m/r:^[1-9][0-9]*$,#{@tamed_quiet}},#{@tamed_quiet},15}` when tmux evaluates it, and `inspect` reads the same format for the wake arithmetic, so a changed `@tamed_quiet` acts at once, a value set after loading that is not a positive whole number without a leading zero counts as 15 rather than stopping the shell arithmetic (`08` is no number there), and the core works without `tamed.tmux`.
9. **`set-hook` without an index replaces the whole array.** `share/tamed.conf` sets `pane-title-changed` that way, which drops any `pane-title-changed` hook set before it; the other hooks use index 42.
10. **A trailing `;` ends a command.** tmux reads an argument that ends in `;` as the end of a command and drops the `;`, and one that ends in `\;` as ending in a plain `;`. `tamed.tmux` therefore passes every key and format it got from the user through `literal`, which turns a trailing `;` into `\;`; without it, a key such as `M-;` stops the whole load and a format loses its last character. `scripts/tamed` has the same `literal` and passes every label, every `asking` request and every entry of the sessions menu through it; without it, a label or a pattern loses its last `;`, and a session whose name ends in `;`, listed without a note because it has neither a client nor an agent, keeps the whole menu from opening. The tests' `binding(key)` does the same.
11. **Unset options and the message log.** `show-options -gv` fails on an unset option and tmux logs `invalid option` in the server's messages (`prefix ~`), even with standard error discarded. `show-options -gq NAME` prints nothing for an unset option, `NAME ''` for an empty one, and logs nothing, so `tamed.tmux` asks it first and reads the value with `-gqv` only when the option is set.
12. **A message needs an attached client.** `display-message` with no client attached shows nothing and keeps nothing, and tmux runs its startup configuration before the first client attaches. Below 3.8, `tamed.tmux` therefore shows its message from a background job that polls `list-sessions -F '#{session_attached}'` once a second, for up to a minute, until a session has a client; tmux 3.3a's `list-clients` fails with `no current target` until the first session exists. A control-mode client receives the message as `%message <text>` on tmux 3.8, which is how the scenario sees it; tmux 3.3a sends control clients nothing.
13. **`run-shell` waits for whoever holds its job's output.** It finishes only once the job's standard input and output, one socket, are closed everywhere. dash keeps the caller's descriptors open while it runs a function with redirections, so `function >/dev/null &` keeps `run-shell`, and with it a server's start, waiting for the whole function. `tamed.tmux` points its own descriptors at `/dev/null` with `exec` before it starts the job.
14. **The core's own path in a tmux command.** `scripts/tamed` hands its path, `$0`, to tmux in two places, and the plugin's folder may hold characters that `sh` and tmux read specially. `ask` passes `run-shell` its command as an argument, which tmux expands as a format once. A subscription's command is a string that tmux parses as a command and expands as a format twice, once when the subscription fires and once in `run-shell`. So the path is quoted for `sh` (`'` as `'\''`), each `#` is doubled once per expansion (`##` for `ask`, `####` for the subscription), and in the subscription `\`, `"` and `$` get a backslash, since tmux reads them inside double quotes. A path left bare breaks at a `'`, turns `#S` into the session's name and `$HOME` into the home folder, and the subscription then never runs `observe`, with no error anywhere.
15. **`source-file` reads a pattern.** tmux expands the path it is given as a glob pattern and loads what matches, so a plugin folder whose path holds `\`, `[`, `*` or `?` matched nothing, or something else, and the load stopped with `No such file or directory`. `tamed.tmux` hands `source-file` the path of `share/tamed.conf` through `exact_glob`, which puts a backslash in front of each `\`, `[`, `]`, `*` and `?`, the escape tmux's glob honours.
16. **The title protocol's commands run in the foreground.** `pane-title-changed` runs `waiting`, `working` and `clear` with `run-shell` and no `-b`, so tmux runs nothing else from the server's global queue until that job ends, and signals take effect in the order they arrive. That queue holds the hooks of events, such as `pane-title-changed`, `window-linked` and the `@agent-watch` subscriptions; an `after-` hook, such as `after-swap-window`, runs in the queue of the command that fired it, and typing and commands from clients have queues of their own, so none of these is held. With `-b`, two signals sent one right after the other start two jobs side by side, and the one that takes longer to reach its `set-option` lands last: `waiting` reads the pane before it marks it, so a `waiting` followed at once by `working` left most panes waiting while their agents worked, and `working` runs `date` first, so a `working` followed at once by `clear` left most panes marked working. On a Mac the hold lasts about 20 ms for `working` and `clear`, and about 60 ms for a `waiting` that shows its message to one client and rings its bell; each further client adds a `display-message`. In `tests/contracts/test_provider.py`, `TestWaitingThenWorkingSentBackToBack` fails when `waiting` runs with `-b`, and `TestWorkingThenClearSentBackToBack` fails when `working` does. No test catches `clear` with `-b`, since neither sends a signal after it; `clear` makes its one tmux call with nothing before it, so it usually lands before a signal sent right after it, but not always, so it stays in the foreground too.
17. **Claude Code's background work.** `Stop`'s input lists the work still running in `background_tasks`, each entry with a `type` (`shell`, `subagent`, `monitor`, `workflow` and others the documentation names only as examples) and a `status`, which the documentation shows only as `running`; `StopFailure`'s input has no such list. When a background subagent or shell finishes, Claude Code starts a turn by itself, a `UserPromptSubmit` whose prompt is a `<task-notification>`, and ends it with `Stop`. While a background subagent runs, Claude Code redraws `Waiting for 1 background agent to finish` every second, so the pane stays `live`; while only a shell runs it shows `1 shell still running` and prints nothing, so a working pane would go `quiet`. A subagent's hooks carry its `agent_id`, and its `PostToolBatch` fires whatever the main agent is doing, a question or a permission request included. A background subagent asks for permission itself, with a `PermissionRequest` that carries its `agent_id`, even for a compound command around one the session allows; the `Notification` hook's `permission_prompt` for that request carries no `agent_id`, and once the request is approved nothing on screen tells the watcher, since the footer shows no busy text while only a background agent works, so the subagent's own `PostToolBatch` is the only sign that it runs again. A subagent may put several tools into one batch, each asking in turn: its next `PermissionRequest` fires only once the previous tool has run, and `PostToolBatch` only after the whole batch, so a second request from an agent already waiting means the first was answered. Seen with Claude Code 2.1.347.
18. **A message holds the client's panes still.** On tmux 3.8, `display-message` without `-C` stops redrawing the client's panes until the message closes, so a five-second message to every client froze every terminal until it timed out or a key was pressed; `-C` keeps the panes updating. tmux closes a message at the client's next key press. `-N` keeps it open through key presses only by discarding them, so the keys typed in another pane while it shows would be lost; `announce` therefore uses `-C` and not `-N`. `TestWaitingMessageOverWorkOnScreen` in `tests/scenarios/test_life_cycle.py` fails when either flag is wrong.
19. **A terminal that stops reading blocks a write to it.** tmux writes to its clients' terminals without blocking, but `announce` rings a bell by writing to the client's tty, and that write waits once the terminal's output queue is full: on macOS 1024 bytes, which one large redraw fills while the terminal, say an ssh session from a sleeping laptop, does not read. Written in the foreground, it held up the hook, every client after it in the list, and, through the title protocol's foreground `run-shell`, the hooks of every tmux event (hard-won fact 16). `announce` therefore rings in the background. The job's standard output is the client's tty and its standard error `/dev/null`; its standard input is `/dev/null` under dash and macOS's `sh`, and the loop's pipe from `list-clients`, whose writer has already exited, under bash 4 or later, ksh and zsh. Either way it holds neither `run-shell`'s socket nor the hook's output, so neither a hook nor `run-shell` waits for it. `TestWaitingWhileATerminalHasStoppedReading` in `tests/scenarios/test_life_cycle.py` stops the first client's terminal with SIGSTOP and writes to its tty without blocking until it refuses even a single byte: Linux frees some room just after the queue first fills, and refuses a large write while a one-byte bell still fits.
20. **A menu row's width is counted in bytes, markup included.** tmux 3.8 compares the byte length of each menu item, after format expansion and with its style markup, with the client's width minus 4. A longer item gets a `>`, and when it is also wider on screen than the width minus 5, tmux keeps its end and cuts its start, so a row of the sessions menu lost the start of its session's name. The two spaces, `#[align=right]` and the colours in front of a waiting or working note take 46 bytes, 44 of them with no room on screen. So `sessions` reads `client_width` and builds each row in `awk` under `LC_ALL=C`, where `length` counts bytes, counting each `#` of a name or title twice, as its escape leaves up to two bytes after expansion, and a text's width on screen as at most its bytes. The agent's title is shortened with `…`, never inside a multibyte character, or left out, so that the row keeps within the byte limit. The `(attached)` mark, then the state give way only when the row would also be cut on screen, the mark coming back once the state has gone if it fits alone; dropping them for the byte limit alone would hide that an agent waits only to avoid a `>`. The end of the name is cut only when the name alone is too wide, and never to nothing: `display-menu` reads an empty item as a separator, which shifts its arguments and keeps the menu from opening. A row whose name and state alone pass the byte limit therefore ends in tmux's `>` with nothing cut. `TestSessionsMenuOnANarrowClient`, `TestSessionsMenuOnAVeryNarrowClient`, `TestSessionsMenuOnTheNarrowestClient` and `TestSessionsMenuOnATinyClient` in `tests/scenarios/test_navigation.py` fail when any of these steps is missing. The working count of a session with a waiting agent, `, <n> working`, comes after all of them: `also_working` adds it to the state once `fit()` has finished, and puts the state back as `fit()` left it when the whole row then passes the byte limit. So the count gives way before the title, is never shown in part, and no row shows less than it would without it. For one agent that has waited under ten minutes beside one that works, the 46 bytes, the parentheses, `waiting 0m` and `, 1 working` take 69 bytes, and the title one more for its space, so on an 80-column client, whose limit is 76, the count fits only when the name and the title take at most 6 bytes together, or the name at most 7 with no title, and never on the row of a session that a client is attached to, the client's own included, whose `(attached)` and its space take 11 more. A `#` in the name or the title counts twice, and a name that starts with `-` has `#[default]`, 10 bytes, in front of it, so such a name never gets the count there. `TestWorkingCountOnANarrowClient` fails when the count is added without that check, when the check is one byte off either way, since it holds a row one byte over the limit at 90 columns and one that fills the limit exactly at 80, when the state is not put back whole and when the count is built into the state before `fit()`, which then shortens the title to make room for it. `TestWorkingCountOnTheNarrowestClients` keeps the bare name at 21 to 24 columns, which an earlier prototype broke by building the count into the state before `fit()` and taking it out twice, the second time from what was left, so that `mix (wa)>` showed.
21. **A pane that has never printed has no output time.** `pane_last_output_time` stays empty until the pane's program first writes to its terminal, a title escape included, and `#{t/d:pane_last_output_time}` with it, which `#{e|>:}` reads as 0. A working agent that never wrote anything was therefore `live` for ever. The condition falls back to `#{t/d:@agent_working}`, as `t/d:` reads an option holding epoch seconds as it reads a time, and `inspect` to `@agent_working` for the time the pane is marked waiting from, keeping its `0` when the pane is not working, so that `read` still finds every field. `TestQuietWithoutOutput` in `tests/scenarios/test_quiet.py` fails without either fallback.
22. **Changes tamed does not write redraw only the clients they touch.** Killing or renaming a session, killing a pane or window, a pane's program exiting, moving or swapping a pane or window between sessions, and linking a window into another session redraw only the clients of the sessions involved. A client attached to another session kept naming a killed session as waiting until its next `status-interval` tick, up to 15 seconds later, or until tamed next wrote an option when `status-interval` is `0`, and an open tree kept a killed agent as long. Writing a global option redraws every client, even when the value does not change, and so does `set-hook`; tmux merges all the redraws of one command and of the hooks it fires into one draw: one `set-option` sends a client of another session one draw, a full redraw whose size grows with what that client shows, about 600 bytes for empty panes at 200 by 50 and about 6.5 KB for a screen full of text; ten `set-option`s in one command send the same, ten commands ten times as much, and a `kill-session` of a six-window session, which fires `window-unlinked` six times, one draw. So the hooks of those events in `share/tamed.conf` write the same value, `1`, to `@tamed_redraw` every time, and each such event costs one draw of every client, as an agent's hook does; skipping the write when the value is unchanged would undo the fix. The delayed `check` and `observe` that some of them run write nothing when no mark changes, so they cannot stand in. The write comes after the hook's `run-shell`, which therefore runs exactly as before. `window-linked` also fires for every new window and session, which hold no agent, while a moved window is also unlinked and a broken-out pane also moved, so it writes only when the window is now linked into more than one session: a new window costs no draw, a new session only the one that `watch`'s `set-hook` already causes, and a new session grouped with another one more, since each of its windows is then linked into two sessions. `session-closed` adds nothing a scenario can see, since tmux fires `window-unlinked` for every window of a closing session in the same command; it keeps the redraw of a killed session from depending on that. `pane-exited` fires for every pane, agent or not. tmux fires no hook at all for what a command run inside another hook does: a `kill-session`, `kill-window`, `kill-pane` or `rename-session` in a `client-detached` hook fired none of tamed's hooks. `x` in a tree kills a pane that shares its window without `kill-pane`, firing only `window-layout-changed` and `pane-resized`, and `respawn-window -k` fires only `pane-created` and `pane-resized`. These changes reach other clients at their next tick, as the README's Known Limitations say. `window-layout-changed` is left out because it fires on every resize, and writing only when the list of marked panes has changed since the last layout change does not help: an agent marked after that change and then killed from a tree leaves the list as it was. The classes named `...SeenFromAnotherSession` in `tests/scenarios/test_exit.py` and `tests/scenarios/test_grouped.py`, and `TestKillPaneOfAWaitingAgentInAnOpenTree`, fail when the write of any of these hooks but `session-closed` is missing, and `TestReload` in `tests/scenarios/test_reload.py`, which lists the hooks that write it, fails when any is missing. Each attaches the screen to another session and restarts that client's status timer with `switch-client` right before it acts from the command line, since a command typed at a client's own prompt redraws that client when the prompt closes; the tree scenario names the screen's window first, as tmux's automatic rename of a window whose pane opens a tree redraws its status line, and with it the tree, a moment later.

### Options

Read when `tamed.tmux` runs, with the earlier behaviour as the defaults. `@tamed_trees`, `@tamed_status` and `@tamed_window_names` are on unless set to `off`, and an empty key binds nothing; either way, nothing the user set is unbound or reset. The README's option table must name every one of them:

| Option | Default | Effect |
| --- | --- | --- |
| `@tamed_quiet` | `15` | Quiet seconds; anything but a positive whole number without a leading zero counts as 15, and the effective value is written back |
| `@tamed_next_key` | `a` | Prefix key for `next` |
| `@tamed_menu_key` | `S` | Prefix key for the sessions menu |
| `@tamed_trees` | on | Agent trees on `s` and `w` |
| `@tamed_status` | on | Add tamed to `status-right` |
| `@tamed_window_names` | on | Add tamed to window names |
| `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix`, `@tamed_tree_session_prefix` | empty | Formats in front of each pane, window and session in the trees |
| `@tamed_command` | written by `tamed.tmux` | Read-only: the absolute path of `scripts/tamed` |
| `@tamed_redraw` | written by tamed's hooks | Not meant to be set: always `1`, written to redraw every client (hard-won fact 22) |

### Loading

- **Version check**: below tmux 3.8 (`#{version}`, or `tmux -V` where the format is empty; `next-` and a letter suffix are understood, an unparsable version such as `master` counts as new enough), `tamed.tmux` shows `tamed needs tmux 3.8 or later, found tmux <version>` and does nothing else. The version is the server's, not the client's. The message comes from a background job that waits up to a minute for an attached client and holds none of `run-shell`'s descriptors, so a load at server start shows it to the first client and does not hold up the start (hard-won facts 12 and 13)
- **Idempotent**: running `tamed.tmux` again adds nothing twice, keeps the marks and keeps one subscription per session
- **A key tmux does not know**, such as `Ctrl-s` for `C-s`, in `@tamed_menu_key` or `@tamed_next_key`, binds nothing; everything else still loads, `watch` included, and `tamed.tmux` exits 1 after printing tmux's message, which also stays in the server's messages (`prefix ~`)
- **Linux, by capability**: `announce` runs `lsappinfo` only when `command -v` finds it, otherwise a client that shows the pane counts as looking at it; `woke` runs `sysctl -n kern.waketime` only when `command -v` finds it, and empty output means no wake. The checks look for the commands, not at `uname`, so the stub-based scenarios test the same rules on both systems
- **Sleep handling**: a working pane whose last output, or start of work, came before the latest wake macOS records (`kern.waketime`) gets the quiet period counted from that wake. When the user wakes the Mac during a dark wake, a wake with the screen off, macOS records no new wake, so the quiet period counts from the dark wake and a silent pane can be marked before the user is back, or less than the full quiet period after (`.specs/sleep-handling/SPEC.md`, Out of Scope)

### Known limitations

Keep these documented in the README rather than working around them in the core:

- After a denied request the watcher keeps checking until the next prompt or tool batch, or until the agent exits
- A second Claude Code started in the same shell while one is suspended takes over the suspended one's marks
- The busy text is Claude Code's footer text; if it changes, the pattern in the hook table changes with it. It is data, not code
- Not ringing the bell for a pane that is on screen relies on macOS `lsappinfo`; Linux treats a client that shows the pane as looking at it
- A popup that covers the whole client, the status line included, hides the waiting message, and a client that shows the agent's window still counts as looking at the pane, so it gets no bell either (on macOS only while its terminal is frontmost): tmux 3.8 tells scripts nothing about an open popup, `client_flags` stays the same and no format or hook reports one. A popup that leaves the status line visible still shows the message
- A client suspended with `prefix C-z` (`suspend-client`) is missing from `list-clients` until `fg`, so `announce` gives it neither message nor bell; after `fg` its status line shows the waiting agent, by its session's name or, below 100 columns, in `@agent_waiting_count`
- The global `pane-title-changed` hook replaces any the user set before tamed loads
- tmux keeps a pane's title after its program exits, so the trees show an exited agent's last title with no state, and `ready` takes the title the pane has, a previous agent's or the conversation's before `/clear` or `/resume`, until the agent sets its own. A shell that sets the title, such as zsh or fish with a title hook, avoids the exited agent's title and a previous agent's; it cannot help across `/clear` or `/resume`, since the shell does not run while the agent does. tamed cannot tell a leftover title from one the new agent set before its first hook, which `TestTitlesBeforeMarking` relies on
- A title holding tmux style markup shows as text in tamed's parts, which use `q/h:` or the menu's escaping, and styled in the tree format's `: "#{pane_title}"` part, copied from tmux's own tree, in the trees' preview, pane borders and tmux's default `status-right`
- A Claude Code turn that ends with a question in plain text while a background subagent or workflow runs rings no bell until the work has reported
- After a background subagent's request is approved, the pane shows waiting until the subagent's tool batch ends or it asks again: the footer shows no busy text while only a background agent works
- A subagent's request that ends without a tool batch, as when the subagent is stopped, counts as open until the next prompt
- The waiting message closes at the first key pressed in a client, as every tmux message does; keeping it open with `-N` would discard the keys
- A window linked twice into the session that holds it first counts its agents twice, in the waiting message's count as in `@agent_working_count` and `@agent_waiting_count`: all three test each winlink, and `window_linked_sessions_list` names that session twice. A window whose first holder is `a,b` and that `a` also holds does the same, since `a,*` matches the list. Formats cannot tell two links of one window in one session apart
- On a narrow client a row of the sessions menu can end in tmux's `>` although nothing in it is cut, since tmux counts the note's colours toward the menu's width; only the working count, then the agent's title, give way to avoid it (hard-won fact 20)
- A waiting session's working agents show only as far as the client's width allows: the trees cut a row's working agents first at the client's right edge, and on an 80-column client the sessions menu has room for the working count only when the session's name and the agent's title take at most 6 bytes together, or the name at most 7 with no title, and never on the row of a session that a client is attached to, the client's own included (hard-won fact 20)
- Escape, `C-c` and `C-g` on the sessions menu close only the menu and leave the tree under it; `q` or `Close` closes both. While the menu is open it takes every key, `prefix a` included
- Choosing a session or window line in the trees on `prefix s` and `prefix w` goes where tmux goes, that session's or window's current pane, not its agent; the agent's pane line, `prefix S` or `prefix a` go to the agent
- tmux keeps one current window per session, so `prefix a` or a menu pick also changes the window every other client of that session shows; grouped sessions give each client a view of its own
- A menu or a tree belongs to the window, not the client: it shows on, and takes keys from, every client showing that window, so when one client closes it, it closes for all, and the keys the others type next reach the pane
- The sessions menu shows the state at the moment it opened: tmux cannot change an open menu and gives no sign that one is open. The message and bell of an agent that starts waiting still arrive beneath it
- tmux fires no hook when `x` in a tree kills a pane that shares its window, when `respawn-window -k` kills a window's other panes, or for what a command run inside another hook does, so clients attached to other sessions show those changes only at their next `status-interval` tick (hard-won fact 22)

## Layout

| Path | Purpose |
| --- | --- |
| `tamed.tmux` | Entry point. TPM runs it, or `run-shell <dir>/tamed.tmux` does. Checks the version, reads the options, sources `share/tamed.conf`, adds to the formats, starts `watch`, binds the keys |
| `scripts/tamed` | The core command with all subcommands |
| `scripts/tamed-claude` | The Claude Code hook wrapper and its `install` command |
| `share/tamed.conf` | The `@agent_*` formats and the hooks, sourced by `tamed.tmux` |
| `share/claude-code-hooks.jq` | Merges tamed's hooks into Claude Code's `settings.json` |
| `tests/` | pytest suite: scenarios, contracts, boundaries, coverage, the hook filter's properties; `tests/support/` holds the helpers, the fake agent and the stubs |
| `bin/` | Development scripts: `test` (the one quality gate), `create-image`, `setup-image-requirements`, `run-local` |
| `*.sh` | Run the development scripts in the builder image: `test.sh`, `build.sh`, `push.sh`, `create-latest.sh` |
| `infrastructure/` | Packer templates and Ansible playbooks and roles for the builder and development images |
| `Vagrantfile` | The development box, Vagrant's docker provider, ssh on port 2327 only |
| `.claude/` | This file and the project skills (`skills/README.md`) |
| `.github/workflows/` | `test.yml`, `builder.yml`, `development.yml` |
| `tox.ini`, `requirements.txt` | The Python test tools; there is no Python package to build |
| `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` | Documentation and the MIT licence |

The commands live in `scripts/`, as in most TPM plugins, so a user who puts them on `PATH` does not get `bin/test` with them.

The four imported files moved with their history: `tmux-agent-status` to `scripts/tamed`, `tmux-agent-status-claude` to `scripts/tamed-claude`, `claude-code-hooks.jq` to `share/claude-code-hooks.jq` and `tmux-agent-status.conf` to `share/tamed.conf`. The configuration as it was imported stays in `tests/support/previous/tmux-agent-status.conf` for the upgrade scenarios. Tests reach the plugin's files only through `tests/support/plugin.py`, the one place that changes with the layout.

## Testing Requirements

### Framework

- pytest, run through tox; `tox` is the only way to run the Python checks, `pytest` alone skips the gates
- Each scenario class gets its own tmux server (`TmuxServer` in `tests/support/tmux.py`, the class-scoped `server` fixture in `tests/conftest.py`): a random `-L` name under a temporary `TMUX_TMPDIR`, `TMUX` and `TMUX_PANE` removed, a fake `HOME`, killed afterwards. Markers on the class shape it: `server_environment(...)` adds environment variables, `server_settings(*lines)` gives it configuration lines to read before the plugin loads, as a user's `tmux.conf` would, `server_without(*commands)` leaves commands off its `PATH`, stubs included, `previous_setup` makes it source the configuration tamed replaces instead of loading the plugin, `loaded_at_start` puts the plugin's `run-shell` line into its startup configuration after the settings, so that tamed loads before any session exists, as it does from a user's `tmux.conf`, `loaded_through_link` loads it through a link to the checkout whose name holds quotes, a hash, a dollar, a backslash and the characters of a glob pattern, and `plugin_load_may_fail` lets loading the plugin exit non-zero without failing the class. Tests never touch the user's own tmux server
- `tests/support/plugin.py` is the only place that knows where the plugin's files are: `script_path(name)` and `share_path(name)` give the path of a command under `scripts/` and of a file under `share/`, `plugin_files(names)` picks the plugin's files, `tamed.tmux` and what lies under `scripts/` and `share/`, out of the names it is handed, `wrapper_names(names)` picks the files under `scripts/` other than the core, `tracked_name(script)` is `scripts/<the script's file name>`, `Adapter` is the description of an adapter (see below), `install(home, further)` links `tamed`, `tamed-claude` and both old names into the fake home's `.local/bin`, and next to them the links it is handed, which the `home` fixture takes from the listed adapters, `load(server)` runs `run-shell <root>/tamed.tmux` as a user's configuration would, `try_load(server)` does the same and returns the result without failing, `configuration_line()` is that `run-shell` line quoted for a configuration file, `load_previous(server)` sources `tests/support/previous/tmux-agent-status.conf`, `load_through_link(server)` runs `tamed.tmux` through a link named `LINKED_FOLDER` (`it's #S "$HOME" \ [a]*?`) in the server's work folder, `through_link(server, path)` names a plugin file through that link, and `run_entry(environment)` runs `tamed.tmux` outside tmux. Approval watchers run under the link when an agent's hook starts them and under the checkout path when a tmux hook does, so its process lookups match every path of the command, the linked folder's included, as literal text, counting only the jobs of the class's own server. When the layout changes, that module changes and nothing else does
- `tests/support/agent.py` runs the fake agent in a pane: `start_in_window`, `start_in_session`, `start_in_split` and `start_in_shell` each take the wrapper the agent's hooks run, any path of an adapter, and use the installed `tamed-claude` when given none; `start_in_window` can also open its window in a given session, and `start_in_shell` can run the agent under another program name that `python_named` links to Python. `FakeAgent` sends the agent its commands, `busy(text=...)` among them, with the words to show where the footer goes, and reads the `AgentState`
- `tests/support/screen.py` reads the screen through a second server (`Screen`, the class-scoped `screen` fixture)
- `tests/support/processes.py` wraps `ps` and `pgrep`
- `tests/support/source.py` reads what the plugin's source defines, for the coverage and documentation tests: the core's commands and observe values, the `@tamed_*` options, the `@agent_*` formats, the pane options set in the files it is handed, and the usage that the wrapper it is handed prints
- `tests/support/claude_code.py` holds everything the tests know about Claude Code: the label, depth and pattern of its `asking` hook, which a contract test checks against the hook filter, its title symbol, its resume command, the events `start_session`, `prompt`, `end_turn`, `stop`, `tool_batch`, `ask_permission` and `ask_question`, the background tasks the wrapper treats as reporting back (`RUNNING`, `REPORTING_TYPES`, `background_task`), the reader of the hook filter's events, `hook_events`, and the adapter's description, `DESCRIPTION`
- `tests/support/adapters.py` lists the adapters the suite knows: `ADAPTERS` holds one description on a line each, in the order of the wrappers' names, and the module imports each adapter's support module on a line of its own in the same order, so that two changes that each add an adapter touch no common line. It derives from a list what the checks need: `links`, `wrappers`, `words` and `hook_events`, the last two raising an error that names the wrapper of an adapter that declares no word or whose reader returns no event, and the two sides of the wrapper check, `unlisted_wrappers` and `untracked_wrappers`
- As in the plugin, the generic modules name no agent: `plugin.py` names the Claude Code adapter only by its files, and only `tests/conftest.py` and test modules import `adapters.py`, which names each adapter's support module. A support module that imported it would name every agent through it, and one that an adapter's support module imports, as `plugin.py`, `agent.py` and `source.py` are, would close an import cycle
- To the tests an adapter is its description, a `plugin.Adapter`: its wrapper under `scripts/`, the words that name its agent, a reader that returns its hook events, the header row of its events table, and the Markdown document that holds that table and the wrapper's usage, the README unless the description names another. Every check that concerns adapters reads the list: the fake home's links, the words the core must not hold, the pane options, the usage and the events table in the adapter's document, the wrapper check and the coverage list's hook events. An adapter therefore joins the suite with its files, its support module and one entry in the list. The checks are functions that take a list or a description and report names, so `TestAMadeUpAdapter` in `tests/test_boundaries.py` hands them an adapter it builds in a temporary folder beside the listed ones, and `TestADocumentWithoutItsAdaptersParts` hands them each listed adapter's document without its usage line and without its events table
- `tests/support/recording/tmux` is a stub `tmux` for `tamed.tmux` alone: it answers the version from `FAKE_TMUX_VERSION` (and `#{version}` from `FAKE_TMUX_FORMAT_VERSION` when set), answers `list-sessions` with the attached-client count in `FAKE_TMUX_ATTACHED` (0 when unset), and records every other call in the file `FAKE_TMUX_CALLS` names; `tmux.recording_environment(calls, version, format_version, attached)` puts it first on `PATH`, and no tmux server is started. With `FAKE_TMUX_REAL` set it answers only the version and passes every other call to that tmux: `tmux.reporting_environment(version)`, given to `server_environment`, makes a real server look like that version to `tamed.tmux`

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
- Keep the quiet period short with `@pytest.mark.server_settings("set -g @tamed_quiet 3")`, so that `quiet` and `sleep` scenarios take seconds; only the classes that pin the default wait the real 15-second period

### The fake agent and the stubs

- The fake agent, `tests/support/fake_agent.py`, is a Python 3 program that runs in a pane and reads commands from a fifo (`--control`; `--pid-file` receives its pid, `--hook-command` names the wrapper): `print [n]`, `title <words>` (OSC 2, the first word is the symbol), `symbol <s>`, `busy [words]` and `busy off` (the footer line, or the given words in its place), `dialog`, `session <id>` (the `session_id` later hooks send), `tasks [<type>:<status>]...` (the `background_tasks` later hooks send; with no argument, an empty list), `hook <event> [agent_id] -- <wrapper arguments>` (runs the hook command with the JSON Claude Code would send: `session_id`, `hook_event_name`, `agent_id`, and `background_tasks` once `tasks` has run), `exit [code]`. It runs its commands one after another, hooks included, so a line printed after a hook shows only once the hook has finished, which is how a scenario knows that a hook changed nothing. It stops on SIGTSTP and continues on SIGCONT like any process
- It is Python because of `pane_current_command`: on macOS a `#!/bin/sh` script shows as `bash`, which tamed reads as a shell in front (agent gone). Python shows as `Python` on macOS and `python3` on Linux. Linux shows a link to Python by the link's name, which is how `TestSuspendedWithALongCommandName` gives the agent a name longer than 15 characters; macOS still shows `Python`, so there the scenario parks the agent as any other
- Stubs for `lsappinfo` and `sysctl` live in `tests/support/stubs/` and go first on the server's `PATH`. They read the frontmost application's pid and the last wake time from the files `FAKE_FRONT_PID_FILE` and `FAKE_WAKE_FILE` name, which every `TmuxServer` points into its work folder and `set_front_pid` and `set_wake_time` write, and otherwise from `FAKE_FRONT_PID` and `FAKE_WAKE_SEC` in the environment the server was started with; unset or empty, they behave as Linux and a machine without `kern.waketime` do. While the file `FAKE_FRONT_GATE_FILE` names is a fifo, `lsappinfo front` first reads it to its end, which holds `announce` after the pane is marked and before any message: `hold_front()` makes the fifo, and `front_held()` waits until the core reads it, keeps it waiting while its block runs, then lets it go, as `TestWaitingMessageOfAnAgentWorkingAgainBeforeItShows` does to make the pane work again before its message shows
- A stub `date` sits next to them: `date +%s` answers the seconds in the file `FAKE_CLOCK_FILE` names, which every `TmuxServer` points into its work folder and `set_clock` writes, so that a scenario can stop the core's clock, as `TestNavigationWithAgentsWaitingFromTheSameSecond` in `tests/scenarios/test_navigation.py` does to make agents start waiting in the same second. With the file missing or empty, and for every other call, it runs the system's `date` through `command -p`

### Reading outcomes

- Pane and global options: `tmux display-message -p -t <pane> '#{@agent_waiting}'`, or the formats through `#{E:@agent_window_suffix}`
- What only shows on screen (status line, window names, menus, messages, bells): the `screen` fixture (`tests/support/screen.py`) attaches a client from a second tmux server to the first one and `capture-pane`s it, with `-e` in `styled_capture` when the colours matter, logging bells with `bell-action any`, `monitor-bell on` and an `alert-bell` hook on the second server
- A message for a client that attaches later: `server.control_output(text, timeout)` attaches a control-mode client, which receives every message as `%message <text>` and needs no display time, and returns its output once `text` appears

### Coverage

There is no line-coverage target: most of the logic is tmux formats that tmux evaluates, and the scripts run from tmux's hooks. Instead:

- every command, every value of the observe condition, every option and every hook event has at least one test
- `tests/test_coverage.py` reads that list from the source through `tests/support/source.py` and the listed adapters (the core's `case $1 in` labels, the words of its `condition` format, the events each listed adapter's reader returns, for Claude Code the keys of `ours` in the hook filter, and every `@tamed_*` option that `tamed.tmux`, `share/tamed.conf` and `scripts/tamed` name) and fails when no other test module names an item in a test function's name or a string constant, as a whole word or, for an option, without its `@` between underscores, as in `test_should_..._when_tamed_quiet_is_set`

### Other test kinds

- **Boundaries** (`tests/test_boundaries.py`): the core names no agent, so none of its files holds a word that a listed adapter declares, in any letter case and inside a longer word; no file has comments; every shell file is POSIX sh and executable; nothing in the plugin has a hard-coded install path, so none of its tracked files (`tamed.tmux` and the files under `scripts/` and `share/`) names `~/`, `.local/`, `.tmux/` or `/usr/local/`; no tracked file outside the skills names a machine path, such as a home folder; every tracked file under `scripts/` other than the core is a listed adapter's wrapper, and every listed wrapper is tracked. These checks read the tracked files, so a new file counts once it is staged. The documentation check reads tables, not prose. In the README the table headed `Command | Run by | Effect` must name exactly the core's commands, `Option | Default | Effect` the `@tamed_*` options, `Format | Shows` the `@agent_*` formats `share/tamed.conf` sets, and `Pane option | Holds` the `@agent_*` options that the core and the listed wrappers set with `set-option -p`. In each listed adapter's document the one table under the adapter's header row, for Claude Code `Event | Matcher | Command` in the README, must name exactly the events its reader returns. The first word of each code span in a row's first cell names an item, so one row can name several, as `Stop`, `StopFailure` does. Each adapter's document must also show its wrapper's usage, for Claude Code `tamed-claude install [--remove PATH]... [SETTINGS]`
- **Contracts**: tamed as a user of Claude Code (hook input fields, event names, matchers, checked against saved samples with home paths, folder names and session IDs replaced, and how the adapter is listed and described to the suite), as a user of macOS (the stub `sysctl`'s line against a saved sample of `sysctl -n kern.waketime`, its seconds and date replaced) and as a provider (the title protocol's exact bytes, the order in which signals sent back to back take effect, the options and formats other tools read)
- **Properties of the hook filter**, with Hypothesis: idempotent, leaves other hooks alone, prints nothing when nothing changes, leaves no hook calling an old path, and, for generated install folders, calls the wrapper as the first shell word; still one assertion per test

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
