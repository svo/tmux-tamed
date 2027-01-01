# Claude Code Skills for tmux-tamed

This directory contains the Claude Code skills tailored to this project's rules: no comments, POSIX sh, one assertion per test, a contract that never changes without a compatibility path, and `./test.sh` as the one quality gate.

## Installed Skills

### 1. Specify
**Directory:** `specify/`
**Invocation:** `/specify <feature-description>` (slash command only; not auto-triggered)

**Purpose:** Spec-driven development entry point. Produces `.specs/<feature-name>/SPEC.md` with user stories, acceptance criteria phrased as what is observed in tmux, the parts of the plugin the feature touches (core command, adapters, `tamed.tmux`, the contract, the scenario tests), platform notes and the compatibility path for every contract change.

**Key features:**
- Derives a kebab-case `<feature-name>` used by `/plan`
- Maps impact onto `scripts/tamed`, `scripts/tamed-claude` and `share/claude-code-hooks.jq`, `tamed.tmux` and `tests/`
- Requires a compatibility path and a contract test for every change to the commands, the title protocol or the `@agent_*` options and formats
- Lists the fake agent commands, stubs and coverage entries the scenario tests need

---

### 2. Plan
**Directory:** `plan/`
**Invocation:** `/plan <spec-name>` (slash command only; not auto-triggered)

**Purpose:** Turns `.specs/<spec-name>/SPEC.md` into `.specs/<spec-name>/PLAN.md`: changes by part and an ordered TDD task list that starts with a failing scenario test and ends with `./test.sh`.

**Key features:**
- Follows the core command's patterns (named functions, named formats, one `tmux` call per state change with the lock first)
- Orders tasks scenario test → core → adapters → `tamed.tmux` → contract → coverage → documentation → `./test.sh`
- Validates that every acceptance criterion maps to a task and every contract change has a compatibility path

---

### 3. Test Generator with One-Assertion Rule
**Directory:** `test-generator/`
**Trigger phrases:** "generate tests", "create tests for", "write test cases", "add test coverage", "add a scenario"

**Purpose:** Generates scenario, contract and boundary tests following the mandatory one-assertion-per-test rule with proper naming (`test_should_X_when_Y`), a class-scoped fixture that runs each scenario once, and `wait_until` for asynchronous hooks.

**Key features:**
- One assertion per test with assertpy (critical project rule)
- A private tmux server per scenario class, loaded through `tests/support/plugin.py`
- The support modules: `tmux.py`, `plugin.py`, `agent.py` (the fake agent in a pane), `screen.py` (the screen through a second server), `processes.py`, `source.py` (what the plugin's source defines), `claude_code.py`, the one module that knows Claude Code, and `adapters.py`, the list of adapters that the checks read
- The fake agent and the `lsappinfo`, `sysctl` and `date` stubs
- Options read with `display-message -p`, the screen through a second server
- A coverage test that reads the commands, observe values and `@tamed_*` options from the source and the hook events from each listed adapter, boundary tests that also hold the README's tables, and each adapter's events table and usage line in its document, to the source, and Hypothesis properties for the hook filter

**Supporting files:**
- `references/scenario-test-examples.md` - Complete examples: a scenario class with its snapshot, a Ctrl-Z scenario, the screen through the `screen` fixture, the stubs, the coverage test, a property

---

### 4. Self-Documenting Code Refactorer
**Directory:** `self-documenting-refactor/`
**Trigger phrases:** "remove comments", "make code self-documenting", "refactor to eliminate comments", "improve code clarity"

**Purpose:** Enforces the strict NO COMMENTS policy across shell, tmux formats, Python and configuration by refactoring to names instead, and says what belongs in the commit message.

**Key features:**
- Strategies for POSIX sh (functions named after their effect, predicates, named numbers), tmux formats (named variables and global options) and Python (split tests, typed helpers)
- No suppression comments: fix the finding or configure the tool
- What goes in the commit message instead of a comment

**Supporting files:**
- `references/refactoring-examples.md` - Before/after examples from this codebase and a commit message that carries the why
- `scripts/find_comments.py` - Scans the checkout for comment lines in every file type the project uses

**Usage:**
```bash
python3 .claude/skills/self-documenting-refactor/scripts/find_comments.py
```

Expected output: `0 comment lines found`

---

### 5. Test-Driven Development
**Directory:** `test-driven-development/`
**Trigger phrases:** "implement feature", "fix bug", "write code", "TDD", "red-green-refactor"

**Purpose:** Enforces the TDD methodology with a strict Red-Green-Refactor cycle. No plugin code is written without a failing scenario test first.

**Key features:**
- Iron Law: no production code without a failing test first
- Red-Green-Refactor cycle enforcement
- Common rationalizations and rebuttals
- Verification checklist for each phase

**Supporting files:**
- `testing-anti-patterns.md` - Common testing pitfalls to avoid

---

### 6. Systematic Debugging
**Directory:** `systematic-debugging/`
**Trigger phrases:** "debug", "fix bug", "test failure", "unexpected behavior", "error", "not working"

**Purpose:** Provides a systematic debugging methodology. Root cause investigation before any fix, which matters for a plugin whose failures are timing, hooks and platform differences.

**Key features:**
- Four-phase process (Root Cause → Pattern Analysis → Hypothesis → Implementation)
- Evidence gathering before fixes
- Architecture questioning after 3+ failed fixes

**Supporting files:**
- `root-cause-tracing.md` - Backward tracing through the call stack
- `defense-in-depth.md` - Multi-layer validation patterns
- `condition-based-waiting.md` - Replace timeouts with condition polling, which is how the scenario tests wait

---

### 7. Verification Before Completion
**Directory:** `verification-before-completion/`
**Trigger phrases:** "done", "complete", "fixed", "passing", "commit", "create PR", "finished"

**Purpose:** Requires running the verification commands and reading their output before any success claim. Here the command is `./test.sh`, and `bin/test` on macOS when macOS-only parts changed.

**Key features:**
- Gate function: Identify → Run → Read → Verify → Claim
- Rationalization prevention table
- Red flag detection for premature claims

---

### 8. Sequential Thinking
**Directory:** `sequential-thinking/`
**Trigger phrases:** "think through", "break down", "analyze step by step", "reason about", "sequential thinking"

**Purpose:** A structured, reflective problem-solving process that breaks complex problems into numbered thought steps with revision, branching, hypothesis generation and verification.

**Key features:**
- Numbered thought steps with scope estimation
- Explicit revision markers when earlier thoughts were wrong
- Branching for exploring alternative approaches
- Hypothesis generation and verification cycles

---

## Licences

`test-driven-development/`, `systematic-debugging/` and `verification-before-completion/` come from [obra/superpowers](https://github.com/obra/superpowers) and are used under the MIT licence; each of the three folders holds its `LICENSE` file with the original copyright notice. The other skills are part of this project and share its [LICENSE](../../LICENSE).

## How Claude Code Uses Skills

### Proactive Skills (Triggered by Claude's Behaviour)
These skills activate automatically based on what Claude is doing, without the user needing to ask:

- **systematic-debugging** — Claude enters this when it encounters a bug, a test failure or unexpected behaviour
- **test-driven-development** — Claude follows this when implementing any feature or bugfix, writing the failing scenario test before plugin code
- **verification-before-completion** — Claude runs this before claiming work is complete: `./test.sh` has run and passed
- **sequential-thinking** — Claude uses this when breaking down complex problems, planning, or weighing trade-offs

### Reactive Skills (Triggered by User Requests)
These skills activate when the user asks for something specific:

- **test-generator** — "Generate tests", "create tests for", "write test cases", "add a scenario"
- **self-documenting-refactor** — "Remove comments", "make code self-documenting", "refactor to eliminate comments"

### Slash-Command-Only Skills
These skills set `disable-model-invocation: true` and only run when the user invokes them:

- **specify** — `/specify <feature-description>` writes `.specs/<feature-name>/SPEC.md`
- **plan** — `/plan <spec-name>` writes `.specs/<spec-name>/PLAN.md`

### Slash Command Invocation
Any skill can be explicitly invoked as a slash command:
- `/specify <feature-description>` - Write a feature specification before any code
- `/plan <spec-name>` - Turn a specification into a TDD task list by part
- `/test-generator` - Generate tests with the one-assertion-per-test rule
- `/self-documenting-refactor` - Refactor code to eliminate comments
- `/test-driven-development` - Follow the TDD red-green-refactor cycle
- `/systematic-debugging` - Apply the systematic debugging methodology
- `/verification-before-completion` - Verify work before claiming completion
- `/sequential-thinking` - Break down complex problems into sequential reasoning steps

### Progressive Disclosure
Skills use progressive disclosure:
- The main `SKILL.md` contains the core guidance
- `references/` directories contain detailed examples and patterns
- `scripts/` directories contain executable helper scripts

Claude Code loads the main skill first, then reads the supporting files as needed.

## Project-Specific Rules Enforced by Skills

All skills enforce these critical project rules:

- **NO COMMENTS** - Code and configuration are self-documenting; the why goes in the commit message
- **One assertion per test** - Each test function has exactly ONE assertpy assertion
- **POSIX sh** - The plugin and the development scripts run under dash and bash-as-sh
- **No hard-coded install paths** - `tamed.tmux` finds its own folder, `scripts/tamed` calls itself through `$0`
- **The contract** - Commands, title protocol, `@agent_*` options and formats change only with a compatibility path
- **Lock sequences** - Never split or reordered
- **Specify before building** - `.specs/<feature>/SPEC.md` and `PLAN.md` before code
- **`./test.sh` is the gate** - Work is finished only when it passes

## Testing Skills

To test if skills are working:

1. **Try trigger phrases in Claude Code:**
   - "Add a scenario for the sessions menu"
   - "Generate tests for the title protocol"
   - "Remove comments from this script"
   - "Debug this flaky scenario"
   - "Implement the quiet option"

2. **Verify skill loads:**
   - Claude should reference the skill in its response
   - Guidance should match the skill's content

3. **Check skill is applied:**
   - Scenarios act once in a class-scoped fixture
   - Tests have one assertion
   - No comments in generated code
   - `./test.sh` is run before claiming completion

## Extending Skills

To add more skills:

1. Create directory: `.claude/skills/skill-name/`
2. Add `SKILL.md` with YAML frontmatter and instructions
3. Optionally add `references/` and `scripts/` subdirectories
4. Use specific trigger phrases in the description
5. Keep the main skill body concise
6. Update this README

## Resources

- [Claude Code Skills Documentation](https://docs.anthropic.com/en/docs/claude-code)
- Project rules: [`.claude/CLAUDE.md`](../CLAUDE.md), and how tamed works: [`.claude/rules/`](../rules/)

## Verification

Check all skills are present:
```bash
ls -la .claude/skills/*/SKILL.md
```

Expected output: one `SKILL.md` per directory listed above
