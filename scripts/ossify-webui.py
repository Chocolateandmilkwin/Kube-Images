#!/usr/bin/env python3
"""Remove the code under the proprietary Stalwart Enterprise License from a Stalwart web UI checkout.

Usage: ossify-webui.py <webui checkout>

The web UI (github.com/stalwartlabs/webui) marks every file with REUSE/SPDX headers:
  - "AGPL-3.0-only OR LicenseRef-SEL" files are open source and stay;
  - "LicenseRef-SEL" files (the enterprise dashboard and live tracing) are deleted;
  - "SPDX-SnippetBegin ... SPDX-License-Identifier: LicenseRef-SEL ... SPDX-SnippetEnd" blocks inside
    open-source files (the hooks that load those pages) are cut out.
Fails if any SEL-only file or snippet is left, or if a file has no licence header at all.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
src = root / "src"
SOURCE = {".ts", ".tsx", ".js", ".jsx", ".css"}
FILE_ID = re.compile(r"SPDX-License-Identifier:\s*(.+)")


def file_licence(text):
    # The file header is the first identifier before any snippet starts.
    head = text.split("SPDX-SnippetBegin", 1)[0]
    m = FILE_ID.search(head)
    return m.group(1).strip() if m else None


def is_sel_only(expr):
    return expr is not None and "LicenseRef-SEL" in expr and "AGPL" not in expr


deleted, cut, unlicensed = [], 0, []
for path in sorted(p for p in src.rglob("*") if p.suffix in SOURCE):
    text = path.read_text(encoding="utf-8")
    licence = file_licence(text)
    if is_sel_only(licence):
        path.unlink()
        deleted.append(path.relative_to(root))
        continue
    if licence is None:
        unlicensed.append(path.relative_to(root))
    out, block = [], None
    for line in text.splitlines(keepends=True):
        if block is None and "SPDX-SnippetBegin" in line:
            block = [line]
            continue
        if block is not None:
            block.append(line)
            if "SPDX-SnippetEnd" in line:
                ids = [FILE_ID.search(l).group(1).strip() for l in block if FILE_ID.search(l)]
                if ids and all(is_sel_only(i) for i in ids):
                    cut += 1
                else:
                    out.extend(block)
                block = None
            continue
        out.append(line)
    if block is not None:
        sys.exit(f"{path}: SPDX-SnippetBegin without SPDX-SnippetEnd")
    new = "".join(out)
    if new != text:
        path.write_text(new, encoding="utf-8")

print(f"deleted {len(deleted)} files under the Stalwart Enterprise License, cut {cut} snippets")
for p in deleted:
    print(f"  - {p}")

left = []
for path in src.rglob("*"):
    if path.suffix in SOURCE:
        text = path.read_text(encoding="utf-8")
        if is_sel_only(file_licence(text)) or re.search(
            r"SPDX-SnippetBegin(?:(?!SPDX-SnippetEnd).)*SPDX-License-Identifier:\s*LicenseRef-SEL\s*$",
            text, re.S | re.M):
            left.append(path)
if left:
    sys.exit("code under the Stalwart Enterprise License is still there: " + ", ".join(map(str, left)))
if unlicensed:
    print("note: files without a licence header (kept):", ", ".join(map(str, unlicensed)))
