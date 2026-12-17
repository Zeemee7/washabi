$script:ApiBase = "https://api.github.com"
$script:DefaultRepository = "Zeemee7/washabi"
$script:DefaultBranch = "main"
$script:ImportPrefix = "import"

function Write-WashabiLog {
    param(
        [string]$Message
    )

    try {
        $logPath = Join-Path $PSScriptRoot "sync.log"
        $line = "{0} {1}{2}" -f (Get-Date -Format "o"), $Message, [Environment]::NewLine
        [System.IO.File]::AppendAllText($logPath, $line, (New-Object System.Text.UTF8Encoding($false)))
    }
    catch {
        # Logging must never break the library update.
    }
}

function Get-WashabiConfig {
    $configPath = Join-Path $PSScriptRoot "config.json"
    if (-not (Test-Path -LiteralPath $configPath)) {
        throw "Missing config.json next to the extension module."
    }

    $raw = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8
    $config = $raw | ConvertFrom-Json

    $token = $config.githubToken
    if (-not $token) {
        $token = $config.token
    }
    if (-not $token) {
        throw "config.json must contain githubToken."
    }

    $repository = $config.repository
    if (-not $repository) {
        $repository = $script:DefaultRepository
    }

    $branch = $config.branch
    if (-not $branch) {
        $branch = $script:DefaultBranch
    }

    return [PSCustomObject]@{
        Token      = [string]$token
        Repository = [string]$repository
        Branch     = [string]$branch
    }
}

function Invoke-WashabiGitHubApi {
    param(
        [Parameter(Mandatory = $true)]$Config,
        [Parameter(Mandatory = $true)][string]$Method,
        [Parameter(Mandatory = $true)][string]$Path,
        $Body = $null
    )

    $headers = @{
        Authorization          = "Bearer $($Config.Token)"
        Accept                 = "application/vnd.github+json"
        "X-GitHub-Api-Version" = "2022-11-28"
        "User-Agent"           = "washabi-playnite-extension"
    }

    $parameters = @{
        Method         = $Method
        Uri            = "$script:ApiBase$Path"
        Headers        = $headers
        UseBasicParsing = $true
        ErrorAction    = "Stop"
    }
    if ($null -ne $Body) {
        $parameters.ContentType = "application/json; charset=utf-8"
        $parameters.Body = ($Body | ConvertTo-Json -Depth 20 -Compress)
    }

    return Invoke-RestMethod @parameters
}

function New-WashabiExportBundle {
    param(
        [Parameter(Mandatory = $true)][string]$Destination
    )

    $thumbnailDirectory = Join-Path $Destination "thumbnails"
    New-Item -ItemType Directory -Path $thumbnailDirectory -Force | Out-Null

    $games = @($PlayniteApi.Database.Games | ForEach-Object {
        $game = $_

        $releaseDate = $null
        if ($game.ReleaseDate) {
            $releaseDate = "{0:D4}-{1:D2}-{2:D2}" -f $game.ReleaseDate.Year, $game.ReleaseDate.Month, $game.ReleaseDate.Day
        }

        $thumbnail = $null
        if ($game.CoverImage) {
            $coverValue = [string]$game.CoverImage
            if ($coverValue -match "^(https?://|data:image/)") {
                $thumbnail = $coverValue
            }
            else {
                $coverPath = $null
                try {
                    $coverPath = $PlayniteApi.Database.GetFullFilePath($coverValue)
                }
                catch {
                    $coverPath = $null
                }
                if ((-not $coverPath) -or (-not (Test-Path -LiteralPath $coverPath -PathType Leaf))) {
                    if (Test-Path -LiteralPath $coverValue -PathType Leaf) {
                        $coverPath = $coverValue
                    }
                }

                if ($coverPath -and (Test-Path -LiteralPath $coverPath -PathType Leaf)) {
                    $extension = [System.IO.Path]::GetExtension($coverPath).ToLowerInvariant()
                    if (-not $extension) {
                        $extension = ".jpg"
                    }
                    $fileName = "{0}{1}" -f $game.Id, $extension
                    $target = Join-Path $thumbnailDirectory $fileName
                    try {
                        Copy-Item -LiteralPath $coverPath -Destination $target -Force
                        $thumbnail = "thumbnails/$fileName"
                    }
                    catch {
                        Write-WashabiLog "Could not copy cover for '$($game.Name)': $($_.Exception.Message)"
                    }
                }
            }
        }

        [PSCustomObject]@{
            Name        = $game.Name
            Description = $game.Description
            Genres      = @($game.Genres | ForEach-Object { $_.Name })
            ReleaseDate = $releaseDate
            Thumbnail   = $thumbnail
        }
    })

    $exportPath = Join-Path $Destination "playnite-export.json"
    $json = @{ games = $games } | ConvertTo-Json -Depth 5
    [System.IO.File]::WriteAllText(
        $exportPath,
        $json,
        (New-Object System.Text.UTF8Encoding($false))
    )

    return [PSCustomObject]@{
        ExportPath        = $exportPath
        ThumbnailDirectory = $thumbnailDirectory
        GameCount         = $games.Count
    }
}

function Send-WashabiBundle {
    param(
        [Parameter(Mandatory = $true)]$Config,
        [Parameter(Mandatory = $true)]$Bundle
    )

    $repo = $Config.Repository
    $branch = $Config.Branch
    $branchRef = "heads/$branch"

    $reference = Invoke-WashabiGitHubApi -Config $Config -Method "GET" -Path "/repos/$repo/git/ref/$branchRef"
    $parentSha = $reference.object.sha
    $commit = Invoke-WashabiGitHubApi -Config $Config -Method "GET" -Path "/repos/$repo/git/commits/$parentSha"
    $baseTreeSha = $commit.tree.sha
    $existingTree = Invoke-WashabiGitHubApi -Config $Config -Method "GET" -Path "/repos/$repo/git/trees/$baseTreeSha`?recursive=1"

    $files = New-Object System.Collections.Generic.List[object]
    $files.Add([PSCustomObject]@{ Path = "$($script:ImportPrefix)/playnite-export.json"; LocalPath = $Bundle.ExportPath })
    Get-ChildItem -LiteralPath $Bundle.ThumbnailDirectory -File | ForEach-Object {
        $files.Add([PSCustomObject]@{
            Path      = "$($script:ImportPrefix)/thumbnails/$($_.Name)"
            LocalPath = $_.FullName
        })
    }

    $newPaths = @{}
    foreach ($file in $files) {
        $newPaths[$file.Path.ToLowerInvariant()] = $true
    }

    $treeEntries = New-Object System.Collections.Generic.List[object]
    if ($existingTree -and $existingTree.tree) {
        foreach ($entry in $existingTree.tree) {
            if ($entry.type -eq "blob" -and $entry.path.StartsWith("$($script:ImportPrefix)/") -and -not $newPaths.ContainsKey($entry.path.ToLowerInvariant())) {
                $treeEntries.Add([PSCustomObject]@{
                    path = $entry.path
                    mode = "100644"
                    type = "blob"
                    sha  = $null
                })
            }
        }
    }

    foreach ($file in $files) {
        $content = [Convert]::ToBase64String([System.IO.File]::ReadAllBytes($file.LocalPath))
        $blob = Invoke-WashabiGitHubApi -Config $Config -Method "POST" -Path "/repos/$repo/git/blobs" -Body @{
            content  = $content
            encoding = "base64"
        }
        $treeEntries.Add([PSCustomObject]@{
            path = $file.Path
            mode = "100644"
            type = "blob"
            sha  = $blob.sha
        })
    }

    $newTree = Invoke-WashabiGitHubApi -Config $Config -Method "POST" -Path "/repos/$repo/git/trees" -Body @{
        base_tree = $baseTreeSha
        tree      = $treeEntries.ToArray()
    }
    $newCommit = Invoke-WashabiGitHubApi -Config $Config -Method "POST" -Path "/repos/$repo/git/commits" -Body @{
        message = "chore: Import Playnite library"
        tree    = $newTree.sha
        parents = @($parentSha)
    }
    Invoke-WashabiGitHubApi -Config $Config -Method "PATCH" -Path "/repos/$repo/git/refs/$branchRef" -Body @{
        sha   = $newCommit.sha
        force = $false
    } | Out-Null
}

function Sync-WashabiLibrary {
    param(
        [switch]$ShowResult
    )

    $tempDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ("washabi-" + [Guid]::NewGuid().ToString("N"))
    try {
        $config = Get-WashabiConfig
        New-Item -ItemType Directory -Path $tempDirectory -Force | Out-Null
        $bundle = New-WashabiExportBundle -Destination $tempDirectory
        Send-WashabiBundle -Config $config -Bundle $bundle
        Write-WashabiLog "Sent $($bundle.GameCount) games to $($config.Repository)."
        if ($ShowResult) {
            $PlayniteApi.Dialogs.ShowMessage("Sent $($bundle.GameCount) games to washabi.")
        }
    }
    catch {
        Write-WashabiLog "Sync failed: $($_.Exception.Message)"
        if ($ShowResult) {
            $PlayniteApi.Dialogs.ShowMessage("washabi sync failed: $($_.Exception.Message)")
        }
    }
    finally {
        if (Test-Path -LiteralPath $tempDirectory) {
            Remove-Item -LiteralPath $tempDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function OnLibraryUpdated {
    Sync-WashabiLibrary
}

function SyncLibraryToWashabi {
    param(
        $scriptMainMenuItemActionArgs
    )

    Sync-WashabiLibrary -ShowResult
}

function ExportWashabiLibrary {
    param(
        $scriptMainMenuItemActionArgs
    )

    $tempDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ("washabi-" + [Guid]::NewGuid().ToString("N"))
    try {
        $bundle = New-WashabiExportBundle -Destination $tempDirectory
        $path = $PlayniteApi.Dialogs.SaveFile("JSON|*.json")
        if (-not $path) {
            return
        }

        $targetDirectory = Split-Path -Parent $path
        $targetThumbnailDirectory = Join-Path $targetDirectory "thumbnails"
        if ($bundle.GameCount -gt 0) {
            New-Item -ItemType Directory -Path $targetThumbnailDirectory -Force | Out-Null
            Get-ChildItem -LiteralPath $bundle.ThumbnailDirectory -File | ForEach-Object {
                Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $targetThumbnailDirectory $_.Name) -Force
            }
        }
        Copy-Item -LiteralPath $bundle.ExportPath -Destination $path -Force
        $PlayniteApi.Dialogs.ShowMessage("Exported $($bundle.GameCount) games for washabi.")
    }
    catch {
        Write-WashabiLog "Export failed: $($_.Exception.Message)"
        $PlayniteApi.Dialogs.ShowMessage("washabi export failed: $($_.Exception.Message)")
    }
    finally {
        if (Test-Path -LiteralPath $tempDirectory) {
            Remove-Item -LiteralPath $tempDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function GetMainMenuItems {
    param(
        $menuArgs
    )

    $syncItem = New-Object Playnite.SDK.Plugins.ScriptMainMenuItem
    $syncItem.Description = "Sync library to washabi"
    $syncItem.FunctionName = "SyncLibraryToWashabi"
    $syncItem.MenuSection = "@"

    $exportItem = New-Object Playnite.SDK.Plugins.ScriptMainMenuItem
    $exportItem.Description = "Export library for washabi"
    $exportItem.FunctionName = "ExportWashabiLibrary"
    $exportItem.MenuSection = "@"

    return @($syncItem, $exportItem)
}
