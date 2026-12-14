from playwright.sync_api import sync_playwright
from PIL import Image
import pathlib, json
OUT=pathlib.Path('/workspace/work/naver-root-site/verify-live'); OUT.mkdir(exist_ok=True)
URL='https://mokis6440-hue.github.io/'
JS = """() => {
  const r = el => { const b = el.getBoundingClientRect(); return {l:b.left,t:b.top,r:b.right,b:b.bottom}; };
  const inter = (a,b)=> !(a.r<=b.l||b.r<=a.l||a.b<=b.t||b.b<=a.t);
  const gap = (a,b)=> { const dx=Math.max(b.l-a.r,a.l-b.r,0), dy=Math.max(b.t-a.b,a.t-b.b,0); return Math.round(Math.hypot(dx,dy)); };
  const rekkis=[...document.querySelectorAll('.stage img.rekki, .ribbon img, .upd-hero img')].filter(e=>e.offsetParent!==null);
  const texts=[...document.querySelectorAll('h1,h2,h3,h4,p,li,span,b,small,time,em,a')].filter(e=>{
    if(!e.offsetParent) return false; const cs=getComputedStyle(e);
    if(cs.visibility==='hidden'||cs.display==='none') return false;
    return [...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim().length>0);
  });
  const out=[];
  for(const rk of rekkis){ const a=r(rk); let hits=[], minGap=9999;
    for(const t of texts){ if(rk.contains(t)||t.contains(rk)) continue; const b=r(t);
      if(inter(a,b)) hits.push((t.textContent||'').trim().slice(0,24)); else minGap=Math.min(minGap,gap(a,b)); }
    out.push({img:rk.getAttribute('src').split('/').pop(), overlaps:hits, minGap});
  }
  return out;
}"""
res={}
with sync_playwright() as p:
    b=p.chromium.launch()
    for name,w,h,dsf in [('pc',1280,800,1),('mo',393,851,2)]:
        ctx=b.new_context(viewport={'width':w,'height':h}, device_scale_factor=dsf, locale='ko-KR')
        pg=ctx.new_page()
        pg.goto(URL, wait_until='networkidle', timeout=60000); pg.wait_for_timeout(1500)
        pg.screenshot(path=str(OUT/f'live-{name}-01-hero.png'))
        mins=[]
        for i in range(8):
            pg.wait_for_timeout(700)
            rr=pg.evaluate(JS)
            for it in rr:
                if it['overlaps']: print('LIVE OVERLAP', name, it['img'], it['overlaps'])
            mins.append([it['minGap'] for it in rr])
        print(name,'min gaps per frame', mins)
        # 섹션 이동 촬영
        for anchor,fname in [('#features','02-features'),('#fee','03-fee'),('#updates','04-updates'),('#contact','05-contact')]:
            pg.evaluate(f"document.querySelector('{anchor}').scrollIntoView()"); pg.wait_for_timeout(700)
            pg.screenshot(path=str(OUT/f'live-{name}-{fname}.png'))
        pg.evaluate("window.scrollTo(0,document.body.scrollHeight)"); pg.wait_for_timeout(600)
        pg.screenshot(path=str(OUT/f'live-{name}-06-footer.png'))
        # 전체 페이지
        pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(400)
        path=str(OUT/f'live-{name}-full.png')
        pg.screenshot(path=path, full_page=True)
        im=Image.open(path); print(name,'full',im.size)
        ctx.close()
    b.close()
