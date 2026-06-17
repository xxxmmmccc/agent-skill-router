# Safety Policy

Agent Skill Router is read-only by default.

It must not:

- Install third-party skills automatically.
- Execute remote scripts.
- Pipe `curl` or `wget` into a shell.
- Upload scan results.
- Read `.env`, SSH keys, token files, credential stores, or private key material.
- Treat MCP configuration as permission to invoke tools.

When risky scripts are discovered, output the risk reason and let the user decide what to inspect next.

