#!/bin/sh

root=$(cd "$(dirname "$0")" && pwd)

tamed='#{q:@tamed_command}'
tree='#{E:@agent_session_tree_format}'
window_status='#I:#W#{E:@agent_window_suffix}#{?window_flags,#{window_flags}, }'
status_right='#{?#{S:#{E:@agent_session_waiting}},#[fg=themeblack#,bg=darkorange] waiting: #{S:#{?#{E:@agent_session_waiting},#{q/h:session_name} ,}}#[default] ,}#{?#{E:@agent_working_count},#{E:@agent_working_count} working ,}#{?window_bigger,[#{window_offset_x}#,#{window_offset_y}] ,}#{?pane_title,"#{=21:pane_title}" ,}%H:%M %d-%b-%y'

tmux set-option -g @tamed_command "$root/scripts/tamed" \; \
    source-file "$root/share/tamed.conf" \; \
    set-option -g window-status-format "$window_status" \; \
    set-option -g window-status-current-format "$window_status" \; \
    set-option -g status-right-length 120 \; \
    set-option -g status-right "$status_right" \; \
    bind-key -N 'Choose a session from a tree showing agent states' s choose-tree -Zs -F "$tree" \; \
    bind-key -N 'Choose a window from a tree showing agent states' w choose-tree -Zw -F "$tree" \; \
    bind-key -N 'Choose a session from a menu with waiting agents first' S choose-tree -Zs -F "$tree" '\;' \
    run-shell -b "TMUX_PANE=#{pane_id} $tamed sessions #{q:client_name}" \; \
    bind-key -N 'Go to the next waiting agent' a run-shell -b "TMUX_PANE=#{pane_id} $tamed next #{q:client_name}" \; \
    run-shell -b "$tamed watch"
