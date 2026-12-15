"""Password authentication and one-use enrolment, independent of the HTTP adapter."""

import hashlib, hmac, re, secrets, threading, unicodedata
from domain import check, Reject, get, log, now, sha, string

PATHS = {"user": "/customer", "worker": "/worker", "lead": "/agency", "admin": "/admin"}
hash_slots = threading.BoundedSemaphore(3)


def derive(password, salt):
    if not hash_slots.acquire(timeout=2):
        raise Reject("登录繁忙，请稍后重试", 429)
    try:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf8"), salt, 600000)
    finally:
        hash_slots.release()


def username(d):
    name = unicodedata.normalize("NFKC", string(d.get("username"), 48)).casefold()
    check(
        re.fullmatch(r"[\w.-]{3,32}", name), "用户名为 3 至 32 个字母、汉字、数字或 ._-"
    )
    return name


def auth_input(d):
    check(d.get("kind") in list(PATHS), "请选择登录身份")
    pw = d.get("password")
    check(
        isinstance(pw, str) and 6 <= len(pw) <= 128 and pw.strip(),
        "密码需 6 至 128 位，不能全为空白",
    )
    return username(d), pw


def invite(c, actor, code, hours=24):
    c.execute("UPDATE accounts SET secret=? WHERE id=?", (sha(code), actor))
    c.execute(
        "INSERT OR REPLACE INTO invitations VALUES(?,?)", (actor, now() + hours * 3600)
    )


def register(c, d, name, salt, digest):
    role = d["kind"]
    if role == "user" and not d.get("secret"):
        actor = secrets.token_hex(16)
        c.execute(
            "INSERT INTO accounts(id,name,kind,team) VALUES(?,?,'user','')",
            (actor, name),
        )
    else:
        row = get(
            c,
            "SELECT a.id FROM accounts a JOIN invitations i ON i.actor=a.id WHERE a.secret=? AND a.kind=? AND a.active AND i.expires>?",
            sha(string(d.get("secret", ""), 128, False)),
            role,
            now(),
        )
        check(row, "邀请无效、已使用或身份不匹配", 403)
        actor = row["id"]
        c.execute("DELETE FROM invitations WHERE actor=?", (actor,))
        c.execute("UPDATE accounts SET secret=NULL WHERE id=?", (actor,))
    check(
        not get(
            c, "SELECT actor FROM credentials WHERE actor=? OR username=?", actor, name
        ),
        "用户名或账号已绑定",
        409,
    )
    c.execute("INSERT INTO credentials VALUES(?,?,?,?)", (actor, name, salt, digest))
    log(c, actor, "注册", role)
    return {"registered": True}


def issue(c, actor, remember=False):
    row = get(c, "SELECT id,kind FROM accounts WHERE id=? AND active", actor)
    check(row, "登录失败，请检查账号、密码和身份", 403)
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sessions WHERE expires<=?", (now(),))
    c.execute(
        "INSERT INTO sessions VALUES(?,?,?)",
        (sha(token), actor, now() + (2592000 if remember else 28800)),
    )
    return dict(token=token, role=actor, kind=row["kind"], path=PATHS[row["kind"]])


def authenticate(c, op, d):
    name, pw = auth_input(d)
    if op == "register":
        salt = secrets.token_bytes(16)
        digest = derive(pw, salt)
        c.execute("BEGIN IMMEDIATE")
        return register(c, d, name, salt, digest)
    row = get(c, "SELECT * FROM credentials WHERE username=?", name)
    candidate = derive(pw, row.get("salt", bytes(16)))
    check(
        hmac.compare_digest(candidate, row.get("digest", bytes(32))) and row,
        "登录失败，请检查账号、密码和身份",
        403,
    )
    c.execute("BEGIN IMMEDIATE")
    active = get(
        c,
        "SELECT a.id FROM credentials r JOIN accounts a ON a.id=r.actor WHERE r.username=? AND r.digest=? AND a.kind=? AND a.active",
        name,
        candidate,
        d["kind"],
    )
    check(active, "登录失败，请检查账号、密码和身份", 403)
    return issue(c, active["id"], d.get("remember") is True)


def change_password(c, actor, old, new):
    row = get(c, "SELECT * FROM credentials WHERE actor=?", actor)
    check(row and isinstance(old, str) and len(old) <= 128, "请先绑定用户名", 403)
    auth_input(dict(username=row["username"], kind="user", password=new))
    check(
        old != new and hmac.compare_digest(derive(old, row["salt"]), row["digest"]),
        "原密码错误或新密码相同",
        403,
    )
    salt = secrets.token_bytes(16)
    hashed = derive(new, salt)
    c.execute("BEGIN IMMEDIATE")
    check(
        c.execute(
            "UPDATE credentials SET salt=?,digest=? WHERE actor=? AND digest=?",
            (salt, hashed, actor, row["digest"]),
        ).rowcount,
        "登录已失效",
        401,
    )
    c.execute("DELETE FROM sessions WHERE account=?", (actor,))
    log(c, actor, "修改密码", "全部会话撤销")
    return {}
