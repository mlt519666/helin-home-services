"""Offline backup and verification. Refuses existing targets."""

from pathlib import Path
import argparse, sqlite3
from contextlib import closing


def backup(source, target):
    source, target = Path(source), Path(target)
    if not source.is_file():
        raise FileNotFoundError(source)
    with target.open("xb"):
        pass
    with (
        closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as a,
        closing(sqlite3.connect(target)) as b,
    ):
        a.backup(b)
        b.execute("DELETE FROM sessions")
        b.execute("DELETE FROM invitations")
        b.execute("UPDATE accounts SET secret=NULL WHERE secret IS NOT NULL")
        b.execute("DELETE FROM parts")
        if b.execute("SELECT name FROM sqlite_master WHERE name='notices'").fetchone():
            b.execute("DELETE FROM notices")
        b.commit()
        if (
            b.execute("pragma integrity_check").fetchone()[0] != "ok"
            or b.execute("pragma foreign_key_check").fetchone()
        ):
            raise ValueError("integrity check failed")
        for sql in [
            "select count(*) from orders",
            "select count(*),sum(cents) from ledger",
            "select count(*),sum(length(content)) from media",
        ]:
            if a.execute(sql).fetchone() != b.execute(sql).fetchone():
                raise ValueError("backup mismatch")
        print("backup verified, sessions excluded")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    backup(args.source.resolve(), args.target)
