# Third-party software notices

Native Home Use's original application code is licensed under the MIT License in `LICENSE`. This file records separate terms for third-party software used by the Windows build. It does not replace any component's license.

## Components in the Windows build

| Component | Version / pinned source | License / notice |
| --- | --- | --- |
| PySide6 and Shiboken6 | 6.12.1 | LGPL-3.0-only is the selected open-source license for the Qt runtime in this application. The full text is in `licenses/LGPL-3.0.txt`. Qt also offers these packages under GPL and commercial terms. |
| cryptography | 51.0.1 in the Windows build | Apache-2.0 OR BSD-3-Clause. Used to verify and create Ed25519 update signatures; its license files are shipped in the application bundle. |
| pynput | 1.8.2 | LGPLv3. The full text is in `licenses/LGPL-3.0.txt`. |
| openWakeWord Python package | 0.6.0 | Apache License 2.0. The package's `LICENSE` is included in the application bundle. |
| Google Gen AI SDK | 3.12.0 | Apache License 2.0. |
| ONNX Runtime | 1.32.0 | MIT License. |
| TinyASR native library and ASR model | Upstream commit `c2e03f26442ab2e4b9e14c3919a85eede2f86d84`; Rust 1.101.0, `x86_64-pc-windows-msvc` | Apache License 2.0 per the [upstream project](https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84). `third_party/tinyasr/` contains the corresponding source snapshot. Its manifest adds `cdylib` alongside upstream crate types to create the DLL; no Rust source files are modified. `app/LICENSE-tinyasr.txt` is copied to the installer's `licenses` folder. |
| NumPy | 2.6.0 | BSD-3-Clause, 0BSD, MIT, and CC0 notices for included portions; see the NumPy license files shipped with the application. |
| psutil | 7.2.2 | BSD-3-Clause. |
| PyAudio | 0.2.14 | MIT License. |
| pywin32 | 312 | Python Software Foundation License; see the notices shipped with the application. |
| comtypes / pycaw | 1.5.1 / 20260927 | MIT License. |
| uiautomation | 2.0.29 | Apache License 2.0. |
| Pillow | 13.0.0 | MIT-CMU License. |
| mss | 10.2.0 | MIT License. |
| ddgs | 9.16.1 | MIT License. |
| yt-dlp | 2026.12.12 | The Unlicense. |

Transitive Python packages may carry additional notices. Where collected by PyInstaller, their license files are retained in the corresponding `*_dist-info/licenses` directory in the installed application.

## Text-mode speech recognition

Text mode uses the TinyASR native library for local speech recognition. On first use, `app/stt.py` downloads `en-ru-uk.tzf` and `silero_vad.onnx` from the pinned TinyASR commit above, checks the compressed downloads against SHA-256 digests, and stores the extracted files under `%APPDATA%\NativeHomeUse\stt`. The model files are runtime downloads and are intentionally excluded from Git and from the installer. The upstream TinyASR project states that its library and model files are Apache-2.0; it also identifies Silero VAD as MIT-licensed. See the [TinyASR license and model notes](https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84).

The application bundles `app/tinyasr.dll`. Its SHA-256 is `7d734472dfb9c05e7970c0e2b0caf0171e979de20208bb76c9dc3c12a0f5d85d`. The Windows DLL was built from the source snapshot in `third_party/tinyasr/`; `build-tinyasr.ps1` reproduces it with Rust 1.101.0 and the MSVC target.

## Wake-word models

The openWakeWord Python code is Apache-2.0, but its pretrained wake-word models have separate terms. Native Home Use downloads the selected model (including `hey_jarvis`) at first launch; model files are not included in the installer. The upstream project identifies its pretrained models as **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)**. This is not an MIT license and includes a noncommercial-use condition. Review the [upstream license](https://github.com/dscripka/openWakeWord#license) and [CC BY-NC-SA 4.0 legal code](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode) before any commercial use involving these models.

## Qt / PySide6

The application uses Qt through PySide6 and ships Qt runtime libraries as separate files in the `_internal/PySide6` directory. The build does not modify Qt or PySide6. Qt's licensing information and corresponding-source requirements are documented by [Qt for Python](https://doc.qt.io/qtforpython-6/commercial/index.html) and [Qt's LGPL obligations page](https://www.qt.io/development/open-source-lgpl-obligations). Users must retain their LGPL rights, including the applicable rights to replace/relink the LGPL libraries. **This notice and the included license text alone do not fulfill every LGPL redistribution requirement.** Before distributing a binary release, the publisher must also provide the corresponding source for the exact LGPL components shipped (including the matching Qt/PySide6/Shiboken and pynput versions), or make a valid written source offer, and provide the information needed to replace/relink those components. Keep those materials available for recipients of each binary release. The application source code remains separately licensed under MIT.

## Build tools

PyInstaller 6.22.3 is distributed under GPL-2.0-or-later with an exception for generated application bundles; see the [PyInstaller license](https://github.com/pyinstaller/pyinstaller/blob/develop/doc/license.rst). Inno Setup 7.1.1 produced the 1.0.8 installer. Its publisher requests that commercial users purchase a license; deploying an already-built installer is not counted as use of the compiler. Check the publisher's current [license and purchase information](https://jrsoftware.org/inno-setup/purchase) for your distribution context.

## Project assets

The project owner states that `assets/nativehomeuse.ico` and the images in `assets/screenshots/` are original project assets. They are included under the project's MIT license.
