# AutoClick Pro

A Windows auto-clicker that matches saved screen regions (context windows) and clicks at predefined positions when they appear on screen.

## How it works

1. **Capture** a screen region ("context window") with a hotkey or the GUI button.
2. **Mark** where you want the click to land inside that region.
3. **Start** the clicker — it continuously scans the screen and clicks whenever a saved context window is found.

## Performance

- Takes a **single screenshot** per scan cycle (via `mss` for speed).
- Matches **all** context-window templates **in parallel** using a `ThreadPoolExecutor`.
- Template images are **cached in RAM** and only reloaded when the file changes.

## Setup

```bash
pip install -r requirements.txt
python main.py
```

## Build (standalone exe)

```bash
pyinstaller AutoClickPro.spec
```

## Startup

AutoClick Pro can add itself to Windows startup on first launch, or you can toggle it in Settings. When launched via the startup shortcut (`--startup` flag), it starts minimized to the system tray with the clicker already running.
