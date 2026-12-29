$ErrorActionPreference = "Stop"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.11 or 3.12 is required to build this application."
}

$buildPython = ".\.venv-build\Scripts\python.exe"
if (-not (Test-Path $buildPython)) {
    python -m venv .venv-build
    if ($LASTEXITCODE -ne 0) { throw "Creating the build environment failed." }
}
& $buildPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Updating pip failed." }
& $buildPython -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Installing build dependencies failed." }
& $buildPython -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name NativeHomeUse `
    --icon assets/nativehomeuse.ico `
    --add-data "assets/nativehomeuse.ico;assets" `
    --add-binary "app/tinyasr.dll;." `
    --collect-all openwakeword `
    --collect-all onnxruntime `
    --collect-all google.genai `
    --hidden-import win32timezone `
    --hidden-import pythoncom `
    --hidden-import win32com.client `
    app/main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed. See the build output above." }

# These Qt add-on modules are not used by the app. Keep GPL-only Virtual Keyboard
# and unrelated PDF/QML runtimes out of the package.
$unusedQtFiles = @(
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6VirtualKeyboard.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\plugins\platforminputcontexts\qtvirtualkeyboardplugin.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6Pdf.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\plugins\imageformats\qpdf.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6Qml.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6QmlMeta.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6QmlModels.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6QmlWorkerScript.dll",
    ".\dist\NativeHomeUse\_internal\PySide6\Qt6Quick.dll"
)
foreach ($file in $unusedQtFiles) {
    if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file -Force }
}

Write-Host "Build complete: dist\NativeHomeUse\NativeHomeUse.exe"
Write-Host "To create an installer, open installer\NativeHomeUse.iss in Inno Setup."
