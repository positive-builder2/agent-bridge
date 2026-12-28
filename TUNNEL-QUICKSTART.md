# Private tunnel: quickstart

Use this only with your own OpenAI Platform tunnel and authorized ChatGPT workspace. The extension and local collector should already work. It is a local helper, **not** a tunnel-hosting service.

1. Download/extract the **full official Linux amd64 tunnel-client archive** (keep its bundled components together). See [OpenAI Secure MCP Tunnel docs](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels).
2. From your agent-bridge clone, pull the latest files with `git pull --ff-only`. Start the collector as in README in its own terminal and leave it running. In a second terminal, from that same clone, run:
   ```bash
   bash start_tunnel.sh /absolute/path/to/tunnel-client
   ```
   If `tunnel-client` is already in PATH, just run `bash start_tunnel.sh`.
3. Enter your existing Platform tunnel ID, then your **restricted runtime API key** (Tunnels Read + Use; type only into your local terminal). The helper hides the key and uses it only in the child process environment; it does not put the key in the command line or config. Never paste it in chat, GitHub, or screenshots. The helper initializes the `study-bridge` profile without the key, validates with `doctor`, then runs the official client in the foreground. Leave the terminal open. Ctrl+C stops the client.
4. In ChatGPT's custom MCP dialog, choose **Tunnel**, choose the same tunnel, and confirm its organization/workspace association. Only add it for the intended account, with the **read_shared_page** tool; do not publish wider workspace access. Choose no additional MCP-server authentication only if you've confirmed your private secured tunnel, workspace access controls, and intended audience. Otherwise stop and ask the workspace administrator. See [official connection guide](https://developers.openai.com/plugins/deploy/connect-chatgpt).
5. In Brave share a harmless test page. While its five-minute preview is valid, ask the newly enabled connector to read it. Verify it returns the exact page and only the intended tool is exposed. Tunnel readiness alone does not establish ChatGPT or standalone Dot compatibility.

## Resume an existing profile

The helper deliberately refuses to overwrite a `study-bridge` profile. If it was already created by this helper, inspect the profile in `${TUNNEL_CLIENT_PROFILE_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/tunnel-client}/study-bridge.yaml` locally. Verify its tunnel ID, expected absolute Python/MCP command, no other targets, and an environment reference rather than a literal key. Then enter the local runtime key and resume in a **Bash subshell**:

```bash
(
  set +x
  read -rsp 'Restricted runtime key: ' CONTROL_PLANE_API_KEY; printf '\n'
  export CONTROL_PLANE_API_KEY
  /absolute/path/to/tunnel-client doctor --profile study-bridge --explain &&
  /absolute/path/to/tunnel-client run --profile study-bridge
  unset CONTROL_PLANE_API_KEY
)
```

Do not delete or overwrite a profile you did not create; ask for help if its setup differs. If the CLI reports another profile error, use its official help or docs, do not bypass authentication. Do not expose the collector or an MCP port publicly.
