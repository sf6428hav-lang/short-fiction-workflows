$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
if (-not $env:DUGAO_BASE_URL) { $env:DUGAO_BASE_URL = Read-Host "OpenAI-compatible Base URL (include version path)" }
if (-not $env:DUGAO_MODEL) { $env:DUGAO_MODEL = Read-Host "Gemini model ID from your gateway" }
$temporary = $false
try {
 if (-not ($env:DUGAO_KEY_ENV -or $env:DUGAO_KEY_FILE -or $env:DUGAO_API_KEY)) {
  $secret = Read-Host "API key (hidden, this run only)" -AsSecureString
  $env:DUGAO_API_KEY = [System.Net.NetworkCredential]::new("",$secret).Password
  $temporary = $true
 }
 node server.mjs
} finally {
 if ($temporary) { Remove-Item -LiteralPath Env:DUGAO_API_KEY -ErrorAction SilentlyContinue }
}
