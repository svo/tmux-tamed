#!/bin/sh

builder=${BUILDER:-svanosselaer/tmux-tamed-builder}
builder_tag=${BUILDER_TAG:-latest}

docker run --rm -v "$(pwd)":/working-dir "${builder}:${builder_tag}"
