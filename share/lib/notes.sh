#!/bin/sh

notes_folder() {
    folder=$(expanded "$(setting @tamed_notes_dir "$HOME/Notes")")
    case $folder in
    '') folder=$HOME/Notes ;;
    /*) ;;
    *) folder=$HOME/$folder ;;
    esac
    case $folder in
    ?*/) folder=${folder%/} ;;
    esac
    printf '%s\n' "$folder"
}

note_name() {
    name=$(printf '%s\n' "$2" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e 's|//*|/|g' -e 's|^/||' -e 's|/$||')
    case $name in
    *.[Mm][Dd]) name=${name%???} ;;
    esac
    case /$name/ in
    // | *//* | */.* | */[[:space:]]* | *[[:space:]]/*)
        say "$1" "Not a note name: $2"
        return 1
        ;;
    *[]\[\\:*?\"\<\>\|#^]*)
        say "$1" "Note names cannot contain any of [ ] \\ : * ? \" < > | # ^"
        return 1
        ;;
    esac
    printf '%s\n' "$name"
}

keeps_history() {
    switched_on @tamed_notes_history
}

prepare_notes() {
    [ ! -d "$1" ] || return 0
    mkdir -p "$(dirname "$1")" && mkdir -m 700 "$1" || return 1
    keeps_history && command -v git >/dev/null 2>&1 || return 0
    git -C "$1" -c init.defaultBranch=main init -q && git -C "$1" config tamed-notes.commit true
    return 0
}

marked_for_commits() {
    [ "$(git -C "$1" config --bool tamed-notes.commit)" = true ] ||
        [ "$(git -C "$1" config --bool tmux-notes.commit)" = true ]
}

record() {
    keeps_history && [ -e "$1/.git" ] && marked_for_commits "$1" &&
        git -C "$1" symbolic-ref -q HEAD >/dev/null &&
        [ -z "$(git -C "$1" ls-files -u)" ] &&
        state=$(git -C "$1" rev-parse --absolute-git-dir) || return 0
    for busy in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-apply rebase-merge; do
        [ ! -e "$state/$busy" ] || return 0
    done
    history=$1
    message=$2
    set -- -c commit.gpgsign=false
    [ -n "$(git -C "$history" config user.email)" ] || set -- "$@" -c user.name=tamed-notes -c user.email=tamed-notes@localhost
    git -C "$history" add -A -- . ':(exclude).*' ':(exclude)*/.*' &&
        ! git -C "$history" diff --cached --quiet &&
        git -C "$history" "$@" commit -q -m "$message"
    return 0
}

recorded() {
    real=$(cd -P -- "$1" && pwd -P) &&
        place=$(cd -P -- "$(dirname "$2")" && pwd -P) || return 0
    case $place/ in
    "$real"/*) ;;
    *) return 0 ;;
    esac
    name=${place#"$real"}/${2##*/}
    name=${name#/}
    if git -C "$1" ls-files --error-unmatch -- "$name" >/dev/null 2>&1; then
        record "$1" "Edit $name"
    else
        record "$1" "Add $name"
    fi
}
