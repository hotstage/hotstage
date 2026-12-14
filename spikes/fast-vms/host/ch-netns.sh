#!/usr/bin/env bash
# ch-netns.sh <command...>: run inside `pasta --config-net -- ch-netns.sh ...`.
# pasta gives this process its own user and network namespace, connected to
# the host's network without root. Here we add a TAP device for Cloud
# Hypervisor, route and NAT the guest's traffic out through pasta, then exec
# the VMM. Each VM gets its own namespace, so every clone can keep the
# template's MAC and IP address without clashing.
set -euo pipefail
ip tuntap add dev hstap0 mode tap
# A fixed MAC: every clone must see the gateway the template saw, or its
# ARP entry is stale and the first connections stall until ARP re-probes.
ip link set dev hstap0 address 02:00:00:00:64:01
ip addr add 192.168.100.1/24 dev hstap0
ip link set hstap0 up
echo 1 >/proc/sys/net/ipv4/ip_forward
nft -f - <<'NFT'
table ip hsnat {
  chain post {
    type nat hook postrouting priority 100;
    oifname != "hstap0" masquerade
  }
}
NFT
exec "$@"
