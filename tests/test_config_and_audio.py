import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import config
import controllers.audio_player as audio_player
from controllers.tray_manager import TrayManager


class TestConfigAndAudio(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.orig_data_dir = config.DATA_DIR
        self.orig_settings_path = config.SETTINGS_PATH
        self.orig_lang = config.CURRENT_LANGUAGE
        self.orig_font = config.FONT_SIZE

        config.DATA_DIR = self.tmp_dir.name
        config.SETTINGS_PATH = os.path.join(self.tmp_dir.name, "settings.json")

    def tearDown(self):
        config.DATA_DIR = self.orig_data_dir
        config.SETTINGS_PATH = self.orig_settings_path
        config.CURRENT_LANGUAGE = self.orig_lang
        config.FONT_SIZE = self.orig_font
        self.tmp_dir.cleanup()

    def test_load_settings_defaults_and_corrupted_json(self):
        # Missing file -> returns defaults
        loaded = config.load_settings()
        self.assertEqual(loaded["work_time"], 25)
        self.assertEqual(loaded["language"], "uz")

        # Corrupted JSON -> safely falls back to defaults
        with open(config.SETTINGS_PATH, "w", encoding="utf-8") as f:
            f.write("{invalid json")
        loaded_corrupt = config.load_settings()
        self.assertEqual(loaded_corrupt["short_break"], 5)

    def test_save_settings_data_merges_utf8(self):
        config.save_settings_data({"work_time": 45, "blocked_sites": "youtube.com, o'qish.uz"})
        config.save_settings_data({"play_lofi": True})

        with open(config.SETTINGS_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        self.assertEqual(raw["work_time"], 45)
        self.assertTrue(raw["play_lofi"])
        self.assertEqual(raw["blocked_sites"], "youtube.com, o'qish.uz")
        self.assertIn("long_break", raw)

    def test_get_text_fallback(self):
        config.CURRENT_LANGUAGE = "en"
        self.assertEqual(config.get_text("start"), "Start")
        self.assertEqual(config.get_text("nonexistent_key_xyz"), "nonexistent_key_xyz")

        config.CURRENT_LANGUAGE = "unknown_lang"
        # Falls back to 'uz'
        self.assertEqual(config.get_text("start"), config.translations["uz"]["start"])

    def test_audio_player_play_and_stop(self):
        custom_mp3 = os.path.join(self.tmp_dir.name, "custom.mp3")
        with open(custom_mp3, "wb") as f:
            f.write(b"fake-mp3")

        default_mp3 = os.path.join(self.tmp_dir.name, "lofi_bg.mp3")
        with open(default_mp3, "wb") as f:
            f.write(b"default-mp3")

        mock_music = MagicMock()
        mock_music.get_busy.return_value = True

        with patch.object(audio_player, "_mixer_ready", True), \
             patch.object(audio_player, "LOFI_FILE", default_mp3), \
             patch.object(audio_player.pygame.mixer, "music", mock_music):
            # Plays custom path when it exists
            audio_player.play_lofi(custom_mp3)
            mock_music.load.assert_called_with(custom_mp3)
            mock_music.set_volume.assert_called_with(0.3)
            mock_music.play.assert_called_with(-1)

            # Falls back to default LOFI_FILE when custom path does not exist
            mock_music.reset_mock()
            audio_player.play_lofi(os.path.join(self.tmp_dir.name, "missing.mp3"))
            mock_music.load.assert_called_with(default_mp3)

            # Stops with fadeout when busy
            audio_player.stop_lofi()
            mock_music.fadeout.assert_called_once_with(500)

    def test_audio_player_when_mixer_not_ready(self):
        mock_music = MagicMock()
        with patch.object(audio_player, "_mixer_ready", False), \
             patch.object(audio_player.pygame.mixer, "music", mock_music):
            audio_player.play_lofi("anything.mp3")
            audio_player.stop_lofi()
            mock_music.load.assert_not_called()
            mock_music.fadeout.assert_not_called()

    def test_ensure_alarm_sound_and_play_stop_alarm(self):
        alarm_path = os.path.join(self.tmp_dir.name, "alarm.wav")
        generated = audio_player.ensure_alarm_sound(alarm_path)
        self.assertEqual(generated, alarm_path)
        self.assertTrue(os.path.exists(alarm_path))
        self.assertGreater(os.path.getsize(alarm_path), 1000)

        mock_sound_instance = MagicMock()
        with patch.object(audio_player, "_mixer_ready", True), \
             patch.object(audio_player, "ALARM_FILE", alarm_path), \
             patch.object(audio_player.pygame.mixer, "Sound", return_value=mock_sound_instance) as mock_sound_cls:
            audio_player.play_alarm()
            mock_sound_cls.assert_called_once_with(alarm_path)
            mock_sound_instance.set_volume.assert_called_once_with(0.9)
            mock_sound_instance.play.assert_called_once_with(loops=-1)
            self.assertTrue(audio_player._alarm_playing)

            audio_player.stop_alarm()
            mock_sound_instance.stop.assert_called_once()
            self.assertFalse(audio_player._alarm_playing)

    def test_get_runtime_paths_frozen_mode(self):
        meipass_dir = os.path.join(self.tmp_dir.name, "meipass")
        exe_dir = os.path.join(self.tmp_dir.name, "exe_dir")
        os.makedirs(meipass_dir, exist_ok=True)
        os.makedirs(exe_dir, exist_ok=True)
        fake_exe = os.path.join(exe_dir, "PomodoroPro.exe")

        with patch.object(config.sys, "frozen", True, create=True), \
             patch.object(config.sys, "_MEIPASS", meipass_dir, create=True), \
             patch.object(config.sys, "executable", fake_exe):
            app_dir, resource_dir = config.get_runtime_paths()
            self.assertEqual(app_dir, exe_dir)
            self.assertEqual(resource_dir, meipass_dir)

    def test_tray_manager_lifecycle(self):
        mock_icon = MagicMock()
        on_show = MagicMock()
        on_toggle = MagicMock()
        on_exit = MagicMock()

        with patch("controllers.tray_manager.pystray.Icon", return_value=mock_icon) as mock_icon_cls:
            tm = TrayManager(on_show, on_toggle, on_exit)
            self.assertFalse(tm.is_running)
            tm.start()
            self.assertTrue(tm.is_running)
            mock_icon_cls.assert_called_once()

            tm.update_title("Pomodoro Pro - 24:59")
            self.assertEqual(mock_icon.title, "Pomodoro Pro - 24:59")

            tm.refresh_menu()
            mock_icon.update_menu.assert_called_once()

            tm.stop()
            mock_icon.stop.assert_called_once()
            self.assertFalse(tm.is_running)


if __name__ == "__main__":
    unittest.main()

