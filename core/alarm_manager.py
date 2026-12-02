"""
Alarm Manager - Evaluates alarm conditions for current model
"""
import logging
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class AlarmManager:
    def __init__(self, db_handler):
        self.db = db_handler
        self.alarms_config: List[Dict] = []
        self.active_alarms: Dict[str, Dict] = {}
        self.acknowledged: set = set()
        self.alarm_callbacks: List = []

    def load_alarms(self, alarms_config: List[Dict]):
        self.alarms_config = alarms_config

    def check_alarms(self, tag_values: Dict, model_code: str = ""):
        """Check all alarm conditions against current tag values"""
        for alarm in self.alarms_config:
            tag_id = alarm["tag_id"]
            full_tag = f"{model_code}_{tag_id}" if model_code else tag_id
            value = tag_values.get(full_tag)
            
            if value is None:
                continue
            
            condition = alarm["condition"]
            setpoint = alarm["setpoint"]
            triggered = self._evaluate(value, condition, setpoint)
            alarm_id = alarm["alarm_id"]

            if triggered:
                if alarm_id not in self.active_alarms:
                    alarm_data = {
                        "alarm_id": alarm_id,
                        "name": alarm["name"],
                        "tag_id": tag_id,
                        "priority": alarm.get("priority", "MEDIUM"),
                        "message": alarm["message"],
                        "value": value,
                        "setpoint": setpoint,
                        "timestamp": datetime.now(),
                        "acknowledged": False
                    }
                    self.active_alarms[alarm_id] = alarm_data
                    self.db.log_alarm(alarm_data)
                    logger.warning(f"ALARM: {alarm['name']} - {alarm['message']}")
                    self._notify_alarm_callbacks()
            else:
                if alarm_id in self.active_alarms:
                    del self.active_alarms[alarm_id]
                    self.acknowledged.discard(alarm_id)
                    self._notify_alarm_callbacks()

    def _evaluate(self, value, condition: str, setpoint) -> bool:
        try:
            if condition == ">":
                return float(value) > float(setpoint)
            elif condition == "<":
                return float(value) < float(setpoint)
            elif condition == ">=":
                return float(value) >= float(setpoint)
            elif condition == "<=":
                return float(value) <= float(setpoint)
            elif condition == "==":
                return value == setpoint
            elif condition == "!=":
                return value != setpoint
        except Exception:
            return False
        return False

    def acknowledge_alarm(self, alarm_id: str, user: str = ""):
        if alarm_id in self.active_alarms:
            self.active_alarms[alarm_id]["acknowledged"] = True
            self.acknowledged.add(alarm_id)
            self.db.acknowledge_alarm(alarm_id, user)
            self._notify_alarm_callbacks()
            logger.info(f"Alarm acknowledged: {alarm_id}")

    def acknowledge_all(self, user: str = ""):
        for alarm_id in list(self.active_alarms.keys()):
            self.acknowledge_alarm(alarm_id, user)

    def get_active_alarms(self) -> List[Dict]:
        return sorted(
            self.active_alarms.values(),
            key=lambda a: (
                {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}.get(a["priority"], 4),
                a["timestamp"]
            )
        )

    def get_unacknowledged_count(self) -> int:
        return sum(1 for a in self.active_alarms.values() if not a["acknowledged"])

    def register_alarm_callback(self, callback):
        self.alarm_callbacks.append(callback)

    def _notify_alarm_callbacks(self):
        for cb in self.alarm_callbacks:
            try:
                cb()
            except Exception as e:
                logger.error(f"Alarm callback error: {e}")