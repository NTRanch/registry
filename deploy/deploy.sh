#!/usr/bin/env bash
# Deploy the NTRanch registry published surface to its onion
# testing deploy on the qompass.ai VPS. Run FROM PRIMO (the only
# host holding the VPS key). Idempotent: re-running re-syncs the
# surface and restarts the two units.
#
# What it touches on the VPS — new files/units only:
#   /var/www/ntranch-registry/            (document root)
#   /etc/systemd/system/ntranch-registry-http.service
#   the torrc fragment (torrc.d drop-in, or a marked block in
#   /etc/tor/torrc) + /var/lib/tor/ntranch-registry/
# It never edits the co-resident site's tree, server config, or
# units.
set -euo pipefail

REPO="${REPO:-$HOME/.GH/NTRanch/registry}"
VPS="${VPS:-ubuntu@137.131.28.242}"
KEY="${KEY:-$HOME/.ssh/oci_qompass_ed25519}"
SSH="ssh -i $KEY -o BatchMode=yes -o ConnectTimeout=20 $VPS"
DOCROOT=/var/www/ntranch-registry

[ -d "$REPO/public/registry" ] || { echo "published surface missing at $REPO/public — run scripts/generate.py first"; exit 1; }

echo "== sync published surface -> $VPS:$DOCROOT"
$SSH "sudo mkdir -p $DOCROOT && sudo chown -R ubuntu:ubuntu $DOCROOT"
rsync -az --delete -e "ssh -i $KEY -o BatchMode=yes" "$REPO/public/" "$VPS:$DOCROOT/"
$SSH "sudo chown -R www-data:www-data $DOCROOT && sudo find $DOCROOT -type d -exec chmod 755 {} + && sudo find $DOCROOT -type f -exec chmod 644 {} +"

echo "== static server unit"
scp -i "$KEY" -o BatchMode=yes "$REPO/deploy/ntranch-registry-http.service" "$VPS:/tmp/ntranch-registry-http.service"
$SSH "sudo install -m 644 /tmp/ntranch-registry-http.service /etc/systemd/system/ntranch-registry-http.service && sudo systemctl daemon-reload && sudo systemctl enable --now ntranch-registry-http.service"

echo "== tor (install if missing, then the hidden service)"
$SSH "command -v tor >/dev/null || (sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq tor)"
scp -i "$KEY" -o BatchMode=yes "$REPO/deploy/torrc.ntranch-registry" "$VPS:/tmp/torrc.ntranch-registry"
$SSH 'set -e
if grep -qs "torrc.d" /etc/tor/torrc /usr/share/tor/tor-service-defaults-torrc 2>/dev/null; then
  sudo install -d /etc/tor/torrc.d
  sudo install -m 644 /tmp/torrc.ntranch-registry /etc/tor/torrc.d/ntranch-registry.conf
else
  if ! grep -qs "BEGIN ntranch-registry" /etc/tor/torrc; then
    { echo "# BEGIN ntranch-registry (deploy.sh)"; cat /tmp/torrc.ntranch-registry; echo "# END ntranch-registry"; } | sudo tee -a /etc/tor/torrc >/dev/null
  fi
fi
sudo systemctl enable tor 2>/dev/null || true
sudo systemctl restart tor@default 2>/dev/null || sudo systemctl restart tor
for i in $(seq 1 30); do [ -s /var/lib/tor/ntranch-registry/hostname ] && break; sleep 2; done
sudo cat /var/lib/tor/ntranch-registry/hostname'

echo "== local check (loopback on the VPS)"
$SSH "curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18923/registry/v0.1/index.json"
echo "deploy complete — run deploy/verify-onion.sh for the over-Tor proof"
