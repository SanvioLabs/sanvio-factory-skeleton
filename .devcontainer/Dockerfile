# The factory's container: Linux, for Docker Desktop on Windows and macOS as well as Linux.
# Everything the loop needs is in the image, so `docker build` alone makes it whole: Python, git, the
# GitHub CLI, the Azure CLI, Node and Claude Code, plus iptables and ipset for the egress allowlist. No sign-in
# is in it. A team on GitHub alone can leave the Azure CLI, about 700 MB, out: --build-arg AZURE_CLI=no
# From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
FROM python:3.12-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       git curl ca-certificates gnupg iptables ipset dnsutils sudo tini procps \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
       -o /usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
       > /etc/apt/sources.list.d/github-cli.list \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends gh nodejs \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/*

# az, for the azure-devops extension. Microsoft's signing key is taken only if its fingerprint is this one.
ARG AZURE_CLI=yes
RUN if [ "$AZURE_CLI" = yes ]; then \
      curl -fsSL https://packages.microsoft.com/keys/microsoft.asc -o /tmp/microsoft.asc \
      && test "$(gpg --show-keys --with-colons /tmp/microsoft.asc | awk -F: '/^fpr/ {print $10}')" \
         = BC528686B50D79E339D3721CEB3E94ADBE1229CF \
      && gpg --dearmor -o /usr/share/keyrings/microsoft.gpg /tmp/microsoft.asc \
      && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/repos/azure-cli/ bookworm main" \
         > /etc/apt/sources.list.d/azure-cli.list \
      && apt-get update \
      && apt-get install -y --no-install-recommends azure-cli \
      && rm -rf /tmp/microsoft.asc /var/lib/apt/lists/*; \
    fi

# A user of its own, not root. It may run the firewall script as root and nothing else.
RUN useradd --create-home --shell /bin/bash loop \
    && echo "loop ALL=(root) NOPASSWD: /usr/local/bin/init-firewall.sh" > /etc/sudoers.d/loop-firewall \
    && chmod 0440 /etc/sudoers.d/loop-firewall

COPY init-firewall.sh /usr/local/bin/init-firewall.sh
COPY start.py /usr/local/bin/start-loop
COPY git-credential-azure /usr/local/bin/git-credential-azure
RUN chmod 0755 /usr/local/bin/init-firewall.sh /usr/local/bin/start-loop /usr/local/bin/git-credential-azure

USER loop
WORKDIR /workspace
# tini is process 1: it clears away ended processes, which would otherwise count as still running, and passes on
# docker stop's signal, so the loop ends its agent first.
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/start-loop"]
