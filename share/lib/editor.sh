#!/bin/sh

takes_line() {
    case ${1##*/} in
    vi | vim | nvim | view) return 0 ;;
    esac
    return 1
}

edit_in_popup() {
    editing=$2
    at=$3
    title=$4
    start=$5
    client=$1
    editor=${VISUAL:-${EDITOR:-vi}}
    set -f
    eval "set -- $editor"
    set +f
    needs "$client" "$1" || return 1
    if [ -n "$at" ] && takes_line "$1"; then
        set -- "$@" "$at"
    fi
    tmux display-popup -c "$client" -E -w 85% -h 85% -d "$(format_value "$start")" -T "$(format_text " $title ")" -- "$@" "$(literal "$editing")"
}
