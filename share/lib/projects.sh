#!/bin/sh

project_roots() {
    setting @tamed_project_roots '' | tr ':' '\n' | while IFS= read -r root; do
        [ -n "$root" ] || continue
        root=$(expanded "$root")
        while :; do
            case $root in
            ?*/) root=${root%/} ;;
            *) break ;;
            esac
        done
        [ -d "$root" ] && printf '%s\n' "$root"
    done
}

project_folders() {
    project_roots | while IFS= read -r root; do
        LC_ALL=C find -H "$root" -mindepth 2 -maxdepth 3 -name .git -prune ! -path '*[[:cntrl:]]*' -print 2>/dev/null |
            sed 's|/\.git$||' | LC_ALL=C sort | while IFS= read -r folder; do
                printf '%s\t%s\n' "$folder" "${folder#"$root"/}"
            done
    done | awk -F '\t' '!seen[$1]++'
}
