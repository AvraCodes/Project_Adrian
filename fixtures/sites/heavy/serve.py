"""
"heavy" fixture site: a deliberately heavy shop, for the 1 GB memory proof (M9 plan, D3).

Big picture: real Indian D2C sites are tall, full of large product photos and videos, and
sometimes have a page whose script never stops. This small standard-library web server
imitates that, so we can run one real scan inside a 1 GB container (deploy/memtest/) and
see the worker's peak memory, without scanning anyone else's site. It is NOT part of
`make test` and plants no DPDP violations on purpose.

Pages (all linked from the home page, so discovery finds them):
- `/`             home with a cookie banner, 6 large hero images and a newsletter form;
- `/products/N`   16 product pages, each 20 000 px tall with 40 large images and a video;
- `/privacy`, `/contact`, `/about`   ordinary pages;
- `/frozen`       a page whose script loops forever (the browser must be replaced after it);
                  linked early in the header, so a 20-page scan (the pilot's limit) opens it.

Every image is `photo.jpg`: a 1200 x 1200, 315 KB JPEG that looks like a photo (soft colour
blobs and grain). It was generated on a canvas for this fixture (no real photograph, no one
else's rights), so screenshots compress the way real shop pages do. Each <img> has its own
URL, so Chromium fetches and decodes every copy. Video requests are counted and logged:
Adrian should never fetch them (M9 D2), so the count must stay 0.

Run: python fixtures/sites/heavy/serve.py --port 8080
"""

from __future__ import annotations

import argparse
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PRODUCT_PAGES = 16
IMAGES_PER_PRODUCT = 40
PHOTO = Path(__file__).with_name("photo.jpg")


def _layout(title: str, body: str) -> str:
    """Wrap page content in the shared header, footer and cookie banner."""
    nav = "".join(f"<a href='/products/{n}'>Product {n}</a> " for n in range(1, PRODUCT_PAGES + 1))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{title} | Heavy Shop</title></head>
<body style="margin:0;font:16px sans-serif">
<header><nav><a href="/">Home</a> <a href="/about">About</a> <a href="/frozen">Store locator</a> {nav}</nav></header>
<main>{body}</main>
<div id="cookie-banner" role="dialog">We use cookies. <button>Accept all</button>
<button>Reject all</button></div>
<footer><a href="/privacy">Privacy policy</a> <a href="/contact">Contact</a>
</footer>
</body></html>"""


def _images(count: int, prefix: str) -> str:
    """A grid of large photos; each has its own URL, so each is fetched and decoded."""
    return "".join(
        f"<img src='/img/photo.jpg?{prefix}-{index}' width='600' height='600' alt=''>"
        for index in range(count)
    )


def _page(path: str) -> str | None:
    """The HTML for one path, or None for an unknown page."""
    newsletter = "<form action='/subscribe' method='post'><input type='email' name='email'></form>"
    if path == "/":
        return _layout("Home", f"<h1>Heavy Shop</h1>{_images(6, 'home')}{newsletter}")
    if path.startswith("/products/") and path.removeprefix("/products/").isdigit():
        number = path.removeprefix("/products/")
        body = (
            f"<h1>Product {number}</h1><div style='height:20000px'>"
            f"<video src='/media/film-{number}.mp4' preload='auto' autoplay muted></video>"
            f"{_images(IMAGES_PER_PRODUCT, number)}<p>{'Hand-made and loved. ' * 200}</p></div>"
        )
        return _layout(f"Product {number}", body)
    if path == "/privacy":
        text = "We collect your name and email to deliver orders. " * 300
        return _layout("Privacy policy", f"<h1>Privacy policy</h1><p>{text}</p>")
    if path == "/contact":
        form = "<form method='post'><input name='name'><input type='email' name='email'></form>"
        return _layout("Contact", f"<h1>Contact us</h1>{form}")
    if path == "/about":
        return _layout("About", f"<h1>About us</h1><p>{'Our story. ' * 300}</p>")
    if path == "/frozen":
        loop = "<script>setTimeout(() => { while (true) {} }, 100);</script>"
        return _layout("Store locator", f"<h1>Find a store</h1>{loop}")
    return None


class HeavySiteHandler(BaseHTTPRequestHandler):
    """Serves the pages above, the shared photo, robots.txt, and counts video requests."""

    photo = b""
    video_requests = 0
    lock = threading.Lock()

    def do_GET(self) -> None:
        path = self.path.split("?", maxsplit=1)[0]
        if path == "/robots.txt":
            self._send(200, "text/plain", b"User-agent: *\nAllow: /\n")
        elif path == "/img/photo.jpg":
            self._send(200, "image/jpeg", self.photo)
        elif path.startswith("/media/"):
            # Adrian must never download video (M9 D2); log loudly if it ever does.
            with self.lock:
                HeavySiteHandler.video_requests += 1
                print(f"VIDEO REQUESTED ({HeavySiteHandler.video_requests}): {path}", flush=True)
            self._send(200, "video/mp4", b"\x00" * 1024)
        elif (html := _page(path)) is not None:
            self._send(200, "text/html; charset=utf-8", html.encode())
        else:
            self._send(404, "text/plain", b"not found")

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        """Quiet: only video requests are printed."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    options = parser.parse_args()
    HeavySiteHandler.photo = PHOTO.read_bytes()
    print(f"heavy fixture site on http://{options.host}:{options.port}/", flush=True)
    ThreadingHTTPServer((options.host, options.port), HeavySiteHandler).serve_forever()


if __name__ == "__main__":
    main()
