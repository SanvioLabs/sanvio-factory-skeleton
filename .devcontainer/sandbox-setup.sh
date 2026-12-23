#!/bin/bash
# Makes a Docker Sandbox ready for the loop on Azure DevOps (SPEC-005 REQ-017). From the machine, once per sandbox:
#
#     sbx exec -u root <sandbox> bash .devcontainer/sandbox-setup.sh
#
# Docker's Claude sandbox already has Python, git, gh and Claude Code. This adds the Azure CLI, git's credential
# helper for Azure Repos, and a name for the loop's commits when neither you nor the clone set one. It's safe to run
# again. No sign-in is in it. README.md (In a Docker Sandbox) has the rest of the steps.
# From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" = 0 ] || { echo "sandbox-setup: run it as root: sbx exec -u root <sandbox> bash .devcontainer/sandbox-setup.sh" >&2; exit 1; }

if ! command -v az >/dev/null; then
  key="$(mktemp)"
  trap 'rm -f "$key"' EXIT
  curl -fsSL https://packages.microsoft.com/keys/microsoft.asc -o "$key" || {
    echo "sandbox-setup: couldn't fetch Microsoft's signing key. If your network inspects traffic, the sandbox needs its root certificate first (README.md, In a Docker Sandbox)." >&2; exit 1; }
  # Microsoft's signing key is taken only if its fingerprint is this one.
  test "$(gpg --show-keys --with-colons "$key" 2>/dev/null | awk -F: '/^fpr/ {print $10}')" \
    = BC528686B50D79E339D3721CEB3E94ADBE1229CF || { echo "sandbox-setup: that isn't Microsoft's signing key" >&2; exit 1; }
  gpg --dearmor --yes -o /usr/share/keyrings/microsoft.gpg "$key"
  # The bookworm package carries its own Python, so it runs on the sandbox's newer Debian too.
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/repos/azure-cli/ bookworm main" \
    > /etc/apt/sources.list.d/azure-cli.list
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends azure-cli >/dev/null
fi

install -m 0755 "$HERE/git-credential-azure" /usr/local/bin/git-credential-azure
git config --system credential.https://dev.azure.com.helper /usr/local/bin/git-credential-azure
git config --system 'credential.https://*.visualstudio.com.helper' /usr/local/bin/git-credential-azure
git config --system user.name "factory loop"
git config --system user.email "loop@localhost"
echo "sandbox-setup: ready. Next, sign in: sbx exec -it <sandbox> az login"
