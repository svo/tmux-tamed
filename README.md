# tmux-tamed

**TMUX Agents Marked Everywhere, Dependably**

[![Test](https://github.com/svo/tmux-tamed/actions/workflows/test.yml/badge.svg)](https://github.com/svo/tmux-tamed/actions/workflows/test.yml)
[![Build Builder](https://github.com/svo/tmux-tamed/actions/workflows/builder.yml/badge.svg)](https://github.com/svo/tmux-tamed/actions/workflows/builder.yml)
[![Build Development](https://github.com/svo/tmux-tamed/actions/workflows/development.yml/badge.svg)](https://github.com/svo/tmux-tamed/actions/workflows/development.yml)

tamed marks the panes where coding agents such as Claude Code are working or waiting, and shows the marks in the status line, window names, trees and a sessions menu. It needs tmux 3.8 or later and runs on macOS and Linux.

## Prerequisites

- `tmux`: 3.8
- `docker`: 29 (any engine, for example colima)
- `vagrant`: 2.4.9, for the development box
- `ansible`: 2.21 (`ansible-core` with `community.general`), for provisioning the development box
- `packer`: 1.16, only for building the images by hand

## Quick Start

For development:

```bash
vagrant up
vagrant ssh
bin/test
```

The box has every tool `bin/test` needs. On the host, `./test.sh` runs the same gate in the builder image and needs only Docker.

## Usage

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
