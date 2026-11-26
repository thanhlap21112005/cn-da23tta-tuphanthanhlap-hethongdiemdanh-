"""Copy the existing local SQLite records into the configured SQL Server database.

The destination must have been migrated with Alembic and be empty.  This guard
prevents an accidental merge or overwrite when the command is rerun.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from sqlalchemy import MetaData, create_engine, func, insert, select

from backend.app.database import Base, database_url, engine as destination_engine
import backend.app.models  # Register all mapped tables on Base.metadata.


TABLE_ORDER = (
    "lop_hoc",
    "mon_hoc",
    "sinh_vien",
    "buoi_hoc",
    "diem_danh",
    "khuon_mat",
    "nguoi_dung",
    "phien_dang_ky_khuon_mat",
    "anh_khuon_mat",
    "embedding_khuon_mat",
)


def copy_records(source_path: Path) -> dict[str, int]:
    if not database_url.startswith("mssql"):
        raise RuntimeError("DATABASE_URL must point to SQL Server before importing.")
    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    source_engine = create_engine(f"sqlite:///{source_path.as_posix()}")
    source_metadata = MetaData()
    source_metadata.reflect(bind=source_engine, only=list(TABLE_ORDER))
    destination_tables = Base.metadata.tables

    with destination_engine.connect() as destination:
        occupied = [
            name
            for name in TABLE_ORDER
            if destination.scalar(select(func.count()).select_from(destination_tables[name]))
        ]
    if occupied:
        raise RuntimeError(
            "Destination contains data; refusing to merge: " + ", ".join(occupied)
        )

    copied: dict[str, int] = {}
    with source_engine.connect() as source, destination_engine.begin() as destination:
        for name in TABLE_ORDER:
            rows = [dict(row) for row in source.execute(select(source_metadata.tables[name])).mappings()]
            if rows:
                destination.execute(insert(destination_tables[name]), rows)
            copied[name] = len(rows)
    return copied


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("backend/data/faceattendance.db"),
        help="Path to the source SQLite database.",
    )
    args = parser.parse_args()
    copied = copy_records(args.source.resolve())
    print("Copied " + ", ".join(f"{table}={count}" for table, count in copied.items()))


if __name__ == "__main__":
    main()
