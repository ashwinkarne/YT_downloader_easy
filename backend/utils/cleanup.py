"""Per-request temporary directory creation and safe cleanup."""

from __future__ import annotations

import logging
import shutil
import tempfile
import time
from pathlib import Path

logger = logging.getLogger(__name__)

TEMP_PREFIX = "downify_"


def create_request_temp_dir(base_dir: Path) -> Path:
    """Create an isolated temporary directory inside base_dir for a single download request."""
    base_dir.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=TEMP_PREFIX, dir=str(base_dir))).resolve()


def remove_directory_safely(target_dir: Path, base_dir: Path) -> None:
    """Delete a request temp directory only if it resides safely inside base_dir."""
    try:
        resolved_base = base_dir.resolve()
        resolved_target = target_dir.resolve()
        if resolved_target == resolved_base:
            return
        if not resolved_target.is_relative_to(resolved_base):
            logger.warning("Refusing to remove directory outside download root.")
            return
        if resolved_target.exists():
            shutil.rmtree(resolved_target, ignore_errors=False)
    except Exception:
        logger.exception("Failed to remove temporary download directory.")


def purge_stale_temp_dirs(base_dir: Path, max_age_seconds: int = 3600) -> int:
    """Remove orphaned downify_* temp folders older than max_age_seconds."""
    if not base_dir.exists():
        return 0

    now = time.time()
    removed = 0
    for entry in base_dir.iterdir():
        if not entry.is_dir() or not entry.name.startswith(TEMP_PREFIX):
            continue
        try:
            age = now - entry.stat().st_mtime
            if age >= max_age_seconds:
                remove_directory_safely(entry, base_dir)
                removed += 1
        except Exception:
            logger.exception("Error while checking stale temp directory.")
    return removed
