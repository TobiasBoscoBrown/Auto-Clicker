import os
import sys
import winshell
import win32com.client

def get_startup_folder():
    """Get the path to the Windows Startup folder."""
    startup_path = winshell.startup()
    print(f"Startup folder path: {startup_path}")
    return startup_path

def add_to_startup(executable_path=None):
    """
    Create a shortcut to the executable in the Startup folder.
    
    :param executable_path: Full path to the executable. 
                            If None, uses the path of the dist executable.
    :return: True if successful, False otherwise
    """
    try:
        # If no path provided, use the dist executable
        if executable_path is None:
            executable_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), 
                'dist', 
                'AutoClickPro.exe'
            )
        
        print(f"Executable path: {executable_path}")

        # Get the startup folder path
        startup_folder = get_startup_folder()
        
        # Create the shortcut filename
        shortcut_path = os.path.join(startup_folder, "AutoClickPro.lnk")
        print(f"Full shortcut path: {shortcut_path}")
        
        # Ensure we don't create multiple shortcuts
        if os.path.exists(shortcut_path):
            print("Shortcut already exists")
            return True
        
        # Create the shortcut
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = executable_path
        shortcut.WorkingDirectory = os.path.dirname(executable_path)
        
        # Add a flag to prevent auto-restart
        shortcut.Arguments = "--startup"
        
        shortcut.save()
        
        print(f"Successfully added {executable_path} to startup")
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
        
        print("No AutoClickPro startup shortcut found")
        return False
    
    except Exception as e:
        print(f"Error removing from startup: {e}")
        return False

def main():
    """
    Main function to add or remove the application from startup.
    Allows command-line arguments to specify the action.
    """
    if len(sys.argv) > 1:
        if sys.argv[1].lower() == 'remove':
            remove_from_startup()
        elif sys.argv[1].lower() == 'add':
            # If a specific path is provided, use it
            executable_path = sys.argv[2] if len(sys.argv) > 2 else None
            add_to_startup(executable_path)
    else:
        # Default behavior: add dist executable to startup
        add_to_startup()

if __name__ == "__main__":
    main()
