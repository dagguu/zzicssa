#!/usr/bin/env python3
"""마트찍싸 매거진 빌드: magazine/posts/*.json → 정적 HTML + posts.json + rss.xml + sitemap.xml
사용: python3 magazine/build.py  (저장소 루트에서)"""
import re, json, glob, os, html, datetime, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAG = os.path.join(ROOT, 'magazine')
SITE = 'https://zzicssa.com'
AI_URL = 'https://zzicssa-ai.eun901002.workers.dev/'
e = lambda s: html.escape(str(s or ''), quote=True)
won = lambda n: f'{int(n):,}원'

posts = []
for f in glob.glob(os.path.join(MAG, 'posts', '*.json')):
    p = json.load(open(f, encoding='utf-8'))
    for k in ('slug', 'title', 'desc', 'date', 'items'):
        assert p.get(k), f'{f}: {k} 없음'
    p.setdefault('cat', '코스트코 추천템'); p.setdefault('emoji', '🛒'); p.setdefault('tags', [])
    p.setdefault('updated', p['date'])
    posts.append(p)
posts.sort(key=lambda p: (p['date'], p['slug']), reverse=True)
slugs = [p['slug'] for p in posts]
assert len(slugs) == len(set(slugs)), 'slug 중복'

# ---- 썸네일 이미지 (네이버 검색·공유용) ----
def make_thumbs(p):
    """magazine/<slug>/thumb.png (1200x630) + thumb-s.png (400x400). 실패하면 None"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return False
    import glob as _g
    def font(sz, bold=True):
        for f in (['/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'] if bold else []) + ['/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'] + _g.glob('/usr/share/fonts/**/*CJK*Bold*', recursive=True):
            try: return ImageFont.truetype(f, sz, index=1)
            except Exception:
                try: return ImageFont.truetype(f, sz)
                except Exception: pass
        return None
    if not font(40): return False
    COL = {'코스트코 할인': (240, 68, 82), '코스트코 vs 쿠팡': (25, 31, 40), '코스트코 꿀팁': (0, 166, 110)}.get(p['cat'], (49, 130, 246))
    def emoji_img(sz):
        try:
            ef = ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109)
            im = Image.new('RGBA', (160, 160), (0, 0, 0, 0)); ImageDraw.Draw(im).text((12, 12), p['emoji'], font=ef, embedded_color=True)
            bb = im.getbbox()
            if not bb: return None
            return im.crop(bb).resize((sz, sz), Image.LANCZOS)
        except Exception:
            return None
    def wrap(d, text, f, width, maxl):
        lines, cur = [], ''
        for w in text.replace(',', ', ').split(' '):
            if not w: continue
            t = (cur + ' ' + w).strip()
            if d.textlength(t, font=f) <= width: cur = t
            else:
                if cur: lines.append(cur)
                cur = w
                while d.textlength(cur, font=f) > width:  # 한 단어가 너무 길면 자르기
                    k = len(cur)
                    while k > 1 and d.textlength(cur[:k], font=f) > width: k -= 1
                    lines.append(cur[:k]); cur = cur[k:]
        if cur: lines.append(cur)
        if len(lines) > maxl:
            lines = lines[:maxl]; lines[-1] = lines[-1].rstrip(' ,') + '…'
        return lines
    logo = None
    try: logo = Image.open(os.path.join(MAG, 'logo.png')).convert('RGBA')
    except Exception: pass
    out = os.path.join(MAG, p['slug'])
    os.makedirs(out, exist_ok=True)
    for W, H, fs, maxl, name in ((1200, 630, 64, 3, 'thumb.png'), (400, 400, 40, 4, 'thumb-s.png')):
        im = Image.new('RGB', (W, H), COL); d = ImageDraw.Draw(im)
        pad = 60 if W > 500 else 30
        fc = font(28 if W > 500 else 18, False)
        tw = d.textlength(p['cat'], font=fc); ph = 52 if W > 500 else 34
        d.rounded_rectangle((pad, pad, pad + tw + (44 if W > 500 else 26), pad + ph), radius=ph // 2, fill=(255, 255, 255))
        d.text((pad + (22 if W > 500 else 13), pad + ph / 2), p['cat'], font=fc, fill=COL, anchor='lm')
        em = emoji_img(150 if W > 500 else 90)
        if em: im.paste(em, (W - pad - em.width, pad - 10 if W > 500 else pad + ph + 14), em)
        f = font(fs)
        title = p.get('thumb') or p['title'].split(',')[0]
        tw_max = W - pad * 2 - (170 if (W > 500 and em) else 0)
        lines = wrap(d, title, f, tw_max, maxl)
        y = (pad + ph + 40) if W > 500 else (pad + ph + 120 if em else pad + ph + 30)
        for ln in lines:
            d.text((pad, y), ln, font=f, fill=(255, 255, 255)); y += int(fs * 1.32)
        fb = font(26 if W > 500 else 18, False)
        bx = pad
        if logo:
            ls = 48 if W > 500 else 30; lg = logo.resize((ls, ls), Image.LANCZOS)
            m = Image.new('L', (ls, ls), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, ls, ls), radius=ls // 4, fill=255)
            im.paste(lg, (pad, H - pad - ls), m); bx = pad + ls + 12
            d.text((bx, H - pad - ls / 2), '마트찍싸 매거진 · zzicssa.com', font=fb, fill=(255, 255, 255), anchor='lm')
        else:
            d.text((pad, H - pad - 20), '마트찍싸 매거진 · zzicssa.com', font=fb, fill=(255, 255, 255), anchor='lm')
        im.save(os.path.join(out, name), optimize=True)
    return True

THUMB = {p['slug']: make_thumbs(p) for p in posts}
def timg(p, small=False):
    return f'/magazine/{p["slug"]}/{"thumb-s" if small else "thumb"}.png' if THUMB.get(p['slug']) else ('/og-image.png' if not small else '')

CSS = """*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;font-family:Pretendard,-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Noto Sans KR',sans-serif;background:#F2F4F6;color:#191F28;line-height:1.7;word-break:keep-all}
a{color:inherit}.w{max-width:680px;margin:0 auto}.disc{background:#F9FAFB;color:#8B95A1;font-size:12px;text-align:center;padding:8px 16px;line-height:1.5}
header{background:#fff;position:sticky;top:0;z-index:5;border-bottom:1px solid #F2F4F6}header .w{display:flex;align-items:center;justify-content:space-between;padding:10px 20px}
.lg{display:flex;align-items:center;gap:8px;text-decoration:none;font-weight:800;font-size:18px}.lg img{width:32px;height:32px;border-radius:9px}
.op{background:#3182F6;color:#fff;text-decoration:none;font-size:13px;font-weight:700;padding:8px 14px;border-radius:999px}
main{background:#fff;padding:28px 20px 40px;min-height:60vh}.bc{font-size:13px;color:#8B95A1;margin:0 0 10px}.bc a{text-decoration:none;color:#3182F6;font-weight:700}
h1{font-size:26px;line-height:1.35;margin:0 0 10px;letter-spacing:-.5px}.meta{font-size:13px;color:#8B95A1;margin:0 0 22px}
.sum{background:#F2F8FF;border-radius:16px;padding:16px 18px;margin:0 0 26px}.sum b{display:block;color:#1B64DA;font-size:14px;margin-bottom:4px}.sum ul{margin:0;padding-left:18px}.sum li{margin:2px 0}
p{margin:0 0 16px;font-size:16px}h2{font-size:21px;line-height:1.4;margin:38px 0 12px;letter-spacing:-.3px}h2 .n{color:#3182F6;margin-right:6px}
.it{border-top:1px solid #F2F4F6;padding-top:6px}.tip{background:#F9FAFB;border-radius:14px;padding:12px 16px;font-size:15px;color:#4E5968;margin:0 0 14px}
.dl{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}.dl span{background:#FFF0F1;color:#D22030;border-radius:10px;padding:6px 10px;font-size:14px;font-weight:700}.dl s{color:#8B95A1;font-weight:400;margin-right:4px}
.pr{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;background:#F2F8FF;border-radius:14px;padding:12px 16px;margin:0 0 14px}.pr small{font-size:13px;color:#4E5968}.pr b{font-size:22px;font-weight:800;color:#3182F6;letter-spacing:-.3px}.pr .as{flex-basis:100%;font-size:12px;color:#8B95A1}.pr i{font-style:normal;font-size:14px;font-weight:700;color:#1B64DA}.cp{display:flex;align-items:center;justify-content:center;gap:6px;background:#3182F6;color:#fff;text-decoration:none;font-weight:800;font-size:16px;padding:14px;border-radius:14px;margin:4px 0 8px}
.cta{display:block;text-decoration:none;background:#191F28;color:#fff;border-radius:20px;padding:20px;margin:40px 0 10px}.cta b{display:block;font-size:18px}.cta span{font-size:14px;opacity:.8}
.rel h3{font-size:17px;margin:36px 0 6px}.list a{display:flex;gap:14px;align-items:center;text-decoration:none;padding:16px 0;border-bottom:1px solid #F2F4F6}.list i{flex:none;font-style:normal;font-size:30px;width:64px;height:64px;border-radius:16px;background:#F2F4F6;display:grid;place-items:center}
.list b{display:block;font-size:16px;line-height:1.4}.list small{display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden;font-size:13px;color:#8B95A1}.list em{font-style:normal;font-size:12px;color:#B0B8C1}
.tags{margin:26px 0 0;font-size:13px;color:#8B95A1}footer{text-align:center;font-size:12px;color:#8B95A1;padding:24px 20px 40px;line-height:1.6}
.faq b{display:block;margin-top:14px}.hero{display:block;width:100%;height:auto;border-radius:16px;margin:0 0 22px}.list img.th{flex:none;width:64px;height:64px;border-radius:16px;object-fit:cover}.pi:empty{display:none}.pi{margin:0 0 10px}.pi a{display:flex;gap:14px;align-items:center;text-decoration:none;background:#F9FAFB;border-radius:16px;padding:12px}.pi img{flex:none;width:96px;height:96px;object-fit:contain;background:#fff;border-radius:12px}.pi small{display:block;font-size:12px;color:#8B95A1}.pi b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:14px;line-height:1.4;font-weight:600}.pi em{font-style:normal;font-weight:800;font-size:16px}.cd{font-size:14px;color:#4E5968;margin:-4px 0 12px}.cd b{color:#191F28;letter-spacing:.5px}.tags{line-height:2}.tags span{display:inline-block;background:#F2F4F6;color:#4E5968;border-radius:999px;padding:2px 10px;margin:0 4px 4px 0}"""

def head(title, desc, url, extra='', img='/og-image.png'):
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:site_name" content="마트찍싸"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}{img}">
<meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/favicon-32.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="마트찍싸 매거진" href="{SITE}/magazine/rss.xml">{extra}<style>{CSS}</style></head><body>
<div class="disc">이 글의 쿠팡 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</div>
<header><div class="w"><a class="lg" href="/magazine/"><img src="/apple-touch-icon.png" alt="">마트찍싸 매거진</a><a class="op" href="/">가격 비교하기</a></div></header><div class="w"><main>"""

FOOT = f"""</main><footer>© 마트찍싸 · <a href="/">zzicssa.com</a> · <a href="/magazine/">매거진</a><br>가격과 행사는 매장·시기에 따라 달라질 수 있어요.</footer></div>
<script>document.addEventListener('click',function(ev){{var a=ev.target.closest('a[data-q]');if(!a)return;ev.preventDefault();var w=window.open('about:blank','_blank');var go=function(u){{if(w&&!w.closed)w.location.href=u;else location.href=u;}};var t=setTimeout(function(){{go(a.href)}},3500);
fetch('{AI_URL}',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{kind:'link',q:a.dataset.q}})}}).then(function(r){{return r.json()}}).then(function(d){{clearTimeout(t);go(d&&d.url||a.href)}}).catch(function(){{clearTimeout(t);go(a.href)}});}});(function(){{var els=[].slice.call(document.querySelectorAll('.pi[data-pq]'));if(!els.length||!window.fetch)return;var esc=function(s){{return String(s||'').replace(/[&<>"]/g,function(c){{return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]}})}};
var load=function(el){{fetch('{AI_URL}',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{kind:'img',q:el.dataset.pq}})}}).then(function(r){{return r.ok?r.json():null}}).then(function(d){{if(!d||!d.img)return;el.innerHTML='<a href="'+esc(d.url)+'" target="_blank" rel="sponsored nofollow noopener"><img src="'+esc(d.img)+'" alt="'+esc(d.name)+'" loading="lazy" referrerpolicy="no-referrer"><span><small>쿠팡 판매 상품</small><b>'+esc(d.name)+'</b>'+(d.price?'<em>'+Number(d.price).toLocaleString()+'원</em>':'')+'</span></a>';}}).catch(function(){{}});}};
if('IntersectionObserver' in window){{var io=new IntersectionObserver(function(es){{es.forEach(function(x){{if(x.isIntersecting){{io.unobserve(x.target);load(x.target);}}}})}},{{rootMargin:'300px'}});els.forEach(function(el){{io.observe(el)}});}}else els.forEach(load);}})();</script></body></html>"""

def kdate(d): y, m, dd = d.split('-'); return f'{y}.{m}.{dd}'

def listing(ps):
    return '<div class="list">' + ''.join(f'<a href="/magazine/{p["slug"]}/">' + (f'<img class="th" src="{timg(p, True)}" alt="{e(p["title"])}" loading="lazy" width="64" height="64">' if timg(p, True) else f'<i>{e(p["emoji"])}</i>') + f'<span><b>{e(p["title"])}</b><small>{e(p["desc"])}</small><em>{kdate(p["date"])} · {e(p["cat"])}</em></span></a>' for p in ps) + '</div>'

for p in posts:
    url = f'{SITE}/magazine/{p["slug"]}/'
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": p['title'], "description": p['desc'], "datePublished": p['date'], "dateModified": p['updated'],
         "image": SITE + timg(p), "mainEntityOfPage": url, "author": {"@type": "Organization", "name": "마트찍싸"},
         "publisher": {"@type": "Organization", "name": "마트찍싸", "logo": {"@type": "ImageObject", "url": f'{SITE}/icon-512.png'}}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "매거진", "item": f'{SITE}/magazine/'}, {"@type": "ListItem", "position": 2, "name": p['title'], "item": url}]}]}
    if p.get('faq'):
        ld['@graph'].append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f['q'], "acceptedAnswer": {"@type": "Answer", "text": f['a']}} for f in p['faq']]})
    b = [head(f'{p["title"]} | 마트찍싸 매거진', p['desc'], url, img=timg(p), extra=f'<meta name="keywords" content="{e(",".join(p["tags"]))}"><meta property="article:published_time" content="{p["date"]}"><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')]
    b.append(f'<p class="bc"><a href="/magazine/">매거진</a> · {e(p["cat"])}</p><h1>{e(p["title"])}</h1><p class="meta">{kdate(p["date"])} 업로드{" · " + kdate(p["updated"]) + " 수정" if p["updated"] != p["date"] else ""} · 마트찍싸</p>')
    if THUMB.get(p['slug']): b.append(f'<img class="hero" src="{timg(p)}" alt="{e(p["title"])}" width="1200" height="630">')
    if p.get('summary'):
        b.append('<div class="sum"><b>3줄 요약</b><ul>' + ''.join(f'<li>{e(s)}</li>' for s in p['summary']) + '</ul></div>')
    for para in p.get('intro', []): b.append(f'<p>{e(para)}</p>')
    for i, it in enumerate(p['items'], 1):
        b.append(f'<section class="it"><h2><span class="n">{i}.</span>{e(it["name"])}</h2>')
        if it.get('code'): b.append(f'<p class="cd">코스트코 상품번호 <b>{e(it["code"])}</b></p>')
        txt = ' '.join(it['point']) if isinstance(it.get('point'), list) else it.get('point', '')
        pm = re.search(r'온라인몰 (?:가격(?:은|이)?|기준) ?([0-9,]+원)', txt)
        um = re.search(r'((?:100g|1L|1개|1롤|1매)당 (?:약 )?[0-9,]+원)', txt)
        asof = p.get('price_asof') or f'{int(p["date"][5:7])}월 {int(p["date"][8:10])}일'
        if pm: b.append(f'<div class="pr"><small>코스트코 온라인몰 가격</small><b>{pm.group(1)}</b>' + (f'<i>{um.group(1)}</i>' if um else '') + f'<small class="as">{e(asof)} 온라인몰 기준 · 매장·시기에 따라 달라요</small></div>')
        d = it.get('deal')
        if d:
            b.append(f'<div class="dl"><span><s>{won(d["reg"])}</s>{won(d["fin"])}</span><span style="background:#F2F4F6;color:#4E5968">{e(d["period"])}</span>{"<span style=\"background:#F2F4F6;color:#4E5968\">" + e(d["src"]) + "</span>" if d.get("src") else ""}</div>')
        for para in (it['point'] if isinstance(it.get('point'), list) else [it.get('point', '')]):
            if para: b.append(f'<p>{e(para)}</p>')
        if it.get('tip'): b.append(f'<p class="tip">💡 {e(it["tip"])}</p>')
        q = it.get('q') or it['name']
        b.append(f'<div class="pi" data-pq="{e(q)}"></div>')
        b.append(f'<a class="cp" href="https://www.coupang.com/np/search?q={urllib.parse.quote(q)}" data-q="{e(q)}" target="_blank" rel="sponsored nofollow noopener">쿠팡 가격 비교하기 ›</a></section>')
    for para in p.get('outro', []): b.append(f'<p style="margin-top:30px">{e(para)}</p>')
    if p.get('faq'):
        b.append('<section class="faq"><h2>자주 묻는 질문</h2>' + ''.join(f'<b>Q. {e(f["q"])}</b><p>{e(f["a"])}</p>' for f in p['faq']) + '</section>')
    b.append('<a class="cta" href="/"><b>📸 마트 가격표, 찍기만 하세요</b><span>코스트코·트레이더스 가격표를 찍으면 쿠팡 가격과 바로 비교해 드려요 ›</span></a>')
    if p['tags']: b.append('<p class="tags">' + ''.join('<span>#' + e(t) + '</span>' for t in p['tags']) + '</p>')
    rel = [x for x in posts if x is not p][:4]
    if rel: b.append('<div class="rel"><h3>다른 글</h3>' + listing(rel) + '</div>')
    b.append(FOOT)
    os.makedirs(os.path.join(MAG, p['slug']), exist_ok=True)
    open(os.path.join(MAG, p['slug'], 'index.html'), 'w', encoding='utf-8').write(''.join(b))

idx_desc = '코스트코 추천템, 이번 주 코스트코 할인, 쿠팡과 가격 비교까지. 마트찍싸가 장보기 전에 볼 글을 모아 드려요.'
ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "마트찍싸 매거진", "url": f'{SITE}/magazine/', "description": idx_desc}
open(os.path.join(MAG, 'index.html'), 'w', encoding='utf-8').write(
    head('마트찍싸 매거진 - 코스트코 추천템·할인 정보', idx_desc, f'{SITE}/magazine/', f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')
    + '<h1 style="font-size:28px">마트찍싸 매거진</h1><p class="meta" style="font-size:15px">코스트코 추천템 · 이번 주 할인 · 쿠팡 가격 비교 꿀팁을 모아 봤어요</p>'
    + listing(posts) + FOOT)

json.dump([{k: p[k] for k in ('slug', 'title', 'desc', 'date', 'cat', 'emoji')} for p in posts[:20]],
          open(os.path.join(MAG, 'posts.json'), 'w', encoding='utf-8'), ensure_ascii=False)

def rfc(d): return datetime.datetime.strptime(d, '%Y-%m-%d').replace(hour=9).strftime('%a, %d %b %Y %H:%M:%S +0900')
items = ''.join(f'<item><title>{e(p["title"])}</title><link>{SITE}/magazine/{p["slug"]}/</link><guid>{SITE}/magazine/{p["slug"]}/</guid><description>{e(p["desc"])}</description><category>{e(p["cat"])}</category><pubDate>{rfc(p["date"])}</pubDate></item>' for p in posts[:50])
open(os.path.join(MAG, 'rss.xml'), 'w', encoding='utf-8').write(
    f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>마트찍싸 매거진</title><link>{SITE}/magazine/</link><description>{e(idx_desc)}</description><language>ko</language>{items}</channel></rss>')

today = datetime.date.today().isoformat()
last = posts[0]['date'] if posts else today
urls = [(f'{SITE}/', last, 'daily', '1.0'), (f'{SITE}/magazine/', last, 'daily', '0.9')] + [(f'{SITE}/magazine/{p["slug"]}/', p['updated'], 'monthly', '0.8') for p in posts]
open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{u}</loc><lastmod>{d}</lastmod><changefreq>{c}</changefreq><priority>{pr}</priority></url>\n' for u, d, c, pr in urls) + '</urlset>\n')
print(f'{len(posts)}개 글 빌드 완료')
