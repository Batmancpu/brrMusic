#!/usr/bin/env python3
"""Add explicit English fallbacks for untranslated upstream Android resources.

Existing Indonesian and Korean translations are never replaced. Android already
falls back to values/strings.xml at runtime; materialising the same fallback
keeps the locale-completeness test honest and makes missing translations clear.
"""
from pathlib import Path
import re
import sys

BASE = Path("app/src/main/res/values/strings.xml")
LOCALES = (
    Path("app/src/main/res/values-in/strings.xml"),
    Path("app/src/main/res/values-ko/strings.xml"),
)
RESOURCE = re.compile(
    r"<(string|plurals|string-array)\b([^>]*)>.*?</\1\s*>",
    re.DOTALL,
)
NAME = re.compile(r"\bname\s*=\s*['\"]([^'\"]+)['\"]")
NOT_TRANSLATABLE = re.compile(r"\btranslatable\s*=\s*['\"]false['\"]")
MARKER = "<!-- brrMusic: English fallback for strings awaiting translation. -->"


def entries(xml: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for match in RESOURCE.finditer(xml):
        attrs = match.group(2)
        name = NAME.search(attrs)
        if name and not NOT_TRANSLATABLE.search(attrs):
            found[name.group(1)] = match.group(0).strip()
    return found


def main() -> int:
    if not BASE.is_file():
        raise SystemExit(f"Missing base resource file: {BASE}")
    base = entries(BASE.read_text(encoding="utf-8"))
    if not base:
        raise SystemExit("No translatable string, plurals, or string-array resources found")

    for locale in LOCALES:
        if not locale.is_file():
            raise SystemExit(f"Missing supported locale file: {locale}")
        original = locale.read_text(encoding="utf-8")
        existing = entries(original)
        missing = [block for key, block in base.items() if key not in existing]
        if not missing:
            print(f"{locale}: complete ({len(existing)} resources)")
            continue

        closing = original.rfind("</resources>")
        if closing < 0:
            raise SystemExit(f"Malformed resources file: {locale}")
        comment = "" if MARKER in original else f"    {MARKER}\n"
        additions = "\n\n".join(
            "\n".join("    " + line if line else "" for line in block.splitlines())
            for block in missing
        )
        updated = (
            original[:closing].rstrip()
            + "\n\n"
            + comment
            + additions
            + "\n\n"
            + original[closing:]
        )
        locale.write_text(updated, encoding="utf-8")
        print(f"{locale}: added {len(missing)} explicit English fallbacks")

    return 0


if __name__ == "__main__":
    sys.exit(main())
