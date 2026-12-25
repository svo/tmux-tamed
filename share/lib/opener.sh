#!/bin/sh

open_elsewhere() {
    if command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$1"
    else
        open "$1"
    fi
}
