#!/usr/bin/env python3
"""Проверка и упаковка HTML5-баннера. Только стандартная библиотека, в сеть не ходит.
  pack_banner.py ПАПКА --network yandex|vk|google -o out.zip
  pack_banner.py --check файл.zip --network vk
Код выхода: 0 годен, 1 есть ошибки, 2 неверный вызов. Исходники не меняются."""
import argparse, io, os, re, sys, zipfile

KB = 1024
S = lambda t: set(t.split())
RULES = {
 'yandex': dict(zip=512*KB, html=150*KB, files=20, ext=S('html js json css jpg jpeg gif png svg'),
   sizes=S('160x600 240x400 240x600 300x250 300x300 300x500 300x600 320x50 320x100 320x480 336x280 480x320 728x90 970x250 1000x120')),
 'vk': dict(zip=150*KB, html=None, files=None, ext=S('html png jpg jpeg gif css js svg'),
   sizes=S('240x400 100%x90 300x300 300x600 100%x300 100%x100 300x250')),
 'google': dict(zip=600*KB, html=None, files=40, ext=S('html css js gif png jpg jpeg svg'),
   sizes=S('200x200 240x400 250x250 250x360 300x250 336x280 580x400 120x600 160x600 300x600 300x1050 468x60 728x90 930x180 970x90 970x250 980x120 300x50 320x50 320x100')),
}
JUNK = re.compile(r'(^|/)(__MACOSX|\.DS_Store|Thumbs\.db|\.git)(/|$)')
A_TAG = re.compile(r'<a\b[^>]*\bid=["\']click_area["\'][^>]*>', re.I)
YA_JS = '<script>document.getElementById("click_area").href=yandexHTML5BannerApi.getClickURLNum(1);</script>'

def click(html, net):
    """Подставляет код клика сети в <a id="click_area">."""
    m = A_TAG.search(html)
    if not m: return html
    href = '%link1%' if net == 'vk' else '#'
    tag = m.group(0)
    if re.search(r'\bhref=', tag): tag = re.sub(r'\bhref=("[^"]*"|\'[^\']*\')', lambda _: 'href="%s"' % href, tag)
    else: tag = tag[:-1] + ' href="%s">' % href
    html = html[:m.start()] + tag + html[m.end():]
    if net == 'yandex' and 'getClickURLNum' not in html:
        i = html.find('</a>', m.start())
        if i < 0: return html
        html = html[:i+4] + YA_JS + html[i+4:]
    return html

def check(files, zsize, net):
    r = RULES[net]; err = []; warn = []
    htmls = [n for n in files if n.lower().endswith(('.html', '.htm'))]
    if len(htmls) != 1: err.append('нужен ровно один html, найдено %d' % len(htmls))
    if zsize > r['zip']: err.append('архив %.1f КБ, предел %d КБ' % (zsize/KB, r['zip']/KB))
    if r['files'] and len(files) > r['files']: err.append('файлов %d, предел %d' % (len(files), r['files']))
    for n in files:
        ext = n.rsplit('.', 1)[-1].lower() if '.' in n else ''
        if ext not in r['ext']: err.append('тип файла не разрешён: ' + n)
        if not re.match(r'^[A-Za-z0-9._~/-]+$', n): err.append('имя файла не латиницей: ' + n)
    for h in htmls[:1]:
        if os.path.basename(h) != 'index.html': err.append('html должен называться index.html: ' + h)
        raw = files[h]
        try: t = raw.decode('utf-8')
        except UnicodeDecodeError: err.append('html не в UTF-8'); t = raw.decode('utf-8', 'replace')
        if r['html'] and len(raw) >= r['html']: err.append('index.html %.1f КБ, нужно меньше %d КБ' % (len(raw)/KB, r['html']/KB))
        m = re.search(r'<meta[^>]*name=["\']ad\.size["\'][^>]*content=["\']width=([\d%]+),\s*height=([\d%]+)', t, re.I)
        if not m: err.append('нет <meta name="ad.size" content="width=…,height=…">')
        else:
            size = '%sx%s' % m.groups()
            if size not in r['sizes']: warn.append('размера %s нет в списке сети, уточните площадку' % size)
        ya, vk = 'getClickURLNum' in t, '%link1%' in t
        if net == 'yandex' and not ya: err.append('нет клика Яндекса: yandexHTML5BannerApi.getClickURLNum(1)')
        if net == 'vk' and not vk: err.append('нет клика VK: href="%link1%"')
        if net == 'vk' and ya: err.append('в архиве для VK остался код клика Яндекса')
        if net == 'yandex' and vk: err.append('в архиве для Яндекса остался код клика VK')
        if net == 'google': warn.append('код клика Google в справке не описан, проверьте загрузкой в кабинет')
        if (ya or vk) and not re.search(r'target=["\']_blank["\']', t): err.append('ссылка должна открываться в новом окне: target="_blank"')
    text = {n: b.decode('utf-8', 'replace') for n, b in files.items() if n.lower().endswith(('.html', '.css', '.js', '.svg', '.json'))}
    for n, t in text.items():
        for u in sorted(set(re.findall(r'(?:(?:src|href)\s*=\s*["\']|url\(\s*["\']?|@import\s+["\']|fetch\(\s*["\'])((?:https?:)?//[^"\')\s]+)', t))):
            (warn if net != 'vk' and re.search(r'yastatic\.net|yandex\.|googleapis\.com|gstatic\.com|2mdn\.net', u) else err).append('внешняя ссылка в %s: %s' % (n, u[:80]))
        if re.search(r'<(video|audio)\b', t, re.I): err.append('видео и звук запрещены: ' + n)
        if re.search(r'\balert\(|\beval\(', t): warn.append('подозрительный код (alert или eval) в ' + n)
        if re.search(r'infinite|repeat\s*:\s*-1', t): warn.append('бесконечная анимация в ' + n)
        base = os.path.dirname(n)
        for u in set(re.findall(r'(?:src=["\']|url\(\s*["\']?)([^"\')\s]+)', t)):
            if re.match(r'(data:|https?:|//|#|%|blob:)', u) or '$' in u or '+' in u: continue
            p = os.path.normpath(os.path.join(base, u.split('?')[0].split('#')[0]))
            if p not in files and n.lower().endswith(('.html', '.css', '.svg')): err.append('файл не найден: %s (в %s)' % (u, n))
    return err, warn

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder', nargs='?'); ap.add_argument('--check'); ap.add_argument('-o', '--output')
    ap.add_argument('--network', required=True, choices=RULES); ap.add_argument('--overwrite', action='store_true')
    a = ap.parse_args()
    if bool(a.folder) == bool(a.check): ap.error('укажите папку или --check архив')
    if a.check:
        with zipfile.ZipFile(a.check) as z:
            files = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir() and not JUNK.search(i.filename)}
        size = os.path.getsize(a.check); data = None
    else:
        if not a.output: ap.error('нужен -o out.zip')
        if os.path.exists(a.output) and not a.overwrite: ap.error('файл уже есть: %s (добавьте --overwrite)' % a.output)
        files = {}
        for d, ds, fs in os.walk(a.folder):
            ds[:] = sorted(x for x in ds if not x.startswith('.'))
            for f in sorted(fs):
                p = os.path.join(d, f); n = os.path.relpath(p, a.folder).replace(os.sep, '/')
                if JUNK.search(n) or n.lower().endswith('.zip'): continue
                with open(p, 'rb') as fh: files[n] = fh.read()
        for n in files:
            if n.lower().endswith('.html'):
                try: files[n] = click(files[n].decode('utf-8'), a.network).encode('utf-8')
                except UnicodeDecodeError: pass
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for n in sorted(files): z.writestr(n, files[n])
        data = buf.getvalue(); size = len(data)
    err, warn = check(files, size, a.network)
    print('%s: %.1f КБ, файлов %d' % (a.network, size/KB, len(files)))
    for e in err: print('  ОШИБКА: ' + e)
    for w in warn: print('  внимание: ' + w)
    if err: print('Не годен' + ('' if a.check else ', архив не записан')); return 1
    if data is not None:
        with open(a.output, 'wb') as fh: fh.write(data)
        print('Записан ' + a.output)
    print('Годен по проверенным пунктам'); return 0

if __name__ == '__main__': sys.exit(main())
