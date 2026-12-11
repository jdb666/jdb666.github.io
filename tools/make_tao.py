#!/usr/bin/env python3
"""Rebuild the Dao section from the two versions of the skill:
dao/maitre-taoiste/SKILL.md (French) and en/dao/daoist-master/SKILL.md (English).

For each, writes the zip next to the folder (the skill folder, as Claude expects it for
upload: maitre-taoiste/SKILL.md inside, or daoist-master/SKILL.md) and refreshes the copy
of the file shown in dao/index.html or en/dao/index.html. Run it after editing either file:

    python3 tools/make_tao.py
"""

import html
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = [("maitre-taoiste", ROOT / "dao"), ("daoist-master", ROOT / "en" / "dao")]
STAMP = (2026, 11, 27, 0, 0, 0)  # fixed date: the archive only changes when the file does


def build(name, folder):
    skill, zip_path, page_path = folder / name / "SKILL.md", folder / f"{name}.zip", folder / "index.html"
    text = skill.read_text(encoding="utf-8")

    with zipfile.ZipFile(zip_path, "w") as z:
        entry = zipfile.ZipInfo(f"{name}/", date_time=STAMP)
        entry.external_attr = (0o40755 << 16) | 0x10
        z.writestr(entry, "")
        entry = zipfile.ZipInfo(f"{name}/SKILL.md", date_time=STAMP)
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o100644 << 16
        z.writestr(entry, text)

    page = page_path.read_text(encoding="utf-8")
    body = html.escape(text.rstrip("\n"), quote=False)
    page, n = re.subn(r'(<pre class="file"[^>]*><code>)[\s\S]*?(</code></pre>)',
                      lambda m: m.group(1) + body + m.group(2), page)
    if n != 1:
        raise SystemExit(f'{page_path.relative_to(ROOT)}: expected one <pre class="file"><code> block')
    page_path.write_text(page, encoding="utf-8")
    print(f"wrote {zip_path.relative_to(ROOT)} and refreshed {page_path.relative_to(ROOT)}")


def main():
    for name, folder in SKILLS:
        build(name, folder)


if __name__ == "__main__":
    main()
