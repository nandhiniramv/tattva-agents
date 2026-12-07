"""Optional Google Drive publisher that creates/updates native Google Docs.

Reading credentials from environment variables allows the same publisher to run
both locally and when hosted:
- ``GOOGLE_SERVICE_ACCOUNT_JSON`` (file path or inline JSON string)
- ``GOOGLE_APPLICATION_CREDENTIALS`` (file path)
- ``GOOGLE_OAUTH_TOKEN_JSON`` (file path or inline authorized-user JSON string)
- ``TATTVA_GDRIVE_FOLDER_ID`` (optional target Drive folder ID)
- ``TATTVA_GDRIVE_DOC_MAP`` (JSON map ``{video_id: file_id}`` so reruns update the
  same Doc and preserve Google Docs' native revision history)
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from tattva.observability import traceable
from tattva.publishing.sanitize import clean_inline

DEFAULT_GDRIVE_DOC_MAP = "data/cache/gdrive_docs.json"
GDRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.file"]
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"


class DrivePublishError(RuntimeError):
    """Raised when Google Drive credentials or API calls fail."""


class DrivePublishResult(BaseModel):
    video_id: str = Field(min_length=1)
    file_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    web_view_link: str | None = None
    action: Literal["created", "updated", "unchanged"]
    version_note: str


class DriveFilesResource(Protocol):
    def list(self, **kwargs: Any) -> Any: ...

    def create(self, **kwargs: Any) -> Any: ...

    def update(self, **kwargs: Any) -> Any: ...


class DriveServiceProtocol(Protocol):
    def files(self) -> DriveFilesResource: ...


def _load_json_env(value: str) -> dict[str, Any]:
    stripped = value.strip()
    if stripped.startswith("{"):
        return json.loads(stripped)
    path = Path(stripped)
    if not path.is_file():
        raise DrivePublishError(f"Credential file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def build_drive_service_from_env() -> DriveServiceProtocol:
    """Build an authenticated Google Drive v3 client from environment variables."""
    try:
        from google.oauth2 import service_account  # type: ignore[import-not-found]
        from google.oauth2.credentials import Credentials  # type: ignore[import-not-found]
        from googleapiclient.discovery import build  # type: ignore[import-not-found]
    except ImportError as exc:
        raise DrivePublishError(
            "Google Drive publishing requires the optional 'gdrive' dependencies. "
            'Install with: pip install -e ".[gdrive]"'
        ) from exc

    sa_raw = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON") or os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS"
    )
    oauth_raw = os.getenv("GOOGLE_OAUTH_TOKEN_JSON")

    creds: Any = None
    if sa_raw and sa_raw.strip():
        info = _load_json_env(sa_raw)
        creds = service_account.Credentials.from_service_account_info(info, scopes=GDRIVE_SCOPES)
    elif oauth_raw and oauth_raw.strip():
        info = _load_json_env(oauth_raw)
        creds = Credentials.from_authorized_user_info(info, scopes=GDRIVE_SCOPES)
    else:
        raise DrivePublishError(
            "No Google Drive credentials configured. Set GOOGLE_SERVICE_ACCOUNT_JSON, "
            "GOOGLE_APPLICATION_CREDENTIALS, or GOOGLE_OAUTH_TOKEN_JSON in .env."
        )

    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _trace_publish_inputs(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict):
        return {}
    markdown = inputs.get("markdown_content")
    return {
        "video_id": inputs.get("video_id"),
        "markdown_char_count": len(markdown) if isinstance(markdown, str) else None,
    }


def _trace_publish_outputs(output: Any) -> dict[str, Any]:
    if not isinstance(output, DrivePublishResult):
        return {}
    return {
        "video_id": output.video_id,
        "file_id": output.file_id,
        "action": output.action,
    }


class GoogleDrivePublisher:
    """Create or update a Google Doc from Markdown, preserving Drive version history."""

    def __init__(
        self,
        service: DriveServiceProtocol | None = None,
        *,
        folder_id: str | None = None,
        doc_map_path: str | os.PathLike[str] = DEFAULT_GDRIVE_DOC_MAP,
    ):
        self._service = service
        self.folder_id = (
            folder_id
            if folder_id is not None
            else (os.getenv("TATTVA_GDRIVE_FOLDER_ID") or "").strip() or None
        )
        self.doc_map_path = Path(doc_map_path)

    @classmethod
    def from_env(cls) -> GoogleDrivePublisher:
        doc_map = os.getenv("TATTVA_GDRIVE_DOC_MAP", DEFAULT_GDRIVE_DOC_MAP)
        return cls(doc_map_path=doc_map)

    def _get_service(self) -> DriveServiceProtocol:
        if self._service is None:
            self._service = build_drive_service_from_env()
        return self._service

    def _load_doc_map(self) -> dict[str, dict[str, str]]:
        if not self.doc_map_path.is_file():
            return {}
        try:
            data = json.loads(self.doc_map_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}
        normalized: dict[str, dict[str, str]] = {}
        for k, v in data.items():
            if isinstance(v, str):
                normalized[str(k)] = {"file_id": v}
            elif isinstance(v, dict) and "file_id" in v:
                normalized[str(k)] = {str(ik): str(iv) for ik, iv in v.items()}
        return normalized

    def _save_doc_map(self, mapping: dict[str, dict[str, str]]) -> None:
        self.doc_map_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.doc_map_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(mapping, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.doc_map_path)

    def _find_existing_in_drive(
        self, service: DriveServiceProtocol, video_id: str
    ) -> dict[str, Any] | None:
        list_fn = getattr(service.files(), "list", None)
        if list_fn is None:
            return None
        query = (
            f"appProperties has {{ key='tattva_video_id' and value='{video_id}' }} "
            "and trashed = false"
        )
        if self.folder_id:
            query += f" and '{self.folder_id}' in parents"
        try:
            resp = list_fn(
                q=query,
                pageSize=1,
                fields="files(id, name, webViewLink)",
            ).execute()
        except Exception:  # noqa: BLE001
            return None
        files = resp.get("files") if isinstance(resp, dict) else None
        return files[0] if files else None

    @traceable(
        name="publishing.google_drive",
        run_type="tool",
        process_inputs=_trace_publish_inputs,
        process_outputs=_trace_publish_outputs,
    )
    def publish(
        self,
        *,
        video_id: str,
        title: str,
        markdown_content: str,
        description: str = "",
    ) -> DrivePublishResult:
        """Upload Markdown as a native Google Doc, idempotently updating on content changes."""
        from googleapiclient.http import MediaInMemoryUpload  # type: ignore[import-not-found]

        service = self._get_service()
        doc_map = self._load_doc_map()
        entry = doc_map.get(video_id, {})
        existing_file_id = entry.get("file_id")
        content_sha256 = hashlib.sha256(markdown_content.encode("utf-8")).hexdigest()
        doc_title = f"Tattva | {clean_inline(title, max_chars=150, markdown=False)}"

        if existing_file_id and entry.get("content_sha256") == content_sha256:
            return DrivePublishResult(
                video_id=video_id,
                file_id=existing_file_id,
                title=entry.get("title") or doc_title,
                web_view_link=entry.get("web_view_link"),
                action="unchanged",
                version_note="Skipped upload: content hash matches existing Google Doc.",
            )

        if not existing_file_id:
            found = self._find_existing_in_drive(service, video_id)
            if found is not None:
                existing_file_id = str(found["id"])

        media = MediaInMemoryUpload(
            markdown_content.encode("utf-8"),
            mimetype="text/markdown",
            resumable=False,
        )

        try:
            if existing_file_id:
                resp = (
                    service.files()
                    .update(
                        fileId=existing_file_id,
                        body={"name": doc_title, "description": description},
                        media_body=media,
                        fields="id, name, webViewLink",
                    )
                    .execute()
                )
                action: Literal["created", "updated", "unchanged"] = "updated"
            else:
                body: dict[str, Any] = {
                    "name": doc_title,
                    "mimeType": GOOGLE_DOC_MIME,
                    "description": description,
                    "appProperties": {"tattva_video_id": video_id},
                }
                if self.folder_id:
                    body["parents"] = [self.folder_id]
                resp = (
                    service.files()
                    .create(
                        body=body,
                        media_body=media,
                        fields="id, name, webViewLink",
                    )
                    .execute()
                )
                action = "created"
        except Exception as exc:  # noqa: BLE001
            raise DrivePublishError(f"Google Drive upload failed for {video_id}: {exc}") from exc

        file_id = str(resp["id"])
        resolved_title = str(resp.get("name") or doc_title)
        web_link = resp.get("webViewLink")
        doc_map[video_id] = {
            "file_id": file_id,
            "content_sha256": content_sha256,
            "title": resolved_title,
            **({"web_view_link": str(web_link)} if web_link else {}),
        }
        self._save_doc_map(doc_map)

        return DrivePublishResult(
            video_id=video_id,
            file_id=file_id,
            title=resolved_title,
            web_view_link=web_link,
            action=action,
            version_note=description or f"{action} for {video_id}",
        )
