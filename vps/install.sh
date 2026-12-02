#!/usr/bin/env bash
# Installe sur un VPS Ubuntu/Debian : mise a jour auto du source kstuff-ng (toutes les 15 min) + HTTPS.
# Usage : curl -fsSL <raw>/vps/install.sh | sudo bash -s -- ton.domaine.com [email]
set -euo pipefail

DOMAIN="${1:-}"
EMAIL="${2:-}"
RAW="https://raw.githubusercontent.com/Dandanthecamper/Kstuff-updater/main"
APP=/opt/kstuff-source
WEB=/var/www/kstuff-source
LOG=/var/log/kstuff-source.log

[ -n "$DOMAIN" ] || { echo "Usage: sudo bash install.sh ton.domaine.com [email]"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo."; exit 1; }

echo "== 1/5 Paquets"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y >/dev/null
apt-get install -y python3 curl cron >/dev/null

echo "== 2/5 Script de mise a jour"
id kstuff >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin kstuff
mkdir -p "$APP" "$WEB"
curl -fsSL "$RAW/scripts/update.py" -o "$APP/update.py"
chmod 644 "$APP/update.py"
touch "$LOG"; chown kstuff:kstuff "$LOG" "$WEB"

cat > "$APP/run.sh" <<RUN
#!/bin/sh
cd /tmp
OUT=$WEB/kstuff-ng.json CHANGELOG=$WEB/CHANGELOG.md README=/nonexistent \\
  python3 -I $APP/update.py >> $LOG 2>&1
RUN
chmod 755 "$APP/run.sh"

echo "*/15 * * * * kstuff $APP/run.sh" > /etc/cron.d/kstuff-source
chmod 644 /etc/cron.d/kstuff-source

echo "== 3/5 Premiere mise a jour"
sudo -u kstuff "$APP/run.sh" || true
if [ ! -s "$WEB/kstuff-ng.json" ]; then
  echo "ERREUR : le JSON n'a pas ete cree. Voir : tail -n 20 $LOG"; exit 1
fi
chmod 644 "$WEB"/*

echo "== 4/5 Serveur web ($DOMAIN)"
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
fi

if command -v nginx >/dev/null 2>&1; then
  echo "nginx detecte : ajout d'un site dedie, rien d'autre n'est modifie."
  cat > /etc/nginx/conf.d/kstuff-source.conf <<NGINX
server {
    listen 80;
    server_name $DOMAIN;
    root $WEB;
    location / {
        add_header Access-Control-Allow-Origin * always;
        add_header Cache-Control "no-cache" always;
        try_files \$uri =404;
    }
}
NGINX
  nginx -t
  systemctl reload nginx
  apt-get install -y certbot python3-certbot-nginx >/dev/null
  if [ -n "$EMAIL" ]; then M="-m $EMAIL"; else M="--register-unsafely-without-email"; fi
  certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos $M --redirect \
    || echo "ATTENTION : certbot a echoue. Verifie que $DOMAIN pointe bien vers ce VPS (enregistrement DNS A), puis relance cette commande."
elif ss -ltn '( sport = :80 or sport = :443 )' | grep -q LISTEN; then
  echo "Les ports 80/443 sont deja utilises par un autre serveur que nginx."
  echo "Fichiers prets dans $WEB : sers-les avec ton serveur (ajoute l'en-tete Access-Control-Allow-Origin: *)."
  exit 0
else
  echo "Installation de Caddy (HTTPS automatique)."
  apt-get install -y debian-keyring debian-archive-keyring apt-transport-https gpg >/dev/null
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y >/dev/null
  apt-get install -y caddy >/dev/null
  cat > /etc/caddy/Caddyfile <<CADDY
$DOMAIN {
    root * $WEB
    header Access-Control-Allow-Origin *
    header Cache-Control no-cache
    file_server
}
CADDY
  systemctl enable --now caddy
  systemctl reload caddy
fi

echo "== 5/5 Verification"
sleep 5
if curl -fsS "https://$DOMAIN/kstuff-ng.json" | grep -q '"version"'; then
  echo "OK ! Colle ce lien dans Payload Manager :"
else
  echo "Le lien ne repond pas encore (DNS ou certificat en cours ?). Reessaie dans 1-2 minutes :"
fi
echo "https://$DOMAIN/kstuff-ng.json"
