## Notion Batch Importer

M1 scaffold for a PyQt6 desktop app that batch-imports local files into Notion.

### Run (uv)

```bash
UV_CACHE_DIR=/tmp/uv-cache /home/perezbalen/.local/bin/uv run notion-batch-importer
```

### Current M1 Scope

- PyQt6 GUI shell:
- Credentials section (save/load token to keychain, test connection stub)
- Parent page selection (search stub + manual URL/ID input)
- Drag-and-drop multi-file queue
- Dry-run panel placeholder
- Execution panel placeholder

### Dependencies

- `PyQt6`
- `notion-client`
- `keyring`
- `markdown-it-py`
- `python-docx`
- `pandas`
