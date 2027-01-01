# Contributing

Welcome to the `tmux-tamed` contributor's guide. tamed is a small tmux plugin written in POSIX shell and tmux formats, tested from Python by driving real tmux servers. Contributions follow a few strict conventions, described below and in detail in [`.claude/CLAUDE.md`](.claude/CLAUDE.md) and the files in [`.claude/rules/`](.claude/rules/) that it lists.

If you are new to Git or to contributing to open source projects, check out the [FreeCodeCamp contribution guide](https://github.com/FreeCodeCamp/how-to-contribute-to-open-source) and [contribution-guide.org](https://www.contribution-guide.org/).

All contributors are expected to act in accordance with the [Python Software Foundation's Code of Conduct](https://www.python.org/psf/conduct/).

## Issue Reports

Found a bug or have an idea? Please search the [issue tracker](https://github.com/svo/tmux-tamed/issues) first, including closed issues. If none match, open a new one.

Be sure to include:

- the output of `tmux -V`
- your operating system and its version (macOS or Linux, and the distribution)
- the agent and the adapter in use (for example Claude Code with `scripts/tamed-claude`), and how tamed is loaded (TPM or `run-shell`) with any `@tamed_*` options you set
- steps to reproduce, and what you saw in the status line, window names, trees or messages
- a minimal `tmux.conf` that shows the problem, if possible

## Documentation Improvements

The documentation is Markdown: `README.md`, this file, `CHANGELOG.md` and the guidance under `.claude/`. Submit changes through GitHub's web editor or from a local checkout. Boundary tests hold the documentation's tables to the source: the commands, the `@tamed_*` options and the `@agent_*` formats and pane options must all be named in their table in the README, and each adapter's hook events in the table of its document, which is the README unless the adapter names another; everything the tables name must exist in the source. A documentation change that names a new command needs the command too, and a new option needs its row.

## Code Contributions

### Prerequisites

- `tmux`: 3.8
- `docker`: 29 (any engine, for example colima)
- `vagrant`: 2.4.9, for the development box
- `ansible`: 2.21 (`ansible-core` with `community.general`), for provisioning the development box
- `packer`: 1.16, only for building the images by hand

Running `./test.sh` needs only Docker.

### Setup

1. Fork the [repository](https://github.com/svo/tmux-tamed) and clone it locally:

   ```bash
   git clone git@github.com:<you>/tmux-tamed.git
   cd tmux-tamed
   ```

2. Either start the development box, which has every tool `bin/test` needs:

   ```bash
   vagrant up
   vagrant ssh
   ```

   or use only Docker and run the checks in the builder image:

   ```bash
   ./test.sh
   ```

### Start Coding

1. Create a new branch:

   ```bash
   git checkout -b my-feature
   ```

2. For a new feature, write the specification and the plan first: `/specify <feature-description>` produces `.specs/<feature>/SPEC.md` and `/plan <feature>` produces `.specs/<feature>/PLAN.md`.

3. Write the failing scenario test first, then make it pass. The plugin stays POSIX sh (it runs under dash on Debian and bash-as-sh on macOS), names no agent in its core (`tamed.tmux`, `scripts/tamed`, `share/tamed.conf`), and has no hard-coded install paths: hooks and keys call the command through `@tamed_command`.

4. No comments in any code or configuration file, and no suppression comments. Explain the why in the commit message instead.

5. Exactly one assertpy assertion per test, named `test_should_<behaviour>_when_<condition>`, independent of order.

6. Changes to the contract (the commands and their arguments, the title protocol, the `@agent_*` options and formats, the old command names) come with a compatibility path, a contract test for both forms and a `CHANGELOG.md` entry under `Unreleased`.

7. Every new command, observe value, `@tamed_*` option and hook event needs a test that names it; `tests/test_coverage.py` reads them from the source and fails for any without one.

8. An adapter for another agent joins the test suite with its files and one entry in a list. It adds:

   - its files: a wrapper, `scripts/tamed-<agent>`, whose source prints its usage as `printf 'usage: %s <usage>\n'`, and what it installs into the agent's configuration, under `share/`
   - in its document, which is the README unless it names another Markdown file outside `scripts/` and `share/`: the usage line, `tamed-<agent> <usage>`, and one table of its hook events
   - tests that name each of its events
   - its support module under `tests/support/`, with its description, a `plugin.Adapter` (the wrapper, the words that name its agent, a reader that returns its hook events, the header row of its events table, its document), and a start helper of its own, which hands its wrapper as `adapter` to `start_in_window`, `start_in_session`, `start_in_split` or `start_in_shell` in `tests/support/agent.py`: given none, the fake agent's hooks run `tamed-claude`, so a scenario could pass without the adapter's wrapper having run
   - in `tests/support/adapters.py`, the import of that module on a line of its own and its description as one entry of `ADAPTERS`, both in the order of the wrappers' names

   The words an adapter declares are found in any letter case and inside longer text, so choose words the core's files (`tamed.tmux`, `scripts/tamed`, `share/tamed.conf`) do not hold. The checks read the tracked files, so stage new files before the gate runs.

   For JSON and YAML, an adapter finds two tools in the builder image, the development box and the macOS job: `jq` and [mikefarah's `yq`](https://github.com/mikefarah/yq), which Homebrew has as `yq`. Nothing in the repository uses `yq` yet, so `bin/test` on a Mac does not need it. The first adapter that uses it adds `yq` to the tools listed under Testing.

### Testing

`./test.sh` is the gate. It runs `bin/test` in the builder image: ansible-lint on the playbooks, `shellcheck -x` and `shfmt -d -i 4 -ln posix` on every tracked file whose first line is `#!/bin/sh`, then tox with flake8, black, bandit, semgrep, pip-audit, radon, xenon, mypy and pytest in random order.

```bash
./test.sh
```

On macOS, `bin/test` also runs directly, given tmux, shellcheck, shfmt, jq, fzf, ripgrep, ansible-lint and tox (all in Homebrew); the tools' scenarios open `fzf` and `rg` and do not skip without them and the `community.general` collection that the playbooks use. Homebrew's ansible-lint runs its own Ansible, which does not see the collections of Homebrew's `ansible`, so install the collection with the `ansible-galaxy` that comes with ansible-lint. This installs `community.general` 14.1.0, the release the macOS job of the Test workflow lints with, from its GitHub repository at the commit of its tag; `--no-deps` keeps `ansible-galaxy` from asking Ansible Galaxy for dependencies, which the collection does not have, so the install works while Galaxy is down:

```bash
"$(brew --prefix ansible-lint)/libexec/bin/ansible-galaxy" collection install --no-deps git+https://github.com/ansible-collections/community.general.git,cc761228a823927e5e9e85a6d8b0683aa0269ddd
```

`bin/test` is the only way to exercise the macOS-only parts (`lsappinfo`, the wake check, BSD `ps`, `sed` and `date`), so run it as well when you touch them:

```bash
bin/test
```

While working:

```bash
tox -e format
tox -e watch
bin/run-local -c
```

`tox -e format` formats the Python with black and the shell with shfmt. `tox -e watch` reruns the tests on every change. `bin/run-local` starts a private tmux server with the plugin loaded from the checkout and the fake agent in a pane, then attaches; `-c` first removes what earlier runs left behind. It never touches your own tmux server.

Changes to behaviour also deserve a live check with a real agent in a private tmux server before the pull request.

### Push and Pull Request

1. Push your branch:

   ```bash
   git push -u origin my-feature
   ```

2. Open a pull request on GitHub with these sections:

   - **Why**: the problem or the need
   - **What changes**: the behaviour, the files, and any compatibility path
   - **Testing**: what `./test.sh` and, where relevant, `bin/test` on macOS and the live check showed
   - **After merging**: anything a maintainer or a user must do, or "nothing"

   Commit messages have an imperative subject and a prose body, wrapped at 72 columns, that explains why and how. Pull requests run the Test workflow on Linux and macOS; a pull request that changes the builder image is tested with the image it builds.

## Release Process (Maintainers Only)

1. Rename the `Unreleased` section of `CHANGELOG.md` to the version and its date, and start a new, empty `Unreleased` section above it.

2. Tag the release with an annotated tag and push the tag:

   ```bash
   git tag -a vX.Y.Z -m "tamed X.Y.Z"
   git push origin vX.Y.Z
   ```

3. Publish a GitHub release for the tag, with the notes taken from that section of `CHANGELOG.md`:

   ```bash
   gh release create vX.Y.Z --title vX.Y.Z --notes-file <notes>
   ```

## Resources

- Rules: [`.claude/CLAUDE.md`](.claude/CLAUDE.md); how tamed works and the test conventions: [`.claude/rules/`](.claude/rules/)
- The Claude Code skills: [`.claude/skills/README.md`](.claude/skills/README.md)
- Issue tracker: <https://github.com/svo/tmux-tamed/issues>
- Repository: <https://github.com/svo/tmux-tamed>
