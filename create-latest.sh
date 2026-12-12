#!/bin/sh

image=$1

docker manifest rm "svanosselaer/tmux-tamed-${image}:latest" 2>/dev/null || true

docker manifest create \
    "svanosselaer/tmux-tamed-${image}:latest" \
    --amend "svanosselaer/tmux-tamed-${image}:amd64" \
    --amend "svanosselaer/tmux-tamed-${image}:arm64" &&
    docker manifest push "svanosselaer/tmux-tamed-${image}:latest"
