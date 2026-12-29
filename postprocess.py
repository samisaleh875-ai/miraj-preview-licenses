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
