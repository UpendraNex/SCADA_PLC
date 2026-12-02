"""
Database Handler - SQLite
Tables: model definitions (recipe JSON), counters, tests/reports, alarms, history
"""
import sqlite3
import logging
import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)
DB_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "scada.db"))


class DatabaseHandler:
    def __init__(self):
        self.db_path = DB_PATH
        self._create_tables()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _create_tables(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tag_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    tag_id TEXT NOT NULL,
                    value REAL,
                    quality INTEGER DEFAULT 1
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tag_history ON tag_history(tag_id, timestamp)")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS alarms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alarm_id TEXT NOT NULL,
                    name TEXT,
                    tag_id TEXT,
                    priority TEXT,
                    message TEXT,
                    value REAL,
                    setpoint REAL,
                    timestamp TEXT NOT NULL,
                    acknowledged INTEGER DEFAULT 0,
                    ack_timestamp TEXT,
                    ack_user TEXT
                )
            """)

            # Model definition (full recipe JSON: modules, states, limits, printer...)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS model_definitions (
                    model_code TEXT PRIMARY KEY,
                    definition TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Counter values / presets per model
            conn.execute("""
                CREATE TABLE IF NOT EXISTS counter_values (
                    model_code TEXT NOT NULL,
                    counter_id TEXT NOT NULL,
                    value REAL DEFAULT 0,
                    preset REAL DEFAULT 0,
                    updated_at TEXT,
                    PRIMARY KEY (model_code, counter_id)
                )
            """)

            # Test results (OK/NG product reports)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_code TEXT NOT NULL,
                    operator TEXT,
                    test_date TEXT NOT NULL,
                    test_time TEXT NOT NULL,
                    barcode TEXT,
                    result INTEGER NOT NULL,
                    measurements TEXT,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tests ON tests(model_code, test_date)")

            # IO page: user description per X/Y point (octal index 0..63)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS io_tags (
                    kind TEXT NOT NULL,
                    num INTEGER NOT NULL,
                    label TEXT DEFAULT '',
                    PRIMARY KEY (kind, num)
                )
            """)

            # Comments page: numbered comment lines (numbering starts at 0)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS comments (
                    num INTEGER PRIMARY KEY,
                    text TEXT DEFAULT ''
                )
            """)

            # App config (key-value) - e.g. the COMMON PLC address mapping
            conn.execute("""
                CREATE TABLE IF NOT EXISTS app_config (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            conn.commit()
        logger.info("Database initialized")

    # ---------------- IO page labels ----------------
    def get_io_labels(self) -> Dict:
        """{('X'|'Y', octal_index): description}"""
        out = {}
        try:
            with self._get_conn() as conn:
                for r in conn.execute("SELECT kind, num, label FROM io_tags"):
                    out[(r["kind"], r["num"])] = r["label"] or ""
        except Exception as e:
            logger.error(f"Get io labels error: {e}")
        return out

    def save_io_labels(self, labels: Dict) -> bool:
        """labels = {('X'|'Y', num): text}"""
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM io_tags")
                conn.executemany(
                    "INSERT INTO io_tags (kind, num, label) VALUES (?, ?, ?)",
                    [(k[0], k[1], v) for k, v in labels.items()])
                conn.commit()
            return True
        except Exception as e:
            logger.error(f"Save io labels error: {e}")
            return False

    # ---------------- Comments page ----------------
    def get_comments(self) -> List[str]:
        """Comment lines ordered by number (numbering starts at 0)."""
        try:
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT text FROM comments ORDER BY num").fetchall()
                return [r["text"] or "" for r in rows]
        except Exception as e:
            logger.error(f"Get comments error: {e}")
            return []

    def save_comments(self, texts: List[str]) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM comments")
                conn.executemany(
                    "INSERT INTO comments (num, text) VALUES (?, ?)",
                    [(i, t) for i, t in enumerate(texts)])
                conn.commit()
            return True
        except Exception as e:
            logger.error(f"Save comments error: {e}")
            return False

    # ---------------- App config (key-value) ----------------
    def get_config(self, key: str):
        try:
            with self._get_conn() as conn:
                row = conn.execute(
                    "SELECT value FROM app_config WHERE key=?",
                    (key,)).fetchone()
                return row["value"] if row else None
        except Exception as e:
            logger.error(f"Get config error: {e}")
            return None

    def set_config(self, key: str, value: str) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO app_config (key, value) "
                    "VALUES (?, ?)", (key, value))
                conn.commit()
            return True
        except Exception as e:
            logger.error(f"Set config error: {e}")
            return False

    # ---------------- Model definitions ----------------
    def get_model_definition(self, model_code: str) -> Optional[Dict]:
        try:
            with self._get_conn() as conn:
                row = conn.execute(
                    "SELECT definition FROM model_definitions WHERE model_code=?",
                    (model_code,)).fetchone()
                if row:
                    return json.loads(row["definition"])
        except Exception as e:
            logger.error(f"Get model def error: {e}")
        return None

    def get_all_model_definitions(self) -> List[Dict]:
        """Every stored definition (used to keep recipe numbers unique)."""
        try:
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT model_code, definition FROM model_definitions"
                ).fetchall()
            out = []
            for r in rows:
                try:
                    d = json.loads(r["definition"])
                except Exception:
                    continue
                if isinstance(d, dict):
                    d["model_code"] = r["model_code"]
                    out.append(d)
            return out
        except Exception as e:
            logger.error(f"Get all defs error: {e}")
            return []

    def save_model_definition(self, model_code: str, definition: Dict) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("""
                    INSERT INTO model_definitions (model_code, definition, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(model_code) DO UPDATE SET
                        definition=excluded.definition, updated_at=excluded.updated_at
                """, (model_code, json.dumps(definition), datetime.now().isoformat()))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Save model def error: {e}")
            return False

    def delete_model_definition(self, model_code: str) -> bool:
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM model_definitions WHERE model_code=?", (model_code,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Delete model def error: {e}")
            return False

    def get_all_model_codes_with_defs(self) -> List[str]:
        try:
            with self._get_conn() as conn:
                rows = conn.execute("SELECT model_code FROM model_definitions ORDER BY model_code").fetchall()
                return [r["model_code"] for r in rows]
        except Exception:
            return []

    # ---------------- Counters ----------------
    def get_counter_values(self, model_code: str) -> Dict[str, Dict]:
        result = {}
        try:
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT counter_id, value, preset FROM counter_values WHERE model_code=?",
                    (model_code,)).fetchall()
                for r in rows:
                    result[r["counter_id"]] = {"value": r["value"], "preset": r["preset"]}
        except Exception as e:
            logger.error(f"Get counters error: {e}")
        return result

    def set_counter(self, model_code: str, counter_id: str,
                    value: float = None, preset: float = None) -> bool:
        try:
            with self._get_conn() as conn:
                row = conn.execute(
                    "SELECT value, preset FROM counter_values WHERE model_code=? AND counter_id=?",
                    (model_code, counter_id)).fetchone()
                cur_val = row["value"] if row else 0
                cur_preset = row["preset"] if row else 0
                if value is not None:
                    cur_val = value
                if preset is not None:
                    cur_preset = preset
                conn.execute("""
                    INSERT INTO counter_values (model_code, counter_id, value, preset, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(model_code, counter_id) DO UPDATE SET
                        value=excluded.value, preset=excluded.preset, updated_at=excluded.updated_at
                """, (model_code, counter_id, cur_val, cur_preset, datetime.now().isoformat()))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Set counter error: {e}")
            return False

    # ---------------- Tests / Reports ----------------
    def add_test(self, model_code: str, operator: str, barcode: str,
                 result: int, measurements: Dict = None) -> bool:
        """result: 1 = OK, 2 = NG"""
        now = datetime.now()
        try:
            with self._get_conn() as conn:
                conn.execute("""
                    INSERT INTO tests (model_code, operator, test_date, test_time,
                                       barcode, result, measurements, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (model_code, operator, now.strftime("%d-%m-%Y"),
                      now.strftime("%I:%M:%S %p"), barcode, result,
                      json.dumps(measurements) if measurements else None,
                      now.isoformat()))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Add test error: {e}")
            return False

    def get_tests(self, model_code: str = "", operator: str = "",
                  from_date: str = "", to_date: str = "", limit: int = 2000) -> List[Dict]:
        """Dates format: dd-mm-yyyy"""
        q = "SELECT * FROM tests WHERE 1=1"
        args = []
        if model_code and model_code != "ALL":
            q += " AND model_code=?"
            args.append(model_code)
        if operator and operator != "ALL":
            q += " AND operator=?"
            args.append(operator)
        if from_date:
            q += " AND created_at >= ?"
            args.append(self._date_start(from_date))
        if to_date:
            q += " AND created_at <= ?"
            args.append(self._date_end(to_date))
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        try:
            with self._get_conn() as conn:
                rows = conn.execute(q, args).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    if d.get("measurements"):
                        try:
                            d["measurements"] = json.loads(d["measurements"])
                        except Exception:
                            d["measurements"] = {}
                    else:
                        d["measurements"] = {}
                    out.append(d)
                return out
        except Exception as e:
            logger.error(f"Get tests error: {e}")
            return []

    def delete_tests(self, model_code: str = "", from_date: str = "", to_date: str = "") -> int:
        q = "DELETE FROM tests WHERE 1=1"
        args = []
        if model_code and model_code != "ALL":
            q += " AND model_code=?"
            args.append(model_code)
        if from_date:
            q += " AND created_at >= ?"
            args.append(self._date_start(from_date))
        if to_date:
            q += " AND created_at <= ?"
            args.append(self._date_end(to_date))
        try:
            with self._get_conn() as conn:
                cur = conn.execute(q, args)
                conn.commit()
                return cur.rowcount
        except Exception as e:
            logger.error(f"Delete tests error: {e}")
            return 0

    def get_production_summary(self, from_date="", to_date="") -> List[Dict]:
        q = """
            SELECT model_code,
                   COUNT(*) as total,
                   SUM(CASE WHEN result=1 THEN 1 ELSE 0 END) as ok_count,
                   SUM(CASE WHEN result=2 THEN 1 ELSE 0 END) as ng_count
            FROM tests WHERE 1=1
        """
        args = []
        if from_date:
            q += " AND created_at >= ?"
            args.append(self._date_start(from_date))
        if to_date:
            q += " AND created_at <= ?"
            args.append(self._date_end(to_date))
        q += " GROUP BY model_code ORDER BY model_code"
        try:
            with self._get_conn() as conn:
                return [dict(r) for r in conn.execute(q, args).fetchall()]
        except Exception as e:
            logger.error(f"Summary error: {e}")
            return []

    def get_daily_production(self, from_date="", to_date="") -> List[Dict]:
        q = """
            SELECT test_date,
                   COUNT(*) as total,
                   SUM(CASE WHEN result=1 THEN 1 ELSE 0 END) as ok_count,
                   SUM(CASE WHEN result=2 THEN 1 ELSE 0 END) as ng_count
            FROM tests WHERE 1=1
        """
        args = []
        if from_date:
            q += " AND created_at >= ?"
            args.append(self._date_start(from_date))
        if to_date:
            q += " AND created_at <= ?"
            args.append(self._date_end(to_date))
        q += " GROUP BY test_date ORDER BY test_date DESC"
        try:
            with self._get_conn() as conn:
                return [dict(r) for r in conn.execute(q, args).fetchall()]
        except Exception as e:
            logger.error(f"Daily error: {e}")
            return []

    @staticmethod
    def _date_start(d: str) -> str:
        try:
            return datetime.strptime(d, "%d-%m-%Y").strftime("%Y-%m-%d") + "T00:00:00"
        except Exception:
            return d

    @staticmethod
    def _date_end(d: str) -> str:
        try:
            dt = datetime.strptime(d, "%d-%m-%Y") + timedelta(days=1)
            return dt.strftime("%Y-%m-%d") + "T00:00:00"
        except Exception:
            return d

    # ---------------- Alarms ----------------
    def log_alarm(self, alarm: Dict):
        try:
            with self._get_conn() as conn:
                conn.execute("""
                    INSERT INTO alarms (alarm_id, name, tag_id, priority, message, value, setpoint, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (alarm["alarm_id"], alarm["name"], alarm["tag_id"], alarm["priority"],
                      alarm["message"],
                      float(alarm["value"]) if alarm.get("value") is not None else None,
                      float(alarm["setpoint"]) if isinstance(alarm.get("setpoint"), (int, float)) else None,
                      alarm["timestamp"].isoformat()))
                conn.commit()
        except Exception as e:
            logger.error(f"Alarm log error: {e}")

    def acknowledge_alarm(self, alarm_id: str, user: str = ""):
        try:
            with self._get_conn() as conn:
                conn.execute("""
                    UPDATE alarms SET acknowledged=1, ack_timestamp=?, ack_user=?
                    WHERE id IN (SELECT id FROM alarms WHERE alarm_id=? AND acknowledged=0
                                 ORDER BY id DESC LIMIT 1)
                """, (datetime.now().isoformat(), user, alarm_id))
                conn.commit()
        except Exception as e:
            logger.error(f"Alarm ack error: {e}")

    def log_tag_history(self, snapshot: Dict[str, float], model_code: str = ""):
        ts = datetime.now().isoformat()
        rows = [(ts, f"{model_code}_{k}" if model_code else k,
                 float(v) if v is not None else None, 1)
                for k, v in snapshot.items() if v is not None]
        if not rows:
            return
        try:
            with self._get_conn() as conn:
                conn.executemany(
                    "INSERT INTO tag_history (timestamp, tag_id, value, quality) VALUES (?, ?, ?, ?)",
                    rows)
                conn.commit()
        except Exception as e:
            logger.error(f"Tag history error: {e}")

    def cleanup_old_data(self, retention_days: int = 90):
        cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat()
        try:
            with self._get_conn() as conn:
                conn.execute("DELETE FROM tag_history WHERE timestamp < ?", (cutoff,))
                conn.commit()
        except Exception as e:
            logger.error(f"Cleanup error: {e}")
