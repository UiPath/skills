#!/bin/sh
# Give this task container its own copy of the run's UiPath login.
#
# The host's ~/.uipath is mounted read-only at SRC (smoke.yaml, and the seeded
# nightly copy in run-coder-eval.yml). Every container copies it to DST
# ($HOME/.uipath, the home login `uip` falls back to) before the agent starts.
# It must be the home login: a `.uipath/.auth` that `uip` finds by walking up
# from the task's cwd (such as /.uipath/.auth) is refused unless `uip login
# --file` saved it there, because a cloned repository can ship one (CA-296).
# The copy belongs to the container's root user, so whatever `uip` does to it
# — tighten $HOME/.uipath to 0700 on a credentials save — stays inside this
# container. Before this, all containers shared one read-write mount of the
# host-owned directory: one container's save set it to 0700, and every other
# container (root without DAC_OVERRIDE/DAC_READ_SEARCH) could no longer see .auth.
#
# Only the host issues tokens. The copy has no UIPATH_REFRESH_TOKEN, so `uip` in
# the container never refreshes: it cannot mint a token that the host's
# issued-tokens record (and so the artifact scrub) does not know. Instead, a
# background loop copies the host's UIPATH_ACCESS_TOKEN into the copy every
# SEED_UIPATH_AUTH_SYNC_SECONDS (default 60; 0 = no loop). The host refresher
# rotates it well before it expires, so graders and `uip` in tasks that run for
# hours keep a live token.
#
# Usage: seed-uipath-auth [SRC] [DST]               (defaults: /.uipath-host $HOME/.uipath)
#        seed-uipath-auth --sync-once [SRC] [DST]   (one sync; used by the loop)
set -eu

mode=seed
case "${1:-}" in --sync-once | --sync-loop) mode="${1#--}"; shift ;; esac
src="${1:-/.uipath-host}"
dst="${2:-${HOME:?}/.uipath}"

# Copy the host's access token into DST/.auth when it changed. Leave the copy
# alone when it has no access token or no file (`uip logout`) or another tenant
# (a task that switched tenants owns that state).
sync_locked() {
  [ -f "$src/.auth" ] && [ -f "$dst/.auth" ] || return 0
  host_token="$(grep '^UIPATH_ACCESS_TOKEN=' "$src/.auth" | head -n 1)"
  local_token="$(grep '^UIPATH_ACCESS_TOKEN=' "$dst/.auth" | head -n 1)"
  [ -n "$host_token" ] && [ -n "$local_token" ] && [ "$host_token" != "$local_token" ] || return 0
  [ "$(grep '^UIPATH_TENANT_ID=' "$src/.auth")" = "$(grep '^UIPATH_TENANT_ID=' "$dst/.auth")" ] || return 0
  tmp="$(mktemp "$dst/.auth.sync.XXXXXX")" || return 0
  awk -v t="$host_token" '/^UIPATH_ACCESS_TOKEN=/ { print t; next } { print }' "$dst/.auth" > "$tmp" &&
    mv -f "$tmp" "$dst/.auth" || rm -f "$tmp"
}

# Take the CLI's own auth-file lock (`<file>.lock`, created exclusively; `uip`
# holds it to refresh, save or log out), so a sync cannot undo a logout or a
# tenant save that runs at the same time. Every read happens under the lock.
# When `uip` holds it, skip this cycle; the next one retries. Same rules as the
# CLI (packages/filesystem/src/node.ts): a lock whose mtime is older than 15s
# lost its holder (a live holder touches it every 5s) and is reclaimed, and a
# lock is removed only by the owner whose id it holds.
take_lock() { (set -C; echo "$owner" > "$lock") 2>/dev/null; }
sync_once() {
  lock="$dst/.auth.lock"
  owner="seed-uipath-auth $$ $(date +%s)"
  if ! take_lock; then
    changed="$(date -r "$lock" +%s 2>/dev/null)" || return 0
    [ $(( $(date +%s) - changed )) -gt 15 ] && rm -f "$lock" && take_lock || return 0
  fi
  sync_locked || true
  if [ "$(cat "$lock" 2>/dev/null)" = "$owner" ]; then rm -f "$lock"; fi
}

if [ "$mode" = sync-once ]; then
  sync_once
  exit 0
fi
if [ "$mode" = sync-loop ]; then
  # Ends when DST goes away (the container's sandbox was removed).
  while sleep "${SEED_UIPATH_AUTH_SYNC_SECONDS:-60}" && [ -d "$dst" ]; do
    sync_once || true
  done
  exit 0
fi

if [ ! -f "$src/.auth" ]; then
  echo "seed-uipath-auth: no login at $src/.auth (is ~/.uipath mounted there?)" >&2
  exit 1
fi
# DST can exist without a login: the image build leaves uip's cache in /root/.uipath.
if [ -L "$dst" ] || [ -e "$dst/.auth" ] || [ -L "$dst/.auth" ]; then
  echo "seed-uipath-auth: $dst is a link or already holds a login; refusing to overwrite it" >&2
  exit 1
fi

# Owner-only, like the CLI's own credentials file and directory.
umask 077
mkdir -p "$dst"
chmod 700 "$dst"
cp -R "$src/." "$dst/"
grep -v '^UIPATH_REFRESH_TOKEN=' "$src/.auth" > "$dst/.auth" || true

if [ "${SEED_UIPATH_AUTH_SYNC_SECONDS:-60}" != 0 ]; then
  # No inherited stdout/stderr: pre_run must not wait on the loop.
  nohup sh "$0" --sync-loop "$src" "$dst" </dev/null >/dev/null 2>&1 &
fi
