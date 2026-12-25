#!/bin/sh

open_elsewhere() {
    if command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$2"
    elif command -v open >/dev/null 2>&1; then
        open "$2"
    else
        say "$1" 'xdg-open is not installed'
    fi
}
