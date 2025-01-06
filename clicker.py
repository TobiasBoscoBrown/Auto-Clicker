import threading
import time
import pyautogui
import keyboard
import os
import sys
import gc
from pathlib import Path
import cv2
import numpy as np
import json
import win32api
import win32con

class AutoClicker:
    def __init__(self, log_callback):
        self.is_running = False
        self.clicker_thread = None
        self.log = log_callback
        self.screenshots_dir = None
        self.hotkey_count = 0
        self.last_hotkey_time = time.time()
        self.gui_elements = None
        self.context_windows_dir = None
        self.click_count = 0
        self._cached_context_windows = []
        self._last_context_scan = 0
        self._context_scan_interval = 5  # Scan for new context windows every 5 seconds
        
        # Get the directory of the executable or script
        if getattr(sys, 'frozen', False):
            self.base_dir = Path(sys.executable).parent
        else:
            self.base_dir = Path(__file__).parent
        
        # Set up the click counts file in the same directory
        self.click_counts_file = self.base_dir / 'click_counts.json'
        self.click_counts = self._load_click_counts()
        
        # Set up hotkey
        keyboard.on_press_key("-", self.check_hotkey)
        
        # Configure PyAutoGUI
        pyautogui.FAILSAFE = True

    def _load_click_counts(self):
        """Load click counts from JSON file, create if doesn't exist."""
        try:
            if not self.click_counts_file.exists():
                # Create new file with empty dict if it doesn't exist
                self.click_counts_file.write_text('{}')
                return {}
            
            with open(self.click_counts_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.log(f"Error loading click counts: {e}")
            return {}

    def _save_click_counts(self):
        """Save click counts to JSON file."""
        with open(self.click_counts_file, 'w') as f:
            json.dump(self.click_counts, f, indent=4)

    def _get_base_name(self, file_path):
        """Extract the base name without coordinates and click type."""
        filename = os.path.basename(file_path)
        # Split by underscore and take the first part (the user-given name)
        return filename.split('_')[0]

    def _update_click_count(self, name):
        """Update click count for a given context window."""
        self.click_counts[name] = self.click_counts.get(name, 0) + 1
        self._save_click_counts()
        return self.click_counts[name]

    def set_gui_elements(self, toggle_button, status_label):
        """Set GUI elements for updating."""
        self.gui_elements = {
            'toggle_button': toggle_button,
            'status_label': status_label
        }

    def update_gui(self, is_running):
        """Update GUI elements to reflect current state."""
        if is_running:
            self.gui_elements['status_label'].configure(
                text="Status: Running",
                text_color="green"  # Use text_color instead of foreground
            )
            self.gui_elements['toggle_button'].configure(text="Stop (F6)")
        else:
            self.gui_elements['status_label'].configure(
                text="Status: Stopped",
                text_color="red"  # Use text_color instead of foreground
            )
            self.gui_elements['toggle_button'].configure(text="Start (F6)")

    def check_hotkey(self, e):
        """Handle hotkey press for stopping the clicker."""
        current_time = time.time()
        if current_time - self.last_hotkey_time > 1.0:
            self.hotkey_count = 0

        self.hotkey_count += 1
        self.last_hotkey_time = current_time

        if self.hotkey_count >= 3:
            self.hotkey_count = 0
            if self.is_running:
                self.stop()
                self.update_gui(False)

    def get_context_windows(self):
        """Get list of context window image paths with caching."""
        current_time = time.time()
        
        # Only rescan directory if enough time has passed
        if current_time - self._last_context_scan >= self._context_scan_interval:
            try:
                if not os.path.exists(self.context_windows_dir):
                    self.log(f"Context windows directory not found: {self.context_windows_dir}")
                    self._cached_context_windows = []
                    return []
                
                # Get all PNG files in the directory
                context_windows = []
                for file in os.listdir(self.context_windows_dir):
                    if file.endswith('.png'):
                        full_path = os.path.join(self.context_windows_dir, file)
                        if os.path.exists(full_path):
                            context_windows.append(full_path)
                
                if not context_windows:
                    self.log("No context window images found")
                
                self._cached_context_windows = context_windows
                self._last_context_scan = current_time
                
            except Exception as e:
                self.log(f"Error getting context windows: {str(e)}")
                return []
        
        return self._cached_context_windows
            
    def find_context_window(self, context_path):
        """Find a context window on screen using the screenshot."""
        try:
            # Ensure the image file exists
            if not os.path.exists(context_path):
                return None
            
            # Use pyautogui to find the image on screen with high confidence
            # Force garbage collection after screenshot to prevent memory leaks
            location = pyautogui.locateOnScreen(context_path, confidence=0.99)
            gc.collect()
            return location
            
        except Exception as e:
            return None

    def perform_click(self, context_path, x, y):
        """Perform a click action at the specified coordinates."""
        try:
            # Extract click type and coordinates from filename
            filename = os.path.basename(context_path)
            
            # Find the image on screen first
            location = self.find_context_window(context_path)
            if not location:
                return False  # Return False to indicate click wasn't performed
            
            # Extract click parameters only if image was found
            click_type = "sgl"  # default to single click
            offset_x = 0
            offset_y = 0
            
            if "_dbl" in filename:
                click_type = "dbl"
            
            # Parse coordinates from filename
            parts = filename.split('_')
            for part in parts:
                if part.endswith('x'):
                    offset_x = int(part[:-1])
                elif part.endswith('y'):
                    offset_y = int(part[:-1])
            
            # Calculate absolute click position relative to found image
            click_x = location.left + offset_x
            click_y = location.top + offset_y
            
            # Perform click using Windows API
            self._perform_win32_click(click_x, click_y, double_click=(click_type == "dbl"))
            
            return True  # Return True to indicate successful click
            
        except Exception as e:
            return False

    def _perform_win32_click(self, x, y, double_click=False):
        """Perform an instantaneous click using win32api."""
        # Save current cursor position
        old_pos = win32api.GetCursorPos()
        
        try:
            # Move cursor instantly
            win32api.SetCursorPos((x, y))
            
            # Perform click(s)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            
            if double_click:
                # Small delay between clicks for double-click
                time.sleep(0.01)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
            
        finally:
            # Always restore cursor position
            win32api.SetCursorPos(old_pos)

    def click_loop(self):
        """Main clicking loop."""
        while self.is_running:
            for context_path in self.get_context_windows():
                if not self.is_running:
                    break
                
                # Only log and increment counter if click was successful
                if self.perform_click(context_path, 0, 0):
                    base_name = self._get_base_name(context_path)
                    self.click_count += 1
                    self.log(f"Clicked '{base_name}' (total clicks: {self.click_count})")
                
                time.sleep(0.1)  # Small delay between clicks
            
            time.sleep(0.1)  # Small delay between iterations

    def start(self, screenshots_dir, context_windows_dir):
        """Start the auto-clicker with the given screenshots directory."""
        self.screenshots_dir = Path(screenshots_dir)
        self.context_windows_dir = Path(context_windows_dir)
        self.is_running = True
        self.clicker_thread = threading.Thread(target=self.click_loop)
        self.clicker_thread.daemon = True
        self.clicker_thread.start()
        self.update_gui(True)

    def stop(self):
        """Stop the auto-clicking process."""
        if not self.is_running:
            return
            
        self.is_running = False
        if self.clicker_thread:
            try:
                # Give thread more time to finish cleanly
                self.clicker_thread.join(timeout=5.0)
                if self.clicker_thread.is_alive():
                    self.log("Warning: Clicker thread did not terminate cleanly")
            except Exception as e:
                self.log(f"Error stopping clicker thread: {str(e)}")
            finally:
                self.clicker_thread = None
                gc.collect()  # Force garbage collection after thread cleanup

    def is_active(self):
        """Check if the clicker is currently running."""
        return self.is_running
