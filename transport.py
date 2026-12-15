"""Bounded loopback HTTP transport and same-origin browser sessions."""

from http.server import ThreadingHTTPServer as Base
from http.cookies import SimpleCookie
from collections import OrderedDict
from threading import BoundedSemaphore, Lock
from time import monotonic
import os
from domain import check, Reject

secure = os.getenv("HELIN_SECURE_COOKIE") == "1"
cookie_name = "__Host-helin" if secure else "helin"


def browser_session(headers):
    jar = SimpleCookie()
    jar.load(headers.get("Cookie", ""))
    return jar[cookie_name].value if cookie_name in jar else ""


def cookie(value, remember=False):
    return (
        f"{cookie_name}={value}; Path=/; HttpOnly; SameSite=Strict;"
        + (" Max-Age=0" if not value else " Max-Age=2592000" if remember else "")
        + ("; Secure" if secure else "")
    )


class ThreadingHTTPServer(Base):
    request_queue_size = 256

    def __init__(self, *args, **kwargs):
        self.limit = BoundedSemaphore(64)
        self.media_slots = BoundedSemaphore(3)
        self.rates = OrderedDict()
        self.lock = Lock()
        super().__init__(*args, **kwargs)

    def process_request(self, request, address):
        if not self.limit.acquire(blocking=False):
            try:
                request.sendall(
                    b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nRetry-After: 2\r\nConnection: close\r\n\r\n"
                )
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.limit.release()
            raise

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            self.limit.release()

    def throttle(self, key, burst, seconds):
        with self.lock:
            stamp = monotonic()
            balance, last = self.rates.pop(key, (burst, stamp))
            balance = min(burst, balance + (stamp - last) * burst / seconds)
            self.rates[key] = (max(0, balance - 1), stamp)
            if len(self.rates) > 8192:
                self.rates.popitem(last=False)
            check(balance >= 1, "请求频繁，请稍后再试", 429)

    def origin(self, headers):
        host = headers.get("Host", "")
        origin = headers.get("Origin")
        allowed = os.getenv("HELIN_ORIGIN", "").rstrip("/")
        local = {f"127.0.0.1:{self.server_port}", f"localhost:{self.server_port}"}
        check(
            host in local
            or (allowed.startswith("https://") and "https://" + host == allowed),
            "请求地址无效",
            403,
        )
        if origin:
            check(
                origin == ("http://" + host if host in local else allowed)
                or (allowed and origin == allowed)
                or origin == "https://servicewechat.com",
                "来源不允许",
                403,
            )
        check(
            headers.get("Sec-Fetch-Site") != "cross-site"
            or headers.get("Sec-Fetch-Mode") == "navigate",
            "请在本站访问",
            403,
        )
