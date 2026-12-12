#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v526 홈페이지 점검 — PC 1440x900 / 모바일 393x851
   python3 verify_v526.py local|live
   로컬 서버를 띄워 index.html 을 그리고, 주요 구간을 캡처한다.
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = '/workspace/work/naver-root-site'
OUT = os.path.join(BASE, 'verify')
os.makedirs(OUT, exist_ok=True)


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=BASE)
    srv = socketserver.TCPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def measure(pg):
    return pg.evaluate("""() => {
      const de = document.documentElement;
      const vw = window.innerWidth;
      const out = [];
      document.querySelectorAll('body *').forEach(el => {
        if (el.closest('.lbox') || el.closest('.video-box') || el.closest('[hidden]')) return;
        const cs = getComputedStyle(el);
        if (cs.position === 'fixed' || cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return;
        if (r.right > vw + 1.5 || r.left < -1.5) {
          out.push({tag: el.tagName, cls: (el.className || '').toString().slice(0, 60),
                    left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width),
                    txt: (el.textContent || '').trim().slice(0, 40)});
        }
      });
      const broken = Array.from(document.images)
        .filter(i => i.getAttribute('src') && i.complete && i.naturalWidth === 0)
        .map(i => i.getAttribute('src'));
      return {scrollW: de.scrollWidth, vw, overflowX: de.scrollWidth - vw,
              offenders: out.slice(0, 12), brokenImgs: broken,
              docH: de.scrollHeight};
    }""")


def scroll_to(pg, sel, off=76):
    pg.evaluate("(a) => { const el = document.querySelector(a[0]); if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - a[1]); }", [sel, off])
    pg.wait_for_timeout(420)


def load_imgs(pg):
    pg.evaluate("""async () => {
      const imgs = Array.from(document.images).filter(i => i.getAttribute('src'));
      await Promise.all(imgs.map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 3000); })));
    }""")
    pg.wait_for_timeout(250)


def run(url, tag):
    report = {}
    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── PC 1440x900 ──
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR')
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror:' + str(e)))
        pg.goto(url, wait_until='load')
        pg.add_style_tag(content='html{scroll-behavior:auto!important}')
        pg.wait_for_timeout(900)
        load_imgs(pg)
        pg.screenshot(path=f'{OUT}/{tag}-pc-01-hero.png')
        report['pc'] = measure(pg)

        scroll_to(pg, '#partner'); pg.screenshot(path=f'{OUT}/{tag}-pc-02-partner.png')
        scroll_to(pg, '#partner .pboard'); pg.screenshot(path=f'{OUT}/{tag}-pc-03-partner-board.png')

        scroll_to(pg, '#tabs')
        for key in ['voice', 'control', 'route', 'record']:
            pg.query_selector('#tab-' + key).click()
            pg.wait_for_timeout(500)
            scroll_to(pg, '#tabs')
            pg.screenshot(path=f'{OUT}/{tag}-pc-04-tab-{key}.png')
        pg.query_selector('#tab-voice').click()

        scroll_to(pg, '#guide'); pg.screenshot(path=f'{OUT}/{tag}-pc-05-guide.png')
        pg.keyboard.press('End'); pg.wait_for_timeout(400)
        pg.screenshot(path=f'{OUT}/{tag}-pc-06-footer.png')
        report['consoleErrors'] = errs[:8]
        ctx.close()

        # ── 모바일 393x851 ──
        ctx = b.new_context(viewport={'width': 393, 'height': 851}, locale='ko-KR',
                            is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = ctx.new_page()
        m_errs = []
        pg.on('pageerror', lambda e: m_errs.append(str(e)))
        pg.goto(url, wait_until='load')
        pg.add_style_tag(content='html{scroll-behavior:auto!important}')
        pg.wait_for_timeout(900)
        load_imgs(pg)
        pg.screenshot(path=f'{OUT}/{tag}-mo-01-hero.png')
        report['mo'] = measure(pg)

        scroll_to(pg, '#partner', 90); pg.screenshot(path=f'{OUT}/{tag}-mo-02-partner.png')
        scroll_to(pg, '#partner .pboard', 90); pg.screenshot(path=f'{OUT}/{tag}-mo-03-partner-board.png')
        pg.evaluate("() => { const e = document.querySelector('#partner .doc-grid'); if (e) window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 90); }")
        pg.wait_for_timeout(300)
        pg.screenshot(path=f'{OUT}/{tag}-mo-04-partner-docs.png')

        pg.evaluate("() => window.scrollTo(0, document.querySelector('#tabs').getBoundingClientRect().top + window.scrollY - 90)")
        pg.wait_for_timeout(400)
        for key in ['control', 'route', 'record']:
            pg.query_selector('#tab-' + key).click()
            pg.wait_for_timeout(450)
            pg.evaluate("() => window.scrollTo(0, document.querySelector('#tabs').getBoundingClientRect().top + window.scrollY - 90)")
            pg.wait_for_timeout(200)
            pg.screenshot(path=f'{OUT}/{tag}-mo-05-tab-{key}.png')
        report['moErrors'] = m_errs[:5]
        ctx.close()
        b.close()
    return report


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'local'
    if mode == 'live':
        url = 'https://mokis6440-hue.github.io/'
        tag = 'live-v526'
    else:
        srv, port = serve()
        url = f'http://127.0.0.1:{port}/index.html'
        tag = 'local-v526'
    rep = run(url, tag)
    with open(os.path.join(OUT, tag + '-report.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    for k in ('pc', 'mo'):
        r = rep[k]
        print(f"[{k}] viewport={r['vw']} scrollW={r['scrollW']} overflowX={r['overflowX']} docH={r['docH']} broken={r['brokenImgs']} offenders={len(r['offenders'])}")
        for o in r['offenders'][:6]:
            print('   -', o['tag'], o['cls'], o['left'], o['right'], o['txt'][:24])
    print('consoleErrors:', rep['consoleErrors'], 'moErrors:', rep['moErrors'])
