"""
SCADA System - main entry
Flow: Login -> Screen Selection (model + role buttons) -> screens
Auto: 100ms block polling of all memory bits + data registers
"""
import tkinter as tk
import logging
import os
import yaml

os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.FileHandler("logs/scada.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

from auth.auth_manager import AuthManager
from database.db_handler import DatabaseHandler
from models.model_manager import ModelManager
from core.data_manager import HighSpeedDataManager

from screens.login_screen import LoginScreen
from screens.menu_screen import MenuScreen
from screens.testing_screen import TestingScreen
from screens.manual_screen import ManualScreen
from screens.reports_screen import ReportsScreen, ReportTypeDialog
from screens.settings_screen import SettingsScreen
from screens.user_mgmt_screen import UserMgmtScreen
from screens.printer_scanner_screen import PrinterScannerScreen
from screens.comm_settings_screen import CommSettingsScreen
from screens.io_screen import IOScreen
from screens.comments_screen import CommentsScreen


def load_config():
    try:
        with open("config.yaml", "r") as f:
            return yaml.safe_load(f) or {}
    except Exception as e:
        logger.warning(f"Config load error: {e}")
        return {}


class SCADASystem:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.config = load_config()

        self.auth = AuthManager()
        self.db = DatabaseHandler()
        self.model_mgr = ModelManager(self.db)
        self.dm = HighSpeedDataManager(self.db, self.model_mgr)
        self.dm.initialize_plcs(self.config.get("plcs", []))

        self.container = tk.Frame(self.root, bg="#C9C4B8")
        self.screen = None
        self.menu = None

        self._seed()

    # ---------------- seed ----------------
    def _seed(self):
        existing = {m["model_code"] for m in self.auth.get_all_models()}
        for i, m in enumerate(self.config.get("models", [])):
            code = m["model_code"]
            if code not in existing:
                self.auth.create_model(code, m.get("model_name", code),
                                       m.get("description", ""))
            variant = m.get("variant", "A")
            self.model_mgr.ensure_definition(code, m.get("model_name", code), variant)
        # self-heal recipes that exist only in the database (e.g. 1273E,
        # created outside config.yaml) so they get the current structure too
        config_codes = {m["model_code"] for m in self.config.get("models", [])}
        for mo in self.auth.get_all_models():
            if mo["model_code"] not in config_codes:
                self.model_mgr.ensure_definition(
                    mo["model_code"],
                    mo.get("model_name") or mo["model_code"], "A")
        # assign all models to all users
        models = self.auth.get_all_models()
        for u in self.auth.get_all_users():
            for mo in models:
                self.auth.assign_model_to_user(u["id"], mo["id"])
        logger.info(f"Seeded {len(models)} models")

    # ---------------- screen switching ----------------
    def _clear(self):
        if self.screen is not None:
            try:
                if hasattr(self.screen, "on_hide"):
                    self.screen.on_hide()
                self.screen.pack_forget()
            except Exception:
                pass
            self.screen = None
        self.menu = None
        for w in self.container.winfo_children():
            w.destroy()

    def _show_login(self):
        self._clear()
        self.container.pack_forget()
        self.root.deiconify()
        self.root.geometry("440x320")
        self.root.title("SCADA System")
        self.screen = LoginScreen(self.root, self.auth, self._on_login)

    def _on_login(self, user):
        # switch to container
        try:
            for w in self.root.winfo_children():
                if w is not self.container:
                    w.destroy()
        except Exception:
            pass
        self.screen = None
        self.container.pack(fill="both", expand=True)
        self.root.title("SCADA System")
        # adjustable window: min size + start maximized
        self.root.minsize(1024, 600)
        try:
            self.root.state("zoomed")      # Windows maximize
        except Exception:
            self.root.geometry("1366x768")
        self.dm.start()
        self._show_menu()

    def _show_menu(self):
        self._clear()
        codes = [m["model_code"] for m in self.auth.get_all_models()]
        self.menu = MenuScreen(self.container, self.auth, self.dm, codes,
                               on_navigate=self._navigate, on_logout=self._on_logout)
        self.menu.pack(fill="both", expand=True)
        self.screen = self.menu

    def _navigate(self, key, model_code):
        if key == "testing":
            self._show_testing(model_code, manual=False)
        elif key == "manual":
            self._show_testing(model_code, manual=True)
        elif key == "report":
            ReportTypeDialog(self.container, lambda rt: self._show_report(model_code, rt))
        elif key == "general":
            self._show_settings("params", model_code)
        elif key == "plcmap":
            self._show_settings("plcmap", model_code)
        elif key == "users":
            self._show_legacy(UserMgmtScreen)
        elif key == "print":
            self._show_legacy(PrinterScannerScreen)
        elif key == "change":
            self._show_legacy(CommSettingsScreen)
        elif key == "io":
            self._show_legacy(IOScreen)
        elif key == "comments":
            self._show_legacy(CommentsScreen)

    def _wrap_close(self, back_fn):
        return back_fn

    def _show_testing(self, model_code, manual):
        self._clear()
        cls = ManualScreen if manual else TestingScreen
        self.screen = cls(self.container, self.auth, self.dm, self.db,
                          model_code, on_close=self._show_menu)
        self.screen.pack(fill="both", expand=True)
        self.screen.on_show()

    def _show_report(self, model_code, report_type):
        self._clear()
        codes = [m["model_code"] for m in self.auth.get_all_models()]
        self.screen = ReportsScreen(self.container, self.auth, self.dm, self.db,
                                    codes, on_close=self._show_menu,
                                    report_type=report_type)
        self.screen.pack(fill="both", expand=True)
        self.screen.on_show()

    def _show_settings(self, mode, model_code=None):
        self._clear()
        codes = [m["model_code"] for m in self.auth.get_all_models()]
        self.screen = SettingsScreen(self.container, self.auth, self.dm, self.db,
                                     codes, on_close=self._show_menu, mode=mode,
                                     start_model=model_code)
        self.screen.pack(fill="both", expand=True)
        self.screen.on_show()

    def _show_legacy(self, cls):
        self._clear()
        self.screen = cls(self.container, self.dm, None, self.db, self.auth,
                          on_back=self._show_menu)
        self.screen.pack(fill="both", expand=True)
        if hasattr(self.screen, "on_show"):
            self.screen.on_show()

    def _on_logout(self):
        self.dm.stop()
        self._show_login()

    # ---------------- run ----------------
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._show_login()
        self.root.mainloop()

    def _close(self):
        logger.info("Shutting down")
        self.dm.stop()
        self.root.destroy()


if __name__ == "__main__":
    SCADASystem().run()
