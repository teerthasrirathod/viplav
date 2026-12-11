"""The only thing Viplav shows: a small pill that stays on top, which you can drag anywhere.

    ● Listening — say “Viplav …”
      Opened Google Chrome

Click it (or right-click) for: Pause / Resume listening, Listen now (no wake word needed),
My language (the one you mostly mix with English), Hide, Quit. Its position is remembered. Starting Viplav again (from the taskbar, Dock or
Start menu) brings a hidden pill back instead of starting a second copy.

Built on tkinter, which ships with Python and with the packaged app, so there is nothing
extra to install.
"""

import queue
import tkinter as tk

COLORS = {"listening": "#22c55e", "paused": "#9ca3af", "working": "#f59e0b", "loading": "#60a5fa", "error": "#ef4444"}
BG, FG, DIM = "#111827", "#f9fafb", "#9ca3af"


LANGUAGE_CHOICES = [("auto", "Any (guess each time)"), ("en", "English"), ("hi", "हिंदी  Hindi"),
                    ("te", "తెలుగు  Telugu"), ("mr", "मराठी  Marathi")]


class Popup:
    def __init__(self, settings, on_pause, on_resume, on_listen_now, on_quit, on_language=lambda code: None):
        self.settings = settings
        self.on_language = on_language
        self.on_pause, self.on_resume, self.on_listen_now, self.on_quit = on_pause, on_resume, on_listen_now, on_quit
        self.events: queue.Queue = queue.Queue()
        self.paused = False

        root = self.root = tk.Tk()
        root.title("Viplav")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        try:
            root.attributes("-alpha", 0.94)
        except tk.TclError:
            pass
        root.configure(bg=BG)

        frame = tk.Frame(root, bg=BG, padx=12, pady=8)
        frame.pack()
        top = tk.Frame(frame, bg=BG)
        top.pack(anchor="w")
        self.dot = tk.Canvas(top, width=12, height=12, bg=BG, highlightthickness=0)
        self.dot_id = self.dot.create_oval(1, 1, 11, 11, fill=COLORS["loading"], outline="")
        self.dot.pack(side="left", padx=(0, 8))
        self.status = tk.Label(top, text="Getting ready…", fg=FG, bg=BG, font=("Segoe UI", 10, "bold"))
        self.status.pack(side="left")
        self.detail = tk.Label(frame, text="", fg=DIM, bg=BG, font=("Segoe UI", 9), wraplength=260, justify="left")
        self.detail.pack(anchor="w")

        self.menu = tk.Menu(root, tearoff=0)
        self.menu.add_command(label="Pause listening", command=self._toggle_pause)
        self.menu.add_command(label="Listen now (no wake word)", command=on_listen_now)
        self.lang_var = tk.StringVar(value=settings.main_language)
        lang_menu = tk.Menu(self.menu, tearoff=0)
        for code, label in LANGUAGE_CHOICES:
            lang_menu.add_radiobutton(label=label, value=code, variable=self.lang_var,
                                      command=lambda c=code: self._set_language(c))
        self.menu.add_cascade(label="My language", menu=lang_menu)
        self.menu.add_separator()
        self.menu.add_command(label="Hide", command=self.hide)
        self.menu.add_command(label="Quit Viplav", command=self.quit)

        for w in (root, frame, top, self.dot, self.status, self.detail):
            w.bind("<ButtonPress-1>", self._press)
            w.bind("<B1-Motion>", self._drag)
            w.bind("<ButtonRelease-1>", self._release)
            w.bind("<Button-3>", self._show_menu)
            w.bind("<Button-2>", self._show_menu)  # right-click on macOS

        root.update_idletasks()
        x = settings.popup_x if settings.popup_x is not None else root.winfo_screenwidth() - root.winfo_reqwidth() - 40
        y = settings.popup_y if settings.popup_y is not None else root.winfo_screenheight() - 160
        root.geometry(f"+{int(x)}+{int(y)}")
        root.after(100, self._drain)

    # --- things other threads ask for (thread-safe: they go through the queue) ---------------
    def post(self, state: str | None = None, status: str | None = None, detail: str | None = None) -> None:
        self.events.put((state, status, detail))

    def show(self) -> None:
        self.events.put(("__show__", None, None))

    # --- UI thread ------------------------------------------------------------------------------
    def _drain(self):
        try:
            while True:
                state, status, detail = self.events.get_nowait()
                if state == "__show__":
                    self.root.deiconify()
                    self.root.lift()
                    continue
                if state:
                    self.dot.itemconfigure(self.dot_id, fill=COLORS.get(state, FG))
                if status is not None:
                    self.status.configure(text=status)
                if detail is not None:
                    self.detail.configure(text=detail)
        except queue.Empty:
            pass
        self.root.after(100, self._drain)

    def _press(self, e):
        self._start = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y())
        self._moved = False

    def _drag(self, e):
        sx, sy, wx, wy = self._start
        dx, dy = e.x_root - sx, e.y_root - sy
        if abs(dx) + abs(dy) > 3:
            self._moved = True
        self.root.geometry(f"+{wx + dx}+{wy + dy}")

    def _release(self, e):
        if self._moved:
            self.settings.popup_x, self.settings.popup_y = self.root.winfo_x(), self.root.winfo_y()
            self.settings.save()
        else:
            self._show_menu(e)  # a plain click opens the menu

    def _show_menu(self, e):
        self.menu.entryconfigure(0, label="Resume listening" if self.paused else "Pause listening")
        self.menu.tk_popup(e.x_root, e.y_root)

    def _set_language(self, code):
        self.settings.main_language = code
        self.settings.save()
        self.on_language(code)

    def _toggle_pause(self):
        self.paused = not self.paused
        (self.on_pause if self.paused else self.on_resume)()

    def set_paused(self, paused: bool):
        self.paused = paused

    def hide(self):
        self.root.withdraw()

    def quit(self):
        self.on_quit()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
