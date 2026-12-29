# Nipun Jr.

A Windows desktop companion with an animated red panda called Pip. Drag Pip to a corner of your screen, click to chat, or right-click for the menu. Notes, tasks, reminders and focus timers work offline. Local AI chat is optional.

**[Download Nipun Jr. for Windows x64](https://github.com/NIPUNGARG1608/nipun_jr/raw/refs/heads/main/downloads/Nipun-Jr-Windows.zip)** · [Setup and commands](GUIDE.txt) · [Version and checksums](downloads/version.json)

## Install once

1. If an older copy of Pip is running, right-click it and choose **Quit**.
2. Download the Windows ZIP above, choose **Extract All**, then run **Install.cmd** inside the extracted folder.
3. Open **Nipun Jr** from the Start menu. In **Settings**, choose your names, choose whether to start at sign-in and check your local models.

The unsigned installer uses 64-bit Python 3.10–3.14 and installs PySide6 Essentials into a separate environment. It offers Python 3.12 through Windows Package Manager if needed. Internet access is required for missing dependencies. Follow your device’s software policies. The program uses the original Pip data folder to keep existing profiles and notes. After installation you can delete the downloaded ZIP and extracted folder.

## Try it

| Type in Chat | What happens |
| --- | --- |
| `remind me in 30 seconds to stretch` | Pip displays an alert with a snooze option. |
| `focus 25 on revision` | Pip puts on headphones and starts a timer. |
| `remember My desk key is in my blue bag` | Pip saves a searchable note. |
| `recall desk key` | Pip looks for matching notes. |
| `task Proofread the proposal` | Pip adds a task to your list. |
| `today` | Pip shows your list and upcoming alerts. |

Use **help** to see more commands. Alerts that come due while the computer is off appear when the app runs again.

## Optional AI chat

Run [Ollama for Windows](https://ollama.com/download/windows), open **Settings** and choose **Refresh models**. Pip prefers a previously selected model, then Qwen 3.6 when available. Select a lighter model if responses are slow. **Test response** sends a short sample prompt to the local service. No models download automatically.

Chat sends your question, profile, selected notes, a summary of your list and recent conversation to local Ollama. AI replies are text only. Pip has no microphone, screen access or general computer control. Built-in commands can open a short list of apps and websites. Web searches open in your browser.

## Updating and keeping your data

The installed app checks this repository for an update about once a day. Turn this off under **Settings → Check GitHub daily**, or use **Check for updates** manually. The check requests a public version file. It does not send your profile, notes or chat. GitHub receives ordinary web request information.

Choose **Update and restart** to download a newer Python application archive. The updater compares its SHA-256 checksum with the published metadata and checks that it can start before replacing the app. The repository is the source of trust for both files. These builds have no publisher signature. Install updates only if you trust this repository.

- The app keeps one previous program version for **Restore previous app**. Restoring program code retains the current database.
- Before an in-app upgrade, the app backs up your local database under `%LOCALAPPDATA%\PipCompanion\backups`. These files are unencrypted. Keep backups private.
- **Save a backup** lets you make an independent copy. Chat clears on restart. Save important details using `remember`.
- Ollama manages its own models. The app does not bundle AI weights or require a ChatGPT subscription.

## Development

Use Python 3.12 in a virtual environment. From PowerShell at the repository root, run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe pip_pet.py
```

To publish a compatible update, increase VERSION in updates.py, rebuild and run the tests. Commit the reviewed source and all three generated files in downloads together on main. Changes to the runtime, launcher or dependencies can require running the installer again.

```powershell
.\.venv\Scripts\python.exe build.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests include a simulated Ollama service and an offline update with a temporary database. Native Windows startup, tray integration and real AI performance still need device testing.
