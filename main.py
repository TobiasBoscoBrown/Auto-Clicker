import sys
import os
import traceback
import json
import customtkinter as ctk
from gui import AutoClickerGUI
from pathlib import Path
import winshell
import win32com.client

def get_script_dir():
    return Path(os.path.dirname(os.path.abspath(__file__)))

def is_first_launch():
    """Check if this is the first launch of the application."""
    settings_path = get_script_dir() / 'first_launch.json'
    
    # If the file doesn't exist, it's the first launch
    if not settings_path.exists():
        return True
    
    # Read the existing settings
    try:
        with open(settings_path, 'r') as f:
            settings = json.load(f)
            return settings.get('first_launch', True)
    except (FileNotFoundError, json.JSONDecodeError):
        return True

def mark_first_launch():
    """Mark that the first launch has occurred."""
    settings_path = get_script_dir() / 'first_launch.json'
    with open(settings_path, 'w') as f:
        json.dump({"first_launch": False}, f)

def add_to_startup():
    """
    Create a shortcut to the executable in the Startup folder.
    
    :return: True if successful, False otherwise
    """
    try:
        # Determine the executable path
        executable_path = sys.executable
        if getattr(sys, 'frozen', False):
            executable_path = sys.executable
        
        # Get the startup folder path
        startup_folder = winshell.startup()
        
        # Create the shortcut filename
        shortcut_path = os.path.join(startup_folder, "AutoClickPro.lnk")
        
        # Create the shortcut
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = executable_path
        shortcut.WorkingDirectory = os.path.dirname(executable_path)
        shortcut.Arguments = "--startup"
        shortcut.save()
        
        return True
    
    except Exception as e:
        print(f"Error adding to startup: {e}")
        return False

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

        is_startup_launch = len(sys.argv) > 1 and sys.argv[1] == "--startup"

        # If it's the first launch, add to startup
        if is_first_launch():
            add_to_startup()
            mark_first_launch()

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
                myappid = 'AutoClickPro'  # arbitrary string
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
            except Exception as e:
                print(f"Could not set taskbar icon: {e}")

        # Load settings
        settings = load_settings()

        # Create GUI
        app = AutoClickerGUI(root, settings)

        # On startup launch: start minimized and auto-start the clicker
        if is_startup_launch:
            root.withdraw()  # Start hidden (will show in tray)
            app.start_clicking()
            # Minimize to tray after a brief delay so the GUI is fully ready
            root.after(500, app.minimize_to_tray)
        elif settings.get('start_on_launch', False):
            app.start_clicking()

        # Start the application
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
