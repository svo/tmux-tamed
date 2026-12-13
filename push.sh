#!/bin/sh

image=$1
architecture=$2

if [ -z "$architecture" ]; then
    docker push "svanosselaer/tmux-tamed-${image}" --all-tags
else
    docker push "svanosselaer/tmux-tamed-${image}:${architecture}"
fi
