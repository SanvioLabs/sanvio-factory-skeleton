#!/bin/bash
# The egress allowlist (SPEC-005 REQ-005). Run as root at the container's start, before the loop.
# Outbound traffic goes only to GitHub, the agent's API and the hosts in loop.json's "egress_allow";
# everything else is rejected. It checks itself at the end, and exits 1 if the rules didn't take,
# so the loop never starts on an open network.
# From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
set -euo pipefail

WORKSPACE="${1:-/workspace}"
HOSTS="api.anthropic.com console.anthropic.com claude.ai"

# Hosts loop.json adds: a list of names, such as your package registries.
EXTRA=$(python3 - "$WORKSPACE/loop.json" <<'PY'
import json, re, sys
try:
    allow = json.load(open(sys.argv[1])).get("egress_allow", [])
except (OSError, ValueError, AttributeError):
    allow = []
if not isinstance(allow, list):
    sys.exit("egress_allow in loop.json must be a list of host names")
for host in allow:
    if not isinstance(host, str) or not re.fullmatch(r"[A-Za-z0-9.-]+", host):
        sys.exit("egress_allow holds {!r}, which isn't a host name".format(host))
    print(host)
PY
)

iptables -F OUTPUT
ipset destroy allowed 2>/dev/null || true
ipset create allowed hash:net

# GitHub publishes its address ranges; take the ones git, the API and the web use. GitHub limits unsigned requests
# per address, and a shared address, such as a CI runner's, can run out for an hour. Then its hosts are allowed by
# name instead, like the agent's, and the check at the end still proves GitHub answers.
GITHUB_HOSTS="github.com api.github.com codeload.github.com objects.githubusercontent.com raw.githubusercontent.com uploads.github.com"
if ! ranges=$(curl -fsS --max-time 20 --retry 2 --retry-all-errors --retry-delay 5 https://api.github.com/meta \
  | python3 -c 'import json, sys; m = json.load(sys.stdin); print("\n".join(sorted({c for k in ("web", "api", "git") for c in m.get(k, []) if ":" not in c})))'); then
  echo "init-firewall: GitHub's address list couldn't be read; allowing its hosts by name instead" >&2
  HOSTS="$HOSTS $GITHUB_HOSTS"
  ranges=""
fi
for cidr in $ranges; do ipset add allowed "$cidr" -exist; done

for host in $HOSTS $EXTRA; do
  ips=$(dig +short A "$host" | grep -E '^[0-9.]+$' || true)
  if [ -z "$ips" ]; then
    echo "init-firewall: $host doesn't resolve; leaving it out" >&2
    continue
  fi
  for ip in $ips; do ipset add allowed "$ip" -exist; done
done

iptables -A OUTPUT -o lo -j ACCEPT
iptables -A OUTPUT -p udp --dport 53 -j ACCEPT
iptables -A OUTPUT -p tcp --dport 53 -j ACCEPT
iptables -A OUTPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m set --match-set allowed dst -j ACCEPT
iptables -A OUTPUT -j REJECT --reject-with icmp-admin-prohibited
ip6tables -F OUTPUT 2>/dev/null && ip6tables -A OUTPUT -o lo -j ACCEPT 2>/dev/null \
  && ip6tables -A OUTPUT -j REJECT 2>/dev/null || true

# Prove it: GitHub answers, and a host off the list doesn't.
if ! curl -fsS --max-time 10 -o /dev/null https://api.github.com/zen; then
  echo "init-firewall: GitHub isn't reachable through the allowlist" >&2
  exit 1
fi
if curl -fsS --max-time 5 -o /dev/null https://example.com; then
  echo "init-firewall: example.com is reachable, so the allowlist isn't working" >&2
  exit 1
fi
echo "init-firewall: outbound traffic limited to GitHub, the agent's API and $(echo $EXTRA | wc -w | tr -d ' ') host(s) from egress_allow"
