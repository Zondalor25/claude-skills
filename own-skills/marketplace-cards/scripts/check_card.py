#!/usr/bin/env python3
"""Проверка карточки товара для Wildberries и Ozon. Стандартная библиотека, без сети.
  check_card.py --market wb --title "…" --text opis.txt --slides slaidy.txt --images papka
Код выхода: 0 ошибок нет, 1 есть ошибки. Пределы собраны из вторичных источников 23.12.2026."""
import argparse, os, re, struct, sys

R = {'wb': dict(title=60, text=5000, photos=30, ext={'jpg', 'jpeg', 'png', 'webp'}, min=(700, 900)),
     'ozon': dict(title=200, text=None, photos=None, ext={'jpg', 'jpeg', 'png', 'webp', 'heic'}, min=None)}
MB = 1024 * 1024
BAD = [(r'\bхит(ы|ом|а|ов)?\b', 'оценка «хит»'), (r'\bтоп(-?\d+|овый|овая|овое|овые)?\b', 'оценка «топ»'), (r'(№|\bномер)\s*(1|один)\b(?!\d)', '«№ 1»'),
 (r'лидер\w*\s+продаж', '«лидер продаж»'), (r'\bлучш(ий|ая|ее|ие|его|ей|их)\b', 'оценка «лучший»'), (r'распродаж\w*|\bскидк\w*|\bакци(я|и|ю|ей)\b', 'скидки и акции'),
 (r'только\s+сегодня|успей\w*|торопи\w*', 'давление сроком'), (r'\d[\d\s]*(₽|руб(\.|л\w*)?(?!\w))', 'цена'),
 (r'(?<!\w)-\s?\d{1,2}\s?%', 'скидка в процентах'), (r'\b(купи(те)?|закажи(те)?|жми(те)?|переходи(те)?)\b', 'призыв к действию'),
 (r'(за|подарок\s+за|бонус\w*\s+за)\s+отзыв', 'награда за отзыв'), (r'продан[оы]\s+(уже\s+|более\s+)*\d', 'число продаж'),
 (r'https?://|www\.|\b[\w-]+\.(ru|com|рф)\b|t\.me/', 'ссылка'), (r'(\+7|\b8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}\b', 'телефон')]

def size(p):
    """Размер картинки из заголовка: PNG, JPEG, WEBP."""
    with open(p, 'rb') as f: b = f.read()
    if b[:8] == b'\x89PNG\r\n\x1a\n': return struct.unpack('>II', b[16:24])
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        k = b[12:16]
        if k == b'VP8X': return 1 + int.from_bytes(b[24:27], 'little'), 1 + int.from_bytes(b[27:30], 'little')
        if k == b'VP8L':
            n = int.from_bytes(b[21:25], 'little'); return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
        if k == b'VP8 ': w, h = struct.unpack('<HH', b[26:30]); return w & 0x3FFF, h & 0x3FFF
    if b[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF: i += 1; continue
            m = b[i+1]
            if m == 0xFF: i += 1; continue
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC): h, w = struct.unpack('>HH', b[i+5:i+9]); return w, h
            if m == 0x01 or 0xD0 <= m <= 0xD8: i += 2; continue
            i += 2 + struct.unpack('>H', b[i+2:i+4])[0]
    return None

def words(name, t, err):
    for rx, why in BAD:
        for m in re.finditer(rx, t, re.I): err.append('%s: %s, фрагмент «%s»' % (name, why, m.group(0).strip()))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--market', required=True, choices=R); ap.add_argument('--title'); ap.add_argument('--text')
    ap.add_argument('--slides'); ap.add_argument('--images'); a = ap.parse_args(); r = R[a.market]; err = []; warn = []
    if not (a.title or a.text or a.slides or a.images): ap.error('нечего проверять')
    if a.title:
        n = len(a.title); print('Название: %d из %d знаков' % (n, r['title'])); words('название', a.title, err)
        if n > r['title']: err.append('название длиннее на %d' % (n - r['title']))
        w = [x for x in re.findall(r'\w{4,}', a.title.lower())]; d = sorted({x for x in w if w.count(x) > 1})
        if d: warn.append('повторы в названии: ' + ', '.join(d))
    if a.text:
        t = open(a.text, encoding='utf-8').read(); print('Описание: %d знаков' % len(t)); words('описание', t, err)
        if r['text'] and len(t) > r['text']: err.append('описание длиннее %d' % r['text'])
        if re.search(r'(?:\b[\w-]+(?: [\w-]+)?, ){9,}', t): warn.append('в описании похоже на список ключевых слов через запятую')
    if a.slides: words('слайды', open(a.slides, encoding='utf-8').read(), err)
    if a.images:
        fs = sorted(f for f in os.listdir(a.images) if not f.startswith('.') and os.path.isfile(os.path.join(a.images, f))); print('Фото: %d' % len(fs))
        if not fs: err.append('в папке нет файлов')
        if r['photos'] and len(fs) > r['photos']: err.append('фото больше %d' % r['photos'])
        for f in fs:
            p = os.path.join(a.images, f); e = f.rsplit('.', 1)[-1].lower()
            if e not in r['ext']: err.append('%s: формат не подходит' % f); continue
            if os.path.getsize(p) > 10 * MB: err.append('%s: больше 10 МБ' % f)
            s = size(p)
            if not s: warn.append('%s: размер не прочитан' % f); continue
            if r['min'] and (s[0] < r['min'][0] or s[1] < r['min'][1]): err.append('%s: %d×%d меньше %d×%d' % ((f,) + tuple(s) + r['min']))
            if abs(s[0] / s[1] - .75) > .02: warn.append('%s: %d×%d, пропорция не 3:4' % (f, s[0], s[1]))
    for e in err: print('  ОШИБКА: ' + e)
    for w in warn: print('  внимание: ' + w)
    print('Есть ошибки' if err else 'Ошибок не найдено, сверьте пределы с кабинетом'); return 1 if err else 0

if __name__ == '__main__': sys.exit(main())
