# Notion Batch Importer Workflow

This document explains how to set up and run the app end-to-end.

## 1. Prerequisites

- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/)
- A Notion workspace where you can create integrations and share pages

## 2. Project Setup

From the project root (`Notion_Importer`):

```bash
uv sync
```

Run the app:

```bash
uv run notion-batch-importer
```

## 3. Create a Notion Token (Internal Integration)

Use an **internal integration** because this app is for your own workspace.

Primary docs:
- Authorization guide: <https://developers.notion.com/guides/get-started/authorization>
- Create integration guide: <https://developers.notion.com/docs/create-a-notion-integration>
- Authentication reference: <https://developers.notion.com/reference/authentication>

Direct Notion config page:
- New internal integration form: <https://www.notion.so/profile/integrations/internal/form/new-integration>

Steps:
1. Open the integration form URL above.
2. Create an internal integration in your workspace.
3. Copy the integration secret token (API key).
4. In the app, paste token into `Notion Token`.
5. Click `Save Token` (stored in OS keychain).
6. Click `Test Connection`.

Notes:
- Keep token private (do not commit to git).
- If token input is empty and you click `Save Token`, the app opens docs and setup links automatically.

## 4. Configure Notion Page Access (Required)

Your integration can only access pages shared with it.

Do this in Notion:
1. Open the parent page where child pages should be created.
2. Use `Add connections` / `Connect to`.
3. Select your integration.

Useful docs:
- Authorization + sharing behavior: <https://developers.notion.com/guides/get-started/authorization>

## 5. Parent Page Selection in App

You have two options:

1. Search:
- Enter text in `Search`.
- Click `Search`.
- Select a result from the list.

2. Manual:
- Paste full Notion page URL or page ID in `Manual`.
- Click `Use Manual ID/URL`.

## 6. Create a Test Child Page

Before batch uploads, validate create permissions:
1. Select a parent page.
2. Optionally enter a title in `Optional test child page title`.
3. Click `Create Test Child Page`.
4. Confirm page appears in Notion.

If this fails, usually one of:
- Token invalid
- Parent page not shared with integration
- Insufficient integration capabilities

## 7. Add Files

Use either:
- Drag and drop files onto the drop zone, or
- `Add Files` button

Queue supports mixed file types (including `.md`, `.txt`, `.fountain`, `.csv`, `.docx`, `.doc`, and others).

## 8. Run Dry-Run (Recommended Every Batch)

Click `Run Dry-Run (Online Validation)`.

Dry-run performs:
1. Online auth validation
2. Parent page validation
3. Existing child-title scan under parent
4. Duplicate title resolution (`(2)`, `(3)`, ...)
5. Per-file conversion planning:
- blocks conversion
- attachment fallback
- continuation pages for large CSV

After dry-run:
- Queue `Planned Action` and `Status` are updated.
- Dry-run panel shows per-file details and warnings/errors.

## 9. Start Upload

Click `Start Upload`.

Execution behavior:
1. Runs in background worker thread.
2. Shows progress and per-file logs.
3. Creates one child page per file.
4. Converts supported text/doc content to blocks.
5. Falls back to source-file attachment when needed.
6. Continues processing even if some files fail.
7. Applies retry/backoff on transient API errors and rate limits.

## 10. Reports

Each run writes reports to:

- `reports/notion_import_report_YYYYMMDD_HHMMSS.json`
- `reports/notion_import_report_YYYYMMDD_HHMMSS.csv`

Reports include:
- Success/failure counts
- Per-file status
- Target page IDs/URLs
- Warnings/errors

## 11. Update Workflow

If this folder is a git repo:

```bash
git pull
uv sync
uv run notion-batch-importer
```

If this folder is not a git repo:
1. Replace files with the new project version.
2. Run `uv sync`.
3. Run `uv run notion-batch-importer`.

## 12. Common Troubleshooting

### Token issues
- Re-test with `Test Connection`.
- Recreate token if revoked.
- Ensure correct workspace integration is used.

### Parent page not found
- Make sure page is shared with integration.
- Use manual URL/ID mode to validate exact page.

### Dry-run fails
- Read error in dry-run panel.
- Resolve token/share/access issues before upload.

### Some files fail, others succeed
- Expected behavior; batch continues by design.
- Check execution log and generated CSV/JSON report.

### CSV creates continuation pages
- Expected for large CSV files; full content is preserved by splitting across pages.

## 13. Relevant Notion API References

- Search: <https://developers.notion.com/reference/post-search>
- Create page: <https://developers.notion.com/reference/post-page>
- Append block children: <https://developers.notion.com/reference/patch-block-children>
- Request limits: <https://developers.notion.com/reference/request-limits>
- Files and media overview: <https://developers.notion.com/guides/data-apis/working-with-files-and-media>
- File upload reference: <https://developers.notion.com/reference/file-upload>
- Uploading files guide: <https://developers.notion.com/guides/data-apis/uploading-small-files>
