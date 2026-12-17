#!/bin/sh
# Assemble the Space bundle from this repo and push it to a Hugging Face Space's git remote.
#   deploy/hf/push.sh https://huggingface.co/spaces/<user>/<space>
#   deploy/hf/push.sh --bundle <empty-dir>     assemble only, push nothing
# Git asks for credentials (an HF write token as the password); this script stores none.
set -eu
usage="usage: deploy/hf/push.sh <space-git-url> | --bundle <empty-dir>"
root=$(cd "$(dirname "$0")/../.." && pwd)
url=${1:?$usage}
if [ "$url" = "--bundle" ]; then
  out=${2:?$usage}
  mkdir -p "$out"
else
  out=$(mktemp -d)/space
  git clone --depth 1 "$url" "$out"
  git -C "$out" rm -rq --ignore-unmatch . >/dev/null
fi
# tracked files only, so .env, databases and caches can never be picked up
git -C "$root" archive HEAD schema mock-tools/app.py mock-tools/requirements.txt mock-tools/data \
  agent/requirements.txt agent/app agent/web agent/data LICENSE NOTICE results.json | tar -x -C "$out"
cp "$root/deploy/hf/Dockerfile" "$root/deploy/hf/start.sh" "$root/deploy/hf/README.md" "$out/"
[ "$url" = "--bundle" ] && { echo "bundle ready in $out"; exit 0; }
cd "$out"
git add -A
git commit -qm "Deploy TicketSense $(git -C "$root" rev-parse --short HEAD)"
git push
echo "pushed to $url"
