import os
from datetime import datetime, timedelta, timezone
from .logger import configure_logger

logger = configure_logger(__name__)

import json
from typing import List

# Default scheduler state file (can be overridden by env var `SCHEDULER_STATE_PATH`)
# Default to a file in the project root (one level up from modules/)
CHANNEL = os.environ.get("CHANNEL", "DefaultChannel")
    #print(CHANNEL)
#SCHEDULER_STATE_PATH = os.environ.get("SCHEDULER_STATE_PATH", os.path.join(os.path.dirname(__file__), "..", f"scheduler_state_{CHANNEL.lower()}.json"))
SCHEDULER_STATE_PATH = os.environ.get(f"{CHANNEL}_SCHEDULER_STATE_PATH")
# Timezone for the provided slots (defaults to CET/Europe/Berlin). Can be overridden
# by setting the environment variable `SLOT_TIMEZONE`.
SLOT_TIMEZONE = os.environ.get("SLOT_TIMEZONE", "Europe/Berlin")

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None


def _next_whole_hour_dt():
    now = datetime.now(timezone.utc)
    next_hour = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    return next_hour


def _parse_start_datetime(start):
    if not start:
        return _next_whole_hour_dt()

    if isinstance(start, datetime):
        dt = start
    else:
        s = str(start)
        # accept trailing Z as UTC
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(s)
        except Exception:
            logger.exception(f"Failed to parse start datetime: {start}")
            return _next_whole_hour_dt()

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)

    dt = dt.replace(minute=0, second=0, microsecond=0)
    return dt


def _iso_z(dt: datetime):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_state(path: str = SCHEDULER_STATE_PATH) -> dict:
    try:
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        logger.exception(f"Failed to load scheduler state from {path}")
        return {}


def _save_state(state: dict, path: str = SCHEDULER_STATE_PATH):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
    except Exception:
        logger.exception(f"Failed to save scheduler state to {path}")


def _next_slot_after(dt: datetime, slots: List[int]) -> datetime:
    """
    Given a datetime (UTC) and a list of hour slots (0-23), return the next
    datetime (rounded to the slot hour, minutes=0) that occurs after dt.
    """
    dt = dt.astimezone(timezone.utc)
    today = dt.date()
    # Check today's slots
    for h in slots:
        candidate = datetime(year=today.year, month=today.month, day=today.day, hour=h, tzinfo=timezone.utc)
        if candidate > dt:
            return candidate

    # Otherwise return the first slot on the next day
    next_day = today + timedelta(days=1)
    return datetime(year=next_day.year, month=next_day.month, day=next_day.day, hour=slots[0], tzinfo=timezone.utc)


def schedule_video(metadata, strategy="next_hour", start_datetime=None, index=0, interval_hours=2, hour_queue=None):
    
    CHANNEL = os.environ.get("CHANNEL", "DefaultChannel")
    SCHEDULER_STATE_PATH = os.environ.get(f"{CHANNEL}_SCHEDULER_STATE_PATH")

    """
    Schedule a video.

    - strategy: 'metadata_schedule'|'next_hour'|'every_n_hours'|'hour_queue'
    - start_datetime: ISO string or datetime indicating the first slot (UTC or with timezone).
    - index: 0-based index of the video in the sequence (used for every_n_hours).
    - interval_hours: spacing between scheduled videos for 'every_n_hours'.
    - hour_queue: optional list of datetimes for 'hour_queue' strategy.
    """
    if strategy == "metadata_schedule" and metadata.get("schedule"):
        logger.info(f"Using metadata schedule: {metadata.get('schedule')}")
        return metadata["schedule"]

    if strategy == "next_hour":
        iso = _iso_z(_next_whole_hour_dt())
        logger.info(f"Scheduling next whole hour: {iso}")
        return iso

    if strategy == "hour_queue" and hour_queue:
        dt = hour_queue.pop(0)
        if isinstance(dt, datetime):
            iso = _iso_z(dt)
        else:
            iso = str(dt)
        logger.info(f"Scheduling from hour queue: {iso}")
        return iso

    if strategy == "every_n_hours":
        start_dt = _parse_start_datetime(start_datetime)
        scheduled_dt = start_dt + timedelta(hours=index * int(interval_hours))
        iso = _iso_z(scheduled_dt)
        logger.info(f"Scheduling every_n_hours: index={index}, interval={interval_hours}, scheduled={iso}")
        return iso

    if strategy == "fixed_slots":
        # Define the fixed daily slots in 24-hour values (UTC assumed)
        # User requested (in CET): 1 AM, 6 AM, 12 PM, 6 PM, 10 PM
        #cet_slots = [2, 8, 14, 20]

        # i am in pakistan
        cet_slots = [4, 10, 16, 22]
        # Convert CET-local slot hours into UTC hours for computation
        slots = []
        if ZoneInfo is not None:
            local_tz = ZoneInfo(SLOT_TIMEZONE)
            for h in cet_slots:
                # Choose an arbitrary date (today) to compute the UTC hour equivalent
                today = datetime.now(local_tz).date()
                local_dt = datetime(year=today.year, month=today.month, day=today.day, hour=h, tzinfo=local_tz)
                utc_hour = local_dt.astimezone(timezone.utc).hour
                slots.append(utc_hour)
        else:
            # If zoneinfo isn't available, assume CET is UTC+1 and convert
            for h in cet_slots:
                utc_h = (h - 1) % 24
                slots.append(utc_h)

        # Load state to find last run
        state = _load_state(SCHEDULER_STATE_PATH)
        last_run_iso = state.get("last_run")
        
        if last_run_iso:
            try:
                last_run = datetime.fromisoformat(last_run_iso.replace("Z", "+00:00"))
            except Exception:
                logger.exception("Failed to parse last_run in scheduler state; defaulting to now")
                last_run = datetime.now(timezone.utc)
        else:
            last_run = datetime.now(timezone.utc)

        # Compute next slot after last_run
        next_slot_dt = _next_slot_after(last_run, slots)


        # print(last_run, slots, next_slot_dt)
        # exit(0)

        # Persist the chosen slot as last_run so next run will pick following slot
        state["last_run"] = next_slot_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        _save_state(state, SCHEDULER_STATE_PATH)

        iso = _iso_z(next_slot_dt)
        logger.info(f"Scheduling fixed slot: {iso}")
        return iso

    # Fallback
    iso = _iso_z(_next_whole_hour_dt())
    logger.info(f"Default scheduling applied: {iso}")
    return iso
