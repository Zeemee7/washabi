function ExportWashabiLibrary {
    param(
        $scriptMainMenuItemActionArgs
    )

    $games = @($PlayniteApi.Database.Games | ForEach-Object {
        $releaseDate = $null
        if ($_.ReleaseDate) {
            $releaseDate = "{0:D4}-{1:D2}-{2:D2}" -f $_.ReleaseDate.Year, $_.ReleaseDate.Month, $_.ReleaseDate.Day
        }

        [PSCustomObject]@{
            Name        = $_.Name
            Description = $_.Description
            Genres      = @($_.Genres | ForEach-Object { $_.Name })
            ReleaseDate = $releaseDate
        }
    })

    $path = $PlayniteApi.Dialogs.SaveFile("JSON|*.json")
    if (-not $path) {
        return
    }

    $json = @{ games = $games } | ConvertTo-Json -Depth 5
    [System.IO.File]::WriteAllText($path, $json, (New-Object System.Text.UTF8Encoding($false)))
    $PlayniteApi.Dialogs.ShowMessage("Exported $($games.Count) games for washabi.")
}

function GetMainMenuItems {
    param(
        $menuArgs
    )

    $menuItem = New-Object Playnite.SDK.Plugins.ScriptMainMenuItem
    $menuItem.Description = "Export library for washabi"
    $menuItem.FunctionName = "ExportWashabiLibrary"
    $menuItem.MenuSection = "@"
    return $menuItem
}
