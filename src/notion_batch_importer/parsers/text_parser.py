from __future__ import annotations

from pathlib import Path

DEFAULT_TEXT_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


def _is_probably_text(decoded: str) -> bool:
    if not decoded:
        return True

    if "\x00" in decoded:
        return False

    allowed_control_chars = {"\n", "\r", "\t"}
    printable_count = 0
    for char in decoded:
        if char.isprintable() or char in allowed_control_chars:
            printable_count += 1

    ratio = printable_count / len(decoded)
    return ratio >= 0.85


def read_text_file(path: Path, encodings: tuple[str, ...] = DEFAULT_TEXT_ENCODINGS) -> tuple[str, str]:
    decode_errors: list[str] = []
    for encoding in encodings:
        try:
            text = path.read_text(encoding=encoding)
        except UnicodeDecodeError as exc:
            decode_errors.append(f"{encoding}: {exc}")
            continue

        if _is_probably_text(text):
            return text, encoding

    attempted = ", ".join(encodings)
    raise UnicodeDecodeError("text", b"", 0, 1, f"Failed to decode as text using encodings: {attempted}")

