#!/usr/bin/env bash
# Start mitmdump for the protocol capture: one regular-proxy listener per
# runner slot on 127.0.0.1 (QEMU's user-mode network shows the host's
# loopback to the guest as 10.0.2.2), the spike's own CA, and
# capture_addon.py writing raw flows to $HS_PROTO/raw.
#
# Usage: tools/proxy.sh [slots]   (default 6; ports 18081 and up)
# Runs in the foreground under a hard time limit (HS_PROXY_MINUTES,
# default 150). Stop it with SIGTERM; mitmdump then flushes and exits.
#
# The CA lives in $HS_PROTO/ca (mode 0700) and is created on first start.
# It is installed in the guest's system store only, never the host's.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
proto=${HS_PROTO:-$HOME/hotstage-spike/protocol}
mitmdump=${HS_MITMDUMP:-$proto/toolchain/mitm/.venv/bin/mitmdump}
slots=${1:-6}
minutes=${HS_PROXY_MINUTES:-150}

install -d -m 0700 "$proto/ca" "$proto/raw"
modes=()
for ((i = 1; i <= slots; i++)); do
  modes+=(--mode "regular@127.0.0.1:$((18080 + i))")
done

export HS_RAW=$proto/raw
exec timeout --kill-after=30s "${minutes}m" "$mitmdump" \
  --quiet \
  --set confdir="$proto/ca" \
  --set websocket=true \
  --set ssl_insecure=false \
  "${modes[@]}" \
  -s "$here/capture_addon.py"
