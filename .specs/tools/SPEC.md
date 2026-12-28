# Feature: tools

## Overview

tamed takes in the tmux tools that svo/my-macos-setup has carried as loose helper scripts: notes (today's note, clips, a note finder with a history), following links and paths, searching the text of every pane, switching sessions and projects, a palette of key bindings, bookmarks, workspaces, and the two helpers that fit tmux to macOS, one that gives Terminal back its access to the Documents folder when macOS blocks it and one that makes Terminal's Option key send Meta. Today they live in a provisioning repository whose only check is a full macOS build, they are tested by hand, their keys call them through `~/.local/bin`, and they repeat the same code: seven of them quote a tmux argument with a function of their own, four escape text for a format. In tamed each tool becomes a command of its own, built on a few shared modules, tested on private tmux servers on Linux and macOS, released with the plugin, and on unless the user turns it off, as tamed's trees, status and window names are. An upgrade therefore adds the tools' keys, but never takes a key the user has bound to something else, and changes no key, hook or option of today's tamed but the default of the trees' prefixes, which show the bookmarks while those are on. The setup keeps only what belongs to one Mac: installing `fzf` and `ripgrep`, choosing its folders, and running the Option key's command once.

## Design

The tools follow the SOLID principles, read for POSIX sh, where a command is the unit that holds state and behaviour and a sourced file of functions is the unit of reuse.

- **Single responsibility.** Each tool is one command, `scripts/tamed-<tool>`, with one subcommand per action: `tamed-notes`, `tamed-follow`, `tamed-search`, `tamed-switch`, `tamed-palette`, `tamed-bookmarks`, `tamed-workspaces` and `tamed-macos`, the last holding what tmux needs from macOS's Terminal. What several tools need lives in one module each under `share/lib/`, sourced by the tools that use it: talking to tmux (quoting a word for a command, escaping text for a format, messages, popups, closing a tree under a menu, binding a tool's keys), paths (`~` both ways), the editor's floating pane, the project roots and their repositories, notes (the folder and its history, note names and recording notes), and the system's opener. The core command, `scripts/tamed`, and `share/tamed.conf` do not change.
- **Open for extension, closed for modification.** `tamed.tmux` loads the tools from a list: for each one it runs `tamed-<tool> load`, and the tool reads its own switch, binds its own keys and sets its own hooks, so adding a tool adds a file and a word to the list and edits no loader code. Inside a tool, variants stay in one place: the kinds of target `tamed-follow` understands are tried in one order in `follow`, wikilinks and Markdown links first, then the links that one `case` in `link_kind` names, each opened in a branch of its own, then paths; the editors that take a line number are one function. Workspaces restart an agent through that agent's adapter, so an adapter for another agent restores its own conversations without a change to `tamed-workspaces`.
- **Liskov substitution.** Every tool keeps one contract: outside tmux it exits 0 and does nothing; an action that a key runs takes the client as its first argument; it speaks to the user only through tmux, in messages, menus and popups, except a command meant for a person, a setup or a restored pane to run, as `option-as-meta` and `tamed-workspaces connect` are, which runs outside tmux too and prints to its terminal as `tamed-claude install` does; it exits 1, printing nothing, for an action it does not know; and its `load` binds and hooks only what its options ask for. Implementations behind one interface stand in for each other: any `$VISUAL` or `$EDITOR` opens a file, and those that take `+<line>` get the line; `xdg-open` on Linux and `open` on macOS open web links and other files; a conversation held elsewhere is reached according to the pane's program, of which there is one today: a save keeps the remote conversation only of a pane running `vagrant`, and a restore hands it to `tamed-workspaces connect`; a notes folder with or without a history repository answers `record` the same way, the second by doing nothing; any adapter that answers `resume` can have its agents restarted.
- **Interface segregation.** Each tool can be turned off alone, has its own keys and options, and sources only the modules it uses. A user who turns the notes off gets none of their keys, and none of their hooks or files but what following shares with them while it is on: the hooks that fit an editor's pane to its window, and the note that a followed wikilink creates, with the notes folder when there is none. A tool that needs `fzf` or `ripgrep` checks for it when it is used and says what is missing, and the notes keep no history without `git`, so a user without them gets every tool that does not need them.
- **Dependency inversion.** The tools depend on abstractions that tmux and the environment provide, never on install paths or on an agent's name: their folders and keys come from `@tamed_*` options, the editor from `$VISUAL` and `$EDITOR`, the opener and macOS's own commands from what `command -v` finds, the agents' state from tamed's documented `@agent_*` formats and pane options, and the commands from the folder of `@tamed_command`, which key bindings reach as `#{q;d:@tamed_command}/tamed-<tool>`. tmux expands that when the key runs and quotes it for `sh`, so no binding holds the path itself, and a plugin folder whose path holds a space, a quote, `#` or a glob character needs none of the quoting that hard-won fact 14 describes. A tool finds its modules and the tools beside it from its own path, `$0`, inside the plugin's folder.

## User Stories

- As a tmux user, I want the tools to work as soon as tamed loads, and to turn off any I do not use, so that tamed adds no keys, hooks or files for those
- As a tmux user, I want every tool's keys to be options with the setup's keys as defaults, an empty key to bind nothing, and a key I bound myself to stay mine, so that the tools fit my own bindings
- As a tmux user who writes notes, I want today's note, clips from any pane, a finder over my notes and my projects' Markdown, and a history of every change, so that notes made in tmux can be found and nothing written is lost
- As a tmux user, I want links, paths, `file:line` and `[[wikilinks]]` under the cursor or the mouse to open where they belong, pane text to be searchable across sessions, sessions and projects to be one switcher away, key bindings to be runnable from a searchable list, panes to be bookmarked, and my sessions to come back after tmux restarts, agents included
- As a tmux user on a Mac, I want tmux to get its access to my Documents folder back when macOS blocks it, and one command that makes Terminal's Option key send Meta, so that my panes can read my projects and tmux's `M-` keys work
- As the owner of a setup repository, I want to install tamed and set options instead of copying scripts, so that my setup holds only what is particular to my machine
- As an author of an adapter for another agent, I want to answer `resume <id>` with the command that restores my agent's conversation, so that workspaces restore my agent as they restore Claude Code

## Acceptance Criteria

Loading, for every tool:

- [ ] Given `@tamed_<tool>` unset, or set to anything but `off`, when `tamed.tmux` runs, then each of the tool's keys is bound to its default, or to the key its option names, with a note that `list-keys -N` shows, and an empty key option binds nothing
- [ ] Given `@tamed_<tool> off`, when `tamed.tmux` runs, then nothing of that tool is bound or hooked, and `list-keys` and `show-hooks -g` are as without the tool
- [ ] Given one of a tool's keys bound to something other than that tool, when `tamed.tmux` runs, then that key keeps its binding and the tool's other keys are bound; a key bound to the helper the tool replaces counts as the tool's, so the tool takes it over
- [ ] Given a tool whose key option names a key tmux does not know, when `tamed.tmux` runs, then that binding is missing, everything else loads, the core's included, and `tamed.tmux` exits 1, as it does for `@tamed_menu_key`
- [ ] Given the tools, when `tamed.tmux` runs twice, then each binding and hook exists once
- [ ] Given a plugin folder reached through a link whose name holds quotes, a hash, a dollar, a backslash and glob characters, when each of a tool's keys is pressed, then it does what it does from a plain folder, its popups included
- [ ] Given a tool run outside tmux, then it exits 0 and does nothing; given an action it does not know, then it exits 1 and prints nothing; given a tool whose `fzf` or `ripgrep` is missing, when its key is pressed, then the client shows which command is missing and nothing else happens, apart from the popup that the palette's, the pane search's and the switcher's keys open before the tool can look, which closes at once, the keys sent together with the key dropped as when it opens; a missing editor or opener is named once the tool comes to use it, and nothing is created or committed; without `git` the notes keep no history and say nothing, and without `file` a terminal hyperlink to a picture, a sound, a film or a PDF outside the notes says `Not opening the hyperlinked file <path>`

Each tool keeps the behaviour of the helper it replaces, as the setup's `TMUX.md` describes it, with these changes:

- [ ] notes: the folder is `@tamed_notes_dir` (`~/Notes`). With `@tamed_notes_history` on, its default, the first note written into a folder that does not exist yet creates the folder, mode 0700, with a git repository in it marked for commits, and commits follow as the helper's do, a note left unchanged committing nothing and failing nothing; a folder that exists keeps what it has, and a repository is committed to only when marked, by `tamed-notes.commit` or the helper's `tmux-notes.commit`. With it `off`, nothing is created or committed but the notes. The project search reads `@tamed_project_roots` and leaves out the paths `@tamed_project_skip` lists. The notes and following open their editor in a floating pane of the window, 85% of its width and height and in its middle, in place of a popup, so that tmux's keys and tamed's work in it
- [ ] follow: web links and files that are neither text nor executable open with `xdg-open` where `command -v` finds it and `open` otherwise, since on Debian `open` can be `openvt`, and with neither the client shows `xdg-open is not installed`, though such a file behind a terminal hyperlink opens only when it lies in `@tamed_notes_dir` or is a picture, a sound, a film or a PDF both by its name and by `file --mime-type`, and otherwise the client shows `Not opening the hyperlinked file <path>`; a note opened from a wikilink is recorded as notes record theirs, and a wikilink opens only a note under `@tamed_notes_dir` whose name it matches as text, the letters `A` to `Z` in either case, or, for a name that ends in anything but `.md`, first a file there of that name, as Obsidian does, and creates a note only under a name the finder would create, so it never reaches outside `@tamed_notes_dir`; double brackets that hold a character class, follow a web or mail address without a space, or hold a shell test, with a blank inside both ends, are no wikilink and make no note, a shell test opening only a note or file of the notes that its name finds, and a terminal hyperlink's target is followed as the address or path it is, never as a wikilink or a Markdown link; a file or folder that exists under the text as written, a bracket or a quote in front, punctuation at its end or a colon and digits after it included, opens before any of that is taken off or read as a line; a range of lines at the end, `:<first>-<last>`, opens at its first line, a `grep -n` hit, `<path>:<line>:<text>`, at its line when no other reading names a file, and a relative path behind `a/` or `b/`, as a git diff prints it, without those two characters when it is not found as written; `http://`, `https://`, `mailto:`, `www.` and `file://` are links in any case, only a text that starts with a scheme before `://` is a link of another kind, which is not followed, and with the cursor on a link or path inside a longer word, after an `=`, a `(` or a quote, that part is followed when the whole word is no link and names nothing
- [ ] switch: the project folders come from `@tamed_project_roots`, empty by default, so a user who sets none sees only sessions
- [ ] bookmarks: the pane option is `@tamed_bookmark`, and `load` moves any `@bookmark` the helper set onto it; the tree flags are the formats `@tamed_bookmark_pane_flag`, `@tamed_bookmark_window_flag` and `@tamed_bookmark_session_flag`
- [ ] workspaces: saved workspaces stay where the helper kept them, and so does the autosave of the server on tmux's default socket, while a server on another socket autosaves to `workspace-<socket>.tsv` and `workspace-<socket>-before-restart.tsv` beside it, its socket's file name kept to letters, digits, `.`, `_` and `-`, so that servers running side by side never take each other's file for the one from before a restart; the files the helper wrote load; the hooks take the index the helper's took, 43, so they replace them; an agent is restarted with the command its adapter prints for `resume <id>`, and a pane whose agent has no adapter, or an adapter without `resume`, is restored without its agent; a conversation that `@agent_remote_resume` recorded in a pane whose program was `vagrant` is resumed inside that project's Vagrant machine, as the helper does since svo/my-macos-setup#10, with the same adapter command, and never on the host. As with the helper, this needs the project's `Vagrantfile` to set `config.ssh.extra_args` to end in a remote command that starts a login shell, such as `["-t", "cd /vagrant; bash --login"]`, since `vagrant ssh` puts the connector's `-c <command>` after those arguments; without one, `ssh` reads `-c` as its cipher option. With `@tamed_workspaces` turned `off` on a running server, the autosave saves nothing, and the next load unsets the hooks at 43 that run it and leaves any other hook there
- [ ] macos: where `command -v` finds `tccutil`, `load` starts one watcher per server, as the helper's `watch` did, and elsewhere nothing. The watcher lists the Documents folder only while some pane's current folder lies inside it, so that macOS never asks a user who does not work there for access to it, and resets Terminal's access, once for each time it finds the folder blocked, as the helper did. With the tool on, `load` and the watcher's first look unset the helper's `@documents_access_watch` when it is set, so that the helper's watcher ends and one watcher per server remains; a `load` that starts a watcher first ends the one already running at once, and with `@tamed_macos off`, `load` ends it the same way and unsets `@tamed_macos_watch` when it is set
- [ ] macos: `tamed-macos option-as-meta`, run by a person or a setup and never by tamed itself, turns on "Use Option as Meta key" in Terminal's default and startup profiles, prints which profiles it changed and that Terminal must be reopened, prints nothing when there was nothing to change, names a profile that Terminal has not saved yet and leaves it alone, as on a Mac where Terminal has never saved its preferences and `defaults export` gives an empty dictionary, and exits 1 when it cannot read or write Terminal's preferences or the system has no `defaults`

## Out of Scope

- Installing `fzf`, `ripgrep` or `git`: the tools check for them, the user or the setup installs them
- Turning on Terminal's Option key when tmux loads: it rewrites another application's preferences, takes effect only once Terminal is reopened, and stops Option from typing the characters some keyboards put on it, such as `#` on a British Mac keyboard and `@` on a German one, so it stays a command that someone chooses to run
- Terminals other than macOS's Terminal for the Option key
- Changing the core command, the title protocol, the `@agent_*` options and formats, or any default of today's options other than the trees' prefixes, which default to the bookmarks' flags while the bookmarks are on
- Unbinding a tool's keys when it is turned off again: as with tamed's own keys, nothing the user set is unbound; a restart of tmux drops them
- New behaviour beyond the helpers', except what the changes above list
- Running a tool through a link to its file from another folder, as `tamed-claude` can be: the keys run the tools from the plugin's folder

## Platforms

- Every tool but `tamed-macos` runs on macOS and Linux. The helpers used `open`, the only other macOS-only command among them; `tamed-follow` finds `xdg-open` on Linux, and the scenarios put a stub first on `PATH` on both
- `tamed-macos` acts only where macOS's commands are found, by capability as `announce` and `woke` do. Its scenarios use stubs for `tccutil` and `defaults`, the second keeping the preferences in the scenario's folder, so no test reads or writes the Mac's own settings; the scenarios of `option-as-meta` that need `plutil` run on the macOS job, and on Linux it reports that it needs macOS
- `stat`, `date`, `find`, `sed` and `awk` keep to forms that BSD and GNU both accept, and awk regular expressions hold no interval braces (mawk 1.3.4); the notes helper's `stat -f` and the workspace helper's `date -r` are BSD's alone and need portable replacements
- The builder and development images get `fzf`, pinned to a release that has every action the tools use (`transform`, `accept-nth`, the `load` event), and `ripgrep`; the macOS job installs both with Homebrew

## Parts Affected

### Core command (`scripts/tamed`)

None.

### Adapters

`scripts/tamed-claude resume <id>` prints `claude --resume <id>` for an id made of letters, digits, `-` and `_`, starting with a letter or a digit, at most 128 characters, the rule the workspace helper applies today with the start the title protocol requires, so that no id reads as an option, and exits 1, printing nothing, for any other; it is the wrapper's second command that prints, after `install`. `resume` is an optional part of an adapter: for the `<agent> <id>` that `@agent_resume` holds, `tamed-workspaces` runs `tamed-<agent> resume <id>` beside it when `<agent>` is a lowercase letter followed by lowercase letters, digits and `-`, as the title protocol takes it, and restores the pane without its agent when that command is missing, fails or prints nothing. It reads `@agent_remote_resume` only for a pane whose program is `vagrant`, and runs the same adapter command inside that Vagrant machine, never on the host.

### Plugin entry point (`tamed.tmux`)

A list of tools, and for each one `"$root/scripts/tamed-<tool>" load`, its failure counted as a failed binding is. It reads no option for this: each tool's `load` reads its own switch, so that a tool's options all live in the tool and the source reader finds each by its literal name.

### Contract

Additions only: the tools' commands and options, and the optional `resume` command of adapters. Nothing in the contract changes.

### Scenario tests (`tests/`)

- `tests/support/plugin.py` gains the list of tools, as `tests/support/adapters.py` lists adapters, so the boundary checks read it: every file under `scripts/` is the core, a listed adapter's wrapper or a listed tool; the tools' files and the modules under `share/lib/` name no agent and no install path; `~` expansion of an option's value and the XDG defaults are not install paths, so the install-path check names install paths more precisely
- `tests/support/source.py` reads the tools' subcommands and `@tamed_*` options, so the coverage test asks a test for each
- Scenarios drive `fzf` inside popups through the second server, as the setup's manual checks did, with a fake editor and stubs for `open`, `xdg-open`, `tccutil` and `defaults`
- One scenario module per tool, its classes acting once in class-scoped fixtures

## Documentation

- README: a Tools section with a part per tool, its keys and what it does, rows in the options table for every new `@tamed_*` option, how to turn a tool off, the adapters' `resume` command under For Adapters and Other Tools, and the tools' limitations
- `CHANGELOG.md`: an Added entry per tool
- `.claude/CLAUDE.md`: the layout (`share/lib/`, the tools), how a tool loads, and the rules for modules

## Order of Work

Each step is one pull request, after this spec and its plan. A tool's pull request adds the tool's acceptance criteria to this spec, one for each behaviour of the helper it replaces, before its scenarios:

1. The images and the macOS job get `fzf` and `ripgrep`
2. The tool mechanism, the test support for tools, the tmux module, and the first two tools: palette and search
3. switch and bookmarks, with the paths and projects modules
4. notes and follow, with the editor, notes and opener modules
5. workspaces, with the adapters' `resume`
6. macos
7. One release of tamed with every tool, then the setup switches to it and drops the helpers, after the user's approval of each

## Decisions

Taken with the user on 2026-12-25:

1. Every tool is on unless set to `off`, as tamed's other features are
2. `tamed-notes` creates the notes folder and its history, so the setup no longer does
3. The macOS helpers come into tamed as `tamed-macos`: the Documents watcher on by default, looking at the folder only while a pane works inside it, and the Option key as a command run once instead of at every load
4. One release once every tool is in, rather than one per pull request

## Open Questions

None.
