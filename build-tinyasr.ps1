$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    throw "Install Rust 1.101.0 with rustup and make sure cargo is on PATH."
}

$env:CARGO_TARGET_DIR = Join-Path $PSScriptRoot "build\tinyasr-target"
$manifest = Join-Path $PSScriptRoot "third_party\tinyasr\Cargo.toml"
& cargo build --manifest-path $manifest --release --features c-api
if ($LASTEXITCODE -ne 0) { throw "Building TinyASR failed. See the Cargo output above." }

$builtDll = Join-Path $env:CARGO_TARGET_DIR "release\tinyasr.dll"
if (-not (Test-Path -LiteralPath $builtDll)) {
    throw "Cargo did not produce the TinyASR C API DLL at $builtDll."
}
Copy-Item -LiteralPath $builtDll -Destination (Join-Path $PSScriptRoot "app\tinyasr.dll") -Force
Write-Host "TinyASR DLL rebuilt from the pinned source in third_party/tinyasr."
