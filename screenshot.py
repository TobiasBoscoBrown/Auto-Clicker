import os
import tkinter as tk
from tkinter import ttk
import win32gui
import win32con
import pyautogui
from PIL import ImageTk
import customtkinter as ctk
from PIL import Image
import win32api
import win32process
import json
from utils import format_filename_timestamp, get_script_dir

# Dark theme colors
DARK_BG_COLOR = "#1A1A2E"  # Deep dark blue-black
DARK_SECONDARY = "#16213E"  # Slightly lighter dark blue
ACCENT_COLOR = "#0F3460"  # Deep blue accent
TEXT_COLOR = "#E94560"  # Vibrant coral-red for text

class ContextWindowManager:
    def __init__(self, root, context_windows_dir, log_callback):
        self.root = root
        self.context_windows_dir = context_windows_dir
        self.log = log_callback
        self.tk_img = None  # Keep only for temporary preview
        self.original_geometry = None  # Store original window state

    def _create_themed_window(self, title, parent=None, themed_content=True):
        """Create a themed window with dark title bar."""
        if themed_content:
            window = ctk.CTkToplevel(parent or self.root)
        else:
            window = tk.Toplevel(parent or self.root)
            
        window.title(title)
        
        # Set window icon
        try:
            window.iconbitmap("assets/icon.ico")
        except:
            pass
            
        if themed_content:
            window.configure(fg_color=("gray92", "gray14"))
            
        return window

    def _hide_all_windows(self):
        """Hide all application windows."""
        import win32process
        try:
            # Hide the main window
            self.root.withdraw()
            
            def enum_windows_callback(hwnd, _):
                try:
                    # Retrieve PID of the window
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if pid == os.getpid():
                        if win32gui.IsWindowVisible(hwnd):
                            win32gui.ShowWindow(hwnd, win32con.SW_HIDE)
                            self.all_windows.append(hwnd)
                except Exception as e:
                    self.log(f"Error hiding window: {e}")
                return True
            
            # Enumerate and hide windows
            win32gui.EnumWindows(enum_windows_callback, None)
        except Exception as e:
            self.log(f"Error in _hide_all_windows: {e}")
            
            # Collect and hide all top-level windows
            def enum_windows_callback(hwnd, _):
                try:
                    # Check if the window belongs to this process
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if pid == os.getpid():
                        # Only hide visible windows
                        if win32gui.IsWindowVisible(hwnd):
                            win32gui.ShowWindow(hwnd, win32con.SW_HIDE)
                            self.all_windows.append(hwnd)
                except Exception:
                    pass
                return True
            
            import win32process
            win32gui.EnumWindows(enum_windows_callback, None)

    def _show_all_windows(self):
        """Restore all previously hidden windows."""
        # Restore main window
        self.root.deiconify()
        
        # Restore all hidden windows
        for hwnd in self.all_windows:
            try:
                win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            except Exception:
                pass
        
        # Clear the list of windows
        self.all_windows.clear()

    def _minimize_to_tray(self):
        """Minimize the entire application to system tray."""
        try:
            # Get the main window handle
            hwnd = win32gui.GetForegroundWindow()
            
            # Minimize the window
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            
            # Optional: Hide the window from taskbar
            win32gui.SetWindowLong(
                hwnd, 
                win32con.GWL_EXSTYLE, 
                win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) | win32con.WS_EX_TOOLWINDOW
            )
        except Exception as e:
            self.log(f"Error minimizing to tray: {e}")

    def _restore_from_tray(self):
        """Restore the application from system tray."""
        try:
            # Get the main window handle
            hwnd = win32gui.GetForegroundWindow()
            
            # Restore the window
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            
            # Remove the hidden from taskbar style
            win32gui.SetWindowLong(
                hwnd, 
                win32con.GWL_EXSTYLE, 
                win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) & ~win32con.WS_EX_TOOLWINDOW
            )
            
            # Bring window to foreground
            win32gui.SetForegroundWindow(hwnd)
        except Exception as e:
            self.log(f"Error restoring from tray: {e}")

    def _block_screenshots(self):
        """Create a full-screen transparent window to block screenshots."""
        try:
            # Destroy any existing blocker
            if self.screenshot_blocker:
                self.screenshot_blocker.destroy()
            
            # Create a top-level window that covers entire screen
            self.screenshot_blocker = tk.Toplevel(self.root)
            self.screenshot_blocker.attributes("-fullscreen", True)
            self.screenshot_blocker.attributes("-topmost", True)
            self.screenshot_blocker.attributes("-alpha", 0.01)  # Nearly invisible
            self.screenshot_blocker.attributes("-transparentcolor", "white")
            
            # Configure to block input and screenshot
            self.screenshot_blocker.wm_attributes("-disabled", True)
            self.screenshot_blocker.configure(bg='white')
            
            # Ensure it stays on top and blocks everything
            self.screenshot_blocker.lift()
            self.screenshot_blocker.focus_force()
        except Exception as e:
            self.log(f"Error creating screenshot blocker: {e}")

    def _remove_screenshot_blocker(self):
        """Remove the screenshot blocking window."""
        try:
            if self.screenshot_blocker:
                self.screenshot_blocker.destroy()
                self.screenshot_blocker = None
        except Exception as e:
            self.log(f"Error removing screenshot blocker: {e}")

    def _minimize_application(self):
        """Completely minimize the entire application."""
        try:
            # Store original window state
            self.original_geometry = self.root.geometry()
            
            # Minimize main window
            self.root.iconify()
            
            # Additional step to ensure it's out of the way
            self.root.withdraw()
        except Exception as e:
            self.log(f"Error minimizing application: {e}")

    def _restore_application(self):
        """Restore the application to its original state."""
        try:
            # Restore window
            self.root.deiconify()
            
            # Restore original geometry if it was saved
            if self.original_geometry:
                self.root.geometry(self.original_geometry)
                self.original_geometry = None
        except Exception as e:
            self.log(f"Error restoring application: {e}")

    def _take_context_window(self):
        """Internal method to handle the context window capture process."""
        # Store current window state
        self.original_geometry = self.root.geometry()
        
        # Create a fullscreen overlay
        overlay = tk.Toplevel(self.root)
        overlay.attributes("-fullscreen", True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", 0.3)
        overlay.config(cursor="cross")
        overlay.lift()
        overlay.configure(bg='black')

        # Hide main window but keep overlay
        self.root.withdraw()

        # Create a canvas that covers the entire overlay
        canvas = tk.Canvas(overlay, highlightthickness=0, bg='black')
        canvas.pack(fill=tk.BOTH, expand=True)

        start_x, start_y = tk.IntVar(), tk.IntVar()
        end_x, end_y = tk.IntVar(), tk.IntVar()
        selection_rect = None

        def on_mouse_down(event):
            nonlocal selection_rect
            start_x.set(event.x)
            start_y.set(event.y)
            selection_rect = canvas.create_rectangle(
                event.x, event.y, event.x, event.y, 
                outline="red",
                width=2
            )

        def on_mouse_move(event):
            if selection_rect:
                canvas.coords(
                    selection_rect, 
                    start_x.get(), start_y.get(), 
                    event.x, event.y
                )

        def on_mouse_up(event):
            nonlocal selection_rect
            end_x.set(event.x)
            end_y.set(event.y)
            
            # Ensure coordinates are in correct order
            x1 = min(start_x.get(), end_x.get())
            y1 = min(start_y.get(), end_y.get())
            x2 = max(start_x.get(), end_x.get())
            y2 = max(start_y.get(), end_y.get())

            # Destroy overlay
            overlay.destroy()

            # Take screenshot of selected region
            try:
                # Take screenshot using simple coordinates
                screenshot = pyautogui.screenshot(region=(x1, y1, x2 - x1, y2 - y1))
                
                # Restore main window first
                self.root.deiconify()
                if self.original_geometry:
                    self.root.geometry(self.original_geometry)
                
                # Create preview window
                preview = tk.Toplevel(self.root)
                preview.title("Click where you want Auto Clicker to click.")
                preview.transient(self.root)
                preview.grab_set()
                
                # Configure window style
                preview.configure(bg=DARK_BG_COLOR)
                
                # Set window icon - use the same icon as the main window
                icon_path = get_script_dir() / 'icon.ico'
                if icon_path.exists():
                    preview.iconbitmap(str(icon_path))
                
                # Center the preview window
                preview.update_idletasks()
                screen_width = preview.winfo_screenwidth()
                screen_height = preview.winfo_screenheight()
                width = min(screenshot.width, screen_width - 100)
                height = min(screenshot.height, screen_height - 100)
                x = (screen_width - width) // 2
                y = (screen_height - height) // 2
                preview.geometry(f"{width}x{height}+{x}+{y}")
                
                # Convert to PhotoImage
                tk_img = ImageTk.PhotoImage(screenshot)
                
                # Create canvas for the image
                preview_canvas = tk.Canvas(
                    preview,
                    width=width,
                    height=height,
                    highlightthickness=0,
                    bg=DARK_BG_COLOR
                )
                preview_canvas.pack(fill=tk.BOTH, expand=True)
                preview_canvas.create_image(width//2, height//2, image=tk_img, anchor="center")
                
                # Keep a reference to prevent garbage collection
                preview.tk_img = tk_img
                
                def on_preview_click(event):
                    click_x = event.x
                    click_y = event.y
                    
                    def on_save(name):
                        context_name = name.strip()
                        if not context_name:
                            self.log("Invalid action name. Please enter a valid name.")
                            return
                        
                        preview.destroy()
                        name_dialog.destroy()
                        
                        click_type = click_type_var.get()
                        filename = f"{context_name}_{click_x}x_{click_y}y_{'dbl' if click_type == 'double' else 'sgl'}.png"
                        context_path = os.path.join(self.context_windows_dir, filename)
                        
                        screenshot.save(context_path)
                        self.log(f"Action saved as {context_path}")
                        self.log(f"Click position set to ({click_x}, {click_y})")
                    
                    def show_name_dialog():
                        # Create themed name dialog
                        name_dialog = tk.Toplevel(preview)
                        name_dialog.title("Configure Click Action")
                        name_dialog.transient(preview)
                        name_dialog.grab_set()
                        name_dialog.withdraw()  # Hide window temporarily
                        
                        # Set fixed size
                        name_dialog.geometry("400x350")
                        name_dialog.resizable(False, False)
                        
                        # Set window icon
                        icon_path = get_script_dir() / 'icon.ico'
                        if icon_path.exists():
                            name_dialog.iconbitmap(str(icon_path))
                        
                        # Configure dark background
                        name_dialog.configure(bg='#1a1a1a')
                        style = ttk.Style(name_dialog)
                        style.configure('Dark.TFrame', background='#1a1a1a')
                        
                        # Apply dark title bar using alternative method
                        try:
                            hwnd = win32gui.GetParent(name_dialog.winfo_id())
                            # Set window style for dark mode
                            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE,
                                                win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) | 
                                                win32con.WS_EX_APPWINDOW)
                        except Exception as e:
                            print(f"Error setting window style: {e}")
                        
                        # Add padding frame with dark theme
                        content_frame = ctk.CTkFrame(name_dialog, fg_color='#1a1a1a')
                        content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
                        
                        # Add icon and label
                        icon_label = ctk.CTkLabel(
                            content_frame,
                            text="📷",  # Unicode camera icon
                            font=ctk.CTkFont(size=24)
                        )
                        icon_label.pack(pady=(0, 10))
                        
                        # Name entry section
                        name_label = ctk.CTkLabel(
                            content_frame,
                            text="Enter action name:",
                            font=ctk.CTkFont(size=14)
                        )
                        name_label.pack(pady=(0, 10))
                        
                        name_var = tk.StringVar()
                        name_entry = ctk.CTkEntry(
                            content_frame,
                            textvariable=name_var,
                            width=200,
                            height=35
                        )
                        name_entry.pack(pady=(0, 15))
                        
                        # Click type selection
                        click_type_var = tk.StringVar(value="single")
                        click_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
                        click_frame.pack(pady=(0, 15))
                        
                        single_click = ctk.CTkRadioButton(
                            click_frame,
                            text="Single Click",
                            variable=click_type_var,
                            value="single"
                        )
                        single_click.pack(side=tk.LEFT, padx=10)
                        
                        double_click = ctk.CTkRadioButton(
                            click_frame,
                            text="Double Click",
                            variable=click_type_var,
                            value="double"
                        )
                        double_click.pack(side=tk.LEFT, padx=10)
                        
                        def toggle_click_type(event=None):
                            current = click_type_var.get()
                            if current == "single":
                                click_type_var.set("double")
                                double_click.focus_set()
                            else:
                                click_type_var.set("single")
                                single_click.focus_set()
                            return "break"
                        
                        # Bind tab to toggle click type
                        name_entry.bind("<Tab>", toggle_click_type)
                        single_click.bind("<Tab>", toggle_click_type)
                        double_click.bind("<Tab>", toggle_click_type)
                        
                        def save_context_window():
                            context_name = name_var.get().strip()
                            if not context_name:
                                self.log("Invalid action name. Please enter a valid name.")
                                return
                            
                            # Add click type and coordinates to filename
                            click_type = "dbl" if click_type_var.get() == "double" else "sgl"
                            filename = f"{context_name}_{click_x}x_{click_y}y_{click_type}.png"
                            context_path = os.path.join(self.context_windows_dir, filename)
                            
                            preview.destroy()
                            name_dialog.destroy()
                            
                            screenshot.save(context_path)
                            self.log(f"Action saved as {context_path}")
                            self.log(f"Click position set to ({click_x}, {click_y})")
                        
                        save_button = ctk.CTkButton(
                            content_frame,
                            text="Save",
                            command=save_context_window,
                            width=120,
                            height=32,
                            corner_radius=10
                        )
                        save_button.pack()
                        
                        # Create tab order after all widgets are defined
                        def setup_tab_order():
                            def handle_tab(event):
                                current = event.widget
                                if current == name_entry:
                                    single_click.focus_set()
                                elif current == single_click:
                                    double_click.focus_set()
                                elif current == double_click:
                                    save_button.focus_set()
                                elif current == save_button:
                                    name_entry.focus_set()
                                return "break"
                            
                            def handle_shift_tab(event):
                                current = event.widget
                                if current == name_entry:
                                    save_button.focus_set()
                                elif current == single_click:
                                    name_entry.focus_set()
                                elif current == double_click:
                                    single_click.focus_set()
                                elif current == save_button:
                                    double_click.focus_set()
                                return "break"
                            
                            # Bind tab navigation
                            for widget in [name_entry, single_click, double_click, save_button]:
                                widget.bind("<Tab>", handle_tab)
                                widget.bind("<Shift-Tab>", handle_shift_tab)
                        
                        setup_tab_order()
                        
                        # Bind enter key to save
                        name_entry.bind("<Return>", lambda e: save_context_window())
                        single_click.bind("<Return>", lambda e: save_context_window())
                        double_click.bind("<Return>", lambda e: save_context_window())
                        save_button.bind("<Return>", lambda e: save_context_window())
                        name_dialog.bind("<Return>", lambda e: save_context_window())
                        
                        # Center dialog on screen
                        name_dialog.update_idletasks()
                        screen_width = name_dialog.winfo_screenwidth()
                        screen_height = name_dialog.winfo_screenheight()
                        x = (screen_width - name_dialog.winfo_width()) // 2
                        y = (screen_height - name_dialog.winfo_height()) // 2
                        name_dialog.geometry(f"+{x}+{y}")
                        
                        # Show the dialog after all setup is complete
                        name_dialog.deiconify()
                        name_entry.focus_set()
                        
                        return name_dialog, name_var
                    
                    name_dialog, name_var = show_name_dialog()
                    
                preview_canvas.bind("<Button-1>", on_preview_click)
                preview.focus_force()
                
            except Exception as e:
                self.log(f"Error taking context window: {str(e)}")
                self.root.deiconify()  # Ensure main window is restored on error

        def on_right_click(event):
            # Cancel the screenshot selection
            overlay.destroy()
            
            # Restore main window
            self.root.deiconify()
            if self.original_geometry:
                self.root.geometry(self.original_geometry)
            
            self.log("Context window selection cancelled")

        # Bind mouse events
        canvas.bind("<ButtonPress-1>", on_mouse_down)
        canvas.bind("<B1-Motion>", on_mouse_move)
        canvas.bind("<ButtonRelease-1>", on_mouse_up)
        canvas.bind("<Button-3>", on_right_click)

        overlay.focus_force()

    def take_area_context_window(self):
        """Take a context window of a user-defined area."""
        self._take_context_window()
