#!/usr/bin/env python3
"""Hardlink byte-identical source files, preserving every path and all content."""
import hashlib
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
roots = [p for p in ROOT.iterdir() if p.is_dir() and not p.name.startswith('.')]
files = []
for base in roots:
    for p in base.rglob('*'):
        if not p.is_file() or p.is_symlink():
            continue
        if '2. Источники' not in p.parts:
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_size >= 4096:
            files.append((st.st_size, p))
by_size = defaultdict(list)
for size, p in files:
    by_size[size].append(p)

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

seen = {}
freed = 0
links = 0
log = []
for size, paths in sorted(by_size.items()):
    if len(paths) < 2:
        continue
    for p in sorted(paths, key=lambda x: (len(str(x)), str(x))):
        try:
            d = digest(p)
        except OSError:
            continue
        key = (size, d)
        if key not in seen:
            seen[key] = p
            continue
        canonical = seen[key]
        try:
            if os.stat(canonical).st_ino == os.stat(p).st_ino and os.stat(canonical).st_dev == os.stat(p).st_dev:
                continue
            os.unlink(p)
            os.link(canonical, p)
            freed += size
            links += 1
            log.append(f'{p}\t{canonical}')
        except OSError as e:
            print('SKIP', p, e)
(ROOT / '.work/deduplication.tsv').write_text('\n'.join(log) + ('\n' if log else ''))
print(f'hardlinked={links} freed={freed} bytes ({freed/2**30:.2f} GiB)')
