# Plan: adapter-seams

## Implementation Strategy

All of the change is Python under `tests/` and Markdown. `tamed.tmux`, `scripts/` and `share/` are not touched, and neither is the README. The suite learns about adapters from one list, `ADAPTERS` in the new module `tests/support/adapters.py`; each entry is a description, `plugin.Adapter`, that the adapter's own support module holds.

Every check that names the Claude Code adapter today becomes two things: a helper that is handed what it reads (a list, tracked names, files, a document) and reports names, and a test that hands it the real thing and expects nothing reported, as the boundary tests do today. The same helper, handed a made-up adapter, shows that the check would hold a second one. A class-scoped fixture builds that made-up adapter once in a temporary folder and returns a frozen snapshot of what each helper reports.

Files edited: `tests/support/plugin.py`, `tests/support/source.py`, `tests/support/claude_code.py`, `tests/support/agent.py`, `tests/support/fake_agent.py`, `tests/conftest.py`, `tests/test_boundaries.py`, `tests/test_coverage.py`, `tests/test_smoke.py`, `tests/contracts/test_claude_code.py`, `CONTRIBUTING.md`, `.claude/CLAUDE.md` and the skill documents the spec names. File created: `tests/support/adapters.py`, for the reason the spec gives.

Key decisions:

- The description is a frozen dataclass in `plugin.py`, the module every adapter's support module already imports: `Adapter(wrapper: Path, words: tuple[str, ...], hook_events: Callable[[], list[str]], events_header: tuple[str, ...], document: Path = README)`. `plugin.README` is new, and `tests/test_boundaries.py` takes its `README` from there
- The Claude Code adapter's description is `claude_code.DESCRIPTION`, so that it is not taken for `plugin.ADAPTER`, the wrapper's path
- The four Claude Code names in `plugin.py` stay, so the 31 uses in the six modules the spec lists as keeping them do not change. The other six uses, five in `tests/support/source.py` and one in `tests/test_boundaries.py`, are in the code this plan moves or hands in
- `tests/test_boundaries.py` and `tests/test_coverage.py` name no agent once they read the list, and spell no folder of the layout: the made-up tracked names come from `plugin.SCRIPTS_FOLDER`, `plugin.SHARE_FOLDER`, `plugin.ENTRY.name` and `plugin.tracked_name`. What must name Claude Code, that it is listed and how it is described, goes into its own contract module
- No test counts the adapters; tests of the list assert that entries are contained
- Helpers return a dict or lists, never generators, and an argument a helper reads more than once is typed as a collection (`Collection[str]`, `Sequence[plugin.Adapter]`, `Mapping[str, str]`), so that handing in a generator is a type error and not a check that silently reads nothing the second time
- The made-up names are no real command, observe value, option or event, and no tracked test module holds them today: the wrapper `tamed-daydream`, the words `daydream` and `Woolgather`, the events `Imagined` and `Pondered`, the event `Wondered` that only one faulty document names, the pane option `@agent_daydream`, the usage `rehearse [FOLDER]`, the header row `Signal | Does`, and the texts `@tamed_DAYDREAM_askers` and `woolgathering`, each of which holds a word inside a longer one in another letter case. In `tests/test_coverage.py` the event is `Mused`, which no other test module may hold. In `tests/test_smoke.py` the busy words are `Mulling it over (tap to hush)`, shorter than the 80 columns of a session that `start_in_session` opens
- The coverage search reads every test's name and every string of every other test module. The new tests' names and strings therefore hold none of the core's command and observe words as whole words (`check`, `watch`, `next`, `clear`, `ready`, `waiting`, `working`, `asking`, `observe`, `sessions`, `answered`, `gone`, `quiet`, `live`, `suspended`, `resumed`), so that none of them counts as a test of that item; the rows of the made-up documents hold only the made-up events and the word `marks`

Hard-won facts it leans on: 5 and 6. The footer's busy text is what `asking`'s pattern looks for, since output alone cannot tell an open dialog from work; that is why the busy text is the one part of the fake agent's screen that an adapter varies. No tmux behaviour changes, so no lock, format or hook is involved.

## Changes by Part

### Scenario tests (`tests/`)

Support modules:

- `tests/support/plugin.py`
  - `SCRIPTS_FOLDER = "scripts"` and `SHARE_FOLDER = "share"`; `script_path(name)` and `share_path(name)`, the path of a command under `scripts/` and of a file under `share/`, defined above the constants that are now built with them: `SCRIPT`, `ADAPTER`, `CONF` and `HOOK_FILTER`. Every test that loads the plugin or reads the filter therefore runs both
  - `README = ROOT / "README.md"` and `Adapter`, as above
  - `plugin_files(names)`: the names that are `tamed.tmux` or start with `scripts/` or `share/`, in the order handed in. `PLUGIN_FILES` goes
  - `wrapper_names(names)`: the names that start with `scripts/`, other than `scripts/tamed`; `tracked_name(wrapper)`: `scripts/<the wrapper's file name>`
  - `install(home, further=None)`: links every entry of `LINKS` and of `further`, a mapping of command name to target, leaving a name that is already linked as it is, as today; the Claude Code wrapper is in both, under `tamed-claude`. `LINKS` does not change
- `tests/support/claude_code.py`: `WORD = "claude"`, `EVENTS_HEADER = ("Event", "Matcher", "Command")`, `hook_events()` moved from `source.py` with `OURS`, `TABLE_MARK`, `BRACES`, `opens_brace` and `closes_brace`, calling `source.text_of`, `source.text_after` and `source.nesting`, and `DESCRIPTION = plugin.Adapter(plugin.ADAPTER, (WORD,), hook_events, EVENTS_HEADER)`
- `tests/support/adapters.py`, new
  - `from tests.support import claude_code` on a line of its own, then `from tests.support import plugin`
  - `ADAPTERS: list[plugin.Adapter]`, a list literal with a trailing comma after its one entry, `claude_code.DESCRIPTION`, which black keeps on a line of its own
  - `links(listed)`: each wrapper's file name mapped to the wrapper; `wrappers(listed)`: the wrappers; `words(listed)`: every adapter's words, raising `ValueError` that names the wrapper of an adapter that declares none; `hook_events(listed)`: every adapter's events, each once, raising `ValueError` that names the wrapper of an adapter whose reader returns none
  - the wrapper check, one function per direction: `unlisted_wrappers(listed, tracked)`, the names `plugin.wrapper_names(tracked)` gives that are no listed wrapper's `plugin.tracked_name`, and `untracked_wrappers(listed, tracked)`, the listed wrappers' tracked names that are not among `tracked`
- `tests/support/source.py`: `hook_events` and its marks leave; `pane_options(files)` reads the files it is handed and `PANE_OPTION_FILES` goes; `adapter_usage(wrapper)` reads the wrapper it is handed and its error names that wrapper. `OPTION_FILES`, `text_of`, `text_after` and `nesting` stay
- `tests/support/agent.py`: `start_in_session`, `start_in_split` and `start_in_shell` gain `adapter: Path | None = None` as their last argument and hand it to `command_line`, whose default stays the installed `tamed-claude`. `FakeAgent.busy(on=True, text="")` sends `busy off` when `on` is false, `busy <text>` quoted with `shlex.join` when a text is given, and `busy` otherwise
- `tests/support/fake_agent.py`: `set_busy` erases the previous line when its first word is `off`, writes its words joined by spaces and a newline when it has any, and writes `BUSY_FOOTER` otherwise

Tests:

- `tests/conftest.py`: the `home` fixture calls `plugin.install(home, adapters.links(adapters.ADAPTERS))`. While one adapter is listed this links nothing new, since `LINKS` holds its wrapper, so the edit cannot be shown failing first. `test_should_link_every_listed_wrapper_when_the_home_fixture_prepares_a_fake_home` in `tests/test_boundaries.py` reads the `home` fixture and expects no name of `adapters.links(adapters.ADAPTERS)` to be missing from its `.local/bin`; it passes when written and holds the next adapter
- `tests/test_smoke.py`, `TestFakeAgentThroughAGivenWrapper`. Its class-scoped fixture starts six fake agents: the sessions `given-session` and `usual-session`, the splits `given-split` and `usual-split` of the server's first pane, and the shells `given-shell` and `usual-shell`. The three given ones get the fake home's link under the old wrapper name as their wrapper, the three usual ones none. It reads each command line with `processes.command_of(fake.pid)`. With `given-split`, whose command line is not on its screen since it was started with `exec`, it sends `busy` with the made-up words, waits for them with `server.wait_until` and `FakeAgent.shows`, sends `busy off` and waits for them to go, then does the same with `busy` alone and the whole footer, `fake_agent.BUSY_FOOTER` without its newline. Ten tests, each on one field of the frozen snapshot:
  - `test_should_name_the_given_wrapper_as_the_hook_command_when_the_agent_starts_in_a_session`, `..._in_a_split`, `..._in_a_shell`: the command line ends with `--hook-command <the given link>`
  - `test_should_name_the_installed_wrapper_as_the_hook_command_when_no_wrapper_is_given_for_a_session`, `..._for_a_split`, `..._for_a_shell`: it ends with `--hook-command <the installed tamed-claude>`
  - `test_should_show_the_given_words_when_busy_is_given_words`, `test_should_erase_the_given_words_when_busy_is_turned_off`, `test_should_show_the_usual_footer_when_busy_is_given_no_words`, `test_should_erase_the_usual_footer_when_busy_is_turned_off_again`
- `tests/test_boundaries.py`
  - Helpers:
    - `Documented(kind, document, header, items)`, a frozen dataclass whose `items` is the reader, `Callable[[], list[str]]`, called inside `unnamed` and `undefined`, so that collecting the module reads no source, as today
    - `events_kind(adapter)`, the `Documented` for an adapter's events, named `<wrapper's file name> hook event`, read from its document under its header row; `documented_kinds(listed)`, the four README kinds followed by `events_kind` of each listed adapter
    - `table_headed(document, header)`, whose error names the document's file; `unnamed(kind)` and `undefined(kind)`, the two differences the README tests assert on today; `not_named(kind)`, `not_defined(kind)` and `not_shown(adapter)`, the failure texts, each with the document's file name
    - `pane_option_files(listed)`, the core's script and configuration and the listed wrappers
    - `naming_an_agent(texts, words)`, the names of the texts that hold a word in any letter case
    - `naming_an_install_path(root, names)`, the plugin's files under `root` that hold an install path
    - `usage_line(adapter)` and `unshown_usage(adapter)`, the usage line in a list when the adapter's document does not hold it
    - `without_table(markdown, header)`, one loop over `groupby` that leaves out the table under that header row
    - `written(path, lines)`, which writes a made-up file from single-line strings, and `refusal(check)`, which calls a check and returns its `ValueError`'s message, so that no fixture holds a loop or a `try`
  - Existing tests, same names: `test_should_name_no_agent_when_a_file_belongs_to_the_core` hands `naming_an_agent` the core's texts and `adapters.words(adapters.ADAPTERS)`; `test_should_name_no_install_path_when_a_file_belongs_to_the_plugin` hands `naming_an_install_path` the checkout and the tracked files; the two README tests are parametrized over `documented_kinds(adapters.ADAPTERS)` with the kind as the id, which gives `[command]`, `[option]`, `[format]`, `[pane option]` and `[tamed-claude hook event]`; the usage test is parametrized over `adapters.ADAPTERS` with the wrapper's file name as the id and expects `unshown_usage(adapter)` to be empty, described with `not_shown(adapter)`
  - New tests on the tracked files: `test_should_list_every_wrapper_when_a_file_is_tracked_under_scripts` and `test_should_track_every_wrapper_when_an_adapter_is_listed`
  - `TestAMadeUpAdapter`. Its class-scoped fixture, from `tmp_path_factory`, writes a folder with `scripts/tamed-daydream` (the usage line, a `set-option -p` of `@agent_daydream`, and `~/`), a hook definition whose reader returns `Imagined` and `Pondered`, five documents (complete, without the usage line, without `Pondered`, with `Wondered` as well, with the events table twice), a second `tamed-daydream` without a usage line in a folder of its own, and three texts of which the second holds `@tamed_DAYDREAM_askers` and the third `woolgathering`. It hands the helpers the made-up adapter beside the listed ones. Of `documented_kinds` of that list it reads only each kind's name and document, and it runs the events table's checks on `events_kind` of the made-up adapter alone, since the README's pane option kind would report `@agent_daydream` for that list. The usage line is written `printf 'usage: %s rehearse [FOLDER]\\n'`, with the backslash doubled in the Python source, since the reader looks for a backslash and an `n`. One test per field of the snapshot, 23 in all:
    - the list: `test_should_link_the_made_up_wrapper_beside_the_listed_ones_when_the_list_holds_it`, `test_should_hold_the_made_up_word_beside_the_listed_ones_when_the_list_holds_it`, `test_should_hold_the_made_up_wrapper_beside_the_listed_ones_when_the_list_holds_it`, `test_should_hold_the_made_up_event_beside_the_listed_ones_when_the_list_holds_it`, `test_should_hold_the_made_up_events_kind_beside_the_listed_ones_when_the_list_holds_it`, `test_should_refuse_the_adapter_when_it_declares_no_word`, `test_should_name_the_wrapper_when_its_reader_returns_no_event`
    - the wrapper check: `test_should_report_the_wrapper_when_a_tracked_file_under_scripts_is_no_listed_wrapper`, `test_should_report_the_wrapper_when_a_listed_wrapper_is_not_tracked`
    - the plugin's files: `test_should_pick_the_entry_and_the_files_under_scripts_and_share_when_names_are_handed_in`, `test_should_report_the_file_when_a_file_under_scripts_names_an_install_path`
    - the fake home: `test_should_link_the_core_and_every_wrapper_when_a_fake_home_is_prepared`, which calls `plugin.install` on a temporary home with `adapters.links` of the listed adapters and the made-up one
    - the words: `test_should_report_the_text_when_it_holds_an_agents_word_inside_a_longer_one_in_another_letter_case`
    - the pane options: `test_should_read_the_pane_option_when_a_wrapper_sets_it`
    - the usage: `test_should_report_the_usage_when_the_document_does_not_show_it`, `test_should_report_nothing_when_the_document_shows_the_usage`, `test_should_name_the_wrapper_when_it_prints_no_usage`, `test_should_name_the_document_when_it_does_not_show_the_usage`
    - the events table: `test_should_report_the_event_when_the_document_does_not_name_it`, `test_should_report_the_event_when_the_document_names_one_the_reader_does_not_return`, `test_should_name_the_document_when_it_does_not_name_an_event`, `test_should_name_the_document_when_it_names_an_event_the_reader_does_not_return`, `test_should_refuse_the_document_when_it_has_two_events_tables`
  - `TestADocumentWithoutItsAdaptersParts`. Its class-scoped fixture is parametrized over `adapters.ADAPTERS` with the wrapper's file name as the id. For the adapter it copies the document twice under the document's own file name, each copy into a temporary folder of its own: once through `without_table`, and once with `usage_line(adapter)` replaced by nothing; it then runs the document checks on each. Two tests: `test_should_refuse_the_document_when_it_has_no_events_table`, whose error is `<document's file name> needs one table headed <header row>, found 0`, for the Claude Code adapter `README.md needs one table headed Event | Matcher | Command, found 0`, and `test_should_report_the_usage_when_the_document_has_lost_it`
- `tests/contracts/test_claude_code.py`, six tests on the description: `test_should_be_listed_when_the_suite_reads_its_adapters`, `test_should_describe_its_wrapper_when_the_adapter_is_listed`, `test_should_declare_its_agents_word_when_the_adapter_is_listed`, `test_should_read_the_events_the_filter_hooks_when_the_adapter_is_listed`, which compares the moved reader with this module's own `HOOKED_EVENT` reading of the filter, `test_should_head_its_events_table_as_the_readme_does_when_the_adapter_is_listed` and `test_should_keep_its_usage_and_events_in_the_readme_when_the_adapter_is_listed`
- `tests/test_coverage.py`: `coverage_items(listed)` takes the list and reads the events through `adapters.hook_events(listed)`; `ITEMS = coverage_items(adapters.ADAPTERS)`, so the ids stay `[hook-event-<name>]`. Four tests with adapters made up from module constants: `test_should_list_an_event_when_a_listed_adapter_defines_it`, `test_should_list_an_event_once_when_two_adapters_share_it`, `test_should_find_no_module_when_no_test_names_an_event` and `test_should_refuse_the_adapter_when_its_reader_returns_no_event`. The last hands `coverage_items` an adapter whose reader returns `Mused` beside one whose reader returns nothing, since `items_of` already raises for a list with no event at all, and uses assertpy's `raises(ValueError).when_called_with`, one chain and the suite's first use of it
- No stub and no new fake agent command beyond the words of `busy`. No coverage list entry: no command, observe value, option or hook event is new

### Core command (`scripts/tamed`)

- No change

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`, new adapters)

- No change

### Plugin entry point (`tamed.tmux`)

- No change

### Contract and compatibility

- None

### Documentation

- `CONTRIBUTING.md`: in the sentence on the README's tables, the Claude Code hook events become each listed adapter's hook events in its document; a new step after the one on coverage says what an adapter adds, as the spec lists it
- `.claude/CLAUDE.md`: the Framework bullet on `plugin.py` (`install(home, further)`, the description, the layout functions); the bullet on the other support modules, split into one bullet per module, with `adapters.py`, what `claude_code.py` and `source.py` now hold, and in `agent.py` the wrapper that all four start helpers take and the text `busy` takes; one paragraph on what an adapter is to the tests; the first bullet under The fake agent and the stubs (`busy [words]`); the Coverage bullet (events per listed adapter); the Boundaries bullet (the tracked files in place of `plugin.PLUGIN_FILES`, the wrapper check, the events table and the usage in each adapter's document); the Contracts bullet (the Claude Code contract module also holds how the adapter is listed and described); step 4 of During Development and the last Success Criteria line (the adapter's document)
- The skill documents, as the spec lists them: `test-generator/SKILL.md`, `test-generator/references/scenario-test-examples.md`, `.claude/skills/README.md`, `specify/SKILL.md` and `plan/SKILL.md`
- README and `CHANGELOG.md`: no change

## Task List

Each task starts with its failing tests and ends with the suite green. Two tests cannot fail first and are named where they come.

1. [ ] specification and plan. Before task 2, on `main`: remove `build/pytest.xml`, run the gate and keep its report as `build/pytest-main.xml`, which stays untracked since `.gitignore` holds `build/`
2. [ ] fake agent: `TestFakeAgentThroughAGivenWrapper` in `tests/test_smoke.py`; then `busy <words>` in `fake_agent.py`, `FakeAgent.busy` and the wrapper argument of the three start helpers in `agent.py`
3. [ ] the plugin's files: the two tests of `TestAMadeUpAdapter` on them; then `SCRIPTS_FOLDER`, `SHARE_FOLDER`, `script_path`, `share_path` and the four constants built with them, `plugin_files`, `naming_an_install_path`, and the install-path test reading the tracked files; `PLUGIN_FILES` goes
4. [ ] the description and the list: first `plugin.README`, `plugin.Adapter`, the reader moved into `claude_code.py` with `DESCRIPTION`, and `adapters.py` with `ADAPTERS` alone, which the test modules need in order to be collected; then the six tests in `tests/contracts/test_claude_code.py`, the six list tests of `TestAMadeUpAdapter` and the four tests in `tests/test_coverage.py`, failing on `links`, `wrappers`, `words`, `hook_events` and `coverage_items(listed)`; then those, and both callers of `source.hook_events` reading `adapters.hook_events(adapters.ADAPTERS)`. `test_should_find_no_module_when_no_test_names_an_event` uses only what exists today and passes when written
5. [ ] the wrapper check: its two tests on the tracked files and its two in `TestAMadeUpAdapter`; then `plugin.wrapper_names`, `plugin.tracked_name`, `adapters.unlisted_wrappers` and `adapters.untracked_wrappers`
6. [ ] the fake home: its test in `TestAMadeUpAdapter`; then `plugin.install(home, further)`, the `home` fixture, and the test on the `home` fixture, which passes when written
7. [ ] the words: their test in `TestAMadeUpAdapter`; then `naming_an_agent` and the core test reading `adapters.words`
8. [ ] the pane options and the usage: their five tests in `TestAMadeUpAdapter` and the usage test of `TestADocumentWithoutItsAdaptersParts`; then `source.pane_options(files)`, `source.adapter_usage(wrapper)`, `pane_option_files`, `usage_line`, `unshown_usage`, `not_shown` and the usage test per listed adapter; `PANE_OPTION_FILES` goes. Until task 9 the `pane option` entry of `DOCUMENTED` reads `source.pane_options(pane_option_files(adapters.ADAPTERS))`
9. [ ] the events table: its five tests in `TestAMadeUpAdapter` and the table test of `TestADocumentWithoutItsAdaptersParts`; then `Documented`, `events_kind`, `documented_kinds`, `table_headed(document, header)`, `without_table`, `unnamed`, `undefined`, `not_named`, `not_defined`, and the two README tests over the kinds; `DOCUMENTED`, `documented`, `defined` and the module's own `README` go
10. [ ] documentation: `CONTRIBUTING.md`, `.claude/CLAUDE.md`, the skill documents
11. [ ] the checks on the change, once everything is committed: `git diff --stat main...HEAD -- tamed.tmux scripts share` prints nothing. The test ids: remove `build/pytest.xml` and run the gate on the branch. A report counts only from a run that reached pytest and ran the whole suite, since tox stops before pytest when an earlier check fails. An id is a `testcase`'s `classname` and `name` together, the parameters in `name`. Compared as sets, every id of `build/pytest-main.xml` is in the branch's report except three: `test_should_name_every_item_the_source_defines_when_the_readme_lists_a_kind[hook event]`, `test_should_name_only_items_the_source_defines_when_the_readme_lists_a_kind[hook event]` and `test_should_show_the_usage_of_the_install_command_when_the_readme_explains_the_hooks`
12. [ ] `./test.sh` passes; `bin/test` on macOS, since the smoke class reads command lines with BSD `ps`. No live check with a real agent: no behaviour of the plugin changes

## Testing Strategy

- One assertion per test, using assertpy (`assert_that`), never bare `assert`
- Test names follow `test_should_<behaviour>_when_<condition>`
- One private tmux server for `TestFakeAgentThroughAGivenWrapper`, killed afterwards; the boundary, contract and coverage tests start none
- The fake agent's screen is awaited with `server.wait_until` and a deadline; the boolean it returns is the outcome
- Class-scoped fixtures act once and return frozen snapshots. Where a helper raises inside a fixture, the fixture keeps the message through `refusal` and the test reads it; the coverage module, which has no fixture, uses assertpy's `raises(...).when_called_with(...)`
- Tests pass under `--random-order --random-order-bucket=class`; the lists read when the modules are collected (`ADAPTERS`, the kinds, `ITEMS`) hold readers and names, not what the readers return
- New files are staged before the gate runs: the comment, shell and wrapper checks and the lint in `bin/test` read `git ls-files`
- Verify with `./test.sh`

## Risks and Mitigations

- Risk: black joins a collection of one entry onto one line, so two pull requests that each add an adapter would change the same line → Mitigation: a list literal with a trailing comma, which black keeps one entry per line, and an import per line; a tuple of one would be joined. Two adapters added at the same place in the list still need a merge by hand
- Risk: the list imports a module that imports the list → Mitigation: only `tests/conftest.py` and test modules import `adapters.py`; no support module does
- Risk: a helper handed a generator reads it once and reports nothing the second time, as `naming_an_agent` would for every core file after the first → Mitigation: lists and dicts as results, collections as argument types, which mypy strict holds, and three texts in the made-up adapter's test, of which the first holds no word
- Risk: a new test's name or string names a command or an observe value and so satisfies the coverage search for it → Mitigation: the words listed under Key decisions stay out of the new tests, and the made-up names are no real item
- Risk: a test id changes unnoticed → Mitigation: task 11 compares the two reports
- Risk: `ps` shows the fake agent's command line differently on macOS and Linux → Mitigation: `-ww -o args=` as `processes.command_of` already uses, and the tests read only the end of the line
- Risk: a busy text wider than the pane wraps, so `capture-pane` does not find it and `busy off` erases only its last row → Mitigation: the made-up words are shorter than the narrowest pane the fixture opens, and the fixture prints nothing between a footer and its `busy off`
- Risk: a fixture or helper exceeds xenon grade A → Mitigation: one comprehension per helper; `written` for every made-up file and `refusal` for every caught error, so no fixture holds a loop or a `try`; `without_table` is one loop
- Risk: mypy strict rejects a call through the description's `hook_events` field → Mitigation: the field is annotated `Callable[[], list[str]]` on a frozen dataclass and called as `adapter.hook_events()`; `./test.sh` runs mypy
- Risk: six fake agents make the smoke module slow → Mitigation: one class, one fixture, no quiet period to wait for
