## Notion Batch Importer

M5 scaffold for a PyQt6 desktop app that batch-imports local files into Notion.

### Run (uv)

```bash
uv run notion-batch-importer
```

### Current Scope (M5)

- Credentials section (save/load token to keychain, live Notion connection test)
- Parent page selection (live search + manual URL/ID resolve)
- Test child page creation under selected parent
- Drag-and-drop multi-file queue
- Dry-run with online Notion validation + parser-based per-file planning
- Duplicate title planning with suffix strategy (`(2)`, `(3)`, ...)
- Existing child-page title scan under selected parent during dry-run
- `.md` / `.txt` -> markdown-like blocks
- `.fountain` -> markdown conversion then blocks
- `.csv` -> Notion table blocks with continuation-page splitting
- `.docx` -> text extraction + block conversion
- `.doc` -> best-effort text extraction + fallback handling
- Unsupported extensions -> text decode attempt, otherwise attachment fallback
- Background batch execution worker with per-file progress and logs
- Retry/backoff for transient Notion API failures and rate limiting
- Automatic run report export to `reports/` as JSON + CSV

### Dependencies

- `PyQt6`
- `notion-client`
- `keyring`
- `markdown-it-py`
- `python-docx`
- `pandas`
