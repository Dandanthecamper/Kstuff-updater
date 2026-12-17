#!/usr/bin/env bash
systemctl --user disable --now netmanager.service 2>/dev/null
rm -f ~/.config/systemd/user/netmanager.service ~/.local/share/applications/netmanager.desktop
rm -rf ~/netmanager-app
echo "Removed. Settings kept in ~/.config/netmanager (delete it to erase the password and profiles)."
echo "To remove the balance helper too: sudo rm -rf /etc/netmanager /etc/sudoers.d/netmanager"
