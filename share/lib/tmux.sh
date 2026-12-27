#!/bin/sh

literal() {
    case $1 in
    *';') printf '%s\\;\n' "${1%;}" ;;
    *) printf '%s\n' "$1" ;;
    esac
}

format_text() {
    literal "$(printf '%s\n' "$1" | LC_ALL=C sed 's/#/##/g')"
}

format_value() {
    literal "$(printf '%s\n' "$1" | awk '{
        text = $0
        out = ""
        while (match(text, /#+/)) {
            run = substr(text, RSTART, RLENGTH)
            if (substr(text, RSTART + RLENGTH, 1) != "[")
                gsub(/#/, "##", run)
            out = out substr(text, 1, RSTART - 1) run
            text = substr(text, RSTART + RLENGTH)
        }
        print out text
    }')"
}

shell_quoted() {
    printf "'%s'\n" "$(printf '%s\n' "$1" | sed "s/'/'\\\\''/g")"
}

setting() {
    if [ -n "$(tmux show-options -gq "$1")" ]; then
        tmux show-options -gqv "$1"
    else
        printf '%s\n' "$2"
    fi
}

switched_on() {
    [ "$(setting "$1" on)" != off ]
}

say() {
    tmux display-message -C -c "$1" -d "${3:-5000}" -l "$(format_text "$2")"
}

needs() {
    command -v "$2" >/dev/null 2>&1 && return 0
    say "$1" "$2 is not installed"
    return 1
}

bound_elsewhere() {
    binding=$(tmux list-keys -T "$1" "$(literal "$2")" 2>/dev/null) || return 1
    case $binding in
    *"tamed-$3 "* | *"$4 "*) return 1 ;;
    esac
    return 0
}

bind_tool_key() {
    table=$1
    key=$2
    note=$3
    tool=$4
    helper=$5
    shift 5
    [ -n "$key" ] || return 0
    ! bound_elsewhere "$table" "$key" "$tool" "$helper" || return 0
    tmux bind-key -N "$note" -T "$table" "$(literal "$key")" "$@" 2>&1
}

hold_keys() {
    tmux bind-key -N "Pass the first key typed before the $2 opened on to it" -T "tamed-$1-held" Any \
        switch-client -T "tamed-$1-rest" '\;' send-keys -K \; \
        bind-key -N "Drop the other keys typed before the $2 opened" -T "tamed-$1-rest" Any \
        switch-client -T "tamed-$1-rest"
}

tree_closer() {
    printf "if -F -t %s '##{==:##{pane_mode},tree-mode}' 'send-keys -t %s q'\n" "$1" "$1"
}

picker_mode() {
    printf '%s\n' '#{m/r:^(tree|client|buffer|options)-mode$,#{pane_mode}}'
}

picker_pane() {
    tmux list-clients -f "$(picker_mode)" -F "#{client_name}$(printf '\t')#{pane_id}" | name=$1 awk -F '\t' '
        ($1 "") == (ENVIRON["name"] "") { print $2; exit }
    '
}

close_pickers() {
    pickers_pane=$1
    pickers_mode=$(picker_mode)
    shift
    for _ in tree client buffer options; do
        [ "$#" -eq 0 ] || set -- "$@" \;
        set -- "$@" if -F -t "$pickers_pane" "$pickers_mode" "send-keys -t $pickers_pane q"
    done
    tmux "$@"
}

tool_command() {
    printf '#{q;d:@tamed_command}/tamed-%s\n' "$1"
}

popup_size() {
    printf '%s\n' '-w #{?#{e|<:#{client_width},115},#{?#{e|<:#{client_width},80},#{client_width},80},70%} -h #{?#{e|<:#{client_height},20},#{?#{e|<:#{client_height},12},#{client_height},12},60%}'
}

shorter_than() {
    printf '#{e|<:#{client_height},%s}\n' "$1"
}
