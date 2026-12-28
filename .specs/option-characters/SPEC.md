# Feature: option-characters

## Overview

`tamed-macos option-as-meta` makes Terminal's Option key send Meta, so that tmux's `M-` keys work. The price is the characters the keyboard layout puts on Option: with Meta on, Option-Shift-hyphen arrives as `Esc _` instead of `—`, which zsh reads as `insert-last-word`, so an em dash can no longer be typed in any pane, an agent's prompt included. tamed now turns Meta on for its users, and gives none of those characters back. This feature lets `tamed-macos` bind keys in the root table that type the three that writing prose misses most, the em dash, the en dash and the ellipsis, each through an option that names its key. The keys are opt-in: a binding takes its `M-` key away from every program in every pane, and which key gives which character depends on the keyboard layout.

## User Stories

- As a tmux user on a Mac with Option-as-Meta on, I want Option-Shift-hyphen, Option-hyphen and Option-semicolon to type `—`, `–` and `…` again in every pane, so that I can write prose in an agent's prompt or an editor without turning Meta off
- As a tmux user whose programs use `M-_`, `M--` or `M-;`, such as zsh's `insert-last-word` or an editor's commands, I want tamed to take none of them unless I ask, so that they keep working
- As a tmux user with another keyboard layout, I want to choose the key for each character, so that it matches where my layout puts the character
- As the owner of a setup that bound these keys itself, I want tamed to take over a key that already types the same character, so that I can drop my own bindings and set the options instead

## Acceptance Criteria

- [ ] Given `@tamed_macos_em_dash_key M-_`, `@tamed_macos_en_dash_key M--` and `@tamed_macos_ellipsis_key 'M-;'`, when `tamed.tmux` runs and a client attached to the server sends `Esc _`, `Esc -` and `Esc ;` to a pane running `cat`, then the pane shows `—`, `–` and `…`, read from the screen through a second server
- [ ] Given those options, when `tamed.tmux` runs, then `list-keys -N -T root` notes the keys as `Type an em dash`, `Type an en dash` and `Type an ellipsis`, so that `prefix ?` and the palette can show them
- [ ] Given the three options unset, as by default, or empty, when `tamed.tmux` runs, then no key in the root table types any of the three characters
- [ ] Given `@tamed_macos off`, when `tamed.tmux` runs, then no key types any of the three characters, with the options set
- [ ] Given a key option that names a key bound to something else, when `tamed.tmux` runs, then that key keeps its binding and the other characters' keys are bound
- [ ] Given a key option that names a key already bound to `send-keys -l` with that same character, as a setup's own binding is, when `tamed.tmux` runs, then tamed takes the key over, and `list-keys -N` shows tamed's note
- [ ] Given a key option that names a key tmux does not know, such as `Ctrl-s`, when `tamed.tmux` runs, then that key is not bound, the other characters' keys are bound, the rest of tamed loads, and `tamed.tmux` exits 1 with tmux's message naming the key, as for any tool's key
- [ ] Given the options set, when `tamed.tmux` runs twice, then each key types its character, with tamed's note
- [ ] Given `tamed-macos load` outside tmux, then it still exits 0 and prints nothing; given an action it does not know, then it still exits 1 and prints nothing

## Out of Scope

- Other characters of the Option layer. The opening curly quotes are on Option-`[` and Option-`]`, which with Meta on arrive as `Esc [` and `Esc ]`, the start of the CSI and OSC sequences that terminals send, so the README warns against binding them; accented letters come from dead keys, which Meta replaces altogether
- Finding the keyboard layout, or whether Option-as-Meta is on: the user names the keys
- Unbinding a key when its option is emptied or changed, or when the tool is turned off: as with every key tamed binds, it stays bound until the server restarts or the user unbinds it
- Terminals other than Terminal: `option-as-meta` changes only Terminal, but the keys work for any terminal that sends Option as Meta

## Platforms

- Both. The keys are bound on macOS and Linux alike, since they matter wherever the terminal sends Option as Meta, such as a tmux on Linux reached over ssh from a Mac, and no macOS command is involved
- The characters are written in the source as `printf` octal escapes, so the script stays ASCII and reads the same under any locale; tmux 3.8 stores and lists them as UTF-8 under a UTF-8 locale and under `LC_ALL=C` alike

## Parts Affected

### Core command (`scripts/tamed`)

None.

### Adapters

None.

### Plugin entry point (`tamed.tmux`)

None. `tamed-macos load`, which `tamed.tmux` runs with every tool's, reads three new options, each a key in the root table, empty by default, where empty binds no key:

- `@tamed_macos_em_dash_key`: types `—` (U+2014)
- `@tamed_macos_en_dash_key`: types `–` (U+2013)
- `@tamed_macos_ellipsis_key`: types `…` (U+2026)

Each key is bound as `bind-key -N <note> -T root <key> send-keys -l <character>`, through `literal` so that `M-;` is not taken for a command separator. A key that is bound already keeps its binding unless that binding is `send-keys -l` with the same character, which counts as tamed's own, as a key bound to the helper a tool replaces does. The keys are bound before the Documents watcher's check for `tccutil`, so that they are bound on Linux too. `tamed-macos` sends its output to `/dev/null` from the start, so `load` keeps a copy of its standard output for the bindings, through which tmux's message for a key it does not know reaches `tamed.tmux`, as every other tool's does, and `load` exits 1 when a binding fails.

### Contract

None. The `@tamed_*` options are not part of the contract.

### Scenario tests (`tests/`)

In `tests/scenarios/test_macos.py`, each class marked `server_stubs(MACOS_STUBS)`, so that no real `tccutil` runs:

- `TestOptionCharacters`: `@tamed_macos on` and the three keys set; the fixture opens a window running `cat`, attaches the screen, sends `M-_`, `M--` and `M-\;` through it and waits for the line; one test per character on the screen, and one per note
- `TestOptionCharactersUnset`: `@tamed_macos on` and no key set; one test per character that no root binding types it
- `TestOptionCharactersWithTamedMacosOff`: `@tamed_macos off` and the keys set; no root binding types any of them
- `TestOptionCharacterKeysBoundBeforeTamedLoads`: `M-_` bound to `display-message mine`, `M--` bound by the setup's line, `bind -N 'Mine' -n M-- send-keys -l –`; the first keeps its binding, the second gets tamed's note, and `M-;` is bound
- `TestOptionCharacterKeyThatTmuxRejects`: `@tamed_macos_em_dash_key Ctrl-s`, marked `plugin_load_may_fail`; the load exits 1, its output names `Ctrl-s`, and the en dash's key is bound
- `TestOptionCharactersLoadedTwice`: the keys set and the plugin loaded again; the em dash's key keeps tamed's note and types it

The coverage test finds the three options through these tests' names. `test_should_do_nothing_when_a_tool_runs_outside_tmux` and `test_should_fail_quietly_when_a_tool_is_given_an_action_it_does_not_know` in `tests/scenarios/test_tools.py` hold `tamed-macos` to the tools' contract as it is.

## Documentation

- README: three rows in the options table; a row in the keys table for the three keys, which bind nothing until set; in the macOS tool's paragraph, what the keys are for, that Apple's U.S. and Dvorak layouts put `—` on Option-Shift-hyphen, `–` on Option-hyphen and `…` on Option-semicolon, so `M-_`, `M--` and `M-;`, that `M-;` must be quoted in `tmux.conf`, that a bound key no longer reaches the programs in the panes, and that `M-[` and `M-]` must not be chosen
- `.claude/CLAUDE.md`: the three options in the options table
- `CHANGELOG.md`: an entry under `Unreleased`, `Added`

## Open Questions

None. The keys could have been on by default behind one switch, `@tamed_macos_option_characters`, with the three key options only to move them. The three key options alone were chosen: a key bound by default would take `M-_` from zsh for every user of tamed who has Meta on, whether or not they want the characters, and a key option names the key it takes.
