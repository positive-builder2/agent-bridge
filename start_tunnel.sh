#!/usr/bin/env bash
# Initialize one private Study Bridge profile and keep the official tunnel client in the foreground.
set +x
set -euo pipefail
umask 077

die() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# -le 1 ]] || die "Usage: bash start_tunnel.sh [/absolute/path/to/tunnel-client]"
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
python="$root/.venv/bin/python"
server="$root/mcp_server.py"
[[ -x "$python" && -f "$server" ]] || die "Missing local .venv/bin/python or mcp_server.py. Complete the README setup first."
if [[ $# -eq 1 ]]; then
  client="$1"
  [[ -x "$client" && -f "$client" ]] || die "Not an executable tunnel-client file: $client"
  client="$(cd -- "$(dirname -- "$client")" && pwd -P)/$(basename -- "$client")"
else
  client="$(command -v tunnel-client || true)"
  [[ -n "$client" && -x "$client" ]] || die "Install/extract the official OpenAI tunnel-client, or give its executable path."
fi

# Avoid conflicting config selectors. Use a dedicated, known named profile.
for var in TUNNEL_CLIENT_CONFIG TUNNEL_CLIENT_PROFILE TUNNEL_CLIENT_PROFILE_FILE CONTROL_PLANE_TUNNEL_ID CONTROL_PLANE_BASE_URL CONTROL_PLANE_URL_PATH CONTROL_PLANE_TUNNEL_BASE_PATH MCP_COMMAND MCP_SERVER_URL; do
  [[ -z "${!var-}" ]] || die "Conflicting environment setting $var; use a clean terminal or unset it after reviewing it."
done
profile=study-bridge
profile_dir="${TUNNEL_CLIENT_PROFILE_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/tunnel-client}"
for suffix in yaml yml; do
  if [[ -e "$profile_dir/$profile.$suffix" || -L "$profile_dir/$profile.$suffix" ]]; then
    die "A study-bridge profile already exists. No files were changed; see TUNNEL-QUICKSTART.md for reviewing and resuming it."
  fi
done

# The official stdio command string has two shell-quoted, absolute paths.
mcp_command="$("$python" -c 'import shlex,sys; print(shlex.join(sys.argv[1:]))' "$python" "$server")"
printf 'MCP command: %s\n' "$mcp_command"
printf 'Enter the existing tunnel ID from Platform tunnel settings (not an API key): '
IFS= read -r tunnel_id || die "Input ended."
[[ "$tunnel_id" =~ ^tunnel_([a-z0-9]{4}_)?[a-z0-9]{32}$ ]] || die "Invalid tunnel ID format."

# Key is not needed for profile initialization. Let the official CLI reference
# CONTROL_PLANE_API_KEY instead of placing its value in a profile.
unset CONTROL_PLANE_API_KEY OPENAI_API_KEY OPENAI_ADMIN_KEY
trap 'unset CONTROL_PLANE_API_KEY' EXIT
"$client" init --sample sample_mcp_stdio_local --profile "$profile" --tunnel-id "$tunnel_id" --mcp-command "$mcp_command"

[[ -t 0 ]] || die "Run interactively in a terminal to enter the runtime key safely."
printf 'Enter restricted runtime key (Tunnels Read + Use only; hidden): ' >&2
IFS= read -rs CONTROL_PLANE_API_KEY || die "Input ended."
printf '\n' >&2
[[ -n "$CONTROL_PLANE_API_KEY" ]] || die "No runtime key entered."
export CONTROL_PLANE_API_KEY
"$client" doctor --profile "$profile" --explain
printf '%s\n' "Starting private tunnel in the foreground. Ctrl+C to stop."
"$client" run --profile "$profile"
