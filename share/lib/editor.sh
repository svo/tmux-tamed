#!/bin/sh

takes_line() {
    case ${1##*/} in
    vi | vim | nvim | view) return 0 ;;
    esac
    return 1
}

editor_ready() {
    client=$1
    editor=${VISUAL:-${EDITOR:-vi}}
    set -f
    eval "set -- $editor"
    set +f
    needs "$client" "$1"
}

physical() {
    folder=$(cd -P -- "$(dirname "$1")" 2>/dev/null && pwd -P) || {
        printf '%s\n' "$1"
        return 0
    }
    printf '%s/%s\n' "${folder%/}" "${1##*/}"
}

editor_of() {
    tmux list-panes -a -F '#{pane_id} #{@tamed_editor_file}' | held=$1 LC_ALL=C awk '
        {
            at = index($0, " ")
            if (substr($0, at + 1) == ENVIRON["held"]) {
                print substr($0, 1, at - 1)
                exit
            }
        }
    '
}

edit_in_pane() {
    client=$1
    pane=$2
    notes=$3
    editing=$4
    at=$5
    title=$6
    start=$7
    editor=${VISUAL:-${EDITOR:-vi}}
    set -f
    eval "set -- $editor"
    set +f
    if [ -n "$at" ] && takes_line "$1"; then
        set -- "$@" "$at"
    fi
    held=$(physical "$editing")
    shown=$(editor_of "$held")
    if [ -n "$shown" ]; then
        tmux switch-client -Z -c "$client" -t "$shown"
        return
    fi
    [ -n "$pane" ] || pane=$(tmux display-message -p -c "$client" '#{pane_id}')
    [ -n "$pane" ] || return 1
    vault=$(cd -P -- "$notes" 2>/dev/null && pwd -P) || vault=$notes
    tmux new-pane -A -t "$pane" -x 85% -y 85% -c "$(format_value "$start")" -- \
        "${0%/*}/tamed-notes" edit "$(literal "$vault")" "$(literal "$held")" "$@" "$(literal "$editing")" \; \
        move-pane -P centre \; \
        set-option -p remain-on-exit off \; \
        set-option -p @tamed_editor_file "$(literal "$held")" \; \
        set-option -p @tamed_editor_title "$(literal "$title")" \; \
        set-option -p pane-border-format ' #{q/h:@tamed_editor_title} ' \; \
        set-option -p pane-border-status top
}

fit_editors() {
    fit='run-shell -C "#{?#{&&:#{e|>:#{window_width},1},#{e|>:#{window_height},1}},#{P:#{?#{&&:#{pane_floating_flag},#{@tamed_editor_file}},resize-pane -t #{pane_id} -x 85% -y 85% ; move-pane -t #{pane_id} -P centre ; ,}},}"'
    tmux set-hook -g 'window-resized[44]' "$fit" \; set-hook -g 'window-unzoomed[44]' "$fit"
}
