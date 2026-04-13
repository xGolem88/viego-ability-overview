import time
import queue
import threading
import os
import sys
import subprocess
import tkinter as tk
from tkinter import filedialog, scrolledtext


class ControlGUI:
    @staticmethod
    def get_default_kd_output_dir():
        user_home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
        return os.path.join(user_home, "Documents", "League of Legends", "Replays", "kd_events")

    def __init__(self, test_mode=False, initialize_fn=None, watch_fn=None, report_fn=None, lockfile_path=None):
        self.test_mode = test_mode
        self.initialize_fn = initialize_fn
        self.watch_fn = watch_fn
        self.report_fn = report_fn
        self.lockfile_path = lockfile_path or r"C:\Riot Games\League of Legends\lockfile"

        self.root = tk.Tk()
        self.root.title("Viego Ability Overview Control")
        self.root.geometry("880x460")
        self.root.minsize(760, 380)

        self.colors = {
            "bg": "#121417",
            "panel": "#1b1f24",
            "text": "#f3f5f7",
            "muted": "#9aa4af",
            "accent": "#2ea043",
            "accent_hover": "#3fb950",
            "danger": "#cc3e4a",
            "danger_hover": "#da4a56",
            "border": "#2a3138",
            "log_bg": "#0f1318",
        }
        self.font_main = ("Segoe UI", 10)
        self.font_button = ("Segoe UI Semibold", 10)

        self.root.configure(bg=self.colors["bg"])

        self.log_queue = queue.Queue()
        self.worker_thread = None
        self.highlights_thread = None
        self.stop_event = threading.Event()
        self.is_closing = False
        self.flush_job = None
        self.include_ultimates = tk.BooleanVar(value=False)
        self.save_kd_events = tk.BooleanVar(value=False)
        self.kd_output_dir = self.get_default_kd_output_dir()

        toolbar = tk.Frame(self.root, bg=self.colors["panel"], highlightthickness=1, highlightbackground=self.colors["border"])
        toolbar.pack(fill=tk.X, padx=12, pady=(12, 8))

        self.start_btn = tk.Button(
            toolbar,
            text="Start Watch",
            width=14,
            command=self.start_watch,
            font=self.font_button,
            fg=self.colors["text"],
            bg=self.colors["accent"],
            activeforeground=self.colors["text"],
            activebackground=self.colors["accent_hover"],
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.start_btn.pack(side=tk.LEFT, padx=(10, 8), pady=10)

        self.stop_btn = tk.Button(
            toolbar,
            text="Stop Watch",
            width=14,
            command=self.stop_watch,
            state=tk.DISABLED,
            font=self.font_button,
            fg=self.colors["text"],
            bg=self.colors["danger"],
            activeforeground=self.colors["text"],
            activebackground=self.colors["danger_hover"],
            disabledforeground="#6f7781",
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 8), pady=10)

        self.clear_btn = tk.Button(
            toolbar,
            text="Clear Log",
            width=14,
            command=self.clear_log,
            font=self.font_button,
            fg=self.colors["text"],
            bg="#4a5561",
            activeforeground=self.colors["text"],
            activebackground="#5a6571",
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.clear_btn.pack(side=tk.LEFT, padx=(0, 8), pady=10)

        self.path_btn = tk.Button(
            toolbar,
            text="Set League path",
            width=14,
            command=self.set_league_path,
            font=self.font_button,
            fg=self.colors["text"],
            bg="#4a5561",
            activeforeground=self.colors["text"],
            activebackground="#5a6571",
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.path_btn.pack(side=tk.LEFT, padx=(0, 8), pady=10)

        mode_text = "Mode: test data" if self.test_mode else "Mode: live client"
        mode_label = tk.Label(
            toolbar,
            text=mode_text,
            font=("Segoe UI", 10),
            fg=self.colors["muted"],
            bg=self.colors["panel"],
        )
        mode_label.pack(side=tk.LEFT, padx=(14, 0), pady=10)

        options_frame = tk.Frame(self.root, bg=self.colors["panel"], highlightthickness=1, highlightbackground=self.colors["border"])
        options_frame.pack(fill=tk.X, padx=12, pady=(0, 8))

        options_caption = tk.Label(
            options_frame,
            text="Options:",
            font=("Segoe UI", 9, "bold"),
            fg=self.colors["muted"],
            bg=self.colors["panel"],
        )
        options_caption.pack(side=tk.LEFT, padx=(10, 6), pady=8)

        self.ultimates_check = tk.Checkbutton(
            options_frame,
            text="Include Ultimates",
            variable=self.include_ultimates,
            font=self.font_main,
            fg=self.colors["text"],
            bg=self.colors["panel"],
            activeforeground=self.colors["text"],
            activebackground=self.colors["panel"],
            selectcolor=self.colors["bg"],
            relief=tk.FLAT,
            bd=0,
            cursor="hand2",
        )
        self.ultimates_check.pack(side=tk.LEFT, padx=(10, 0), pady=8)

        self.kd_events_check = tk.Checkbutton(
            options_frame,
            text="Save Match Highlights",
            variable=self.save_kd_events,
            font=self.font_main,
            fg=self.colors["text"],
            bg=self.colors["panel"],
            activeforeground=self.colors["text"],
            activebackground=self.colors["panel"],
            selectcolor=self.colors["bg"],
            relief=tk.FLAT,
            bd=0,
            cursor="hand2",
        )
        self.kd_events_check.pack(side=tk.LEFT, padx=(14, 0), pady=8)

        self.kd_folder_btn = tk.Button(
            options_frame,
            text="Set Highlights folder",
            width=14,
            command=self.set_kd_output_dir,
            font=self.font_button,
            fg=self.colors["text"],
            bg="#4a5561",
            activeforeground=self.colors["text"],
            activebackground="#5a6571",
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
        )
        self.kd_folder_btn.pack(side=tk.LEFT, padx=(10, 0), pady=8)

        highlights_actions = tk.Frame(options_frame, bg=self.colors["panel"])
        highlights_actions.pack(side=tk.RIGHT, padx=(10, 10), pady=6, anchor="e")

        self.create_highlights_btn = tk.Button(
            highlights_actions,
            text="Create match highlights",
            width=22,
            command=self.create_match_highlights,
            font=self.font_button,
            fg=self.colors["text"],
            bg="#4a5561",
            activeforeground=self.colors["text"],
            activebackground="#5a6571",
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
        )
        self.create_highlights_btn.pack(anchor="e")

        self.create_highlights_note = tk.Label(
            highlights_actions,
            text="Requires League client replay mode and can take a few minutes.",
            font=("Segoe UI", 8),
            fg=self.colors["muted"],
            bg=self.colors["panel"],
            justify="right",
            anchor="e",
            wraplength=300,
        )
        self.create_highlights_note.pack(anchor="e", pady=(4, 0))

        kd_path_frame = tk.Frame(self.root, bg=self.colors["panel"], highlightthickness=1, highlightbackground=self.colors["border"])
        kd_path_frame.pack(fill=tk.X, padx=12, pady=(0, 8))

        kd_path_caption = tk.Label(
            kd_path_frame,
            text="Match Highlights folder:",
            font=("Segoe UI", 9, "bold"),
            fg=self.colors["muted"],
            bg=self.colors["panel"],
        )
        kd_path_caption.pack(side=tk.LEFT, padx=(10, 6), pady=8)

        self.kd_path_value = tk.Label(
            kd_path_frame,
            text=self.kd_output_dir,
            font=("Consolas", 9),
            fg=self.colors["text"],
            bg=self.colors["panel"],
            anchor="w",
        )
        self.kd_path_value.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10), pady=8)

        path_frame = tk.Frame(self.root, bg=self.colors["panel"], highlightthickness=1, highlightbackground=self.colors["border"])
        path_frame.pack(fill=tk.X, padx=12, pady=(0, 8))

        path_caption = tk.Label(
            path_frame,
            text="League of Legends path:",
            font=("Segoe UI", 9, "bold"),
            fg=self.colors["muted"],
            bg=self.colors["panel"],
        )
        path_caption.pack(side=tk.LEFT, padx=(10, 6), pady=8)

        self.path_value = tk.Label(
            path_frame,
            text=os.path.dirname(self.lockfile_path),
            font=("Consolas", 9),
            fg=self.colors["text"],
            bg=self.colors["panel"],
            anchor="w",
        )
        self.path_value.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10), pady=8)

        self.log_text = scrolledtext.ScrolledText(
            self.root,
            wrap=tk.WORD,
            state=tk.DISABLED,
            bg=self.colors["log_bg"],
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            selectbackground="#29538f",
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 10),
            padx=10,
            pady=10,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

        self._bind_button_hover(self.start_btn, self.colors["accent"], self.colors["accent_hover"])
        self._bind_button_hover(self.stop_btn, self.colors["danger"], self.colors["danger_hover"])
        self._bind_button_hover(self.clear_btn, "#4a5561", "#5a6571")
        self._bind_button_hover(self.path_btn, "#4a5561", "#5a6571")
        self._bind_button_hover(self.kd_folder_btn, "#4a5561", "#5a6571")
        self._bind_button_hover(self.create_highlights_btn, "#4a5561", "#5a6571")

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.flush_job = self.root.after(100, self.flush_log_queue)

        self.log("GUI ready. Click 'Start Watch' to begin monitoring game phases.")
        self.log("Make sure to set the correct League of Legends path.")

    def _bind_button_hover(self, button, normal_bg, hover_bg):
        def on_enter(_event):
            if str(button["state"]) != tk.DISABLED:
                button.configure(bg=hover_bg)

        def on_leave(_event):
            if str(button["state"]) != tk.DISABLED:
                button.configure(bg=normal_bg)

        button.bind("<Enter>", on_enter)
        button.bind("<Leave>", on_leave)

    def log(self, message):
        ts = time.strftime("%H:%M:%S")
        self.log_queue.put(f"[{ts}] {message}")

    def flush_log_queue(self):
        if self.is_closing:
            return

        while True:
            try:
                msg = self.log_queue.get_nowait()
            except queue.Empty:
                break

            try:
                self.log_text.configure(state=tk.NORMAL)
                self.log_text.insert(tk.END, msg + "\n")
                self.log_text.see(tk.END)
                self.log_text.configure(state=tk.DISABLED)
            except tk.TclError:
                return

        try:
            if self.root.winfo_exists() and not self.is_closing:
                self.flush_job = self.root.after(100, self.flush_log_queue)
        except tk.TclError:
            return

    def clear_log(self):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def set_league_path(self):
        if self.is_closing:
            return

        initial_dir = os.path.dirname(self.lockfile_path) if self.lockfile_path else r"C:\Riot Games\League of Legends"
        selected_dir = filedialog.askdirectory(
            parent=self.root,
            title="Select League of Legends folder",
            initialdir=initial_dir,
        )
        if not selected_dir:
            return

        self.lockfile_path = os.path.join(selected_dir, "lockfile")
        self.path_value.configure(text=os.path.dirname(self.lockfile_path))
        self.log(f"Updated League of Legends path: {os.path.dirname(self.lockfile_path)}")

    def set_kd_output_dir(self):
        if self.is_closing:
            return

        selected_dir = filedialog.askdirectory(
            parent=self.root,
            title="Select Match Highlights folder",
            initialdir=self.kd_output_dir,
        )
        if not selected_dir:
            return

        self.kd_output_dir = selected_dir
        self.kd_path_value.configure(text=self.kd_output_dir)
        self.log(f"Updated Match Highlights folder: {self.kd_output_dir}")

    def create_match_highlights(self):
        if self.is_closing:
            return

        if self.highlights_thread and self.highlights_thread.is_alive():
            self.log("Match highlights creation is already running.")
            return

        selected_file = filedialog.askopenfilename(
            parent=self.root,
            title="Select K/D events JSON file",
            initialdir=self.get_default_kd_output_dir(),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not selected_file:
            return

        script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_highlights_postprocess.py")
        if not os.path.exists(script_path):
            self.log(f"Error: postprocess script not found: {script_path}")
            return

        self.create_highlights_btn.configure(state=tk.DISABLED)
        self.log(f"Starting match highlights creation for: {selected_file}")
        self.highlights_thread = threading.Thread(
            target=self._run_highlights_postprocess,
            args=(script_path, selected_file),
            daemon=True,
        )
        self.highlights_thread.start()

    def _run_highlights_postprocess(self, script_path, selected_file):
        cmd = [
            sys.executable,
            script_path,
            "--kd-json",
            selected_file,
            "--lockfile-path",
            self.lockfile_path,
            "--try-download-if-missing",
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.stdout:
                for line in result.stdout.splitlines():
                    if line.strip():
                        self.log(line)
            if result.stderr:
                for line in result.stderr.splitlines():
                    if line.strip():
                        self.log(f"stderr: {line}")

            if result.returncode == 0:
                self.log("Match highlights creation finished successfully.")
            else:
                self.log(f"Match highlights creation failed with exit code {result.returncode}.")
        except Exception as e:
            self.log(f"Error while creating match highlights: {e}")
        finally:
            if not self.is_closing:
                try:
                    if self.root.winfo_exists():
                        self.root.after(0, lambda: self.create_highlights_btn.configure(state=tk.NORMAL))
                except tk.TclError:
                    pass

    def set_running_ui(self, is_running):
        if is_running:
            self.start_btn.configure(state=tk.DISABLED)
            self.stop_btn.configure(state=tk.NORMAL)
            self.path_btn.configure(state=tk.DISABLED)
            self.kd_folder_btn.configure(state=tk.DISABLED)
            self.kd_events_check.configure(state=tk.DISABLED)
            self.ultimates_check.configure(state=tk.DISABLED)
            self.create_highlights_btn.configure(state=tk.DISABLED)
        else:
            self.start_btn.configure(state=tk.NORMAL if not self.is_closing else tk.DISABLED)
            self.stop_btn.configure(state=tk.DISABLED)
            self.path_btn.configure(state=tk.NORMAL if not self.is_closing else tk.DISABLED)
            kd_state = tk.NORMAL if not self.is_closing else tk.DISABLED
            self.kd_folder_btn.configure(state=kd_state)
            self.kd_events_check.configure(state=kd_state)
            self.ultimates_check.configure(state=kd_state)
            if self.highlights_thread and self.highlights_thread.is_alive():
                self.create_highlights_btn.configure(state=tk.DISABLED)
            else:
                self.create_highlights_btn.configure(state=kd_state)

    def disable_all_controls(self):
        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.DISABLED)
        self.path_btn.configure(state=tk.DISABLED)
        self.clear_btn.configure(state=tk.DISABLED)
        self.kd_folder_btn.configure(state=tk.DISABLED)
        self.kd_events_check.configure(state=tk.DISABLED)
        self.ultimates_check.configure(state=tk.DISABLED)
        self.create_highlights_btn.configure(state=tk.DISABLED)

    def start_watch(self):
        if self.is_closing:
            return

        if self.worker_thread and self.worker_thread.is_alive():
            self.log("Watcher is already running.")
            return

        self.stop_event.clear()
        self.set_running_ui(True)
        self.worker_thread = threading.Thread(target=self.worker_main, daemon=True)
        self.worker_thread.start()
        self.log("Started watcher thread.")

    def stop_watch(self):
        if not (self.worker_thread and self.worker_thread.is_alive()):
            self.log("Watcher is not running.")
            return

        self.stop_event.set()
        self.log("Stop requested. Waiting for watcher loop to exit...")

    def worker_main(self):
        try:
            if not self.initialize_fn or not self.watch_fn or not self.report_fn:
                raise RuntimeError("ControlGUI requires initialize_fn, watch_fn, and report_fn callbacks")

            lcu, champion_data = self.initialize_fn(
                test_mode=self.test_mode,
                log=self.log,
                lockfile_path=self.lockfile_path,
            )
            self.log("Starting to watch the client for game phases...")

            def on_game_found(result):
                if not self.stop_event.is_set():
                    self.report_fn(champion_data, result, log=self.log, include_ultimates=self.include_ultimates.get())

            self.watch_fn(
                lcu,
                stop_event=self.stop_event,
                log=self.log,
                lockfile_path=self.lockfile_path,
                on_game_found=on_game_found,
                save_kd_events=self.save_kd_events.get(),
                kd_output_dir=self.kd_output_dir,
            )
        except Exception as e:
            self.log(f"Error: {e}")
        finally:
            if not self.is_closing:
                try:
                    if self.root.winfo_exists():
                        self.root.after(0, lambda: self.set_running_ui(False))
                except tk.TclError:
                    pass
            self.log("Watcher thread finished.")

    def on_close(self):
        if self.is_closing:
            return

        self.is_closing = True
        self.stop_event.set()
        self.disable_all_controls()
        self.log("Closing application. Waiting for watcher to stop...")
        self._try_finalize_close()

    def _try_finalize_close(self):
        if self.worker_thread and self.worker_thread.is_alive():
            try:
                if self.root.winfo_exists():
                    self.root.after(100, self._try_finalize_close)
            except tk.TclError:
                return
            return

        try:
            if self.flush_job is not None and self.root.winfo_exists():
                self.root.after_cancel(self.flush_job)
        except tk.TclError:
            pass

        try:
            if self.root.winfo_exists():
                self.root.destroy()
        except tk.TclError:
            pass

    def run(self):
        self.root.mainloop()
