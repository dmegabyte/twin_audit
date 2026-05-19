# Findings & Decisions

## Requirements
- User wants a global MCP instrument that checks the safety of the local environment.
- The tool should be one of the available MCP instruments.
- The tool should be security-focused and read-only.

## Research Findings
- `mcp` Python SDK is not currently installed in the repo environment.
- `mcp` 1.27.0 installs cleanly into the repo `.venv` and exposes `FastMCP` with `run("stdio")`.
- `FastMCP.add_tool(..., structured_output=True)` works when the wrapper uses concrete return types.
- The repository already has a Python launcher pattern under `scripts/`.
- The current repo is centered on Twin24 workflow auditing, so the MCP server should be added as a separate local utility without disturbing existing tools.
- Codex can read MCP servers from `~/.codex/config.toml` under `[mcp_servers.*]`.
- `systemd --user` can manage the daemon with a simple service + timer pair.

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| Use a dedicated Python MCP server script | Keeps the feature isolated and easy to register globally |
| Keep the server read-only | Security tooling should not mutate the environment |
| Focus on environment, config, and secret-risk scanning | These checks are useful without requiring a live proxy |
| Add a client-ready stdio registration snippet | Easiest way to make the tool global in MCP clients |
| Use a proxy layer for Codex | Lets the Codex-facing server enforce tool allow/deny policy |
| Add a daemon snapshot writer | Gives a persistent background report without blocking tool calls |
| Add systemd user examples | Makes daemon startup automatic and reproducible |

## Issues Encountered
| Issue | Resolution |
|-------|------------|
| No MCP SDK installed | Will add dependency metadata and validate installation |
| Proxy tool schema validation failed with `**kwargs` | Replaced with explicit signatures and structured outputs |
| systemd unit examples needed stable paths | Used absolute repo paths for `ExecStart` |

## Resources
- Existing launcher: `scripts/tw.py`
- Existing repo-local docs: `HANDOFF.md`, `skills/twin24-workflow-audit/SKILL.md`

## Visual/Browser Findings
- None.
