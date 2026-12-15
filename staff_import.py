"""Offline private staff import. Preview by default. Activation via platform account management."""

import csv, argparse
import domain, operations


def ingest(c, source, apply=False):
    domain.check(
        not c.execute("select demo from profile where id=1").fetchone()[0],
        "只允许独立私有库",
    )
    c.execute("BEGIN IMMEDIATE")
    try:
        admin = domain.get(
            c, "SELECT id,kind,team FROM accounts WHERE id='admin' and active"
        )
        domain.check(admin, "管理员不存在")
        reader = csv.DictReader(source)
        domain.check(
            reader.fieldnames
            == ["external_id", "name", "city", "team", "kind", "skills", "years"],
            "请核对模板表头",
        )
        created = skipped = 0
        seen = set()
        for index, row in enumerate(reader, 2):
            ext = domain.string(row.pop("external_id"), 64)
            domain.check(ext not in seen, f"第 {index} 行编号重复")
            seen.add(ext)
            if domain.get(
                c, "select worker from staff_imports where external_id=?", ext
            ):
                skipped += 1
                continue
            domain.check(
                None not in row
                and domain.get(
                    c, "select live from cities where name=? and live", row["city"]
                ),
                f"第 {index} 行字段或城市不正确",
            )
            row["years"] = int(row["years"])
            row["skills"] = domain.string(row["skills"]).replace("、", ",")
            wid = operations.manage(c, admin, "invite", row)["id"]
            c.execute("insert into staff_imports values(?,?)", (ext, wid))
            c.execute("DELETE FROM invitations WHERE actor=?", (str(wid),))
            c.execute("UPDATE accounts SET secret=NULL WHERE id=?", (str(wid),))
            created += 1
        if apply:
            c.commit()
        return dict(created=created, skipped=skipped, applied=apply)
    finally:
        c.rollback()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    domain.check(not domain.DEMO, "请使用私有模式")
    domain.setup()
    with domain.session() as c, open(args.csv, encoding="utf-8-sig", newline="") as f:
        print(ingest(c, f, args.apply))
