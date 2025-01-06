import customtkinter as ctk
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

def get_script_dir():
    return Path(__file__).parent

class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, parent, settings, save_settings):
        super().__init__(parent)
        
        self.settings = settings
        self.save_settings = save_settings
        
        self.title("Settings")
        self.geometry("400x600")  # Made taller for hotkey section
        
        # Set window icon
        icon_path = get_script_dir() / 'icon.ico'
        if icon_path.exists():
            self.iconbitmap(str(icon_path))
        
        # Create main frame with scrollbar
        self.main_frame = ctk.CTkScrollableFrame(self)
        self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title
        title_label = ctk.CTkLabel(
            self.main_frame, 
            text="Settings", 
            font=("Segoe UI", 24, "bold")
        )
        title_label.pack(pady=(0, 20))
        
        # Create sections
        self.create_minimize_section()
        self.create_hotkeys_section()
        self.create_startup_section()
        
        # Save button
        self.save_button = ctk.CTkButton(
            self,  # Attach to window instead of scrollable frame
            text="Save Settings",
            command=self.save_and_close,
            font=("Segoe UI", 14),
            corner_radius=10
        )
        self.save_button.pack(pady=20, side="bottom")
        
        # Bind Enter key to save
        self.bind('<Return>', lambda e: self.save_and_close())
        
        # Focus and grab
        self.focus_force()
        self.grab_set()

    def create_minimize_section(self):
        """Create the minimize preferences section."""
        minimize_frame = ctk.CTkFrame(self.main_frame)
        minimize_frame.pack(fill="x", padx=10, pady=10)
        
        minimize_label = ctk.CTkLabel(
            minimize_frame,
            text="Minimize Behavior",
            font=("Segoe UI", 16, "bold")
        )
        minimize_label.pack(pady=(10, 5), anchor="w")
        
        # Minimize to tray radio buttons
        self.minimize_var = tk.StringVar(value=self.settings.get("minimize_preference", "tray"))
        
        tray_radio = ctk.CTkRadioButton(
            minimize_frame, 
            text="Minimize to System Tray", 
            variable=self.minimize_var, 
            value="tray"
        )
        tray_radio.pack(pady=5, anchor="w")
        
        taskbar_radio = ctk.CTkRadioButton(
            minimize_frame, 
            text="Minimize to Taskbar", 
            variable=self.minimize_var, 
            value="taskbar"
        )
        taskbar_radio.pack(pady=5, anchor="w")
        
        # Start on Launch Section
        start_on_launch_label = ctk.CTkLabel(
            minimize_frame, 
            text="Startup Options", 
            font=("Segoe UI", 16, "bold")
        )
        start_on_launch_label.pack(pady=(10, 5), anchor="w")
        
        self.start_on_launch_var = tk.BooleanVar(value=self.settings.get("start_on_launch", False))
        
        start_on_launch_checkbox = ctk.CTkCheckBox(
            minimize_frame, 
            text="Start Autoclicker on System Launch", 
            variable=self.start_on_launch_var,
            command=self.toggle_startup
        )
        start_on_launch_checkbox.pack(pady=5, anchor="w")
        
        # Startup help text
        startup_help_text = ctk.CTkLabel(
            minimize_frame,
            text="Note: This will add AutoClick Pro to Windows startup programs",
            font=("Segoe UI", 10),
            text_color="gray"
        )
        startup_help_text.pack(pady=(0, 10), anchor="w")

        # Ask preference checkbox
        self.ask_pref_var = tk.BooleanVar(value=self.settings.get('ask_preference', True))
        self.ask_pref_check = ctk.CTkCheckBox(
            minimize_frame,
            text="Ask where to minimize each time",
            variable=self.ask_pref_var,
            command=self.on_ask_pref_change,
            font=("Segoe UI", 12)
        )
        self.ask_pref_check.pack(pady=5)
        
        # Minimize preference menu
        self.minimize_menu = ctk.CTkOptionMenu(
            minimize_frame,
            values=["taskbar", "tray"],
            variable=self.minimize_var,
            command=self.on_minimize_change,
            font=("Segoe UI", 12),
            state="normal" if not self.ask_pref_var.get() else "disabled"
        )
        self.minimize_menu.pack(pady=5)
        
        # Status label
        self.status_label = ctk.CTkLabel(
            minimize_frame,
            text=self.get_status_text(),
            font=("Segoe UI", 12),
            wraplength=300
        )
        self.status_label.pack(pady=10)
        
    def create_hotkeys_section(self):
        """Create the hotkeys section."""
        hotkeys_frame = ctk.CTkFrame(self.main_frame)
        hotkeys_frame.pack(fill="x", padx=10, pady=10)
        
        hotkeys_label = ctk.CTkLabel(
            hotkeys_frame,
            text="Hotkeys",
            font=("Segoe UI", 16, "bold")
        )
        hotkeys_label.pack(pady=(10, 5))
        
        # Get current hotkeys with defaults
        default_hotkeys = {
            'capture': '<Control-F9>',
            'start': '<Control-F10>',
            'stop': '<Control-F11>'
        }
        current_hotkeys = self.settings.get('hotkeys', default_hotkeys)
        
        # Create entry fields for each hotkey
        self.hotkey_vars = {}
        hotkey_labels = {
            'capture': 'Capture Context Window',
            'start': 'Start Clicker',
            'stop': 'Stop Clicker'
        }
        
        for key, label in hotkey_labels.items():
            frame = ctk.CTkFrame(hotkeys_frame, fg_color="transparent")
            frame.pack(fill="x", pady=5)
            
            label = ctk.CTkLabel(
                frame,
                text=f"{label}:",
                font=("Segoe UI", 12),
                width=150,
                anchor="e"
            )
            label.pack(side="left", padx=(5, 10))
            
            var = tk.StringVar(value=current_hotkeys.get(key, default_hotkeys[key]))
            self.hotkey_vars[key] = var
            
            entry = ctk.CTkEntry(
                frame,
                textvariable=var,
                font=("Segoe UI", 12),
                width=150
            )
            entry.pack(side="left")
            
            # Bind key capture
            entry.bind('<KeyPress>', lambda e, entry=entry, var=var: self.capture_hotkey(e, entry, var))
        
        # Help text
        help_text = ctk.CTkLabel(
            hotkeys_frame,
            text="Click in a field and press the desired key combination.\nExample formats: <Control-F9>, <Shift-A>, <Alt-X>",
            font=("Segoe UI", 10),
            text_color="gray"
        )
        help_text.pack(pady=10)
    
    def create_startup_section(self):
        pass
    
    def capture_hotkey(self, event, entry, var):
        """Capture and format a hotkey combination."""
        if event.keysym in ('Tab', 'Return', 'Escape'):
            return
        
        # Build the key combination
        hotkey = []
        if event.state & 0x4:
            hotkey.append('Control')
        if event.state & 0x1:
            hotkey.append('Shift')
        if event.state & 0x8:
            hotkey.append('Alt')
            
        # Add the key if it's not a modifier
        if event.keysym not in ('Control_L', 'Control_R', 'Shift_L', 'Shift_R', 'Alt_L', 'Alt_R'):
            hotkey.append(event.keysym)
        
        if hotkey:
            # Format the hotkey string
            hotkey_str = '<' + '-'.join(hotkey) + '>'
            var.set(hotkey_str)
            entry.select_clear()
        
        # Prevent default handling
        return "break"
    
    def get_status_text(self):
        """Get the current settings status text."""
        if self.ask_pref_var.get():
            return "You will be asked where to minimize each time"
        else:
            pref = self.minimize_var.get()
            return f"Window will always minimize to {pref}"
    
    def on_minimize_change(self, value):
        """Handle minimize preference change."""
        self.settings['minimize_preference'] = value
        self.save_settings()
        self.status_label.configure(text=self.get_status_text())
        
    def on_ask_pref_change(self):
        """Handle ask preference checkbox change."""
        ask_pref = self.ask_pref_var.get()
        self.settings['ask_preference'] = ask_pref
        self.save_settings()
        
        # Enable/disable minimize menu based on ask preference
        self.minimize_menu.configure(state="normal" if not ask_pref else "disabled")
        
        # Update status text
        self.status_label.configure(text=self.get_status_text())
        self.on_minimize_change(self.minimize_var.get())  # Add this line to update minimize preference when ask preference changes

    def toggle_startup(self):
        """Toggle the application's startup status."""
        import subprocess
        import sys
        
        # Get the path to the add_to_startup.py script
        script_path = os.path.join(get_script_dir(), 'add_to_startup.py')
        executable_path = sys.executable
        
        # Determine the action based on checkbox state
        action = 'add' if self.start_on_launch_var.get() else 'remove'
        
        try:
            # Run the add_to_startup.py script with the appropriate action
            subprocess.run([executable_path, script_path, action], check=True)
        except subprocess.CalledProcessError as e:
            # Show an error message if the startup modification fails
            tk.messagebox.showerror(
                "Startup Error", 
                f"Could not modify startup settings: {e}"
            )
            # Revert the checkbox if the action failed
            self.start_on_launch_var.set(not self.start_on_launch_var.get())

    def save_and_close(self):
        # Save minimize preferences
        self.settings['minimize_preference'] = self.minimize_var.get()
        self.settings['ask_preference'] = self.ask_pref_var.get()
        self.settings['start_on_launch'] = self.start_on_launch_var.get()
        
        # Save hotkeys
        self.settings['hotkeys'] = {
            key: var.get() for key, var in self.hotkey_vars.items()
        }
        
        # Call save_settings method passed from main application
        self.save_settings(self.settings)
        
        # Close the window
        self.destroy()
