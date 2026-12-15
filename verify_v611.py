#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v611 홈페이지 실사용 검증 — 모바일 393×852 · PC 1280×800
   · 콘솔 error / pageerror 수집
   · 이미지 로드 실패(잘린 이미지) 검사
   · a[href] 전수 점검(http/https는 실제 요청, tel: 형식 검사, # 앵커는 대상 존재 확인)
   python3 verify_v611.py local|live
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import urllib.request

from playwright.sync_api import sync_playwright

BASE = "/workspace/work/naver-root-site"
OUT = "/workspace/shots/v611-home"
os.makedirs(OUT, exist_ok=True)

SECTIONS = ["rekkiapp", "new611", "features", "how", "service", "video", "pamphlet", "updates", "contact", "links"]


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=BASE)
    srv = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/index.html" % srv.server_address[1]


def probe(url):
    """실제 요청으로 링크 확인."""
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "Mozilla/5.0 rekka-verify"})
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.geturl()
    except Exception as e:  # noqa
        code = getattr(e, "code", None)
        return (code or "ERR:%s" % type(e).__name__), ""


def run(url, tag, width, height):
    logs, errors, bad_imgs, links = [], [], [], []
    with sync_playwright() as p:
        b = p.chromium.launch(env={**os.environ, "LD_LIBRARY_PATH": "/workspace/.cache/chlibs/usr/lib/x86_64-linux-gnu"})
        pg = b.new_page(viewport={"width": width, "height": height}, device_scale_factor=2 if width < 500 else 1,
                        locale="ko-KR", user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1" if width < 500 else None))
        pg.on("console", lambda m: logs.append((m.type, m.text)) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url, wait_until="load", timeout=60000)
        pg.wait_for_timeout(1200)
        # lazy 이미지까지 모두 로드
        pg.evaluate("""async () => {
          Array.from(document.images).forEach(i => { i.loading = 'eager'; });
          for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); }
          window.scrollTo(0, 0);
          const imgs = Array.from(document.images);
          await Promise.all(imgs.map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 4000); })));
        }""")
        pg.wait_for_timeout(900)

        bad_imgs = pg.evaluate("""() => Array.from(document.images)
            .filter(i => !i.complete || i.naturalWidth === 0)
            .map(i => i.currentSrc || i.src)""")
        links = pg.evaluate("""() => Array.from(document.querySelectorAll('a[href]')).map(a => ({
            href: a.getAttribute('href'), abs: a.href, text: (a.textContent || '').trim().slice(0, 40),
            anchor_exists: a.getAttribute('href').startsWith('#') ? !!document.querySelector(a.getAttribute('href')) : null
        }))""")

        pg.screenshot(path=f"{OUT}/{tag}-full.png", full_page=True)
        for sid in SECTIONS:
            el = pg.query_selector("#" + sid)
            if not el:
                errors.append("MISSING SECTION #" + sid)
                continue
            pg.evaluate("(s)=>{const e=document.querySelector(s);window.scrollTo(0,e.getBoundingClientRect().top+window.scrollY-70)}", "#" + sid)
            pg.wait_for_timeout(280)
            pg.screenshot(path=f"{OUT}/{tag}-{sid}.png")
        pg.close()
        b.close()

    # 링크 검사(중복 제거)
    seen, report = set(), []
    for L in links:
        h = (L["href"] or "").strip()
        if not h or h in seen:
            continue
        seen.add(h)
        if h.startswith("tel:"):
            num = h[4:]
            ok = num.isdigit() and 8 <= len(num) <= 12
            report.append({"href": h, "status": "OK" if ok else "BAD_TEL", "text": L["text"]})
        elif h.startswith("#"):
            report.append({"href": h, "status": "ANCHOR_OK" if L.get("anchor_exists") else "MISSING_ANCHOR", "text": L["text"]})
        elif h.startswith("http"):
            st, final = probe(L["abs"])
            report.append({"href": L["abs"], "status": st, "final": final, "text": L["text"]})
        elif h.startswith("mailto:"):
            report.append({"href": h, "status": "OK", "text": L["text"]})
        else:
            report.append({"href": h, "status": "RELATIVE", "text": L["text"]})

    return {
        "tag": tag,
        "viewport": f"{width}x{height}",
        "console_error": [t for t in logs if t[0] == "error"],
        "console_warning": [t for t in logs if t[0] == "warning"][:5],
        "pageerror": errors,
        "broken_images": bad_imgs,
        "links": report,
    }


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "local"
    if mode == "local":
        srv, base = serve()
        target = base
    else:
        srv = None
        target = "https://rekka24h.kr/"
    res = []
    res.append(run(target, "mo393", 393, 852))
    res.append(run(target, "pc1280", 1280, 800))
    if srv:
        srv.shutdown()
    print(json.dumps(res, ensure_ascii=False, indent=1))
