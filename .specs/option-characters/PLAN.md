# Plan: option-characters

## Implementation Strategy

The feature is three key bindings that `tamed-macos load` makes, so it touches one tool, its scenarios and the documentation, and nothing of the core, the adapters, `tamed.tmux` or the contract.

- `scripts/tamed-macos` gains a function, `bind_character`, that binds one key in the root table to `send-keys -l` with one character, and `load` calls it three times, once for each option, before the Documents watcher's check for `tccutil`, so that the keys are bound on Linux too
- `bind_tool_key` in `share/lib/tmux.sh` cannot recognise a key as the tool's own when its binding does not run `tamed-<tool>`, as a `send-keys` binding does not, so `bind_character` asks `list-keys -F '#{key_command}'` for the key's command and binds the key when that is empty, the key being unbound, or exactly `send-keys -l <character>`, which is tamed's own binding from an earlier load or a setup's binding of the same character. Any other binding stays. A key tmux does not know makes `list-keys` fail and leaves the command empty, so `bind-key` runs and prints tmux's message, as `bind_tool_key` lets it
- The characters are `printf` octal escapes, `\342\200\224`, `\342\200\223` and `\342\200\246`, so that the script stays ASCII
- `tamed-macos` sends everything to `/dev/null` before it looks at its action. `exec 3>&1` before that keeps `load`'s standard output on descriptor 3, and `bind_character` writes `bind-key`'s message there, so that `tamed.tmux` prints it, and `load` exits 1 when a binding fails, after starting the watcher as before. Nothing started in the background inherits descriptor 3: the watcher is started by tmux through `run-shell -b`
- The `literal` of `share/lib/tmux.sh` turns `M-;` into `M-\;` for both `list-keys` and `bind-key`
- No hard-won fact changes; the order of `load`'s steps keeps the watcher's behaviour

## Changes by Part

### Scenario tests (`tests/`)

In `tests/scenarios/test_macos.py`, every class marked `server_stubs(str(MACOS_STUBS))`:

- `TestOptionCharacters` (`@tamed_macos on`, the three keys set): the fixture opens a window running `cat` in the screen's session, attaches the screen, sends `M-_`, `M--` and `M-\;`, waits for the three characters, and reads the notes with `list-keys -N -T root`
  - `test_should_type_an_em_dash_when_tamed_macos_em_dash_key_is_pressed`
  - `test_should_type_an_en_dash_when_tamed_macos_en_dash_key_is_pressed`
  - `test_should_type_an_ellipsis_when_tamed_macos_ellipsis_key_is_pressed`
  - `test_should_note_the_em_dash_key_when_tamed_macos_em_dash_key_is_set`, and the same for the en dash and the ellipsis
- `TestOptionCharactersUnset` (`@tamed_macos on`, no key set): `list-keys -T root`
  - `test_should_bind_no_key_to_an_em_dash_when_tamed_macos_em_dash_key_is_unset`, and the same for the en dash and the ellipsis
- `TestOptionCharactersWithTamedMacosOff` (`@tamed_macos off`, the keys set): `list-keys -T root`
  - `test_should_bind_no_key_to_an_em_dash_when_tamed_macos_is_off`
- `TestOptionCharacterKeysBoundBeforeTamedLoads` (`M-_` bound to `display-message mine`, `M--` bound to `send-keys -l –` with the note `Mine`, the three keys set)
  - `test_should_keep_the_users_binding_when_tamed_macos_em_dash_key_names_a_bound_key`
  - `test_should_take_over_the_key_when_tamed_macos_en_dash_key_names_a_key_that_types_an_en_dash`
  - `test_should_bind_the_ellipsis_key_when_another_character_key_is_bound_already`
- `TestOptionCharacterKeyThatTmuxRejects` (`plugin_load_may_fail`, `@tamed_macos_em_dash_key Ctrl-s`, the en dash's key set): the load's status and output, and the root table
  - `test_should_report_the_failure_when_tamed_macos_em_dash_key_is_not_a_key`
  - `test_should_name_the_rejected_key_when_tamed_macos_em_dash_key_is_not_a_key`
  - `test_should_still_bind_the_en_dash_key_when_tamed_macos_em_dash_key_is_not_a_key`
- `TestOptionCharactersLoadedTwice` (the keys set, the plugin loaded once more in the fixture)
  - `test_should_keep_the_em_dash_key_when_tamed_loads_twice`, on the binding
  - `test_should_keep_the_em_dash_keys_note_when_tamed_loads_twice`

The three options appear in test names, which the coverage test reads. The tools' tests for running outside tmux and for an unknown action already include `tamed-macos`.

### Core command (`scripts/tamed`)

None.

### Adapters

None.

### Plugin entry point (`tamed.tmux`)

None: `tamed-macos load` reads `@tamed_macos_em_dash_key`, `@tamed_macos_en_dash_key` and `@tamed_macos_ellipsis_key`, each empty by default.

### Contract and compatibility

None.

### Documentation

- README: the three options in the options table; a row in the keys table; the macOS tool's paragraph
- `.claude/CLAUDE.md`: the options table
- `CHANGELOG.md`: `Unreleased`, `Added`

## Task List

1. [ ] scenario test: `tests/scenarios/test_macos.py`: the six classes, failing
2. [ ] tool: `scripts/tamed-macos`: `bind_character`, descriptor 3, and `load` until the scenarios pass
3. [ ] coverage: the three options found in test names
4. [ ] documentation: README, `.claude/CLAUDE.md`, `CHANGELOG.md`
5. [ ] `./test.sh` passes, and `bin/test` on macOS; a live check in a private server that `Esc _` types `—`

## Testing Strategy

- One assertion per test, using assertpy, named `test_should_<behaviour>_when_<condition>`
- One private tmux server per scenario class; each fixture acts once and returns a frozen snapshot
- The typing scenario waits for the characters on the screen with `wait_for_text` and a deadline
- Bindings and notes read with `list-keys`; the load's status and output from `plugin.try_load`
- Verify with `./test.sh`, then `bin/test` on macOS

## Risks and Mitigations

- Risk: tmux takes `Esc` and the key for two keys when they reach the client apart → Mitigation: the outer server's `send-keys` writes both bytes of each key at once, as a terminal does
- Risk: `M-;` read as a command separator → Mitigation: `literal` in the tool and `argument` in the tests
- Risk: descriptor 3 kept open by something that outlives `load` and holds `run-shell` up → Mitigation: `load` starts nothing in the background itself
- Risk: a key held by a binding that types the same character under another form, such as `send-keys -t ... -l —` → Mitigation: only the exact command counts as tamed's, so such a binding stays, which keeps the character typed
