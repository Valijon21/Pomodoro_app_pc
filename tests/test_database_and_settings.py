import datetime
import hashlib
import os
import tempfile
import unittest

import config
import database
from views.settings_view import validate_settings_values


class TestDatabaseAndSettings(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.orig_db_path = database.DB_PATH
        self.orig_data_dir = database.DATA_DIR
        self.orig_session_file = database.SESSION_FILE
        self.orig_settings_path = config.SETTINGS_PATH

        database.DATA_DIR = self.tmp_dir.name
        database.DB_PATH = os.path.join(self.tmp_dir.name, "test_pomodoro.db")
        database.SESSION_FILE = os.path.join(self.tmp_dir.name, "session.json")
        config.SETTINGS_PATH = os.path.join(self.tmp_dir.name, "settings.json")
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        database.DATA_DIR = self.orig_data_dir
        database.SESSION_FILE = self.orig_session_file
        config.SETTINGS_PATH = self.orig_settings_path
        self.tmp_dir.cleanup()

    def test_auth_pbkdf2_and_legacy_upgrade(self):
        self.assertTrue(database.create_user("alice", "secret123"))
        self.assertFalse(database.create_user("alice", "other"))
        self.assertTrue(database.user_exists("alice"))
        self.assertFalse(database.user_exists("nobody"))

        self.assertIsNone(database.verify_user("alice", "wrong"))
        user = database.verify_user("alice", "secret123")
        self.assertIsNotNone(user)
        self.assertNotIn("password_hash", user)

        # Insert legacy unsalted SHA-256 user and verify automatic upgrade
        legacy_hash = hashlib.sha256(b"oldpass").hexdigest()
        conn = database.get_connection()
        try:
            conn.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", ("legacy", legacy_hash))
            conn.commit()
        finally:
            conn.close()

        legacy_user = database.verify_user("legacy", "oldpass")
        self.assertIsNotNone(legacy_user)

        conn = database.get_connection()
        try:
            new_hash = conn.execute("SELECT password_hash FROM users WHERE username = 'legacy'").fetchone()[0]
            self.assertTrue(new_hash.startswith("pbkdf2$"))
        finally:
            conn.close()

    def test_session_persistence_sanitizes_and_validates(self):
        database.create_user("bob", "pass")
        user = database.verify_user("bob", "pass")
        database.save_session({**user, "password_hash": "should_be_stripped"})

        with open(database.SESSION_FILE, "r", encoding="utf-8") as f:
            raw = f.read()
        self.assertNotIn("password_hash", raw)

        loaded = database.get_saved_session()
        self.assertEqual(loaded["username"], "bob")

        # If user is deleted from DB, saved session should not return stale user
        conn = database.get_connection()
        try:
            conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
            conn.commit()
        finally:
            conn.close()
        self.assertIsNone(database.get_saved_session())

    def test_task_crud_and_xp(self):
        database.create_user("carol", "pass")
        user = database.verify_user("carol", "pass")

        database.add_task(user["id"], "Write tests", "High", "Work")
        tasks = database.get_tasks(user["id"])
        self.assertEqual(len(tasks), 1)
        task_id = tasks[0]["id"]

        database.update_task(task_id, "Write unit tests", "Low", "Study")
        updated = database.get_tasks(user["id"])[0]
        self.assertEqual(updated["title"], "Write unit tests")
        self.assertEqual(updated["priority"], "Low")
        self.assertEqual(updated["tag"], "Study")

        database.increment_task_pomodoro(task_id)
        database.update_task_status(task_id, "Done", user["id"])
        done_task = database.get_tasks(user["id"])[0]
        self.assertEqual(done_task["pomodoro_count"], 1)
        self.assertEqual(done_task["status"], "Done")

        refreshed = database.verify_user("carol", "pass")
        self.assertEqual(refreshed["xp"], 30)

        database.delete_task(task_id)
        self.assertEqual(database.get_tasks(user["id"]), [])

    def test_sessions_best_hour_and_overall_stats(self):
        database.create_user("dave", "pass")
        user = database.verify_user("dave", "pass")

        # Add two sessions across 2 distinct days (including older than 7 days) at 23:xx
        dt1 = datetime.datetime(2026, 1, 10, 23, 30, 0)
        dt2 = datetime.datetime(2026, 1, 15, 23, 45, 0)
        database.add_session(user["id"], None, 25, 100.0, start_time=dt1 - datetime.timedelta(minutes=25), end_time=dt1)
        database.add_session(user["id"], None, 35, 100.0, start_time=dt2 - datetime.timedelta(minutes=35), end_time=dt2)

        self.assertEqual(database.get_best_working_hours(user["id"]), "23:00 - 00:00")
        stats = database.get_overall_stats(user["id"])
        self.assertEqual(stats["total_sessions"], 2)
        self.assertEqual(stats["total_minutes"], 60)
        self.assertEqual(stats["average_per_day"], 30.0)

        exported = database.get_all_sessions_for_export(user["id"])
        self.assertEqual(len(exported), 2)
        self.assertIsNotNone(exported[0]["start_time"])

    def test_settings_validation(self):
        validate_settings_values(25, 5, 15, 4, 14)
        with self.assertRaises(ValueError):
            validate_settings_values(0, 5, 15, 4, 14)
        with self.assertRaises(ValueError):
            validate_settings_values(25, -1, 15, 4, 14)
        with self.assertRaises(ValueError):
            validate_settings_values(25, 5, 15, 4, 8)


if __name__ == "__main__":
    unittest.main()

