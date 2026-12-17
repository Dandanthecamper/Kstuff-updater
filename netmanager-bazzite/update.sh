#!/usr/bin/env bash
# Network Manager updater: pulls the latest version from your public GitHub repo.
# Usage: update [--force] [--rollback] [--repo=owner/name]
APP="$HOME/netmanager-app"
CONF="$HOME/.config/netmanager/update.conf"
BAK="$HOME/netmanager-app.bak"
DEFAULT_REPO="Dandanthecamper/Kstuff-updater"
DEFAULT_DIR="netmanager-bazzite"
BRANCH="main"
FILES="server.py index.html scene3d.js VERSION"

say() { printf '%s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; return 1; }

restart_service() {
  [ -n "${NM_NO_RESTART:-}" ] && return 0
  systemctl --user restart netmanager.service
  sleep 3
  systemctl --user is-active --quiet netmanager.service
}

do_rollback() {
  [ -d "$BAK" ] || { die "No backup to restore."; return 1; }
  cp -a "$BAK"/. "$APP"/ && restart_service && say "Rolled back to v$(cat "$APP/VERSION" 2>/dev/null)." || die "Rollback failed."
}

main() {
  FORCE=0; ROLL=0; REPO=""; SUBDIR=""; GOTDIR=0
  for a in "$@"; do
    case "$a" in
      --force) FORCE=1;;
      --rollback) ROLL=1;;
      --repo=*) REPO="${a#--repo=}";;
      --dir=*) SUBDIR="${a#--dir=}"; GOTDIR=1;;
      -h|--help) say "update [--force] [--rollback] [--repo=owner/name] [--dir=subfolder]"; return 0;;
    esac
  done
  [ "$ROLL" = 1 ] && { do_rollback; return $?; }
  for c in curl tar python3; do command -v "$c" >/dev/null || { die "$c is missing"; return 1; }; done
  [ -d "$APP" ] || { die "Network Manager is not installed. Run install.sh first."; return 1; }

  if [ -z "$REPO" ] && [ -f "$CONF" ]; then REPO="$(sed -n 's/^REPO=//p' "$CONF" | head -1)"; fi
  if [ "$GOTDIR" = 0 ] && [ -f "$CONF" ]; then SUBDIR="$(sed -n 's/^SUBDIR=//p' "$CONF" | head -1)"; fi
  if [ -z "$REPO" ]; then
    if [ -t 0 ]; then
      read -r -p "GitHub repo (owner/name) [$DEFAULT_REPO]: " REPO
      REPO="${REPO:-$DEFAULT_REPO}"
    else
      die "No repo set. Run: update --repo=owner/name"; return 1
    fi
  fi
  [ "$REPO" = "$DEFAULT_REPO" ] && [ -z "$SUBDIR" ] && [ "$GOTDIR" = 0 ] && SUBDIR="$DEFAULT_DIR"
  case "$SUBDIR" in
    *[!A-Za-z0-9_-]*) die "Invalid subfolder name"; return 1;;
  esac
  case "$REPO" in
    *[!A-Za-z0-9_./-]*|"" ) die "Invalid repo name"; return 1;;
  esac
  case "$REPO" in */*) ;; *) die "Repo must look like owner/name"; return 1;; esac
  mkdir -p "$(dirname "$CONF")"; printf 'REPO=%s\nSUBDIR=%s\n' "$REPO" "$SUBDIR" > "$CONF"

  URL="${NM_UPDATE_URL:-https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz}"
  PROTO="=https"; [ -n "${NM_UPDATE_URL:-}" ] && PROTO="=https,file"
  T="$(mktemp -d)"; trap 'rm -rf "$T"' RETURN
  say "Checking $REPO ..."
  curl -fsSL --proto "$PROTO" --max-time 90 -o "$T/a.tgz" "$URL" || { die "Download failed (wrong repo name, repo not public, or no internet)."; return 1; }
  mkdir "$T/x" && tar xzf "$T/a.tgz" -C "$T/x" --no-same-owner || { die "Archive is damaged."; return 1; }
  SRC="$(find "$T/x" -mindepth 1 -maxdepth 1 -type d | head -1)"
  [ -n "$SUBDIR" ] && SRC="$SRC/$SUBDIR"
  [ -d "$SRC" ] || { die "Folder $SUBDIR not found in the repo."; return 1; }
  for f in server.py index.html VERSION; do [ -f "$SRC/$f" ] || { die "Repo is missing $f"; return 1; }; done
  NEW="$(tr -d '[:space:]' < "$SRC/VERSION")"; OLD="$(tr -d '[:space:]' < "$APP/VERSION" 2>/dev/null)"; OLD="${OLD:-0}"
  case "$NEW" in *[!0-9.]*|"") die "Bad VERSION in repo"; return 1;; esac
  if [ "$NEW" = "$OLD" ] && [ "$FORCE" = 0 ]; then say "Already up to date (v$OLD)."; return 0; fi
  python3 -I -c "import ast,sys;ast.parse(open(sys.argv[1]).read())" "$SRC/server.py" 2>/dev/null || { die "New server.py is broken. Update cancelled."; return 1; }

  rm -rf "$BAK"; cp -a "$APP" "$BAK"
  for f in $FILES; do [ -f "$SRC/$f" ] && install -m 644 "$SRC/$f" "$APP/$f"; done
  if [ -f "$SRC/update.sh" ] && ! cmp -s "$SRC/update.sh" "$APP/update.sh"; then NEWUPD="$SRC/update.sh"; cp "$NEWUPD" "$APP/update.sh.new"; fi

  if ! restart_service; then
    say "The service did not start with the new version. Restoring the previous one..."
    do_rollback; return 1
  fi
  say "Updated: v$OLD -> v$NEW"
  [ -f "$SRC/CHANGELOG.md" ] && { say ""; say "What's new:"; head -n 14 "$SRC/CHANGELOG.md"; }

  if [ -f "$SRC/balance.py" ] && [ -f /etc/netmanager/balance.py ] && ! cmp -s "$SRC/balance.py" /etc/netmanager/balance.py; then
    say ""; say "The root helper (balance.py) changed. Changes:"
    diff -u /etc/netmanager/balance.py "$SRC/balance.py" | head -n 60
    if [ -t 0 ]; then
      read -r -p "Install the new root helper? Only say y if you read the changes above. [y/N] " ans
      if [ "$ans" = "y" ]; then sudo install -m 755 -o root -g root "$SRC/balance.py" /etc/netmanager/balance.py && say "Helper updated."; else say "Helper left unchanged."; fi
    else say "Helper left unchanged (run update in a terminal to review it)."; fi
  fi
  [ -f "$APP/update.sh.new" ] && { mv -f "$APP/update.sh.new" "$APP/update.sh"; chmod 755 "$APP/update.sh"; }
  return 0
}

main "$@"; exit $?
