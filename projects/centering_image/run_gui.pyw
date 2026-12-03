# WARP3/projects/centering_image/run_gui.pyw
# Used by: Andrew, double-click launch from the project folder.
# Uses: gui.py; tkinter for visible startup errors.
# Description: Console-free project GUI launcher.
# User intention: A normal interface that shows what the project is doing.
if __name__ == '__main__':
    try:
        from gui import main
        main()
    except Exception:
        import traceback
        from tkinter import messagebox
        messagebox.showerror('CENTERING IMAGE — startup failed', traceback.format_exc())
