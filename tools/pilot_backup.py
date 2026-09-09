import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup(database_url: str, storage_dir: Path, output_dir: Path, retention_days: int) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = output_dir / f"lims-backup-{stamp}.zip"
    with tempfile.TemporaryDirectory(prefix="lims-backup-") as temp_name:
        temp = Path(temp_name)
        dump = temp / "database.dump"
        subprocess.run(["pg_dump", "--format=custom", "--file", str(dump), database_url], check=True)
        files = []
        if storage_dir.exists():
            for source in storage_dir.rglob("*"):
                if source.is_file():
                    relative = Path("storage") / source.relative_to(storage_dir)
                    destination = temp / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)
                    files.append(relative)
        manifest = {"created_at": datetime.now(timezone.utc).isoformat(), "files": {str(path).replace("\\", "/"): sha256(temp / path) for path in [Path("database.dump"), *files]}}
        (temp / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for source in temp.rglob("*"):
                if source.is_file(): archive.write(source, source.relative_to(temp))
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    for old in output_dir.glob("lims-backup-*.zip"):
        if datetime.fromtimestamp(old.stat().st_mtime, timezone.utc) < cutoff: old.unlink()
    return target


def restore(archive_path: Path, database_url: str, storage_dir: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="lims-restore-") as temp_name:
        temp = Path(temp_name)
        with zipfile.ZipFile(archive_path) as archive:
            archive.extractall(temp)
        manifest = json.loads((temp / "manifest.json").read_text(encoding="utf-8"))
        for relative, expected in manifest["files"].items():
            source = temp / relative
            if not source.is_file() or sha256(source) != expected: raise RuntimeError(f"Hash inválido: {relative}")
        subprocess.run(["pg_restore", "--clean", "--if-exists", "--exit-on-error", "--single-transaction", "--dbname", database_url, str(temp / "database.dump")], check=True)
        restored_storage = temp / "storage"
        if restored_storage.exists():
            storage_dir.mkdir(parents=True, exist_ok=True)
            for source in restored_storage.rglob("*"):
                if source.is_file():
                    destination = storage_dir / source.relative_to(restored_storage)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--output-dir", default="backups")
    create.add_argument("--storage-dir", default="data/reports")
    create.add_argument("--retention-days", type=int, default=14)
    recover = sub.add_parser("restore")
    recover.add_argument("archive")
    recover.add_argument("--storage-dir", default="data/reports")
    recover.add_argument("--confirm", required=True, choices=["RESTORE_DATABASE"])
    args = parser.parse_args()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url or not database_url.startswith(("postgres://", "postgresql://")): raise SystemExit("DATABASE_URL de PostgreSQL requerida")
    if args.command == "create": print(backup(database_url, Path(args.storage_dir), Path(args.output_dir), args.retention_days))
    else: restore(Path(args.archive).resolve(), database_url, Path(args.storage_dir).resolve())


if __name__ == "__main__": main()
