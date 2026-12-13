"""Offline grace period shared by the desktop app and the web dashboard."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings

WARNING_AFTER_HOURS = 12
BLOCK_AFTER_HOURS = 48


def _state_path() -> Path:
    # Keep the grace-period marker beside a portable database when one is used;
    # otherwise retain the normal per-user application directory.
    path = Path(settings.local_db_file).parent if settings.LOCAL_DB_PATH.strip() else Path(settings.LOCAL_DB_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path / "connection_state.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _read() -> dict:
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}


def _write(data: dict) -> None:
    path = _state_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def mark_online() -> None:
    """Record a successful Neon connection/sync."""
    current = _read()
    now = _now().isoformat()
    current.setdefault("first_seen", now)
    current["last_online"] = now
    _write(current)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def get_status() -> dict:
    if not settings.NEON_DATABASE_URL:
        return {"configured": False, "warning": False, "blocked": False, "offline_hours": 0.0, "last_online": None}
    state = _read()
    now = _now()
    last = _parse(state.get("last_online")) or _parse(state.get("first_seen"))
    if last is None:
        last = now
        stamp = now.isoformat()
        _write({"first_seen": stamp, "last_online": stamp})
    hours = max(0.0, (now - last).total_seconds() / 3600.0)
    return {
        "configured": True,
        "warning": hours >= WARNING_AFTER_HOURS,
        "blocked": hours >= BLOCK_AFTER_HOURS,
        "offline_hours": round(hours, 2),
        "last_online": last.isoformat(),
        "warning_after_hours": WARNING_AFTER_HOURS,
        "block_after_hours": BLOCK_AFTER_HOURS,
    }


def is_blocked() -> bool:
    return bool(get_status().get("blocked"))


def assert_operational() -> None:
    if is_blocked():
        raise RuntimeError("La aplicación está bloqueada por más de 48 horas sin conexión. Conecte internet y sincronice.")
