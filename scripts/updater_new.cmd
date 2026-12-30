@echo off
setlocal
set "IPFILTER_CMD=%~f0"
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "$code=[IO.File]::ReadAllText($env:IPFILTER_CMD); & ([scriptblock]::Create(($code -split '(?m)^# PowerShell\r?$',2)[1]))"
exit /b %errorlevel%
# PowerShell
# Keep this file self-contained for Task Scheduler. Requires Windows PowerShell 5.1.
Set-StrictMode -Version Latest
Import-Module Microsoft.PowerShell.Utility -ErrorAction Stop
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$repo = 'Weegley/ipfilter_aggregated'
$api = 'http://127.0.0.1:8080/api/v2/app'
$folder = Join-Path $env:APPDATA 'qBittorrent'
$target = Join-Path $folder 'ipfilter.dat'
$reload = Join-Path $folder 'ipfilter.updater-reload.dat'
$ini = Join-Path $folder 'qBittorrent.ini'

function Test-Blob($path, $entry) {
    if (![IO.File]::Exists($path)) { return $false }
    $stream = [IO.File]::OpenRead($path)
    $hash = [Security.Cryptography.SHA1]::Create()
    try {
        if ($stream.Length -ne $entry.size) { return $false }
        # Git hashes the blob header followed by the exact file bytes.
        $header = [Text.Encoding]::ASCII.GetBytes("blob $($stream.Length)" + [char]0)
        [void]$hash.TransformBlock($header, 0, $header.Length, $header, 0)
        $digest = [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-', '')
        return $digest -eq $entry.sha
    } finally {
        $hash.Dispose()
        $stream.Dispose()
    }
}

function Install-File($source, $destination) {
    if ([IO.File]::Exists($destination)) {
        # PowerShell 5.1 converts ordinary $null to an empty backup filename.
        [IO.File]::Replace($source, $destination, [NullString]::Value)
    } else {
        [IO.File]::Move($source, $destination)
    }
}

function Get-VerifiedFilter($stage, $zipInfo, $datInfo) {
    $zip = Join-Path $stage 'download.zip'
    $dat = Join-Path $stage 'filter.dat'
    $url = "https://raw.githubusercontent.com/$repo/refs/heads/main/ipfilter_aggregated.zip"
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip -TimeoutSec 120
    if (!(Test-Blob $zip $zipInfo)) { throw 'ZIP size or Git checksum mismatch.' }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        $items = $archive.Entries
        if ($items.Count -ne 1 -or $items[0].FullName -cne $datInfo.path -or
            $items[0].Length -ne $datInfo.size) { throw 'Unexpected ZIP contents.' }
        [IO.Compression.ZipFileExtensions]::ExtractToFile($items[0], $dat)
    } finally {
        $archive.Dispose()
    }
    if (!(Test-Blob $dat $datInfo)) { throw 'DAT size or Git checksum mismatch.' }
    # Require both families in the published mixed DAT, allowing source comments.
    $reader = [IO.File]::OpenText($dat)
    try {
        do { $line = $reader.ReadLine() } while ($null -ne $line -and $line.StartsWith('#'))
        if (!$line -or $line -notmatch '^(\d{3}\.){3}\d{3}-(\d{3}\.){3}\d{3},000,$') {
            throw 'Missing IPv4 filter data.'
        }
        $reader.DiscardBufferedData()
        [void]$reader.BaseStream.Seek([Math]::Max(0L, $datInfo.size - 4096L), 'Begin')
        if ($reader.ReadToEnd() -notmatch '(?m)^[0-9a-f]*:[0-9a-f:]+-[0-9a-f]*:[0-9a-f:]+,000,\r?\n?\z') {
            throw 'Missing IPv6 filter data.'
        }
    } finally {
        $reader.Dispose()
    }
    return $dat
}

function Test-ClientRunning {
    return $null -ne (Get-Process -Name qbittorrent -ErrorAction SilentlyContinue)
}

function Get-ClientPath {
    $prefs = Invoke-RestMethod -UseBasicParsing -Uri "$api/preferences" -TimeoutSec 10
    return $prefs.ip_filter_path.Replace('/', '\')
}

function Set-ClientPath($path) {
    $json = @{ip_filter_path = $path.Replace('\', '/')} | ConvertTo-Json -Compress
    $body = 'json=' + [Uri]::EscapeDataString($json)
    $reply = Invoke-RestMethod -UseBasicParsing -Uri "$api/setPreferences" -Method Post -Body $body -TimeoutSec 10
    if ($reply -and $reply -ne 'Ok.') { throw 'Web API rejected the filter path.' }
}

function Update-Settings($stage) {
    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    $bytes = [IO.File]::ReadAllBytes($ini)
    $text = $utf8.GetString($bytes)
    $section = [regex]::Match($text, '(?ms)^(?:\uFEFF)?\[BitTorrent\]\r?\n.*?(?=^\[|\z)')
    if (!$section.Success) { throw 'Missing [BitTorrent] section in qBittorrent.ini.' }
    $setting = 'Session\IPFilter=' + $target.Replace('\', '\\')
    $key = [regex]::Match($section.Value, '(?m)^Session\\IPFilter=[^\r\n]*')
    if ($key.Success) {
        if ($key.Value -ceq $setting) { return }
        $position = $section.Index + $key.Index
        $text = $text.Remove($position, $key.Length).Insert($position, $setting)
    } else {
        $newline = if ($section.Value.Contains([Environment]::NewLine)) { [Environment]::NewLine } else { [char]10 }
        $text = $text.Insert($section.Index + $section.Value.IndexOf([char]10) + 1, $setting + $newline)
    }
    $newIni = Join-Path $stage 'settings.ini'
    [IO.File]::WriteAllText($newIni, $text, $utf8)
    if (Test-ClientRunning) { throw 'qBittorrent started during the update. INI not changed.' }
    Install-File $newIni $ini
}

function Complete-Reload {
    # This hard link also signals an interrupted reload. Keep it on API errors.
    if ((Get-ClientPath) -eq $target) {
        try { Set-ClientPath $reload } finally {
            try { Set-ClientPath $target } catch { Set-ClientPath $target }
        }
    } else {
        Set-ClientPath $target
    }
    if ((Get-ClientPath) -ne $target) { throw 'Filter path not restored.' }
    [IO.File]::Delete($reload)
}

function Update-Filter($stage) {
    $tree = Invoke-RestMethod -UseBasicParsing -Uri "https://api.github.com/repos/$repo/git/trees/main" -TimeoutSec 30
    $zip = $tree.tree | Where-Object path -CEQ 'ipfilter_aggregated.zip'
    $dat = $tree.tree | Where-Object path -CEQ 'ipfilter_aggregated.dat'
    foreach ($entry in @($zip, $dat)) {
        if ($entry.type -ne 'blob' -or $entry.sha -notmatch '^[0-9a-f]{40}$' -or
            $entry.size -le 0 -or $entry.size -gt 100MB) { throw 'Invalid GitHub file metadata.' }
    }
    $changed = !(Test-Blob $target $dat)
    if ($changed) {
        Write-Host 'Downloading and verifying ZIP and DAT...'
        $verified = Get-VerifiedFilter $stage $zip $dat
    }
    $running = Test-ClientRunning
    if ($running) {
        $samePath = (Get-ClientPath) -eq $target
    } elseif (![IO.File]::Exists($ini)) {
        throw 'qBittorrent.ini not found.'
    }
    if ([IO.File]::Exists($reload)) {
        $item = Get-Item -LiteralPath $reload
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Unexpected file at $reload"
        }
        if ($changed -and (Test-Blob $reload $dat)) {
            # Interrupted after linking the staged file but before replacing the old DAT.
            [IO.File]::Delete($reload)
        } elseif ($item.LinkType -ne 'HardLink' -or
                  (Get-FileHash -LiteralPath $reload).Hash -ne (Get-FileHash -LiteralPath $target).Hash) {
            throw "Unexpected filter contents at $reload"
        } elseif ($running) {
            Complete-Reload
            $samePath = $true
        } else {
            Update-Settings $stage
            [IO.File]::Delete($reload)
        }
    }
    if ($changed) {
        if ($running -and $samePath) {
            [void](New-Item -ItemType HardLink -Path $reload -Target $verified)
        }
        try {
            Install-File $verified $target
        } catch {
            if ($running -and $samePath) { [IO.File]::Delete($reload) }
            throw
        }
        Write-Host 'Verified filter installed.'
    } else {
        Write-Host 'Filter is already up to date.'
    }
    if (!$running) {
        Update-Settings $stage
    } elseif (!$samePath) {
        Set-ClientPath $target
    } elseif ($changed) {
        Complete-Reload
    }
    if ($running -and (Get-ClientPath) -ne $target) {
        throw 'qBittorrent did not confirm the new filter path.'
    }
}

$stage = $null
$lock = $null
try {
    if (![IO.Directory]::Exists($folder)) { throw 'qBittorrent profile not found.' }
    $lock = [IO.FileStream]::new((Join-Path $folder 'ipfilter-update.lock'), [IO.FileMode]::OpenOrCreate,
        [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
    $stage = Join-Path $folder ([IO.Path]::GetRandomFileName())
    [void][IO.Directory]::CreateDirectory($stage)
    Update-Filter $stage
} catch {
    [Console]::Error.WriteLine("IP filter update failed: $($_.Exception.Message)")
    exit 1
} finally {
    if ($stage -and [IO.Directory]::Exists($stage)) { [IO.Directory]::Delete($stage, $true) }
    if ($lock) { $lock.Dispose() }
}
exit 0
