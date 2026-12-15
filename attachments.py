"""Bounded, versioned upload parts with idempotent assembly and basic structural checks."""

from domain import *
import base64, zlib


def inspect(raw):
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        p = 8
        types = []
        while p + 12 <= len(raw):
            n = int.from_bytes(raw[p : p + 4], "big")
            key = raw[p + 4 : p + 8]
            end = p + 8 + n
            check(
                end + 4 <= len(raw)
                and zlib.crc32(raw[p + 4 : end])
                == int.from_bytes(raw[end : end + 4], "big"),
                "图片损坏",
            )
            types.append(key)
            if key == b"IEND":
                break
            p = end + 4
        check(
            types
            and types[0] == b"IHDR"
            and b"IDAT" in types
            and types[-1] == b"IEND"
            and end + 4 == len(raw),
            "图片结构错误",
        )
        check(
            0
            < int.from_bytes(raw[16:20], "big") * int.from_bytes(raw[20:24], "big")
            <= 50000000,
            "图片尺寸过大",
        )
        return "image/png"
    if (
        raw.startswith(b"\xff\xd8\xff")
        and raw.endswith(b"\xff\xd9")
        and b"\xff\xda" in raw
    ):
        return "image/jpeg"
    if raw[4:8] == b"ftyp":
        p = 0
        types = set()
        while p + 8 <= len(raw):
            n = int.from_bytes(raw[p : p + 4], "big") or len(raw) - p
            check(8 <= n <= len(raw) - p, "视频结构错误")
            types.add(raw[p + 4 : p + 8])
            p += n
        check(p == len(raw) and {b"moov", b"mdat"} <= types, "视频缺少必要数据")
        return "video/mp4"
    raise Reject("请选择有效的 JPG / PNG / MP4 文件")


def part(c, a, o, d):
    key = string(d.get("key"), 120)
    args = (a["id"], o["id"], o["rev"], key)
    c.execute("DELETE FROM parts WHERE at<?", (now() - 86400,))
    prev = get(
        c,
        "SELECT file FROM assembled WHERE actor=? AND oid=? AND rev=? AND nonce=?",
        *args,
    )
    if prev:
        return dict(id=prev["file"], complete=True)
    total = number(d.get("total"), 1, 100)
    index = number(d.get("index"), 0, total - 1)
    raw = base64.b64decode(d.get("base64", ""), validate=True)
    check(0 < len(raw) <= 524288, "分片太大")
    old = get(
        c,
        "SELECT * FROM parts WHERE actor=? AND oid=? AND rev=? AND nonce=? AND idx=?",
        *args,
        index,
    )
    if old:
        check(old["content"] == raw and total == old["total"], "重复片段不一致", 409)
    else:
        check(
            get(
                c,
                "SELECT coalesce(sum(length(content)),0) n FROM parts WHERE actor=?",
                a["id"],
            )["n"]
            + len(raw)
            <= 104857600,
            "临时空间不足",
        )
        c.execute(
            "INSERT INTO parts VALUES(?,?,?,?,?,?,?,?)",
            (*args, index, total, raw, now()),
        )
    r = get(
        c,
        "SELECT count(*) n,min(total) lo,max(total) hi FROM parts WHERE actor=? AND oid=? AND rev=? AND nonce=?",
        *args,
    )
    check(r["lo"] == r["hi"] == total, "总片数变化", 409)
    if r["n"] < total:
        return dict(complete=False, count=r["n"])
    return b"".join(
        x[0]
        for x in c.execute(
            "SELECT content FROM parts WHERE actor=? AND oid=? AND rev=? AND nonce=? ORDER BY idx",
            args,
        )
    )


def finish(c, a, o, d, i):
    args = (a["id"], o["id"], o["rev"], d["key"])
    c.execute("DELETE FROM parts WHERE actor=? AND oid=? AND rev=? AND nonce=?", args)
    c.execute("INSERT INTO assembled VALUES(?,?,?,?,?)", (*args, i))
