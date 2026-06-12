param(
    [string]$OutputRoot = (Join-Path $PSScriptRoot "..\dist"),
    [string]$BlenderPath = $env:BLENDER_EXE
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$OutputRoot = [IO.Path]::GetFullPath($OutputRoot)

if (Test-Path -LiteralPath $OutputRoot) {
    $resolvedProject = $ProjectRoot.TrimEnd('\') + '\'
    $resolvedOutput = $OutputRoot.TrimEnd('\') + '\'
    if (-not $resolvedOutput.StartsWith($resolvedProject, [StringComparison]::OrdinalIgnoreCase)) {
        throw "OutputRoot must remain inside the project."
    }
    Remove-Item -LiteralPath $OutputRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $OutputRoot | Out-Null

function Copy-Runtime([string]$Destination) {
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "crosscoop") -Destination (Join-Path $Destination "crosscoop") -Recurse
    $cachePaths = Get-ChildItem -Path $Destination -Recurse -Directory -Filter "__pycache__"
    foreach ($cachePath in $cachePaths) {
        $resolvedCache = $cachePath.FullName.TrimEnd('\') + '\'
        $resolvedDestination = [IO.Path]::GetFullPath($Destination).TrimEnd('\') + '\'
        if (-not $resolvedCache.StartsWith($resolvedDestination, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Refusing to remove cache outside staging directory."
        }
        Remove-Item -LiteralPath $cachePath.FullName -Recurse -Force
    }
}

$serverStage = Join-Path $OutputRoot "server\Cross-DCC-Live-Coop-Server"
New-Item -ItemType Directory -Path $serverStage -Force | Out-Null
Copy-Runtime $serverStage
Copy-Item (Join-Path $ProjectRoot "README.md"), (Join-Path $ProjectRoot "pyproject.toml") -Destination $serverStage
Compress-Archive -Path $serverStage -DestinationPath (Join-Path $OutputRoot "crosscoop_server.zip")

$blenderStage = Join-Path $OutputRoot "blender\crosscoop_blender"
New-Item -ItemType Directory -Path $blenderStage -Force | Out-Null
Copy-Item -Path (Join-Path $ProjectRoot "adapters\blender\crosscoop_blender\*") -Destination $blenderStage -Recurse
Copy-Runtime $blenderStage
Compress-Archive -Path $blenderStage -DestinationPath (Join-Path $OutputRoot "crosscoop_blender.zip")
if ($BlenderPath -and (Test-Path -LiteralPath $BlenderPath)) {
    $extensionPath = Join-Path $OutputRoot "crosscoop_blender_extension.zip"
    & $BlenderPath --background --factory-startup --command extension build `
        --source-dir $blenderStage `
        --output-filepath $extensionPath
    if ($LASTEXITCODE -ne 0) {
        throw "Blender extension build failed with exit code $LASTEXITCODE."
    }
    & $BlenderPath --background --factory-startup --command extension validate $extensionPath
    if ($LASTEXITCODE -ne 0) {
        throw "Blender extension validation failed with exit code $LASTEXITCODE."
    }
}

foreach ($hostName in @("maya", "3dsmax")) {
    $stage = Join-Path $OutputRoot "$hostName\crosscoop_$hostName"
    New-Item -ItemType Directory -Path $stage -Force | Out-Null
    Copy-Item -Path (Join-Path $ProjectRoot "adapters\$hostName\*") -Destination $stage -Recurse
    Copy-Runtime $stage
    Compress-Archive -Path $stage -DestinationPath (Join-Path $OutputRoot "crosscoop_$hostName.zip")
}

$unrealStage = Join-Path $OutputRoot "unreal\CrossCoop"
New-Item -ItemType Directory -Path (Split-Path $unrealStage) -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $ProjectRoot "adapters\unreal\CrossCoop") -Destination $unrealStage -Recurse
Copy-Runtime (Join-Path $unrealStage "Content\Python")
Compress-Archive -Path $unrealStage -DestinationPath (Join-Path $OutputRoot "crosscoop_unreal.zip")

$unityStage = Join-Path $OutputRoot "unity\com.crosscoop.editor"
New-Item -ItemType Directory -Path (Split-Path $unityStage) -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $ProjectRoot "adapters\unity\Packages\com.crosscoop.editor") -Destination $unityStage -Recurse
Compress-Archive -Path $unityStage -DestinationPath (Join-Path $OutputRoot "crosscoop_unity.zip")

$zbrushStage = Join-Path $OutputRoot "zbrush\crosscoop_zbrush"
New-Item -ItemType Directory -Path $zbrushStage -Force | Out-Null
Copy-Item -Path (Join-Path $ProjectRoot "adapters\zbrush\*") -Destination $zbrushStage -Recurse
Copy-Runtime $zbrushStage
Compress-Archive -Path $zbrushStage -DestinationPath (Join-Path $OutputRoot "crosscoop_zbrush.zip")

Get-ChildItem -Path $OutputRoot -Filter "*.zip" | Select-Object Name,Length
