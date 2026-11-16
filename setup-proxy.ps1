$ErrorActionPreference = 'Stop'
Write-Host ''
Write-Host '==============================================='
Write-Host ' 受限网络代理配置（一次性，约 30 秒）'
Write-Host '==============================================='
Write-Host '此脚本用于需要身份验证的代理网络。'
Write-Host '请输入网络管理员提供的代理地址和认证账号。'
Write-Host ''
$proxyHost = (Read-Host '代理主机名').Trim()
[int]$proxyPort = 0
$portInput = Read-Host '代理端口 [8080]'
if ([string]::IsNullOrWhiteSpace($portInput)) { $portInput = '8080' }
if (!$proxyHost -or ![int]::TryParse($portInput, [ref]$proxyPort) -or $proxyPort -lt 1 -or $proxyPort -gt 65535) {
    throw '请输入有效的代理主机名和端口。'
}

$userName = Read-Host "用户名 [$env:USERNAME]"
if ([string]::IsNullOrWhiteSpace($userName)) { $userName = $env:USERNAME }
$secure = Read-Host '域密码（不显示，输完按回车）' -AsSecureString
if ($secure.Length -eq 0) {
    throw '密码不能为空。'
}
$credential = [pscredential]::new($userName, $secure)

function Test-ProxyWithCredential($proxyHost, $proxyPort, $cred) {
    try {
        $proxy = New-Object System.Net.WebProxy("http://${proxyHost}:${proxyPort}")
        $proxy.Credentials = $cred
        $request = [System.Net.HttpWebRequest]::Create('https://repo.maven.apache.org/maven2/')
        $request.Proxy = $proxy
        $request.Timeout = 20000
        $response = $request.GetResponse()
        $ok = $response.StatusCode -eq [System.Net.HttpStatusCode]::OK
        $response.Close()
        return @{ ok = $ok; detail = '' }
    } catch [System.Net.WebException] {
        if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 407) {
            return @{ ok = $false; detail = '代理拒绝了账号密码（多半是密码不对）' }
        }
        return @{ ok = $false; detail = $_.Exception.Message }
    } catch {
        return @{ ok = $false; detail = $_.Exception.Message }
    }
}

$selected = @{ host = $proxyHost; port = $proxyPort }
Write-Host "正在验证 ${proxyHost}:${proxyPort} ..."
$result = Test-ProxyWithCredential $proxyHost $proxyPort $credential
if (!$result.ok) {
    throw "代理验证未通过，配置未保存：$($result.detail)"
}

$local = Join-Path $PSScriptRoot '.local'
New-Item -ItemType Directory -Force -Path $local | Out-Null
$config = @{
    host = $selected.host
    port = $selected.port
    user = $userName
    protectedPassword = ConvertFrom-SecureString -SecureString $secure
} | ConvertTo-Json -Compress
[IO.File]::WriteAllText((Join-Path $local 'proxy-config.json'), $config)
Write-Host ''
Write-Host "成功：代理 $($selected.host):$($selected.port) 验证通过，配置已按当前 Windows 用户加密保存。"
Write-Host '接下来：双击 setup.bat 完成构建（或直接双击 run.bat 启动工作台）。'
Write-Host '以后域密码变了，重新运行 setup-proxy.bat 即可。'
