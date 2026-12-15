#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v611 대표 화면 4장 캡처 — 홈페이지 폰 목업 슬라이드용
   대문 · 실시간 TV · 사고제보 2탭 · 20개 전체 메뉴 (393×852 @2x)
"""
import json
import os

from playwright.sync_api import sync_playwright

OUT = "/workspace/work/naver-root-site/assets/shots"
os.makedirs(OUT, exist_ok=True)
ENV = {**os.environ, "LD_LIBRARY_PATH": "/workspace/.cache/chlibs/usr/lib/x86_64-linux-gnu"}
URL = "https://rekka24h.kr/rekka-24h/"

SHOTS = [
    ("v611-gate", "대문 · 실시간 TV 모니터", "()=>{ try{ if(window.rkTV611) window.rkTV611.close(); if(window.rkAppsClose) window.rkAppsClose(); if(window.rkReportClose) window.rkReportClose(); }catch(e){} }"),
    ("v611-tv", "실시간 TV · 채널 바", "()=>{ try{ window.rkTV611.open(); }catch(e){} }"),
    ("v611-report", "사고제보 · 영상/문자 두 탭", "()=>{ try{ if(window.rkTV611) window.rkTV611.close(); window.rkReportOpen(); }catch(e){} }"),
    ("v611-menu", "20개 말로 다 하는 멀티앱", "()=>{ try{ if(window.rkReportClose) window.rkReportClose(); window.rkAppsOpen(); }catch(e){} }"),
]

res = []
with sync_playwright() as p:
    b = p.chromium.launch(env=ENV)
    ctx = b.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=2,
                        is_mobile=True, has_touch=True, locale="ko-KR",
                        permissions=["geolocation"],
                        geolocation={"latitude": 37.3345, "longitude": 126.8636})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load", timeout=120000)
    pg.wait_for_timeout(4500)          # 첫 진입 오프닝·브리핑이 끝나기를 기다린다
    for name, label, js in SHOTS:
        try:
            pg.evaluate(js)
        except Exception as e:
            res.append({"name": name, "err": "js:%s" % e})
        pg.wait_for_timeout(3200 if name in ("v611-tv", "v611-report") else 2200)
        path = f"{OUT}/{name}.png"
        pg.screenshot(path=path)
        res.append({"name": name, "label": label, "path": path,
                    "bytes": os.path.getsize(path)})
    res.append({"pageerror": errs})
    ctx.close()
    b.close()
print(json.dumps(res, ensure_ascii=False, indent=1))
