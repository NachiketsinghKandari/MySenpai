[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ReaArgs
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$configPath = Join-Path $root 'opencode.json'
if (-not (Test-Path $configPath)) {
    throw "Missing $configPath. Run REA setup first."
}

$config = Get-Content $configPath -Raw | ConvertFrom-Json
$command = $config.mcp.servers.rea.command
if (-not $command -or $command.Count -lt 2) {
    throw "No REA local command found under mcp.servers.rea in $configPath"
}

$node = $command[0]
$entrypoint = $command[1]
if (-not (Test-Path $node)) { throw "Node runtime not found: $node" }
if (-not (Test-Path $entrypoint)) { throw "REA entrypoint not found: $entrypoint" }

# Let REA doctor and setup see the project-local OpenCode registration.
$env:OPENCODE_CONFIG = $configPath

& $node $entrypoint @ReaArgs
exit $LASTEXITCODE
