$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
$previousJava = $env:JAVA_HOME
$previousPath = $env:Path
try {
    $local = Join-Path $PSScriptRoot '.local'
    $env:JAVA_HOME = Join-Path $local 'jdk'
    if (Test-Path "$local\node\npm.cmd") { $env:Path = "$local\node;$env:Path" }
    $maven = Join-Path $local 'apache-maven-3.9.11\bin\mvn.cmd'
    if (!(Test-Path "$env:JAVA_HOME\bin\javac.exe") -or !(Test-Path $maven)) {
        throw 'Place JDK 21+ and Maven 3.9.11 in .local/jdk and .local/apache-maven-3.9.11.'
    }
    & npm.cmd --prefix frontend --cache "$local\npm" ci --prefer-offline --no-audit --no-fund
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & npm.cmd --prefix frontend run build
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $release = 'backend-build-' + [guid]::NewGuid().ToString('N')
    $output = Join-Path $local $release
    & $maven "-Dmaven.repo.local=$local\m2" "-Dworkbench.build.directory=$output" -f backend/pom.xml package
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    [IO.File]::WriteAllText((Join-Path $local 'backend-current.txt'), $release)
} finally {
    $env:JAVA_HOME = $previousJava
    $env:Path = $previousPath
    Pop-Location
}
