import sys
import os
import tkinter as tk
from PIL import Image
import customtkinter as ctk
from pathlib import Path
import threading
import win32gui
import win32con
import json
import pystray
import keyboard
from screenshot import ContextWindowManager
from clicker import AutoClicker
from settings_window import SettingsWindow
from utils import get_script_dir, ensure_directory, format_timestamp

# Set the appearance mode and color theme
ctk.set_appearance_mode("dark")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

class AutoClickerGUI:
    def __init__(self, root, settings=None):
        # Configure root window
        self.root = root
        self.root.title("AutoClick Pro")
        
        # Store settings
        self.settings = settings or {}
        
        # Flag to prevent multiple minimize dialogs
        self.minimize_dialog_open = False
        
        # Set window icon - use a single reference for both window and tray
        icon_path = get_script_dir() / 'icon.ico'
        self._icon_image = None
        if icon_path.exists():
            try:
                self._icon_image = Image.open(str(icon_path))
                self.root.iconbitmap(str(icon_path))
            except Exception as e:
                print(f"Error loading icon: {e}")
        
        # Configure window geometry
        self.root.geometry("900x900")
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = (screen_width - 900) // 2
        y = (screen_height - 900) // 2
        self.root.geometry(f"900x900+{x}+{y}")
        
        # Set up directories
        self.context_windows_dir = get_script_dir() / 'context_windows'
        ensure_directory(self.context_windows_dir)
        
        # Load settings
        self.settings_path = get_script_dir() / 'settings.json'
        if self.settings_path.exists():
            with open(self.settings_path, 'r', encoding='utf-8') as f:
                self.settings = json.load(f)
        else:
            self.settings = {
                "minimize_preference": "taskbar",
                "ask_preference": True,
                "hotkeys": {
                    'capture': '<Control-Shift-bar>',
                    'start': '<Control-Shift-braceleft>',
                    'stop': '<Control-Shift-braceright>'
                }
            }
            with open(self.settings_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=4)
        
        # Create main frame
        self.main_frame = ctk.CTkFrame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Create title frame
        self.create_title_frame()
        
        # Create instructions section
        self.create_instructions()
        
        # Create control buttons
        self.create_controls()
        
        # Create status section
        self.create_status()
        
        # Create log section
        self.create_log()
        
        # Initialize managers
        self.setup_managers()
        
        # Configure minimize behavior
        self.root.bind("<Unmap>", self.handle_minimize)
        
        # Configure window close behavior
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Initialize system tray
        self.icon = None
        self.setup_system_tray()
        if self.icon:
            import threading
            self.tray_thread = threading.Thread(target=self._run_tray_icon, daemon=True)
            self.tray_thread.start()
            self.icon.visible = False
        
        # Setup keyboard bindings
        self.setup_global_hotkeys()
    
    def create_title_frame(self):
        """Create the title frame with app name."""
        title_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        title_frame.pack(fill="x", padx=10, pady=(10, 0))

        # App title
        title_label = ctk.CTkLabel(
            title_frame,
            text="AutoClick Pro",
            font=("Segoe UI", 24, "bold")
        )
        title_label.pack(side="left", padx=5)

        # Settings button with emoji
        settings_button = ctk.CTkButton(
            title_frame,
            text="⚙️",
            width=30,
            height=30,
            command=self.open_settings,
            font=("Segoe UI", 16)
        )
        settings_button.pack(side="right", padx=5)

    def create_instructions(self):
        """Create instructions section with modern styling."""
        instructions_frame = ctk.CTkFrame(self.main_frame)
        instructions_frame.pack(fill=tk.X, pady=10)
        
        instructions = [
            "1. Capture Context: Select precise screen area",
            "2. Define Click Points: Choose exact click locations",
            "3. Start/Stop: Control auto-clicking with ease",
        ]
        
        for instruction in instructions:
            label = ctk.CTkLabel(
                instructions_frame, 
                text=instruction, 
                font=("Segoe UI", 14)
            )
            label.pack(anchor='w', padx=10, pady=2)

    def create_controls(self):
        """Create modern control buttons."""
        controls_frame = ctk.CTkFrame(self.main_frame)
        controls_frame.pack(fill=tk.X, pady=10)
        
        buttons = [
            ("Capture Context Window", self.take_screenshot),
            ("Start", self.toggle_clicking),
            ("Open Folder", self.open_context_windows_folder)
        ]
        
        button_frame = ctk.CTkFrame(controls_frame)
        button_frame.pack(padx=5, pady=5)
        
        for text, command in buttons:
            btn = ctk.CTkButton(
                button_frame, 
                text=text, 
                command=command,
                corner_radius=10
            )
            btn.pack(side=tk.LEFT, padx=5)
            
            if text == "Start":
                self.toggle_button = btn

    def create_status(self):
        """Create status section with modern styling."""
        status_frame = ctk.CTkFrame(self.main_frame)
        status_frame.pack(fill=tk.X, pady=10)
        
        self.status_label = ctk.CTkLabel(
            status_frame, 
            text="Status: Stopped", 
            font=("Segoe UI", 14)
        )
        self.status_label.pack(padx=5, pady=5)

    def create_log(self):
        """Create log section with modern styling."""
        log_frame = ctk.CTkFrame(self.main_frame)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.log_text = ctk.CTkTextbox(
            log_frame, 
            height=200,
            font=("Consolas", 12),
            state="disabled"  # Make the textbox read-only
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def setup_managers(self):
        """Initialize context window and clicker managers."""
        self.context_window_manager = ContextWindowManager(
            self.root, 
            self.context_windows_dir, 
            self.log
        )
        self.clicker = AutoClicker(self.log)
        self.clicker.set_gui_elements(self.toggle_button, self.status_label)

    def on_closing(self):
        """Handle window closing — stop clicker, clean up tray, then exit."""
        try:
            self.stop_clicking()
        except Exception:
            pass
        try:
            if self.icon:
                self.icon.stop()
                self.icon = None
        except Exception:
            pass
        try:
            import keyboard
            keyboard.unhook_all()
        except Exception:
            pass
        self.root.quit()

    def quit_app(self, icon=None, item=None):
        """Exit the application from the system tray menu."""
        try:
            if icon:
                icon.stop()
        except Exception:
            pass
        self.root.after(0, self.on_closing)

    def take_screenshot(self):
        """Initiate area screenshot process."""
        self.context_window_manager.take_area_context_window()

    def toggle_clicking(self):
        """Toggle clicking state - only used by the button."""
        if not self.clicker.is_running:
            self.start_clicking()
        else:
            self.stop_clicking()

    def start_clicking(self):
        """Start the auto clicker if it's not already running."""
        if not self.clicker.is_running:
            self.clicker.start(self.context_windows_dir, self.context_windows_dir)
            self.toggle_button.configure(text="Stop")
            self.status_label.configure(text="Status: Running", text_color="green")
    
    def stop_clicking(self):
        """Stop the auto clicker if it's running."""
        if self.clicker.is_running:
            self.clicker.stop()
            self.toggle_button.configure(text="Start")
            self.status_label.configure(text="Status: Stopped", text_color="red")

    def open_context_windows_folder(self):
        """Open the context windows folder in file explorer."""
        try:
            os.startfile(str(self.context_windows_dir))
            self.log("Opened context windows folder")
        except Exception as e:
            self.log(f"Error opening folder: {e}")

    def log(self, message):
        """Add a message to the activity log with a modern timestamp."""
        timestamp = format_timestamp()
        formatted_message = f"[{timestamp}] {message}\n"
        
        # Enable the textbox to insert text
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, formatted_message)
        self.log_text.see(tk.END)  # Scroll to the bottom
        
        # Disable the textbox again to prevent user editing
        self.log_text.configure(state="disabled")

    def setup_system_tray(self):
        """Set up the system tray icon and menu."""
        try:
            # Reuse the already loaded icon image
            if self._icon_image:
                self.icon = pystray.Icon(
                    "AutoClick Pro",
                    self._icon_image,
                    menu=pystray.Menu(
                        pystray.MenuItem("Show", self.show_window),
                        pystray.MenuItem("Exit", self.quit_app)
                    )
                )
            else:
                print("Warning: System tray icon not loaded - icon image not available")
        except Exception as e:
            print(f"Error setting up system tray: {e}")
            self.icon = None
            
    def _run_tray_icon(self):
        """Run the tray icon in a separate thread with error handling."""
        try:
            self.icon.run()
        except Exception as e:
            print(f"Error in tray icon thread: {e}")
            self.icon = None
            
    def minimize_to_tray(self, event=None):
        """Minimize the window to system tray."""
        try:
            if self.icon is None:
                self.setup_system_tray()

            if self.icon is not None:
                self.root.withdraw()
                # Ensure tray icon thread is running
                if not hasattr(self, 'tray_thread') or not self.tray_thread.is_alive():
                    self.tray_thread = threading.Thread(
                        target=self._run_tray_icon, daemon=True
                    )
                    self.tray_thread.start()
                # Make sure it's visible
                try:
                    self.icon.visible = True
                except Exception:
                    pass
            else:
                self.root.iconify()
        except Exception as e:
            print(f"Error minimizing to tray: {e}")
            self.root.iconify()

    def restore_window(self, icon=None, item=None):
        """Restore the main window."""
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            # Just hide the tray icon, don't destroy it
            if self.icon:
                try:
                    self.icon.visible = False
                except Exception:
                    pass
        except Exception as e:
            print(f"Error restoring window: {e}")
            
    def minimize_to_taskbar(self):
        """Minimize the window to the taskbar."""
        try:
            self.root.iconify()
        except Exception as e:
            print(f"Error minimizing to taskbar: {e}")

    def handle_minimize(self, event):
        """Handle the minimize action."""
        if self.minimize_dialog_open:
            return
            
        # Only handle if we're actually minimizing
        if event.widget != self.root or self.root.state() != 'iconic':
            return
            
        if self.settings.get('ask_preference', True):
            self.show_minimize_dialog()
        else:
            # Use saved preference
            preference = self.settings.get('minimize_preference')
            if preference == 'tray':
                self.minimize_to_tray()
            else:
                self.minimize_to_taskbar()

    def show_minimize_dialog(self):
        """Show the minimize preference dialog."""
        self.minimize_dialog_open = True
        
        minimize_dialog = ctk.CTkToplevel(self.root)
        minimize_dialog.title("Minimize Options")
        minimize_dialog.geometry("400x300")
        minimize_dialog.attributes('-topmost', True)
        
        # Set dialog icon
        icon_path = get_script_dir() / 'icon.ico'
        if icon_path.exists():
            minimize_dialog.iconbitmap(str(icon_path))
        
        label = ctk.CTkLabel(
            minimize_dialog, 
            text="How would you like to minimize the application?", 
            font=("Segoe UI", 16, "bold")
        )
        label.pack(pady=(30, 20))
        
        def set_minimize_preference(preference):
            if remember_var.get():
                self.settings['minimize_preference'] = preference
                self.settings['ask_preference'] = False
                self.save_settings()
            
            minimize_dialog.destroy()
            self.minimize_dialog_open = False
            
            if preference == 'tray':
                self.minimize_to_tray()
            else:
                self.minimize_to_taskbar()
        
        def on_dialog_close():
            """Handle dialog close button."""
            minimize_dialog.destroy()
            self.minimize_dialog_open = False
            # Don't minimize if dialog is closed
            self.root.deiconify()
        
        tray_button = ctk.CTkButton(
            minimize_dialog, 
            text="Minimize to System Tray", 
            command=lambda: set_minimize_preference('tray'),
            corner_radius=10,
            font=("Segoe UI", 14)
        )
        tray_button.pack(pady=10)
        
        taskbar_button = ctk.CTkButton(
            minimize_dialog, 
            text="Minimize to Taskbar", 
            command=lambda: set_minimize_preference('taskbar'),
            corner_radius=10,
            font=("Segoe UI", 14)
        )
        taskbar_button.pack(pady=10)
        
        # Always remember checkbox
        remember_var = tk.BooleanVar(value=False)
        remember_check = ctk.CTkCheckBox(
            minimize_dialog, 
            text="Always use this option", 
            variable=remember_var,
            font=("Segoe UI", 12)
        )
        remember_check.pack(pady=20)
        
        minimize_dialog.focus_force()
        minimize_dialog.grab_set()
        
        # Handle dialog close button
        minimize_dialog.protocol("WM_DELETE_WINDOW", on_dialog_close)

    def save_settings(self, settings=None):
        """Save the current settings."""
        if settings is not None:
            self.settings = settings
        with open(self.settings_path, 'w', encoding='utf-8') as f:
            json.dump(self.settings, f, indent=4)
        self.update_hotkeys()

    def open_settings(self):
        """Open the settings window."""
        if not hasattr(self, 'settings_window') or not self.settings_window.winfo_exists():
            self.settings_window = SettingsWindow(self.root, self.settings, self.save_settings)
            self.settings_window.focus_force()

    def setup_global_hotkeys(self):
        """Setup global keyboard hotkeys that work even when window is not focused."""
        # Get hotkeys from settings with defaults
        default_hotkeys = {
            'capture': '<Control-Shift-bar>',
            'start': '<Control-Shift-braceleft>',
            'stop': '<Control-Shift-braceright>'
        }
        self.hotkeys = self.settings.get('hotkeys', default_hotkeys)
        
        # Convert Tkinter format to keyboard format
        for action, hotkey in self.hotkeys.items():
            # Convert <Control-Shift-X> format to ctrl+shift+x format
            key = hotkey.replace('<', '').replace('>', '').replace('-', '+').lower()
            
            if action == 'capture':
                keyboard.add_hotkey(key, self.take_screenshot)
            elif action == 'start':
                keyboard.add_hotkey(key, self.start_clicking)
            elif action == 'stop':
                keyboard.add_hotkey(key, self.stop_clicking)

    def update_hotkeys(self):
        """Update hotkeys when settings change."""
        try:
            # Remove all existing hotkeys
            keyboard.unhook_all()
            # Setup new hotkeys
            self.setup_global_hotkeys()
        except Exception as e:
            print(f"Error updating hotkeys: {e}")

    def show_window(self, icon=None, item=None):
        """Show the main window from the system tray."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        # Hide tray icon but keep it alive for future minimize-to-tray
        if self.icon:
            try:
                self.icon.visible = False
            except Exception:
                pass
