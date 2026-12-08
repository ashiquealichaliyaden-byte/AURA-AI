import tkinter as tk
import threading
import queue
import contextlib
import io
import shutil
import os
import sys
import time
import ctypes
from pathlib import Path
from tkinter import filedialog, messagebox

# Windows high-DPI support
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import main as aura

# ==========================================================
# AURA PREMIUM BLACK & GOLD THEME
# ==========================================================
BG = "#090A0C"
SIDEBAR = "#0E1013"
PANEL = "#15181D"
PANEL_LIGHT = "#20242A"
GOLD = "#D6B36A"
GOLD_BRIGHT = "#F3D99C"
GOLD_DARK = "#80632F"
WHITE = "#F5F1E8"
MUTED = "#92949A"
GREEN = "#65C995"
RED = "#E07A7A"
BORDER = "#292D32"
FONT = "Segoe UI"
DISPLAY_FONT = "Georgia"


class AuraGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("AURA | Personal AI")
        self.root.configure(bg=BG)
        self.root.minsize(900, 620)
        try:
            self.root.state("zoomed")
        except Exception:
            self.root.geometry("1350x850")

        self.ui_queue = queue.Queue()
        self.busy = False
        self.closing = False
        self.thinking_widget = None
        self.active_pdf_path = None

        self.wake_enabled = False
        self.wake_stop_event = threading.Event()
        self.wake_thread = None
        # Higher threshold and multi-frame confirmation reduce false wakeups.
        self.wake_threshold = 0.70
        self.wake_confirm_frames = 3
        # Two consecutive quiet / unrecognised listens end the conversation.
        self.continuous_silence_limit = 3
        self.interrupt_monitor_stop = threading.Event()
        self.interrupt_monitor_thread = None

        self.tray_icon = None
        self.tray_thread = None
        self._tray_available = False

        self.create_layout()
        self.add_welcome_message()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        self.root.after(100, self.check_queue)
        if getattr(aura, "MODE", "hybrid") in ("voice", "hybrid"):
            self.root.after(1400, self._auto_start_wake)

    # ------------------------------------------------------
    # Layout
    # ------------------------------------------------------
    def create_layout(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        self.sidebar = tk.Frame(self.root, bg=SIDEBAR, width=265)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)

        self.main = tk.Frame(self.root, bg=BG)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(1, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

        self.create_sidebar()
        self.create_topbar()
        self.create_chat_area()
        self.create_composer()

    def create_logo(self, parent):
        logo = tk.Canvas(parent, width=82, height=82, bg=SIDEBAR,
                         highlightthickness=0)
        logo.pack(pady=(25, 7))
        logo.create_oval(5, 5, 77, 77, outline=GOLD, width=2)
        logo.create_oval(12, 12, 70, 70, outline=GOLD_DARK, width=1)
        logo.create_text(41, 37, text="A", fill=GOLD_BRIGHT,
                         font=(DISPLAY_FONT, 39, "bold"))
        logo.create_line(27, 56, 55, 56, fill=GOLD, width=1)
        return logo

    def create_sidebar(self):
        self.create_logo(self.sidebar)
        tk.Label(self.sidebar, text="A U R A", bg=SIDEBAR, fg=GOLD_BRIGHT,
                 font=(DISPLAY_FONT, 25, "bold")).pack()
        tk.Label(self.sidebar, text="PERSONAL INTELLIGENCE", bg=SIDEBAR,
                 fg=MUTED, font=(FONT, 8, "bold")).pack(pady=(3, 13))

        credit = tk.Frame(self.sidebar, bg=PANEL,
                          highlightbackground=GOLD_DARK, highlightthickness=1)
        credit.pack(fill="x", padx=18, pady=(0, 20))
        tk.Label(credit, text="DEVELOPED BY", bg=PANEL, fg=GOLD,
                 font=(FONT, 8, "bold")).pack(pady=(12, 3))
        tk.Label(credit, text="ASHIQUE ALI", bg=PANEL, fg=GOLD_BRIGHT,
                 font=(FONT, 16, "bold")).pack(pady=(0, 3))
        tk.Label(credit, text="FOUNDER & CREATOR OF AURA", bg=PANEL,
                 fg=MUTED, font=(FONT, 7, "bold")).pack(pady=(0, 12))

        self.sidebar_line()
        self.section_label("WORKSPACE")
        self.sidebar_button("＋   New conversation", self.clear_chat)
        self.sidebar_button("◈   Clear conversation", self.clear_chat)

        self.sidebar_line()
        self.section_label("QUICK ACTIONS")
        self.sidebar_button("◎   Open YouTube",
                            lambda: self.send_quick_command("open youtube"))
        self.sidebar_button("⌕   Search Google",
                            lambda: self.send_quick_command("search for "))
        self.sidebar_button("◷   What time is it?",
                            lambda: self.send_quick_command("what time is it"))
        self.sidebar_button("▤   Computer info",
                            lambda: self.send_quick_command("computer info"))

        self.sidebar_line()
        self.section_label("AI MODE")
        self.mode_buttons = {}
        for mode in ("hybrid", "voice", "text"):
            button = tk.Button(
                self.sidebar, text=mode.upper(),
                command=lambda m=mode: self.set_mode(m),
                bg=PANEL, fg=GOLD, activebackground=GOLD_DARK,
                activeforeground=WHITE, font=(FONT, 9, "bold"),
                relief="flat", bd=0, cursor="hand2", pady=9
            )
            button.pack(fill="x", padx=20, pady=3)
            self.mode_buttons[mode] = button
        self.update_mode_buttons()

        bottom = tk.Frame(self.sidebar, bg=SIDEBAR)
        bottom.pack(side="bottom", fill="x", padx=20, pady=18)
        tk.Frame(bottom, bg=GOLD_DARK, height=1).pack(fill="x", pady=(0, 12))
        tk.Label(bottom, text="AURA PERSONAL AI", bg=SIDEBAR, fg=GOLD,
                 font=(FONT, 8, "bold")).pack()
        tk.Label(bottom, text="CLOUD AI • GROQ • GEMINI • OPENROUTER",
                 bg=SIDEBAR, fg=MUTED, font=(FONT, 7)).pack(pady=(5, 0))

    def sidebar_line(self):
        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(
            fill="x", padx=20, pady=13)

    def section_label(self, text):
        tk.Label(self.sidebar, text=text, bg=SIDEBAR, fg=GOLD_DARK,
                 font=(FONT, 8, "bold")).pack(anchor="w", padx=22, pady=(3, 8))

    def sidebar_button(self, text, command):
        tk.Button(
            self.sidebar, text=text, command=command, anchor="w",
            bg=SIDEBAR, fg="#D0CEC7", activebackground=PANEL_LIGHT,
            activeforeground=GOLD_BRIGHT, font=(FONT, 10),
            relief="flat", bd=0, cursor="hand2", padx=12, pady=9
        ).pack(fill="x", padx=12, pady=1)

    # ------------------------------------------------------
    # Top bar and status indicator
    # ------------------------------------------------------
    def create_topbar(self):
        topbar = tk.Frame(self.main, bg=BG, height=94)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)

        left = tk.Frame(topbar, bg=BG)
        left.pack(side="left", padx=30, pady=13, anchor="w")

        tk.Label(left, text="AURA ASSISTANT", bg=BG, fg=WHITE,
                 font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(left, text="Your personal AI experience", bg=BG,
                 fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(3, 0))

        # FIX: these widgets are required by set_status().
        status_row = tk.Frame(left, bg=BG)
        status_row.pack(anchor="w", pady=(5, 0))
        self.status_dot = tk.Label(status_row, text="●", bg=BG, fg=GREEN,
                                   font=(FONT, 8))
        self.status_dot.pack(side="left")
        self.status_text = tk.Label(status_row, text="SYSTEM READY", bg=BG,
                                    fg=GREEN, font=(FONT, 8, "bold"))
        self.status_text.pack(side="left", padx=(6, 0))

        right = tk.Frame(topbar, bg=BG)
        right.pack(side="right", padx=18, pady=8)

        voice_names = {
            "luffy": "LUFFY-INSPIRED",
            "jarvis": "JARVIS-INSPIRED",
            "male": "NATURAL MALE",
            "female": "NATURAL FEMALE",
            "indian-male": "INDIAN MALE",
            "indian-female": "INDIAN FEMALE",
        }
        active_voice = getattr(aura, "ACTIVE_VOICE_PROFILE", "indian-female")
        self.voice_keys_by_label = {v: k for k, v in voice_names.items()}
        self.voice_var = tk.StringVar(
            value=voice_names.get(active_voice, "INDIAN FEMALE"))
        voice_box = tk.Frame(right, bg=PANEL, highlightbackground=GOLD_DARK,
                             highlightthickness=1)
        voice_box.pack(side="left", padx=(0, 8), pady=8)
        tk.Label(voice_box, text="VOICE", bg=PANEL, fg=MUTED,
                 font=(FONT, 7, "bold")).pack(side="left", padx=(8, 3), pady=7)
        self.voice_menu = tk.OptionMenu(
            voice_box, self.voice_var, *voice_names.values(),
            command=self.select_voice)
        self.style_option_menu(self.voice_menu)
        self.voice_menu.pack(side="left", padx=(0, 4), pady=2)

        provider_names = {
            "AUTO (RECOMMENDED)": "auto",
            "GROQ": "groq",
            "GEMINI": "gemini",
            "OPENROUTER": "openrouter",
        }
        self.provider_keys_by_label = {k: v for k, v in provider_names.items()}
        try:
            import ai_router
            current_provider = ai_router.get_provider_preference()
        except Exception:
            current_provider = "auto"
        provider_label = next(
            (k for k, v in provider_names.items() if v == current_provider),
            "AUTO (RECOMMENDED)")
        provider_box = tk.Frame(right, bg=PANEL, highlightbackground=GOLD_DARK,
                                highlightthickness=1)
        provider_box.pack(side="left", padx=(0, 8), pady=8)
        tk.Label(provider_box, text="BRAIN", bg=PANEL, fg=MUTED,
                 font=(FONT, 7, "bold")).pack(side="left", padx=(8, 3), pady=7)
        self.provider_var = tk.StringVar(value=provider_label)
        self.provider_menu = tk.OptionMenu(
            provider_box, self.provider_var, *provider_names.keys(),
            command=self.select_provider)
        self.style_option_menu(self.provider_menu)
        self.provider_menu.pack(side="left", padx=(0, 4), pady=2)

        model_box = tk.Frame(right, bg=PANEL, highlightbackground=GOLD_DARK,
                             highlightthickness=1)
        model_box.pack(side="left", padx=(0, 4), pady=8)
        tk.Label(model_box, text="AI MODEL", bg=PANEL, fg=MUTED,
                 font=(FONT, 7, "bold")).pack(side="left", padx=(8, 3), pady=7)
        self.model_var = tk.StringVar(value=self.current_model_label())
        self.model_menu = tk.OptionMenu(
            model_box, self.model_var, "FAST (CLOUD)", "ADVANCED (CLOUD)",
            command=self.select_model)
        self.style_option_menu(self.model_menu)
        self.model_menu.pack(side="left", padx=(0, 4), pady=2)

    @staticmethod
    def style_option_menu(menu):
        menu.configure(
            bg=PANEL, fg=GOLD_BRIGHT, activebackground=GOLD_DARK,
            activeforeground=WHITE, font=(FONT, 8, "bold"),
            relief="flat", bd=0, highlightthickness=0, cursor="hand2")
        menu["menu"].configure(
            bg=PANEL, fg=WHITE, activebackground=GOLD_DARK,
            activeforeground=WHITE, font=(FONT, 9))

    # ------------------------------------------------------
    # Chat display
    # ------------------------------------------------------
    def create_chat_area(self):
        outer = tk.Frame(self.main, bg=BG)
        outer.grid(row=1, column=0, sticky="nsew")
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        self.chat_canvas = tk.Canvas(outer, bg=BG, highlightthickness=0, bd=0)
        self.chat_canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = tk.Scrollbar(outer, orient="vertical",
                                 command=self.chat_canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.chat_canvas.configure(yscrollcommand=scrollbar.set)

        self.chat_frame = tk.Frame(self.chat_canvas, bg=BG)
        self.chat_window = self.chat_canvas.create_window(
            (0, 0), window=self.chat_frame, anchor="nw")
        self.chat_frame.bind("<Configure>", self.update_scroll_region)
        self.chat_canvas.bind("<Configure>", self.resize_chat_frame)
        self.chat_canvas.bind_all("<MouseWheel>", self.mouse_scroll)

    def update_scroll_region(self, event=None):
        self.chat_canvas.configure(scrollregion=self.chat_canvas.bbox("all"))

    def resize_chat_frame(self, event):
        self.chat_canvas.itemconfigure(self.chat_window, width=event.width)

    def mouse_scroll(self, event):
        self.chat_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def scroll_to_bottom(self):
        if not self.closing:
            self.root.after(100, lambda: self.chat_canvas.yview_moveto(1.0))

    def add_message(self, message, sender="AURA"):
        if not message or not str(message).strip():
            return
        row = tk.Frame(self.chat_frame, bg=BG)
        row.pack(fill="x", padx=35, pady=12)
        is_user = sender == "YOU"
        bubble_bg = GOLD_DARK if is_user else PANEL
        bubble = tk.Frame(
            row, bg=bubble_bg, padx=18, pady=13,
            highlightbackground=BORDER if not is_user else GOLD_DARK,
            highlightthickness=1 if not is_user else 0)
        bubble.pack(side="right" if is_user else "left", anchor="e" if is_user else "w")
        tk.Label(bubble, text=sender, bg=bubble_bg,
                 fg=GOLD_BRIGHT if is_user else GOLD,
                 font=(FONT, 8, "bold")).pack(anchor="w", pady=(0, 7))
        tk.Label(
            bubble, text=str(message).strip(), bg=bubble_bg, fg=WHITE,
            font=(FONT, 10), justify="left", wraplength=760,
            anchor="w").pack(anchor="w")
        self.scroll_to_bottom()

    def add_welcome_message(self):
        self.add_message(
            "Welcome to AURA. I am your personal AI assistant. "
            "I'm ready to help you with questions, tasks, computer actions and conversations.")
        self.add_message(
            "Type your message below or use the microphone button to speak with me.")

    # ------------------------------------------------------
    # Composer / PDF upload
    # ------------------------------------------------------
    def create_composer(self):
        area = tk.Frame(self.main, bg=BG)
        area.grid(row=2, column=0, sticky="ew", padx=30, pady=(10, 12))
        area.grid_columnconfigure(0, weight=1)
        tk.Frame(area, bg=BORDER, height=1).grid(
            row=0, column=0, columnspan=5, sticky="ew", pady=(0, 15))

        self.input_frame = tk.Frame(
            area, bg=PANEL, highlightbackground=GOLD_DARK, highlightthickness=1)
        self.input_frame.grid(row=1, column=0, sticky="ew")
        self.input_frame.grid_columnconfigure(0, weight=1)

        self.message_entry = tk.Entry(
            self.input_frame, bg=PANEL, fg=WHITE, insertbackground=GOLD,
            relief="flat", bd=0, font=(FONT, 11))
        self.message_entry.grid(row=0, column=0, sticky="ew", padx=18, pady=18)
        self.message_entry.insert(0, "Message AURA...")
        self.message_entry.bind("<FocusIn>", self.clear_placeholder)
        self.message_entry.bind("<Return>", lambda event: self.send_message())

        self.upload_button = tk.Button(
            self.input_frame, text="＋ PDF", command=self.upload_pdf,
            bg=PANEL_LIGHT, fg=GOLD_BRIGHT, activebackground=GOLD_DARK,
            activeforeground=WHITE, font=(FONT, 9, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=12, pady=12)
        self.upload_button.grid(row=0, column=1, padx=(0, 8), pady=7)

        self.voice_button = tk.Button(
            self.input_frame, text="🎙", command=self.start_voice,
            bg=PANEL_LIGHT, fg=GOLD_BRIGHT, activebackground=GOLD_DARK,
            activeforeground=WHITE, font=(FONT, 13), relief="flat",
            bd=0, cursor="hand2", padx=13, pady=8)
        self.voice_button.grid(row=0, column=2, padx=(0, 8), pady=7)

        self.wake_button = tk.Button(
            self.input_frame, text="JARVIS WAKE: OFF",
            command=self.toggle_wake_listener, bg=PANEL_LIGHT,
            fg=GOLD_BRIGHT, activebackground=GOLD_DARK,
            activeforeground=WHITE, font=(FONT, 8, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=12, pady=12)
        self.wake_button.grid(row=0, column=3, padx=(0, 8), pady=7)

        self.send_button = tk.Button(
            self.input_frame, text="SEND  ➤", command=self.send_message,
            bg=GOLD_DARK, fg=WHITE, activebackground=GOLD,
            activeforeground=BG, font=(FONT, 9, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=18, pady=12)
        self.send_button.grid(row=0, column=4, padx=(0, 9), pady=7)

        tk.Label(
            area, text="AURA CLOUD AI  •  GROQ  •  GEMINI  •  OPENROUTER",
            bg=BG, fg=MUTED, font=(FONT, 8)).grid(
                row=2, column=0, sticky="w", pady=(10, 0))

    def clear_placeholder(self, event=None):
        if self.message_entry.get() == "Message AURA...":
            self.message_entry.delete(0, "end")

    def upload_pdf(self):
        if self.busy:
            return
        selected = filedialog.askopenfilename(
            title="Choose a PDF for AURA",
            filetypes=[("PDF documents", "*.pdf")])
        if not selected:
            return
        source = Path(selected)
        if source.suffix.lower() != ".pdf":
            messagebox.showerror("AURA PDF", "Please select a PDF file.")
            return
        if source.stat().st_size > 100 * 1024 * 1024:
            messagebox.showerror("AURA PDF", "The PDF must be 100 MB or smaller.")
            return
        try:
            upload_dir = Path(aura.BASE_DIR) / "uploads"
            upload_dir.mkdir(parents=True, exist_ok=True)
            destination = upload_dir / source.name
            if source.resolve() != destination.resolve():
                if destination.exists():
                    destination = upload_dir / (
                        f"{source.stem}_{int(time.time())}{source.suffix}")
                shutil.copy2(source, destination)
            self.active_pdf_path = str(destination.resolve())
            self.add_message(
                f"PDF uploaded: {source.name}\nSaved in AURA's uploads folder. "
                "You can ask me to summarise it, find information, or edit it.")
            self.set_status("PDF LOADED", GREEN)
            self.message_entry.delete(0, "end")
            self.message_entry.insert(0, "Summarise the uploaded PDF")
            self.message_entry.focus_set()
        except Exception as error:
            messagebox.showerror("AURA PDF", f"Could not upload PDF:\n{error}")

    # ------------------------------------------------------
    # Text command and background processing
    # ------------------------------------------------------
    def send_message(self):
        if self.busy:
            return
        message = self.message_entry.get().strip()
        if not message or message == "Message AURA...":
            return
        self.message_entry.delete(0, "end")
        self.add_message(message, "YOU")
        if message.lower() == "/clear":
            self.clear_chat()
            return
        if message.lower() == "/exit":
            self.exit_app()
            return
        self.process_in_background(message)

    def send_quick_command(self, command):
        self.message_entry.delete(0, "end")
        self.message_entry.insert(0, command)
        self.message_entry.focus_set()
        if command != "search for ":
            self.send_message()

    def set_busy(self, busy):
        self.busy = busy
        if busy:
            self.send_button.configure(text="WAIT...", state="disabled")
            self.voice_button.configure(state="disabled")
            self.upload_button.configure(state="disabled")
            self.set_status("THINKING", GOLD)
        else:
            self.send_button.configure(text="SEND  ➤", state="normal")
            self.voice_button.configure(state="normal")
            self.upload_button.configure(state="normal")
            self.set_status("WAKE WORD ACTIVE" if self.wake_enabled else "SYSTEM READY",
                            GREEN)

    def process_in_background(self, message):
        self.set_busy(True)
        self.thinking_widget = self.add_thinking()
        threading.Thread(target=self.command_worker, args=(message,),
                         daemon=True, name="AURA-Command").start()

    def command_worker(self, message):
        try:
            request = message
            if self.active_pdf_path:
                request = (
                    f"The user uploaded this PDF: {self.active_pdf_path}\n"
                    "When relevant, use the PDF tools to inspect it. "
                    f"User request: {message}")
            result = aura.process_command(request)
            self.ui_queue.put(("RESPONSE", str(result or "Command processed.")))
        except Exception as error:
            self.ui_queue.put(("ERROR", f"{type(error).__name__}: {error}"))

    def add_thinking(self):
        row = tk.Frame(self.chat_frame, bg=BG)
        row.pack(fill="x", padx=35, pady=12)
        bubble = tk.Frame(row, bg=PANEL, padx=18, pady=13)
        bubble.pack(side="left", anchor="w")
        tk.Label(bubble, text="AURA", bg=PANEL, fg=GOLD,
                 font=(FONT, 8, "bold")).pack(anchor="w", pady=(0, 7))
        tk.Label(bubble, text="Thinking...", bg=PANEL, fg=MUTED,
                 font=(FONT, 10)).pack(anchor="w")
        self.scroll_to_bottom()
        return row

    def remove_thinking(self):
        if self.thinking_widget:
            try:
                self.thinking_widget.destroy()
            except Exception:
                pass
            self.thinking_widget = None

    # ------------------------------------------------------
    # Microphone
    # ------------------------------------------------------
    def start_voice(self):
        if self.busy:
            return
        if self.wake_enabled:
            self.add_message(
                "Turn JARVIS WAKE off before using the one-shot microphone button.")
            return
        self.set_busy(True)
        self.set_status("LISTENING", GOLD)
        self.thinking_widget = self.add_thinking()
        threading.Thread(target=self.voice_worker, daemon=True,
                         name="AURA-Voice").start()

    def voice_worker(self):
        try:
            spoken_text = aura.listen()
            if not spoken_text:
                self.ui_queue.put(("ERROR", "I couldn't hear anything. Please try again."))
                return
            self.ui_queue.put(("VOICE_TEXT", spoken_text))
            request = spoken_text
            if self.active_pdf_path:
                request = (
                    f"The user uploaded this PDF: {self.active_pdf_path}\n"
                    f"Use PDF tools if relevant. User request: {spoken_text}")
            result = self._process_voice_request(request)
            self.ui_queue.put(("RESPONSE", str(result or "Command processed.")))
        except Exception as error:
            self.ui_queue.put(("ERROR", f"{type(error).__name__}: {error}"))

    # ------------------------------------------------------
    # Hey Jarvis wake listener
    # ------------------------------------------------------
    def toggle_wake_listener(self):
        if self.wake_enabled:
            self.stop_wake_listener()
        else:
            self.start_wake_listener()

    def start_wake_listener(self):
        if self.closing or self.wake_enabled:
            return
        if not callable(getattr(aura, "listen", None)):
            messagebox.showerror(
                "AURA wake listener",
                "The current main.py does not provide microphone listening.")
            return

        self.wake_enabled = True
        self.wake_stop_event.clear()
        self.wake_button.configure(text="JARVIS WAKE: ON",
                                   bg=GOLD_DARK, fg=WHITE)
        self.set_status("WAKE WORD STARTING", GOLD)
        self.add_message(
            "Hey Jarvis wake detection is starting. The wake phrase is detected "
            "locally on this PC. After activation, AURA listens for your command "
            "and replies aloud. You can ask follow-up questions without repeating "
            "the wake phrase. After two quiet listens, AURA returns to silent "
            "Hey Jarvis standby. Press JARVIS WAKE: ON to pause.")
        self.wake_thread = threading.Thread(
            target=self.wake_listener_worker, daemon=True,
            name="AURA-Wake-Listener")
        self.wake_thread.start()

    def stop_wake_listener(self):
        self.wake_enabled = False
        self.wake_stop_event.set()
        self._stop_interrupt_monitor()
        try:
            aura.stop_speaking()
        except Exception:
            pass
        if hasattr(self, "wake_button"):
            self.wake_button.configure(text="JARVIS WAKE: OFF",
                                       bg=PANEL_LIGHT, fg=GOLD_BRIGHT)
        self.set_status("WAKE LISTENER STOPPING", GOLD)

    @staticmethod
    def is_listen_error(text):
        lowered = str(text or "").strip().lower()
        return (
            not lowered
            or lowered.startswith("i couldn't understand")
            or lowered.startswith("i didn't hear")
            or lowered.startswith("i didn't catch")
            or lowered.startswith("speech recognition service error")
            or lowered.startswith("microphone error")
            or lowered.startswith("voice dependencies are missing")
        )

    def _start_interrupt_monitor(self):
        """Listen briefly for spoken stop phrases while AURA generates/speaks.

        This is a best-effort full-duplex path. It uses the same built-in mic
        while the wake detector is paused, and asks main.py to stop playback.
        Acoustic echo cancellation remains driver-dependent.
        """
        self.interrupt_monitor_stop.set()
        old = self.interrupt_monitor_thread
        if old and old.is_alive():
            old.join(timeout=0.25)
        self.interrupt_monitor_stop = threading.Event()
        self.interrupt_monitor_thread = threading.Thread(
            target=self._interrupt_monitor_worker,
            args=(self.interrupt_monitor_stop,), daemon=True,
            name="AURA-Stop-Detector")
        self.interrupt_monitor_thread.start()

    def _stop_interrupt_monitor(self):
        self.interrupt_monitor_stop.set()
        thread = self.interrupt_monitor_thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=0.35)

    def _interrupt_monitor_worker(self, stop_event):
        try:
            import numpy as np
            import sounddevice as sd
            import speech_recognition as sr
            import io, wave
            rate, block = 16000, 1024
            captured = []
            active = False
            silence = 0.0
            last_voice = time.monotonic()
            recognizer = sr.Recognizer()
            with sd.InputStream(samplerate=rate, channels=1, dtype="int16",
                                blocksize=block) as stream:
                while not stop_event.is_set() and not self.closing:
                    data, overflow = stream.read(block)
                    if overflow:
                        continue
                    frame = np.asarray(data, dtype=np.int16).reshape(-1)
                    rms = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))
                    duration = len(frame) / rate
                    if rms > 520:
                        active = True
                        silence = 0.0
                        last_voice = time.monotonic()
                        captured.append(frame.copy())
                    elif active:
                        captured.append(frame.copy())
                        silence += duration
                    if active and (silence >= 0.28 or time.monotonic()-last_voice > 2.2):
                        audio = np.concatenate(captured).astype(np.int16).tobytes()
                        captured, active, silence = [], False, 0.0
                        if len(audio) < int(rate * 0.28) * 2:
                            continue
                        try:
                            transcript = recognizer.recognize_google(
                                sr.AudioData(audio, rate, 2),
                                language=os.getenv("AURA_GOOGLE_LANGUAGE", "en-IN"))
                            words = str(transcript).lower().strip(" .,!?").split()
                            stop_phrases = {"stop", "stop talking", "be quiet",
                                            "silence", "shut up", "cancel speech"}
                            if any(" ".join(words[i:i+len(p.split())]) == p
                                   for p in stop_phrases
                                   for i in range(max(1, len(words)-len(p.split())+1))):
                                aura.stop_speaking()
                                self.ui_queue.put(("SPEECH_STOPPED", "Voice interrupted."))
                        except Exception:
                            pass
        except Exception as error:
            print("AURA interruption monitor:", type(error).__name__, error)

    def _process_voice_request(self, request):
        self._start_interrupt_monitor()
        try:
            try:
                return aura.process_command(request, speak_response=True)
            except TypeError:
                return aura.process_command(request)
        finally:
            self._stop_interrupt_monitor()

    def wake_listener_worker(self):
        """Offline wake word + hands-free follow-up conversation loop.

        After the first wake phrase, AURA listens for a command, answers, and
        keeps accepting follow-up speech. Two consecutive quiet/unrecognised
        listens end the session and return the detector to wake-word standby.
        """
        try:
            import numpy as np
            import sounddevice as sd
            from openwakeword.model import Model

            self.ui_queue.put((
                "WAKE_NOTICE",
                "Loading the offline Hey Jarvis wake-word model..."))
            detector = Model(
                wakeword_models=["hey_jarvis"],
                inference_framework="onnx",
                vad_threshold=0.0,
            )
            sample_rate = 16000
            frame_samples = 1280  # 80 ms audio frames
            self.ui_queue.put((
                "WAKE_NOTICE",
                "Ready. Say “Hey Jarvis” to wake AURA."))

            # The wake detector is deliberately disarmed after a conversation.
            # It must hear a short stretch of quiet before it can trigger again.
            armed = True
            quiet_frames = 0
            high_frames = 0
            disarmed_at = 0.0
            cooldown_until = 0.0

            while not self.wake_stop_event.is_set() and not self.closing:
                detected = False
                with sd.RawInputStream(
                    samplerate=sample_rate,
                    blocksize=frame_samples,
                    dtype="int16",
                    channels=1,
                ) as stream:
                    while not self.wake_stop_event.is_set() and not self.closing:
                        audio_bytes, overflowed = stream.read(frame_samples)
                        if overflowed:
                            continue
                        audio_frame = np.frombuffer(audio_bytes, dtype=np.int16)
                        predictions = detector.predict(audio_frame)
                        score = max(predictions.values()) if predictions else 0.0
                        now = time.monotonic()

                        if not armed:
                            high_frames = 0
                            if now < cooldown_until:
                                quiet_frames = 0
                                continue
                            if score < 0.25:
                                quiet_frames += 1
                            else:
                                quiet_frames = 0
                            # 8 quiet frames ~= 640 ms. The timeout prevents
                            # a noisy room from permanently blocking re-arming.
                            if quiet_frames >= 8 or now - disarmed_at >= 6.0:
                                armed = True
                                quiet_frames = 0
                            continue

                        if score >= self.wake_threshold:
                            high_frames += 1
                            if high_frames >= self.wake_confirm_frames:
                                detected = True
                                break
                        else:
                            high_frames = 0

                if self.wake_stop_event.is_set() or self.closing:
                    break
                if not detected:
                    continue

                # Pause the wake detector before speaking/listening so AURA
                # cannot hear its own acknowledgement as a new wake phrase.
                self.ui_queue.put(("WAKE_TRIGGERED", "Hey Jarvis"))
                try:
                    aura.speak("At your service, sir.")
                except Exception as error:
                    print("AURA acknowledgement voice warning:", error)

                if self.wake_stop_event.is_set() or self.closing:
                    break
                time.sleep(0.75)

                # Quietly retry the first command listen. Unclear/silent audio
                # is never displayed as though the user typed or said it.
                command = ""
                first_listen_attempts = 0
                while (first_listen_attempts < 3
                       and not self.wake_stop_event.is_set()
                       and not self.closing):
                    candidate = aura.listen()
                    if self.wake_stop_event.is_set() or self.closing:
                        break
                    if not self.is_listen_error(candidate):
                        command = candidate
                        break
                    first_listen_attempts += 1
                    if first_listen_attempts < 3:
                        self.ui_queue.put(("LISTEN_RETRY", None))
                        time.sleep(0.25)

                if self.wake_stop_event.is_set() or self.closing:
                    break

                if not command:
                    self.ui_queue.put(("CONVERSATION_END", None))
                else:
                    # The first command and all follow-ups use the same
                    # conversation history in main.py / the cloud AI agent.
                    while (command and not self.wake_stop_event.is_set()
                           and not self.closing):
                        self.ui_queue.put(("VOICE_TEXT", command))
                        request = command
                        if self.active_pdf_path:
                            request = (
                                f"The user uploaded this PDF: {self.active_pdf_path}\n"
                                f"Use PDF tools if relevant. User request: {command}")

                        try:
                            result = self._process_voice_request(request)
                        except Exception as error:
                            result = f"AURA command error: {type(error).__name__}: {error}"
                        self.ui_queue.put((
                            "RESPONSE", str(result or "Command processed.")))

                        if self.wake_stop_event.is_set() or self.closing:
                            break

                        self.ui_queue.put(("FOLLOWUP_WAIT", None))
                        quiet_attempts = 0
                        command = ""

                        while (quiet_attempts < self.continuous_silence_limit
                               and not self.wake_stop_event.is_set()
                               and not self.closing):
                            follow_up = aura.listen()
                            if self.wake_stop_event.is_set() or self.closing:
                                break
                            if self.is_listen_error(follow_up):
                                quiet_attempts += 1
                                if quiet_attempts < self.continuous_silence_limit:
                                    time.sleep(0.25)
                                continue
                            command = follow_up
                            break

                    self.ui_queue.put(("CONVERSATION_END", None))

                if self.wake_stop_event.is_set() or self.closing:
                    break

                # Cool down after AURA's last spoken response. Re-arm only
                # after ambient audio is quiet, avoiding TTS/self-trigger loops.
                armed = False
                quiet_frames = 0
                high_frames = 0
                disarmed_at = time.monotonic()
                cooldown_until = disarmed_at + 1.8

        except ImportError as error:
            self.ui_queue.put((
                "WAKE_NOTICE",
                "Offline wake-word packages are missing. Run setup.bat again. "
                f"Details: {error}"))
        except Exception as error:
            self.ui_queue.put((
                "WAKE_NOTICE",
                f"Offline wake listener error: {type(error).__name__}: {error}"))
        finally:
            self.ui_queue.put(("WAKE_STOPPED", None))

    # ------------------------------------------------------
    # Modes
    # ------------------------------------------------------
    def set_mode(self, mode):
        if self.busy:
            return
        self.set_busy(True)
        self.thinking_widget = self.add_thinking()
        threading.Thread(target=self.mode_worker, args=(mode,),
                         daemon=True, name="AURA-Mode").start()

    def mode_worker(self, mode):
        try:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                aura.change_mode(mode)
            self.ui_queue.put(("MODE", mode))
            message = output.getvalue().strip() or f"AURA mode changed to {mode}."
            self.ui_queue.put(("RESPONSE", message))
        except Exception as error:
            self.ui_queue.put(("ERROR", str(error)))

    def update_mode_buttons(self):
        current_mode = getattr(aura, "MODE", "hybrid")
        for mode, button in self.mode_buttons.items():
            button.configure(
                bg=GOLD_DARK if mode == current_mode else PANEL,
                fg=WHITE if mode == current_mode else GOLD)

    # ------------------------------------------------------
    # Provider, model and voice selection
    # ------------------------------------------------------
    def select_provider(self, selection):
        provider = self.provider_keys_by_label.get(selection, "auto")
        try:
            result = aura.set_provider(provider)
            self.set_status("CLOUD BRAIN UPDATED", GREEN)
            self.add_message(
                str(result) + " AUTO uses configured cloud providers only.")
            self.root.after(
                3000,
                lambda: self.set_status(
                    "WAKE WORD ACTIVE" if self.wake_enabled else "SYSTEM READY",
                    GREEN) if not self.closing else None)
        except Exception as error:
            self.add_message("Could not change cloud brain: " + str(error))

    def current_model_label(self):
        mode = str(getattr(aura, "MODEL_MODE", "fast")).lower()
        return "ADVANCED (CLOUD)" if mode == "advanced" else "FAST (CLOUD)"

    def select_model(self, selection):
        if self.busy:
            self.model_var.set(self.current_model_label())
            self.add_message(
                "Please wait until the current response finishes before switching models.")
            return
        mode = "advanced" if selection.startswith("ADVANCED") else "fast"
        try:
            result = aura.change_model(mode)
            self.model_var.set(self.current_model_label())
            self.set_status("CLOUD MODEL UPDATED", GREEN)
            self.add_message(str(result) + " This applies to the next response.")
            self.root.after(
                2500,
                lambda: self.set_status(
                    "WAKE WORD ACTIVE" if self.wake_enabled else "SYSTEM READY",
                    GREEN) if not self.closing else None)
        except Exception as error:
            self.model_var.set(self.current_model_label())
            self.set_status("MODEL ERROR", RED)
            messagebox.showerror("AURA cloud model selection", str(error))

    def select_voice(self, selection):
        profile = self.voice_keys_by_label.get(selection)
        change_voice = getattr(aura, "set_voice", None)
        if not profile or not callable(change_voice):
            self.add_message(
                "Voice selection is unavailable. Check that main.py supports voice profiles.")
            return
        try:
            result = change_voice(profile)
            self.set_status("VOICE UPDATED", GREEN)
            self.add_message(str(result))
            self.root.after(
                2500,
                lambda: self.set_status(
                    "WAKE WORD ACTIVE" if self.wake_enabled else "SYSTEM READY",
                    GREEN) if not self.closing else None)
        except Exception as error:
            self.set_status("VOICE ERROR", RED)
            self.add_message("Could not change voice: " + str(error))

    # ------------------------------------------------------
    # UI event queue
    # ------------------------------------------------------
    def check_queue(self):
        if self.closing:
            return
        try:
            while True:
                item = self.ui_queue.get_nowait()
                kind = item[0]

                if kind == "WAKE_TRIGGERED":
                    self.set_status("AURA ACTIVATED", GOLD)
                    if not self.busy:
                        self.set_busy(True)
                        self.thinking_widget = self.add_thinking()

                elif kind == "WAKE_NOTICE":
                    self.add_message(str(item[1]))
                    if self.busy:
                        self.remove_thinking()
                        self.set_busy(False)
                    if self.wake_enabled:
                        self.set_status("WAKE WORD ACTIVE", GREEN)

                elif kind == "WAKE_STOPPED":
                    self.wake_enabled = False
                    if self.busy:
                        self.remove_thinking()
                        self.set_busy(False)
                    self.wake_button.configure(
                        text="JARVIS WAKE: OFF", bg=PANEL_LIGHT, fg=GOLD_BRIGHT)
                    if not self.closing:
                        self.set_status("SYSTEM READY", GREEN)

                elif kind == "SPEECH_STOPPED":
                    self.set_status("SPEECH INTERRUPTED", GREEN)

                elif kind == "RESPONSE":
                    self.remove_thinking()
                    result = self.clean_response(item[1])
                    self.add_message(result or "Command processed.")
                    self.set_busy(False)
                    self.update_mode_buttons()

                elif kind == "FOLLOWUP_WAIT":
                    self.set_busy(True)
                    self.set_status("LISTENING FOR FOLLOW-UP", GOLD)

                elif kind == "LISTEN_RETRY":
                    self.set_status("LISTENING — I'M HERE", GOLD)

                elif kind == "CONVERSATION_END":
                    self.remove_thinking()
                    self.set_busy(False)
                    if self.wake_enabled:
                        self.set_status("HEY JARVIS STANDBY", GREEN)

                elif kind == "VOICE_TEXT":
                    self.remove_thinking()
                    self.add_message(item[1], "YOU")
                    self.set_status("THINKING", GOLD)

                elif kind == "MODE":
                    self.update_mode_buttons()
                    if item[1] in ("voice", "hybrid"):
                        self.root.after(250, self.start_wake_listener)
                    else:
                        self.stop_wake_listener()

                elif kind == "ERROR":
                    self.remove_thinking()
                    self.add_message("Error: " + str(item[1]))
                    self.set_busy(False)

        except queue.Empty:
            pass
        if not self.closing:
            self.root.after(100, self.check_queue)

    @staticmethod
    def clean_response(result):
        result = str(result or "").strip()
        if result.startswith("AURA:"):
            result = result[5:].strip()
        if result.startswith("YOU:"):
            result = result[4:].strip()
        return result

    # ------------------------------------------------------
    # Status indicator
    # ------------------------------------------------------
    def set_status(self, text, color):
        # Defensive guard prevents a crash if a widget is not yet available.
        if not hasattr(self, "status_text") or not hasattr(self, "status_dot"):
            return
        try:
            if self.status_text.winfo_exists():
                self.status_text.configure(text=text, fg=color)
            if self.status_dot.winfo_exists():
                self.status_dot.configure(fg=color)
        except tk.TclError:
            pass

    # ------------------------------------------------------
    # Clear conversation
    # ------------------------------------------------------
    def clear_chat(self):
        if self.busy:
            return
        for widget in self.chat_frame.winfo_children():
            widget.destroy()
        self.thinking_widget = None
        self.add_message("Conversation cleared. How can I help you?")

    # ------------------------------------------------------
    # Background, tray and Windows startup
    # ------------------------------------------------------
    def _auto_start_wake(self):
        if (not self.closing
                and getattr(aura, "MODE", "hybrid") in ("voice", "hybrid")):
            self.start_wake_listener()

    def _startup_script_path(self):
        appdata = os.environ.get("APPDATA")
        if not appdata:
            return None
        startup = (Path(appdata) / "Microsoft" / "Windows" / "Start Menu"
                   / "Programs" / "Startup")
        return startup / "AURA Assistant.vbs"

    def startup_enabled(self):
        path = self._startup_script_path()
        return bool(path and path.exists())

    def toggle_windows_startup(self):
        path = self._startup_script_path()
        if not path:
            self.add_message("Windows Startup folder could not be found.")
            return
        try:
            if path.exists():
                path.unlink()
                self.add_message("AURA will no longer launch automatically with Windows.")
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                pythonw = Path(sys.executable).with_name("pythonw.exe")
                if not pythonw.exists():
                    pythonw = Path(sys.executable)
                script = Path(__file__).resolve()
                content = (
                    'Set WshShell = CreateObject("WScript.Shell")\n'
                    f'WshShell.CurrentDirectory = "{script.parent}"\n'
                    f'WshShell.Run """{pythonw}"" ""{script}""", 0, False\n')
                path.write_text(content, encoding="utf-8")
                self.add_message(
                    "AURA will now launch in the background when Windows starts.")
        except Exception as error:
            self.add_message(f"Could not update Windows startup: {error}")

    def _tray_show(self, icon=None, item=None):
        if not self.closing:
            self.root.after(0, self.show_window)

    def show_window(self):
        try:
            self.root.deiconify()
            self.root.state("zoomed")
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            pass

    def _tray_toggle_wake(self, icon=None, item=None):
        if self.wake_enabled:
            self.root.after(0, self.stop_wake_listener)
        else:
            self.root.after(0, self.start_wake_listener)

    def _tray_toggle_startup(self, icon=None, item=None):
        self.root.after(0, self.toggle_windows_startup)

    def _tray_exit(self, icon=None, item=None):
        self.root.after(0, self.exit_app)

    def _start_tray(self):
        if self.tray_icon is not None:
            return True
        try:
            import pystray
            from PIL import Image, ImageDraw
            image = Image.new("RGBA", (64, 64), (9, 10, 12, 255))
            draw = ImageDraw.Draw(image)
            draw.ellipse((4, 4, 60, 60), outline=(214, 179, 106, 255), width=3)
            draw.ellipse((11, 11, 53, 53), outline=(128, 99, 47, 255), width=2)
            draw.text((23, 13), "A", fill=(243, 217, 156, 255))
            menu = pystray.Menu(
                pystray.MenuItem("Open AURA", self._tray_show, default=True),
                pystray.MenuItem("Pause / Resume Hey Jarvis",
                                 self._tray_toggle_wake),
                pystray.MenuItem(
                    "Start with Windows", self._tray_toggle_startup,
                    checked=lambda item: self.startup_enabled()),
                pystray.MenuItem("Exit AURA", self._tray_exit))
            self.tray_icon = pystray.Icon(
                "AURA", image, "AURA — Hey Jarvis is active", menu)
            self.tray_thread = threading.Thread(
                target=self.tray_icon.run, daemon=True,
                name="AURA-System-Tray")
            self.tray_thread.start()
            self._tray_available = True
            return True
        except Exception as error:
            self._tray_available = False
            self.add_message(
                f"System tray unavailable ({error}). AURA will minimise to taskbar.")
            return False

    def close_app(self):
        """Hide the window; keep AURA and the wake listener running."""
        if self.closing:
            return
        self._start_tray()
        try:
            if self.tray_icon is not None:
                self.root.withdraw()
            else:
                self.root.iconify()
            if self.wake_enabled:
                self.set_status("BACKGROUND • HEY JARVIS ACTIVE", GREEN)
        except tk.TclError:
            pass

    def exit_app(self):
        self.closing = True
        self.wake_enabled = False
        self.wake_stop_event.set()
        try:
            if self.tray_icon is not None:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass


if __name__ == "__main__":
    root = tk.Tk()
    app = AuraGUI(root)
    root.mainloop()
