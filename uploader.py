import os
import logging
import shutil
import time
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from modules.folder_scanner import scan_export_folder
from modules.scheduler import schedule_video
from modules.youtube_uploader import YouTubeUploader
from modules.sheets import find_row_by_folder, update_sheet

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bulk_uploader")

load_dotenv()

CHANNEL = os.environ.get("CHANNEL", "DefaultChannel")
EXPORTS_PATH = os.environ.get(f'{CHANNEL}_EXPORTS_PATH', '../marcus_app/export')
UPLOAD_STRATEGY = os.environ.get(f'{CHANNEL}_UPLOAD_STRATEGY', 'fixed_slots')
UPLOADED_DIR = f"./uploaded/{CHANNEL}"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def _unique_destination(dest_path):
    base = dest_path
    counter = 1
    new_path = dest_path
    while os.path.exists(new_path):
        new_path = f"{base}_{counter}"
        counter += 1
    return new_path

# Initialize YouTube uploader
yt = YouTubeUploader()
# yt.export_scheduled_videos_to_json()


# exit(0)

# Scan for videos
videos = scan_export_folder(EXPORTS_PATH)
if not videos:
    logger.info("No videos found in export folder.")
    exit()

ensure_dir(UPLOADED_DIR)

for idx, video_pkg in enumerate(videos):
    src_folder = video_pkg.get("folder")
    folder_name = os.path.basename(src_folder) if src_folder else None
    logger.info(f"Processing folder: {folder_name}")
    metadata = video_pkg["metadata"]

    publish_at = schedule_video(
        metadata,
        strategy=UPLOAD_STRATEGY,
        index=idx
    )
    logger.info(f"Scheduled publish time (UTC): {publish_at}")
    pending_row = find_row_by_folder(folder_name)
    if not pending_row:
        logger.info("No pending rows found in Google Sheet. Skipping upload.")
        continue
    thumbnail_path = f"{src_folder}/image_thumbnail.png"

    CATEGORY_ID = os.environ.get(f'{CHANNEL}_CATEGORY_ID')
    
    video_id = yt.upload_video(
        video_path=video_pkg["video_path"],
        title=metadata["title"]+" #motivation #inspiration #quotes",
        description=metadata["description"],
        tags=metadata.get("tags", []),
        category_id=CATEGORY_ID,
        publish_at=publish_at,
        thumbnail_path=None 
    )
    logger.info(f"Uploaded video ID: {video_id}")

    # Add +1 hour to publish_at before writing to the sheet
    # def _add_one_hour_iso(iso_str):
    #     if not iso_str:
    #         return iso_str
    #     s = str(iso_str)
    #     if s.endswith("Z"):
    #         s = s[:-1] + "+00:00"
    #     try:
    #         dt = datetime.fromisoformat(s)
    #     except Exception:
    #         logger.exception(f"Failed to parse publish_at datetime: {iso_str}")
    #         return iso_str
    #     if dt.tzinfo is None:
    #         dt = dt.replace(tzinfo=timezone.utc)
    #     dt = dt + timedelta(hours=1)
    #     return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # publish_at_for_sheet = _add_one_hour_iso(publish_at)
    # logger.info(f"Recording publish time in sheet as: {publish_at_for_sheet}")

    update_sheet(
        pending_row,
        youtube_id=video_id,
        publish_at=publish_at,
        title=metadata["title"]+" #motivation #inspiration #quotes",
        description=metadata["description"],
        tags=metadata.get("tags", []),
        fbtags=metadata["fbtags"]
    )
    logger.info(f"Updated Google Sheet for video ID: {video_id}")

    # Move uploaded folder into UPLOADED_DIR
    try:
        src_folder = video_pkg.get("folder")
        if src_folder and os.path.isdir(src_folder):
            dest_folder = os.path.join(UPLOADED_DIR, os.path.basename(src_folder))
            dest_folder = _unique_destination(dest_folder)
            shutil.move(src_folder, dest_folder)
            logger.info(f"Moved uploaded folder {src_folder} -> {dest_folder}")
        else:
            logger.warning(f"Source folder not found or invalid for moving: {src_folder}")
    except Exception:
        logger.exception(f"Failed to move uploaded folder for video ID: {video_id}")
    #exit(0)
    #time.sleep(10)  # brief pause between uploads
    