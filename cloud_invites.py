"""Run locally once per invitation rotation. Commit only the non-secret hashes."""

from pathlib import Path
import secrets, tempfile, html
import domain, market


def generate():
    with tempfile.TemporaryDirectory() as tmp:
        domain.DB = tmp + "/empty.db"
        domain.setup()
        with domain.session() as db:
            market.expand(db)
            rows = domain.many(
                db,
                "SELECT a.id,a.name,a.kind,w.city,w.kind mode FROM accounts a LEFT JOIN workers w ON a.id=cast(w.id AS text) ORDER BY a.kind='worker',w.id",
            )
    links = []
    verifiers = []
    for row in rows:
        code = secrets.token_urlsafe(32)
        actor = row["id"]
        kind = row["kind"]
        title = html.escape(
            " · ".join(filter(None, [row["name"], row["mode"], row["city"], actor]))
        )
        links.append(
            f'<a target="_blank" rel="noreferrer" href="https://helin-home-services.onrender.com/#{kind}:{code}">{title}</a>'
        )
        verifiers.append(actor + " " + domain.sha(code))
    page = """<!doctype html><meta charset=utf-8><meta name=referrer content=no-referrer><title>禾邻云端 · 私人激活册</title>
    <style>body{max-width:730px;margin:6vh auto;padding:18px;color:#163c35;font:16px/1.75 system-ui}a{display:block;border:1px solid #cde3da;padding:11px 18px;margin:8px 0;color:#086550;border-radius:10px;text-decoration:none}a:hover{background:#def3e9}input{width:90%;padding:12px;font:inherit}</style>
    <h1>禾邻云端 · 私人激活册</h1><p>仅供持有人使用，勿转发本文件。点击指定账号设置用户名与独立测试密码。每个链接每个实例仅用一次，免费服务重启后需重新激活。若有多人体验，请仅分享对应的单条链接。</p>
    <input placeholder="搜索姓名、城市、编号或人员类型" oninput="for(const a of document.links)a.hidden=!a.textContent.includes(this.value.trim())"><style>a[hidden]{display:none}</style>"""
    with Path("activate-cloud.html").open("x", encoding="utf8") as out:
        out.write(page + "\n".join(links))
    Path("activation-hashes.txt").write_text(
        "\n".join(verifiers) + "\n", encoding="ascii"
    )
    print(len(rows), "invitations")


if __name__ == "__main__":
    generate()
