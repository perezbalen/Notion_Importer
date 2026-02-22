from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import mimetypes
from pathlib import Path
import re
import time
from typing import Any

from notion_client import Client as SDKClient
from notion_client.errors import (
    APIResponseError,
    HTTPResponseError,
    RequestTimeoutError,
    UnknownHTTPResponseError,
)


class NotionClientError(RuntimeError):
    pass


@dataclass(slots=True)
class PageSearchResult:
    title: str
    page_id: str
    url: str


@dataclass(slots=True)
class PageReference:
    title: str
    page_id: str
    url: str


class NotionClient:
    NOTION_VERSION = "2025-09-03"
    MAX_RETRIES = 5
    INITIAL_BACKOFF_SECONDS = 1.0
    MAX_BACKOFF_SECONDS = 15.0
    MAX_BLOCKS_PER_APPEND = 100
    _PAGE_ID_RE = re.compile(
        r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
    )

    def __init__(self, token: str) -> None:
        self.token = token.strip()
        if not self.token:
            raise NotionClientError("Token is empty.")
        self.client = SDKClient(auth=self.token, notion_version=self.NOTION_VERSION)

    def test_connection(self) -> str:
        try:
            me = self._call_with_retry(self.client.users.me)
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Connection test failed") from exc

        user_name = me.get("name") or ""
        user_id = me.get("id") or "unknown-user"
        return user_name or user_id

    def search_parent_pages(self, query: str) -> list[PageSearchResult]:
        query = query.strip()
        request: dict[str, Any] = {
            "filter": {"value": "page", "property": "object"},
            "page_size": 25,
        }
        if query:
            request["query"] = query

        try:
            response = self._call_with_retry(
                self.client.search,
                **request,
            )
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Search failed") from exc

        results: list[PageSearchResult] = []
        for page in response.get("results", []):
            if page.get("object") != "page":
                continue
            page_id = page.get("id", "")
            if not page_id:
                continue
            title = self._extract_page_title(page)
            results.append(
                PageSearchResult(
                    title=title,
                    page_id=page_id,
                    url=page.get("url", ""),
                )
            )
        return results

    def resolve_page_reference(self, page_id_or_url: str) -> PageReference:
        normalized_page_id = self.normalize_page_id(page_id_or_url)
        try:
            page = self._call_with_retry(self.client.pages.retrieve, page_id=normalized_page_id)
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Failed to resolve parent page") from exc

        return PageReference(
            title=self._extract_page_title(page),
            page_id=page.get("id", normalized_page_id),
            url=page.get("url", ""),
        )

    def create_child_page(self, parent_page_id: str, title: str) -> PageReference:
        normalized_page_id = self.normalize_page_id(parent_page_id)
        clean_title = title.strip()
        if not clean_title:
            raise NotionClientError("Child page title is empty.")

        payload = {
            "parent": {"page_id": normalized_page_id},
            "properties": {
                "title": {
                    "title": [
                        {
                            "type": "text",
                            "text": {"content": clean_title[:2000]},
                        }
                    ]
                }
            },
        }
        try:
            page = self._call_with_retry(self.client.pages.create, **payload)
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Failed to create child page") from exc

        return PageReference(
            title=self._extract_page_title(page),
            page_id=page.get("id", ""),
            url=page.get("url", ""),
        )

    def list_child_page_titles(self, parent_page_id: str, max_results: int = 500) -> list[str]:
        normalized_page_id = self.normalize_page_id(parent_page_id)
        results: list[str] = []
        next_cursor: str | None = None

        while len(results) < max_results:
            request: dict[str, str | int] = {"block_id": normalized_page_id, "page_size": 100}
            if next_cursor:
                request["start_cursor"] = next_cursor

            try:
                response = self._call_with_retry(self.client.blocks.children.list, **request)
            except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
                raise self._translate_error(exc, "Failed to list child pages under parent") from exc

            for block in response.get("results", []):
                if block.get("type") != "child_page":
                    continue
                title = block.get("child_page", {}).get("title", "").strip() or "Untitled"
                results.append(title)
                if len(results) >= max_results:
                    break

            if not response.get("has_more"):
                break
            next_cursor = response.get("next_cursor")
            if not next_cursor:
                break

        return results

    def append_child_blocks(self, block_id: str, blocks: list[dict], chunk_size: int = MAX_BLOCKS_PER_APPEND) -> None:
        normalized_block_id = self.normalize_page_id(block_id)
        if not blocks:
            return

        effective_chunk_size = max(1, min(chunk_size, self.MAX_BLOCKS_PER_APPEND))
        for index in range(0, len(blocks), effective_chunk_size):
            chunk = blocks[index : index + effective_chunk_size]
            try:
                self._call_with_retry(self.client.blocks.children.append, block_id=normalized_block_id, children=chunk)
            except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
                raise self._translate_error(exc, "Failed to append blocks") from exc

    def upload_file(self, path: Path) -> str:
        if not path.exists() or not path.is_file():
            raise NotionClientError(f"File does not exist: {path}")

        content_type, _ = mimetypes.guess_type(path.name)
        if not content_type:
            content_type = "application/octet-stream"

        try:
            create_response = self._call_with_retry(
                self.client.file_uploads.create,
                mode="single_part",
                filename=path.name,
                content_type=content_type,
            )
            file_upload_id = create_response.get("id", "")
            if not file_upload_id:
                raise NotionClientError("File upload create response did not include an ID.")

            with path.open("rb") as handle:
                self._call_with_retry(self.client.file_uploads.send, file_upload_id=file_upload_id, file=handle)

            self._call_with_retry(self.client.file_uploads.complete, file_upload_id=file_upload_id)
            return file_upload_id
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Failed to upload file") from exc

    def append_uploaded_file_block(self, page_id: str, file_upload_id: str, caption: str | None = None) -> None:
        normalized_page_id = self.normalize_page_id(page_id)
        payload = {
            "type": "file",
            "file": {
                "type": "file_upload",
                "file_upload": {"id": file_upload_id},
                "caption": (
                    [{"type": "text", "text": {"content": caption[:2000]}}]
                    if caption and caption.strip()
                    else []
                ),
            },
        }
        try:
            self._call_with_retry(self.client.blocks.children.append, block_id=normalized_page_id, children=[payload])
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Failed to attach uploaded file block") from exc

    @classmethod
    def normalize_page_id(cls, value: str) -> str:
        if not value.strip():
            raise NotionClientError("Page URL/ID is empty.")

        candidate = value.strip()
        match = cls._PAGE_ID_RE.search(candidate)
        if not match:
            raise NotionClientError("Could not parse a Notion page ID from the provided value.")

        raw_id = match.group(1).replace("-", "").lower()
        if len(raw_id) != 32:
            raise NotionClientError("Parsed page ID has invalid length.")
        return cls._hyphenate_page_id(raw_id)

    @staticmethod
    def _extract_page_title(page: dict) -> str:
        properties = page.get("properties", {})
        for prop in properties.values():
            if prop.get("type") != "title":
                continue
            title_chunks = prop.get("title", [])
            text = "".join(chunk.get("plain_text", "") for chunk in title_chunks).strip()
            if text:
                return text
        return "Untitled"

    @staticmethod
    def _hyphenate_page_id(page_id_32_chars: str) -> str:
        return (
            f"{page_id_32_chars[0:8]}-{page_id_32_chars[8:12]}-"
            f"{page_id_32_chars[12:16]}-{page_id_32_chars[16:20]}-{page_id_32_chars[20:32]}"
        )

    @staticmethod
    def _translate_error(exc: Exception, prefix: str) -> NotionClientError:
        if isinstance(exc, APIResponseError):
            return NotionClientError(f"{prefix}: {exc.code} (HTTP {exc.status}) - {exc.message}")
        if isinstance(exc, HTTPResponseError):
            return NotionClientError(f"{prefix}: HTTP error - {exc}")
        if isinstance(exc, RequestTimeoutError):
            return NotionClientError(f"{prefix}: request timed out.")
        if isinstance(exc, UnknownHTTPResponseError):
            return NotionClientError(f"{prefix}: unknown HTTP response error.")
        return NotionClientError(f"{prefix}: {exc}")

    def _call_with_retry(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        attempt = 0
        backoff = self.INITIAL_BACKOFF_SECONDS
        while True:
            try:
                return func(*args, **kwargs)
            except APIResponseError as exc:
                if exc.status != 429 or attempt >= self.MAX_RETRIES:
                    raise
                sleep_for = self._extract_retry_after(exc) or backoff
            except (HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError):
                if attempt >= self.MAX_RETRIES:
                    raise
                sleep_for = backoff

            time.sleep(max(0.0, sleep_for))
            attempt += 1
            backoff = min(backoff * 2, self.MAX_BACKOFF_SECONDS)

    @staticmethod
    def _extract_retry_after(exc: APIResponseError) -> float | None:
        try:
            raw = exc.headers.get("retry-after")
            if raw is None:
                return None
            value = float(raw)
            return max(0.0, value)
        except Exception:  # noqa: BLE001
            return None
