"""Image Instagram Masimera (modèle fixe, 1080×1350), grec ou italien (--lang el|it).

Usage :
  python3 tools/insta_card.py --date 2026-12-13 --greek "«Ένιωσα σαν εγκληματίας»" \
      --en "“I felt like a criminal.”" --story "A 69-year-old farmer was fined €2,500 for selling his potatoes by the road." \
      [--photo photo.jpg] --out insta.jpg

Avec --photo : photo en haut (recadrée au centre), bandeau bleu en dessous.
Sans --photo : carte bleue avec la phrase grecque au centre.
Besoin de : pip install cairocffi pillow ; police Liberation Serif (sinon une police serif proche).
"""
import argparse, math, os, tempfile
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON = os.path.join(ROOT, 'icon-512.png')

W, H = 1080, 1350
PH = 640                    # hauteur de la photo
FOOT = 150                  # pied de page crème
M, R, K = 28, 40, 4         # cadre blanc : marge, rayon des coins, suréchantillonnage du masque
BLUE = (26/255, 86/255, 180/255); ORANGE = (212/255, 136/255, 6/255)
CREAM = (250/255, 247/255, 240/255); WHITE = (1, 1, 1); LIGHT = (0.85, 0.90, 1.0)
FONT = "Liberation Serif"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', default='el', choices=['el', 'it'])  # grec ou italien
    ap.add_argument('--date', required=True)          # AAAA-MM-JJ
    ap.add_argument('--greek', required=True)         # phrase du cours mise en avant (grec ou italien)
    ap.add_argument('--en', required=True)            # sa traduction anglaise
    ap.add_argument('--story', required=True)         # résumé anglais (1 à 2 phrases)
    ap.add_argument('--photo')
    ap.add_argument('--out', required=True)
    ap.add_argument('--frame', type=int, choices=[1, 2, 3],
                    help='épaisseur du cadre blanc (×1, ×2, ×3) ; par défaut selon le jour de la semaine')
    a = ap.parse_args()

    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)

    def rgb(col, al=1): c.set_source_rgba(*col, al)
    def font(size, bold=False, italic=False):
        c.select_font_face(FONT, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                           cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
    def tw(t): return c.text_extents(t)[4]
    def ctext(y, t): c.move_to((W - tw(t)) / 2, y); c.show_text(t)
    def rrect(x, y, w, h, r):
        c.new_sub_path(); c.arc(x+w-r, y+r, r, -math.pi/2, 0); c.arc(x+w-r, y+h-r, r, 0, math.pi/2)
        c.arc(x+r, y+h-r, r, math.pi/2, math.pi); c.arc(x+r, y+r, r, math.pi, 3*math.pi/2); c.close_path()
    def wrap(text, maxw):
        lines, cur = [], ''
        for w in text.split():
            t = (cur + ' ' + w).strip()
            if tw(t) <= maxw or not cur: cur = t
            else: lines.append(cur); cur = w
        return lines + ([cur] if cur else [])
    def fit(text, size, maxlines, maxw, minsize, **kw):
        """Plus grande taille (≤ size) où le texte tient en maxlines lignes."""
        while True:
            font(size, **kw); lines = wrap(text, maxw)
            if len(lines) <= maxlines or size <= minsize:
                n, w = len(lines), maxw          # équilibrer : lignes de longueur proche
                while n > 1 and w > 200 and len(wrap(text, w - 10)) == n: w -= 10
                return size, wrap(text, w)[:maxlines]
            size -= 4
    def badge(x, y):
        ic = cairo.ImageSurface.create_from_png(ICON)
        c.save(); c.translate(x + 12, y + 8); c.scale(64/512, 64/512); c.set_source_surface(ic, 0, 0); c.paint(); c.restore()
        rgb(WHITE); font(42, bold=True); c.move_to(x + 84, y + 54); c.show_text("Masimera")

    dd = a.date[8:10] + '.' + a.date[5:7]
    LANG = 'GREEK' if a.lang == 'el' else 'ITALIAN'
    TAG = 'A short story in simple ' + LANG.title() + ', every morning · Free'
    rgb(BLUE); c.paint()
    maxw = W - 2*M - 120

    if a.photo:
        im = ImageOps.exif_transpose(Image.open(a.photo)).convert('RGB'); iw, ih = im.size
        sc = max(W/iw, PH/ih); im = im.resize((round(iw*sc), round(ih*sc)), Image.LANCZOS)
        l, t = (im.width-W)//2, (im.height-PH)//2; im = im.crop((l, t, l+W, t+PH))
        tmp = tempfile.NamedTemporaryFile(suffix='.png', delete=False).name; im.save(tmp)
        c.set_source_surface(cairo.ImageSurface.create_from_png(tmp), 0, 0); c.rectangle(0, 0, W, PH); c.fill()
        os.unlink(tmp)
        rgb(ORANGE); c.rectangle(0, PH, W, 10); c.fill()
        rrect(40, 40, 300, 80, 40); rgb(BLUE); c.fill(); badge(40, 40)
        y = PH + 80
        rgb(ORANGE); font(30, bold=True); ctext(y, LANG + " OF THE DAY · " + dd); y += 100
        gs, gl = fit(a.greek, 82, 2, maxw, 54, bold=True)
        rgb(WHITE); font(gs, bold=True)
        for ln in gl: ctext(y, ln); y += gs * 1.12
        es, el = fit(a.en, 44, 1, maxw, 32, italic=True)
        rgb(LIGHT); font(es, italic=True); ctext(y - 6, el[0]); y += 72
        ss, sl = fit(a.story, 34, 2, maxw, 28)
        rgb(WHITE, 0.92); font(ss)
        for ln in sl: ctext(y, ln); y += ss * 1.35
    else:
        badge(40, 40)
        rgb(ORANGE); font(30, bold=True); t = LANG + " OF THE DAY · " + dd
        c.move_to(W - 60 - tw(t), 94); c.show_text(t)
        top, bottom = 180, H - FOOT - 60          # zone du texte, centrée verticalement
        gs, gl = fit(a.greek, 104, 3, maxw, 64, bold=True)
        es, el = fit(a.en, 50, 2, maxw, 34, italic=True)
        ss, sl = fit(a.story, 38, 3, maxw, 30)
        hgt = len(gl)*gs*1.15 + 30 + len(el)*es*1.25 + 70 + len(sl)*ss*1.35
        y = top + (bottom - top - hgt) / 2 + gs
        rgb(WHITE); font(gs, bold=True)
        for ln in gl: ctext(y, ln); y += gs * 1.15
        y += 30 - gs*0.15 + es*0.2
        rgb(LIGHT); font(es, italic=True)
        for ln in el: ctext(y, ln); y += es * 1.25
        y += 70 - es*0.25
        rgb(WHITE, 0.92); font(ss)
        for ln in sl: ctext(y, ln); y += ss * 1.35

    # pied de page
    rgb(ORANGE); c.rectangle(0, H-FOOT-10, W, 10); c.fill()
    rgb(CREAM); c.rectangle(0, H-FOOT, W, FOOT); c.fill()
    rgb((0.12, 0.12, 0.12)); font(32); c.move_to(60, H-62); c.show_text(TAG)
    rgb(BLUE); font(36, bold=True); t = "masimera.com"; c.move_to(W-60-tw(t), H-62); c.show_text(t)

    tmp = tempfile.NamedTemporaryFile(suffix='.png', delete=False).name; s.write_to_png(tmp)
    # cadre : lun 1, mar 3, mer 2, jeu 1, ven 3, sam 2, dim 3 (choix de l'utilisateur, 15/12)
    import datetime
    f = a.frame or [1, 3, 2, 1, 3, 2, 3][datetime.date.fromisoformat(a.date).weekday()]
    FM, FR = M * f, R + 14 * (f - 1)
    card = Image.open(tmp).convert('RGB').resize((W-2*FM, H-2*FM), Image.LANCZOS); os.unlink(tmp)
    mask = Image.new('L', ((W-2*FM)*K, (H-2*FM)*K), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, mask.width-1, mask.height-1], radius=FR*K, fill=255)
    mask = mask.resize(card.size, Image.LANCZOS)
    out = Image.new('RGB', (W, H), 'white'); out.paste(card, (FM, FM), mask)
    out.save(a.out, quality=92)
    print(a.out)


if __name__ == '__main__':
    main()
