#!/usr/bin/env python3
"""Rebuild the tao section from tao/maitre-taoiste/SKILL.md.

Writes tao/maitre-taoiste.zip (the skill folder, as Claude expects it for upload:
maitre-taoiste/SKILL.md inside) and refreshes the copy of the file shown in
tao/index.html. Run it after editing SKILL.md:

    python3 tools/make_tao.py
"""

import html
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "maitre-taoiste"
SKILL = ROOT / "tao" / NAME / "SKILL.md"
ZIP = ROOT / "tao" / f"{NAME}.zip"
PAGE = ROOT / "tao" / "index.html"
STAMP = (2026, 11, 27, 0, 0, 0)  # fixed date: the archive only changes when the file does


def main():
    text = SKILL.read_text(encoding="utf-8")

    with zipfile.ZipFile(ZIP, "w") as z:
        folder = zipfile.ZipInfo(f"{NAME}/", date_time=STAMP)
        folder.external_attr = (0o40755 << 16) | 0x10
        z.writestr(folder, "")
        entry = zipfile.ZipInfo(f"{NAME}/SKILL.md", date_time=STAMP)
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o100644 << 16
        z.writestr(entry, text)

    page = PAGE.read_text(encoding="utf-8")
    body = html.escape(text.rstrip("\n"), quote=False)
    page, n = re.subn(r'(<pre class="file"[^>]*><code>)[\s\S]*?(</code></pre>)',
                      lambda m: m.group(1) + body + m.group(2), page)
    if n != 1:
        raise SystemExit('tao/index.html: expected one <pre class="file"><code> block')
    PAGE.write_text(page, encoding="utf-8")
    print(f"wrote {ZIP.relative_to(ROOT)} and refreshed {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
