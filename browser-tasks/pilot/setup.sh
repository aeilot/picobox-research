#!/bin/sh
# Fetch the WebArena-Infinity apps (pinned) and the two container images. Needs git and Docker with cgroup v2.
set -eu
cd "$(dirname "$0")"
REV=1ca77813bf8d8e4011aa3fb1f740f70d78bd522d
if [ ! -d dl/inf/.git ]; then
  mkdir -p dl
  git clone --filter=blob:none --no-checkout https://github.com/web-arena-x/webarena-infinity.git dl/inf
fi
git -C dl/inf sparse-checkout set --no-cone '/LICENSE' '/apps/*' '!/apps/user-manuals' '!/apps/ablations' '!/apps/app-description'
git -C dl/inf checkout -q "$REV"
docker pull mcr.microsoft.com/playwright/mcp:v0.0.83
docker pull python:3.13-slim
docker info --format 'docker {{.ServerVersion}} cgroup v{{.CgroupVersion}} cpus={{.NCPU}} arch={{.Architecture}}'
