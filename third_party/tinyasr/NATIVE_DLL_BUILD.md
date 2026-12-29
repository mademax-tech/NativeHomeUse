# TinyASR native DLL build

This source snapshot is from TinyASR upstream commit `c2e03f26442ab2e4b9e14c3919a85eede2f86d84` and is licensed under Apache-2.0. The upstream manifest lists `rlib` and `staticlib`; this snapshot adds `cdylib` so Cargo also emits the Windows shared library loaded by `app/stt.py`. No TinyASR Rust source file was changed.

## Rebuild on Windows x64

1. Install Rust 1.101.0 or newer with the MSVC target and Visual Studio C++ build tools.
2. Open PowerShell at the repository root and run:

   ```powershell
   .\build-tinyasr.ps1
   ```

The script builds the C API DLL and copies it to `app/tinyasr.dll`. The release used Rust `1.101.0`, target `x86_64-pc-windows-msvc`, and Cargo's `--release --features c-api` settings. `app/stt.py` documents the C API functions the application calls.

Upstream source: <https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84>
