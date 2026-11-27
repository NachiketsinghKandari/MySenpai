[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Url = 'about:blank',

    [int]$Port = 9222,

    [string]$ProfileDir = (Join-Path $env:LOCALAPPDATA 'rea-chrome-profile'),

    [string]$ChromePath,

    [switch]$Close
)

$ErrorActionPreference = 'Stop'

if ($Close) {
    $procs = Get-CimInstance Win32_Process |
        Where-Object {
            $_.Name -in @('chrome.exe', 'msedge.exe') -and
            $_.CommandLine -like "*--user-data-dir=$ProfileDir*"
        }
    if (-not $procs) {
        Write-Host "No REA browser is running for $ProfileDir"
        return
    }
    $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Write-Host "Closed REA browser ($ProfileDir)"
    return
}

if (-not $ChromePath) {
    $candidates = @(
        (Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Google\Chrome\Application\chrome.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe')
    ) | Where-Object { $_ -and (Test-Path $_) }
    $ChromePath = $candidates | Select-Object -First 1
}

if (-not $ChromePath) {
    throw 'Chrome or Edge was not found. Pass -ChromePath.'
}
if (-not (Test-Path $ChromePath)) {
    throw "Browser not found: $ChromePath"
}

$endpoint = "http://127.0.0.1:$Port"
$alreadyListening = [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)

if (-not $alreadyListening) {
    New-Item -ItemType Directory -Force -Path $ProfileDir | Out-Null
    Start-Process -FilePath $ChromePath -ArgumentList @(
        "--remote-debugging-port=$Port",
        '--remote-debugging-address=127.0.0.1',
        "--user-data-dir=$ProfileDir",
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-background-networking',
        $Url
    ) | Out-Null
}

$version = $null
for ($i = 0; $i -lt 40; $i++) {
    try {
        $version = Invoke-RestMethod "$endpoint/json/version" -TimeoutSec 2
        break
    }
    catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $version) {
    throw "Chrome DevTools endpoint did not become ready at $endpoint"
}

# If the browser was already running, open the requested URL in a new tab.
if ($alreadyListening -and $Url -ne 'about:blank') {
    $encoded = [uri]::EscapeDataString($Url)
    Invoke-RestMethod "$endpoint/json/new?$encoded" -Method Put -TimeoutSec 10 | Out-Null
}

Write-Host "Browser:  $($version.Browser)"
Write-Host "Endpoint: $endpoint"
Write-Host "Profile:  $ProfileDir"
Write-Host 'Ready. Ask the agent to list REA browser targets and inspect a page.'
