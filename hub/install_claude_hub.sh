#!/bin/bash
# Claude Code on the room hub, so "think hard" / "ask Claude" works with the PC off.
# JetPack 4 (Ubuntu 18.04, glibc 2.27) is too old for Claude Code, so it runs in a small
# Ubuntu 22.04 Docker container. It uses your Claude subscription, not a paid API key.
#
# 1. On the PC, in PowerShell:  claude setup-token   (copy the sk-ant-oat... token it prints)
# 2. On the hub:                bash ~/Jarvis/hub/install_claude_hub.sh
#    and paste the token when asked (or: CLAUDE_TOKEN=sk-ant-oat... bash install_claude_hub.sh).
# Self-upgrades from the hub also need HUB_GITHUB_TOKEN in ~/.jarvis-hub/keys.env (see hub/hub_upgrade.py).
# Undo: rm ~/.jarvis-hub/claude ~/.jarvis-hub/claude-work ~/.jarvis-hub/claude_token.env; docker rmi hikari-claude
set -e
HUB="$HOME/.jarvis-hub"
mkdir -p "$HUB"

TOKEN="${CLAUDE_TOKEN:-}"
if [ -z "$TOKEN" ]; then
    read -r -s -p "Paste the token from 'claude setup-token' on the PC: " TOKEN
    echo
fi
case "$TOKEN" in sk-ant-*) ;; *) echo "That doesn't look like a Claude token (sk-ant-...)."; exit 1 ;; esac
umask 077
printf 'CLAUDE_CODE_OAUTH_TOKEN=%s\n' "$TOKEN" > "$HUB/claude_token.env"

# The hub service runs as you; let it use Docker without sudo.
if ! id -nG "$USER" | grep -qw docker; then
    sudo usermod -aG docker "$USER"
    echo "Added $USER to the docker group (takes effect after the hub restarts)."
fi

BUILD=$(mktemp -d)
cat > "$BUILD/Dockerfile" <<'EOF'
FROM ubuntu:22.04
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates bash git python3 \
    && rm -rf /var/lib/apt/lists/* && useradd -m c
USER c
WORKDIR /home/c
RUN curl -fsSL https://claude.ai/install.sh | bash
USER root
RUN chmod -R a+rX /home/c
USER c
ENV PATH=/home/c/.local/bin:$PATH DISABLE_AUTOUPDATER=1
ENTRYPOINT ["claude"]
EOF
sudo docker build -t hikari-claude "$BUILD"
rm -rf "$BUILD"

umask 022
cat > "$HUB/claude" <<EOF
#!/bin/sh
# Runs Claude Code in its container (made by install_claude_hub.sh). Used by hub/hub_claude.py.
D=docker; docker info >/dev/null 2>&1 || D="sudo -n docker"
exec \$D run --rm -i --memory 900m --env-file "$HUB/claude_token.env" hikari-claude "\$@"
EOF
chmod +x "$HUB/claude"

# Self-upgrades (hub/hub_upgrade.py): Claude Code edits a work copy of ~/Jarvis, as you (not root),
# with only that folder mounted. Usage: claude-work <folder> -p "..." [claude options]
cat > "$HUB/claude-work" <<EOF
#!/bin/sh
D=docker; docker info >/dev/null 2>&1 || D="sudo -n docker"
W="\$1"; shift
exec \$D run --rm -i --memory 900m --env-file "$HUB/claude_token.env" --user "\$(id -u):\$(id -g)" -e HOME=/tmp \\
    -v "\$W":/work -w /work hikari-claude "\$@"
EOF
chmod +x "$HUB/claude-work"

echo "Testing..."
if sudo docker run --rm --memory 900m --env-file "$HUB/claude_token.env" hikari-claude -p "Say: ready, sir." ; then
    echo "Claude is ready on the hub. Restarting the hub..."
    sudo systemctl restart jarvis-hub 2>/dev/null || true
else
    echo "Claude didn't answer. Check the token (run 'claude setup-token' again on the PC)."
    exit 1
fi
