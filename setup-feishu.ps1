$ErrorActionPreference = 'Stop'
Write-Host 'One-time Feishu setup'
Write-Host 'Use the App ID and App Secret of a Feishu custom app with permission to read your documents.'
Write-Host 'Developer console: https://open.feishu.cn/app'
Write-Host ''

$appId = (Read-Host 'Feishu App ID').Trim()
if ($appId -notmatch '^cli_[a-zA-Z0-9]+$') {
    throw 'Invalid App ID. Copy the value starting with cli_ from the developer console.'
}
$secret = Read-Host 'Feishu App Secret (hidden)' -AsSecureString
if ($secret.Length -eq 0) {
    throw 'App Secret cannot be empty.'
}

$local = Join-Path $PSScriptRoot '.local'
New-Item -ItemType Directory -Force -Path $local | Out-Null
$config = @{
    appId = $appId
    protectedSecret = ConvertFrom-SecureString -SecureString $secret
} | ConvertTo-Json -Compress
$path = Join-Path $local 'feishu-config.json'
[IO.File]::WriteAllText($path, $config)
Write-Host ''
Write-Host 'Configuration saved for this Windows user. Close the old workbench window and double-click run.bat.'
Write-Host 'To verify document permission, import an authorized /docx/ link from the Knowledge Base page.'
