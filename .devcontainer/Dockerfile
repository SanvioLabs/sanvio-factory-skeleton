# The factory's container: Linux, for Docker Desktop on Windows and macOS as well as Linux.
# Everything the loop needs is in the image, so `docker build` alone makes it whole: Python, git, the
# GitHub CLI, Node and Claude Code, plus iptables and ipset for the egress allowlist. No sign-in is in it.
# From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
FROM python:3.12-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       git curl ca-certificates gnupg iptables ipset dnsutils sudo \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
       -o /usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
       > /etc/apt/sources.list.d/github-cli.list \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends gh nodejs \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/*

# A user of its own, not root. It may run the firewall script as root and nothing else.
RUN useradd --create-home --shell /bin/bash loop \
    && echo "loop ALL=(root) NOPASSWD: /usr/local/bin/init-firewall.sh" > /etc/sudoers.d/loop-firewall \
    && chmod 0440 /etc/sudoers.d/loop-firewall

COPY init-firewall.sh /usr/local/bin/init-firewall.sh
COPY start.py /usr/local/bin/start-loop
RUN chmod 0755 /usr/local/bin/init-firewall.sh /usr/local/bin/start-loop

USER loop
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/start-loop"]
