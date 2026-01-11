import os
import json
from .logger import configure_logger

logger = configure_logger(__name__)


def scan_export_folder(exports_path):
    video_packages = []
    if not os.path.isdir(exports_path):
        logger.warning(f"Exports path does not exist or is not a directory: {exports_path}")
        return video_packages

    for folder_name in os.listdir(exports_path):
        folder_path = os.path.join(exports_path, folder_name)
        metadata_file = os.path.join(folder_path, "metadata.json")
        video_file = os.path.join(folder_path, "video.mp4")

        if os.path.isfile(metadata_file) and os.path.isfile(video_file):
            try:
                with open(metadata_file, "r") as f:
                    metadata = json.load(f)
                video_packages.append({
                    "folder": folder_path,
                    "video_path": video_file,
                    "metadata": metadata
                })
                #logger.info(f"Discovered video package: {folder_path}")
            except json.JSONDecodeError:
                logger.exception(f"Invalid JSON in metadata file: {metadata_file}")
        else:
            logger.debug(f"Skipping folder (missing files): {folder_path}")

    #logger.info(f"Found {len(video_packages)} video packages in {exports_path}")
    return video_packages
