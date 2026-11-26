import customtkinter as ctk
import os
from tkinter import filedialog, messagebox
from config import logger, get_text, FONT_SIZE, load_settings, save_settings_data


def validate_settings_values(work_time: int, short_break: int, long_break: int, cycles: int, font_size: int) -> None:
    """Validate numeric settings values; raise ValueError if invalid."""
    if any(v <= 0 for v in (work_time, short_break, long_break, cycles)):
        raise ValueError("non_positive")
    if not (10 <= font_size <= 24):
        raise ValueError("font_range")


class SettingsView(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)

        self.settings = self.load_settings()

        # Header (Fixed at top)
        self.header_label = ctk.CTkLabel(self, text=get_text("settings_title"), font=ctk.CTkFont(size=24, weight="bold"))
        self.header_label.pack(pady=(20, 10))

        # Use a Scrollable Frame for the form to prevent clipping
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        # Form Container inside scrollable frame
        self.form_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.form_frame.pack(fill="both", expand=True, padx=20)
        self.form_frame.grid_columnconfigure(0, weight=1)
        self.form_frame.grid_columnconfigure(1, weight=1)

        # Time Settings
        self.work_time_var = ctk.StringVar(value=str(self.settings.get("work_time", 25)))
        self.short_break_var = ctk.StringVar(value=str(self.settings.get("short_break", 5)))
        self.long_break_var = ctk.StringVar(value=str(self.settings.get("long_break", 15)))
        self.cycles_var = ctk.StringVar(value=str(self.settings.get("cycles_before_long_break", 4)))
        self.font_size_var = ctk.IntVar(value=self.settings.get("font_size", 14))
        self.music_path_var = ctk.StringVar(value=self.settings.get("custom_music_path", ""))
        self.alarm_path_var = ctk.StringVar(value=self.settings.get("custom_alarm_path", ""))

        self.create_input(self.form_frame, 0, get_text("work_time"), self.work_time_var)
        self.create_input(self.form_frame, 1, get_text("short_break"), self.short_break_var)
        self.create_input(self.form_frame, 2, get_text("long_break"), self.long_break_var)
        self.create_input(self.form_frame, 3, get_text("cycles"), self.cycles_var)

        # Font Size Slider
        ctk.CTkLabel(self.form_frame, text=get_text("font_size_label"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).grid(row=4, column=0, sticky="w", pady=10, padx=10)
        self.font_slider = ctk.CTkSlider(self.form_frame, from_=10, to=24, number_of_steps=14, variable=self.font_size_var)
        self.font_slider.grid(row=4, column=1, sticky="w", pady=10, padx=10)
        self.font_size_label_val = ctk.CTkLabel(self.form_frame, textvariable=self.font_size_var, font=ctk.CTkFont(size=FONT_SIZE))
        self.font_size_label_val.grid(row=4, column=1, sticky="e", padx=(0, 0))

        # Toggles
        self.sound_var = ctk.BooleanVar(value=self.settings.get("sound", True))
        self.tray_var = ctk.BooleanVar(value=self.settings.get("minimize_to_tray", True))
        self.auto_break_var = ctk.BooleanVar(value=self.settings.get("auto_start_break", False))
        self.lofi_var = ctk.BooleanVar(value=self.settings.get("play_lofi", False))

        self.sound_switch = ctk.CTkSwitch(self.form_frame, text=get_text("sound"), variable=self.sound_var, font=ctk.CTkFont(size=FONT_SIZE))
        self.sound_switch.grid(row=5, column=0, pady=15, sticky="w")

        self.tray_switch = ctk.CTkSwitch(self.form_frame, text=get_text("minimize_to_tray"), variable=self.tray_var, font=ctk.CTkFont(size=FONT_SIZE))
        self.tray_switch.grid(row=5, column=1, pady=15, padx=20, sticky="w")

        self.auto_break_switch = ctk.CTkSwitch(self.form_frame, text=get_text("auto_break"), variable=self.auto_break_var, font=ctk.CTkFont(size=FONT_SIZE))
        self.auto_break_switch.grid(row=6, column=0, pady=10, sticky="w")

        self.lofi_switch = ctk.CTkSwitch(self.form_frame, text=get_text("lofi"), variable=self.lofi_var, font=ctk.CTkFont(size=FONT_SIZE))
        self.lofi_switch.grid(row=6, column=1, pady=10, padx=20, sticky="w")

        # Custom Music & Alarm Pickers
        self.music_label = self._create_audio_picker(
            row=7,
            btn_text=get_text("select_music_btn"),
            display_text=self.get_music_display_text(),
            command=self.select_custom_music,
        )
        self.alarm_label = self._create_audio_picker(
            row=8,
            btn_text=get_text("select_alarm_btn"),
            display_text=self.get_alarm_display_text(),
            command=self.select_custom_alarm,
        )

        # Blocked Sites Input
        ctk.CTkLabel(self.form_frame, text=get_text("blocked_sites_label"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).grid(row=9, column=0, columnspan=2, pady=(20, 5), sticky="w")
        self.blocked_sites_var = ctk.StringVar(value=self.settings.get("blocked_sites", "youtube.com, instagram.com, tiktok.com"))
        self.blocked_sites_entry = ctk.CTkEntry(self.form_frame, textvariable=self.blocked_sites_var, width=400, font=ctk.CTkFont(size=FONT_SIZE))
        self.blocked_sites_entry.grid(row=10, column=0, columnspan=2, pady=5, sticky="w", ipadx=5)

        # Language Selector
        ctk.CTkLabel(self.form_frame, text=get_text("language_label"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).grid(row=11, column=0, pady=(20, 5), sticky="w")
        self.lang_var = ctk.StringVar(value=self.settings.get("language", "uz"))
        self.lang_menu = ctk.CTkOptionMenu(self.form_frame, variable=self.lang_var, values=["uz", "ru", "en"], width=100, font=ctk.CTkFont(size=FONT_SIZE))
        self.lang_menu.grid(row=11, column=1, pady=(20, 5), sticky="w")

        # Save Button
        self.save_btn = ctk.CTkButton(self.form_frame, text=get_text("save_btn"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold"), fg_color="#03DAC6", text_color="black", hover_color="#018786", command=self.save_settings)
        self.save_btn.grid(row=12, column=0, columnspan=2, pady=40, ipadx=30, ipady=8)

    def _create_audio_picker(self, row: int, btn_text: str, display_text: str, command):
        is_dark = ctk.get_appearance_mode() == "Dark"
        frame = ctk.CTkFrame(self.form_frame, fg_color="gray20" if is_dark else "gray90")
        frame.grid(row=row, column=0, columnspan=2, pady=8, padx=10, sticky="ew")

        btn = ctk.CTkButton(frame, text=btn_text, font=ctk.CTkFont(size=FONT_SIZE, weight="bold"), command=command, width=200)
        btn.pack(side="left", padx=10, pady=10)

        label = ctk.CTkLabel(frame, text=display_text, font=ctk.CTkFont(size=FONT_SIZE - 2), text_color="#BB86FC" if is_dark else "#6200EE")
        label.pack(side="left", padx=10, pady=10)
        return label

    def select_custom_music(self):
        file_path = filedialog.askopenfilename(
            title=get_text("select_music_btn"),
            filetypes=[(get_text("music_files"), "*.mp3 *.wav")]
        )
        if file_path:
            self.music_path_var.set(file_path)
            self.music_label.configure(text=self.get_music_display_text())
            logger.info(f"Yangi musiqa tanlandi: {file_path}")

    def select_custom_alarm(self):
        file_path = filedialog.askopenfilename(
            title=get_text("select_alarm_btn"),
            filetypes=[(get_text("music_files"), "*.mp3 *.wav")]
        )
        if file_path:
            self.alarm_path_var.set(file_path)
            self.alarm_label.configure(text=self.get_alarm_display_text())
            logger.info(f"Yangi budilnik tanlandi: {file_path}")

    def get_music_display_text(self):
        path = self.music_path_var.get()
        if not path:
            return "Standard Lo-Fi"
        return f"{get_text('current_music_label')} {os.path.basename(path)}"

    def get_alarm_display_text(self):
        path = self.alarm_path_var.get()
        if not path:
            return get_text("default_alarm_label")
        return f"{get_text('current_alarm_label')} {os.path.basename(path)}"

    def create_input(self, parent, row, label_text, var):
        ctk.CTkLabel(parent, text=label_text, font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).grid(row=row, column=0, sticky="w", pady=15, padx=10)
        entry = ctk.CTkEntry(parent, textvariable=var, width=100, font=ctk.CTkFont(size=FONT_SIZE))
        entry.grid(row=row, column=1, sticky="e", pady=15, padx=10)

    def load_settings(self):
        return load_settings()

    def save_settings(self):
        try:
            work_time = int(self.work_time_var.get())
            short_break = int(self.short_break_var.get())
            long_break = int(self.long_break_var.get())
            cycles = int(self.cycles_var.get())
            font_size = int(self.font_size_var.get())

            validate_settings_values(work_time, short_break, long_break, cycles, font_size)

            new_lang = self.lang_var.get()
            new_settings = {
                "work_time": work_time,
                "short_break": short_break,
                "long_break": long_break,
                "cycles_before_long_break": cycles,
                "sound": self.sound_var.get(),
                "minimize_to_tray": self.tray_var.get(),
                "auto_start_break": self.auto_break_var.get(),
                "play_lofi": self.lofi_var.get(),
                "blocked_sites": self.blocked_sites_var.get(),
                "language": new_lang,
                "font_size": font_size,
                "custom_music_path": self.music_path_var.get(),
                "custom_alarm_path": self.alarm_path_var.get()
            }
            save_settings_data(new_settings)

            import config
            lang_or_font_changed = (config.CURRENT_LANGUAGE != new_lang or config.FONT_SIZE != font_size)
            config.CURRENT_LANGUAGE = new_lang
            config.FONT_SIZE = font_size

            app = self.winfo_toplevel()
            timer_running = hasattr(app, 'timer_view') and app.timer_view and app.timer_view.is_running

            if timer_running and lang_or_font_changed:
                messagebox.showinfo(get_text("saved_title"), get_text("saved_msg_timer_running"), parent=app)
            else:
                messagebox.showinfo(get_text("saved_title"), get_text("saved_msg"), parent=app)

            logger.info("Foydalanuvchi sozlamalari yangilandi.")

            if hasattr(app, 'timer_view') and app.timer_view:
                app.timer_view.reload_settings()
            if hasattr(app, 'tray_manager') and app.tray_manager:
                app.tray_manager.refresh_menu()

            if lang_or_font_changed and not timer_running and hasattr(app, 'show_main_app'):
                app.show_main_app()
                try:
                    app.tabview.set(get_text("tab_settings"))
                except Exception:
                    pass

        except ValueError as ve:
            msg_key = "error_positive_number" if str(ve) == "non_positive" else "error_number"
            messagebox.showerror(get_text("error"), get_text(msg_key), parent=self.winfo_toplevel())
        except Exception:
            logger.error("Sozlamalarni saqlashda xato", exc_info=True)
            messagebox.showerror(get_text("error"), get_text("error_save"), parent=self.winfo_toplevel())
