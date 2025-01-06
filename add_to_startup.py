import os
import sys
import winshell
from pathlib import Path

def get_startup_folder():
    """Get the path to the Windows Startup folder."""
    return winshell.startup()

def add_to_startup(executable_path):
    """
    Create a shortcut to the executable in the Startup folder.
    
    :param executable_path: Full path to the executable
    :return: True if successful, False otherwise
    """
    try:
        # Get the startup folder path
        startup_folder = get_startup_folder()
        
        # Create the shortcut filename
        shortcut_path = os.path.join(startup_folder, "AutoClickPro.lnk")
        
        # Create the shortcut
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = executable_path
        shortcut.WorkingDirectory = os.path.dirname(executable_path)
        shortcut.save()
        
        print(f"Added {executable_path} to startup")
        return True
    
    except Exception as e:
        print(f"Error adding to startup: {e}")
        return False

def remove_from_startup():
    """
    Remove the AutoClickPro shortcut from the Startup folder.
    
    :return: True if successful, False otherwise
    """
    try:
        # Get the startup folder path
        startup_folder = get_startup_folder()
        
        # Path to the potential shortcut
        shortcut_path = os.path.join(startup_folder, "AutoClickPro.lnk")
        
        # Remove the shortcut if it exists
        if os.path.exists(shortcut_path):
            os.remove(shortcut_path)
            print("Removed AutoClickPro from startup")
            return True
        else:
            print("AutoClickPro shortcut not found in startup")
            return False
    
    except Exception as e:
        print(f"Error removing from startup: {e}")
        return False

def main():
    # Determine the executable path
    if getattr(sys, 'frozen', False):
        # If the script is run as a compiled executable
        executable_path = sys.executable
    else:
        # If the script is run as a Python script
        executable_path = os.path.abspath(sys.argv[0])
    
    if len(sys.argv) > 1:
        if sys.argv[1] == 'remove':
            remove_from_startup()
        elif sys.argv[1] == 'add':
            add_to_startup(executable_path)
    else:
        print("Usage: python add_to_startup.py [add|remove]")

if __name__ == "__main__":
    main()
