import customtkinter as ctk
import datetime
import os
import re
import threading
import time
import tkinter.messagebox as msgbox
from typing import Optional
from config import ICON_PATH, logger, get_text, FONT_SIZE, load_settings, save_settings_data
import controllers.blocker as blocker
import controllers.audio_player as audio

BROWSER_IDENTIFIERS = ('chrome', 'edge', 'firefox', 'brave', 'yandex', 'opera', 'vivaldi')


class TimerView(ctk.CTkFrame):
    def __init__(self, master, current_user, on_session_complete, on_pause_event):
        super().__init__(master)

        self.current_user = current_user
        self.on_session_complete = on_session_complete
        self.on_pause_event = on_pause_event

        self.settings = self.load_settings()
        self.pomodoro_cycle_count = 0
        self.current_mode = 'work'
        self.session_start_time = None

        self.time_left = self.settings["work_time"] * 60
        self.is_running = False
        self.is_break = False
        self.timer_id = None
        self.focus_enforcer_id = None
        self._focus_check_running = False
        self.current_task = None

        # UI Elements
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.header_label = ctk.CTkLabel(self, text=get_text("focus_time"), font=ctk.CTkFont(size=FONT_SIZE + 10, weight="bold"))
        self.header_label.grid(row=0, column=0, pady=(20, 10))

        self.task_label = ctk.CTkLabel(self, text=get_text("no_task_selected"), font=ctk.CTkFont(size=FONT_SIZE + 2), text_color="gray", wraplength=420)
        self.task_label.grid(row=1, column=0, pady=(0, 20))

        mins, secs = divmod(self.time_left, 60)
        self.time_display = ctk.CTkLabel(
            self,
            text=f"{mins:02d}:{secs:02d}",
            width=280,
            font=ctk.CTkFont(family="Consolas", size=80, weight="bold"),
        )
        self.time_display.grid(row=2, column=0, pady=10)

        # Buttons (fixed widths prevent horizontal jumping when label text changes)
        self.btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.btn_frame.grid(row=3, column=0, pady=20)

        self.start_btn = ctk.CTkButton(self.btn_frame, text=get_text("start"), font=ctk.CTkFont(size=FONT_SIZE + 2, weight="bold"), width=145, height=40, command=self.toggle_timer)
        self.start_btn.grid(row=0, column=0, padx=5)

        self.reset_btn = ctk.CTkButton(self.btn_frame, text=get_text("reset"), font=ctk.CTkFont(size=FONT_SIZE + 2), width=130, height=40, fg_color="gray", hover_color="darkgray", command=self.reset_timer)
        self.reset_btn.grid(row=0, column=1, padx=5)

        self.widget_btn = ctk.CTkButton(self.btn_frame, text=get_text("widget"), font=ctk.CTkFont(size=FONT_SIZE + 2), width=110, height=40, fg_color="#333333", hover_color="#555555", command=self.open_mini_widget)
        self.widget_btn.grid(row=0, column=2, padx=5)

        # Modes
        self.mode_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.mode_frame.grid(row=4, column=0, pady=10)

        self.pomodoro_btn = ctk.CTkButton(self.mode_frame, text=get_text("pomodoro"), width=100, fg_color="#BB86FC" if ctk.get_appearance_mode() == "Dark" else "#6200EE", command=lambda: self.set_mode('work', False))
        self.pomodoro_btn.grid(row=0, column=0, padx=5)

        self.short_break_btn = ctk.CTkButton(self.mode_frame, text=get_text("short_break_mode"), width=100, fg_color="transparent", border_width=1, command=lambda: self.set_mode('short', True))
        self.short_break_btn.grid(row=0, column=1, padx=5)

        self.long_break_btn = ctk.CTkButton(self.mode_frame, text=get_text("long_break_mode"), width=100, fg_color="transparent", border_width=1, command=lambda: self.set_mode('long', True))
        self.long_break_btn.grid(row=0, column=2, padx=5)

        # Cycle info and Music toggle
        self.info_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.info_frame.grid(row=5, column=0, pady=5)

        self.cycle_label = ctk.CTkLabel(self.info_frame, text=f"{get_text('current_cycles')} {self.pomodoro_cycle_count} / {self.settings['cycles_before_long_break']}", text_color="gray", font=ctk.CTkFont(size=FONT_SIZE - 2))
        self.cycle_label.pack(side="left", padx=10)

        self.lofi_var = ctk.BooleanVar(value=self.settings.get("play_lofi", False))
        self.lofi_dash_switch = ctk.CTkSwitch(self.info_frame, text=get_text("lofi"), variable=self.lofi_var, font=ctk.CTkFont(size=FONT_SIZE - 2), command=self.on_dash_lofi_toggle)
        self.lofi_dash_switch.pack(side="left", padx=10)

        # Check for saved state after startup
        self.after(500, self.check_saved_state)

    def _show_notification(self, title: str, message: str):
        """Show Windows toast notification via winotify in a guarded daemon thread."""
        def _notify():
            try:
                from winotify import Notification
                toast = Notification(
                    app_id="Pomodoro Pro",
                    title=title,
                    msg=message,
                    icon=ICON_PATH if os.path.exists(ICON_PATH) else "",
                )
                toast.show()
            except Exception as e:
                logger.debug(f"Toast notification skipped: {e}")

        threading.Thread(target=_notify, daemon=True).start()

    def _mode_duration_minutes(self, mode: str) -> int:
        if mode == 'work':
            return int(self.settings.get("work_time", 25))
        if mode == 'short':
            return int(self.settings.get("short_break", 5))
        return int(self.settings.get("long_break", 15))

    def check_saved_state(self):
        if not self.winfo_exists():
            return
        from database import get_timer_state
        state = get_timer_state(self.current_user['id'])
        if state and (state.get('cycle_count', 0) > 0 or state.get('mode', 'work') != 'work'):
            msg_text = get_text("ask_resume_state").format(cycle=state['cycle_count'])
            ans = msgbox.askyesno("Pomodoro Pro", msg_text, parent=self.winfo_toplevel())
            if ans:
                self.pomodoro_cycle_count = state['cycle_count']
                self.cycle_label.configure(text=f"{get_text('current_cycles')} {self.pomodoro_cycle_count} / {self.settings['cycles_before_long_break']}")
                mode = state.get('mode', 'work')
                is_break = (mode != 'work')
                self.set_mode(mode, is_break)

                # Fetch and restore the task
                task_id = state.get('task_id')
                if task_id:
                    from database import get_connection
                    import sqlite3
                    conn = get_connection()
                    conn.row_factory = sqlite3.Row
                    try:
                        cursor = conn.cursor()
                        cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
                        row = cursor.fetchone()
                        if row:
                            self.update_task(dict(row))
                    finally:
                        conn.close()

    def save_current_state(self, manual_mode=None):
        from database import save_timer_state
        task_id = self.current_task['id'] if self.current_task else None
        mode = manual_mode or self.current_mode
        save_timer_state(self.current_user['id'], task_id, self.pomodoro_cycle_count, mode)

    def on_dash_lofi_toggle(self):
        val = self.lofi_var.get()
        logger.info(f"Dashboard: Musiqa holati o'zgardi: {val}")
        try:
            save_settings_data({"play_lofi": val})
            self.settings["play_lofi"] = val
        except Exception as e:
            logger.error(f"Dashboard settings update fail: {e}")

        # Immediate audio action if running
        if self.is_running and not self.is_break:
            if val:
                audio.play_lofi(self.settings.get("custom_music_path"))
            else:
                audio.stop_lofi()
        elif not self.is_running and not val:
            audio.stop_lofi()

    def load_settings(self):
        return load_settings()

    def reload_settings(self):
        """Refresh settings without interrupting an active timer."""
        self.settings = self.load_settings()
        self.lofi_var.set(self.settings.get("play_lofi", False))
        self.cycle_label.configure(
            text=f"{get_text('current_cycles')} {self.pomodoro_cycle_count} / {self.settings['cycles_before_long_break']}"
        )
        if not self.is_running:
            self.time_left = self._mode_duration_minutes(self.current_mode) * 60
            mins, secs = divmod(self.time_left, 60)
            self.time_display.configure(text=f"{mins:02d}:{secs:02d}")

    def update_task(self, task):
        self.current_task = task
        if task:
            self.task_label.configure(text=f"{get_text('current_task')} {task['title']}")
        else:
            self.task_label.configure(text=get_text("no_task_selected"))

    def toggle_timer(self):
        if not self.is_running:
            audio.stop_alarm()
            self.settings = self.load_settings()
            self.is_running = True
            if not self.is_break and self.session_start_time is None:
                self.session_start_time = datetime.datetime.now()
            logger.info(f"Taymer ishga tushirildi. Rejim: {self.current_mode}, Vaqt: {self.time_left}s")
            self.start_btn.configure(text=get_text("pause"), fg_color="#CF6679", hover_color="#B00020")

            # --- Focus Mode Action (no fullscreen/topmost toggle to prevent UI flicker) ---
            if not self.is_break:
                if self.settings.get("play_lofi", False):
                    audio.play_lofi(self.settings.get("custom_music_path"))
                blocked_sites = self.settings.get("blocked_sites", "")
                if blocked_sites:
                    blocker.block_websites(blocked_sites)

                # Start tracking active browser windows for blocker
                self._enforce_focus_mode()

            self.run_timer()
        else:
            self.is_running = False
            self.on_pause_event(self.current_mode, self.time_left)
            self.start_btn.configure(text=get_text("resume"), fg_color="#1f6aa5", hover_color="#144870")

            audio.stop_lofi()
            blocker.unblock_websites(self.settings.get("blocked_sites", ""))

            if self.timer_id:
                self.after_cancel(self.timer_id)
                self.timer_id = None
            if self.focus_enforcer_id:
                self.after_cancel(self.focus_enforcer_id)
                self.focus_enforcer_id = None

    def run_timer(self):
        if not self.winfo_exists():
            return

        if self.time_left > 0 and self.is_running:
            mins, secs = divmod(self.time_left, 60)
            time_str = f"{mins:02d}:{secs:02d}"
            self.time_display.configure(text=time_str)

            # Update mini widget if it is open
            if hasattr(self, 'widget_time_label') and self.widget_time_label.winfo_exists():
                self.widget_time_label.configure(text=time_str)

            # Update system tray tooltip if available
            app = self.winfo_toplevel()
            if hasattr(app, 'tray_manager') and app.tray_manager:
                app.tray_manager.update_title(f"Pomodoro Pro - {time_str}")

            self.time_left -= 1
            self.timer_id = self.after(1000, self.run_timer)
        elif self.time_left == 0 and self.is_running:
            self.is_running = False
            self.time_display.configure(text="00:00")
            self.start_btn.configure(text=get_text("start"), fg_color="#1f6aa5")

            audio.stop_lofi()
            blocker.unblock_websites(self.settings.get("blocked_sites", ""))
            if self.focus_enforcer_id:
                self.after_cancel(self.focus_enforcer_id)
                self.focus_enforcer_id = None

            self._show_notification("Pomodoro Pro", get_text("timer_finished"))

            # Start looping alarm until the user dismisses the completion dialog
            sound_enabled = self.settings.get("sound", True)
            if sound_enabled:
                audio.play_alarm(self.settings.get("custom_alarm_path"))

            # Determine duration of completed session using active mode
            duration_minutes = self._mode_duration_minutes(self.current_mode)
            started_at = self.session_start_time
            self.session_start_time = None

            # Notify completion to master UI (shows OK dialog for focus sessions)
            try:
                self.on_session_complete(duration_minutes, self.current_task, not self.is_break, started_at)
            finally:
                if not self.is_break:
                    audio.stop_alarm()

            # Interactive Smart Cycle Logic
            if not self.is_break:
                self.pomodoro_cycle_count += 1
                self.cycle_label.configure(text=f"{get_text('current_cycles')} {self.pomodoro_cycle_count} / {self.settings['cycles_before_long_break']}")

                # Check if it's time for a Long Break
                if self.pomodoro_cycle_count >= self.settings["cycles_before_long_break"]:
                    self.pomodoro_cycle_count = 0
                    msg_text = get_text("ask_start_break_long").format(minutes=self.settings["long_break"])
                    next_mode = 'long'
                else:
                    msg_text = get_text("ask_start_break_short").format(minutes=self.settings["short_break"])
                    next_mode = 'short'

                # Store new mode before prompt/auto-start
                self.save_current_state(next_mode)

                if self.settings.get("auto_start_break", False):
                    self.set_mode(next_mode, True)
                    self.toggle_timer()
                else:
                    ans = msgbox.askyesno(get_text("pomodoro_finished"), msg_text, parent=self.winfo_toplevel())
                    self.set_mode(next_mode, True)
                    if ans:
                        self.toggle_timer()

            else:  # It was a break session
                msg_text = get_text("ask_start_work").format(cycle=self.pomodoro_cycle_count + 1)
                self.save_current_state('work')

                try:
                    ans = msgbox.askyesno(get_text("timer_finished"), msg_text, parent=self.winfo_toplevel())
                finally:
                    audio.stop_alarm()
                self.set_mode('work', False)
                if ans:
                    self.toggle_timer()

    def _enforce_focus_mode(self):
        if not self.is_running or self.is_break or not self.winfo_exists():
            return

        blocked_sites = self.settings.get("blocked_sites", "")
        if blocked_sites and not self._focus_check_running:
            keywords = blocker.extract_keywords(blocked_sites)
            if keywords:
                self._focus_check_running = True
                t = threading.Thread(target=self._scan_and_close_blocked, args=(keywords,), daemon=True)
                t.start()

        # Schedule the next check
        if self.is_running and not self.is_break:
            self.focus_enforcer_id = self.after(2000, self._enforce_focus_mode)

    def _scan_and_close_blocked(self, keywords):
        """Scan visible browser windows in a background thread to keep UI responsive."""
        com_initialized = False
        try:
            import ctypes
            import ctypes.wintypes
            import pyautogui
            import uiautomation as auto

            try:
                import comtypes
                comtypes.CoInitialize()
                com_initialized = True
            except Exception:
                pass

            user32 = ctypes.windll.user32
            EnumWindows = user32.EnumWindows
            EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
            GetWindowText = user32.GetWindowTextW
            GetWindowTextLength = user32.GetWindowTextLengthW
            IsWindowVisible = user32.IsWindowVisible
            GetWindowThreadProcessId = user32.GetWindowThreadProcessId
            current_pid = os.getpid()

            def matches_keyword(text: str) -> Optional[str]:
                for kw in keywords:
                    if re.search(rf'(?:^|[^a-z0-9]){re.escape(kw)}(?:$|[^a-z0-9])', text):
                        return kw
                return None

            def close_tab(hwnd, reason=""):
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE only if minimized
                user32.SetForegroundWindow(hwnd)
                time.sleep(0.1)
                pyautogui.hotkey('ctrl', 'w')
                logger.info(f"Ctrl+W yuborildi: {reason} yopilmoqda...")

                def restore_focus():
                    if not self.winfo_exists():
                        return
                    main_win = self.winfo_toplevel()
                    if main_win.state() == 'iconic':
                        main_win.deiconify()
                    main_win.lift()
                    main_win.focus_force()

                self.after(0, restore_focus)

            def foreach_window(hwnd, lParam):
                if not IsWindowVisible(hwnd):
                    return True

                pid = ctypes.wintypes.DWORD()
                GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == current_pid:
                    return True

                length = GetWindowTextLength(hwnd)
                if length <= 0:
                    return True

                buff = ctypes.create_unicode_buffer(length + 1)
                GetWindowText(hwnd, buff, length + 1)
                title_lower = buff.value.lower()

                # Only inspect browser windows so we never send Ctrl+W to editors/other apps
                is_browser = any(b in title_lower for b in BROWSER_IDENTIFIERS)
                if not is_browser:
                    return True

                matched_kw = matches_keyword(title_lower)
                if matched_kw:
                    logger.info(f"Bloklangan sayt aniqlandi (title): {title_lower} (mos keldi: {matched_kw})")
                    close_tab(hwnd, f"'{title_lower}' sarlavhasi")
                    return False

                try:
                    win = auto.WindowControl(Name=buff.value, searchDepth=1)
                    if win.Exists(0, 0):
                        edit = win.EditControl()
                        if edit.Exists(0, 0):
                            url = edit.GetValuePattern().Value.lower()
                            matched_url_kw = matches_keyword(url)
                            if matched_url_kw:
                                logger.info(f"Bloklangan sayt aniqlandi (URL): {url} oynada: {title_lower} (mos keldi: {matched_url_kw})")
                                close_tab(hwnd, f"URL '{url}'")
                                return False
                except Exception:
                    pass

                return True

            EnumWindows(EnumWindowsProc(foreach_window), 0)
        except Exception as e:
            logger.error(f"Oynani tekshirishda xato: {e}")
        finally:
            if com_initialized:
                try:
                    import comtypes
                    comtypes.CoUninitialize()
                except Exception:
                    pass
            self._focus_check_running = False

    def reset_timer(self):
        self.is_running = False
        self.session_start_time = None
        self.settings = self.load_settings()  # reload settings dynamically

        if self.timer_id:
            self.after_cancel(self.timer_id)
            self.timer_id = None
        if self.focus_enforcer_id:
            self.after_cancel(self.focus_enforcer_id)
            self.focus_enforcer_id = None

        audio.stop_lofi()
        audio.stop_alarm()
        blocker.unblock_websites(self.settings.get("blocked_sites", ""))

        self.time_left = self._mode_duration_minutes(self.current_mode) * 60

        mins, secs = divmod(self.time_left, 60)
        time_str = f"{mins:02d}:{secs:02d}"
        self.time_display.configure(text=time_str)
        if hasattr(self, 'widget_time_label') and self.widget_time_label.winfo_exists():
            self.widget_time_label.configure(text=time_str)
        self.start_btn.configure(text=get_text("start"), fg_color="#1f6aa5")

        self.cycle_label.configure(text=f"{get_text('current_cycles')} {self.pomodoro_cycle_count} / {self.settings['cycles_before_long_break']}")

    def set_mode(self, mode, is_break):
        logger.info(f"Taymer rejimi almashtirildi: {mode}, is_break: {is_break}")
        self.current_mode = mode
        self.is_break = is_break
        self.reset_timer()

        # UI updates for buttons
        primary_color = "#BB86FC" if ctk.get_appearance_mode() == "Dark" else "#6200EE"

        if mode == 'work':
            self.header_label.configure(text=get_text("focus_time"))
            self.pomodoro_btn.configure(fg_color=primary_color, border_width=0)
            self.short_break_btn.configure(fg_color="transparent", border_width=1)
            self.long_break_btn.configure(fg_color="transparent", border_width=1)
        elif mode == 'short':
            self.header_label.configure(text=get_text("short_break_mode"))
            self.pomodoro_btn.configure(fg_color="transparent", border_width=1)
            self.short_break_btn.configure(fg_color=primary_color, border_width=0)
            self.long_break_btn.configure(fg_color="transparent", border_width=1)
        elif mode == 'long':
            self.header_label.configure(text=get_text("long_break_mode"))
            self.pomodoro_btn.configure(fg_color="transparent", border_width=1)
            self.short_break_btn.configure(fg_color="transparent", border_width=1)
            self.long_break_btn.configure(fg_color=primary_color, border_width=0)

        self.save_current_state()

    def open_mini_widget(self):
        # Hide Main Window
        main_win = self.winfo_toplevel()
        main_win.withdraw()

        # Create Mini Widget Window
        self.mini_widget = ctk.CTkToplevel(self)
        self.mini_widget.title(get_text("pomodoro_widget"))
        self.mini_widget.geometry("220x80+100+100")  # Small size, fixed pos
        self.mini_widget.attributes('-topmost', True)
        self.mini_widget.overrideredirect(True)  # Remove windows native borders
        self.mini_widget.configure(fg_color="#1E1E1E")

        # Allow dragging the widget
        def start_move(event):
            self.mini_widget.x = event.x
            self.mini_widget.y = event.y

        def stop_move(event):
            self.mini_widget.x = None
            self.mini_widget.y = None

        def do_move(event):
            x = self.mini_widget.winfo_x() - self.mini_widget.x + event.x
            y = self.mini_widget.winfo_y() - self.mini_widget.y + event.y
            self.mini_widget.geometry(f"+{x}+{y}")

        self.mini_widget.bind("<ButtonPress-1>", start_move)
        self.mini_widget.bind("<ButtonRelease-1>", stop_move)
        self.mini_widget.bind("<B1-Motion>", do_move)

        # Widget Layout
        self.mini_widget.grid_columnconfigure(0, weight=1)

        mins, secs = divmod(self.time_left, 60)
        self.widget_time_label = ctk.CTkLabel(self.mini_widget, text=f"{mins:02d}:{secs:02d}", font=ctk.CTkFont(size=24, weight="bold"))
        self.widget_time_label.grid(row=0, column=0, columnspan=2, pady=(10, 5))

        def widget_toggle():
            self.toggle_timer()
            w_btn.configure(text=get_text("pause") if self.is_running else get_text("resume"))

        def restore_main():
            self.mini_widget.destroy()
            main_win.deiconify()
            main_win.state('zoomed')

        w_btn = ctk.CTkButton(self.mini_widget, text=get_text("pause") if self.is_running else get_text("resume"), width=60, height=24, command=widget_toggle)
        w_btn.grid(row=1, column=0, padx=5, pady=5)

        r_btn = ctk.CTkButton(self.mini_widget, text=get_text("maximize"), width=100, height=24, fg_color="#333333", command=restore_main)
        r_btn.grid(row=1, column=1, padx=5, pady=5)
