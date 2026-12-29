#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Post-process Miraj-generated book pages: real license name + deed + source record + noindex."""
import json, os, re, sys

site = sys.argv[1]                       # output dir that contains book/
licmap_path = sys.argv[2]                # licenses_map.json
lic = json.load(open(licmap_path, encoding='utf-8'))
bookdir = os.path.join(site, 'book')
if not os.path.isdir(bookdir):
    print('no book dir at', bookdir); sys.exit(0)

done = 0; with_lic = 0; missing = 0; noidx = 0
targets = []
for root, dirs, files in os.walk(bookdir):
    for f in files:
        if f == 'index.html':
            targets.append((os.path.basename(root), os.path.join(root, f)))
    if 'index.html' not in files and not dirs:
        pass
for rid, p in targets:
    h = open(p, encoding='utf-8').read()
    e = lic.get(rid, {})
    st = e.get('st') or '4'
    name_txt = e.get('n') or ''
    deed = e.get('d') or ''
    src = e.get('s') or ''
    # 1) license sentence -> real license
    if st == '2' and name_txt:
        h = re.sub(r'الرخصة: [^<]*', 'الرخصة: ' + name_txt.replace('\\', ''), h, count=1)
        with_lic += 1
    elif st == '3':
        h = re.sub(r'الرخصة: [^<]*', 'متاح للقراءة على موقع المصدر فقط' + ((' — ' + name_txt) if name_txt else ''), h, count=1)
    else:
        h = re.sub(r'الرخصة: [^<]*', 'غير متاح عند المصدر', h, count=1)
        missing += 1
    # 2) evidence block before </main>
    block = ['<div style="margin:22px 0;padding:14px 16px;border:1px solid rgba(228,192,121,.35);border-radius:14px;background:rgba(228,192,121,.06)">']
    if st == '2' and name_txt:
        block.append('<p><b>الرخصة: %s</b></p>' % name_txt)
        if deed:
            block.append('<p><a href="%s" rel="noopener nofollow">نص الرخصة على creativecommons.org</a></p>' % deed)
    elif st == '3':
        block.append('<p><b>متاح للقراءة على موقع المصدر فقط</b></p>')
    else:
        block.append('<p><b>غير متاح عند المصدر</b> — السجل موجود في المكتبة لكن سجل المصدر نفسه غير متاح.</p>')
    if src:
        block.append('<p><a href="%s" rel="noopener nofollow">سجل الكتاب في المصدر</a></p>' % src)
    block.append('</div>')
    h = h.replace('</main>', ''.join(block) + '</main>', 1)
    # 3) noindex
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
