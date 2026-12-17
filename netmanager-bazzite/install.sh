#!/usr/bin/env bash
# Network Manager for Bazzite - one-shot installer (run on the Bazzite machine, no root needed)
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/netmanager-app"
echo "== Network Manager installer =="
command -v python3 >/dev/null || { echo "python3 missing"; exit 1; }
command -v nmcli  >/dev/null || { echo "nmcli missing (NetworkManager not found)"; exit 1; }
mkdir -p "$DEST" "$HOME/.config/systemd/user" "$HOME/.local/share/applications"
cp "$DIR/server.py" "$DIR/index.html" "$DIR/scene3d.js" "$DIR/VERSION" "$DIR/update.sh" "$DEST/"
chmod 755 "$DEST/update.sh"
mkdir -p "$HOME/.local/bin"
ln -sf "$DEST/update.sh" "$HOME/.local/bin/netmanager-update"
if ! command -v update >/dev/null 2>&1 || [ "$(readlink "$HOME/.local/bin/update" 2>/dev/null)" = "$DEST/update.sh" ]; then ln -sf "$DEST/update.sh" "$HOME/.local/bin/update"; fi
if [ ! -f "$HOME/.config/netmanager/config.json" ] || ! grep -q pw_hash "$HOME/.config/netmanager/config.json"; then
  python3 "$DEST/server.py" --set-password
else
  read -r -p "Password already set. Change it? [y/N] " a
  [ "$a" = "y" ] && python3 "$DEST/server.py" --set-password || true
fi
cat > "$HOME/.config/systemd/user/netmanager.service" <<UNIT
[Unit]
Description=Network Manager web panel
After=network.target
[Service]
ExecStart=/usr/bin/python3 $DEST/server.py
Restart=always
RestartSec=2
[Install]
WantedBy=default.target
UNIT
cat > "$HOME/.local/share/applications/netmanager.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Network Manager
Comment=Manage network adapters
Exec=xdg-open http://localhost:8787
Icon=network-wired
Categories=Network;Settings;
DESK

echo "== Balance helper (needs your sudo password once; Fast download works without it) =="
if [ -f "$DIR/balance.py" ] && sudo -v 2>/dev/null; then
  sudo install -d -m 755 -o root -g root /etc/netmanager
  sudo install -m 755 -o root -g root "$DIR/balance.py" /etc/netmanager/balance.py
  echo "$USER ALL=(root) NOPASSWD: /etc/netmanager/balance.py" | sudo tee /etc/sudoers.d/netmanager >/dev/null
  sudo chmod 440 /etc/sudoers.d/netmanager
  if sudo visudo -cf /etc/sudoers.d/netmanager >/dev/null; then echo "Helper installed."; else sudo rm -f /etc/sudoers.d/netmanager; echo "sudoers check failed: helper skipped."; fi
else
  echo "Skipped (no sudo). Balance switch will stay off."
fi
systemctl --user daemon-reload
systemctl --user enable netmanager.service
systemctl --user restart netmanager.service
loginctl enable-linger "$USER" 2>/dev/null || true
sleep 1
systemctl --user is-active netmanager.service && echo "OK: running"
echo "Open: http://localhost:8787  (also in your app menu: Network Manager)"
xdg-open http://localhost:8787 >/dev/null 2>&1 || true
