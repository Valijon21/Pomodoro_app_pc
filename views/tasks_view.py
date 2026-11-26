import customtkinter as ctk
from tkinter import messagebox
from database import add_task, get_tasks, update_task, delete_task, update_task_status
from config import get_text, FONT_SIZE, logger


class TasksView(ctk.CTkFrame):
    def __init__(self, master, current_user, on_task_select):
        super().__init__(master)
        self.current_user = current_user
        self.on_task_select = on_task_select
        self.tasks = []
        self.selected_task_id = None

        # UI Layout
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Header
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(15, 5), padx=15)

        ctk.CTkLabel(self.header_frame, text=get_text("tasks_title"), font=ctk.CTkFont(size=FONT_SIZE + 6, weight="bold")).pack(side="left")

        self.add_btn = ctk.CTkButton(self.header_frame, text=get_text("add_btn"), width=100, font=ctk.CTkFont(size=FONT_SIZE), command=self.show_add_task_dialog)
        self.add_btn.pack(side="right")

        # Scrollable Tasks List
        self.scrollable_frame = ctk.CTkScrollableFrame(self)
        self.scrollable_frame.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))

        self.refresh_tasks()

    def refresh_tasks(self):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()

        self.tasks = get_tasks(self.current_user['id'])

        if not self.tasks:
            ctk.CTkLabel(self.scrollable_frame, text=get_text("no_tasks"), text_color="gray").pack(pady=40)
            return

        for task in self.tasks:
            self.create_task_widget(task)

    def create_task_widget(self, task):
        # Determine colors by priority
        if task['priority'] == "High":
            border_color = "#CF6679"  # Red
        elif task['priority'] == "Medium":
            border_color = "#FFB300"  # Yellow
        else:
            border_color = "#03DAC6"  # Green

        task_frame = ctk.CTkFrame(self.scrollable_frame, border_width=1, border_color=border_color)
        task_frame.pack(fill="x", pady=6, padx=5)

        # Title
        title_font = ctk.CTkFont(size=FONT_SIZE, overstrike=(task['status'] == "Done"))
        title_label = ctk.CTkLabel(task_frame, text=task['title'], font=title_font)
        title_label.pack(side="left", padx=(15, 10), pady=12)

        # Tag Badge
        raw_tag = task.get('tag', 'General')
        tag_map = {
            'Work': 'tag_work',
            'Study': 'tag_study',
            'Sport': 'tag_sport',
            'Personal': 'tag_personal',
            'General': 'tag_general',
            '💼 Ish': 'tag_work',
            "📚 O'qish": 'tag_study',
            '💪 Sport': 'tag_sport',
            '💡 Personal': 'tag_personal',
        }
        tag_key = tag_map.get(raw_tag, f"tag_{raw_tag.lower()}")
        translated_tag = get_text(tag_key) if get_text(tag_key) != tag_key else raw_tag

        ctk.CTkLabel(task_frame, text=f" {translated_tag} ", font=ctk.CTkFont(size=11), fg_color="#333333", text_color="#A0A0A0", corner_radius=4).pack(side="left", padx=5)

        # Info Badges
        pomo_label = ctk.CTkLabel(task_frame, text=f"🍅 {task['pomodoro_count']}", font=ctk.CTkFont(size=FONT_SIZE - 2, weight="bold"))
        pomo_label.pack(side="left", padx=10)

        # Delete & Edit buttons
        del_btn = ctk.CTkButton(task_frame, text="🗑️", width=32, height=28, fg_color="#CF6679", hover_color="#B00020", command=lambda t=task: self.confirm_delete(t))
        del_btn.pack(side="right", padx=(4, 10), pady=10)

        edit_btn = ctk.CTkButton(task_frame, text="✏️", width=32, height=28, fg_color="#444444", hover_color="#666666", command=lambda t=task: self.show_edit_task_dialog(t))
        edit_btn.pack(side="right", padx=4, pady=10)

        # Action Buttons
        if task['status'] != "Done":
            select_btn = ctk.CTkButton(task_frame, text=get_text("select"), width=60, height=28, command=lambda t=task: self._select_task(t))
            select_btn.pack(side="right", padx=4, pady=10)

            done_btn = ctk.CTkButton(task_frame, text=get_text("done_btn"), width=60, height=28, fg_color="#03DAC6", text_color="black", hover_color="#018786", command=lambda t=task: self.mark_done(t['id']))
            done_btn.pack(side="right", padx=4, pady=10)
        else:
            done_label = ctk.CTkLabel(task_frame, text=get_text("done"), text_color="#03DAC6")
            done_label.pack(side="right", padx=10, pady=10)

    def _select_task(self, task):
        self.selected_task_id = task['id']
        self.on_task_select(task)

    def show_add_task_dialog(self):
        self._open_task_dialog(task=None)

    def show_edit_task_dialog(self, task):
        self._open_task_dialog(task=task)

    def _open_task_dialog(self, task=None):
        is_edit = task is not None
        dialog = ctk.CTkToplevel(self)
        dialog.title(get_text("edit_task") if is_edit else get_text("new_task"))
        dialog.geometry("400x480")
        dialog.attributes('-topmost', True)

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - 200
        y = self.winfo_rooty() + (self.winfo_height() // 2) - 240
        dialog.geometry(f"+{x}+{y}")

        ctk.CTkLabel(dialog, text=get_text("task_name"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).pack(pady=(20, 5))
        title_entry = ctk.CTkEntry(dialog, width=300, font=ctk.CTkFont(size=FONT_SIZE))
        title_entry.pack(pady=5)
        if is_edit:
            title_entry.insert(0, task['title'])

        ctk.CTkLabel(dialog, text=get_text("priority"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).pack(pady=(15, 5))
        priority_var = ctk.StringVar(value=task['priority'] if is_edit else "Medium")
        pri_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        pri_frame.pack()

        ctk.CTkRadioButton(pri_frame, text=get_text("pri_high"), variable=priority_var, value="High", font=ctk.CTkFont(size=FONT_SIZE - 2)).pack(side="left", padx=10)
        ctk.CTkRadioButton(pri_frame, text=get_text("pri_medium"), variable=priority_var, value="Medium", font=ctk.CTkFont(size=FONT_SIZE - 2)).pack(side="left", padx=10)
        ctk.CTkRadioButton(pri_frame, text=get_text("pri_low"), variable=priority_var, value="Low", font=ctk.CTkFont(size=FONT_SIZE - 2)).pack(side="left", padx=10)

        ctk.CTkLabel(dialog, text=get_text("tag"), font=ctk.CTkFont(size=FONT_SIZE, weight="bold")).pack(pady=(15, 5))
        tags_map = {
            get_text("tag_general"): "General",
            get_text("tag_work"): "Work",
            get_text("tag_study"): "Study",
            get_text("tag_sport"): "Sport",
            get_text("tag_personal"): "Personal"
        }
        reverse_tags_map = {v: k for k, v in tags_map.items()}
        initial_ui_tag = reverse_tags_map.get(task.get('tag', 'General'), get_text("tag_general")) if is_edit else get_text("tag_general")
        tag_var = ctk.StringVar(value=initial_ui_tag)
        ctk.CTkOptionMenu(dialog, variable=tag_var, values=list(tags_map.keys()), width=300).pack(pady=5)

        def save_task():
            title = title_entry.get().strip()
            prior = priority_var.get()
            tag = tags_map.get(tag_var.get(), "General")
            if not title:
                logger.warning("Vazifa nomi bo'sh!")
                messagebox.showwarning(get_text("error"), get_text("error_name"), parent=dialog)
                return
            try:
                if is_edit:
                    update_task(task['id'], title, prior, tag)
                    if self.selected_task_id == task['id']:
                        updated = dict(task)
                        updated.update({"title": title, "priority": prior, "tag": tag})
                        self.on_task_select(updated)
                    logger.info(f"Vazifa yangilandi: {task['id']} -> {title}")
                else:
                    add_task(self.current_user['id'], title, prior, tag)
                    logger.info(f"Yangi vazifa saqlandi: {title}")
            except Exception as e:
                logger.error(f"Vazifa saqlashda xato: {e}")
                messagebox.showerror(get_text("error"), f"DB Error: {e}", parent=dialog)
                return
            self.refresh_tasks()
            dialog.destroy()

        ctk.CTkButton(dialog, text=get_text("save_task"), font=ctk.CTkFont(size=FONT_SIZE), command=save_task).pack(pady=30)

    def confirm_delete(self, task):
        if messagebox.askyesno(get_text("delete_task"), get_text("confirm_delete_task"), parent=self.winfo_toplevel()):
            delete_task(task['id'])
            if self.selected_task_id == task['id']:
                self.selected_task_id = None
                self.on_task_select(None)
            self.refresh_tasks()

    def mark_done(self, task_id):
        update_task_status(task_id, "Done", self.current_user['id'])
        if self.selected_task_id == task_id:
            self.selected_task_id = None
            self.on_task_select(None)
        self.refresh_tasks()
