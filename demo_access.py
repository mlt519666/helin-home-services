"""Local-only, never mounted as HTTP routes. No plaintext passwords stored."""

import os, html, secrets
from pathlib import Path
import access, domain


def session_for(actor):
    assert domain.DEMO
    with domain.session() as c:
        return access.issue(c, actor)["token"]


def credentials(actor):
    return dict(
        kind="worker" if actor.isdigit() else actor,
        username="demo_" + actor,
        password=os.environ["HELIN_QA_PASSWORD"],
    )


def provision(test=False):
    assert domain.DEMO
    rows = []
    with domain.session() as c:
        for ident in ["user", "1", "2", "3", "4", "5", "lead", "admin"]:
            row = domain.get(c, "SELECT * FROM accounts WHERE id=?", ident)
            if not row or domain.get(
                c, "SELECT actor FROM credentials WHERE actor=?", ident
            ):
                continue
            secret = secrets.token_urlsafe(32)
            access.invite(c, ident, secret)
            if test:
                d = credentials(ident)
                salt = secrets.token_bytes(16)
                access.register(
                    c,
                    d | dict(secret=secret),
                    d["username"],
                    salt,
                    access.derive(d["password"], salt),
                )
            else:
                link = "http://127.0.0.1:8795/#" + row["kind"] + ":" + secret
                rows.append(
                    '<a href="'
                    + link
                    + '">'
                    + html.escape(row["name"])
                    + " · 设置账号</a>"
                )
    if not test:
        page = (
            '<meta charset="utf-8"><title>禾邻 · 本机激活</title><style>body{margin:8% auto;width:min(90%,600px);font:16px/1.7 Microsoft YaHei;color:#133e36}a{display:block;margin:10px 0;padding:12px 20px;background:#e4f4ed;color:#12604c;border-radius:12px;text-decoration:none}</style><h1>首次设置演示账号</h1><p>选择身份后自行设置用户名和密码。每个链接只能使用一次，24 小时内有效。请勿转发此文件。</p>'
            + ("".join(rows) or "均已激活，请直接登录。")
        )
        Path("activate-local.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    domain.setup()
    provision()
