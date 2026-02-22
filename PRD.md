# Notion Batch Importer (PyQt6) - PRD v1

## 1) Overview
- Product: Desktop app to batch import many local documents into Notion.
- Primary user: Single user (you) in your own Notion workspace.
- Core value: Upload 60-100 files at once, creating one child page per file under a selected parent page.

## 2) Problem
Notion UI import/upload is too manual for high-volume workflows. You need drag-and-drop batch processing with predictable page creation and fallback handling.

## 3) Goals
- Drag and drop many files in one action.
- Select parent page by search or paste page URL/ID.
- Create child page per file with content converted to Notion blocks when possible.
- Preserve unsupported/binary files by attachment fallback.
- Provide dry-run with online validation before upload.

## 4) Non-Goals (v1)
- Multi-user SaaS auth and OAuth backend.
- Rich fidelity conversion equal to all Notion UI import internals.
- Metadata enrichment (source hash, timestamps in page content).

## 5) Authentication and Security
- Auth mode: Internal Notion integration token (`ntn_...`), user-provided.
- Token storage: OS keychain via `keyring`; never plain-text file.
- Validation: "Test connection" action using Notion API.
- Permission model: Parent page must be explicitly shared with the integration.

## 6) Functional Requirements

### 6.1 File Intake
- Support drag-and-drop and file picker.
- Handle 60-100 files per batch.
- Show queue table: filename, type, planned action, status.

### 6.2 Parent Page Selection
- Method A: Search pages available to integration.
- Method B: Paste Notion page URL/ID manually.
- Validate parent access in dry-run and before execution.

### 6.3 Content Handling Matrix
- `.md`: Parse and convert to Notion blocks (supported markdown subset).
- `.fountain`: Convert to markdown text, then same markdown pipeline.
- `.txt`: Treat as markdown-like plain text, convert to blocks.
- `.csv`: Convert full content into Notion tables; split across continuation pages/tables as needed to preserve all rows.
- `.docx`: Attempt text extraction; on success convert to blocks; on failure attach file.
- `.doc`: Attempt text extraction when feasible; otherwise attach file.
- Unsupported extension: try text decode; if readable, treat as markdown; if not, attach file block.

### 6.4 Duplicate Naming
- If title already exists under selected parent, create with suffix:
  - `Title`
  - `Title (2)`
  - `Title (3)` ...

### 6.5 Dry-Run (Default: Online Validation ON)
- Simulate full batch without creating pages.
- Validate:
  - token is valid
  - parent page is accessible
  - planned duplicate title resolutions
  - conversion mode per file (blocks vs attachment fallback)
- Display warnings/errors per file before actual run.

### 6.6 Upload Execution
- Create one child page per file under selected parent.
- Append converted blocks when conversion succeeds.
- Attach original file when conversion not feasible.
- Show live progress and per-file result.
- Continue batch on per-file failure; report failures at end.

### 6.7 Rate Limits and Reliability
- Respect Notion request limits with queue + retry/backoff.
- Honor `Retry-After` for `429` responses.
- Chunk block appends and table row creation to API limits.

## 7) UX Requirements
- Main window sections:
  - Credentials (token input, save to keychain, test connection)
  - Parent selector (search + paste URL/ID)
  - Drag/drop zone + file list
  - Dry-run results panel
  - Execution panel (progress bar + log view)
- Clear status labels: `Pending`, `Dry-run OK`, `Uploading`, `Success`, `Fallback`, `Failed`.
- Export run report (CSV/JSON) with per-file outcome.

## 8) Technical Architecture
- `ui/`: PyQt6 windows, dialogs, models, and workers.
- `notion_client/`: API wrapper (search, create page, append blocks, upload file).
- `parsers/`: markdown, fountain, txt, csv, docx/doc extractors.
- `planner/`: dry-run planning, duplicate-title resolution, validation.
- `executor/`: batch orchestration, retries, backoff, status updates.
- `storage/`: secure token storage adapter (keyring).
- `reporting/`: run summary export.

## 9) API Strategy
- Use Notion API version `2025-09-03`.
- Core endpoints:
  - Search parent pages
  - Create page under parent page
  - Append block children
  - File upload and file block attach

## 10) Milestones

### M1 - Project Skeleton
- Create app structure, dependency setup, PyQt6 shell.
- Implement credentials panel and keychain integration.

### M2 - Notion API Core
- Build authenticated client.
- Implement parent search and page creation.

### M3 - Parser Pipeline
- Implement markdown/txt/fountain conversion.
- Implement csv-to-table conversion with continuation splitting.
- Implement docx/doc extraction with fallback.

### M4 - Dry-Run + Validation
- Build planning engine with online checks enabled by default.
- Show duplicate title outcomes and fallback decisions.

### M5 - Batch Execution
- Add worker queue, retries, error handling, progress UI.
- Implement run report export.

### M6 - Packaging
- Build Windows `.exe` (priority).
- Prepare cross-platform packaging notes for macOS/Linux.

## 11) Acceptance Criteria (v1)
- User can drag/drop 60-100 mixed files and run dry-run successfully.
- User can choose parent via search or pasted URL/ID.
- App creates one child page per file with duplicate suffixing.
- `.md`, `.txt`, `.fountain` are converted into Notion blocks.
- `.csv` preserves full data via split tables/pages when required.
- `.docx/.doc` attempts text extraction, then fallback to attachment.
- Unsupported files attempt text-read first, else attachment fallback.
- Batch survives partial failures and completes with final report.
- Token never stored in plain text.

## 12) Risks and Mitigations
- Conversion fidelity mismatch vs Notion UI:
  - Mitigate with explicit supported markdown subset and fallback behavior.
- Legacy `.doc` extraction reliability:
  - Mitigate with best-effort extraction + automatic attachment fallback.
- Large CSV request volume:
  - Mitigate with chunking, continuation pages, and retry/backoff.

## 13) Next Implementation Step
- Start M1 by scaffolding project structure, dependency manifest, and PyQt6 main window with drag/drop + credentials + parent selector stubs.
