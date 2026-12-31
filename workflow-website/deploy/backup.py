#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sqlite3
import tarfile
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="备份渡稿 SQLite 数据库、稿件文件和 Skill 运行目录")
    parser.add_argument("--data", default="/opt/dugao/data")
    parser.add_argument("--out", default="/opt/dugao/backups")
    args = parser.parse_args()

    data_dir = Path(args.data)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    db_path = data_dir / "dugao.sqlite3"
    snapshot = out_dir / f"dugao-db-{stamp}.sqlite3"

    if db_path.exists():
        source = sqlite3.connect(str(db_path))
        target = sqlite3.connect(str(snapshot))
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        snapshot.chmod(0o600)

    archive = out_dir / f"dugao-full-{stamp}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        if snapshot.exists():
            tar.add(snapshot, arcname=f"db/{snapshot.name}")
        files_dir = data_dir / "files"
        if files_dir.exists():
            tar.add(files_dir, arcname="files")
        runs_dir = data_dir / "skill-runs"
        if runs_dir.exists():
            tar.add(runs_dir, arcname="skill-runs")
    archive.chmod(0o600)
    snapshot.unlink(missing_ok=True)

    backups = sorted(out_dir.glob("dugao-full-*.tar.gz"))
    for old in backups[:-14]:
        old.unlink()
    print(archive)


if __name__ == "__main__":
    main()
