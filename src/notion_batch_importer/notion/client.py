from __future__ import annotations

from dataclasses import dataclass
import re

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
            me = self.client.users.me()
        except (APIResponseError, HTTPResponseError, RequestTimeoutError, UnknownHTTPResponseError) as exc:
            raise self._translate_error(exc, "Connection test failed") from exc

        user_name = me.get("name") or ""
        user_id = me.get("id") or "unknown-user"
        return user_name or user_id

    def search_parent_pages(self, query: str) -> list[PageSearchResult]:
        query = query.strip()
        if not query:
            return []

        try:
            response = self.client.search(
                query=query,
                filter={"value": "page", "property": "object"},
                page_size=25,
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
            page = self.client.pages.retrieve(page_id=normalized_page_id)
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
            page = self.client.pages.create(**payload)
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
                response = self.client.blocks.children.list(**request)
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
