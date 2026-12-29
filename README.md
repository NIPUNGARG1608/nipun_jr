# Nipun Jr.

A Windows desktop companion with two animated characters, Junior and Pip the red panda. Drag your companion to a corner of your screen, click to chat, or right-click for the menu. Notes, tasks, reminders and focus timers work offline. Local AI chat is optional.

**[Download Nipun Jr. for Windows x64](https://github.com/NIPUNGARG1608/nipun_jr/raw/refs/heads/main/downloads/Nipun-Jr-Windows.zip)** · [Setup and commands](GUIDE.txt) · [Version and checksums](downloads/version.json)

## Install once

1. If an older copy of Pip is running, right-click it and choose **Quit**.
2. Download the Windows ZIP above, choose **Extract All**, then run **Install.cmd** inside the extracted folder.
3. Open **Nipun Jr** from the Start menu. In **Settings**, choose your names, choose whether to start at sign-in and check your local models.

The unsigned installer uses 64-bit Python 3.10–3.14 and installs PySide6 Essentials into a separate environment. It offers Python 3.12 through Windows Package Manager if needed. Internet access is required for missing dependencies. Follow your device’s software policies. The program uses the original Pip data folder to keep existing profiles and notes. After installation you can delete the downloaded ZIP and extracted folder.

## If Junior disappeared after an update

Open **Nipun Jr** from Start. Version 1.3.1 brings the character and chat onto the main screen on a manual launch. The launcher waits for the previous session to exit before restarting and reports startup failures. Automatic sign-in still uses your saved desktop position.

If the shortcut does nothing, save your work, restart Windows and try again. If necessary, download the Windows ZIP above, extract it and run **Install.cmd** to repair the same installation. Quit an existing copy first. Keep the folder `%LOCALAPPDATA%\PipCompanion` intact. The database and backups are there. If Junior still does not open, look in that folder for `startup.log` and `error.log`. Never publish your database or private log details.

## Version 1.5

The Chat tab has three controls. You can update an installed copy in Settings without keeping an installer ZIP.

- **Think** requests reasoning on compatible local models. Junior reads the controls advertised by Ollama and uses only the final answer. If no model is available, click Think to open Local AI settings. Try **Test response**. Qwen3 1.7B is an optional smaller thinking model. Model downloads require a click.
- **My look** selects your saved outfit set. If no pack is installed, the button checks the standard Downloads folder for a valid Nipun-Jr-Looks ZIP, including numbered copies. Otherwise a picker opens. This repository contains no personal artwork.
- **Talk** starts a Windows speech conversation. Wait for Listening, speak and pause. Junior reads the reply aloud and listens again. Say “stop listening”, press **End talk**, switch tabs or close the panel to end. Silence also ends the session. Say “yes” to confirm a spoken command that saves data or opens an app or website. Use **Mic** for dictation with manual review instead.

## Companion controls

Open **Settings → Check for updates → Update and restart**. In the chat header, **Pets** switches between Junior, Pip and an imported companion. Each character remembers its name. An old Pip default on Junior is corrected on startup.

- **Pets → Import look** reads a look ZIP directly. The app stores one local copy in `%LOCALAPPDATA%\PipCompanion\personal.zip`. Keep the original separately from database backups. Select **Settings → Character → My look · pose → Automatic** for activity-based changes. A pack contains only `poses.png` and optional `motion.png`, each a transparent 1536 × 1024 sheet in a 3 × 2 grid. Use idle, celebration, focus, sleep, work and walk in reading order. The ZIP limit is 12 MiB.
- Hover for Quick chat and local Activity. Use **Ctrl + Alt + J** for Quick chat and **Ctrl + Alt + P** to hide or show the pet. Right-click for a short walk, wave, nap or move to corner. Try `/pet`, `/pets`, `/mini` and `/corner`. The pet can stay put during focus. Turn on roaming or reduce motion under Desktop.
- **Mic** takes a single dictated draft using local Windows speech. Wait for **Stop**, speak, then check the text and send it. **Speak replies aloud** is optional. Both features require working Windows speech components and Windows PowerShell. See the guide for setup and limits.
- Ask what the companion can do, or try `what is 15% of 800`, even if AI chat is unavailable. Local chat now prefers smaller installations by default. An out-of-memory error allows one retry on a smaller installed model. A successful retry is remembered.

## Reminders

To set an alert without a chat model, click **Remind me** or type “Hey Junior, can you remind me about my class tomorrow at 7 pm?” in Chat or List. When the time is unclear, pick the date and time and press **Save reminder**. Check the saved time and ID in the reply and the reminder under **List**. If a previous entry is an untimed task, click **Remind** beside it to add a separate alert. AI chat cannot create alerts by itself.

## Try it

| Type in Chat | What happens |
| --- | --- |
| `remind me in 30 seconds to stretch` | Junior displays an alert with a snooze option. |
| `focus 25 on revision` | Junior puts on headphones and starts a timer. |
| `remember My desk key is in my blue bag` | Junior saves a searchable note. |
| `recall desk key` | Junior looks for matching notes. |
| `task Proofread the proposal` | Junior adds a task to your list. |
| `today` | Junior shows your list and upcoming alerts. |

Use **help** to see more commands. Alerts that come due while the computer is off appear when the app runs again.

## Optional AI chat

Run [Ollama for Windows](https://ollama.com/download/windows), open **Settings** and choose **Refresh models**. Junior respects your saved selection. Select a lighter model if responses are slow. **Test response** sends a short sample prompt to the local service. No models download automatically.

Chat sends your question, profile, selected notes, a summary of your list and recent conversation to local Ollama. AI replies are text only. The Talk and Mic controls start listening. Junior has no screen access or general computer control. Built-in commands can open a short list of apps and websites. Web searches open in your browser.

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
