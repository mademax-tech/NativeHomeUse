# Native Home Use

Native Home Use is a Windows voice assistant and always-on-top home HUD. It combines Gemini Live and configurable text-model conversations, Windows control, Home Assistant integration, scenes and schedules, and a visual interface with chat, cards, and widgets.

The application and interface are named **Native Home Use**. The default wake phrase is still **“Hey Jarvis”** because it is provided by a separate openWakeWord model. You can change it in Settings; the new model is loaded after restart.

## Screenshots

| Compact HUD | Chat and assistant action |
| --- | --- |
| ![Compact HUD](assets/screenshots/compact-hud.png) | ![Chat demo](assets/screenshots/chat-demo.jpg) |

| Home controls | Settings and Glass theme |
| --- | --- |
| ![Home devices tab](assets/screenshots/home-devices.jpg) | ![Settings with Glass theme](assets/screenshots/settings-glass.jpg) |

## Features

### Setup wizard

- A guided window in the HUD style walks through language (English, Russian, or Ukrainian), name, city, theme and accent, audio devices, model, and voice.
- **Audio test:** records three seconds from the microphone with a level meter and plays it back; plays three notes on the speakers.
- **API check:** verifies the key and connection, reports latency, and can test all configured providers in text mode. A “Get a key” button opens the provider's key page.
- **Voice catalog:** click a voice to select it, or the microphone icon to preview it. Gemini voices are shown in Live mode; Windows and Fish Audio voices in text mode.
- In Live mode the wizard asks only for the Gemini key; text-model fields are hidden.
- The assistant is paused while the wizard is open. It does not listen for the wake word, so the microphone is free for testing.
- The wizard opens on first launch and can be reopened with **Setup wizard** in Settings.

### Voice, chat, and Gemini

- **Gemini Live mode:** converse by voice with Gemini Live; choose model, voice, language, microphone, and speaker.
- **Text model mode:** speak using local TinyASR transcription, or type into the HUD. The app can connect to Gemini, OpenAI, OpenRouter, Groq, DeepSeek, local Ollama, local LM Studio, or a custom OpenAI-compatible API.
- In text mode, the assistant can use the same desktop, Home Assistant, scene, schedule, and widget tools. Screen frames can be sent to a selected model when PC mode is active and the provider accepts images.
- Model lists load automatically after a provider is selected and a key is entered. OpenRouter and local servers list models without a key.
- Common connection, key, quota, and audio errors are explained in plain language.
- Choose recognition language (English, Russian, or Ukrainian) and output through Windows SAPI, Fish Audio, or no voice.
- Text mode downloads the TinyASR English/Russian/Ukrainian model and VAD file on first use, verifies their SHA-256 digests, then performs speech recognition locally.
- Send typed messages from the HUD or speak to the assistant; model responses can be heard and displayed in chat bubbles.
- Configure the silence timeout and voice interruption (headphones are recommended for interruption).
- Optionally enable Google Search grounding. It is off by default and may use API quota.

### Windows and desktop

- Launch Notepad, Calculator, Explorer, Paint, Task Manager, and Windows Settings.
- Open common user folders, websites, Google searches, and YouTube searches.
- List open windows; minimize, maximize, restore, focus, or send a close request to a window; show the desktop.
- Control media playback and system volume; read CPU, memory, disk, and battery information.
- Read and write clipboard text, capture screenshots, create notes, and manage timers.
- Lock the computer. Shutdown, restart, and clearing notes use a confirmation flow.

### Screen-aware PC control

Optional PC mode uses screen frames and Windows automation. It can inspect the active window and cursor, find visible elements, move or click the mouse, drag, scroll, type text, switch keyboard layout, and press key combinations. It can open desktop shortcuts by name. Toggle PC mode with **Ctrl+Alt+K** or the monitor button. The assistant's tool instructions ask it to check the screen around clicks and avoid repeating failed actions.

### Home Assistant, scenes, and schedules

- Connect to Home Assistant with a base URL and long-lived access token.
- Load device states and supported commands, maintain a local device catalog, and send commands with JSON parameters.
- Find devices by name or room and provide available values such as media sources and climate modes to the assistant.
- Create scenes from device commands and run them by voice or from the Home tab.
- Schedule one-time or daily reminders and scene runs. A scene that is significantly overdue is reported rather than run late.

Configure Home Assistant from the Home tab. HTTPS is required for non-local addresses; HTTP is accepted only for private or local addresses. The token is encrypted with Windows DPAPI and stored in `%APPDATA%\NativeHomeUse\keys.json`.

### HUD and visualizations

- Frameless, always-on-top window with dragging, compact orb mode, animations, and global keyboard shortcuts.
- Chat and Home tabs, listening/thinking/speaking status, and weather, timer, system, and notification cards.
- Dynamic model-generated widgets: large text, text, captions, lists, tables, progress bars, bar and line charts, HTTPS images, and command buttons.
- Dark, Midnight, Glass, and Light themes, accent color, opacity, chat height, and animation settings.
- Glass mode captures a downsampled desktop frame in a background thread, blurs it, and draws highlights and a rim behind HUD panels.
- Interface and response languages: Russian, Ukrainian, and English.

## Controls

| Action | Control |
| --- | --- |
| Show or hide the HUD | Ctrl+Alt+J |
| Toggle PC control mode | Ctrl+Alt+K |
| Start listening or stop a response | Click the orb |
| Toggle microphone mute | Right-click the orb |
| Allow or block HUD capture in Windows screenshots | Toggle “Show HUD in screenshots” in Settings, then use Win+Shift+S |
| Close the open panel | Esc |
| Manage devices, scenes, and schedules | Home tab |
| Configure model, audio, appearance, and behavior | Settings button |

The HUD is excluded from Windows screen capture by default. In Settings, toggle “Show HUD in screenshots” to make it visible to Win+Shift+S and other captures. The preference is saved and restored on startup. This is an experimental feature: when enabled with the Glass theme, the backdrop may freeze or retain a refraction-like outline after the HUD moves. The normal capture-excluded mode does not show this issue.

## Technology and requirements

- Windows 10/11; the code uses Win32, `winsound`, PyAudio, and Windows audio APIs.
- Python 3.11 or newer is recommended (the project workspace has used Python 3.13).
- UI: PySide6 and Qt SVG.
- Updates: Ed25519 release signatures and SHA-256 installer verification with `cryptography`.
- Voice model: Google Gen AI Python SDK (`google-genai`), Gemini API, and the configured Gemini Live model.
- Audio and wake word: `pyaudio`, `openwakeword`, `onnxruntime`, and `numpy`.
- Text-mode speech recognition: the TinyASR native DLL (Apache-2.0) with a downloaded multilingual model and Silero VAD model; audio is processed locally.
- Text-model HTTP requests use Python's standard library and OpenAI-compatible chat completions; no extra Python SDK is required for these providers.
- Speech output: Windows SAPI through `pywin32`, or Fish Audio's remote HTTP API.
- Windows integration: `pywin32`, `comtypes`, `pycaw`, `pynput`, and `uiautomation`.
- System information and images: `psutil`, `Pillow`, and `mss`.
- Optional search and YouTube tools import `ddgs` and `yt-dlp` when called.
- Architecture: asyncio for the live conversation, threads and executors for audio/tools, Qt signals for UI updates, `urllib` for HTTP, and JSON for local settings.

There is no dependency lock file yet.

## Install and run

Open PowerShell in the repository root and install dependencies:

```powershell
python -m pip install -r requirements.txt
```

The requirements file includes the optional DuckDuckGo and YouTube integrations. To install only those integrations separately:

```powershell
python -m pip install ddgs yt-dlp
```

For Gemini Live, create a Gemini API key in Google AI Studio as described below. In text mode, select a provider and model in Settings; cloud providers need their own API key, while Ollama and LM Studio can use a local server. Keys are protected with Windows DPAPI for the current Windows account. Run the app from the repository root:

```powershell
python app/main.py
```

On first launch, openWakeWord may download the selected wake phrase model. Text mode downloads its TinyASR and VAD model files when first used. Gemini Live and other online features require internet access. Access and quotas depend on the selected provider and account.

### Create a Gemini API key

1. Open the [Gemini API keys page in Google AI Studio](https://aistudio.google.com/app/apikey) and sign in with your Google account.
2. If this is your first time using the Gemini API, AI Studio may already have created a project and key for you. Copy the key from the page.
3. Otherwise, select **Create API key** and follow the dialog to create a key for a project. Google documents this flow in its [Gemini API getting started guide](https://ai.google.dev/gemini-api/docs/get-started).
4. Launch Native Home Use and paste the key into the setup wizard, then select **Check and save**. You can also open **Settings**, paste the key, and select **Save**.

Keep the key private. Native Home Use encrypts it with Windows DPAPI and stores it under `%APPDATA%\NativeHomeUse`; it is tied to the current Windows account. API access and usage limits depend on your Google account and project.

### Build a Windows app and installer

On a Windows build machine with Python 3.11 or newer, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\build-windows.ps1
```

To rebuild the bundled TinyASR DLL from the vendored upstream source first, install Rust 1.101.0 with the `x86_64-pc-windows-msvc` target and Visual Studio C++ build tools, then run `powershell -ExecutionPolicy Bypass -File .\build-tinyasr.ps1`. The native source snapshot and build details are in `third_party/tinyasr/`.

The PyInstaller command creates the portable app folder at `dist/NativeHomeUse/`. To create a standard Windows installer, install [Inno Setup](https://jrsoftware.org/isinfo.php), open `installer/NativeHomeUse.iss`, and compile it. The installer creates Start Menu shortcuts and can add a desktop shortcut. The app also has a “Launch with Windows” option in Settings; it uses the current Windows account and does not require administrator access.

Settings and encrypted API keys are stored in `%APPDATA%\NativeHomeUse`, so they remain writable after installation and survive app updates. Existing config files next to the source modules are copied to this folder on first launch.

### Automatic updates

Packaged builds check the latest non-draft, non-prerelease GitHub Release in the background after setup has been completed. You can also select **Check for updates** in Settings to check on demand. Source runs and the first launch are skipped. The app verifies a signed `update.json` with an embedded Ed25519 public key before offering a newer version. On **Update**, it downloads the matching installer over HTTPS, checks the signed file size and SHA-256, verifies the digest again before launching, and runs the installer silently. **Later** asks again on the next launch. A failed check or invalid signature does not install anything.

Automatic updates stay disabled until `REPO` and `PUBLIC_KEY` are set in `app/updater.py`. Set the repository to `mademax-tech/NativeHomeUse`, then create the signing key once:

```powershell
python app/sign_release.py keygen
```

Choose a strong password at the hidden prompt. The encrypted private key is saved as `%USERPROFILE%\nhu-release-key.pem`. Keep it private and make two secure backups; never commit or send it. Copy only the printed `PUBLIC_KEY` value into `app/updater.py`, then build and publish this version. Users of 1.0.7 and earlier must install 1.0.8 manually once because those versions do not contain the updater.

For each later release, set the same version in `app/version.py` and `installer/NativeHomeUse.iss`, build the installer, then sign it. Example for 1.0.10:

```powershell
python app/sign_release.py sign .\dist\installer\NativeHomeUse-Setup-1.0.10.exe 1.0.10 "New features" "Bug fixes"
```

The command prompts for the private-key password and writes `update.json` and `update.json.sig` next to the installer. Create a normal GitHub Release tagged `v1.0.10` and attach the installer, both update files, and the matching LGPL source archive. Do not publish the update files as a draft or prerelease. Never upload the private key.

## Runtime architecture

`app/main.py` creates the Qt application and HUD, loads settings, registers tools, opens the setup wizard when needed, and starts the assistant loop and global-hotkey listener in background threads. Gemini Live mode connects through `google-genai`. Text mode captures audio with PyAudio, transcribes it locally through the TinyASR C API, and sends recognized turns to the selected OpenAI-compatible provider using `urllib`; the provider can return tool calls handled by the same application tools. Text-mode speech can use Windows SAPI or streamed Fish Audio output. Tool calls run through an executor, and UI updates travel over a Qt signal bus. `app/safety.py` adds confirmation checks for selected destructive actions and a tool wait limit. `app/system.py` applies the selected audio devices and language.

The Home tab combines `home.Dashboard` in `app/home.py` for the device catalog and Home Assistant with `plans.House` in `app/plans.py` for scenes and schedules. Scenes use the same device command handler as direct assistant calls. `app/glass.py` captures the desktop with MSS on a background thread and draws a downsampled, blurred image behind the panels.

## Settings

Most user preferences are stored in `%APPDATA%\NativeHomeUse\settings.json`:

- Assistant: `voice`, `model`, `wake`, `threshold`, `silence`, `search`, and `barge`.
- Personalization: `name`, `city`, and `extra`.
- Audio and language: `mic`, `speaker`, and `lang`.
- Appearance: `theme`, `accent`, `opacity`, `chat_height`, `animations`, and `position`; `pos` stores the manually dragged screen position.
- Setup: `wizard_done` records that the wizard has been closed; `win_voice` stores the selected Windows voice.
- Behavior: `errors` controls error display, `autostart` controls Windows startup, and `chat` is retained as a UI preference.

The wake threshold is stored as a fraction from 0.20 to 0.90; silence is measured in seconds. Changing the wake phrase requires a restart. Text mode stores the selected engine and provider, custom API base URLs, model IDs, ASR language, TTS engine, Fish Audio voice, and Fish Audio model. API keys are stored separately in encrypted `keys.json`. The model fields are editable, so unsupported model names or endpoint URLs can cause connection errors.

`%APPDATA%\NativeHomeUse\home.json` stores the Home Assistant URL and device catalog. `keys.json` stores protected credentials. `plans.json` stores the `scenes` mapping, `schedule` list, and scene icons. Notes and screenshots are stored in `%APPDATA%\NativeHomeUse` and its `screenshots` subfolder.

## Repository layout

```text
NativeHomeUse/
├── app/                 # application source code
├── examples/            # safe local configuration templates
├── README.md
├── requirements.txt
├── LICENSE
├── .gitignore
└── .gitattributes
```

| File | Purpose |
| --- | --- |
| `app/main.py` | Entry point, event bus, audio wrappers, HUD, cards, shortcuts, and integration wiring. |
| `app/jarvis.py` | Gemini Live, dialog/audio lifecycle, core tools, timers, notes, and Windows operations. |
| `app/hands.py` | Screen frames and mouse/keyboard automation for PC mode. |
| `app/home.py` | Home Assistant API, device catalog, command execution, and device dashboard. |
| `app/plans.py` | Scenes, schedules, Home tab editors, and assistant tools. |
| `app/onboarding.py` | Setup wizard, audio test, API check, and voice catalog. |
| `app/updater.py` | Signed GitHub release checks, verified installer downloads, and update prompt. |
| `app/sign_release.py` | Local release-key creation and installer manifest signing. |
| `app/version.py` | Current app version used by the update check. |
| `app/settings.py` | Settings loading, saving, and UI, including engine/provider, ASR, and TTS options. |
| `app/providers.py` | OpenAI-compatible API requests, provider configuration, model listing, and tool schemas. |
| `app/textmode.py` | Text-model conversation loop, local speech capture, tool calls, and speech output. |
| `app/stt.py` | TinyASR loading and verified on-demand ASR/VAD model downloads. |
| `app/fish.py` | Streaming Fish Audio text-to-speech API client. |
| `app/keys.py` | Windows DPAPI credential protection and retrieval. |
| `app/safety.py` | Confirmation checks for selected destructive actions and tool wait limit. |
| `app/system.py` | Audio device selection and user-facing error explanations. |
| `app/glass.py` | Screen capture and blurred glass rendering. |
| `app/theme.py` | Theme palettes, accents, and Qt stylesheet. |
| `app/bubbles.py` | Chat bubble rendering. |
| `app/widgets.py` | Generated widgets and charts. |
| `app/icons.py` | SVG icons and Qt icon engine. |
| `app/i18n.py` | UI translations and wheel-event handling. |
| `app/store.py` | JSON reading and atomic writes. |
| `app/*.json` | Local settings and credentials created by the app; ignored by Git. |

## Assistant tool catalog

Tools are registered in `app/jarvis.py`, `app/main.py`, `app/hands.py`, `app/home.py`, `app/plans.py`, and `app/widgets.py`.

**Conversation:** `end_conversation`, `exit_jarvis`.

**Apps and web:** `open_app`, `open_folder`, `open_website`, `search_web`, `search_youtube`; optional `play_youtube` and `web_lookup`.

**Windows:** `list_windows`, `minimize_window`, `maximize_window`, `restore_window`, `focus_window`, `close_window`, `show_desktop`.

**Media and audio:** `media_control`, `get_volume`, `set_volume`, `change_volume`, `mute_volume`, `unmute_volume`.

**Information and data:** `get_time`, `get_system_info`, `get_weather`, `read_clipboard`, `copy_to_clipboard`, `take_screenshot`.

**Notes and timers:** `add_note`, `read_notes`, `clear_notes`, `set_timer`, `list_timers`, `cancel_timer`.

**Power:** `lock_computer`, `shutdown_computer`, `restart_computer`, `cancel_shutdown`.

**HUD:** `show_card`, `show_system_widget`, `close_widgets`, `hide_window`, `show_window`.

**PC control (`app/hands.py`):** `open_on_desktop`, `look`, `find_elements`, `move_mouse`, `zoom`, `click_here`, `check_result`, `drag`, `scroll`, `type_text`, `set_layout`, and `press_keys`. The internal `click` helper is not registered as a model tool.

**Home and schedules:** `show_home`, `list_devices`, `device_command`, `run_scenario`, `create_scenario`, `add_schedule`, `list_plans`, and `delete_plan`.

**Visual widgets:** `show_widget`.

## Data and privacy

- Previewing a Gemini voice sends a short sample phrase to the `gemini-3.8-flash-lite-tts` model and counts against your quota. Fish Audio previews send the phrase to Fish Audio. The microphone test stays on the computer.
- Gemini Live sends audio and conversation data to Google's Gemini API. In text mode, microphone audio is transcribed locally by TinyASR; recognized text and conversation context are sent to the selected text-model provider. If PC mode is active, screen frames may also be sent to that provider when image input is supported.
- Fish Audio sends response text to Fish Audio for speech synthesis. Windows SAPI speech is generated locally. Weather, search, YouTube, Home Assistant, and widget images may also contact their respective online services.
- Local Ollama and LM Studio options send model requests to the configured local endpoint. A custom endpoint may be remote; check its address and privacy terms before use.
- Credentials are protected with Windows DPAPI and bound to the Windows user account/machine context. A copy of `%APPDATA%\NativeHomeUse\keys.json` cannot be decrypted by another Windows account or computer.
- Device catalogs, scenes, schedules, preferences, notes, and screenshots are stored locally under `%APPDATA%\NativeHomeUse`.
- PC mode can type, click, and operate desktop applications. Enable it when you want the assistant to control the current desktop.
- The project is Windows-specific and is not currently cross-platform.

## Troubleshooting

- **The model list is empty:** enter the provider's API key first. For Ollama or LM Studio, make sure the server is running and has a model.
- **The microphone is silent:** pick another device in the audio test and check microphone access in Windows privacy settings.
- **Run the wizard again:** open **Settings** and select **Setup wizard**.
- **Logs:** the packaged app writes to `%APPDATA%\NativeHomeUse\jarvis.log`; from source, check the console.

## Current limitations

- A voice preview may sound slightly different from the same voice in Gemini Live, because previews use a separate text-to-speech model.
- Some messages and HUD notifications are still shown only in Russian.
- There is no automated test suite or dependency lock file yet. Windows packaging requires a build machine with Python and Inno Setup.
- Experimental “Show HUD in screenshots” can cause a stale or frozen Glass backdrop while Windows screen capture is allowed. Disable the setting to restore the normal live glass behavior.
- The Home Assistant catalog must be configured for each installation.
- The default wake phrase is “Hey Jarvis”; support for other phrases depends on the available openWakeWord model.
- Text mode requires the ASR model files on first use. Their download needs internet access; speech recognition after download runs locally.
- Gemini model availability and API quotas depend on the user's Google account. Other hosted model and Fish Audio services have their own account, availability, and usage terms.

## Configuration templates and Git

`requirements.txt` includes dependencies for the documented features, including the optional DuckDuckGo and YouTube integrations. Install everything with `python -m pip install -r requirements.txt`.

English is the default interface and response language for a fresh install. The repository includes safe templates:

- `examples/settings.example.json` — example user preferences;
- `examples/home.example.json` — empty Home Assistant catalog without a private network address;
- `examples/plans.example.json` — empty scenes and schedule.

To use a template, copy it into `%APPDATA%\NativeHomeUse` without the `.example` suffix (`settings.json`, `home.json`, or `plans.json`) and customize it. The app can also run without these files and creates them when needed. There is no `keys.json` template: enter the Gemini key in the app or set `GEMINI_API_KEY`; enter the Home Assistant token in the UI. Do not commit secrets.

The root `.gitignore` excludes local settings, keys, virtual environments, caches, logs, runtime wake-word/ASR model downloads, partial downloads, and user screenshots while keeping the sample screenshots in `assets/screenshots/`. Before committing, check `git status` to make sure no tokens, private IP addresses, model data, or personal settings are included.

## Licensing and third-party software

The original Native Home Use source code is licensed under MIT. Third-party dependencies have their own licenses and notices; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the installed app's licenses folder. This project does not grant rights to third-party services, APIs, or downloaded model files. In particular, openWakeWord's pretrained wake-word models have separate CC BY-NC-SA 4.0 terms, which include a noncommercial condition. Review those terms before using the models in a commercial context. The application uses Qt/PySide6 and pynput under LGPL terms; the corresponding license text is provided in licenses/LGPL-3.0.txt. For Windows binary releases, attach the matching `NativeHomeUse-<version>-lgpl-sources.zip` archive to the same GitHub Release as the installer; see [the source offer](licenses/LGPL-SOURCE-OFFER.md).
