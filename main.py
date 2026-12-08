"""GUI entry point; retain diagnostic information even when launched by pythonw."""
if __name__ == "__main__":
    try:
        from deepfakedad.gui import App
        App().mainloop()
    except Exception:
        import os
        import traceback
        from pathlib import Path
        path = Path(os.environ.get("DEEPFAKEDAD_HOME", str(Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DeepfakeDAD"))) / "last_error.log"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        try:
            from tkinter import Tk, messagebox
            root = Tk(); root.withdraw()
            messagebox.showerror("DeepfakeDAD", f"The application could not start. Run DeepfakeDAD Setup to repair it.\n\nError log: {path}", parent=root)
            root.destroy()
        except Exception:
            if os.name == "nt":
                import ctypes
                ctypes.windll.user32.MessageBoxW(None, f"The application could not start. Run Setup to repair it.\n\nError log: {path}", "DeepfakeDAD", 0x10)
        raise
