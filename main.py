import sys
import os
import traceback
import json
import customtkinter as ctk
from gui import AutoClickerGUI
from pathlib import Path

def get_script_dir():
    return Path(os.path.dirname(os.path.abspath(__file__)))

def load_settings():
    """Load settings from settings.json."""
    settings_path = get_script_dir() / 'settings.json'
    try:
        with open(settings_path, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        # Default settings if file not found or invalid
        return {
            "minimize_preference": "tray",
            "ask_preference": False,
            "start_on_launch": False,
            "hotkeys": {
                "capture": "<Control-Shift-bar>",
                "start": "<Control-Shift-braceleft>",
                "stop": "<Control-Shift-braceright>"
            }
        }

def main():
    """Main entry point for the AutoClick Pro application."""
    try:
        # Ensure the script directory is in the Python path
        script_dir = get_script_dir()
        sys.path.insert(0, script_dir)

        # Initialize CustomTkinter
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        # Create root window
        root = ctk.CTk()
        
        # Set window icon
        icon_path = script_dir / 'icon.ico'
        if icon_path.exists():
            root.iconbitmap(str(icon_path))
            # Set taskbar icon
            try:
                import ctypes
                myappid = 'autoclickpro.main.1.0'  # arbitrary string
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
            except Exception as e:
                print(f"Error setting taskbar icon: {e}")
        
        # Load settings
        settings = load_settings()
        
        # Create the application
        app = AutoClickerGUI(root)
        
        # Check if autoclicker should start automatically
        if settings.get('start_on_launch', False):
            app.start_clicking()
        
        # Start the main event loop
        root.mainloop()

    except Exception as e:
        # Log any unexpected errors
        error_log_path = os.path.join(script_dir, 'error_log.txt')
        with open(error_log_path, 'a') as error_file:
            error_file.write(f"Unexpected error: {str(e)}\n")
            traceback.print_exc(file=error_file)
        
        # Show an error message to the user
        import tkinter.messagebox as messagebox
        messagebox.showerror("Application Error", 
                             f"An unexpected error occurred:\n{str(e)}\n\n"
                             "Please check the error_log.txt file for details.")

if __name__ == "__main__":
    main()
