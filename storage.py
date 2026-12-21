import os
import shutil
import time
from pathlib import Path


CACHE = Path(__file__).resolve().with_name('cache')
LIMIT = int(os.getenv('YEB_CACHE_LIMIT', str(10 * 1024**3)))


def folder(job_id):
    path = CACHE / 'isler' / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def remove(job_id):
    shutil.rmtree(CACHE / 'isler' / job_id, ignore_errors=True)


def size_of(path):
    try:
        return sum(item.stat().st_size for item in path.rglob('*') if item.is_file())
    except OSError:
        return 0


def total_size(skip=()):
    root = CACHE / 'isler'
    if not root.exists():
        return 0
    return sum(
        size_of(item)
        for item in root.iterdir()
        if item.is_dir() and item.name not in skip
    )


def enforce(skip=()):
    """Delete the oldest finished jobs until the cache is under the limit."""
    root = CACHE / 'isler'
    if not root.exists():
        return []
    folders = [
        item for item in root.iterdir()
        if item.is_dir() and item.name not in skip
    ]
    if not folders:
        return []
    usage = sum(size_of(item) for item in folders)
    if usage <= LIMIT:
        return []
    folders.sort(key=lambda item: item.stat().st_mtime if item.exists() else 0)
    removed = []
    for item in folders:
        if usage <= LIMIT:
            break
        freed = size_of(item)
        shutil.rmtree(item, ignore_errors=True)
        usage -= freed
        removed.append(item.name)
    return removed


def touch(job_id):
    path = CACHE / 'isler' / job_id
    if path.exists():
        try:
            os.utime(path, (time.time(), time.time()))
        except OSError:
            pass
