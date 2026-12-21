[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InputJson,
    [Parameter(Mandatory)][string]$ProjectId,
    [Parameter(Mandatory)][string]$AsOfUtc,
    [Parameter(Mandatory)][string]$PythonExecutable
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$inbox = [IO.Path]::GetFullPath((Join-Path $root 'inputs'))
if (-not (Test-Path -LiteralPath $inbox -PathType Container)) {
    throw 'approved_input_directory_absent'
}
$folderInfo = Get-Item -LiteralPath $inbox
if (($folderInfo.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
    throw 'symlink_input_directory_forbidden'
}
$absolute = [IO.Path]::GetFullPath($InputJson)
$prefix = $inbox.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
if (-not $absolute.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -or
    -not [IO.Path]::GetDirectoryName($absolute).Equals($inbox, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'input_outside_approved_inbox'
}
$file = Get-Item -LiteralPath $absolute -ErrorAction Stop
if ($file.PSIsContainer -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
    throw 'non_regular_input_forbidden'
}
if ($file.Length -gt 524288) {
    throw 'oversized_input_forbidden'
}
if (-not (Test-Path -LiteralPath $PythonExecutable -PathType Leaf)) {
    throw 'explicit_interpreter_missing'
}
$env:PYTHONPATH = $root
$env:PYTHONDONTWRITEBYTECODE = '1'
$payload = [IO.File]::ReadAllText($file.FullName, [Text.UTF8Encoding]::new($false))
$result = @($payload | & $PythonExecutable -B -m services.orchestrator.connection_discovery_runner --as-of-utc $AsOfUtc --allow-project $ProjectId 2>&1)
$exit = $LASTEXITCODE
if ($exit -ne 0) {
    throw ('research_request_rejected_exit_' + $exit)
}
$result