import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import winsound
from dataclasses import dataclass
from enum import Enum, auto


class Mode(Enum):
    WORK = auto()
    SHORT_BREAK = auto()
    LONG_BREAK = auto()


@dataclass
class Config:
    work_minutes: int = 25
    short_break_minutes: int = 5
    long_break_minutes: int = 15
    sessions_before_long_break: int = 4


class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟 - Pomodoro Timer")
        self.root.geometry("400x420")
        self.root.resizable(False, False)
        self.root.configure(bg="#2c2c2c")

        self.config = Config()
        self.mode = Mode.WORK
        self.session_count = 0
        self.remaining_seconds = self.config.work_minutes * 60
        self.running = False
        self.paused = False

        self._build_ui()
        self._update_display()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI construction ──────────────────────────────────────────

    def _build_ui(self):
        # Title
        self.title_label = tk.Label(
            self.root, text="番茄钟", font=("微软雅黑", 22, "bold"),
            bg="#2c2c2c", fg="#ff6b6b"
        )
        self.title_label.pack(pady=(20, 5))

        # Mode indicator
        self.mode_label = tk.Label(
            self.root, text="工作中", font=("微软雅黑", 13),
            bg="#2c2c2c", fg="#ffd93d"
        )
        self.mode_label.pack()

        # Timer display
        timer_frame = tk.Frame(self.root, bg="#3a3a3a",
                               highlightbackground="#555555", highlightthickness=2)
        timer_frame.pack(pady=15)

        self.timer_label = tk.Label(
            timer_frame, text="25:00", font=("Consolas", 52, "bold"),
            bg="#3a3a3a", fg="#ffffff", padx=40, pady=20
        )
        self.timer_label.pack()

        # Session info
        self.session_label = tk.Label(
            self.root, text="已完成 0 个番茄", font=("微软雅黑", 10),
            bg="#2c2c2c", fg="#aaaaaa"
        )
        self.session_label.pack(pady=(8, 5))

        # Progress
        self.progress = ttk.Progressbar(self.root, length=320, mode="determinate")
        self.progress.pack(pady=(0, 12))

        # Buttons
        btn_frame = tk.Frame(self.root, bg="#2c2c2c")
        btn_frame.pack(pady=5)

        self.start_btn = tk.Button(
            btn_frame, text="▶  开始", command=self._toggle_timer,
            font=("微软雅黑", 12, "bold"), bg="#4ecdc4", fg="white",
            activebackground="#45b7aa", activeforeground="white",
            relief=tk.FLAT, padx=22, pady=6, cursor="hand2", bd=0
        )
        self.start_btn.pack(side=tk.LEFT, padx=6)

        self.reset_btn = tk.Button(
            btn_frame, text="↺  重置", command=self._reset,
            font=("微软雅黑", 12, "bold"), bg="#e74c3c", fg="white",
            activebackground="#c0392b", activeforeground="white",
            relief=tk.FLAT, padx=22, pady=6, cursor="hand2", bd=0
        )
        self.reset_btn.pack(side=tk.LEFT, padx=6)

        # Settings
        settings_frame = tk.Frame(self.root, bg="#2c2c2c")
        settings_frame.pack(pady=18)

        self._make_spin_row(settings_frame, 0, "工作时长 (分):", "25", 1, 120, "work")
        self._make_spin_row(settings_frame, 1, "短休息 (分):", "5", 1, 30, "short")
        self._make_spin_row(settings_frame, 2, "长休息 (分):", "15", 5, 60, "long")

    def _make_spin_row(self, parent, row, label, default, lo, hi, tag):
        tk.Label(parent, text=label, font=("微软雅黑", 9),
                 bg="#2c2c2c", fg="#cccccc").grid(
            row=row, column=0, sticky="e", padx=(0, 8), pady=2)
        var = tk.StringVar(value=default)
        setattr(self, f"{tag}_var", var)
        sp = tk.Spinbox(
            parent, from_=lo, to=hi, textvariable=var, width=6,
            font=("微软雅黑", 9), justify="center",
            state="readonly", readonlybackground="#3a3a3a",
            buttonbackground="#555555", foreground="white"
        )
        sp.grid(row=row, column=1, sticky="w", pady=2)
        var.trace_add("write", lambda *_, t=tag: self._on_config_change(t))

    # ── Config ───────────────────────────────────────────────────

    def _on_config_change(self, tag):
        """Apply config changes, resetting the timer if idle."""
        try:
            val = int(getattr(self, f"{tag}_var").get())
            if tag == "work":
                self.config.work_minutes = val
            elif tag == "short":
                self.config.short_break_minutes = val
            else:
                self.config.long_break_minutes = val
            if not self.running:
                self._reset_to_work()
        except (ValueError, tk.TclError):
            pass

    def _reset_to_work(self):
        self.mode = Mode.WORK
        self.remaining_seconds = self.config.work_minutes * 60
        self._update_display()

    # ── Timer controls ───────────────────────────────────────────

    def _toggle_timer(self):
        if not self.running:
            self._start()
        elif self.paused:
            self._resume()
        else:
            self._pause()

    def _start(self):
        self.running = True
        self.paused = False
        self.start_btn.config(text="⏸  暂停", bg="#f39c12",
                              activebackground="#e67e22")
        threading.Thread(target=self._countdown, daemon=True).start()

    def _pause(self):
        self.paused = True
        self.start_btn.config(text="▶  继续", bg="#2ecc71",
                              activebackground="#27ae60")

    def _resume(self):
        self.paused = False
        self.start_btn.config(text="⏸  暂停", bg="#f39c12",
                              activebackground="#e67e22")

    def _reset(self):
        self.running = False
        self.paused = False
        self.session_count = 0
        self.start_btn.config(text="▶  开始", bg="#4ecdc4",
                              activebackground="#45b7aa")
        self._reset_to_work()

    # ── Countdown thread ─────────────────────────────────────────

    def _countdown(self):
        while self.running and self.remaining_seconds > 0:
            if not self.paused:
                time.sleep(1)
                self.remaining_seconds -= 1
                self.root.after(0, self._update_display)
            else:
                time.sleep(0.1)

        if self.running:
            self.root.after(0, self._on_timer_finish)

    # ── Finish handler ───────────────────────────────────────────

    def _on_timer_finish(self):
        self.running = False
        self.paused = False
        self.start_btn.config(text="▶  开始", bg="#4ecdc4",
                              activebackground="#45b7aa")

        if self.mode == Mode.WORK:
            self.session_count += 1
            if self.session_count % self.config.sessions_before_long_break == 0:
                self.mode = Mode.LONG_BREAK
                self.remaining_seconds = self.config.long_break_minutes * 60
                tip = (f"完成 {self.config.sessions_before_long_break} 个番茄！\n"
                       f"长休息 {self.config.long_break_minutes} 分钟~")
            else:
                self.mode = Mode.SHORT_BREAK
                self.remaining_seconds = self.config.short_break_minutes * 60
                tip = (f"第 {self.session_count} 个番茄完成！\n"
                       f"休息 {self.config.short_break_minutes} 分钟~")
        else:
            self.mode = Mode.WORK
            self.remaining_seconds = self.config.work_minutes * 60
            tip = f"休息结束，开始第 {self.session_count + 1} 个番茄吧！"

        self._update_display()

        # Sound alert
        self._play_alert()

        # Bring window to front, then show dialog
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(100, lambda: self.root.attributes("-topmost", False))
        self.root.after(200, lambda: messagebox.showinfo("番茄钟", tip))

    def _play_alert(self):
        def _alert():
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            for _ in range(3):
                winsound.Beep(880, 180)
                time.sleep(0.12)
        threading.Thread(target=_alert, daemon=True).start()

    # ── Display ──────────────────────────────────────────────────

    def _update_display(self):
        mins, secs = divmod(self.remaining_seconds, 60)
        self.timer_label.config(text=f"{mins:02d}:{secs:02d}")

        if self.mode == Mode.WORK:
            self.mode_label.config(text="工作中", fg="#ff6b6b")
            total = self.config.work_minutes * 60
        elif self.mode == Mode.SHORT_BREAK:
            self.mode_label.config(text="☕ 短休息", fg="#4ecdc4")
            total = self.config.short_break_minutes * 60
        else:
            self.mode_label.config(text="🌴 长休息", fg="#2ecc71")
            total = self.config.long_break_minutes * 60

        elapsed = total - self.remaining_seconds
        self.progress["value"] = (elapsed / total) * 100 if total > 0 else 0

        self.session_label.config(text=f"已完成 {self.session_count} 个番茄")

    # ── Close ────────────────────────────────────────────────────

    def _on_close(self):
        self.running = False
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PomodoroApp().run()
