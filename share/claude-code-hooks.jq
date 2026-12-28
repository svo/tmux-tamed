def as_shell_word: if test("^[A-Za-z0-9_./+:,@%-]+$") then . else @sh end;

def spellings: ., (@sh | .[1:-1]);

def run($arguments):
  {hooks: [{type: "command", command: "\($hook | as_shell_word) \($arguments)", timeout: 5}]};

def waiting: run("waiting 'Claude Code'");

def asking: run("asking 'Claude Code' 3 'esc to interrupt'");

def working: run("working");

def ready: run("ready 'Claude Code'");

def clear: run("clear");

def ours:
  {
    Stop: [waiting],
    StopFailure: [waiting],
    Interrupt: [waiting],
    PermissionRequest: [asking],
    PreToolUse: [{matcher: "AskUserQuestion|ExitPlanMode"} + waiting],
    Notification: [
      {matcher: "permission_prompt"} + asking,
      {matcher: "idle_prompt|elicitation_dialog|elicitation_url_dialog"} + waiting
    ],
    UserPromptSubmit: [working],
    PostToolBatch: [working],
    SessionStart: [{matcher: "startup|resume|clear|fork"} + ready],
    SessionEnd: [clear]
  };

def replaced: [$script, ($ARGS.positional[] | select(length > 0))];

def calls_replaced:
  ((.command? // "") | tostring) as $command
  | any(replaced[] | spellings; . as $path | $command | contains($path));

def without_replaced:
  map(
    if any(.hooks[]?; calls_replaced)
    then .hooks |= map(select(calls_replaced | not)) | select(.hooks | length > 0)
    else .
    end
  );

def only_value:
  if length > 1 then error("the settings hold more than one JSON value") else first // {} end;

([inputs] | only_value) as $settings
| ($settings.hooks // {}) as $existing
| $settings
| .hooks = (
    reduce (ours | to_entries[]) as $entry
      ($existing | map_values(without_replaced); .[$entry.key] += $entry.value)
    | with_entries(select((.value | length > 0) or ($existing[.key] | length == 0)))
  )
| if . == $settings then empty else . end
