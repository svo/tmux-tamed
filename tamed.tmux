#!/bin/sh

root=$(cd "$(dirname "$0")" && pwd)

tamed='#{q:@tamed_command}'
tree='#{E:@agent_session_tree_format}'
menu_held='tamed-sessions-held'
menu_rest='tamed-sessions-rest'
compact_below=100
names_room=60
waiting_names='#{s/· $//:#{S:#{?#{E:@agent_session_waiting},#{q/h:session_name} · ,}}}'
room_for_names="#{?#{e|<:#{client_width},$((compact_below + names_room))},#{e|-:#{client_width},$compact_below},$names_room}"
status_part="#{?#{e|>:#{w:$waiting_names},$room_for_names},#{E:@agent_status_right_compact},#{E:@agent_status_right}}"
window_suffix='#{E:@agent_window_suffix}'
short_name='#W'
long_name='#{window_name}'
default_quiet=15
status_width=120
client_wait=60
tools='palette search switch bookmarks notes follow workspaces macos'

server_version() {
    version=$(tmux display-message -p '#{version}')
    [ -n "$version" ] || version=$(tmux -V)
    printf '%s\n' "${version#tmux }"
}

older_than_minimum() {
    case ${1#next-} in
    [0-2].* | 3.[0-7] | 3.[0-7][!0-9]*) return 0 ;;
    esac
    return 1
}

client_attached() {
    case $(tmux list-sessions -F '#{session_attached}') in
    *[1-9]*) return 0 ;;
    esac
    return 1
}

show_once_a_client_attaches() {
    waited=0
    until client_attached || [ "$waited" -ge "$client_wait" ]; do
        sleep 1
        waited=$((waited + 1))
    done
    tmux display-message "$1"
}

setting() {
    if [ -n "$(tmux show-options -gq "$1")" ]; then
        tmux show-options -gqv "$1"
    else
        printf '%s\n' "$2"
    fi
}

literal() {
    case $1 in
    *';') printf '%s\\;\n' "${1%;}" ;;
    *) printf '%s\n' "$1" ;;
    esac
}

exact_glob() {
    printf '%s\n' "$1" | sed 's/[][*?\\]/\\&/g'
}

enabled() {
    [ "$(setting "$1" on)" != off ]
}

quiet_period() {
    case $1 in
    '' | 0* | *[!0-9]*) printf '%s\n' "$default_quiet" ;;
    *) printf '%s\n' "$1" ;;
    esac
}

with_status_part() {
    case $1 in
    *@agent_status_right* | *@agent_session_waiting*) printf '%s\n' "$1" ;;
    *) printf '%s\n' "$status_part$1" ;;
    esac
}

with_window_suffix() {
    case $1 in
    *@agent_window_suffix*)
        printf '%s\n' "$1"
        ;;
    *"$short_name"* | *"$long_name"*)
        before_short=${1%%"$short_name"*}
        before_long=${1%%"$long_name"*}
        if [ "${#before_long}" -lt "${#before_short}" ]; then
            printf '%s\n' "$before_long$long_name$window_suffix${1#*"$long_name"}"
        else
            printf '%s\n' "$before_short$short_name$window_suffix${1#*"$short_name"}"
        fi
        ;;
    *)
        printf '%s\n' "$1$window_suffix"
        ;;
    esac
}

bind_chosen_key() {
    key=$1
    note=$2
    shift 2
    [ -z "$key" ] || tmux bind-key -N "$note" "$key" "$@" 2>&1
}

version=$(server_version)
if older_than_minimum "$version"; then
    exec </dev/null >/dev/null 2>&1
    show_once_a_client_attaches "tamed needs tmux 3.8 or later, found tmux $version" &
    exit 0
fi

quiet=$(quiet_period "$(setting @tamed_quiet "$default_quiet")")
next_key=$(literal "$(setting @tamed_next_key a)")
menu_key=$(literal "$(setting @tamed_menu_key S)")

set -- set-option -g @tamed_command "$root/scripts/tamed" \; \
    set-option -g @tamed_quiet "$quiet" \; \
    source-file "$(exact_glob "$root/share/tamed.conf")"

if enabled @tamed_window_names; then
    for format in window-status-format window-status-current-format; do
        set -- "$@" \; set-option -g "$format" "$(literal "$(with_window_suffix "$(tmux show-options -gv "$format")")")"
    done
fi

if enabled @tamed_status; then
    set -- "$@" \; set-option -g status-right "$(literal "$(with_status_part "$(tmux show-options -gv status-right)")")"
    [ "$(tmux show-options -gv status-right-length)" -ge "$status_width" ] ||
        set -- "$@" \; set-option -g status-right-length "$status_width"
fi

if enabled @tamed_trees; then
    set -- "$@" \; bind-key -N 'Choose a session from a tree showing agent states' s choose-tree -Zs -F "$tree" \
        \; bind-key -N 'Choose a window from a tree showing agent states' w choose-tree -Zw -F "$tree"
fi

if [ -n "$menu_key" ]; then
    set -- "$@" \; bind-key -N 'Pass the first key typed before the sessions menu opened on to it' -T "$menu_held" Any \
        switch-client -T "$menu_rest" '\;' send-keys -K \
        \; bind-key -N 'Drop the other keys typed before the sessions menu opened' -T "$menu_rest" Any \
        switch-client -T "$menu_rest"
fi

exit_status=0
tmux "$@" \; run-shell -b "$tamed watch >/dev/null 2>&1 || :" || exit_status=1

bind_chosen_key "$menu_key" 'Choose a session from a menu with waiting agents first' \
    choose-tree -Zs -F "$tree" '\;' switch-client -T "$menu_held" '\;' \
    run-shell "TMUX_PANE=#{pane_id} $tamed sessions #{q:client_name}" '\;' run-shell -bC 'switch-client -T root' || exit_status=1

bind_chosen_key "$next_key" 'Go to the next waiting agent' \
    run-shell "TMUX_PANE=#{pane_id} $tamed next #{q:client_name}" || exit_status=1

for tool in $tools; do
    "$root/scripts/tamed-$tool" load || exit_status=1
done

exit "$exit_status"
