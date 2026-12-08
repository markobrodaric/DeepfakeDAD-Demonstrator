"""Resolve and open analysis folders without assuming the shell can locate them."""
import os
from pathlib import Path
import subprocess
import sys


def result_folder(directory):
    """Return an existing absolute directory; never create a missing result."""
    path = Path(directory).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise NotADirectoryError(f"Not a results folder: {path}")
    return path


def open_folder(directory):
    """Open a verified folder using the native file manager.

    Explorer receives the absolute native path as one argument, including
    paths containing spaces. Its process exit status is not a reliable
    indication of whether a window has opened (Explorer may reuse a window).
    """
    path = result_folder(directory)
    if sys.platform == "win32":
        # Avoid the shell's implicit file association for a directory.
        try:
            subprocess.Popen(["explorer.exe", os.path.normpath(str(path))])
        except OSError:
            # Some restricted Windows environments do not resolve explorer.exe.
            os.startfile(os.path.normpath(str(path)), "explore")
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
    return path
