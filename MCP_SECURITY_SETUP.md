# MCP Security Server

This repo now includes a read-only MCP security server, a proxy, and a daemon:

- `scripts/mcp_security_server.py`
- `scripts/mcp_security_proxy.py`
- `scripts/mcp_security_daemon.py`

It exposes these tools:

- `scan_environment`
- `scan_mcp_configs`
- `scan_secrets`
- `scan_network_risks`
- `audit_report`

## Local run

```bash
python3 scripts/mcp_security_server.py
```

## Global registration

Register the proxy script in your MCP client as a stdio server. Example (подставь свой `REPO_DIR`):

```json
{
  "mcpServers": {
    "twin24-security-scan": {
      "command": "python3",
      "args": ["/path/to/cloned/repo/scripts/mcp_security_proxy.py"]
    }
  }
}
```

## Proxy mode

The proxy forwards selected upstream tools and can block tools by name pattern.
Default upstream is the local security server.

## Daemon mode

Run a background snapshot writer (из корня репозитория):

```bash
python3 scripts/mcp_security_daemon.py --interval 300
```

It writes the latest report to `~/.codex/twin24-security-snapshot.json` by default.

## systemd user setup

Copy the unit files into `~/.config/systemd/user/`, поправь пути в `.service` файле, и enable:

```bash
mkdir -p ~/.config/systemd/user
cp systemd/twin24-security-daemon.service ~/.config/systemd/user/
cp systemd/twin24-security-daemon.timer ~/.config/systemd/user/
# отредактируй пути в .service файле под свою директорию
systemctl --user daemon-reload
systemctl --user enable --now twin24-security-daemon.timer
```

Check status with:

```bash
systemctl --user status twin24-security-daemon.timer
systemctl --user status twin24-security-daemon.service
```

## Notes

- The server is read-only.
- It does not modify files or open network connections.
- It redacts secret-like values in its reports.
