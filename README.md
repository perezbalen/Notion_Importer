## Notion Batch Importer

M3 scaffold for a PyQt6 desktop app that batch-imports local files into Notion.

### Run (uv)

```bash
uv run notion-batch-importer
```

### Current Scope (M3)

- Credentials section (save/load token to keychain, live Notion connection test)
- Parent page selection (live search + manual URL/ID resolve)
- Test child page creation under selected parent
- Drag-and-drop multi-file queue
- Dry-run with online Notion validation + parser-based per-file planning
- `.md` / `.txt` -> markdown-like blocks
- `.fountain` -> markdown conversion then blocks
- `.csv` -> Notion table blocks with continuation-page splitting
- `.docx` -> text extraction + block conversion
- `.doc` -> best-effort text extraction + fallback handling
- Unsupported extensions -> text decode attempt, otherwise attachment fallback
- Execution panel placeholder

### Dependencies

- `PyQt6`
- `notion-client`
- `keyring`
- `markdown-it-py`
- `python-docx`
- `pandas`
