import customtkinter as ctk
import os
from views.login_view import LoginView
from database import init_db
from config import DEFAULT_THEME, THEMES, QUOTES_PATH, ICON_PATH, logger, get_text, load_settings, save_settings_data
import controllers.audio_player as audio
from controllers.tray_manager import TrayManager

# Initialize database
try:
    init_db()
    logger.info("Database initialized successfully.")
except Exception:
    logger.error("Failed to initialize database", exc_info=True)

# Setup initial appearance from saved settings (fallback to .env DEFAULT_THEME)
_initial_theme = load_settings().get("theme", DEFAULT_THEME)
ctk.set_appearance_mode("Dark" if _initial_theme == "AMOLED" else _initial_theme)
ctk.set_default_color_theme("blue")


class PomodoroApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.report_callback_exception = self.handle_exception
        self.current_theme = load_settings().get("theme", DEFAULT_THEME)
        if self.current_theme == "AMOLED":
            self.configure(fg_color=THEMES["AMOLED"]["bg"])

        self.title(get_text("login_title"))
        if os.path.exists(ICON_PATH):
            try:
                self.iconbitmap(ICON_PATH)
            except Exception:
                pass
        self.geometry("1100x750")
        self.minsize(900, 600)

        # Oynani to'liq ekranga yoyib (maximize) ochish
        self.after(0, lambda: self.state('zoomed'))

        self.current_user = None
        self.tray_manager = TrayManager(
            on_show=lambda: self.after(0, self.restore_from_tray),
            on_toggle_timer=lambda: self.after(0, self._tray_toggle_timer),
            on_exit=lambda: self.after(0, self.quit_app),
        )
        self.tray_manager.start()

        # Handle window close cleanly (minimize to tray if enabled)
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Center window
        self.center_window()

        # Start looking like login
        from database import get_saved_session
        saved_user = get_saved_session()
        if saved_user:
            logger.info(f"Auto-login found for user: {saved_user['username']}")
            self.on_login_success(saved_user)
        else:
            self.show_login()

    def _stop_active_timer_and_audio(self):
        if hasattr(self, 'timer_view') and self.timer_view:
            self.timer_view.is_running = False
            if self.timer_view.timer_id:
                self.timer_view.after_cancel(self.timer_view.timer_id)
                self.timer_view.timer_id = None
            if getattr(self.timer_view, 'focus_enforcer_id', None):
                self.timer_view.after_cancel(self.timer_view.focus_enforcer_id)
                self.timer_view.focus_enforcer_id = None
        audio.stop_lofi()
        audio.stop_alarm()

    def restore_from_tray(self):
        self.deiconify()
        self.state('zoomed')
        self.lift()
        self.focus_force()

    def _tray_toggle_timer(self):
        if hasattr(self, 'timer_view') and self.timer_view and self.timer_view.winfo_exists():
            self.timer_view.toggle_timer()

    def on_closing(self):
        if load_settings().get("minimize_to_tray", True) and self.tray_manager and self.tray_manager.is_running:
            self.withdraw()
            return
        self.quit_app()

    def quit_app(self):
        try:
            self._stop_active_timer_and_audio()
            if self.tray_manager:
                self.tray_manager.stop()
            for after_id in self.tk.call('after', 'info'):
                self.after_cancel(after_id)
        except Exception:
            pass

        self.destroy()
        import sys
        sys.exit(0)

    def center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        frm_width = self.winfo_rootx() - self.winfo_x()
        win_width = width + 2 * frm_width
        height = self.winfo_height()
        titlebar_height = self.winfo_rooty() - self.winfo_y()
        win_height = height + titlebar_height + frm_width
        x = self.winfo_screenwidth() // 2 - win_width // 2
        y = self.winfo_screenheight() // 2 - win_height // 2
        self.geometry('{}x{}+{}+{}'.format(width, height, x, y))

    def show_login(self):
        self.clear_window()
        self.login_view = LoginView(self, self.on_login_success)
        self.login_view.pack(fill="both", expand=True)

    def on_login_success(self, user):
        from database import save_session
        save_session(user)
        self.current_user = user
        logger.info(f"User logged in: {user['username']}")
        self.show_main_app()

    def apply_theme(self, internal_theme: str):
        self.current_theme = internal_theme
        if internal_theme == "AMOLED":
            ctk.set_appearance_mode("Dark")
            self.configure(fg_color=THEMES["AMOLED"]["bg"])
        else:
            ctk.set_appearance_mode(internal_theme)
            self.configure(fg_color=("gray92", "gray14"))
        try:
            save_settings_data({"theme": internal_theme})
        except Exception:
            logger.error("Failed to persist theme setting", exc_info=True)
        if hasattr(self, 'stats_view') and self.stats_view.winfo_exists():
            self.stats_view.refresh_stats()

    def show_main_app(self):
        self.clear_window()

        # Header Area
        header = ctk.CTkFrame(self, height=60)
        header.pack(fill="x", padx=20, pady=(20, 10))

        user_info = f"👤 {self.current_user['username']}  |  🏆 {get_text('level')}: {self.current_user['level']}  |  ⚡ {get_text('xp')}: {self.current_user['xp']}"
        from config import FONT_SIZE
        self.header_user_label = ctk.CTkLabel(header, text=user_info, font=ctk.CTkFont(size=FONT_SIZE + 2, weight="bold"))
        self.header_user_label.pack(side="left", padx=20, pady=10)

        def do_logout():
            from database import clear_session
            self._stop_active_timer_and_audio()
            clear_session()
            logger.info("User logged out explicitly.")
            self.current_user = None
            self.show_login()

        logout_btn = ctk.CTkButton(header, text=get_text("logout_btn"), width=70, fg_color="#CF6679", hover_color="#B00020", command=do_logout)
        logout_btn.pack(side="right", padx=15, pady=10)

        # Theme Selector
        themes_map = {
            get_text("theme_system"): "System",
            get_text("theme_dark"): "Dark",
            get_text("theme_light"): "Light",
            get_text("theme_amoled"): "AMOLED"
        }
        reverse_themes_map = {v: k for k, v in themes_map.items()}

        def change_theme(ui_theme):
            internal_theme = themes_map.get(ui_theme, "Dark")
            self.apply_theme(internal_theme)

        theme_menu = ctk.CTkOptionMenu(header, values=list(themes_map.keys()), command=change_theme, width=90)
        theme_menu.pack(side="right", padx=10, pady=10)
        theme_menu.set(reverse_themes_map.get(self.current_theme, get_text("theme_dark")))

        # Content Split Layout with Tabs
        self.tabview = ctk.CTkTabview(self, fg_color="transparent")
        self.tabview.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.tab_home = self.tabview.add(get_text("tab_dashboard"))
        self.tab_stats = self.tabview.add(get_text("tab_analytics"))
        self.tab_settings = self.tabview.add(get_text("tab_settings"))
        self.tab_home.grid_columnconfigure(0, weight=1)
        self.tab_home.grid_columnconfigure(1, weight=1)
        self.tab_home.grid_rowconfigure(0, weight=1)

        # Views Imports
        from views.timer_view import TimerView
        from views.tasks_view import TasksView
        from views.stats_view import StatsView
        from views.settings_view import SettingsView

        # Add Timer Left
        self.timer_view = TimerView(self.tab_home, self.current_user, self.on_session_complete, self.on_timer_pause)
        self.timer_view.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Add Tasks Right
        self.tasks_view = TasksView(self.tab_home, self.current_user, self.on_task_select)
        self.tasks_view.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        # Analytics View
        self.tab_stats.grid_columnconfigure(0, weight=1)
        self.tab_stats.grid_rowconfigure(0, weight=1)
        self.stats_view = StatsView(self.tab_stats, self.current_user)
        self.stats_view.grid(row=0, column=0, sticky="nsew")

        # Settings View
        self.tab_settings.grid_columnconfigure(0, weight=1)
        self.tab_settings.grid_rowconfigure(0, weight=1)
        self.settings_view = SettingsView(self.tab_settings)
        self.settings_view.grid(row=0, column=0, sticky="nsew")

    def on_task_select(self, task):
        self.timer_view.update_task(task)

    def on_timer_pause(self, mode=None, time_left=None):
        logger.info(f"Taymer to'xtatildi (Pause). Rejim: {mode}, Qolgan vaqt: {time_left}s")

    def on_session_complete(self, duration_minutes, task, is_focus, start_time=None):
        from database import add_session, update_user_xp, increment_task_pomodoro, get_connection
        from tkinter import messagebox
        import json, random

        task_id = task['id'] if task else None

        if is_focus:
            # Save session with accurate start_time
            add_session(self.current_user['id'], task_id, duration_minutes, 100.0, start_time=start_time)

            # Gamification XP update (10 XP per minute)
            xp_gained = duration_minutes * 10
            update_user_xp(self.current_user['id'], xp_gained)

            # Task update
            if task_id:
                increment_task_pomodoro(task_id)
                self.tasks_view.refresh_tasks()

            # Fetch updated user details for UI refresh
            conn = get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT level, xp FROM users WHERE id = ?", (self.current_user['id'],))
                res = cursor.fetchone()
            finally:
                conn.close()

            if res:
                self.current_user['level'] = res[0]
                self.current_user['xp'] = res[1]

            # Refresh header dynamically without destroying UI
            if hasattr(self, 'header_user_label') and self.header_user_label.winfo_exists():
                self.header_user_label.configure(text=f"👤 {self.current_user['username']}  |  🏆 {get_text('level')}: {self.current_user['level']}  |  ⚡ {get_text('xp')}: {self.current_user['xp']}")

            # Refresh stats without recreating the stats view manually
            if hasattr(self, 'stats_view') and self.stats_view.winfo_exists():
                self.stats_view.refresh_stats()

            # Load motivational quote
            try:
                with open(QUOTES_PATH, "r", encoding="utf-8") as f:
                    quotes = json.load(f)
                    quote = random.choice(quotes)
            except Exception:
                quote = get_text("quote_default")

            msg = f"{get_text('pomodoro_finished_msg_1')} {duration_minutes} {get_text('pomodoro_finished_msg_2')} +{xp_gained} {get_text('pomodoro_finished_msg_3')}\n\n💡 \"{quote}\""
            messagebox.showinfo(get_text("pomodoro_finished"), msg, parent=self.winfo_toplevel())

    def handle_exception(self, exc_type, exc_value, traceback_obj):
        logger.error("UI Xatolik yuz berdi:", exc_info=(exc_type, exc_value, traceback_obj))

    def clear_window(self):
        for widget in self.winfo_children():
            widget.destroy()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    try:
        logger.info("Pomodoro App is starting...")
        app = PomodoroApp()
        app.mainloop()
    except Exception:
        logger.critical("Kutilmagan xatolik bilan yopildi!", exc_info=True)
