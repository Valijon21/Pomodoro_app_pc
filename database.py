import sqlite3
from typing import List, Dict, Optional
import os
import hashlib
import hmac
import json
import datetime
from config import DB_PATH, DATA_DIR, logger, get_text

SESSION_FILE = os.path.join(DATA_DIR, 'session.json')
PBKDF2_ITERATIONS = 120_000


def get_connection():
    # Make sure the data directory exists
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2${salt.hex()}${dk.hex()}"


def verify_password_hash(password: str, stored_hash: str) -> bool:
    """Verify password against PBKDF2 or legacy unsalted SHA-256 hash."""
    if not stored_hash:
        return False
    if stored_hash.startswith("pbkdf2$"):
        try:
            _, salt_hex, hash_hex = stored_hash.split("$", 2)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(hash_hex)
            actual = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, PBKDF2_ITERATIONS)
            return hmac.compare_digest(actual, expected)
        except Exception:
            return False
    legacy_hash = hashlib.sha256(password.encode('utf-8')).hexdigest()
    return hmac.compare_digest(legacy_hash, stored_hash)


def _sanitize_user(user_row: sqlite3.Row) -> Dict:
    user_dict = dict(user_row)
    user_dict.pop("password_hash", None)
    return user_dict


def init_db():
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Create Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                xp INTEGER DEFAULT 0,
                level INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create Tasks table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT NOT NULL,
                priority TEXT DEFAULT 'Medium', -- High, Medium, Low
                status TEXT DEFAULT 'Pending', -- Pending, Done
                pomodoro_count INTEGER DEFAULT 0,
                tag TEXT DEFAULT 'General',     -- Tags
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        ''')

        # Try adding tag column if it doesn't exist (for existing DBs)
        try:
            cursor.execute("ALTER TABLE tasks ADD COLUMN tag TEXT DEFAULT 'General'")
        except sqlite3.OperationalError:
            pass

        # Create Pomodoro Sessions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pomodoro_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task_id INTEGER,
                duration_minutes INTEGER,
                focus_time_percentage REAL,
                start_time TIMESTAMP,
                end_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                date DATE DEFAULT CURRENT_DATE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
            )
        ''')

        # Create Timer State table for Persistence
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS timer_state (
                user_id INTEGER PRIMARY KEY,
                task_id INTEGER,
                cycle_count INTEGER DEFAULT 0,
                mode TEXT DEFAULT 'work',
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
            )
        ''')

        conn.commit()
    finally:
        conn.close()


# User Management
def user_exists(username: str) -> bool:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE username = ?", (username,))
        return cursor.fetchone() is not None
    finally:
        conn.close()


def create_user(username: str, password: str) -> bool:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        password_hash = hash_password(password)
        cursor.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def verify_user(username: str, password: str) -> Optional[Dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        if not user:
            return None

        stored_hash = user["password_hash"]
        if not verify_password_hash(password, stored_hash):
            return None

        # Transparently upgrade legacy SHA-256 hashes to salted PBKDF2
        if not stored_hash.startswith("pbkdf2$"):
            upgraded_hash = hash_password(password)
            cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (upgraded_hash, user["id"]))
            conn.commit()

        return _sanitize_user(user)
    finally:
        conn.close()


def update_user_xp(user_id: int, xp_gained: int):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET xp = xp + ? WHERE id = ?", (xp_gained, user_id))

        # Basic level calc: level = 1 + (xp // 100)
        cursor.execute("SELECT xp FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        if row:
            current_xp = row[0]
            new_level = 1 + (current_xp // 100)
            cursor.execute("UPDATE users SET level = ? WHERE id = ?", (new_level, user_id))
        conn.commit()
    finally:
        conn.close()


# Task Management
def add_task(user_id: int, title: str, priority: str = 'Medium', tag: str = 'General'):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO tasks (user_id, title, priority, tag) VALUES (?, ?, ?, ?)", (user_id, title, priority, tag))
        conn.commit()
    finally:
        conn.close()


def update_task(task_id: int, title: str, priority: str, tag: str):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE tasks SET title = ?, priority = ?, tag = ? WHERE id = ?",
            (title, priority, tag, task_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_task(task_id: int):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
    finally:
        conn.close()


def get_tasks(user_id: int) -> List[Dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM tasks WHERE user_id = ? ORDER BY CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 WHEN 'Low' THEN 3 END, created_at DESC",
            (user_id,),
        )
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def update_task_status(task_id: int, status: str, user_id: int = None):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
        conn.commit()
    finally:
        conn.close()

    # Give XP if marked as done
    if status == "Done" and user_id:
        update_user_xp(user_id, 30)  # 30 XP for completing a task


def increment_task_pomodoro(task_id: int):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET pomodoro_count = pomodoro_count + 1 WHERE id = ?", (task_id,))
        conn.commit()
    finally:
        conn.close()


# Session Management
def add_session(
    user_id: int,
    task_id: Optional[int],
    duration: int,
    focus_percent: float,
    start_time: Optional[datetime.datetime] = None,
    end_time: Optional[datetime.datetime] = None,
):
    end_dt = end_time or datetime.datetime.now()
    start_dt = start_time or (end_dt - datetime.timedelta(minutes=duration))
    start_str = start_dt.strftime("%Y-%m-%d %H:%M:%S")
    end_str = end_dt.strftime("%Y-%m-%d %H:%M:%S")
    date_str = end_dt.strftime("%Y-%m-%d")

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO pomodoro_sessions (user_id, task_id, duration_minutes, focus_time_percentage, start_time, end_time, date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, task_id, duration, focus_percent, start_str, end_str, date_str),
        )
        conn.commit()
    finally:
        conn.close()


def save_timer_state(user_id: int, task_id: Optional[int], cycle_count: int, mode: str):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO timer_state (user_id, task_id, cycle_count, mode)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, task_id, cycle_count, mode),
        )
        conn.commit()
    finally:
        conn.close()


def get_timer_state(user_id: int) -> Optional[Dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM timer_state WHERE user_id = ?", (user_id,))
        state = cursor.fetchone()
        return dict(state) if state else None
    finally:
        conn.close()


# Initialize if run directly
if __name__ == "__main__":
    init_db()
    print("Database initialized.")


def get_best_working_hours(user_id: int) -> str:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT strftime('%H', start_time) as hr, SUM(duration_minutes) as m
            FROM pomodoro_sessions
            WHERE user_id = ? AND start_time IS NOT NULL
            GROUP BY hr
            ORDER BY m DESC LIMIT 1
            """,
            (user_id,),
        )
        res = cursor.fetchone()
    finally:
        conn.close()

    if res and res[0] is not None:
        hr = int(res[0])
        return f"{hr:02d}:00 - {(hr + 1) % 24:02d}:00"
    unknown = get_text("best_hour_unknown")
    return unknown if unknown != "best_hour_unknown" else "Hali noma'lum"


# Analytics
def get_weekly_stats(user_id: int) -> List[Dict]:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT date as session_date, SUM(duration_minutes) as total_minutes
            FROM pomodoro_sessions
            WHERE user_id = ? AND date >= date('now', '-7 days')
            GROUP BY date
            ORDER BY date ASC
            """,
            (user_id,),
        )
        return [{"date": row[0], "minutes": row[1]} for row in cursor.fetchall()]
    finally:
        conn.close()


def get_tag_distribution(user_id: int) -> Dict:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT COALESCE(t.tag, 'General') as tag_name, SUM(ps.duration_minutes) as total_min
            FROM pomodoro_sessions ps
            LEFT JOIN tasks t ON ps.task_id = t.id
            WHERE ps.user_id = ?
            GROUP BY tag_name
            """,
            (user_id,),
        )
        return {row[0]: row[1] for row in cursor.fetchall() if row[1] and row[1] > 0}
    finally:
        conn.close()


def get_overall_stats(user_id: int) -> Dict:
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Total Pomodoros, Minutes & Active Days
        cursor.execute(
            "SELECT COUNT(*), SUM(duration_minutes), COUNT(DISTINCT date) FROM pomodoro_sessions WHERE user_id = ?",
            (user_id,),
        )
        total_res = cursor.fetchone()
        total_sessions = total_res[0] or 0
        total_minutes = total_res[1] or 0
        active_days = total_res[2] or 0

        # Best Day
        cursor.execute(
            """
            SELECT date, SUM(duration_minutes) as m
            FROM pomodoro_sessions
            WHERE user_id = ?
            GROUP BY date
            ORDER BY m DESC LIMIT 1
            """,
            (user_id,),
        )
        best_res = cursor.fetchone()
        best_day = best_res[0] if best_res else "N/A"
    finally:
        conn.close()

    return {
        "total_sessions": total_sessions,
        "total_minutes": total_minutes,
        "best_day": best_day,
        "average_per_day": round(total_minutes / max(1, active_days), 1) if total_sessions > 0 else 0,
    }


def get_all_sessions_for_export(user_id: int) -> List[Dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                ps.date,
                ps.start_time,
                ps.end_time,
                ps.duration_minutes,
                COALESCE(t.title, 'Erkin Ish (Task siz)') as task_title,
                COALESCE(t.tag, 'General') as task_tag,
                COALESCE(t.priority, 'N/A') as task_priority
            FROM pomodoro_sessions ps
            LEFT JOIN tasks t ON ps.task_id = t.id
            WHERE ps.user_id = ?
            ORDER BY ps.date DESC, ps.start_time DESC
            """,
            (user_id,),
        )
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def save_session(user: Dict):
    try:
        safe_user = {k: v for k, v in user.items() if k != "password_hash"}
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(safe_user, f)
        logger.info("Session saved successfully.")
    except Exception:
        logger.error("Failed to save session", exc_info=True)


def get_saved_session() -> Optional[Dict]:
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, 'r', encoding='utf-8') as f:
                user = json.load(f)
            user_id = user.get("id")
            if user_id is None:
                return None
            # Verify user still exists in DB and fetch fresh xp/level
            conn = get_connection()
            conn.row_factory = sqlite3.Row
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT id, username, xp, level, created_at FROM users WHERE id = ?", (user_id,))
                db_user = cursor.fetchone()
                if db_user:
                    logger.info("Saved session loaded.")
                    return dict(db_user)
                return None
            finally:
                conn.close()
        except Exception:
            logger.error("Failed to load saved session", exc_info=True)
    return None


def clear_session():
    if os.path.exists(SESSION_FILE):
        try:
            os.remove(SESSION_FILE)
            logger.info("Session cleared successfully.")
        except Exception:
            logger.error("Failed to clear session", exc_info=True)
