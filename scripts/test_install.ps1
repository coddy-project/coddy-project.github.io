# Run in a fresh PowerShell process. No network or changes to the user's PATH.
param([switch]$LockDownloads)

$ErrorActionPreference = 'Stop'
$locks = New-Object 'System.Collections.Generic.List[System.IO.FileStream]'
$root = Join-Path ([IO.Path]::GetTempPath()) ('coddy-test-' + [guid]::NewGuid())
try {
    # Windows PowerShell reads scripts without a BOM as ANSI. Spell out the
    # Cyrillic profile name so the test works on an English runner too.
    $env:USERPROFILE = Join-Path $root (-join [char[]](0x41e, 0x43b, 0x44f))
    $env:LOCALAPPDATA = Join-Path $env:USERPROFILE 'AppData\Local'
    $tempDir = Join-Path $env:LOCALAPPDATA 'Temp'
    [IO.Directory]::CreateDirectory($tempDir) | Out-Null
    $env:TEMP = $tempDir
    if ($env:OS -eq 'Windows_NT') {
        $env:TEMP = (New-Object -ComObject Scripting.FileSystemObject).GetFolder($tempDir).ShortPath
    }
    $env:PROCESSOR_ARCHITECTURE = 'AMD64'
    $env:CODDY_INSTALL_DIR = $env:CODDY_HOME = $null

    function Invoke-RestMethod { @{tag_name = '1.0.0'} }
    function Invoke-WebRequest($Uri, $OutFile, [switch]$UseBasicParsing) {
        [IO.File]::WriteAllText($OutFile, "providers: []`n")
        # Windows won't delete a file while this handle is open.
        if ($LockDownloads) { $locks.Add([IO.File]::OpenRead($OutFile)) }
    }
    function Expand-Archive($Path, $DestinationPath, [switch]$Force) {
        $exe = Join-Path $DestinationPath 'coddy.exe'
        if ($env:OS -eq 'Windows_NT') {
            Add-Type 'public class Coddy { public static void Main() {} }' -OutputAssembly $exe -OutputType ConsoleApplication
        } else {
            Copy-Item /bin/true $exe
        }
    }
    # The PS 5.1 provider can throw even with -ErrorAction SilentlyContinue.
    function Remove-Item { throw [System.Management.Automation.PSArgumentException]::new('Short path not found') }

    $source = [IO.File]::ReadAllText((Join-Path $PSScriptRoot '../install.ps1'))
    # Redirect both registry calls to a private process variable.
    $source = $source.Replace('"Path",', '"CODDY_TEST_PATH",').Replace('"User"', '"Process"')
    & ([scriptblock]::Create($source))

    $dir = Join-Path $env:LOCALAPPDATA 'Programs\coddy'
    if (-not [IO.File]::Exists((Join-Path $dir 'coddy.exe'))) { throw 'Missing executable' }
    if (-not [IO.File]::Exists((Join-Path $env:USERPROFILE '.coddy/config.yaml'))) { throw 'Missing config' }
    if ($env:CODDY_TEST_PATH -ne $dir -or ($env:Path -split ';') -notcontains $dir) { throw 'Missing PATH entry' }
    $left = [IO.Directory]::GetFileSystemEntries($tempDir, 'coddy-*').Length
    if ($LockDownloads) {
        if ($left -ne 2) { throw 'Expected both downloads to be locked' }
    } elseif ($left) { throw 'Temporary files left behind' }
} finally {
    foreach ($lock in $locks) { $lock.Dispose() }
    if ([IO.Directory]::Exists($root)) { [IO.Directory]::Delete($root, $true) }
}
