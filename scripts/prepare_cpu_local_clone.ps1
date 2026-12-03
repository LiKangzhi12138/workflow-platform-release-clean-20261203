param(
    [switch]$SourceStackStopped
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

if (-not $SourceStackStopped) {
    throw 'Stop the original local stack and confirm no container writes its MySQL or storage paths before using -SourceStackStopped.'
}
if (-not (Get-Command robocopy -ErrorAction SilentlyContinue)) {
    throw 'robocopy is required to copy the local data directories.'
}

$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$sourceEnv = Join-Path $projectRoot '.env.local-server'
$targetEnv = Join-Path $projectRoot '.env.cpu-local'
$sourceDb = Join-Path $projectRoot '.runtime/local-server/mysql-data'
$sourceStorage = Join-Path $projectRoot '.runtime/local-server/storage'
$targetRoot = Join-Path $projectRoot '.runtime/cpu-local'
$targetDb = Join-Path $targetRoot 'mysql-data'
$targetStorage = Join-Path $targetRoot 'storage'

foreach ($path in @($sourceEnv, $sourceDb, $sourceStorage)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required source is missing: $path"
    }
}
foreach ($path in @($targetEnv, $targetRoot)) {
    if (Test-Path -LiteralPath $path) {
        throw "Target already exists; refusing to overwrite: $path"
    }
}

foreach ($root in @($sourceDb, $sourceStorage)) {
    $items = @(Get-Item -LiteralPath $root) + @(Get-ChildItem -LiteralPath $root -Recurse -Force)
    foreach ($item in $items) {
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            if ($root -eq $sourceDb -and $item.FullName -eq (Join-Path $sourceDb 'mysql.sock') -and
                -not $item.PSIsContainer -and $item.Length -eq 0) {
                continue # MySQL creates this transient socket; it is not database state.
            }
            throw "Source contains a reparse point; copy must be reviewed manually: $($item.FullName)"
        }
    }
}

$lines = [IO.File]::ReadAllLines($sourceEnv, [Text.Encoding]::UTF8)
function Get-EnvValue([string]$key) {
    $entry = $lines | Where-Object { $_ -match ('^' + [regex]::Escape($key) + '=') } | Select-Object -Last 1
    if ($null -eq $entry) { return $null }
    return $entry.Substring($key.Length + 1)
}

foreach ($key in @('MYSQL_DATABASE', 'MYSQL_USER', 'MYSQL_PASSWORD', 'MYSQL_ROOT_PASSWORD',
                   'SPRING_DATASOURCE_USERNAME', 'SPRING_DATASOURCE_PASSWORD', 'PYTHON_CALLBACK_SECRET')) {
    if ([string]::IsNullOrWhiteSpace((Get-EnvValue $key))) {
        throw "Required environment key is absent or empty: $key"
    }
}
if ((Get-EnvValue 'HOST_MYSQL_DATA_ROOT') -ne './.runtime/local-server/mysql-data' -or
    (Get-EnvValue 'HOST_STORAGE_ROOT') -ne './.runtime/local-server/storage') {
    throw 'The source environment data paths differ from the reviewed local-server paths.'
}
if ((Get-EnvValue 'SPRING_DATASOURCE_URL') -notmatch '^jdbc:mysql://mysql:3306/') {
    throw 'The source Java database URL does not use the Compose mysql service.'
}

New-Item -ItemType Directory -Path $targetRoot -ErrorAction Stop | Out-Null
try {
    & robocopy $sourceDb $targetDb /E /COPY:DAT /DCOPY:DAT /R:0 /W:0 /XF mysql.sock /XJ /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw 'MySQL data copy failed.' }
    & robocopy $sourceStorage $targetStorage /E /COPY:DAT /DCOPY:DAT /R:0 /W:0 /XJ /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw 'Storage copy failed.' }

    $copiedFiles = 0
    $copiedBytes = [long]0
    foreach ($pair in @(@($sourceDb, $targetDb), @($sourceStorage, $targetStorage))) {
        $src, $dst = $pair
        $sourceFiles = @(Get-ChildItem -LiteralPath $src -Recurse -File -Force | Where-Object {
            $src -ne $sourceDb -or $_.FullName -ne (Join-Path $sourceDb 'mysql.sock')
        })
        $targetFiles = @(Get-ChildItem -LiteralPath $dst -Recurse -File -Force)
        if ($sourceFiles.Count -eq 0 -or $sourceFiles.Count -ne $targetFiles.Count) {
            throw "File count mismatch after copying: $dst"
        }
        foreach ($file in $sourceFiles) {
            $relative = $file.FullName.Substring($src.Length).TrimStart('\', '/')
            $copy = Join-Path $dst $relative
            if (-not (Test-Path -LiteralPath $copy -PathType Leaf) -or
                (Get-Item -LiteralPath $copy).Length -ne $file.Length -or
                (Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash -ne
                (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash) {
                throw "Copy integrity check failed: $relative"
            }
            $copiedFiles++
            $copiedBytes += $file.Length
        }
    }

    $overrides = [ordered]@{
        ENV_FILE_PATH = '.env.cpu-local'
        COMPOSE_PROJECT_NAME = 'workflow-platform-cpu-local'
        HOST_MYSQL_DATA_ROOT = './.runtime/cpu-local/mysql-data'
        HOST_STORAGE_ROOT = './.runtime/cpu-local/storage'
        PUBLIC_HTTP_BIND_IP = '127.0.0.1'
        PUBLIC_HTTP_PORT = '18081'
        MYSQL_HOST_BIND_IP = '127.0.0.1'
        MYSQL_HOST_PORT = '13307'
        SESSION_COOKIE_NAME = 'WORKFLOWCPUSESSION'
        YOLO_RUNTIME_DEVICE = 'cpu'
        INTERNIMAGE_RUNTIME_DEVICE = 'cpu'
    }
    $output = [Collections.Generic.List[string]]::new()
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($line in $lines) {
        if ($line -match '^([A-Za-z_][A-Za-z0-9_]*)=') {
            $key = $Matches[1]
            if ($overrides.Contains($key)) {
                if ($seen.Add($key)) { $output.Add("$key=$($overrides[$key])") }
                continue
            }
        }
        $output.Add($line)
    }
    foreach ($key in $overrides.Keys) {
        if ($seen.Add($key)) { $output.Add("$key=$($overrides[$key])") }
    }
    [IO.File]::WriteAllLines($targetEnv, $output, [Text.UTF8Encoding]::new($false))
    Write-Host "Isolated CPU data copy verified: $copiedFiles files, $copiedBytes bytes."
    Write-Host 'Created ignored local environment: .env.cpu-local (credentials were copied without printing them).'
} catch {
    Write-Error 'Preparation stopped. Any partial .runtime/cpu-local copy remains in place for inspection; original data was not removed.'
    throw
}
