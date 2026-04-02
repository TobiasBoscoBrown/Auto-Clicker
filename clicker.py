import threading
import time
import os
import sys
import gc
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import cv2
import numpy as np
import json
import pyautogui

# Win32 imports — gracefully degrade on non-Windows (for linting / CI)
try:
    import win32api
    import win32con
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

# Use mss for fast screen capture (much faster than pyautogui)
try:
    import mss
    HAS_MSS = True
except ImportError:
    HAS_MSS = False


class TemplateCache:
    """
    Pre-loads and caches template images from disk so we never re-read
    the same PNG twice unless the file changes.
    """

    def __init__(self):
        self._cache = {}  # path -> (mtime, cv2_image)

    def get(self, path: str) -> np.ndarray | None:
        """Return the cached cv2 image, reloading only if the file changed."""
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            self._cache.pop(path, None)
            return None

        cached = self._cache.get(path)
        if cached and cached[0] == mtime:
            return cached[1]

        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            return None
        self._cache[path] = (mtime, img)
        return img

    def evict_missing(self, valid_paths: set[str]):
        """Remove entries whose files no longer exist."""
        stale = [k for k in self._cache if k not in valid_paths]
        for k in stale:
            del self._cache[k]


class AutoClicker:
    """
    Core auto-clicker engine.

    Performance design
    ------------------
    *  One screenshot per scan cycle (via mss or pyautogui).
    *  All template matches run **in parallel** on a ThreadPoolExecutor.
    *  Template images are cached in RAM; only re-read when the file mtime
       changes or a new file appears.
    *  Configurable scan interval, match confidence, and worker count.
    """

    # --- tunables (also settable at runtime) --------------------------------
    DEFAULT_CONFIDENCE = 0.99
    DEFAULT_SCAN_INTERVAL = 0.25        # seconds between full scan cycles
    DEFAULT_INTER_CLICK_DELAY = 0.05    # seconds between individual clicks
    DEFAULT_MAX_WORKERS = 4             # parallel template-match threads
    CONTEXT_DIR_RESCAN_INTERVAL = 5     # seconds between re-listing the dir

    def __init__(self, log_callback):
        self.is_running = False
        self._clicker_thread: threading.Thread | None = None
        self.log = log_callback
        self.screenshots_dir = None
        self.context_windows_dir = None
        self.gui_elements = None

        # Stats
        self.click_count = 0

        # Hotkey state
        self.hotkey_count = 0
        self.last_hotkey_time = time.time()

        # Template cache
        self._template_cache = TemplateCache()

        # Context-window directory listing cache
        self._cached_context_windows: list[str] = []
        self._last_context_scan = 0.0

        # Base directory (frozen exe vs script)
        if getattr(sys, 'frozen', False):
            self.base_dir = Path(sys.executable).parent
        else:
            self.base_dir = Path(__file__).parent

        # Click counts persistence
        self.click_counts_file = self.base_dir / 'click_counts.json'
        self.click_counts = self._load_click_counts()

        # Thread pool for parallel matching
        self._executor: ThreadPoolExecutor | None = None

        # mss instance (created per-thread in _grab_screenshot)
        self._sct_lock = threading.Lock()

        # Emergency-stop hotkey
        try:
            import keyboard
            keyboard.on_press_key("-", self.check_hotkey)
        except Exception:
            pass  # keyboard module may fail without admin on some setups

        # PyAutoGUI failsafe
        pyautogui.FAILSAFE = True

    # --- persistence --------------------------------------------------------

    def _load_click_counts(self) -> dict:
        try:
            if not self.click_counts_file.exists():
                self.click_counts_file.write_text('{}')
                return {}
            with open(self.click_counts_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.log(f"Error loading click counts: {e}")
            return {}

    def _save_click_counts(self):
        try:
            with open(self.click_counts_file, 'w') as f:
                json.dump(self.click_counts, f, indent=4)
        except Exception as e:
            self.log(f"Error saving click counts: {e}")

    # --- GUI helpers --------------------------------------------------------

    def set_gui_elements(self, toggle_button, status_label):
        self.gui_elements = {
            'toggle_button': toggle_button,
            'status_label': status_label,
        }

    def update_gui(self, is_running: bool):
        if self.gui_elements is None:
            return
        if is_running:
            self.gui_elements['status_label'].configure(
                text="Status: Running", text_color="green"
            )
            self.gui_elements['toggle_button'].configure(text="Stop (F6)")
        else:
            self.gui_elements['status_label'].configure(
                text="Status: Stopped", text_color="red"
            )
            self.gui_elements['toggle_button'].configure(text="Start (F6)")

    # --- hotkey emergency stop ----------------------------------------------

    def check_hotkey(self, e):
        current = time.time()
        if current - self.last_hotkey_time > 1.0:
            self.hotkey_count = 0
        self.hotkey_count += 1
        self.last_hotkey_time = current
        if self.hotkey_count >= 3 and self.is_running:
            self.hotkey_count = 0
            self.stop()
            self.update_gui(False)

    # --- context-window directory listing ------------------------------------

    def get_context_windows(self) -> list[str]:
        """Return list of .png paths, re-scanning the directory periodically."""
        now = time.time()
        if now - self._last_context_scan >= self.CONTEXT_DIR_RESCAN_INTERVAL:
            try:
                d = str(self.context_windows_dir)
                if not os.path.isdir(d):
                    self._cached_context_windows = []
                    return []
                cws = [
                    os.path.join(d, f)
                    for f in os.listdir(d)
                    if f.lower().endswith('.png')
                ]
                self._cached_context_windows = cws
                # Evict templates whose files were deleted
                self._template_cache.evict_missing(set(cws))
            except Exception as e:
                self.log(f"Error scanning context windows: {e}")
            self._last_context_scan = now
        return self._cached_context_windows

    # --- fast screen capture ------------------------------------------------

    @staticmethod
    def _grab_screenshot_mss() -> tuple[np.ndarray, int, int]:
        """
        Grab the entire virtual screen using mss (very fast).

        Returns (image, origin_x, origin_y) where origin_x/origin_y are the
        top-left corner of the virtual screen in Windows screen coordinates.
        On multi-monitor setups with monitors to the left/above the primary,
        these can be negative.
        """
        with mss.mss() as sct:
            monitor = sct.monitors[0]  # all monitors combined
            raw = sct.grab(monitor)
            img = np.array(raw, dtype=np.uint8)
            bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            return bgr, monitor["left"], monitor["top"]

    @staticmethod
    def _grab_screenshot_pyautogui() -> tuple[np.ndarray, int, int]:
        """Fallback: grab via pyautogui (slower). Origin is always (0,0)."""
        pil_img = pyautogui.screenshot()
        bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        return bgr, 0, 0

    def _grab_screenshot(self) -> tuple[np.ndarray, int, int]:
        if HAS_MSS:
            return self._grab_screenshot_mss()
        return self._grab_screenshot_pyautogui()

    # --- template matching (runs in worker threads) -------------------------

    def _match_template(
        self, screenshot: np.ndarray, context_path: str
    ) -> tuple[str, tuple[int, int, int, int] | None]:
        """
        Try to find *context_path* inside *screenshot*.

        Returns (context_path, (left, top, w, h)) or (context_path, None).
        This method is safe to call from multiple threads simultaneously
        because it only reads shared immutable data (screenshot array)
        and thread-local template cache reads are guarded by mtime checks.
        """
        template = self._template_cache.get(context_path)
        if template is None:
            return (context_path, None)

        try:
            result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            if max_val >= self.DEFAULT_CONFIDENCE:
                h, w = template.shape[:2]
                return (context_path, (max_loc[0], max_loc[1], w, h))
        except Exception:
            pass
        return (context_path, None)

    # --- click execution ----------------------------------------------------

    @staticmethod
    def _parse_filename(context_path: str):
        """
        Parse offset and click-type from the filename convention:
          <name>_<X>x_<Y>y_<sgl|dbl>.png
        """
        filename = os.path.basename(context_path)
        click_type = "dbl" if "_dbl" in filename else "sgl"
        offset_x = offset_y = 0
        for part in filename.split('_'):
            if part.endswith('x') and part[:-1].lstrip('-').isdigit():
                offset_x = int(part[:-1])
            elif part.endswith('y') and part[:-1].lstrip('-').isdigit():
                offset_y = int(part[:-1])
        return offset_x, offset_y, click_type

    @staticmethod
    def _get_base_name(file_path: str) -> str:
        return os.path.basename(file_path).split('_')[0]

    def _perform_click(
        self,
        context_path: str,
        location: tuple[int, int, int, int],
        screen_origin: tuple[int, int] = (0, 0),
    ):
        """Execute the click described by *context_path* at *location*.

        *location* is in image-local coordinates (from template matching).
        *screen_origin* is the (x, y) of the virtual screen's top-left corner
        in Windows screen coords (can be negative on multi-monitor setups).
        """
        img_left, img_top, _w, _h = location
        offset_x, offset_y, click_type = self._parse_filename(context_path)
        # Translate image coords → Windows screen coords
        click_x = screen_origin[0] + img_left + offset_x
        click_y = screen_origin[1] + img_top + offset_y

        if HAS_WIN32:
            self._win32_click(click_x, click_y, double=(click_type == "dbl"))
        else:
            # Fallback for non-win32 environments
            pyautogui.click(click_x, click_y, clicks=(2 if click_type == "dbl" else 1))

    @staticmethod
    def _win32_click(x: int, y: int, double: bool = False):
        old_pos = win32api.GetCursorPos()
        try:
            win32api.SetCursorPos((x, y))
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            if double:
                time.sleep(0.01)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
        finally:
            win32api.SetCursorPos(old_pos)

    def _update_click_count(self, name: str) -> int:
        self.click_counts[name] = self.click_counts.get(name, 0) + 1
        self._save_click_counts()
        return self.click_counts[name]

    # --- main scan/click loop -----------------------------------------------

    def click_loop(self):
        """
        Main loop — runs on its own thread.

        Each iteration:
          1. Grab a SINGLE screenshot.
          2. Submit ALL template matches to the thread pool in parallel.
          3. Collect results; click any that matched.
        """
        self._executor = ThreadPoolExecutor(
            max_workers=self.DEFAULT_MAX_WORKERS,
            thread_name_prefix="tmpl-match",
        )

        try:
            while self.is_running:
                context_windows = self.get_context_windows()
                if not context_windows:
                    time.sleep(self.DEFAULT_SCAN_INTERVAL)
                    continue

                # 1. Single screenshot for this entire cycle
                try:
                    screenshot, origin_x, origin_y = self._grab_screenshot()
                except Exception as e:
                    self.log(f"Screenshot error: {e}")
                    time.sleep(self.DEFAULT_SCAN_INTERVAL)
                    continue

                # 2. Fan out template matches in parallel
                futures = {
                    self._executor.submit(self._match_template, screenshot, cp): cp
                    for cp in context_windows
                }

                # 3. Collect results and click matches
                for future in as_completed(futures):
                    if not self.is_running:
                        break
                    try:
                        ctx_path, location = future.result(timeout=5)
                    except Exception:
                        continue
                    if location is not None:
                        try:
                            self._perform_click(
                                ctx_path, location,
                                screen_origin=(origin_x, origin_y),
                            )
                            base_name = self._get_base_name(ctx_path)
                            self.click_count += 1
                            self._update_click_count(base_name)
                            self.log(
                                f"Clicked '{base_name}' (total: {self.click_count})"
                            )
                        except Exception as e:
                            self.log(f"Click error: {e}")
                        time.sleep(self.DEFAULT_INTER_CLICK_DELAY)

                # Free the screenshot to avoid holding memory
                del screenshot
                time.sleep(self.DEFAULT_SCAN_INTERVAL)

        except Exception as e:
            self.log(f"Click loop error: {e}")
        finally:
            if self._executor:
                self._executor.shutdown(wait=False, cancel_futures=True)
                self._executor = None
            gc.collect()

    # --- start / stop -------------------------------------------------------

    def start(self, screenshots_dir, context_windows_dir):
        if self.is_running:
            return
        self.screenshots_dir = Path(screenshots_dir)
        self.context_windows_dir = Path(context_windows_dir)
        self.is_running = True
        self._clicker_thread = threading.Thread(
            target=self.click_loop, daemon=True, name="AutoClicker-main"
        )
        self._clicker_thread.start()
        self.update_gui(True)

    def stop(self):
        if not self.is_running:
            return
        self.is_running = False
        if self._clicker_thread:
            try:
                self._clicker_thread.join(timeout=5.0)
                if self._clicker_thread.is_alive():
                    self.log("Warning: clicker thread did not terminate cleanly")
            except Exception as e:
                self.log(f"Error stopping clicker: {e}")
            finally:
                self._clicker_thread = None
                gc.collect()

    def is_active(self) -> bool:
        return self.is_running
