import os
from datetime import datetime
from pathlib import Path
import sys

def get_script_dir():
    """Get the directory where the script is located."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).parent

def ensure_directory(directory):
    """Ensure a directory exists, create it if it doesn't."""
    os.makedirs(directory, exist_ok=True)

def format_timestamp(format="%H:%M:%S"):
    """Get current timestamp in specified format."""
    return datetime.now().strftime(format)

def format_filename_timestamp():
    """Get timestamp formatted for filenames."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")
