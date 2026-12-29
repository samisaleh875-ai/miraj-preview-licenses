#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Post-process Miraj-generated book pages: clean description, verified license, noindex."""
import json, os, re, sys, html

site = sys.argv[1]
licmap_path = sys.argv[2]
css_base = sys.argv[3] if len(sys.argv) > 3 else '/miraj-preview-licenses'
lic = json.load(open(licmap_path, encoding='utf-8'))
bookdir = os.path.join(site, 'book')
if not os.path.isdir(bookdir):
    print('no book dir at', bookdir); sys.exit(0)

LANG_AR = {
    'ar': 'العربية', 'en': 'الإنجليزية', 'de': 'الألمانية', 'fr': 'الفرنسية', 'it': 'الإيطالية',
    'pt': 'البرتغالية', 'es': 'الإسبانية', 'nl': 'الهولندية', 'pl': 'البولندية', 'cs': 'التشيكية',
    'sl': 'السلوفينية', 'ru': 'الروسية', 'fi': 'الفنلندية', 'no': 'النرويجية', 'zh': 'الصينية',
    'sv': 'السويدية', 'da': 'الدنماركية', 'tr': 'التركية', 'fa': 'الفارسية', 'ur': 'الأردية',
    'la': 'اللاتينية', 'el': 'اليونانية', 'hu': 'المجرية', 'ro': 'الرومانية', 'uk': 'الأوكرانية',
    'he': 'العبرية', 'ja': 'اليابانية', 'ko': 'الكورية', 'ca': 'الكتالونية', 'bg': 'البلغارية',
}

def E(s):
    return html.escape(s or '', quote=True)

targets = []
for root, dirs, files in os.walk(bookdir):
    for f in files:
        if f.endswith('.html'):
            rid = os.path.basename(root) if f == 'index.html' else f[:-5]
            targets.append((rid, os.path.join(root, f)))

done = with_lic = missing = noidx = 0
css_done = False
for rid, p in targets:
    h = open(p, encoding='utf-8').read()
    e = lic.get(rid, {})
    st = e.get('st') or '4'
    name_txt = e.get('n') or ''
    if not name_txt and (e.get('u') or ''):
        mm = re.search(r'licenses/([a-z\-]+)/([\d.]+)', e.get('u') or '')
        if mm:
            name_txt = 'CC %s %s' % (mm.group(1).upper(), mm.group(2))
    deed = e.get('d') or ''
    src = e.get('s') or ''
    pub = e.get('p') or ''
    yr = e.get('y') or ''

    # --- author + language from the page's own meta line ---
    m = re.search(r'<p class="mut" dir="auto">(.*?)</p>', h, re.S)
    author = ''
    lang_code = ''
    if m:
        segs = [s.strip() for s in re.sub(r'<[^>]+>', '', m.group(1)).split('·')]
        if segs:
            author = segs[0]
        for s in segs[1:]:
            if re.fullmatch(r'[a-z]{2,3}', s):
                lang_code = s
                break
    # drop unknown-language codes from that meta line too
    if m and lang_code == 'un':
        fixed = re.sub(r'<span[^>]*>\s*un\s*</span>', '', h) if '<span' in h else h
        fixed = re.sub(r'·\s*un\s*·', '·', fixed)
        h = fixed

    # --- rebuild the description sentence ---
    parts = []
    if author:
        parts.append('بقلم %s.' % author)
    if pub and yr:
        parts.append('صدر عن %s سنة %s.' % (pub, yr))
    elif pub:
        parts.append('صدر عن %s.' % pub)
    elif yr:
        parts.append('صدر سنة %s.' % yr)
    if lang_code in LANG_AR:
        parts.append('باللغة %s.' % LANG_AR[lang_code])
    new_desc = ' '.join(parts) if parts else ''
    def repl(mo):
        inner = mo.group(1)
        if ('المؤلف:' in inner) or ('كتاب في' in inner):
            return '<p dir="auto">%s</p>' % new_desc if new_desc else ''
        return mo.group(0)
    h = re.sub(r'<p dir="auto">(.*?)</p>', repl, h, count=3, flags=re.S)

    # --- license evidence block ---
    block = ['<div style="margin:22px 0;padding:14px 16px;border:1px solid rgba(228,192,121,.35);border-radius:14px;background:rgba(228,192,121,.06)">']
    if st == '2' and name_txt:
        block.append('<p><b>الرخصة: %s</b></p>' % E(name_txt))
        if deed:
            block.append('<p><a href="%s" rel="noopener nofollow">نص الرخصة على creativecommons.org</a></p>' % E(deed))
        with_lic += 1
    elif st == '3':
        block.append('<p><b>متاح للقراءة على موقع المصدر فقط</b>%s</p>' % (' — ' + E(name_txt) if name_txt else ''))
    else:
        block.append('<p><b>غير متاح عند المصدر</b> — السجل موجود في المكتبة لكن سجل المصدر نفسه غير متاح.</p>')
        missing += 1
    if src:
        block.append('<p><a href="%s" rel="noopener nofollow">سجل الكتاب في المصدر</a></p>' % E(src))
    block.append('</div>')
    h = h.replace('</main>', ''.join(block) + '</main>', 1)

    # clean meta descriptions: drop the raw language code and the download claim
    src_name = 'مكتبة OAPEN' if rid.startswith('oapen') else 'دليل DOAB'
    clean = '%s — %s. بيانات الكتاب ورخصته من سجل %s الرسمي.' % (e.get('t') or '', author, src_name)
    h = re.sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="%s">' % E(clean), h, count=1)
    h = re.sub(r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="%s">' % E(clean), h, count=1)

    # source code -> proper name
    h = h.replace('بيانات هذا الكتاب من oapen.', 'بيانات هذا الكتاب من مكتبة OAPEN.')
    h = h.replace('بيانات هذا الكتاب من doab.', 'بيانات هذا الكتاب من دليل DOAB.')
    # extract the shared inline CSS into one file
    mcss = re.search(r'<style>(.*?)</style>', h, re.S)
    if mcss:
        css = mcss.group(1)
        if not css_done:
            open(os.path.join(site, 'book.css'), 'w', encoding='utf-8').write(css)
            css_done = True
        h = h[:mcss.start()] + '<link rel="stylesheet" href="%s/book.css">' % css_base + h[mcss.end():]
    if 'noindex' not in h:
        h = h.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="robots" content="noindex,nofollow,noarchive">', 1)
        noidx += 1
    open(p, 'w', encoding='utf-8').write(h)
    done += 1

sizes = [os.path.getsize(p) for _, p in targets]
stats = ('pages=%d\ntotal_bytes=%d\navg_bytes=%d\nlicense_named=%d\nunavailable=%d\nnoindex_added=%d\n'
         % (done, sum(sizes), sum(sizes) // max(len(sizes), 1), with_lic, missing, noidx))
open(os.path.join(site, 'stats.txt'), 'w', encoding='utf-8').write(stats)
print(stats)


# ===== معاينة: صفحة «كيف نعدّ؟» + تعريف الرقم + سطر آخر تحديث =====
BASE = '/miraj-preview-licenses'
LIVE = 'https://samisaleh875-ai.github.io/miraj/'

def _ad(n):
    return str(n).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))

def _fetch(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'miraj-preview-build'})
    return urllib.request.urlopen(req, timeout=45).read().decode('utf-8')

MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
          'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']

def counting_pages(site):
    try:
        home = _fetch(LIVE)
    except Exception as ex:
        print('counting_pages: live home fetch failed:', ex)
        return

    def grab(pat):
        m = re.search(pat, home, re.S)
        return (m.group(1).strip() if m else '')

    read_n = grab(r'<span class="bc-read">[^\u0660-\u06690-9]*([\u0660-\u06690-9][\u0660-\u06690-9\u066c,. ]*)')
    all_n = grab(r'<span id="bcAll">([^<]+)</span>')
    works_n = grab(r'<span id="bcWorks">([^<]+)</span>')
    dup_n = grab(r'<span id="bcDup">([^<]+)</span>')
    build = grab(r'<meta name="build" content="([^"]+)"')
    when = ''
    mb = re.match(r'(\d{4})(\d{2})(\d{2})', build)
    if mb:
        when = '%s %s %s' % (_ad(int(mb.group(3))), MONTHS[int(mb.group(2)) - 1], _ad(mb.group(1)))

    # --- الصفحة الرئيسية: تعريف الرقم + سطر آخر تحديث + رابط الصفحة ---
    h = home
    # التعريف لازم يبقى ظاهر: .bc-read مخفي بالـCSS على الموقع، فبنحطه في سطر مستقل
    defn = ('<p class="bc-def" dir="rtl">«متاح للقراءة الآن» = أي كتاب له ملف قراءة '
            'مباشر عندنا على الموقع. صفحات البيانات فقط لا تُحتسب في هذا الرقم.</p>')
    mnote = re.search(r'<p class="bc-note"[^>]*>.*?</p>', h, flags=re.S)
    if mnote:
        h = h[:mnote.end()] + defn + h[mnote.end():]
    else:
        print('counting_pages: مفيش bc-note — التعريف مااتحطش')

    bar = ('<div class="cnt-upd" dir="rtl">آخر تحديث للبيانات: <b>%s</b>'
           ' <span class="cnt-sep">·</span> '
           '<a href="%s/how-we-count.html">كيف نعدّ الأرقام؟</a></div>') % (when or '—', BASE)
    h = h.replace('<body>', '<body>\n' + bar, 1)

    h = h.replace('<div class="shortcuts">',
                  '<div class="shortcuts">\n      <a href="%s/how-we-count.html">كيف نعدّ؟</a>' % BASE, 1)

    style = ('<style>'
             '.bc-def{display:block;font-size:13.5px;line-height:1.9;opacity:.82;margin:8px auto 0;max-width:640px;text-align:center}'
             '.cnt-upd{max-width:1100px;margin:10px auto 0;padding:9px 16px;border-radius:12px;'
             'background:rgba(127,127,127,.12);font-size:13px;text-align:center;line-height:1.9}'
             '.cnt-upd b{font-weight:800}.cnt-sep{opacity:.6;margin:0 6px}'
             '.cnt-upd a{text-decoration:underline}'
             '</style>')
    h = h.replace('</head>', style + '\n</head>', 1)

    if 'name="robots"' not in h:
        h = h.replace('<meta charset="utf-8">',
                      '<meta charset="utf-8"><meta name="robots" content="noindex,nofollow,noarchive">', 1)

    h = re.sub(r'(href|src)="/miraj/', r'\1="' + LIVE, h)
    h = h.replace("fetch('/miraj/counts.json", "fetch('" + LIVE + "counts.json")
    open(os.path.join(site, 'index.html'), 'w', encoding='utf-8').write(h)

    # --- صفحة «كيف نعدّ؟» ---
    rows = [
        ('كتاب', 'ملف منشور: صفحة كتاب واحدة على الموقع.'),
        ('عمل', 'نص أصلي واحد، مهما تكرّرت طبعاته أو نسخه.'),
        ('نسخة', 'طبعة أو ترجمة من العمل: نفس النص بإخراج أو لغة مختلفة.'),
        ('سجل', 'صفحة فهرسة: قيد في فهرس مصدر (مكتبة أو مستودع)، ممكن يكون من غير ملف قراءة عندنا.'),
        ('متاح للقراءة الآن', 'كتاب له ملف قراءة مباشر عندنا على الموقع.'),
    ]
    trs = '\n'.join('<tr><th>%s</th><td>%s</td></tr>' % (E(a), E(b)) for a, b in rows)
    page = '''<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive">
<title>كيف نعدّ؟ — مِعراج</title>
<link rel="stylesheet" href="%(live)sassets/fonts-arabic.css">
<style>
:root{--bg:#0f1f38;--fg:#eef3fb;--mut:#9fb0c9;--line:rgba(255,255,255,.14);--acc:#7fc4ff}
@media (prefers-color-scheme:light){:root{--bg:#f7f9fc;--fg:#12233b;--mut:#5b6b83;--line:rgba(0,0,0,.12);--acc:#1b6fb8}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);line-height:1.95;
 font-family:system-ui,"Segoe UI",Tahoma,Arial,sans-serif;font-size:17px}
.wrap{max-width:820px;margin:0 auto;padding:28px 18px 64px}
h1{font-size:1.9rem;margin:.2em 0 .1em;line-height:1.4}
.sub{color:var(--mut);margin:0 0 26px}
h2{font-size:1.2rem;margin:34px 0 10px;line-height:1.5}
p{margin:0 0 12px}
table{width:100%%;border-collapse:collapse;margin:8px 0 18px}
th,td{text-align:right;vertical-align:top;padding:11px 10px;border-bottom:1px solid var(--line)}
th{width:38%%;font-weight:800;color:var(--acc);white-space:nowrap}
a{color:var(--acc)}
.card{border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:14px 0}
.num{font-weight:800}
.top{display:flex;gap:14px;flex-wrap:wrap;align-items:center;justify-content:space-between;
 border-bottom:1px solid var(--line);padding-bottom:14px;margin-bottom:22px}
.top a{text-decoration:none;font-weight:700}
footer{margin-top:36px;padding-top:14px;border-top:1px solid var(--line);color:var(--mut);font-size:14px}
</style>
</head>
<body>
<div class="wrap">
<div class="top"><a href="%(base)s/">← الرئيسية</a><span>مِعراج</span></div>
<h1>كيف نعدّ؟</h1>
<p class="sub">كل رقم على مِعراج بيتحسب بقاعدة واحدة، والقواعد مكتوبة هنا بالحرف — عشان أي رقم تشوفه تعرف بالظبط بيعد إيه.</p>

<h2>المصطلحات</h2>
<table>%(rows)s</table>

<h2>ليه الأرقام مختلفة؟</h2>
<p>لأن كل رقم بيعد حاجة تانية. الأكبر هو <b>السجلات</b> (كل قيد فهرسة عندنا)، وبعده <b>الأعمال</b> (نص أصلي واحد بعد ما المكرّر يتحسب مرة واحدة)، وأصغرهم <b>المتاح للقراءة</b> — لأنه بيعد بس اللي له ملف قراءة عندنا.</p>
<div class="card">
<p>السجلات الظاهرة: <span class="num">%(all_n)s</span> سجلًا.</p>
<p>الأعمال الفريدة: <span class="num">%(works_n)s</span> عملًا، بعد حساب المكرّر (<span class="num">%(dup_n)s</span>) مرة واحدة.</p>
<p>متاح للقراءة الآن: <span class="num">%(read_n)s</span> كتابًا — كل واحد له ملف قراءة مباشر عندنا على الموقع.</p>
</div>

<h2>الأقسام الأجنبية</h2>
<p>صفحات الأقسام الأجنبية على الموقع صفحات بيانات: اسم المصدر، نوع الترخيص، ورابط المصدر الرسمي. مفيش عندنا ملف قراءة ليها، فمش بتدخل في «متاح للقراءة الآن». الكتب نفسها موجودة في العرض وبتتحسب في الكتب والأعمال.</p>

<h2>الأرقام ما بتنزلش</h2>
<p>مفيش كتاب بيتشال من العرض. الكتاب اللي مصدره مش متاح بيتعلّم «غير متاح عند المصدر» ويفضل في مكانه.</p>

<footer>آخر تحديث للبيانات: <b>%(when)s</b> — بيتحدّث مع كل بناء للموقع.</footer>
</div>
</body>
</html>
''' % {'live': LIVE, 'base': BASE, 'rows': trs, 'all_n': all_n or '—',
       'works_n': works_n or '—', 'dup_n': dup_n or '—',
       'read_n': read_n or '—', 'when': when or '—'}
    open(os.path.join(site, 'how-we-count.html'), 'w', encoding='utf-8').write(page)
    print('counting_pages: index.html + how-we-count.html written (read=%s all=%s works=%s when=%s)'
          % (read_n, all_n, works_n, when))

counting_pages(site)
