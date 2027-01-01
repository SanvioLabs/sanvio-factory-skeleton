#!/bin/bash
# The egress allowlist (SPEC-005 REQ-005). Run as root at the container's start, before the loop.
# Outbound traffic goes only to GitHub, the agent's API, the hosts in loop.json's "egress_allow" and, when its
# "tracker" or "code_host" is "azure-devops", Azure DevOps and Microsoft's sign-in;
# everything else is rejected. It checks itself at the end, and exits 1 if the rules didn't take,
# so the loop never starts on an open network. It works once in a container's life, before any agent has run: a later
# run changes nothing, so what an agent writes can't widen the list. Restart the container to read loop.json again.
# From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
set -euo pipefail

WORKSPACE="${1:-/workspace}"
cd /  # not the folder it was called from, which an agent may be able to write to

# Rules that can't be read count as a reason to stop, never as none.
if ! RULES=$(iptables -S OUTPUT); then
  echo "init-firewall: the firewall's rules can't be read" >&2
  exit 1
fi
if [[ "$RULES" == *"-j REJECT"* ]]; then
  echo "init-firewall: the allowlist is already on, so nothing was changed. Restart the container to read loop.json again" >&2
  exit 1
fi

HOSTS="api.anthropic.com console.anthropic.com claude.ai"

# Hosts loop.json adds: a list of names, such as your package registries. This runs as root, so Python gets -I: it takes
# no module from the folder it's in or from the environment.
EXTRA=$(python3 -I - "$WORKSPACE/loop.json" <<'PY'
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

# Azure DevOps and Entra ID answer from many addresses, which change between look-ups, so their published ranges
# go in whole. Azure DevOps: learn.microsoft.com, "Allowed IP addresses and domain URLs", outbound. Entra ID:
# "Microsoft 365 URLs and IP address ranges", ID 56. Both read 2026-12-22. management.azure.com is where az looks
# up subscriptions as it signs in.
AZURE_RANGES=""
if python3 -I - "$WORKSPACE/loop.json" <<'PY'
import json, sys
try:
    cfg = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    cfg = None
sys.exit(0 if isinstance(cfg, dict) and "azure-devops" in (cfg.get("tracker"), cfg.get("code_host")) else 1)
PY
then
  AZURE_RANGES="150.171.22.0/24 150.171.23.0/24 150.171.73.0/24 150.171.74.0/24 150.171.75.0/24 150.171.76.0/24
    20.20.32.0/19 20.190.128.0/18 20.231.128.0/19 40.126.0.0/18"
  HOSTS="$HOSTS dev.azure.com login.microsoftonline.com management.azure.com"
fi

iptables -F OUTPUT
ipset destroy allowed 2>/dev/null || true
ipset create allowed hash:net

# GitHub publishes its address ranges; take the ones git, the API and the web use. GitHub limits unsigned requests
# per address, and a shared address, such as a CI runner's, can run out for an hour. Then its hosts are allowed by
# name instead, like the agent's, and the check at the end still proves GitHub answers.
GITHUB_HOSTS="github.com api.github.com codeload.github.com objects.githubusercontent.com raw.githubusercontent.com uploads.github.com"
if ! ranges=$(curl -fsS --max-time 20 --retry 2 --retry-all-errors --retry-delay 5 https://api.github.com/meta \
  | python3 -I -c 'import json, sys; m = json.load(sys.stdin); print("\n".join(sorted({c for k in ("web", "api", "git") for c in m.get(k, []) if ":" not in c})))'); then
  echo "init-firewall: GitHub's address list couldn't be read; allowing its hosts by name instead" >&2
  HOSTS="$HOSTS $GITHUB_HOSTS"
  ranges=""
fi
for cidr in $ranges $AZURE_RANGES; do ipset add allowed "$cidr" -exist; done

# A host with several addresses can answer the next look-up with one that isn't on the list. So each name allowed by
# address is held to the addresses looked up here, in /etc/hosts, unless a range above already covers it.
PINS=""
ADDRESSES=""
for host in $HOSTS $EXTRA; do
  ips=$(dig +short A "$host" | grep -E '^[0-9.]+$' | sort -u || true)
  if [ -z "$ips" ]; then
    echo "init-firewall: $host doesn't resolve; leaving it out" >&2
    continue
  fi
  for ip in $ips; do
    ipset test allowed "$ip" 2>/dev/null || PINS+="$ip $host # init-firewall"$'\n'
    ADDRESSES="$ADDRESSES $ip"
  done
done
for ip in $ADDRESSES; do ipset add allowed "$ip" -exist; done
# Written in place, since Docker mounts the file: a rename over it fails. A second run replaces the first one's lines.
KEPT=$(grep -v '# init-firewall$' /etc/hosts || true)
printf '%s\n%s' "$KEPT" "$PINS" > /etc/hosts \
  || echo "init-firewall: /etc/hosts can't be written, so a host that changes address may be refused" >&2

iptables -A OUTPUT -o lo -j ACCEPT
iptables -A OUTPUT -p udp --dport 53 -j ACCEPT
iptables -A OUTPUT -p tcp --dport 53 -j ACCEPT
iptables -A OUTPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m set --match-set allowed dst -j ACCEPT
iptables -A OUTPUT -j REJECT --reject-with icmp-admin-prohibited
ip6tables -F OUTPUT 2>/dev/null && ip6tables -A OUTPUT -o lo -j ACCEPT 2>/dev/null \
  && ip6tables -A OUTPUT -j REJECT 2>/dev/null || true

# Prove it: GitHub answers, and a host off the list doesn't. Any answer counts, an error page too: GitHub sends a 403
# to a network that has used up its hourly limit.
if ! curl -sS --max-time 10 -o /dev/null https://api.github.com/zen; then
  echo "init-firewall: GitHub isn't reachable through the allowlist" >&2
  exit 1
fi
# Its error isn't shown: failing is the pass, and "Failed to connect" read as the container being broken.
if curl -s --max-time 5 -o /dev/null https://example.com; then
  echo "init-firewall: example.com is reachable, so the allowlist isn't working" >&2
  exit 1
fi
echo "init-firewall: checked: GitHub answers, and a host off the list is refused"
echo "init-firewall: outbound traffic limited to GitHub, the agent's API${AZURE_RANGES:+, Azure DevOps} and $(echo $EXTRA | wc -w | tr -d ' ') host(s) from egress_allow"
