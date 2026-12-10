"""
IQ AI - Configurable Rules & Real-Time Alerts Engine
Evaluates live vision analytics incidents against user-defined security policies.
Dispatches audio-visual dashboard alerts and incident logs for police and security officers.
"""

import time
from typing import List, Dict, Any, Optional
from .database import get_alert_rules, insert_event, insert_alert, get_alerts


class AlertDispatcher:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AlertDispatcher, cls).__new__(cls)
            cls._instance.active_alerts = []
            cls._instance.last_alert_time = {}
        return cls._instance

    def evaluate_and_dispatch(
        self,
        camera_id: str,
        incidents: List[Dict[str, Any]],
        event_generator,
        camera_meta: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Matches raw visual incidents against active alert rules.
        If threshold criteria are met, raises a high-priority alert.
        """
        rules = get_alert_rules()
        dispatched = []
        now = time.time()

        for inc in incidents:
            cat = inc.get("category")
            dwell = inc.get("dwell_time", 0.0)

            # Find matching rules
            matching_rule = None
            for r in rules:
                if not r["is_enabled"]:
                    continue
                cam_match = (r["camera_id"] == "ALL" or r["camera_id"] == camera_id)
                type_match = (r["event_type"] == cat)

                if cam_match and type_match:
                    threshold = r.get("threshold_seconds", 0.0)
                    if dwell >= threshold:
                        matching_rule = r
                        break

            if matching_rule:
                # Cooldown debounce: prevent alert spam within 10 seconds for same camera and category
                cooldown_key = f"{camera_id}_{cat}"
                last_time = self.last_alert_time.get(cooldown_key, 0.0)
                if now - last_time < 12.0:
                    continue

                self.last_alert_time[cooldown_key] = now

                # Generate LLM description
                timestamp_str = time.strftime("%Y-%m-%d %H:%M:%S")
                desc = event_generator.generate_description(
                    camera_id=camera_id,
                    camera_name=camera_meta.get("name", "Surveillance Feed"),
                    camera_location=camera_meta.get("location", "Sector Alpha"),
                    timestamp=timestamp_str,
                    category=cat,
                    detected_objects=[inc.get("class_name", "entity")],
                    zone_breached=inc.get("zone_breached", "Security Zone"),
                    dwell_time_seconds=dwell
                )

                event_id = f"EVT-{int(now)}-{camera_id}"
                event_record = {
                    "event_id": event_id,
                    "camera_id": camera_id,
                    "timestamp": timestamp_str,
                    "category": cat,
                    "severity": matching_rule.get("severity", "HIGH"),
                    "title": inc.get("title", f"Security Alert: {cat}"),
                    "description": desc,
                    "detected_objects": [inc.get("class_name", "entity")],
                    "zone_breached": inc.get("zone_breached", "Monitored Zone"),
                    "dwell_time_seconds": dwell,
                    "confidence": inc.get("confidence", 0.92),
                    "status": "NEW"
                }

                # Save event & alert to database
                insert_event(event_record)

                alert_payload = {
                    **event_record,
                    "alert_id": f"ALT-{event_id}",
                    "rule_id": matching_rule.get("id"),
                    "rule_triggered": matching_rule["rule_name"],
                    "rule_name": matching_rule["rule_name"],
                    "notify_channel": matching_rule["notify_channel"],
                    "raised_at": time.time()
                }
                insert_alert(alert_payload)

                self.active_alerts.insert(0, alert_payload)
                # Keep last 20 in memory queue
                self.active_alerts = self.active_alerts[:20]
                dispatched.append(alert_payload)

        return dispatched

    def get_recent_alerts(self, limit: int = 10) -> List[Dict[str, Any]]:
        db_alerts = get_alerts(limit=limit)
        if db_alerts:
            return db_alerts
        return self.active_alerts[:limit]

    def clear_alert(self, event_id: str):
        self.active_alerts = [a for a in self.active_alerts if a["event_id"] != event_id]
