# Self-Documenting Code: Examples from This Codebase

Examples from tamed's own shell, tmux formats and tests that need no comments, followed by before-and-after refactorings and the commit message that carries what a comment would have said.

## Table of Contents
1. [Pattern 1: Functions Named After Their Effect](#pattern-1-functions-named-after-their-effect)
2. [Pattern 2: Formats Stored in Named Variables](#pattern-2-formats-stored-in-named-variables)
3. [Pattern 3: Named Fields in `read`](#pattern-3-named-fields-in-read)
4. [Pattern 4: Predicates That Say What True Means](#pattern-4-predicates-that-say-what-true-means)
5. [Pattern 5: Tests Whose Names Are the Sentence](#pattern-5-tests-whose-names-are-the-sentence)
6. [Before/After Refactoring Examples](#beforeafter-refactoring-examples)
7. [The Commit Message Carries the Why](#the-commit-message-carries-the-why)

---

## Pattern 1: Functions Named After Their Effect

**Location:** the core command, `park()` and `resume()`

```sh
park() {
    tmux set-option -p -o -F -t "$TMUX_PANE" @agent_suspended \
        "$1 #{?@agent_working,working #{@agent_working},waiting #{@agent_waiting} #{@agent_label}}" \; \
        set-option -p -u -t "$TMUX_PANE" @agent_waiting \; \
        set-option -p -u -t "$TMUX_PANE" @agent_working \; \
        set-option -p -u -t "$TMUX_PANE" @agent_label
}
```

**Why This Works:**
- `park` says what happens to the marks of a stopped agent; the caller reads `park "$pid"` and moves on
- The first command is the lock (`set-option -o`), so the name also tells the reader the sequence runs at most once
- Its counterpart is `resume`, so the pair reads as a story

**What This Replaces:** a comment such as "save the marks while the agent is stopped with Ctrl-Z".

---

## Pattern 2: Formats Stored in Named Variables

**Location:** the top of the core command

```sh
shells='^-?(ba|da|fi|k|tc|z|c)?sh$'
gone="#{||:#{pane_dead},#{&&:#{m/r:$shells,#{pane_current_command}},#{!=:#{pane_current_command},#{@agent_command}}}}"
quiet="#{e|>:#{t/d:pane_last_output_time},$silence}"
back='#{&&:#{!:#{pane_dead}},#{==:#{pane_current_command},#{@agent_command}}}'
condition="#{?@agent_working,#{?$gone,gone,#{?$quiet,quiet,live}},#{?@agent_waiting,#{?$gone,gone,waiting},#{?@agent_suspended,#{?$back,resumed,suspended},}}}"
```

**Why This Works:**
- Each variable answers one question about the pane: is the agent `gone`, is the pane `quiet`, is the agent `back`
- `condition` composes them, and its outcome words (`gone`, `quiet`, `live`, `waiting`, `resumed`, `suspended`) are the values `observe` receives, so the format and the `case` in `observe` use the same vocabulary
- `shells` names the regular expression instead of leaving it inline twice

**What This Replaces:** a paragraph of comments above one unreadable line.

---

## Pattern 3: Named Fields in `read`

**Location:** `inspect()`

```sh
inspect() {
    read -r window waiting labelled covered since state <<EOF
$(tmux display-message -p -t "$TMUX_PANE" \
        "#{window_id} #{?@agent_waiting,1,0} #{?@agent_label,1,0} #{&&:#{window_zoomed_flag},#{&&:#{!:#{pane_zoomed_flag}},#{!:#{pane_floating_flag}}}} #{?pane_last_output_time,#{pane_last_output_time},0} $condition")
EOF
    [ -n "$window" ]
}
```

**Why This Works:**
- One `display-message` fetches six facts; the `read` names each of them in order, so `covered` and `since` mean something wherever they are used later
- The function succeeds only when the pane exists, which is what `inspect || exit 0` reads as

**What This Replaces:** comments mapping positional fields to meanings.

---

## Pattern 4: Predicates That Say What True Means

**Location:** `stopped()`

```sh
stopped() {
    read -r tty command <<EOF
$(tmux display-message -p -t "$TMUX_PANE" '#{pane_tty} #{@agent_command}')
EOF
    [ -n "$tty" ] && [ -n "$command" ] &&
        ps -o pid=,pgid=,stat=,ucomm= -t "${tty#/dev/}" |
        awk -v command="$command" -v cut=15 '
            function starts(text, prefix) { return index(text, prefix) == 1 }
            $1 == $2 && $3 ~ /^T/ && (starts($4, command) || (length($4) >= cut && starts(command, $4))) { pid = $1; found++ }
            END { if (found != 1) exit 1; print pid }
        '
}
```

**Why This Works:**
- `if pid=$(stopped); then park "$pid"; else forget; fi` reads as the rule it implements
- The awk condition spells out the three facts that make a process the stopped agent: it leads its process group, its state starts with `T`, and its name and the recorded command start the same way, whichever of the two the system cut
- `starts` names the prefix test that `index(...) == 1` hides, and `cut` names the length at which `ps` may have cut the name

**What This Replaces:** a comment explaining how Ctrl-Z differs from an exit. That explanation lives in the commit message and in `.claude/rules/facts-tmux.md`.

---

## Pattern 5: Tests Whose Names Are the Sentence

```python
def test_should_keep_earlier_time_when_waiting_is_repeated(self, repeated: Repeated) -> None:
    assert_that(repeated.waiting_after_second_call).is_equal_to(repeated.waiting_after_first_call)
```

**Why This Works:**
- The name states the behaviour and the condition; the single assertion states the reading
- The snapshot fields (`waiting_after_first_call`, `waiting_after_second_call`) name the moments, so no comment needs to explain the fixture

---

## Before/After Refactoring Examples

### Scenario 1: A Lock Explained by a Comment → Named Function

**BEFORE (With Comments - FORBIDDEN):**
```sh
# set-option -o fails if @agent_waiting is already set, which stops the
# whole sequence, so only the first caller gets to set the label and announce
tmux set-option -p -o -t "$TMUX_PANE" @agent_waiting "$(date +%s)" \; \
    set-option -p -t "$TMUX_PANE" @agent_label "$label" && announce
```

**AFTER (Self-Documenting):**
```sh
start_waiting() {
    started=$1
    shift
    tmux set-option -p -o -t "$TMUX_PANE" @agent_waiting "$started" \; \
        set-option -p -u -t "$TMUX_PANE" @agent_working \; \
        set-option -p -F -t "$TMUX_PANE" @agent_title "$title" "$@"
}

if start_waiting "$(date +%s)" \; set-option -p -t "$TMUX_PANE" @agent_label "$label"; then
    announce
fi
```

**Improvements:**
- `start_waiting` succeeds only when this call was the one that started the waiting; the `if` reads as that rule
- The lock mechanics go into the commit message, once, instead of above every use

---

### Scenario 2: An Inline Format with a Comment → Global Options

**BEFORE (With Comments - FORBIDDEN):**
```sh
# window name gets " (N waiting...)" when several panes wait, else the one title
set -g window-status-format '#I:#W#{?#{e|>:#{n:#{P:#{?@agent_waiting,x,}}},1}, (#{n:#{P:#{?@agent_waiting,x,}}} waiting...),#{P:#{?@agent_waiting, (#{?@agent_title,#{q/h:@agent_title} ,}waiting...),}}}#{?window_flags,#{window_flags}, }'
```

**AFTER (Self-Documenting):**
```sh
set -g @agent_window_waiting '#{n:#{P:#{?@agent_waiting,x,}}}'
set -g @agent_window_suffix '#{?#{e|>:#{E:@agent_window_waiting},1}, (#{E:@agent_window_waiting} waiting...),#{P:#{?@agent_waiting, (#{?@agent_title,#{q/h:@agent_title} ,}waiting...),}}}'
set -g window-status-format '#I:#W#{E:@agent_window_suffix}#{?window_flags,#{window_flags}, }'
```

**Improvements:**
- `@agent_window_waiting` counts, `@agent_window_suffix` phrases, the window format places; each name is the explanation
- The pieces become part of the contract other tools can read, which the inline version never could

---

### Scenario 3: A Python Helper with Comments → Names and Types

**BEFORE (With Comments - FORBIDDEN):**
```python
def wait(cond, t=10):
    # poll every 200ms until cond is true or t seconds passed
    end = time.monotonic() + t
    while not cond():
        if time.monotonic() > end:
            return False  # timed out
        time.sleep(0.2)
    return True
```

**AFTER (Self-Documenting):**
```python
def wait_until(condition: Callable[[], bool], timeout_seconds: float = 10.0, interval_seconds: float = 0.2) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(interval_seconds)
    return True
```

**Improvements:**
- `timeout_seconds` and `interval_seconds` carry the units; `deadline` says what the number is
- The return type and the name `wait_until` say what `False` means

---

### Scenario 4: A Suppression Comment → Configuration or a Fix

**BEFORE (With Comments - FORBIDDEN):**
```sh
# shellcheck disable=SC2086
tmux "$@" $extra
```

**AFTER (Self-Documenting):**
```sh
set -- "$@" set-option -p -t "$TMUX_PANE" @agent_label "$label"
tmux "$@"
```

**Improvements:**
- Building the argument list with `set --` is what the script does everywhere, so the word-splitting shellcheck warned about never happens
- If a check must stay off project-wide, `.shellcheckrc` is the place, not a line in the script

---

## The Commit Message Carries the Why

A comment that explained a hard-won fact becomes a commit message like this one:

```
Park the marks of an agent stopped with Ctrl-Z

Ctrl-Z brings the shell to the front of the pane, which looks exactly
like the agent exiting: pane_current_command becomes the shell and the
condition format reports the agent gone. The only visible difference is
a stopped process-group leader on the pane's terminal, which ps shows
with a state starting with T.

observe now checks for that process before forgetting the pane. When it
finds one, it moves the marks into @agent_suspended with their original
times and the label, so that resuming with fg can put them back exactly
as they were, without announcing again. pane_current_command is cut to
15 characters while ps -o ucomm shows 16 on macOS, so the process name
is matched by prefix rather than by equality.
```

The subject is imperative; the body explains the behaviour relied on, the alternative that does not work, and the platform detail that shaped the code. `git blame` on `stopped()` leads straight to it.

---

## Quick Reference: When You're Tempted to Add a Comment

| Temptation | Refactoring Solution | Example from Codebase |
| --- | --- | --- |
| "This drops the marks" | Function named after the effect | `forget` |
| "This format means the agent is gone" | Format in a named variable | `gone` |
| "Field 4 is whether the pane is covered" | Name every field in `read -r` | `read -r window waiting labelled covered since state` |
| "This only matches the stopped agent" | Predicate that prints the result and fails otherwise | `stopped` |
| "15 is tmux's command width" | Named number | `current_command_width=15` |
| "This test checks two things" | Two tests, one assertion each | `test_should_..._when_...` |
| "This task builds tmux because apt's is old" | The task's `name:` | Ansible `name:` |
| "shellcheck is wrong here" | Fix it, or `.shellcheckrc` | `set -- "$@" ...` |
| "Here is why" | The commit message | the example above |

See `.claude/CLAUDE.md` for the rules, and `.claude/rules/` for the state table and the facts every change must respect.
