import os
import logging
import json
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger("youtube")
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

class YouTubeUploader:
    def __init__(self, client_id=None, client_secret=None, refresh_token=None):
        channel = os.environ.get("CHANNEL", "DefaultChannel")
        self.client_id = client_id or os.environ.get("CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("CLIENT_SECRET")
        self.refresh_token = refresh_token or os.environ.get(f"{channel}_YOUTUBE_REFRESH_TOKEN")
        if not self.refresh_token:
            raise ValueError("YOUTUBE_REFRESH_TOKEN is required")
        self.youtube = self._authenticate()

    def _authenticate(self):
        creds = Credentials(
            None,
            refresh_token=self.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=self.client_id,
            client_secret=self.client_secret,
            scopes=YOUTUBE_SCOPES
        )
        creds.refresh(Request())
        return build("youtube", "v3", credentials=creds)

    def upload_video(
        self,
        video_path,
        title,
        description,
        tags=None,
        privacy_status="private",
        category_id="22",
        publish_at=None,
        thumbnail_path: str | None = None
    ):
        tags = tags or []

        status_obj = {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False
        }

        if publish_at:
            status_obj["privacyStatus"] = "private"
            status_obj["publishAt"] = publish_at

        snippet = {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        }

        body = {"snippet": snippet, "status": status_obj}

        # Optionally include contentDetails if needed
        # (keep minimal fields to avoid unexpected-part errors)
        # If you need to set contentDetails, add keys here and ensure the 'part' parameter includes 'contentDetails'.
        # Example kept commented for reference:
        # body["contentDetails"] = {"caption": "false"}

        parts = ["snippet", "status"]
        if "contentDetails" in body:
            parts.append("contentDetails")

        media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
        request = self.youtube.videos().insert(part=",".join(parts), body=body, media_body=media)

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info(f"Upload progress: {int(status.progress() * 100)}%")

        video_id = response["id"]
        logger.info(f"Video uploaded successfully: {video_id}")

        # If a thumbnail was provided, attempt to upload it.
        if thumbnail_path:
            try:
                self.upload_thumbnail(video_id, thumbnail_path)
            except Exception as e:
                logger.warning(f"Thumbnail upload failed for {video_id}: {e}")

        return video_id

    def upload_thumbnail(self, video_id: str, image_path: str) -> dict:
        """
        Upload a custom thumbnail image for an existing YouTube video.

        Args:
            video_id: The YouTube video ID to attach the thumbnail to.
            image_path: Path to the thumbnail image file. Recommended specs:
                - Format: JPG or PNG
                - Aspect ratio: 16:9 for standard videos, but Shorts often work with vertical crops
                - Max file size: 2MB (YouTube enforces limits)

        Returns:
            The API response dict from the thumbnails.set call.
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Thumbnail file not found: {image_path}")

        # Basic mime type check
        lower = image_path.lower()
        if not (lower.endswith('.jpg') or lower.endswith('.jpeg') or lower.endswith('.png')):
            raise ValueError("Thumbnail must be a .jpg/.jpeg/.png file")

        media = MediaFileUpload(image_path, mimetype='image/jpeg')

        try:
            request = self.youtube.thumbnails().set(videoId=video_id, media_body=media)
            response = request.execute()
            logger.info(f"Thumbnail uploaded for video {video_id}")
            return response
        except Exception as e:
            logger.error(f"Failed to upload thumbnail for {video_id}: {e}")
            raise

    def list_scheduled_videos(self):
        """
        Returns a list of scheduled videos (private + publishAt).
        Works without using mine=True because we fetch videos through the uploads playlist.
        """

        # 1. Get channel uploads playlist
        channel_resp = self.youtube.channels().list(
            part="contentDetails",
            mine=True
        ).execute()

        channels = channel_resp.get("items", [])
        if not channels:
            raise RuntimeError("Could not retrieve channel information.")

        uploads_playlist = channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]

        scheduled = []
        next_page = None

        # 2. Loop through upload playlist
        while True:
            playlist_resp = self.youtube.playlistItems().list(
                part="contentDetails",
                playlistId=uploads_playlist,
                maxResults=50,
                pageToken=next_page
            ).execute()

            for item in playlist_resp.get("items", []):
                video_id = item["contentDetails"]["videoId"]

                # 3. Fetch video details
                video_resp = self.youtube.videos().list(
                    part="snippet,status",
                    id=video_id
                ).execute()

                for video in video_resp.get("items", []):
                    status = video.get("status", {})
                    snippet = video.get("snippet", {})

                    # Scheduled = private + publishAt set
                    if status.get("privacyStatus") == "private" and status.get("publishAt"):
                        scheduled.append({
                            "id": video["id"],
                            "title": snippet.get("title", ""),
                            "description": snippet.get("description", ""),
                            "tags": snippet.get("tags", []),
                            "publishAt": status["publishAt"]
                        })

            next_page = playlist_resp.get("nextPageToken")
            if not next_page:
                break

        return scheduled

    def export_scheduled_videos_to_json(self, output_path="./scheduled_videos.json"):
        videos = self.list_scheduled_videos()

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(videos, f, indent=4, ensure_ascii=False)

        return output_path
    
    def update_video_metadata(self, video_id, title=None, description=None, tags=None):
        """
        Update title, description, and tags of an existing YouTube video.
        Only updates the fields provided.
        """
        # Step 1: Fetch current snippet so you don’t overwrite fields accidentally
        existing = self.youtube.videos().list(
            part="snippet",
            id=video_id
        ).execute()

        items = existing.get("items", [])
        if not items:
            raise ValueError(f"Video not found: {video_id}")

        snippet = items[0]["snippet"]

        # Update only the specified fields
        if title:
            snippet["title"] = title[:100]
        if description:
            snippet["description"] = description[:5000]
        if tags is not None:
            snippet["tags"] = tags

        body = {
            "id": video_id,
            "snippet": snippet
        }

        request = self.youtube.videos().update(
            part="snippet",
            body=body
        )

        response = request.execute()
        return response