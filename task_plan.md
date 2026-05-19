# Task Plan: Global MCP security server

## Goal
Create a global, read-only MCP security server for the local environment that can be registered in MCP clients and used as one of the available tools.

## Current Phase
Phase 7

## Phases

### Phase 1: Requirements & Discovery
- [x] Confirm the user wants a global MCP instrument
- [x] Inspect the repository layout and existing tooling
- [x] Capture requirements in findings.md
- **Status:** complete

### Phase 2: Design
- [x] Choose a minimal, safe tool surface
- [x] Decide on implementation stack and packaging
- [x] Record design decisions
- **Status:** complete

### Phase 3: Implementation
- [x] Add the MCP security server implementation
- [x] Add supporting dependency metadata
- [x] Add usage and registration instructions
- **Status:** complete

### Phase 4: Verification
- [x] Install dependencies if needed
- [x] Run a smoke test against the server
- [x] Record results in progress.md
- **Status:** complete

### Phase 5: Delivery
- [x] Summarize what was added
- [x] Call out any setup steps for global registration
- **Status:** complete

### Phase 6: Proxy and Daemon
- [x] Add a forwarding MCP proxy
- [x] Add a background snapshot daemon
- [x] Switch Codex config to the proxy layer
- **Status:** complete

### Phase 7: systemd User Setup
- [x] Add systemd user unit and timer examples
- [x] Document install and status commands
- [x] Verify unit syntax
- **Status:** complete

## Key Questions
1. Which MCP client will register the server globally?
2. Should the server only inspect the current machine, or also accept a target path/workspace argument?

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Build a read-only MCP server | Keeps the security tool safe and low-risk |
| Expose environment/config scanning tools | Covers the most useful local security checks without needing active interception |
| Use a Python entrypoint in `scripts/` | Fits the existing repo layout and is easy to register in MCP clients |
| Add a proxy layer for Codex | Allows policy filtering and future upstream forwarding |
| Add a daemon snapshot writer | Gives continuous background visibility without blocking Codex |
| Add systemd user examples | Makes daemon startup automatic and reproducible |

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| `import mcp` failed | 1 | Will add the SDK as a dependency or provide a compatible fallback |
| Proxy wrapper initially used `**kwargs` and broke tool schema validation | 1 | Switched to explicit tool signatures and structured outputs |
| systemd unit examples used repo-local paths | Used absolute paths to the repo venv and scripts |

## Notes
- Keep the tool read-only.
- Prefer global client registration instructions over invasive system changes.
