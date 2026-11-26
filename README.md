# Pomodoro Pro: Ultimate Productivity & Focus Timer 🍅

![Pomodoro App Banner](https://img.shields.io/badge/App-Pomodoro%20Pro-red?style=for-the-badge&logo=clock)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011%20(64--bit)-0078D6?style=for-the-badge&logo=windows)
![Python Version](https://img.shields.io/badge/Python-3.8%2B%20(Recommended%203.11)-blue?style=for-the-badge&logo=python)
![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-brightgreen?style=for-the-badge)

**Pomodoro Pro** is a desktop productivity application built with Python and CustomTkinter for **Windows 10 / 11 (64-bit)**. It helps you stay focused using the Pomodoro Technique, manage prioritized tasks with gamified XP, track analytics, and block distracting websites during focus sessions.

## 🚀 Key Features

* **Customizable Pomodoro Flow**: Configure focus time (25 min default), short break (5 min), long break (15 min), cycles before long break, and **Auto-Start Break** mode. Includes a draggable floating Mini-Widget.
* **Classic Looping Alarm & Lo-Fi Audio**: Built-in classic twin-bell `"TRRRRING!"` alarm (`alarm.wav`) that rings continuously until you click **OK**, plus optional custom alarm (`MP3`/`WAV`) and Lo-Fi background music player (`pygame`).
* **Session State Persistence**: Automatically saves your active cycle, mode, and selected task in SQLite so you can resume where you left off.
* **Non-Blocking Focus Blocker**: Scans active browser windows (`Chrome`, `Edge`, `Firefox`, `Brave`, `Yandex`, `Opera`, `Vivaldi`) in a background thread via `uiautomation` and closes blocked distraction tabs (`Ctrl + W`) without freezing or flickering the UI.
* **Task Management (To-Do) & Gamification**: Add, edit, delete, prioritize (`High`/`Medium`/`Low`), and tag tasks. Earn XP and level up as you complete focus sessions and tasks.
* **Multi-Language & Theme Support**: Localized in **Uzbek (UZ)**, **Russian (RU)**, and **English (EN)**, with `System`, `Dark`, `Light`, and `AMOLED` themes plus adjustable UI font size (`10px`–`24px`).
* **Analytics & CSV Export**: Visualizes 7-day trends, tag distributions, best working hours, activity calendar heatmap, achievement badges, and exports full session history to UTF-8 CSV.
* **Security & Logging**: Passwords hashed with salted `PBKDF2-HMAC-SHA256`, sanitized `session.json`, and size-bounded `RotatingFileHandler` logs (`2 MB x 3`).

## 🛠️ Technology Stack

* **Language**: Python 3.8+ (built & verified on Python 3.11.9)
* **GUI Framework**: [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)
* **Database**: SQLite3 (`data/pomodoro.db`)
* **Audio & Notifications**: `pygame`, `winotify`
* **Distraction Blocking**: `uiautomation`, `pygetwindow`, `ctypes` (Win32 API), `pyautogui`
* **Data Visualization**: `matplotlib`, `tkcalendar`

## ⚙️ Installation & Setup (From Source)

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Valijon21/Pomodoro_app_pc.git
   cd Pomodoro_app_pc
   ```

2. **Create a Virtual Environment** (Recommended):
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```

3. **Install Dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

4. **Run the Application**:
   ```powershell
   python main.py
   ```

## 📦 Building Windows Executable (`.exe`)

Install PyInstaller in your virtual environment and build using the provided spec file:
```powershell
pip install pyinstaller
pyinstaller --clean --noconfirm PomodoroPro.spec
```
The runnable package will be created in `dist\PomodoroPro\PomodoroPro.exe`. Writable user data (`data/pomodoro.db`, `data/settings.json`, `data/session.json`) and `pomodoro.log` are stored next to the executable (or in `%LOCALAPPDATA%\PomodoroPro` if placed in a read-only folder).

## 🧪 Running Tests

Run the full unit and integration test suite:
```powershell
python -m unittest discover -s tests -v
```

## 📂 Project Structure

```text
Pomodoro_app_pc/
├── main.py                         # Application entry point & main shell
├── config.py                       # Runtime paths, settings loader, i18n, rotating logger
├── database.py                     # SQLite schema, PBKDF2 auth, tasks & analytics queries
├── PomodoroPro.spec                # PyInstaller build specification
├── requirements.txt                # Python dependencies
├── assets/
│   ├── icons/                      # Application icon (app.ico)
│   └── sounds/                     # Lo-Fi background track & classic alarm.wav
├── controllers/
│   ├── audio_player.py             # Lo-Fi & looping alarm controller
│   └── blocker.py                  # Domain/keyword extraction for focus blocker
├── views/
│   ├── login_view.py               # Authentication screen
│   ├── timer_view.py               # Core Pomodoro timer, mini-widget & blocker thread
│   ├── tasks_view.py               # Task CRUD & prioritization
│   ├── stats_view.py               # Charts, calendar heatmap & CSV export
│   └── settings_view.py            # Preferences, audio pickers & validation
├── data/
│   ├── translations.json           # UZ, RU, EN UI strings
│   └── quotes.json                 # Motivational quotes
└── tests/                          # Unit & view integration tests
```

---
**Developer**: Valijon Ergashev
