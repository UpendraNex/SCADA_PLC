"""
Authentication Manager with Role-Based Screen Access
SQLite-based users with roles: Admin, Engineer, Operator, Viewer
Each role has access to specific screens/models
"""
import sqlite3
import hashlib
import secrets
import logging
import os
from datetime import datetime
from typing import Optional, Dict, List, Set
from enum import Enum

logger = logging.getLogger(__name__)
AUTH_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "auth.db")


class UserRole(Enum):
    ADMIN = "admin"
    ENGINEER = "engineer"
    OPERATOR = "operator"
    VIEWER = "viewer"
    DEVELOPER = "developer"


class ScreenAccess(Enum):
    # Screen names that map to permissions
    LOGIN = "login"
    MODEL_SELECT = "model_select"
    AUTO = "auto"
    MANUAL = "manual"
    REPORTS = "reports"
    SETTINGS = "settings"
    USER_MGMT = "user_mgmt"
    COMM_SETTINGS = "comm_settings"
    PRINTER_SCANNER = "printer_scanner"


# Role -> Allowed Screens mapping
ROLE_SCREENS = {
    UserRole.ADMIN.value: {
        ScreenAccess.LOGIN.value, ScreenAccess.MODEL_SELECT.value,
        ScreenAccess.AUTO.value, ScreenAccess.MANUAL.value,
        ScreenAccess.REPORTS.value, ScreenAccess.SETTINGS.value,
        ScreenAccess.USER_MGMT.value, ScreenAccess.COMM_SETTINGS.value,
        ScreenAccess.PRINTER_SCANNER.value
    },
    UserRole.ENGINEER.value: {
        ScreenAccess.LOGIN.value, ScreenAccess.MODEL_SELECT.value,
        ScreenAccess.AUTO.value, ScreenAccess.MANUAL.value,
        ScreenAccess.REPORTS.value, ScreenAccess.SETTINGS.value,
        ScreenAccess.COMM_SETTINGS.value, ScreenAccess.PRINTER_SCANNER.value
    },
    UserRole.OPERATOR.value: {
        ScreenAccess.LOGIN.value, ScreenAccess.MODEL_SELECT.value,
        ScreenAccess.AUTO.value, ScreenAccess.MANUAL.value,
        ScreenAccess.REPORTS.value, ScreenAccess.PRINTER_SCANNER.value
    },
    UserRole.VIEWER.value: {
        ScreenAccess.LOGIN.value, ScreenAccess.MODEL_SELECT.value,
        ScreenAccess.AUTO.value, ScreenAccess.REPORTS.value
    },
    UserRole.DEVELOPER.value: {
        # developer sees ONLY PLC Address Mapping (plus base screens)
        ScreenAccess.LOGIN.value, ScreenAccess.MODEL_SELECT.value,
        ScreenAccess.AUTO.value
    }
}

# Role -> Permissions for actions
ROLE_PERMISSIONS = {
    UserRole.ADMIN.value: {
        "write_plc": True, "change_model": True, "ack_alarms": True,
        "export_data": True, "manage_users": True, "edit_settings": True,
        "edit_recipes": True, "view_all_models": True
    },
    UserRole.ENGINEER.value: {
        "write_plc": True, "change_model": True, "ack_alarms": True,
        "export_data": True, "manage_users": False, "edit_settings": True,
        "edit_recipes": True, "view_all_models": True
    },
    UserRole.OPERATOR.value: {
        "write_plc": True, "change_model": True, "ack_alarms": True,
        "export_data": True, "manage_users": False, "edit_settings": False,
        "edit_recipes": False, "view_all_models": False
    },
    UserRole.VIEWER.value: {
        "write_plc": False, "change_model": False, "ack_alarms": False,
        "export_data": False, "manage_users": False, "edit_settings": False,
        "edit_recipes": False, "view_all_models": False
    },
    UserRole.DEVELOPER.value: {
        "write_plc": False, "change_model": False, "ack_alarms": False,
        "export_data": False, "manage_users": False, "edit_settings": False,
        "edit_recipes": False, "view_all_models": False
    }
}


class AuthManager:
    def __init__(self):
        self.db_path = AUTH_DB_PATH
        self.current_user: Optional[Dict] = None
        self._init_db()
        self._create_default_users()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'viewer',
                    full_name TEXT,
                    email TEXT,
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    last_login TEXT,
                    failed_attempts INTEGER DEFAULT 0,
                    locked_until TEXT,
                    default_model TEXT
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
            
            # Models table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS models (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_code TEXT UNIQUE NOT NULL,
                    model_name TEXT NOT NULL,
                    description TEXT,
                    is_active INTEGER DEFAULT 1
                )
            """)
            
            # User-Model access (many-to-many)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_model_access (
                    user_id INTEGER,
                    model_id INTEGER,
                    PRIMARY KEY (user_id, model_id),
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (model_id) REFERENCES models(id)
                )
            """)

            # Role -> screen access (admin editable)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS role_access (
                    role TEXT NOT NULL,
                    screen TEXT NOT NULL,
                    allowed INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (role, screen)
                )
            """)
            conn.commit()
        self._ensure_role_access_defaults()
        logger.info("Auth database initialized")

    # ---------------- Role access (admin editable) ----------------
    SCREEN_KEYS = ["testing", "manual", "report", "print",
                   "general", "change", "users", "plcmap", "io", "comments"]
    SCREEN_LABELS = {
        "testing": "Testing Screen (Auto)",
        "manual": "Manual Screen",
        "report": "Production Report",
        "print": "Print BarCodeLabel",
        "general": "General Settings",
        "change": "Change Settings (Communication)",
        "users": "User Configuration",
        "plcmap": "PLC Address Mapping",
        "io": "Input & Output",
        "comments": "Comments",
    }
    ROLE_DEFAULTS = {
        "admin":    {"testing", "manual", "report", "print",
                     "general", "change", "users", "plcmap",
                     "io", "comments"},
        "engineer": {"testing", "manual", "report", "print",
                     "general", "change", "plcmap", "io"},
        "operator": {"testing", "manual", "report", "print", "io"},
        "viewer":   {"testing", "report", "io"},
        # developer: PLC Address Mapping + Input & Output + Comments
        "developer": {"plcmap", "io", "comments"},
    }

    def _ensure_role_access_defaults(self):
        try:
            with self._get_conn() as conn:
                n = conn.execute("SELECT COUNT(*) FROM role_access").fetchone()[0]
                if n:
                    # migration: add any newly-introduced screen keys for existing roles
                    existing = {(r, s) for r, s in conn.execute(
                        "SELECT role, screen FROM role_access")}
                    for role, screens in self.ROLE_DEFAULTS.items():
                        for s in self.SCREEN_KEYS:
                            if (role, s) not in existing:
                                conn.execute(
                                    "INSERT OR REPLACE INTO role_access (role, screen, allowed) "
                                    "VALUES (?, ?, ?)", (role, s, 1 if s in screens else 0))
                    conn.commit()
                    return
                for role, screens in self.ROLE_DEFAULTS.items():
                    for s in self.SCREEN_KEYS:
                        conn.execute(
                            "INSERT OR REPLACE INTO role_access (role, screen, allowed) "
                            "VALUES (?, ?, ?)", (role, s, 1 if s in screens else 0))
                conn.commit()
                logger.info("Role access defaults created")
        except Exception as e:
            logger.error(f"Role access defaults error: {e}")

    def get_role_access(self, role: str) -> dict:
        """Return {screen_key: bool} for role (falls back to defaults)"""
        try:
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT screen, allowed FROM role_access WHERE role=?",
                    (role,)).fetchall()
                if rows:
                    return {r["screen"]: bool(r["allowed"]) for r in rows}
        except Exception as e:
            logger.error(f"Get role access error: {e}")
        return {s: (s in self.ROLE_DEFAULTS.get(role, set()))
                for s in self.SCREEN_KEYS}

    def get_all_role_access(self) -> dict:
        return {r: self.get_role_access(r) for r in
                ("admin", "engineer", "operator", "viewer", "developer")}

    def set_role_access_bulk(self, mapping: dict) -> bool:
        """mapping = {role: {screen: bool}}"""
        try:
            with self._get_conn() as conn:
                for role, screens in mapping.items():
                    for screen, allowed in screens.items():
                        conn.execute(
                            "INSERT OR REPLACE INTO role_access (role, screen, allowed) "
                            "VALUES (?, ?, ?)", (role, screen, 1 if allowed else 0))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Set role access error: {e}")
            return False

    def reset_role_access(self) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM role_access")
                conn.commit()
            self._ensure_role_access_defaults()
            return True
        except Exception as e:
            logger.error(f"Reset role access error: {e}")
            return False

    def _create_default_users(self):
        with self._get_conn() as conn:
            cursor = conn.execute("SELECT COUNT(*) as cnt FROM users")
            if cursor.fetchone()["cnt"] == 0:
                defaults = [
                    ("admin", "admin", UserRole.ADMIN, "System Administrator", "admin@scada.local", None),
                    ("engineer", "engineer", UserRole.ENGINEER, "Process Engineer", "eng@scada.local", None),
                    ("operator", "operator", UserRole.OPERATOR, "Machine Operator", "op@scada.local", "MODEL_A"),
                    ("viewer", "viewer", UserRole.VIEWER, "Read-only Viewer", "viewer@scada.local", "MODEL_A"),
                ]
                for username, password, role, full_name, email, default_model in defaults:
                    self._create_user_internal(conn, username, password, role.value, full_name, email, default_model)
                conn.commit()
                logger.info("Default users created")

    def _hash_password(self, password: str, salt: str = None) -> tuple:
        if salt is None:
            salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return pwd_hash.hex(), salt

    def _create_user_internal(self, conn, username: str, password: str, role: str, full_name: str, email: str, default_model: str = None):
        pwd_hash, salt = self._hash_password(password)
        now = datetime.now().isoformat()
        conn.execute("""
            INSERT INTO users (username, password_hash, salt, role, full_name, email, created_at, default_model)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (username, pwd_hash, salt, role, full_name, email, now, default_model))

    def create_user(self, username: str, password: str, role: str, full_name: str = "", email: str = "", default_model: str = None) -> bool:
        if role not in [r.value for r in UserRole]:
            return False
        try:
            with self._get_conn() as conn:
                cursor = conn.execute("SELECT id FROM users WHERE username=?", (username,))
                if cursor.fetchone():
                    return False
                self._create_user_internal(conn, username, password, role, full_name, email, default_model)
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Create user error: {e}")
            return False

    def authenticate(self, username: str, password: str) -> Optional[Dict]:
        try:
            with self._get_conn() as conn:
                cursor = conn.execute("""
                    SELECT * FROM users WHERE username=? AND is_active=1
                """, (username,))
                row = cursor.fetchone()
                if not row:
                    return None

                # Check lock
                if row["locked_until"]:
                    locked = datetime.fromisoformat(row["locked_until"])
                    if datetime.now() < locked:
                        return None

                # Verify password
                pwd_hash, _ = self._hash_password(password, row["salt"])
                if pwd_hash != row["password_hash"]:
                    attempts = row["failed_attempts"] + 1
                    locked_until = None
                    if attempts >= 5:
                        locked_until = datetime.now().isoformat()
                    conn.execute("""
                        UPDATE users SET failed_attempts=?, locked_until=? WHERE id=?
                    """, (attempts, locked_until, row["id"]))
                    conn.commit()
                    return None

                # Success
                now = datetime.now().isoformat()
                conn.execute("""
                    UPDATE users SET failed_attempts=0, locked_until=NULL, last_login=? WHERE id=?
                """, (now, row["id"]))
                conn.commit()

                user = dict(row)
                user["permissions"] = ROLE_PERMISSIONS.get(user["role"], {})
                user["allowed_screens"] = ROLE_SCREENS.get(user["role"], set())
                
                # Get user's accessible models
                user["models"] = self._get_user_models(conn, user["id"])
                
                self.current_user = user
                logger.info(f"Login: {username} ({user['role']})")
                return user
        except Exception as e:
            logger.error(f"Auth error: {e}")
            return None

    def _get_user_models(self, conn, user_id: int) -> List[Dict]:
        cursor = conn.execute("""
            SELECT m.model_code, m.model_name FROM models m
            JOIN user_model_access uma ON m.id = uma.model_id
            WHERE uma.user_id = ? AND m.is_active = 1
        """, (user_id,))
        return [dict(r) for r in cursor.fetchall()]

    def can_access_screen(self, screen: str) -> bool:
        if not self.current_user:
            return False
        return screen in self.current_user.get("allowed_screens", set())

    def has_permission(self, perm: str) -> bool:
        if not self.current_user:
            return False
        return self.current_user.get("permissions", {}).get(perm, False)

    def get_user_models(self) -> List[Dict]:
        if not self.current_user:
            return []
        return self.current_user.get("models", [])

    def get_default_model(self) -> Optional[str]:
        if not self.current_user:
            return None
        return self.current_user.get("default_model")

    def logout(self):
        self.current_user = None

    def get_all_users(self) -> List[Dict]:
        with self._get_conn() as conn:
            cursor = conn.execute("""
                SELECT id, username, role, full_name, email, is_active, created_at, last_login, default_model
                FROM users ORDER BY role, username
            """)
            return [dict(row) for row in cursor.fetchall()]

    def get_all_models(self) -> List[Dict]:
        with self._get_conn() as conn:
            cursor = conn.execute("SELECT * FROM models WHERE is_active=1 ORDER BY model_code")
            return [dict(row) for row in cursor.fetchall()]

    def create_model(self, model_code: str, model_name: str, description: str = "") -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("""
                    INSERT INTO models (model_code, model_name, description) VALUES (?, ?, ?)
                """, (model_code, model_name, description))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Create model error: {e}")
            return False

    def delete_model(self, model_code: str) -> bool:
        try:
            with self._get_conn() as conn:
                row = conn.execute("SELECT id FROM models WHERE model_code=?",
                                   (model_code,)).fetchone()
                if row:
                    conn.execute("DELETE FROM user_model_access WHERE model_id=?",
                                 (row["id"],))
                    conn.execute("DELETE FROM models WHERE model_code=?",
                                 (model_code,))
                    conn.commit()
                return True
        except Exception as e:
            logger.error(f"Delete model error: {e}")
            return False

    def assign_model_to_user(self, user_id: int, model_id: int) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("INSERT OR IGNORE INTO user_model_access (user_id, model_id) VALUES (?, ?)",
                             (user_id, model_id))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Assign model error: {e}")
            return False

    def remove_model_from_user(self, user_id: int, model_id: int) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM user_model_access WHERE user_id=? AND model_id=?",
                             (user_id, model_id))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Remove model error: {e}")
            return False

    def update_user(self, user_id: int, **kwargs) -> bool:
        allowed = ["role", "full_name", "email", "is_active", "default_model"]
        fields = [f"{k}=?" for k in kwargs if k in allowed]
        if not fields:
            return False
        values = [kwargs[k] for k in kwargs if k in allowed] + [user_id]
        try:
            with self._get_conn() as conn:
                conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id=?", values)
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Update user error: {e}")
            return False

    def change_password(self, user_id: int, new_password: str) -> bool:
        pwd_hash, salt = self._hash_password(new_password)
        try:
            with self._get_conn() as conn:
                conn.execute("UPDATE users SET password_hash=?, salt=? WHERE id=?",
                             (pwd_hash, salt, user_id))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Change password error: {e}")
            return False

    def delete_user(self, user_id: int) -> bool:
        if self.current_user and self.current_user["id"] == user_id:
            return False
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM user_model_access WHERE user_id=?", (user_id,))
                conn.execute("DELETE FROM users WHERE id=?", (user_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Delete user error: {e}")
            return False