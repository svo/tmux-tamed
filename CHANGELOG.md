# Changelog

All notable changes to tamed are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `tamed.tmux`, the entry point that TPM runs, or `run-shell <folder>/tamed.tmux`; it finds its own folder, so the plugin works wherever it is installed
- The options `@tamed_quiet`, `@tamed_next_key`, `@tamed_menu_key`, `@tamed_trees`, `@tamed_status` and `@tamed_window_names`, whose defaults keep the earlier behaviour, and `@tamed_tree_pane_prefix`, `@tamed_tree_window_prefix` and `@tamed_tree_session_prefix` for the trees
- A change to `@tamed_quiet` acts at once, and a key that tmux does not know binds nothing without keeping the rest of tamed from loading
- `@tamed_command`, which holds the absolute path of `scripts/tamed` that the hooks and keys run
- The `@agent_status_right` format, tamed's part of `status-right`, for users who place it themselves
- `tamed-claude install [--remove PATH]... [SETTINGS]`, which merges the Claude Code hooks into `settings.json` without ever leaving it empty; run through a link, it also replaces the hooks of an install through the plugin's folder
- The hook filter, `share/claude-code-hooks.jq`, also removes the hooks of the paths given after `--args`
- The title protocol accepts the prefix `tamed`: `tamed waiting <label>`, `tamed working` and `tamed clear`
- One message, and nothing else, on a tmux server older than 3.8, shown once a client is attached
- Linux support: where `lsappinfo` or `sysctl` is missing, a client that shows the pane counts as looking at it, and there is no wake to account for

### Changed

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

- The command names `tmux-agent-status` and `tmux-agent-status-claude` keep working through links to `scripts/tamed` and `scripts/tamed-claude` for this release, and go after it

### Fixed

- The subscriptions and the approval watcher run when the core's path holds a `'`, `#`, `$`, `"` or `\`; before, the panes stopped changing state and approvals went unnoticed, with no error
- On Linux, an agent whose command name is longer than 15 characters keeps its marks when it is suspended with Ctrl-Z, instead of losing them

[Unreleased]: https://github.com/svo/tmux-tamed/commits/main
