"""
IQ_AI - Unified Database Layer (MongoDB Atlas Primary + SQLite Fallback)
Provides full CRUD, schema/index management, analytics aggregations, and error handling
for all 10 collections:
  users, cameras, events, incident_descriptions, alerts, alert_rules,
  video_metadata, search_history, system_logs, investigation_cases
"""

import json
import os
import sqlite3
import uuid
import bcrypt
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from pymongo import DESCENDING
from pymongo.errors import PyMongoError

from .mongo_db import MongoAtlasManager, mask_mongo_uri

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)

DB_DIR = os.path.join(BASE_DIR, "storage")
DB_PATH = os.path.join(DB_DIR, "iq_ai.db")
CLIPS_DIR = os.path.join(DB_DIR, "clips")
THUMBS_DIR = os.path.join(DB_DIR, "thumbnails")
UPLOADS_DIR = os.path.join(DB_DIR, "uploads")
REPORTS_DIR = os.path.join(DB_DIR, "reports")

# Global MongoDB Atlas manager singleton
mongo_manager = MongoAtlasManager()


def get_connection() -> sqlite3.Connection:
    """Returns a SQLite connection (used for local fallback & clip_manager compatibility)."""
    os.makedirs(DB_DIR, exist_ok=True)
    os.makedirs(CLIPS_DIR, exist_ok=True)
    os.makedirs(THUMBS_DIR, exist_ok=True)
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _use_mongo() -> bool:
    return mongo_manager.connected and mongo_manager.db is not None


def get_db_status(live_ping: bool = False) -> Dict[str, Any]:
    """Returns detailed database health and MongoDB Atlas diagnostics."""
    mongo_status = mongo_manager.ping_health() if live_ping else mongo_manager.get_status()
    fallback_allowed = os.getenv("ALLOW_SQLITE_FALLBACK", "true").lower() == "true"
    return {
        "primary_engine": "mongodb_atlas",
        "active_engine": "mongodb_atlas" if _use_mongo() else ("sqlite_fallback" if fallback_allowed else "disconnected"),
        "mongodb": mongo_status,
        "sqlite_fallback_active": (not _use_mongo()) and fallback_allowed,
        "sqlite_path": DB_PATH if (not _use_mongo() and fallback_allowed) else None,
    }


def reconnect_mongo(uri: Optional[str] = None, db_name: Optional[str] = None) -> Dict[str, Any]:
    """Tests and switches/reconnects to MongoDB Atlas, seeding defaults if empty."""
    ok, err = mongo_manager.connect(custom_uri=uri, custom_db_name=db_name)
    if ok:
        _seed_mongo_if_empty()
        log_system_activity("INFO", "DATABASE", "Connected to MongoDB Atlas", "system", {"db_name": mongo_manager.db_name})
    return get_db_status()


def _init_sqlite_schema():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT DEFAULT 'OPERATOR',
        badge_id TEXT DEFAULT '',
        department TEXT DEFAULT 'Security Operations Center',
        phone TEXT DEFAULT '',
        password_hash TEXT NOT NULL,
        avatar_initials TEXT DEFAULT 'OP',
        preferences TEXT DEFAULT '{}',
        created_at TEXT,
        last_login TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cameras (
        camera_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        location TEXT NOT NULL,
        zone TEXT DEFAULT 'General',
        resolution TEXT DEFAULT '1920x1080',
        fps INTEGER DEFAULT 30,
        status TEXT DEFAULT 'OFFLINE',
        stream_type TEXT DEFAULT 'RTSP',
        stream_source TEXT DEFAULT '',
        ai_enabled INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Add missing columns gracefully if upgrading an existing iq_ai.db
    existing_cam_cols = {row[1] for row in cursor.execute("PRAGMA table_info(cameras)").fetchall()}
    for col_name, col_def in [("zone", "TEXT DEFAULT 'General'"), ("fps", "INTEGER DEFAULT 30"), ("ai_enabled", "INTEGER DEFAULT 1")]:
        if col_name not in existing_cam_cols:
            cursor.execute(f"ALTER TABLE cameras ADD COLUMN {col_name} {col_def};")

    # Normalize any legacy SIMULATED cameras to honest OFFLINE state until a real source is connected
    cursor.execute("""
        UPDATE cameras
        SET status = 'OFFLINE', stream_type = 'RTSP', stream_source = ''
        WHERE stream_type = 'SIMULATED'
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT UNIQUE NOT NULL,
        camera_id TEXT NOT NULL,
        user_id TEXT DEFAULT 'USR-ADMIN-01',
        upload_id TEXT DEFAULT '',
        timestamp TIMESTAMP NOT NULL,
        category TEXT NOT NULL,
        severity TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        detected_objects TEXT,
        zone_breached TEXT,
        dwell_time_seconds REAL DEFAULT 0.0,
        clip_path TEXT,
        thumbnail_path TEXT,
        confidence REAL DEFAULT 0.90,
        status TEXT DEFAULT 'NEW',
        investigation_notes TEXT DEFAULT '',
        FOREIGN KEY (camera_id) REFERENCES cameras (camera_id)
    );
    """)

    existing_ev_cols = {row[1] for row in cursor.execute("PRAGMA table_info(events)").fetchall()}
    for col_name, col_def in [("user_id", "TEXT DEFAULT 'USR-ADMIN-01'"), ("upload_id", "TEXT DEFAULT ''")]:
        if col_name not in existing_ev_cols:
            cursor.execute(f"ALTER TABLE events ADD COLUMN {col_name} {col_def};")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS incident_descriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT UNIQUE NOT NULL,
        camera_id TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        model_used TEXT DEFAULT 'Contextual Synthesis',
        created_at TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        alert_id TEXT UNIQUE NOT NULL,
        event_id TEXT,
        user_id TEXT DEFAULT 'USR-ADMIN-01',
        upload_id TEXT DEFAULT '',
        rule_id INTEGER,
        rule_name TEXT,
        camera_id TEXT NOT NULL,
        severity TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        status TEXT DEFAULT 'NEW',
        acknowledged_by TEXT DEFAULT '',
        resolved_by TEXT DEFAULT '',
        notify_channel TEXT DEFAULT 'DASHBOARD',
        timestamp TEXT NOT NULL,
        updated_at TEXT
    );
    """)

    existing_al_cols = {row[1] for row in cursor.execute("PRAGMA table_info(alerts)").fetchall()}
    for col_name, col_def in [("user_id", "TEXT DEFAULT 'USR-ADMIN-01'"), ("upload_id", "TEXT DEFAULT ''")]:
        if col_name not in existing_al_cols:
            cursor.execute(f"ALTER TABLE alerts ADD COLUMN {col_name} {col_def};")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uploaded_files (
        upload_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        filename TEXT NOT NULL,
        file_type TEXT NOT NULL,
        mime_type TEXT DEFAULT '',
        file_size_bytes INTEGER DEFAULT 0,
        storage_provider TEXT DEFAULT 'local',
        storage_path TEXT NOT NULL,
        annotated_path TEXT DEFAULT '',
        processed_video_path TEXT DEFAULT '',
        camera_id TEXT DEFAULT 'CAM-UPLOAD',
        status TEXT DEFAULT 'PROCESSING',
        progress INTEGER DEFAULT 0,
        error_message TEXT DEFAULT '',
        summary TEXT DEFAULT '',
        uploaded_at TEXT NOT NULL,
        completed_at TEXT DEFAULT ''
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS detection_results (
        result_id TEXT PRIMARY KEY,
        upload_id TEXT UNIQUE NOT NULL,
        user_id TEXT NOT NULL,
        file_type TEXT NOT NULL,
        detections TEXT DEFAULT '[]',
        object_counts TEXT DEFAULT '{}',
        incidents TEXT DEFAULT '[]',
        timeline TEXT DEFAULT '[]',
        keyframes TEXT DEFAULT '[]',
        ai_description TEXT DEFAULT '',
        duration_seconds REAL DEFAULT 0.0,
        duration_formatted TEXT DEFAULT '00:00',
        event_ids TEXT DEFAULT '[]',
        alert_ids TEXT DEFAULT '[]',
        created_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS alert_rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rule_name TEXT NOT NULL,
        camera_id TEXT DEFAULT 'ALL',
        event_type TEXT NOT NULL,
        threshold_seconds REAL DEFAULT 10.0,
        severity TEXT DEFAULT 'HIGH',
        is_enabled INTEGER DEFAULT 1,
        notify_channel TEXT DEFAULT 'DASHBOARD'
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS video_metadata (
        video_id TEXT PRIMARY KEY,
        filename TEXT NOT NULL,
        camera_id TEXT NOT NULL,
        duration_seconds REAL DEFAULT 0.0,
        duration_formatted TEXT DEFAULT '00:00',
        fps REAL DEFAULT 0.0,
        file_size_bytes INTEGER DEFAULT 0,
        file_path TEXT NOT NULL,
        object_counts TEXT DEFAULT '{}',
        incidents_count INTEGER DEFAULT 0,
        timeline TEXT DEFAULT '[]',
        uploaded_by TEXT DEFAULT 'operator',
        uploaded_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS search_history (
        query_id TEXT PRIMARY KEY,
        user_id TEXT DEFAULT 'anonymous',
        query_text TEXT NOT NULL,
        parsed_intent TEXT DEFAULT '{}',
        results_count INTEGER DEFAULT 0,
        top_event_ids TEXT DEFAULT '[]',
        executed_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        log_id TEXT UNIQUE NOT NULL,
        level TEXT DEFAULT 'INFO',
        module TEXT NOT NULL,
        action TEXT NOT NULL,
        actor TEXT DEFAULT 'system',
        details TEXT DEFAULT '{}',
        timestamp TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS investigation_cases (
        case_id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        investigator_name TEXT NOT NULL,
        query_used TEXT,
        event_ids TEXT,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()
    conn.close()


def _build_seed_events_and_alerts() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    base_time = datetime.now() - timedelta(hours=28)
    raw_events = [
        {
            "event_id": "EVT-20261104-001",
            "camera_id": "CAM-04",
            "timestamp": (base_time + timedelta(hours=1, minutes=12)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "INTRUSION",
            "severity": "CRITICAL",
            "title": "Perimeter Fence Trespass Detected",
            "description": "At 01:12 AM, an individual wearing dark tactical clothing scaled the East Fence boundary into Restricted Zone A. Motion tracking registered sustained movement toward the transformer substation.",
            "detected_objects": ["person", "backpack"],
            "zone_breached": "Restricted Zone A - Outer East Fence",
            "dwell_time_seconds": 8.4,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261104-001.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261104-001.jpg"),
            "confidence": 0.96,
            "status": "NEW",
            "investigation_notes": "",
        },
        {
            "event_id": "EVT-20261104-002",
            "camera_id": "CAM-02",
            "timestamp": (base_time + timedelta(hours=4, minutes=35)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "LOITERING",
            "severity": "HIGH",
            "title": "Suspicious Loitering Outside Secure Vault",
            "description": "A subject stood stationary outside Vault Access Door #2 for 78 seconds without presenting badge credentials. Subject repeatedly inspected electronic keypad interface before turning back.",
            "detected_objects": ["person"],
            "zone_breached": "Vault Entry Portal",
            "dwell_time_seconds": 78.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261104-002.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261104-002.jpg"),
            "confidence": 0.94,
            "status": "INVESTIGATING",
            "investigation_notes": "Assigned to night shift patrol for badge log cross-check.",
        },
        {
            "event_id": "EVT-20261104-003",
            "camera_id": "CAM-03",
            "timestamp": (base_time + timedelta(hours=8, minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "UNATTENDED_OBJECT",
            "severity": "HIGH",
            "title": "Unattended Dark Duffle Bag Near Reception Desk",
            "description": "A black duffle bag was deposited adjacent to Reception Counter #1 at 08:20 AM. The accompanying individual vacated the camera field of view. Object remained stationary with no owner within 5 meters for over 4 minutes.",
            "detected_objects": ["suitcase", "backpack"],
            "zone_breached": "Lobby Waiting Area",
            "dwell_time_seconds": 255.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261104-003.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261104-003.jpg"),
            "confidence": 0.92,
            "status": "NEW",
            "investigation_notes": "",
        },
        {
            "event_id": "EVT-20261104-004",
            "camera_id": "CAM-01",
            "timestamp": (base_time + timedelta(hours=13, minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "CROWD_SURGE",
            "severity": "MEDIUM",
            "title": "Sudden Crowd Density Increase at Main Gate",
            "description": "Crowd count spiked rapidly from 4 to 19 persons within 45 seconds at North Barrier. Optical flow shows turbulent directional movement and minor push dynamics near turnstiles.",
            "detected_objects": ["person", "person", "person", "bicycle"],
            "zone_breached": "Turnstile Pedestrian Lane",
            "dwell_time_seconds": 45.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261104-004.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261104-004.jpg"),
            "confidence": 0.88,
            "status": "RESOLVED",
            "investigation_notes": "Shift change congestion cleared after opening lane B.",
        },
        {
            "event_id": "EVT-20261104-005",
            "camera_id": "CAM-06",
            "timestamp": (base_time + timedelta(hours=17, minutes=40)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "SUSPICIOUS_MOTION",
            "severity": "MEDIUM",
            "title": "Unregistered Sedan Lingering in Blind Spot",
            "description": "A silver sedan parked in disabled bay #14 with engine idling for 22 minutes after business hours. Driver did not exit vehicle. Occupant peered toward executive elevator bank.",
            "detected_objects": ["car"],
            "zone_breached": "Parking Level 2 - Section D",
            "dwell_time_seconds": 1320.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261104-005.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261104-005.jpg"),
            "confidence": 0.91,
            "status": "INVESTIGATING",
            "investigation_notes": "",
        },
        {
            "event_id": "EVT-20261104-006",
            "camera_id": "CAM-05",
            "timestamp": (base_time + timedelta(hours=22, minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "INTRUSION",
            "severity": "HIGH",
            "title": "Unauthorized Personnel in Loading Bay Forklift Zone",
            "description": "An unidentified individual entered the active forklift loading zone without high-visibility vest or safety helmet while heavy pallet equipment was operating.",
            "detected_objects": ["person", "truck"],
            "zone_breached": "Bay 3 Hazardous Operational Area",
            "dwell_time_seconds": 24.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261104-006.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261104-006.jpg"),
            "confidence": 0.95,
            "status": "NEW",
            "investigation_notes": "",
        },
        {
            "event_id": "EVT-20261105-007",
            "camera_id": "CAM-01",
            "timestamp": (base_time + timedelta(hours=25, minutes=18)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "LOITERING",
            "severity": "LOW",
            "title": "Extended Dwell Time Near Exit Barrier",
            "description": "Subject in blue jacket stayed near the parking payment kiosk for 6 minutes, assisting multiple drivers before departing on foot.",
            "detected_objects": ["person"],
            "zone_breached": "Kiosk Island",
            "dwell_time_seconds": 360.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261105-007.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261105-007.jpg"),
            "confidence": 0.87,
            "status": "RESOLVED",
            "investigation_notes": "Verified as off-duty parking attendant.",
        },
        {
            "event_id": "EVT-20261105-008",
            "camera_id": "CAM-02",
            "timestamp": (datetime.now() - timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M:%S"),
            "category": "INTRUSION",
            "severity": "CRITICAL",
            "title": "After-Hours Restricted Corridor Breach",
            "description": "Motion triggered in Basement 1 Secure Corridor at non-operating hours. Optical analytics detect one person attempting handle verification on Server Room Door B-104.",
            "detected_objects": ["person"],
            "zone_breached": "Server Room Corridor B",
            "dwell_time_seconds": 19.0,
            "clip_path": os.path.join(CLIPS_DIR, "EVT-20261105-008.mp4"),
            "thumbnail_path": os.path.join(THUMBS_DIR, "EVT-20261105-008.jpg"),
            "confidence": 0.97,
            "status": "NEW",
            "investigation_notes": "",
        },
    ]

    for ev in raw_events:
        ev.setdefault("user_id", "USR-ADMIN-01")
        ev.setdefault("upload_id", "")

    alerts = []
    for idx, ev in enumerate(raw_events, 1):
        status = "NEW"
        if ev["status"] == "INVESTIGATING":
            status = "ACKNOWLEDGED"
        elif ev["status"] == "RESOLVED":
            status = "RESOLVED"
        alerts.append({
            "alert_id": f"ALT-{ev['event_id']}",
            "event_id": ev["event_id"],
            "user_id": "USR-ADMIN-01",
            "upload_id": "",
            "rule_id": idx if idx <= 5 else 1,
            "rule_name": f"Automated {ev['category']} Policy",
            "camera_id": ev["camera_id"],
            "severity": ev["severity"],
            "title": ev["title"],
            "description": ev["description"],
            "status": status,
            "acknowledged_by": "Commander R. Vance" if status in ("ACKNOWLEDGED", "RESOLVED") else "",
            "resolved_by": "Commander R. Vance" if status == "RESOLVED" else "",
            "notify_channel": "DASHBOARD,AUDIO",
            "timestamp": ev["timestamp"],
            "updated_at": ev["timestamp"],
        })

    return raw_events, alerts


def _seed_mongo_if_empty():
    if not _use_mongo():
        return
    mongo_manager.seed_defaults()
    db = mongo_manager.db
    events, alerts = _build_seed_events_and_alerts()

    if db.events.count_documents({}) == 0:
        db.events.insert_many([dict(e) for e in events])

    if db.incident_descriptions.count_documents({}) == 0:
        descs = [
            {
                "event_id": e["event_id"],
                "camera_id": e["camera_id"],
                "timestamp": e["timestamp"],
                "category": e["category"],
                "description": e["description"],
                "model_used": "IQ_AI Forensic Narrator",
                "created_at": e["timestamp"],
            }
            for e in events
        ]
        db.incident_descriptions.insert_many(descs)

    if db.alerts.count_documents({}) == 0:
        db.alerts.insert_many([dict(a) for a in alerts])

    if db.system_logs.count_documents({}) == 0:
        db.system_logs.insert_one({
            "log_id": f"LOG-{uuid.uuid4().hex[:8].upper()}",
            "level": "INFO",
            "module": "SYSTEM",
            "action": "MongoDB Atlas initialized & indexed",
            "actor": "system",
            "details": {"collections": mongo_manager.COLLECTIONS},
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })


def _seed_sqlite_if_empty():
    conn = get_connection()
    cursor = conn.cursor()

    # Seed default user
    if cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        pw_hash = bcrypt.hashpw(b"Security@2026", bcrypt.gensalt()).decode("utf-8")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            INSERT INTO users (user_id, username, email, full_name, role, badge_id, department, phone, password_hash, avatar_initials, preferences, created_at, last_login)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "USR-ADMIN-01", "commander", "commander@iq-ai.sec", "Commander R. Vance",
            "ADMIN", "BADGE-4092", "Metro Security & Forensics Command", "+1 (555) 019-4092",
            pw_hash, "RV", json.dumps({"notifications": True, "sound_alerts": True, "default_grid": "2x2"}),
            now_str, now_str
        ))

    # Seed cameras
    if cursor.execute("SELECT COUNT(*) FROM cameras").fetchone()[0] == 0:
        cameras = [
            ("CAM-01", "Main Gate & Barrier", "North Perimeter Entrance", "Perimeter Gate", "1920x1080", 30, "OFFLINE", "RTSP", "", 1),
            ("CAM-02", "Restricted Vault Corridor", "Building B - Basement 1", "Vault Entry Portal", "1920x1080", 25, "OFFLINE", "RTSP", "", 1),
            ("CAM-03", "Visitor Reception Lobby", "Administration HQ - Ground Floor", "Lobby Waiting Area", "3840x2160", 30, "OFFLINE", "RTSP", "", 1),
            ("CAM-04", "East Fence & Emergency Exit", "East Perimeter Outer Wall", "Restricted Zone A", "1920x1080", 30, "OFFLINE", "RTSP", "", 1),
            ("CAM-05", "Loading Dock & Warehouse", "Logistics Bay 3", "Bay 3 Hazardous Area", "1920x1080", 30, "OFFLINE", "RTSP", "", 1),
            ("CAM-06", "Parking Deck Level 2", "South Parking Structure", "Parking Section D", "1920x1080", 25, "OFFLINE", "RTSP", "", 1),
        ]
        cursor.executemany("""
            INSERT INTO cameras (camera_id, name, location, zone, resolution, fps, status, stream_type, stream_source, ai_enabled)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, cameras)

    # Seed alert rules
    if cursor.execute("SELECT COUNT(*) FROM alert_rules").fetchone()[0] == 0:
        rules = [
            ("Unauthorized Perimeter Intrusion", "CAM-04", "INTRUSION", 2.0, "CRITICAL", 1, "DASHBOARD,AUDIO,SMS"),
            ("Vault Corridor Loitering Alert", "CAM-02", "LOITERING", 15.0, "HIGH", 1, "DASHBOARD,AUDIO"),
            ("Unattended Luggage / Bag Detection", "CAM-03", "UNATTENDED_OBJECT", 30.0, "HIGH", 1, "DASHBOARD,AUDIO"),
            ("Crowd Surge / High Density Formation", "CAM-01", "CROWD_SURGE", 5.0, "MEDIUM", 1, "DASHBOARD"),
            ("Suspicious Vehicle Lingering After Hours", "CAM-06", "LOITERING", 60.0, "MEDIUM", 1, "DASHBOARD"),
        ]
        cursor.executemany("""
            INSERT INTO alert_rules (rule_name, camera_id, event_type, threshold_seconds, severity, is_enabled, notify_channel)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, rules)

    events, alerts = _build_seed_events_and_alerts()

    # Seed events
    if cursor.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
        for e in events:
            cursor.execute("""
                INSERT INTO events (
                    event_id, camera_id, timestamp, category, severity,
                    title, description, detected_objects, zone_breached,
                    dwell_time_seconds, clip_path, thumbnail_path, confidence, status, investigation_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                e["event_id"], e["camera_id"], e["timestamp"], e["category"], e["severity"],
                e["title"], e["description"], json.dumps(e["detected_objects"]), e["zone_breached"],
                e["dwell_time_seconds"], e["clip_path"], e["thumbnail_path"], e["confidence"],
                e["status"], e["investigation_notes"]
            ))

    # Seed incident_descriptions
    if cursor.execute("SELECT COUNT(*) FROM incident_descriptions").fetchone()[0] == 0:
        for e in events:
            cursor.execute("""
                INSERT OR IGNORE INTO incident_descriptions (event_id, camera_id, timestamp, category, description, model_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (e["event_id"], e["camera_id"], e["timestamp"], e["category"], e["description"], "IQ_AI Forensic Narrator", e["timestamp"]))

    # Seed alerts
    if cursor.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 0:
        for a in alerts:
            cursor.execute("""
                INSERT OR IGNORE INTO alerts (
                    alert_id, event_id, rule_id, rule_name, camera_id, severity, title, description,
                    status, acknowledged_by, resolved_by, notify_channel, timestamp, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                a["alert_id"], a["event_id"], a["rule_id"], a["rule_name"], a["camera_id"],
                a["severity"], a["title"], a["description"], a["status"],
                a["acknowledged_by"], a["resolved_by"], a["notify_channel"], a["timestamp"], a["updated_at"]
            ))

    # Seed system_logs
    if cursor.execute("SELECT COUNT(*) FROM system_logs").fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO system_logs (log_id, level, module, action, actor, details, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            f"LOG-{uuid.uuid4().hex[:8].upper()}", "INFO", "SYSTEM",
            "IQ_AI Surveillance Command Center initialized", "system",
            json.dumps({"engine": "sqlite_fallback"}), datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    conn.commit()
    conn.close()


def init_db():
    """Initializes MongoDB Atlas (if configured & reachable) and local SQLite schema."""
    _init_sqlite_schema()
    _seed_sqlite_if_empty()

    ok, _ = mongo_manager.connect()
    if ok:
        _seed_mongo_if_empty()


# -----------------------------------------------------------------------------
# Users & Authentication CRUD
# -----------------------------------------------------------------------------
def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    email_norm = email.strip().lower()
    if _use_mongo():
        doc = mongo_manager.db.users.find_one({"email": email_norm})
        return mongo_manager._clean(doc)
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email_norm,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["preferences"] = json.loads(d.get("preferences") or "{}")
    return d


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    if _use_mongo():
        doc = mongo_manager.db.users.find_one({"user_id": user_id})
        return mongo_manager._clean(doc)
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["preferences"] = json.loads(d.get("preferences") or "{}")
    return d


def create_user(user_data: Dict[str, Any]) -> Dict[str, Any]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    full_name = user_data["full_name"].strip()
    initials = "".join([p[0].upper() for p in full_name.split()[:2]]) or "OP"
    doc = {
        "user_id": f"USR-{uuid.uuid4().hex[:8].upper()}",
        "username": user_data["username"].strip().lower(),
        "email": user_data["email"].strip().lower(),
        "full_name": full_name,
        "role": user_data.get("role", "OPERATOR"),
        "badge_id": user_data.get("badge_id", f"BADGE-{uuid.uuid4().hex[:4].upper()}"),
        "department": user_data.get("department", "Security Operations Center"),
        "phone": user_data.get("phone", ""),
        "password_hash": user_data["password_hash"],
        "avatar_initials": initials,
        "preferences": {"notifications": True, "sound_alerts": True, "default_grid": "2x2"},
        "created_at": now_str,
        "last_login": now_str,
    }
    if _use_mongo():
        mongo_manager.db.users.insert_one(dict(doc))
        return doc
    conn = get_connection()
    conn.execute("""
        INSERT INTO users (user_id, username, email, full_name, role, badge_id, department, phone, password_hash, avatar_initials, preferences, created_at, last_login)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["user_id"], doc["username"], doc["email"], doc["full_name"], doc["role"],
        doc["badge_id"], doc["department"], doc["phone"], doc["password_hash"],
        doc["avatar_initials"], json.dumps(doc["preferences"]), doc["created_at"], doc["last_login"]
    ))
    conn.commit()
    conn.close()
    return doc


def update_user_profile(user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    allowed = {k: v for k, v in updates.items() if k in {"full_name", "department", "phone", "badge_id", "preferences", "last_login"}}
    if "full_name" in allowed and allowed["full_name"]:
        allowed["avatar_initials"] = "".join([p[0].upper() for p in allowed["full_name"].split()[:2]]) or "OP"
    if not allowed:
        return get_user_by_id(user_id)

    if _use_mongo():
        mongo_manager.db.users.update_one({"user_id": user_id}, {"$set": allowed})
        return get_user_by_id(user_id)

    conn = get_connection()
    sets = []
    vals = []
    for k, v in allowed.items():
        sets.append(f"{k} = ?")
        vals.append(json.dumps(v) if k == "preferences" else v)
    vals.append(user_id)
    conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE user_id = ?", vals)
    conn.commit()
    conn.close()
    return get_user_by_id(user_id)


def update_user_password(user_id: str, password_hash: str):
    if _use_mongo():
        mongo_manager.db.users.update_one({"user_id": user_id}, {"$set": {"password_hash": password_hash}})
        return
    conn = get_connection()
    conn.execute("UPDATE users SET password_hash = ? WHERE user_id = ?", (password_hash, user_id))
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# Cameras CRUD
# -----------------------------------------------------------------------------
def get_cameras() -> List[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean_many(mongo_manager.db.cameras.find({}).sort("camera_id", 1))
    conn = get_connection()
    rows = conn.execute("SELECT * FROM cameras ORDER BY camera_id ASC").fetchall()
    conn.close()
    cams = []
    for r in rows:
        d = dict(r)
        d["ai_enabled"] = bool(d.get("ai_enabled", 1))
        cams.append(d)
    return cams


def get_camera_by_id(camera_id: str) -> Optional[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean(mongo_manager.db.cameras.find_one({"camera_id": camera_id}))
    conn = get_connection()
    row = conn.execute("SELECT * FROM cameras WHERE camera_id = ?", (camera_id,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["ai_enabled"] = bool(d.get("ai_enabled", 1))
    return d


def upsert_camera(cam: Dict[str, Any]) -> Dict[str, Any]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    doc = {
        "camera_id": cam["camera_id"].strip().upper(),
        "name": cam["name"].strip(),
        "location": cam["location"].strip(),
        "zone": cam.get("zone", "General Perimeter"),
        "resolution": cam.get("resolution", "1920x1080"),
        "fps": int(cam.get("fps", 30)),
        "status": cam.get("status", "OFFLINE"),
        "stream_type": cam.get("stream_type", "RTSP"),
        "stream_source": cam.get("stream_source", ""),
        "ai_enabled": bool(cam.get("ai_enabled", True)),
        "created_at": cam.get("created_at", now_str),
    }
    if _use_mongo():
        mongo_manager.db.cameras.update_one({"camera_id": doc["camera_id"]}, {"$set": doc}, upsert=True)
        return get_camera_by_id(doc["camera_id"])
    conn = get_connection()
    conn.execute("""
        INSERT INTO cameras (camera_id, name, location, zone, resolution, fps, status, stream_type, stream_source, ai_enabled, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(camera_id) DO UPDATE SET
            name=excluded.name, location=excluded.location, zone=excluded.zone,
            resolution=excluded.resolution, fps=excluded.fps, status=excluded.status,
            stream_type=excluded.stream_type, stream_source=excluded.stream_source,
            ai_enabled=excluded.ai_enabled
    """, (
        doc["camera_id"], doc["name"], doc["location"], doc["zone"], doc["resolution"],
        doc["fps"], doc["status"], doc["stream_type"], doc["stream_source"],
        1 if doc["ai_enabled"] else 0, doc["created_at"]
    ))
    conn.commit()
    conn.close()
    return get_camera_by_id(doc["camera_id"])


def update_camera(camera_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    allowed_fields = {"name", "location", "zone", "resolution", "fps", "status", "stream_type", "stream_source", "ai_enabled"}
    clean_updates = {k: v for k, v in updates.items() if k in allowed_fields}
    if not clean_updates:
        return get_camera_by_id(camera_id)

    if _use_mongo():
        mongo_manager.db.cameras.update_one({"camera_id": camera_id}, {"$set": clean_updates})
        return get_camera_by_id(camera_id)

    conn = get_connection()
    sets = []
    vals = []
    for k, v in clean_updates.items():
        sets.append(f"{k} = ?")
        vals.append((1 if v else 0) if k == "ai_enabled" else v)
    vals.append(camera_id)
    conn.execute(f"UPDATE cameras SET {', '.join(sets)} WHERE camera_id = ?", vals)
    conn.commit()
    conn.close()
    return get_camera_by_id(camera_id)


def delete_camera(camera_id: str) -> bool:
    if _use_mongo():
        res = mongo_manager.db.cameras.delete_one({"camera_id": camera_id})
        return res.deleted_count > 0
    conn = get_connection()
    cur = conn.execute("DELETE FROM cameras WHERE camera_id = ?", (camera_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


# -----------------------------------------------------------------------------
# Events & Incident Descriptions CRUD
# -----------------------------------------------------------------------------
def _normalize_event(d: Dict[str, Any]) -> Dict[str, Any]:
    ev = dict(d)
    objs = ev.get("detected_objects")
    if isinstance(objs, str):
        try:
            ev["detected_objects"] = json.loads(objs)
        except Exception:
            ev["detected_objects"] = [objs] if objs else []
    elif objs is None:
        ev["detected_objects"] = []
    return ev


def insert_event(event_dict: Dict[str, Any]) -> str:
    event_id = event_dict.get("event_id") or f"EVT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    ts = event_dict.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    objs = event_dict.get("detected_objects", [])
    if isinstance(objs, str):
        try:
            objs = json.loads(objs)
        except Exception:
            objs = [objs]

    doc = {
        "event_id": event_id,
        "camera_id": event_dict.get("camera_id", "CAM-01"),
        "user_id": event_dict.get("user_id", "USR-ADMIN-01"),
        "upload_id": event_dict.get("upload_id", ""),
        "timestamp": ts,
        "category": event_dict.get("category", "NORMAL"),
        "severity": event_dict.get("severity", "LOW"),
        "title": event_dict.get("title", "Detected Incident"),
        "description": event_dict.get("description", ""),
        "detected_objects": objs,
        "zone_breached": event_dict.get("zone_breached", "General Field"),
        "dwell_time_seconds": float(event_dict.get("dwell_time_seconds", 0.0)),
        "clip_path": event_dict.get("clip_path", ""),
        "thumbnail_path": event_dict.get("thumbnail_path", ""),
        "confidence": float(event_dict.get("confidence", 0.90)),
        "status": event_dict.get("status", "NEW"),
        "investigation_notes": event_dict.get("investigation_notes", ""),
    }

    desc_doc = {
        "event_id": event_id,
        "camera_id": doc["camera_id"],
        "timestamp": ts,
        "category": doc["category"],
        "description": doc["description"],
        "model_used": event_dict.get("model_used", "EYE Q AI LLM Synthesizer"),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    if _use_mongo():
        mongo_manager.db.events.update_one({"event_id": event_id}, {"$set": doc}, upsert=True)
        mongo_manager.db.incident_descriptions.update_one({"event_id": event_id}, {"$set": desc_doc}, upsert=True)
        return event_id

    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO events (
            event_id, camera_id, user_id, upload_id, timestamp, category, severity,
            title, description, detected_objects, zone_breached,
            dwell_time_seconds, clip_path, thumbnail_path, confidence, status, investigation_notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["event_id"], doc["camera_id"], doc["user_id"], doc["upload_id"], doc["timestamp"],
        doc["category"], doc["severity"], doc["title"], doc["description"],
        json.dumps(doc["detected_objects"]), doc["zone_breached"], doc["dwell_time_seconds"],
        doc["clip_path"], doc["thumbnail_path"], doc["confidence"], doc["status"], doc["investigation_notes"]
    ))
    conn.execute("""
        INSERT OR REPLACE INTO incident_descriptions (event_id, camera_id, timestamp, category, description, model_used, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (desc_doc["event_id"], desc_doc["camera_id"], desc_doc["timestamp"], desc_doc["category"], desc_doc["description"], desc_doc["model_used"], desc_doc["created_at"]))
    conn.commit()
    conn.close()
    return event_id


def get_events(
    camera_id: Optional[str] = None,
    category: Optional[str] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    search_query: Optional[str] = None,
    limit: int = 50,
    user_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if _use_mongo():
        filt: Dict[str, Any] = {}
        if user_id:
            filt["user_id"] = user_id
        if camera_id and camera_id != "ALL":
            filt["camera_id"] = camera_id
        if category and category != "ALL":
            filt["category"] = category
        if severity and severity != "ALL":
            filt["severity"] = severity
        if status and status != "ALL":
            filt["status"] = status
        if start_time or end_time:
            ts_filt: Dict[str, Any] = {}
            if start_time:
                ts_filt["$gte"] = start_time
            if end_time:
                ts_filt["$lte"] = end_time
            filt["timestamp"] = ts_filt
        if search_query:
            regex = {"$regex": search_query, "$options": "i"}
            filt["$or"] = [
                {"title": regex},
                {"description": regex},
                {"zone_breached": regex},
                {"detected_objects": regex},
            ]
        docs = mongo_manager._clean_many(
            mongo_manager.db.events.find(filt).sort("timestamp", DESCENDING).limit(int(limit))
        )
        return [_normalize_event(d) for d in docs]

    conn = get_connection()
    query = "SELECT * FROM events WHERE 1=1"
    params: List[Any] = []

    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)

    if camera_id and camera_id != "ALL":
        query += " AND camera_id = ?"
        params.append(camera_id)
    if category and category != "ALL":
        query += " AND category = ?"
        params.append(category)
    if severity and severity != "ALL":
        query += " AND severity = ?"
        params.append(severity)
    if status and status != "ALL":
        query += " AND status = ?"
        params.append(status)
    if start_time:
        query += " AND timestamp >= ?"
        params.append(start_time)
    if end_time:
        query += " AND timestamp <= ?"
        params.append(end_time)
    if search_query:
        query += " AND (title LIKE ? OR description LIKE ? OR zone_breached LIKE ? OR detected_objects LIKE ?)"
        wildcard = f"%{search_query}%"
        params.extend([wildcard, wildcard, wildcard, wildcard])

    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [_normalize_event(dict(row)) for row in rows]


def get_event_by_id(event_id: str) -> Optional[Dict[str, Any]]:
    if _use_mongo():
        doc = mongo_manager.db.events.find_one({"event_id": event_id})
        return _normalize_event(mongo_manager._clean(doc)) if doc else None
    conn = get_connection()
    row = conn.execute("SELECT * FROM events WHERE event_id = ? OR id = ?", (event_id, event_id)).fetchone()
    conn.close()
    return _normalize_event(dict(row)) if row else None


def update_event_status(event_id: str, new_status: str, notes: str = ""):
    if _use_mongo():
        upd: Dict[str, Any] = {"status": new_status}
        if notes:
            upd["investigation_notes"] = notes
        mongo_manager.db.events.update_one({"event_id": event_id}, {"$set": upd})
        return
    conn = get_connection()
    if notes:
        conn.execute("UPDATE events SET status = ?, investigation_notes = ? WHERE event_id = ? OR id = ?", (new_status, notes, event_id, event_id))
    else:
        conn.execute("UPDATE events SET status = ? WHERE event_id = ? OR id = ?", (new_status, event_id, event_id))
    conn.commit()
    conn.close()


# -----------------------------------------------------------------------------
# Alerts CRUD
# -----------------------------------------------------------------------------
def insert_alert(alert_dict: Dict[str, Any]) -> str:
    alert_id = alert_dict.get("alert_id") or f"ALT-{uuid.uuid4().hex[:8].upper()}"
    ts = alert_dict.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    doc = {
        "alert_id": alert_id,
        "event_id": alert_dict.get("event_id", ""),
        "user_id": alert_dict.get("user_id", "USR-ADMIN-01"),
        "upload_id": alert_dict.get("upload_id", ""),
        "rule_id": alert_dict.get("rule_id"),
        "rule_name": alert_dict.get("rule_name", "Automated Security Policy"),
        "camera_id": alert_dict.get("camera_id", "CAM-01"),
        "severity": alert_dict.get("severity", "HIGH"),
        "title": alert_dict.get("title", "Security Alert"),
        "description": alert_dict.get("description", ""),
        "status": alert_dict.get("status", "NEW"),
        "acknowledged_by": alert_dict.get("acknowledged_by", ""),
        "resolved_by": alert_dict.get("resolved_by", ""),
        "notify_channel": alert_dict.get("notify_channel", "DASHBOARD"),
        "timestamp": ts,
        "updated_at": ts,
    }
    if _use_mongo():
        mongo_manager.db.alerts.update_one({"alert_id": alert_id}, {"$set": doc}, upsert=True)
        return alert_id

    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO alerts (
            alert_id, event_id, user_id, upload_id, rule_id, rule_name, camera_id, severity, title, description,
            status, acknowledged_by, resolved_by, notify_channel, timestamp, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["alert_id"], doc["event_id"], doc["user_id"], doc["upload_id"], doc["rule_id"], doc["rule_name"], doc["camera_id"],
        doc["severity"], doc["title"], doc["description"], doc["status"],
        doc["acknowledged_by"], doc["resolved_by"], doc["notify_channel"], doc["timestamp"], doc["updated_at"]
    ))
    conn.commit()
    conn.close()
    return alert_id


def get_alerts(
    severity: Optional[str] = None,
    status: Optional[str] = None,
    camera_id: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    user_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if _use_mongo():
        filt: Dict[str, Any] = {}
        if user_id:
            filt["user_id"] = user_id
        if severity and severity != "ALL":
            filt["severity"] = severity
        if status and status != "ALL":
            filt["status"] = status
        if camera_id and camera_id != "ALL":
            filt["camera_id"] = camera_id
        if search:
            regex = {"$regex": search, "$options": "i"}
            filt["$or"] = [{"title": regex}, {"description": regex}, {"camera_id": regex}]
        return mongo_manager._clean_many(
            mongo_manager.db.alerts.find(filt).sort("timestamp", DESCENDING).limit(int(limit))
        )

    conn = get_connection()
    query = "SELECT * FROM alerts WHERE 1=1"
    params: List[Any] = []
    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)
    if severity and severity != "ALL":
        query += " AND severity = ?"
        params.append(severity)
    if status and status != "ALL":
        query += " AND status = ?"
        params.append(status)
    if camera_id and camera_id != "ALL":
        query += " AND camera_id = ?"
        params.append(camera_id)
    if search:
        query += " AND (title LIKE ? OR description LIKE ? OR camera_id LIKE ?)"
        w = f"%{search}%"
        params.extend([w, w, w])
    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_alert_status(alert_id: str, new_status: str, actor: str = "Operator") -> Optional[Dict[str, Any]]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    updates: Dict[str, Any] = {"status": new_status, "updated_at": now_str}
    if new_status == "ACKNOWLEDGED":
        updates["acknowledged_by"] = actor
    elif new_status == "RESOLVED":
        updates["resolved_by"] = actor

    if _use_mongo():
        mongo_manager.db.alerts.update_one({"alert_id": alert_id}, {"$set": updates})
        doc = mongo_manager.db.alerts.find_one({"alert_id": alert_id})
        if doc and doc.get("event_id") and new_status == "RESOLVED":
            update_event_status(doc["event_id"], "RESOLVED")
        return mongo_manager._clean(doc)

    conn = get_connection()
    sets = [f"{k} = ?" for k in updates]
    vals = list(updates.values()) + [alert_id]
    conn.execute(f"UPDATE alerts SET {', '.join(sets)} WHERE alert_id = ?", vals)
    row = conn.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
    conn.commit()
    conn.close()
    if row and dict(row).get("event_id") and new_status == "RESOLVED":
        update_event_status(dict(row)["event_id"], "RESOLVED")
    return dict(row) if row else None


# -----------------------------------------------------------------------------
# Alert Rules CRUD
# -----------------------------------------------------------------------------
def get_alert_rules() -> List[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean_many(mongo_manager.db.alert_rules.find({}).sort("id", 1))
    conn = get_connection()
    rows = conn.execute("SELECT * FROM alert_rules ORDER BY id ASC").fetchall()
    conn.close()
    return [{**dict(r), "is_enabled": bool(r["is_enabled"])} for r in rows]


def update_alert_rule(rule_id: int, is_enabled: bool, threshold: Optional[float] = None):
    if _use_mongo():
        upd: Dict[str, Any] = {"is_enabled": bool(is_enabled)}
        if threshold is not None:
            upd["threshold_seconds"] = float(threshold)
        mongo_manager.db.alert_rules.update_one({"id": int(rule_id)}, {"$set": upd})
        return
    conn = get_connection()
    if threshold is not None:
        conn.execute("UPDATE alert_rules SET is_enabled = ?, threshold_seconds = ? WHERE id = ?", (1 if is_enabled else 0, threshold, rule_id))
    else:
        conn.execute("UPDATE alert_rules SET is_enabled = ? WHERE id = ?", (1 if is_enabled else 0, rule_id))
    conn.commit()
    conn.close()


def add_alert_rule(rule_name: str, camera_id: str, event_type: str, threshold_seconds: float, severity: str, notify_channel: str = "DASHBOARD,AUDIO") -> Dict[str, Any]:
    if _use_mongo():
        last = mongo_manager.db.alert_rules.find_one(sort=[("id", DESCENDING)])
        next_id = (last["id"] + 1) if last else 1
        doc = {
            "id": next_id,
            "rule_name": rule_name,
            "camera_id": camera_id,
            "event_type": event_type,
            "threshold_seconds": float(threshold_seconds),
            "severity": severity,
            "is_enabled": True,
            "notify_channel": notify_channel,
        }
        mongo_manager.db.alert_rules.insert_one(dict(doc))
        return doc
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO alert_rules (rule_name, camera_id, event_type, threshold_seconds, severity, is_enabled, notify_channel)
        VALUES (?, ?, ?, ?, ?, 1, ?)
    """, (rule_name, camera_id, event_type, threshold_seconds, severity, notify_channel))
    new_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": new_id,
        "rule_name": rule_name,
        "camera_id": camera_id,
        "event_type": event_type,
        "threshold_seconds": float(threshold_seconds),
        "severity": severity,
        "is_enabled": True,
        "notify_channel": notify_channel,
    }


def delete_alert_rule(rule_id: int) -> bool:
    if _use_mongo():
        res = mongo_manager.db.alert_rules.delete_one({"id": int(rule_id)})
        return res.deleted_count > 0
    conn = get_connection()
    cur = conn.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


# -----------------------------------------------------------------------------
# Video Metadata CRUD
# -----------------------------------------------------------------------------
def save_video_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
    doc = {
        "video_id": meta.get("video_id") or f"VID-{uuid.uuid4().hex[:8].upper()}",
        "filename": meta["filename"],
        "camera_id": meta.get("camera_id", "CAM-01"),
        "duration_seconds": float(meta.get("duration_seconds", 0.0)),
        "duration_formatted": meta.get("duration_formatted", "00:00"),
        "fps": float(meta.get("fps", 25.0)),
        "file_size_bytes": int(meta.get("file_size_bytes", 0)),
        "file_path": meta["file_path"],
        "object_counts": meta.get("object_counts", {}),
        "incidents_count": int(meta.get("incidents_count", 0)),
        "timeline": meta.get("timeline", []),
        "uploaded_by": meta.get("uploaded_by", "operator"),
        "uploaded_at": meta.get("uploaded_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    }
    if _use_mongo():
        mongo_manager.db.video_metadata.update_one({"video_id": doc["video_id"]}, {"$set": doc}, upsert=True)
        return doc
    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO video_metadata (
            video_id, filename, camera_id, duration_seconds, duration_formatted, fps,
            file_size_bytes, file_path, object_counts, incidents_count, timeline, uploaded_by, uploaded_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["video_id"], doc["filename"], doc["camera_id"], doc["duration_seconds"],
        doc["duration_formatted"], doc["fps"], doc["file_size_bytes"], doc["file_path"],
        json.dumps(doc["object_counts"]), doc["incidents_count"], json.dumps(doc["timeline"]),
        doc["uploaded_by"], doc["uploaded_at"]
    ))
    conn.commit()
    conn.close()
    return doc


def get_video_metadata_list(limit: int = 50) -> List[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean_many(
            mongo_manager.db.video_metadata.find({}).sort("uploaded_at", DESCENDING).limit(int(limit))
        )
    conn = get_connection()
    rows = conn.execute("SELECT * FROM video_metadata ORDER BY uploaded_at DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    res = []
    for r in rows:
        d = dict(r)
        d["object_counts"] = json.loads(d.get("object_counts") or "{}")
        d["timeline"] = json.loads(d.get("timeline") or "[]")
        res.append(d)
    return res


def get_video_metadata(video_id: str) -> Optional[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean(mongo_manager.db.video_metadata.find_one({"video_id": video_id}))
    conn = get_connection()
    row = conn.execute("SELECT * FROM video_metadata WHERE video_id = ?", (video_id,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["object_counts"] = json.loads(d.get("object_counts") or "{}")
    d["timeline"] = json.loads(d.get("timeline") or "[]")
    return d


# -----------------------------------------------------------------------------
# Search History CRUD
# -----------------------------------------------------------------------------
def log_search_history(query_text: str, parsed_intent: Dict[str, Any], results_count: int, top_event_ids: List[str], user_id: str = "operator") -> Dict[str, Any]:
    doc = {
        "query_id": f"QRY-{uuid.uuid4().hex[:8].upper()}",
        "user_id": user_id,
        "query_text": query_text,
        "parsed_intent": parsed_intent,
        "results_count": int(results_count),
        "top_event_ids": top_event_ids,
        "executed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if _use_mongo():
        mongo_manager.db.search_history.insert_one(dict(doc))
        return doc
    conn = get_connection()
    conn.execute("""
        INSERT INTO search_history (query_id, user_id, query_text, parsed_intent, results_count, top_event_ids, executed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["query_id"], doc["user_id"], doc["query_text"], json.dumps(doc["parsed_intent"]),
        doc["results_count"], json.dumps(doc["top_event_ids"]), doc["executed_at"]
    ))
    conn.commit()
    conn.close()
    return doc


def get_search_history(limit: int = 25, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if _use_mongo():
        filt = {"user_id": user_id} if user_id else {}
        return mongo_manager._clean_many(
            mongo_manager.db.search_history.find(filt).sort("executed_at", DESCENDING).limit(int(limit))
        )
    conn = get_connection()
    if user_id:
        rows = conn.execute("SELECT * FROM search_history WHERE user_id = ? ORDER BY executed_at DESC LIMIT ?", (user_id, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM search_history ORDER BY executed_at DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        d["parsed_intent"] = json.loads(d.get("parsed_intent") or "{}")
        d["top_event_ids"] = json.loads(d.get("top_event_ids") or "[]")
        out.append(d)
    return out


def delete_search_history_item(query_id: str) -> bool:
    if _use_mongo():
        res = mongo_manager.db.search_history.delete_one({"query_id": query_id})
        return res.deleted_count > 0
    conn = get_connection()
    cur = conn.execute("DELETE FROM search_history WHERE query_id = ?", (query_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


# -----------------------------------------------------------------------------
# System Activity Logs CRUD
# -----------------------------------------------------------------------------
def log_system_activity(level: str, module: str, action: str, actor: str = "system", details: Optional[Dict[str, Any]] = None):
    doc = {
        "log_id": f"LOG-{uuid.uuid4().hex[:8].upper()}",
        "level": level.upper(),
        "module": module.upper(),
        "action": action,
        "actor": actor,
        "details": details or {},
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        if _use_mongo():
            mongo_manager.db.system_logs.insert_one(dict(doc))
            return
        conn = get_connection()
        conn.execute("""
            INSERT INTO system_logs (log_id, level, module, action, actor, details, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (doc["log_id"], doc["level"], doc["module"], doc["action"], doc["actor"], json.dumps(doc["details"]), doc["timestamp"]))
        conn.commit()
        conn.close()
    except Exception:
        pass


def get_system_logs(limit: int = 50, level: Optional[str] = None) -> List[Dict[str, Any]]:
    if _use_mongo():
        filt = {"level": level} if (level and level != "ALL") else {}
        return mongo_manager._clean_many(
            mongo_manager.db.system_logs.find(filt).sort("timestamp", DESCENDING).limit(int(limit))
        )
    conn = get_connection()
    if level and level != "ALL":
        rows = conn.execute("SELECT * FROM system_logs WHERE level = ? ORDER BY timestamp DESC LIMIT ?", (level, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM system_logs ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["details"] = json.loads(d.get("details") or "{}")
        except Exception:
            d["details"] = {}
        out.append(d)
    return out


# -----------------------------------------------------------------------------
# Investigation Cases CRUD
# -----------------------------------------------------------------------------
def save_case(case_id: str, title: str, investigator_name: str, query_used: str, event_ids: List[str], notes: str):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    doc = {
        "case_id": case_id,
        "title": title,
        "investigator_name": investigator_name,
        "query_used": query_used,
        "event_ids": event_ids,
        "notes": notes,
        "created_at": now_str,
    }
    if _use_mongo():
        mongo_manager.db.investigation_cases.update_one({"case_id": case_id}, {"$set": doc}, upsert=True)
        return
    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO investigation_cases (case_id, title, investigator_name, query_used, event_ids, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (case_id, title, investigator_name, query_used, json.dumps(event_ids), notes, now_str))
    conn.commit()
    conn.close()


def get_cases() -> List[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean_many(mongo_manager.db.investigation_cases.find({}).sort("created_at", DESCENDING))
    conn = get_connection()
    rows = conn.execute("SELECT * FROM investigation_cases ORDER BY created_at DESC").fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["event_ids"] = json.loads(d.get("event_ids") or "[]")
        except Exception:
            d["event_ids"] = []
        out.append(d)
    return out


# -----------------------------------------------------------------------------
# Uploaded Files & Detection Results CRUD (Per-User Scoped)
# -----------------------------------------------------------------------------
def create_upload_record(rec: Dict[str, Any]) -> Dict[str, Any]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    doc = {
        "upload_id": rec.get("upload_id") or f"UPL-{uuid.uuid4().hex[:8].upper()}",
        "user_id": rec["user_id"],
        "filename": rec["filename"],
        "file_type": rec["file_type"],
        "mime_type": rec.get("mime_type", ""),
        "file_size_bytes": int(rec.get("file_size_bytes", 0)),
        "storage_provider": rec.get("storage_provider", "local"),
        "storage_path": rec["storage_path"],
        "annotated_path": rec.get("annotated_path", ""),
        "processed_video_path": rec.get("processed_video_path", ""),
        "camera_id": rec.get("camera_id", "CAM-UPLOAD"),
        "status": rec.get("status", "PROCESSING"),
        "progress": int(rec.get("progress", 0)),
        "error_message": rec.get("error_message", ""),
        "summary": rec.get("summary", ""),
        "uploaded_at": rec.get("uploaded_at", now_str),
        "completed_at": rec.get("completed_at", ""),
    }
    if _use_mongo():
        mongo_manager.db.uploaded_files.update_one({"upload_id": doc["upload_id"]}, {"$set": doc}, upsert=True)
        return doc
    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO uploaded_files (
            upload_id, user_id, filename, file_type, mime_type, file_size_bytes,
            storage_provider, storage_path, annotated_path, processed_video_path,
            camera_id, status, progress, error_message, summary, uploaded_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["upload_id"], doc["user_id"], doc["filename"], doc["file_type"], doc["mime_type"],
        doc["file_size_bytes"], doc["storage_provider"], doc["storage_path"], doc["annotated_path"],
        doc["processed_video_path"], doc["camera_id"], doc["status"], doc["progress"],
        doc["error_message"], doc["summary"], doc["uploaded_at"], doc["completed_at"]
    ))
    conn.commit()
    conn.close()
    return doc


def update_upload_record(upload_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not updates:
        return get_upload_record(upload_id)
    if _use_mongo():
        mongo_manager.db.uploaded_files.update_one({"upload_id": upload_id}, {"$set": updates})
        return get_upload_record(upload_id)
    conn = get_connection()
    sets = [f"{k} = ?" for k in updates.keys()]
    vals = list(updates.values()) + [upload_id]
    conn.execute(f"UPDATE uploaded_files SET {', '.join(sets)} WHERE upload_id = ?", vals)
    conn.commit()
    conn.close()
    return get_upload_record(upload_id)


def get_upload_record(upload_id: str) -> Optional[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean(mongo_manager.db.uploaded_files.find_one({"upload_id": upload_id}))
    conn = get_connection()
    row = conn.execute("SELECT * FROM uploaded_files WHERE upload_id = ?", (upload_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def list_user_uploads(
    user_id: str,
    file_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    if _use_mongo():
        filt: Dict[str, Any] = {"user_id": user_id}
        if file_type and file_type != "ALL":
            filt["file_type"] = file_type.lower()
        if status and status != "ALL":
            filt["status"] = status.upper()
        if search:
            regex = {"$regex": search, "$options": "i"}
            filt["$or"] = [{"filename": regex}, {"summary": regex}, {"camera_id": regex}]
        return mongo_manager._clean_many(
            mongo_manager.db.uploaded_files.find(filt).sort("uploaded_at", DESCENDING).limit(int(limit))
        )

    conn = get_connection()
    query = "SELECT * FROM uploaded_files WHERE user_id = ?"
    params: List[Any] = [user_id]
    if file_type and file_type != "ALL":
        query += " AND file_type = ?"
        params.append(file_type.lower())
    if status and status != "ALL":
        query += " AND status = ?"
        params.append(status.upper())
    if search:
        query += " AND (filename LIKE ? OR summary LIKE ? OR camera_id LIKE ?)"
        w = f"%{search}%"
        params.extend([w, w, w])
    query += " ORDER BY uploaded_at DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_detection_result(res: Dict[str, Any]) -> Dict[str, Any]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    doc = {
        "result_id": res.get("result_id") or f"DET-{uuid.uuid4().hex[:8].upper()}",
        "upload_id": res["upload_id"],
        "user_id": res["user_id"],
        "file_type": res["file_type"],
        "detections": res.get("detections", []),
        "object_counts": res.get("object_counts", {}),
        "incidents": res.get("incidents", []),
        "timeline": res.get("timeline", []),
        "keyframes": res.get("keyframes", []),
        "ai_description": res.get("ai_description", ""),
        "duration_seconds": float(res.get("duration_seconds", 0.0)),
        "duration_formatted": res.get("duration_formatted", "00:00"),
        "event_ids": res.get("event_ids", []),
        "alert_ids": res.get("alert_ids", []),
        "created_at": res.get("created_at", now_str),
    }
    if _use_mongo():
        mongo_manager.db.detection_results.update_one({"upload_id": doc["upload_id"]}, {"$set": doc}, upsert=True)
        return doc
    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO detection_results (
            result_id, upload_id, user_id, file_type, detections, object_counts, incidents,
            timeline, keyframes, ai_description, duration_seconds, duration_formatted,
            event_ids, alert_ids, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc["result_id"], doc["upload_id"], doc["user_id"], doc["file_type"],
        json.dumps(doc["detections"]), json.dumps(doc["object_counts"]), json.dumps(doc["incidents"]),
        json.dumps(doc["timeline"]), json.dumps(doc["keyframes"]), doc["ai_description"],
        doc["duration_seconds"], doc["duration_formatted"], json.dumps(doc["event_ids"]),
        json.dumps(doc["alert_ids"]), doc["created_at"]
    ))
    conn.commit()
    conn.close()
    return doc


def get_detection_result_by_upload(upload_id: str) -> Optional[Dict[str, Any]]:
    if _use_mongo():
        return mongo_manager._clean(mongo_manager.db.detection_results.find_one({"upload_id": upload_id}))
    conn = get_connection()
    row = conn.execute("SELECT * FROM detection_results WHERE upload_id = ?", (upload_id,)).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    for k, default in [("detections", "[]"), ("object_counts", "{}"), ("incidents", "[]"), ("timeline", "[]"), ("keyframes", "[]"), ("event_ids", "[]"), ("alert_ids", "[]")]:
        try:
            d[k] = json.loads(d.get(k) or default)
        except Exception:
            d[k] = json.loads(default)
    return d


def delete_upload_record(upload_id: str, user_id: str) -> Tuple[bool, Optional[str]]:
    rec = get_upload_record(upload_id)
    if not rec:
        return False, "NOT_FOUND"
    if rec.get("user_id") != user_id:
        return False, "FORBIDDEN"

    # Remove disk artifacts safely
    for p_key in ("storage_path", "annotated_path", "processed_video_path"):
        p = rec.get(p_key)
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass

    if _use_mongo():
        mongo_manager.db.uploaded_files.delete_one({"upload_id": upload_id, "user_id": user_id})
        mongo_manager.db.detection_results.delete_one({"upload_id": upload_id, "user_id": user_id})
        mongo_manager.db.events.delete_many({"upload_id": upload_id, "user_id": user_id})
        mongo_manager.db.alerts.delete_many({"upload_id": upload_id, "user_id": user_id})
        return True, None

    conn = get_connection()
    conn.execute("DELETE FROM uploaded_files WHERE upload_id = ? AND user_id = ?", (upload_id, user_id))
    conn.execute("DELETE FROM detection_results WHERE upload_id = ? AND user_id = ?", (upload_id, user_id))
    conn.execute("DELETE FROM events WHERE upload_id = ? AND user_id = ?", (upload_id, user_id))
    conn.execute("DELETE FROM alerts WHERE upload_id = ? AND user_id = ?", (upload_id, user_id))
    conn.commit()
    conn.close()
    return True, None


# -----------------------------------------------------------------------------
# Real Dashboard & Analytics Aggregations
# -----------------------------------------------------------------------------
def get_dashboard_metrics(user_id: Optional[str] = None) -> Dict[str, Any]:
    cameras = get_cameras()
    events = get_events(limit=500, user_id=user_id)
    alerts = get_alerts(limit=500, user_id=user_id)

    total_cameras = len(cameras)
    active_cameras = sum(1 for c in cameras if c.get("status") == "ACTIVE")

    people_detected = 0
    vehicles_detected = 0
    suspicious_activities = 0

    category_counts: Dict[str, int] = {}
    severity_counts: Dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    cam_event_counts: Dict[str, int] = {c["camera_id"]: 0 for c in cameras}
    hourly_buckets: Dict[str, Dict[str, int]] = {}

    for ev in events:
        objs = ev.get("detected_objects", [])
        for o in objs:
            ol = str(o).lower()
            if ol == "person":
                people_detected += 1
            elif ol in ("car", "truck", "motorcycle", "bus"):
                vehicles_detected += 1

        cat = ev.get("category", "NORMAL")
        if cat != "NORMAL":
            suspicious_activities += 1
        category_counts[cat] = category_counts.get(cat, 0) + 1

        sev = ev.get("severity", "LOW")
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

        cid = ev.get("camera_id", "UNKNOWN")
        cam_event_counts[cid] = cam_event_counts.get(cid, 0) + 1

        ts = str(ev.get("timestamp", ""))
        hour_label = ts[11:13] + ":00" if len(ts) >= 13 else "00:00"
        if hour_label not in hourly_buckets:
            hourly_buckets[hour_label] = {"hour": hour_label, "incidents": 0, "people": 0, "vehicles": 0}
        hourly_buckets[hour_label]["incidents"] += 1
        hourly_buckets[hour_label]["people"] += sum(1 for o in objs if str(o).lower() == "person")
        hourly_buckets[hour_label]["vehicles"] += sum(1 for o in objs if str(o).lower() in ("car", "truck", "motorcycle"))

    open_alerts = sum(1 for a in alerts if a.get("status") in ("NEW", "ACKNOWLEDGED"))

    camera_activity = []
    for c in cameras:
        cid = c["camera_id"]
        camera_activity.append({
            "camera_id": cid,
            "name": c["name"],
            "location": c["location"],
            "status": c["status"],
            "stream_type": c.get("stream_type", "RTSP"),
            "events_count": cam_event_counts.get(cid, 0),
        })

    detection_trends = sorted(hourly_buckets.values(), key=lambda x: x["hour"])

    return {
        "kpis": {
            "total_cameras": total_cameras,
            "active_cameras": active_cameras,
            "people_detected": people_detected,
            "vehicles_detected": vehicles_detected,
            "suspicious_activities": suspicious_activities,
            "total_security_alerts": len(alerts),
            "open_security_alerts": open_alerts,
            "total_incidents": len(events),
        },
        "recent_events": events[:8],
        "recent_alerts": alerts[:6],
        "incident_analytics": {
            "by_category": [{"category": k, "count": v} for k, v in category_counts.items()],
            "by_severity": [{"severity": k, "count": v} for k, v in severity_counts.items()],
        },
        "detection_trends": detection_trends,
        "camera_activity": camera_activity,
    }
