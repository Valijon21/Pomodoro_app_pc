import os
import threading
from PIL import Image, ImageDraw
import pystray
from config import ICON_PATH, get_text, logger


class TrayManager:
    """Manage Windows System Tray icon and quick actions."""

    def __init__(self, on_show, on_toggle_timer, on_exit):
        self.on_show = on_show
        self.on_toggle_timer = on_toggle_timer
        self.on_exit = on_exit
        self.icon = None
        self._thread = None

    @property
    def is_running(self) -> bool:
        return self.icon is not None

    def _load_image(self) -> Image.Image:
        if os.path.exists(ICON_PATH):
            try:
                with Image.open(ICON_PATH) as img:
                    return img.copy()
            except Exception:
                pass
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse((6, 6, 58, 58), fill=(230, 57, 70, 255))
        return img

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem(get_text("tray_open"), lambda icon, item: self.on_show(), default=True),
            pystray.MenuItem(get_text("tray_toggle_timer"), lambda icon, item: self.on_toggle_timer()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(get_text("tray_exit"), lambda icon, item: self.on_exit()),
        )

    def start(self):
        if self.icon is not None:
            return
        try:
            self.icon = pystray.Icon(
                name="PomodoroPro",
                icon=self._load_image(),
                title="Pomodoro Pro",
                menu=self._build_menu(),
            )
            self._thread = threading.Thread(target=self.icon.run, daemon=True)
            self._thread.start()
            logger.info("System Tray ishga tushdi.")
        except Exception as e:
            self.icon = None
            logger.warning(f"System Tray ishga tushmadi: {e}")

    def update_title(self, title: str):
        if self.icon is not None:
            try:
                self.icon.title = title
            except Exception:
                pass

    def refresh_menu(self):
        if self.icon is not None:
            try:
                self.icon.menu = self._build_menu()
                self.icon.update_menu()
            except Exception:
                pass

    def stop(self):
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:
                pass
            self.icon = None
