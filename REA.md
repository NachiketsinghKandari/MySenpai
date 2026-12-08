# REA setup

> Status: configured on Windows only. `opencode.json` points at a Windows Node path and the helper scripts are PowerShell, so `tools.rea.*` is not connected in this checkout. See the MCP error's `nextStep` before relying on it.

[REA](https://rea.tools/) (Reverse Engineer Anything) is installed as a project-local OpenCode MCP server in `opencode.json`.

## What is installed

- `rea-agents@6.10.1` (global npm package)
- Portable Node.js `24.22.3` at `%LOCALAPPDATA%\rea-runtime\node-v24.22.3-win-x64` because the system Node (`24.19.0`) is below REA 6.10.1's minimum.
- The REA skill at `%USERPROFILE%\.agents\skills\reverse-engineer-anything`.
- A project-scoped MCP registration for this workspace only.

The MCP server is already connected in OpenCode. A new session sees `tools.rea.*`.

## Inspect a website

1. Start the dedicated debug browser and open the target:

   ```powershell
   .\scripts\rea-browser.ps1 https://example.com
   ```

   This uses a separate Chrome profile (`%LOCALAPPDATA%\rea-chrome-profile`) and exposes Chrome DevTools Protocol on `http://127.0.0.1:9222`. It does not touch your normal Chrome session.

2. Ask the agent something like:

   > Use REA to list the browser targets at http://127.0.0.1:9222 and inspect the currently open page. Explain the page structure, scripts, resources, network activity, and any APIs it can see.

   The underlying calls are `rea.list_browser_targets` and `rea.inspect_web_page`. For interactions, the agent can use `rea.capture_browser_scenario`.

3. Stop the debug browser when done:

   ```powershell
   .\scripts\rea-browser.ps1 -Close
   ```

## CLI

The global `rea` shim uses the system Node and fails its runtime check. Use the wrapper instead:

```powershell
.\scripts\rea.ps1 --version
.\scripts\rea.ps1 doctor --client opencode --json
.\scripts\rea.ps1 setup --client opencode --dry-run
```

The wrapper reads the Node path and REA entrypoint from `opencode.json`, and sets `OPENCODE_CONFIG` so doctor/setup see this project's registration.

## Notes

- Website, JavaScript, and Electron inspection need no native analysis engine.
- Ghidra, IDA, JADX, and Kuna are not configured. Add one later only if you need native binary or Android analysis.
- To update REA: `npm install --global rea-agents@latest`, then run `.\scripts\rea.ps1 setup --client opencode --dry-run` and apply after reviewing.
