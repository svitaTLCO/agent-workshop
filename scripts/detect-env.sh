#!/usr/bin/env bash
# Repo-root entry point; the probe ships inside the env-detect skill.
exec bash "$(dirname "$0")/../skills/env-detect/scripts/detect-env.sh" "$@"
