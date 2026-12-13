import os
import sys

def get_base_path():
    """
    Returns the base path for the application.
    When frozen (PyInstaller), it returns the directory of the executable.
    When in development, it returns the project root.
    """
    if getattr(sys, 'frozen', False):
        # Running in a PyInstaller bundle
        # sys._MEIPASS is the path to the internal resource folder
        return getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    
    # In development, go 3 levels up from app/utils/paths.py to reach root
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_uploads_dir():
    """
    Returns the absolute path to the uploads directory.
    """
    path = os.path.join(get_base_path(), "uploads")
    os.makedirs(path, exist_ok=True)
    return path
