"""SQLite-backed persistent state store and ADK session service factory (Stage 3).

Local development uses SQLite (via ``CONCIERGE_DB_PATH``, defaulting to
``concierge_state.db``). In production, ``build_adk_session_service`` and
``ConciergeStateStore`` can be swapped cleanly for Vertex AI Session Service
and Vertex AI Memory Bank.
"""

from contextlib import closing
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Optional, Union

from google.adk.sessions import BaseSessionService, InMemorySessionService

from ..observability.redaction import redact_pii, redact_text
from ..schemas import (
    PendingReservation,
    ReservationStatus,
    TravellerDietaryProfile,
)

DEFAULT_DB_PATH: str = "concierge_state.db"


def get_default_db_path() -> str:
    """Read ``CONCIERGE_DB_PATH`` dynamically so tests can isolate temporary databases."""
    return os.environ.get("CONCIERGE_DB_PATH", DEFAULT_DB_PATH)


def _utc_now_iso() -> str:
    """Return a clean UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ConciergeStateStore:
    """Lightweight SQLite store for profiles, session memories, and HITL approvals."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None) -> None:
        raw_path = db_path if db_path is not None else get_default_db_path()
        self.db_path: Path = Path(raw_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        if str(self.db_path) != ":memory:":
            conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn:
            with conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS traveller_profiles (
                        user_id TEXT PRIMARY KEY,
                        adult_diet TEXT NOT NULL,
                        child_diet TEXT NOT NULL,
                        allergies_json TEXT NOT NULL,
                        pace TEXT NOT NULL,
                        favourite_cuisines_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS session_memories (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id TEXT NOT NULL,
                        session_id TEXT NOT NULL,
                        summary TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS reservation_approvals (
                        approval_id TEXT PRIMARY KEY,
                        status TEXT NOT NULL,
                        destination TEXT NOT NULL,
                        restaurant_name TEXT NOT NULL,
                        party_size INTEGER NOT NULL,
                        requested_date TEXT NOT NULL,
                        requested_time TEXT NOT NULL,
                        adult_diet TEXT NOT NULL,
                        child_diet TEXT NOT NULL,
                        special_notes TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    """
                )

    # --- Traveller Dietary Profiles ---

    def save_traveller_profile(
        self,
        profile: TravellerDietaryProfile,
    ) -> TravellerDietaryProfile:
        """Insert or update a pseudonymous family dietary profile (redacted before write)."""
        cleaned_profile = profile.model_copy(
            update={
                "allergies": redact_pii(profile.allergies),
                "favourite_cuisines": redact_pii(profile.favourite_cuisines),
            }
        )
        now = _utc_now_iso()
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO traveller_profiles (
                        user_id,
                        adult_diet,
                        child_diet,
                        allergies_json,
                        pace,
                        favourite_cuisines_json,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        adult_diet = excluded.adult_diet,
                        child_diet = excluded.child_diet,
                        allergies_json = excluded.allergies_json,
                        pace = excluded.pace,
                        favourite_cuisines_json = excluded.favourite_cuisines_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        cleaned_profile.user_id,
                        cleaned_profile.adult_diet,
                        cleaned_profile.child_diet,
                        json.dumps(cleaned_profile.allergies),
                        cleaned_profile.pace,
                        json.dumps(cleaned_profile.favourite_cuisines),
                        now,
                    ),
                )
        return cleaned_profile

    def get_traveller_profile(
        self,
        user_id: str,
    ) -> Optional[TravellerDietaryProfile]:
        """Return a saved traveller dietary profile, or ``None`` if not found."""
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT user_id, adult_diet, child_diet, allergies_json,
                       pace, favourite_cuisines_json
                FROM traveller_profiles
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()

        if row is None:
            return None

        return TravellerDietaryProfile(
            user_id=row["user_id"],
            adult_diet=row["adult_diet"],
            child_diet=row["child_diet"],
            allergies=json.loads(row["allergies_json"]),
            pace=row["pace"],
            favourite_cuisines=json.loads(row["favourite_cuisines_json"]),
        )

    # --- Persistent HITL Reservation Approvals ---

    def save_reservation_approval(
        self,
        reservation: PendingReservation,
    ) -> PendingReservation:
        """Persist a staged, confirmed, or cancelled mock reservation (redacting notes)."""
        cleaned_reservation = reservation.model_copy(
            update={"special_notes": redact_text(reservation.special_notes)}
        )
        now = _utc_now_iso()
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO reservation_approvals (
                        approval_id,
                        status,
                        destination,
                        restaurant_name,
                        party_size,
                        requested_date,
                        requested_time,
                        adult_diet,
                        child_diet,
                        special_notes,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(approval_id) DO UPDATE SET
                        status = excluded.status,
                        destination = excluded.destination,
                        restaurant_name = excluded.restaurant_name,
                        party_size = excluded.party_size,
                        requested_date = excluded.requested_date,
                        requested_time = excluded.requested_time,
                        adult_diet = excluded.adult_diet,
                        child_diet = excluded.child_diet,
                        special_notes = excluded.special_notes,
                        updated_at = excluded.updated_at
                    """,
                    (
                        cleaned_reservation.approval_id,
                        cleaned_reservation.status,
                        cleaned_reservation.destination,
                        cleaned_reservation.restaurant_name,
                        cleaned_reservation.party_size,
                        cleaned_reservation.requested_date,
                        cleaned_reservation.requested_time,
                        cleaned_reservation.adult_diet,
                        cleaned_reservation.child_diet,
                        cleaned_reservation.special_notes,
                        now,
                    ),
                )
        return cleaned_reservation

    def get_reservation_approval(
        self,
        approval_id: str,
    ) -> Optional[PendingReservation]:
        """Look up a reservation approval record by ``approval_id``."""
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT approval_id, status, destination, restaurant_name,
                       party_size, requested_date, requested_time,
                       adult_diet, child_diet, special_notes
                FROM reservation_approvals
                WHERE approval_id = ?
                """,
                (approval_id,),
            ).fetchone()

        if row is None:
            return None

        return PendingReservation(
            approval_id=row["approval_id"],
            status=row["status"],
            destination=row["destination"],
            restaurant_name=row["restaurant_name"],
            party_size=int(row["party_size"]),
            requested_date=row["requested_date"],
            requested_time=row["requested_time"],
            adult_diet=row["adult_diet"],
            child_diet=row["child_diet"],
            special_notes=row["special_notes"],
        )

    def update_reservation_status(
        self,
        approval_id: str,
        status: ReservationStatus,
    ) -> Optional[PendingReservation]:
        """Update an existing reservation's status and return the updated record."""
        existing = self.get_reservation_approval(approval_id)
        if existing is None:
            return None
        updated = existing.model_copy(update={"status": status})
        return self.save_reservation_approval(updated)

    def list_pending_approval_ids(self) -> list[str]:
        """Return sorted approval IDs currently waiting for human confirmation."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT approval_id
                FROM reservation_approvals
                WHERE status = 'pending_confirmation'
                ORDER BY approval_id ASC
                """
            ).fetchall()
        return [str(row["approval_id"]) for row in rows]

    def clear_reservation_approvals(self) -> None:
        """Delete all mock reservation rows (helper for isolated test runs)."""
        with closing(self._connect()) as conn:
            with conn:
                conn.execute("DELETE FROM reservation_approvals")

    # --- Consolidated Session Memories ---

    def add_session_memory(
        self,
        user_id: str,
        session_id: str,
        summary: str,
    ) -> dict[str, Any]:
        """Persist a redacted short consolidated memory note for a session."""
        safe_user_id = redact_text(user_id)
        safe_summary = redact_text(summary)
        now = _utc_now_iso()
        with closing(self._connect()) as conn:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO session_memories (
                        user_id, session_id, summary, created_at
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (safe_user_id, session_id, safe_summary, now),
                )
                row_id = int(cursor.lastrowid)
        return {
            "id": row_id,
            "user_id": safe_user_id,
            "session_id": session_id,
            "summary": safe_summary,
            "created_at": now,
        }

    def get_session_memories(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Retrieve recent consolidated session memories for a user (newest first)."""
        with closing(self._connect()) as conn:
            if session_id is not None:
                rows = conn.execute(
                    """
                    SELECT id, user_id, session_id, summary, created_at
                    FROM session_memories
                    WHERE user_id = ? AND session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_id, session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, user_id, session_id, summary, created_at
                    FROM session_memories
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                ).fetchall()
        return [dict(row) for row in rows]


def get_state_store(
    db_path: Optional[Union[str, Path]] = None,
) -> ConciergeStateStore:
    """Return a ``ConciergeStateStore`` pointing at ``db_path`` or ``CONCIERGE_DB_PATH``."""
    return ConciergeStateStore(db_path=db_path)


def build_adk_session_service(
    db_path: Optional[Union[str, Path]] = None,
) -> BaseSessionService:
    """Create a SQLite-backed ADK session service with a safe in-memory fallback.

    Tries ADK's ``DatabaseSessionService`` (when ``sqlalchemy`` + ``aiosqlite``
    are installed), then ADK 2.16's native ``SqliteSessionService`` (when
    ``aiosqlite`` is installed), and falls back cleanly to
    ``InMemorySessionService`` if optional async DB drivers are unavailable.

    Args:
        db_path: Optional SQLite file path. Defaults to ``CONCIERGE_DB_PATH``
            (or ``concierge_state.db``).

    Returns:
        BaseSessionService: Ready-to-use ADK session service instance.
    """
    resolved = Path(db_path if db_path is not None else get_default_db_path()).resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)

    has_sqlalchemy = importlib.util.find_spec("sqlalchemy") is not None
    has_aiosqlite = importlib.util.find_spec("aiosqlite") is not None

    if has_sqlalchemy and has_aiosqlite:
        try:
            from google.adk.sessions import DatabaseSessionService

            return DatabaseSessionService(db_url=f"sqlite+aiosqlite:///{resolved}")
        except Exception:
            pass

    if has_aiosqlite:
        try:
            from google.adk.sessions.sqlite_session_service import (
                SqliteSessionService,
            )

            return SqliteSessionService(db_path=str(resolved))
        except Exception:
            pass

    return InMemorySessionService()
