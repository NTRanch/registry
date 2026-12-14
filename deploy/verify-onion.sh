#!/usr/bin/env bash
# Over-Tor verification, run FROM PRIMO: fetch the registry index
# and sample members over Tor and byte-compare against the local
# repo's published surface (the source of record).
set -euo pipefail

REPO="${REPO:-$HOME/.GH/NTRanch/registry}"
VPS="${VPS:-ubuntu@137.131.28.242}"
KEY="${KEY:-$HOME/.ssh/oci_qompass_ed25519}"
SSH="ssh -i $KEY -o BatchMode=yes -o ConnectTimeout=20 $VPS"

ONION="${1:-$($SSH "sudo cat /var/lib/tor/ntranch-registry/hostname")}"
echo "onion: $ONION"

TD=$(mktemp -d)
trap 'pkill -f "DataDirectory $TD" 2>/dev/null; rm -rf "$TD"' EXIT
tor --ignore-missing-torrc -f /dev/null --DataDirectory "$TD" --SocksPort 19099 --Log "err" --RunAsDaemon 1
for i in $(seq 1 30); do
  curl -s --socks5-hostname 127.0.0.1:19099 -o /dev/null https://check.torproject.org/ && break || sleep 2
done

fail=0
fetch_cmp() {
  local rel="$1"
  local got="$TD/fetched"
  curl -s --socks5-hostname 127.0.0.1:19099 --max-time 60 -o "$got" "http://$ONION/$rel"
  if cmp -s "$got" "$REPO/public/$rel"; then
    echo "PASS $rel (byte-identical over Tor)"
  else
    echo "FAIL $rel"; fail=1
  fi
}
fetch_cmp registry/v0.1/index.json
fetch_cmp registry/v0.1/servers/ache/server.json
fetch_cmp registry/v0.1/servers/torogao/server.json
fetch_cmp registry/skills/v1/index.json
fetch_cmp registry/changes.atom
exit $fail
