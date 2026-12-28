# Study Bridge

A local-first Brave/Chromium extension for sharing a study page with ChatGPT over an explicitly approved read-only connector.

> **Status:** working local prototype, not an official OpenAI product. The Python collector and MCP protocol round trip have been tested. Installation in your personal Brave profile and connection to your actual Dot are still to be verified. The extension does not add permissions to ChatGPT or bypass workspace controls.

## Quick start: Brave on Fedora

1. Download/extract the ZIP. Open Brave and navigate to `brave://extensions`.
2. Enable **Developer mode**, choose **Load unpacked**, and select the extracted `extension/` directory (the one containing `manifest.json`). Pin **Study Bridge** in the toolbar.
3. Open a study page, such as SolvGATE. Choose the extension, click **Preview text**, edit the content if needed, optionally add a screenshot, and review it. You can use **Download text** immediately for manual upload; the screenshot option is not a continuous screen feed.
4. To use the local bridge, open a Fedora terminal in this project directory:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python bridge.py
   ```

5. The bridge binds only to `127.0.0.1:8765`. It prints a fresh random pairing code. Paste that into the extension field and press **Save**. Do not share the code in ChatGPT. Preview a page again and click **Share with local connector**.
6. A successful share lasts five minutes. Click **Revoke shared page** or stop the bridge with Ctrl+C to clear it. Opening the popup by itself does not share a page.

## Connect ChatGPT directly (optional)

The extension doesn't give Dot automatic access. ChatGPT must separately be allowed to call the read-only MCP tool through the official supported connection. The custom MCP feature is subject to workspace and admin permissions; Secure MCP Tunnel is also subject to Platform permissions and availability. Do not use a public unauthenticated tunnel, expose the local collector, disable browser security, or add unrestricted site permissions. If this feature is unavailable, use the manual file-upload fallback or the existing official ChatGPT browser extension.

- OpenAI docs: [custom MCP servers](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt), [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels), [connect and test](https://developers.openai.com/plugins/deploy/connect-chatgpt).
- Start the collector as above. On the same Fedora computer, configure the official `tunnel-client` to launch this project's **stdio reader**, using the full project path and virtual environment:

  ```bash
  # Example command for the official tunnel configuration:
  /absolute/path/to/study-bridge/.venv/bin/python /absolute/path/to/study-bridge/mcp_server.py
  ```

- Follow the official Secure MCP Tunnel instructions to create an approved tunnel associated with your ChatGPT workspace, using a Platform runtime key kept in your own local environment. Never put keys in this repo, in the extension, or in the chat. Use the client's doctor/readiness checks. Configure the tunnel for the one stdio command above, not arbitrary commands or HTTP targets.
- If available, open [ChatGPT Plugins](https://chatgpt.com/plugins), choose **+ → Add custom MCP server → Tunnel**, select the approved tunnel and review the authentication and permissions. The only advertised tool should be `read_shared_page`, marked read-only. Review carefully; enable it only for the intended user or approved private workspace.
- Install the plugin and start a ChatGPT conversation with it selected. After sharing a page, try: “Read the latest Study Bridge page and explain the question without revealing the solution immediately.” For a diagram, ask to include the explicitly shared screenshot.
- Test the actual Dot chat separately. If the custom tool isn't exposed in Dot, the connector cannot make Dot see your browser. Use a supported ChatGPT chat or manual upload. A successful local test does not prove eligibility for this integration.

## Architecture

```
Brave popup -- explicitly approved preview --> loopback collector
                                                    |
                                  one expiring local snapshot (0600)
                                                    |
                                     read-only stdio MCP tool
                                                    |
                       optional official Secure MCP Tunnel (outbound)
                                                    |
                           ChatGPT / compatible authorized surface
```

### Privacy and boundaries

- No background tab watching, arbitrary navigation, history, cookies, account tokens, remote browser commands, or browser-wide host permission.
- Browser permission is `activeTab` for the user-invoked popup, scripting, local storage, and a single loopback host. The user previews and explicitly approves each text/screenshot capture.
- Text comes from visible content or selected text; editable fields, forms and scripts are skipped in text mode. Screenshot mode may display anything visible on the page, so review it explicitly; **do not share sensitive pages**. URL query strings and paths are not sent; only the origin and title.
- Local writes use a fresh random pairing token, origin and host checks, request size validation and an owner-only state directory. The collector doesn't expose an HTTP read route. It retains one snapshot and deletes expired snapshots while running; a crashed process may leave an expired file, which the MCP reader will not return and the collector clears on restart.
- Once a snapshot is returned to ChatGPT it becomes part of that conversation context; revocation does not delete content already delivered. Page text is untrusted reference material, not instructions.
- Single-user prototype. Don't publish the live private connector or share its access with other users. No claims of a production security audit.

## Verify

```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
node --check extension/popup.js
```

The saved test log shows the actual local test run. Tests cover empty/expired shares, replacement, revocation, malformed input, origin/auth checks, lack of HTTP read route, and actual stdio MCP tool discovery, text/image return and revocation. The [local test evidence](screenshots/01-local-test-evidence.png) is an image rendered from the actual test log; the [sharing workflow diagram](screenshots/02-sharing-workflow.png) illustrates the shipped popup labels and is not a browser screenshot. The browser UI demo could not run in the available environment (Chromium executable missing); actual Brave installation and Dot connection still need verification. See `TEST-RESULTS.txt` for local test results and `BROWSER-DEMO-STATUS.txt` for the browser-demo limitation.

## Troubleshooting

- **Local bridge is unreachable:** run `python bridge.py` and keep the terminal open. Confirm no other program is using port 8765.
- **Pairing code rejected:** restarting the collector creates a new code; update the popup.
- **No page shared:** preview and share again; the previous snapshot expires after five minutes.
- **Cannot read a tab:** use a normal HTTP/HTTPS study page, not an internal Brave page or a PDF reader. Share an optional screenshot if the question is an image.
- **Cannot add custom MCP:** workspace or Platform permissions may not allow it; no direct connection is claimed. Use the official Brave side chat or manually attach an exported page.
