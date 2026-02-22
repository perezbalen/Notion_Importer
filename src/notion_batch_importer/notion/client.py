from __future__ import annotations

from dataclasses import dataclass


class NotionClientError(RuntimeError):
    pass


@dataclass(slots=True)
class PageSearchResult:
    title: str
    page_id: str


class NotionClient:
    """M1 stub; API integration and retry logic will be implemented in M2+."""

    def __init__(self, token: str) -> None:
        self.token = token

    def test_connection(self) -> bool:
        if not self.token.startswith("ntn_"):
            raise NotionClientError("Token format looks invalid. Expected token starting with 'ntn_'.")
        return True

    def search_parent_pages(self, query: str) -> list[PageSearchResult]:
        if not query.strip():
            return []

        return [
            PageSearchResult(title=f"Sample match for '{query}'", page_id="stub-page-id-1"),
            PageSearchResult(title=f"Another match for '{query}'", page_id="stub-page-id-2"),
        ]
