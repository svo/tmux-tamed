# Feature: adapter-seams

## Overview

Nothing changes for someone watching tmux: no command, option, format, hook or file of the plugin is touched. What changes is how the test suite learns about adapters. The README documents the commands for adapters: tamed's core names no agent, and an adapter tells it what an agent is doing by running its commands from the agent's hooks. The suite, though, is written as if there were exactly one adapter: `tests/support/plugin.py` names one wrapper and one hook filter, `tests/support/source.py` reads the events of that filter and the usage of that wrapper, the boundary tests look for one agent's name in the core and for one events table in the README, the coverage test lists one adapter's events, and three of the four helpers that start the fake agent cannot take another wrapper. The first pull request that adds an adapter would therefore have to rework five modules of the suite beside adding its own files. With the seams, the suite reads a list of adapters. The checks that read every tracked file (comments, the POSIX shell, executable bits, machine paths) hold a new adapter's files already; the ones that name the Claude Code adapter today then hold every listed adapter. Adding an adapter that has a wrapper means adding its files, its usage line and events table in its document, tests that name its events, and its support module, and naming that module in the list; no check is edited. The fake agent also learns to show a busy text other than Claude Code's: the footer's busy text is the one thing on an agent's screen that the core reads, through `asking`'s pattern, so a scenario for another adapter needs the fake agent to show that adapter's text.

## User Stories

- As an author of an adapter for another agent, I want to add my wrapper, my hook definition, my usage line and events table, their tests and my support module, and to name that module in one list, so that the suite holds my adapter to the checks it holds the Claude Code adapter to without my editing those checks
- As an author of an adapter for another agent, I want to supply the reader of my own hook events, so that the coverage and document checks name my events as they name Claude Code's
- As an author of an adapter for another agent, I want to start the fake agent through my wrapper in a window, a session, a split or a shell, and to have it show my agent's busy text, so that my scenarios reach the core through my wrapper and the approval watcher finds my agent's text
- As a tmux user running Claude Code, I want every check that holds its adapter today to fail in the cases it fails in today, so that the adapter I use is held as firmly as before
- As a tmux user or a tool reading tamed's state, I want this change to alter nothing I can see, run or read, so that an upgrade needs nothing from me

## Acceptance Criteria

An adapter is described to the suite by: its wrapper, a shell script under `scripts/` whose source prints its usage as `printf 'usage: %s <usage>\n'`; the words that name its agent; a reader that returns its hook events; the header row of its events table; and the Markdown document that holds that table and the wrapper's usage, the README unless the description names another, which sits outside `scripts/` and `share/`, since the install-path check reads every tracked file there. The list holds one description per adapter, the one the adapter's support module holds; the listed adapters are those descriptions.

The wrapper check is the boundary check that compares the list with the tracked files: every tracked file under `scripts/` other than the core's `scripts/tamed` is some listed adapter's wrapper, and every listed wrapper is tracked. It is handed the list and the tracked names and reports names. A listed wrapper is matched as `scripts/<its file name>`, not by its path, so that a wrapper built in a temporary folder can be handed in.

A made-up adapter is one a test builds in a temporary folder, under names that are no real command, observe value, option or event and that no other test module mentions.

The list and the wrapper check:

- [ ] Given the listed adapters, when the suite reads them, then the Claude Code adapter is among them, described by `scripts/tamed-claude`, the word `claude`, the events of `share/claude-code-hooks.jq`, the header row `Event | Matcher | Command` and the README
- [ ] Given a list that holds a made-up adapter beside the Claude Code adapter, when each derivation of the list (the links, the agents' words, the wrappers, the hook events) is handed that list, then its result holds the made-up adapter's entry and the Claude Code adapter's
- [ ] Given tracked names that include a made-up `scripts/tamed-<agent>` which no listed adapter has as its wrapper, when the wrapper check is handed them, then it reports that name; for the tracked files and the list as they are, it reports nothing
- [ ] Given a list with a made-up adapter whose wrapper is not among the tracked names, when the wrapper check is handed it, then it reports `scripts/<that wrapper's file name>`

What each check reads:

- [ ] Given names that include `tamed.tmux`, a file under `scripts/`, a file under `share/` and a file elsewhere, when the plugin's files are picked out of them, then they are the first three, so a file added under `scripts/` or `share/` and tracked is read without being listed; and given a made-up folder with a file under `scripts/` that holds `~/`, when the install-path check's helper reads it, then it reports that file
- [ ] Given the listed adapters, when a scenario's fake home is prepared, then its `.local/bin` holds a link to the core under `tamed` and `tmux-agent-status`, to the Claude Code wrapper under `tamed-claude` and `tmux-agent-status-claude`, and to every other listed wrapper under its file's name
- [ ] Given a text that holds, anywhere in it and in any letter case, a word a listed adapter declares, as `@tamed_claude_askers` holds `claude`, when the check that the core names no agent reads it, then it reports the text; for today's core files it reports nothing, and an adapter that declares no word raises an error
- [ ] Given a made-up wrapper that sets a made-up `@agent_*` option with `set-option -p`, when the pane options are read for a list that holds it, then that option is among them; for the listed adapters they are the ones the README's `Pane option | Holds` table names
- [ ] Given a listed adapter, when its document is checked, then the document must hold `<wrapper's file name> <usage>`, the usage being what the wrapper's source gives after `usage: %s `; a made-up document without that line fails for the made-up adapter and one with it passes, a copy of the README without `tamed-claude install [--remove PATH]... [SETTINGS]` fails for the Claude Code adapter, and a listed wrapper whose source holds no such line raises an error that names the wrapper
- [ ] Given a listed adapter, when its document is checked, then the document must hold exactly one table under the adapter's header row, naming exactly the events its reader returns; a made-up document that lacks an event, or names one the reader does not return, fails with that event's name and the document's, and a copy of the README without the `Event | Matcher | Command` table raises the error it raises today, `README.md needs one table headed Event | Matcher | Command, found 0`
- [ ] Given a listed adapter, when the coverage test collects its items, then each event its reader returns is an item that some other test module must name; an event two adapters share is one item, since the ids `[hook-event-<name>]` stay unique; and an adapter whose reader returns no event raises an error instead of adding nothing

The fake agent:

- [ ] Given `start_in_session`, `start_in_split` or `start_in_shell` called with a wrapper's path, when the fake agent starts, then its command line names that path after `--hook-command`; called without one, it names the installed `tamed-claude`, as today
- [ ] Given the fake agent, when it reads `busy <words>`, then its screen shows those words where the footer goes; `busy` alone shows `Working... (esc to interrupt)` as today; and `busy off`, as today, erases the line above the cursor, so it removes either footer while that footer is the last line written

Checks made on the change, not tests of the suite:

- [ ] `git diff --stat main...HEAD -- tamed.tmux scripts share` prints nothing on the change's branch
- [ ] Every test id that pytest collects before the change is collected after it, the two lists compared sorted, except that the two README tests for hook events run as `[tamed-claude hook event]` instead of `[hook event]`, and the usage test runs once per listed adapter, its ids taken from the wrappers' file names, as `[tamed-claude]`. The coverage test keeps the kind `hook-event` for every adapter, so `[hook-event-Stop]` and the others stay

## Out of Scope

- Adding an adapter, and anything in `tamed.tmux`, `scripts/` or `share/`
- The contract and the README's rows that describe it: no pane option, format, command or title changes, in behaviour or in wording
- Renaming `plugin.ADAPTER`, `plugin.ADAPTER_COMMAND`, `plugin.OLD_ADAPTER_COMMAND` and `plugin.HOOK_FILTER`: they stay the Claude Code adapter's. The modules that test only that adapter (`tests/contracts/test_install.py`, `tests/contracts/test_claude_code.py`, `tests/properties/test_hook_filter.py`) keep using them, as do `tests/scenarios/test_reload.py`, `tests/scenarios/test_approval.py` and the default wrapper in `tests/support/agent.py`
- Making those three modules generic, or sharing their helpers between adapters: an adapter brings its own install, contract and property tests
- An adapter without a wrapper, whose hooks run `tamed` directly, and a wrapper without a usage line: the list holds only adapters that have both
- A document of its own for the Claude Code adapter: its usage and its events table stay in the README. A document for another adapter is a new documentation file, which the project creates only when its owner asks for it
- Finding adapters by scanning the support modules: the list is written out, and the wrapper check ties it to the tracked files
- A default wrapper per adapter in the fake agent: it stays `tamed-claude`, which acts on the events it knows as its own and hands any other to the core unchanged. A scenario for another adapter that passes no wrapper can therefore pass without that adapter's wrapper having run; an adapter's own start helper passes its wrapper
- The fake agent's hook input and its dialog. The hook input stays the JSON it sends today on standard input (`session_id`, `hook_event_name`, `agent_id`, `background_tasks`); an agent that hands its wrapper something else needs the fake agent changed, in a change of its own. `busy off` still erases only the line above the cursor, and a busy text fits one row of the pane and does not start with the word `off`
- Running the core's scenarios once per adapter
- The `@tamed_*` options: they stay read from `tamed.tmux`, `share/tamed.conf` and `scripts/tamed`. A wrapper's own `@tamed_*` pane options, as `@tamed_claude_askers` is today, are not options of the plugin and get no row and no coverage item; the `@agent_*` pane options a wrapper sets keep their row in `Pane option | Holds`
- Whole-word matching of an agent's words: the check stays a search inside longer text in any letter case, as it is for `claude`, so an adapter declares words the core's files do not hold
- Coverage scoped by adapter. The search stays one search over every other test module: an item counts as named when its name stands in a test's name or in a string with no letter or digit beside it. That holds for an adapter's events as it holds for the core's commands and observe values, whose names (`waiting`, `clear`) stand in many test names: an item can count as named by a test that never runs its adapter, and an event name two adapters share counts as named once any test names it. An adapter therefore names every event in a table of its own contract or property tests, as `TABLE` in `tests/properties/test_hook_filter.py` does
- The checks that read every tracked file: they stay as they are. The comment check knows `#`, and `//` in `.hcl`; a file in a syntax that comments otherwise needs its marker added there
- Anything outside `tests/` and the documentation files named under Documentation. What an adapter needs there, for its wrapper or for its tests, comes with that adapter, as `jq` came with the Claude Code adapter

## Platforms

Both. The change is Python in `tests/` and Markdown; no shell file changes, and no macOS-only tool is involved. The fake agents' command lines are read with `ps -ww -o args= -p`, which BSD and procps both accept, as `processes.command_of` does today.

## Parts Affected

### Core command (`scripts/tamed`)

None.

### Adapters (`scripts/tamed-claude`, `share/claude-code-hooks.jq`, or a new `scripts/tamed-<agent>` with its hook definition)

No file of the adapter changes. Its description lives in the tests; see Scenario tests.

### Plugin entry point (`tamed.tmux`)

None.

### Contract

None. No command, argument, title, option, format or command name changes.

### Scenario tests (`tests/`)

Support modules:

- `tests/support/plugin.py` stays the one place that knows the layout. It gains the type of an adapter's description, whose document is the README unless one is named; two functions that give the path of a command under `scripts/` and of a file under `share/` by name, with which the module's own paths are built, so that an adapter's support module names its files without knowing where they are; a function that picks the plugin's files (`tamed.tmux` and the paths that start with `scripts/` or `share/`) out of the names it is handed; and, for the wrapper check, one that picks the wrappers' names out of the names it is handed and one that gives the tracked name of a wrapper, so that `adapters.py` does not spell `scripts/`. `PLUGIN_FILES` goes; its one reader, the install-path check, hands the tracked files to the function that picks the plugin's files. `LINKS` stays, the core and the Claude Code wrapper under their new and old names, which are the old names the contract keeps; `install(home)` takes further links, and `tests/contracts/test_install.py` keeps calling it without any. The four Claude Code names stay
- `tests/support/claude_code.py`, which holds everything the tests know about Claude Code, gains the adapter's description: the wrapper, the word `claude`, the header row `Event | Matcher | Command`, the README as its document, and the reader of its events, which is today's `source.hook_events()` moved next to the agent it reads, with the marks only it uses: the keys of `ours` in the hook filter
- `tests/support/adapters.py` is new: the list of adapters, what is derived from it (the links of a fake home, the agents' words, the wrappers, the hook events) and the wrapper check. The list is a list literal with one description per line in the order of the wrappers' names, and each adapter's support module is imported on a line of its own in the same order, so that two changes that each add an adapter touch no common line. Each derivation and the wrapper check take the list as an argument, so a test can hand them a made-up adapter. The module is imported by `tests/conftest.py` and by test modules only, so the generic support modules still name no agent. It is a module of its own because the list must import each adapter's support module, and those import `plugin.py` and `agent.py` today and, once the events reader has moved, `source.py` for its parsing, so the list inside any of the three would be an import cycle
- `tests/support/source.py` keeps the parsing (`text_after`, `nesting`) and loses the names of the hook filter and of the wrapper: `hook_events` moves, `adapter_usage` takes the wrapper, and `pane_options` takes the files. `PANE_OPTION_FILES` goes; its caller in `tests/test_boundaries.py` hands `pane_options` the core's script and configuration and the listed wrappers. `OPTION_FILES` does not change
- `tests/support/agent.py`: `start_in_session`, `start_in_split` and `start_in_shell` take a wrapper as `start_in_window` does, so the four helpers take the same argument. `FakeAgent.busy()` and `FakeAgent.busy(False)` keep their meaning; the footer's text is a further argument
- `tests/support/fake_agent.py`: `busy <words>`

Tests:

- `tests/conftest.py`: the `home` fixture hands `plugin.install` the links the list gives, each listed wrapper under its file's name; a test in `tests/test_boundaries.py` reads that fixture and expects a link for every listed wrapper
- `tests/test_boundaries.py`: the checks above read the list, and two new tests run the wrapper check on the tracked files, one for each direction. The failure texts of the document checks name the document that was read, as the table error does, and the three README tests keep their names, which are exact for every adapter listed today. A new class, `TestAMadeUpAdapter`, builds a made-up adapter once, in a class-scoped fixture, in a temporary folder (a wrapper that prints a usage line and sets a made-up `@agent_*` pane option, a hook definition, a Markdown document with a usage line and an events table, a core text that holds its word) and returns a frozen snapshot of what each helper reports for it; each outcome is one test. Where a criterion says an error is raised, the fixture catches it and keeps its message, so the test still has its one assertion. Two more tests run the document checks against copies of each listed adapter's document, for the Claude Code adapter the README, without its events table and without its usage line. File contents are built from single-line string constants, since a source line that starts with `#` would fail the comment check on the test file itself
- `tests/contracts/test_claude_code.py`: tests that the Claude Code adapter is listed and described as the first criterion says, its reader compared with that module's own reading of the hook filter, so that `tests/test_boundaries.py` and `tests/test_coverage.py` name no agent
- `tests/test_coverage.py`: items are collected per listed adapter. Four tests inside this module, the one the coverage search leaves out, show that a made-up event is an item, that an event two adapters share is one item, that no module names it, and that an empty reader raises. That event is this module's own, not the one `tests/test_boundaries.py` uses, which the search would find
- `tests/test_smoke.py`: one class, `TestFakeAgentThroughAGivenWrapper`, whose class-scoped fixture starts fake agents through `start_in_session`, `start_in_split` and `start_in_shell`, each under a name of its own, since the name is also the control fifo's, once with the link under the old wrapper name, which every fake home already holds, and once without a wrapper; reads each agent's command line with `processes.command_of`; shows a made-up busy text and removes it with `busy off`, then the default one and removes it with a second `busy off`; and returns a frozen snapshot. Each outcome is one test
- The tests of the list assert that an entry is contained and never how many there are, since a test that counts the adapters would change with every adapter. The Claude Code adapter's own contract, install and property tests keep their exact hook tables

No stub is needed. Outcomes are read as elsewhere: the screen through `FakeAgent.shows`, processes through `tests/support/processes.py`.

No coverage list entries: no command, observe value, option or hook event is new.

## Documentation

- README: no change
- `CONTRIBUTING.md`: the sentence on the README's tables, where the Claude Code hook events become each listed adapter's, and one step saying what an adapter adds: its files, with a wrapper that prints its usage as `printf 'usage: %s <usage>\n'`; its usage line and events table in its document; tests that name each of its events; its support module with its description and a start helper of its own, which passes its wrapper; the import of that module on a line of its own and its entry in the list. The step also says that the words an adapter declares are found inside longer text, so they are words the core's files do not hold, and that the checks read tracked files, so new files are staged before the gate runs
- `.claude/CLAUDE.md`: under Framework, the bullet on `plugin.py` and the bullet on the other support modules, which becomes one bullet per module; under The fake agent and the stubs, the first bullet (`busy [words]`); the Coverage, Boundaries and Contracts bullets; one paragraph saying what an adapter is to the tests
- The skill documents under `.claude/skills` change with it: `test-generator/SKILL.md` (the rows for `plugin.py`, `agent.py`, `claude_code.py` and `source.py`, a row for `adapters.py`, the fake agent's commands, the sentence on which modules name an agent, the Boundary and Coverage bullets), `test-generator/references/scenario-test-examples.md` (the two observations on the coverage test, and the one that `claude_code` is the one support module that knows Claude Code, which `adapters.py` now lists), `README.md` there (the support modules and the coverage line), and `specify/SKILL.md` and `plan/SKILL.md` (the list of helpers). `plugin.HOOK_FILTER` stays, so the examples that use it need no edit
- The sentences that say hook events are in the README's tables say the adapter's document: in `CONTRIBUTING.md`, step 4 of During Development and the last Success Criteria line of `.claude/CLAUDE.md`, the specify and plan skills, and the checklist of the test-generator skill
- `CHANGELOG.md`: no entry; nothing changes for a user of the plugin

## Open Questions

None that block the plan. Two were settled on review:

- A listed adapter may name a Markdown document of its own for its usage line and its events table, with the README as the default. The Claude Code section takes fifty of the README's lines; a section of that size for each agent would crowd out the plugin's own documentation. The other way, every adapter's usage and events table would go into the README, each table under a header row of its own
- `tests/support/adapters.py` is created, although the project creates files only when necessary. The other places for the list were `tests/support/source.py` with every adapter's reader written there, which puts agents' names into a generic module; the empty `tests/support/__init__.py`, which makes every import of a support module load every adapter; and `tests/conftest.py`, which test modules would then import
