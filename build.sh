#!/bin/sh

image=$1
architecture=$2
builder=${BUILDER:-svanosselaer/tmux-tamed-builder}

if [ -z "$architecture" ]; then
    docker run --rm -e PACKER_GITHUB_API_TOKEN -v "$(pwd)":/working-dir -v /var/run/docker.sock:/var/run/docker.sock --entrypoint ./bin/create-image "${builder}:latest" "${image}"
else
    docker run --rm -e PACKER_GITHUB_API_TOKEN -v "$(pwd)":/working-dir -v /var/run/docker.sock:/var/run/docker.sock --entrypoint ./bin/create-image "${builder}:${architecture}" "${image}" "${architecture}"
fi
