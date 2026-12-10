"""
EYE Q AI - MongoDB Atlas & MongoDB Server Database Engine
Primary database layer using PyMongo with TLS CA verification (certifi),
structured error diagnostics, schema indexes, and zero credential leakage.
"""

import os
import re
import time
import bcrypt
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import certifi
from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, TEXT, MongoClient
from pymongo.errors import ConfigurationError, OperationFailure, PyMongoError, ServerSelectionTimeoutError

ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
load_dotenv(ENV_PATH)


def mask_mongo_uri(uri: str) -> str:
    """Masks credentials in a MongoDB connection URI for safe diagnostic display."""
    if not uri:
        return "Not configured"
    return re.sub(r"://([^:]+):([^@]+)@", r"://\1:****@", uri)


def diagnose_mongo_error(exc: Exception, uri: str) -> Dict[str, Any]:
    """Classifies MongoDB / Atlas connection errors into actionable diagnostics."""
    msg = str(exc)
    lower = msg.lower()

    if isinstance(exc, OperationFailure) or "authentication failed" in lower or "bad auth" in lower:
        return {
            "category": "AUTHENTICATION_ERROR",
            "message": f"MongoDB authentication failed: {msg}",
            "remediation": "Verify your Atlas Database Access username and password in .env. URL-encode special characters in passwords (@, :, #, %).",
        }
    if "certificate" in lower or "ssl" in lower or "tls" in lower:
        return {
            "category": "TLS_CERTIFICATE_ERROR",
            "message": f"TLS/SSL handshake failed: {msg}",
            "remediation": "Ensure certifi CA certificates are up to date and TLS is enabled for mongodb+srv:// connections.",
        }
    if isinstance(exc, ConfigurationError) or "dns" in lower or "srv" in lower or "nxdomain" in lower:
        return {
            "category": "DNS_OR_URI_CONFIGURATION_ERROR",
            "message": f"Invalid MongoDB URI or SRV DNS failure: {msg}",
            "remediation": "Verify the mongodb+srv:// cluster hostname and ensure dnspython is installed.",
        }
    if isinstance(exc, ServerSelectionTimeoutError) or "timed out" in lower or "timeout" in lower or "refused" in lower:
        is_atlas = uri.startswith("mongodb+srv://") or "mongodb.net" in lower
        return {
            "category": "NETWORK_OR_IP_ALLOWLIST_ERROR",
            "message": f"Unable to reach MongoDB server: {msg}",
            "remediation": (
                "In MongoDB Atlas -> Network Access, allowlist your current IP address (or 0.0.0.0/0 for dev) and check outbound port 27017."
                if is_atlas
                else "Ensure the local MongoDB service is running on 127.0.0.1:27017 or configure your MongoDB Atlas SRV URI."
            ),
        }
    return {
        "category": "MONGODB_CONNECTION_ERROR",
        "message": f"MongoDB error: {msg}",
        "remediation": "Check MONGODB_URI in .env and verify cluster permissions.",
    }


class MongoAtlasManager:
    """
    Manages MongoDB Atlas / MongoDB client lifecycle, collection schemas/indexes,
    and full health diagnostics for all EYE Q AI collections.
    """

    COLLECTIONS = [
        "users",
        "cameras",
        "uploaded_files",
        "detection_results",
        "events",
        "incident_descriptions",
        "alerts",
        "alert_rules",
        "video_metadata",
        "search_history",
        "system_logs",
        "investigation_cases",
    ]

    def __init__(self):
        self.client: Optional[MongoClient] = None
        self.db = None
        self.connected: bool = False
        self.last_error: Optional[str] = None
        self.last_diagnostic: Optional[Dict[str, Any]] = None
        self.last_ping_ms: Optional[float] = None
        self.db_name: str = os.getenv("MONGODB_DB_NAME", "eye_q_ai_surveillance")
        self.uri: str = os.getenv("MONGODB_URI", "").strip()
        self.indexes_ready: bool = False

    def connect(self, custom_uri: Optional[str] = None, custom_db_name: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """Attempts to connect to MongoDB Atlas / Server and verify live ping."""
        load_dotenv(ENV_PATH, override=True)
        uri = (custom_uri if custom_uri is not None else os.getenv("MONGODB_URI", "")).strip()
        db_name = (custom_db_name if custom_db_name is not None else os.getenv("MONGODB_DB_NAME", "eye_q_ai_surveillance")).strip()

        self.uri = uri
        self.db_name = db_name or "eye_q_ai_surveillance"

        if not uri:
            self.connected = False
            self.db = None
            self.last_ping_ms = None
            self.last_error = "MONGODB_URI is not configured in .env."
            self.last_diagnostic = {
                "category": "MISSING_URI",
                "message": self.last_error,
                "remediation": "Set MONGODB_URI in .env (Atlas mongodb+srv://... or mongodb://127.0.0.1:27017).",
            }
            return False, self.last_error

        if "<" in uri or "your_" in uri.lower():
            self.connected = False
            self.db = None
            self.last_ping_ms = None
            self.last_error = "MONGODB_URI contains placeholder text. Replace with actual credentials."
            self.last_diagnostic = {
                "category": "PLACEHOLDER_URI",
                "message": self.last_error,
                "remediation": "Replace <username> and <password> in MONGODB_URI with valid MongoDB Atlas credentials.",
            }
            return False, self.last_error

        try:
            if self.client:
                self.client.close()

            client_kwargs: Dict[str, Any] = {
                "serverSelectionTimeoutMS": 5000,
                "connectTimeoutMS": 5000,
                "socketTimeoutMS": 10000,
                "retryWrites": True,
            }
            if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
                client_kwargs["tlsCAFile"] = certifi.where()

            self.client = MongoClient(uri, **client_kwargs)
            t0 = time.perf_counter()
            self.client.admin.command("ping")
            self.last_ping_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            self.db = self.client[self.db_name]
            self.connected = True
            self.last_error = None
            self.last_diagnostic = None
            self.ensure_indexes()
            return True, None
        except (ServerSelectionTimeoutError, ConfigurationError, OperationFailure, PyMongoError, Exception) as exc:
            self.connected = False
            self.db = None
            self.last_ping_ms = None
            diag = diagnose_mongo_error(exc, uri)
            self.last_diagnostic = diag
            self.last_error = diag["message"]
            return False, self.last_error

    def ping_health(self) -> Dict[str, Any]:
        """Performs a live ping check without faking success."""
        if not self.client or not self.connected:
            return self.get_status()
        try:
            t0 = time.perf_counter()
            self.client.admin.command("ping")
            self.last_ping_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            self.last_error = None
            self.last_diagnostic = None
        except Exception as exc:
            self.connected = False
            self.last_ping_ms = None
            diag = diagnose_mongo_error(exc, self.uri)
            self.last_diagnostic = diag
            self.last_error = diag["message"]
        return self.get_status()

    def ensure_indexes(self):
        """Creates collection indexes for fast forensic queries and per-user isolation."""
        if not self.connected or self.db is None:
            return

        try:
            # 1. Users
            self.db.users.create_index([("user_id", ASCENDING)], unique=True)
            self.db.users.create_index([("email", ASCENDING)], unique=True)
            self.db.users.create_index([("username", ASCENDING)], unique=True)

            # 2. Cameras
            self.db.cameras.create_index([("camera_id", ASCENDING)], unique=True)
            self.db.cameras.create_index([("status", ASCENDING)])

            # 3. Uploaded Files
            self.db.uploaded_files.create_index([("upload_id", ASCENDING)], unique=True)
            self.db.uploaded_files.create_index([("user_id", ASCENDING), ("uploaded_at", DESCENDING)])
            self.db.uploaded_files.create_index([("file_type", ASCENDING), ("status", ASCENDING)])

            # 4. Detection Results
            self.db.detection_results.create_index([("result_id", ASCENDING)], unique=True)
            self.db.detection_results.create_index([("upload_id", ASCENDING)], unique=True)
            self.db.detection_results.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

            # 5. Events
            self.db.events.create_index([("event_id", ASCENDING)], unique=True)
            self.db.events.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
            self.db.events.create_index([("camera_id", ASCENDING), ("timestamp", DESCENDING)])
            self.db.events.create_index([("timestamp", DESCENDING)])
            self.db.events.create_index([("category", ASCENDING)])
            self.db.events.create_index([("severity", ASCENDING)])
            self.db.events.create_index([("status", ASCENDING)])
            self.db.events.create_index(
                [("title", TEXT), ("description", TEXT), ("zone_breached", TEXT)],
                name="events_text_search_idx",
            )

            # 6. Incident Descriptions
            self.db.incident_descriptions.create_index([("event_id", ASCENDING)], unique=True)
            self.db.incident_descriptions.create_index([("camera_id", ASCENDING), ("timestamp", DESCENDING)])

            # 7. Alerts
            self.db.alerts.create_index([("alert_id", ASCENDING)], unique=True)
            self.db.alerts.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
            self.db.alerts.create_index([("status", ASCENDING), ("severity", ASCENDING)])
            self.db.alerts.create_index([("camera_id", ASCENDING)])

            # 8. Alert Rules
            self.db.alert_rules.create_index([("id", ASCENDING)], unique=True)

            # 9. Video Metadata
            self.db.video_metadata.create_index([("video_id", ASCENDING)], unique=True)
            self.db.video_metadata.create_index([("camera_id", ASCENDING), ("uploaded_at", DESCENDING)])

            # 10. Search History
            self.db.search_history.create_index([("query_id", ASCENDING)], unique=True)
            self.db.search_history.create_index([("user_id", ASCENDING), ("executed_at", DESCENDING)])

            # 11. System Logs
            self.db.system_logs.create_index([("timestamp", DESCENDING)])
            self.db.system_logs.create_index([("actor", ASCENDING), ("timestamp", DESCENDING)])
            self.db.system_logs.create_index([("level", ASCENDING)])

            # 12. Investigation Cases
            self.db.investigation_cases.create_index([("case_id", ASCENDING)], unique=True)

            self.indexes_ready = True
        except PyMongoError as exc:
            self.last_error = f"Index creation warning: {str(exc)}"

    def get_status(self) -> Dict[str, Any]:
        collection_stats = {}
        if self.connected and self.db is not None:
            try:
                for col in self.COLLECTIONS:
                    collection_stats[col] = self.db[col].count_documents({})
            except PyMongoError:
                pass

        is_atlas = self.uri.startswith("mongodb+srv://") or "mongodb.net" in self.uri.lower()
        return {
            "connected": self.connected,
            "engine": ("MongoDB Atlas" if is_atlas else "MongoDB Server") if self.connected else "Disconnected",
            "is_atlas": is_atlas,
            "db_name": self.db_name,
            "uri_configured": bool(self.uri),
            "uri_masked": mask_mongo_uri(self.uri),
            "ping_ms": self.last_ping_ms,
            "indexes_ready": self.indexes_ready,
            "error": self.last_error,
            "diagnostic": self.last_diagnostic,
            "collections": collection_stats,
        }

    @staticmethod
    def _clean(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if doc is None:
            return None
        d = dict(doc)
        d.pop("_id", None)
        return d

    def _clean_many(self, cursor) -> List[Dict[str, Any]]:
        return [self._clean(doc) for doc in cursor]

    def seed_defaults(self):
        if not self.connected or self.db is None:
            return

        if self.db.users.count_documents({}) == 0:
            pw_hash = bcrypt.hashpw(b"Security@2026", bcrypt.gensalt()).decode("utf-8")
            now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            self.db.users.insert_one({
                "user_id": "USR-ADMIN-01",
                "username": "commander",
                "email": "commander@iq-ai.sec",
                "full_name": "Commander R. Vance",
                "role": "ADMIN",
                "badge_id": "BADGE-4092",
                "department": "Metro Security & Forensics Command",
                "phone": "+1 (555) 019-4092",
                "password_hash": pw_hash,
                "avatar_initials": "RV",
                "preferences": {"notifications": True, "sound_alerts": True, "default_grid": "2x2"},
                "created_at": now_utc,
                "last_login": now_utc,
            })

        if self.db.cameras.count_documents({}) == 0:
            now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            cameras = [
                {"camera_id": "CAM-01", "name": "Main Gate & Barrier", "location": "North Perimeter Entrance", "zone": "Perimeter Gate", "resolution": "1920x1080", "fps": 30, "status": "OFFLINE", "stream_type": "RTSP", "stream_source": "", "ai_enabled": True, "created_at": now_str},
                {"camera_id": "CAM-02", "name": "Restricted Vault Corridor", "location": "Building B - Basement 1", "zone": "Vault Entry Portal", "resolution": "1920x1080", "fps": 25, "status": "OFFLINE", "stream_type": "RTSP", "stream_source": "", "ai_enabled": True, "created_at": now_str},
                {"camera_id": "CAM-03", "name": "Visitor Reception Lobby", "location": "Administration HQ - Ground Floor", "zone": "Lobby Waiting Area", "resolution": "3840x2160", "fps": 30, "status": "OFFLINE", "stream_type": "RTSP", "stream_source": "", "ai_enabled": True, "created_at": now_str},
                {"camera_id": "CAM-04", "name": "East Fence & Emergency Exit", "location": "East Perimeter Outer Wall", "zone": "Restricted Zone A", "resolution": "1920x1080", "fps": 30, "status": "OFFLINE", "stream_type": "RTSP", "stream_source": "", "ai_enabled": True, "created_at": now_str},
                {"camera_id": "CAM-05", "name": "Loading Dock & Warehouse", "location": "Logistics Bay 3", "zone": "Bay 3 Hazardous Area", "resolution": "1920x1080", "fps": 30, "status": "OFFLINE", "stream_type": "RTSP", "stream_source": "", "ai_enabled": True, "created_at": now_str},
                {"camera_id": "CAM-06", "name": "Parking Deck Level 2", "location": "South Parking Structure", "zone": "Parking Section D", "resolution": "1920x1080", "fps": 25, "status": "OFFLINE", "stream_type": "RTSP", "stream_source": "", "ai_enabled": True, "created_at": now_str},
            ]
            self.db.cameras.insert_many(cameras)

        if self.db.alert_rules.count_documents({}) == 0:
            rules = [
                {"id": 1, "rule_name": "Unauthorized Perimeter Intrusion", "camera_id": "CAM-04", "event_type": "INTRUSION", "threshold_seconds": 2.0, "severity": "CRITICAL", "is_enabled": True, "notify_channel": "DASHBOARD,AUDIO,SMS"},
                {"id": 2, "rule_name": "Vault Corridor Loitering Alert", "camera_id": "CAM-02", "event_type": "LOITERING", "threshold_seconds": 15.0, "severity": "HIGH", "is_enabled": True, "notify_channel": "DASHBOARD,AUDIO"},
                {"id": 3, "rule_name": "Unattended Luggage / Bag Detection", "camera_id": "CAM-03", "event_type": "UNATTENDED_OBJECT", "threshold_seconds": 30.0, "severity": "HIGH", "is_enabled": True, "notify_channel": "DASHBOARD,AUDIO"},
                {"id": 4, "rule_name": "Crowd Surge / High Density Formation", "camera_id": "CAM-01", "event_type": "CROWD_SURGE", "threshold_seconds": 5.0, "severity": "MEDIUM", "is_enabled": True, "notify_channel": "DASHBOARD"},
                {"id": 5, "rule_name": "Suspicious Vehicle Lingering After Hours", "camera_id": "CAM-06", "event_type": "LOITERING", "threshold_seconds": 60.0, "severity": "MEDIUM", "is_enabled": True, "notify_channel": "DASHBOARD"},
            ]
            self.db.alert_rules.insert_many(rules)
