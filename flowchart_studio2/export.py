"""Export through the shared legacy scene model; vector PDF and SVG."""
from pathlib import Path
from . import legacy

def export_scene(scene, filename, png_scale=2):
    extension = Path(filename).suffix.lower()
    if extension == '.svg':
        Path(filename).write_text(legacy.to_svg(scene), encoding='utf-8')
    elif extension == '.png':
        legacy.to_png(scene, filename, png_scale)
    elif extension == '.pdf':
        export_pdf(scene, filename)
    else:
        raise ValueError('Expected .pdf, .svg or .png')

def export_pdf(scene, filename, page='A4', landscape=False):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4, A3, landscape as rotate
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.colors import HexColor
    size = {'A4': A4, 'A3': A3}[page]
    if landscape:
        size = rotate(size)
    c = canvas.Canvas(str(filename), pagesize=size, pageCompression=1)
    font = 'Helvetica'
    for path in legacy.FONT_CANDIDATES:
        try:
            pdfmetrics.registerFont(TTFont('FCSUnicode', path))
            font = 'FCSUnicode'
            break
        except Exception:
            pass
    margin = 28
    scale = min((size[0] - 2*margin)/max(scene.w, 1),
                (size[1] - 2*margin)/max(scene.h, 1))
    c.translate(margin, size[1]-margin)
    c.scale(scale, -scale)
    for item in scene.items:
        kind = item[0]
        if kind in ('poly', 'line'):
            points = item[1]
            if not points: continue
            path = c.beginPath()
            path.moveTo(*points[0])
            for x,y in points[1:]: path.lineTo(x,y)
            if kind == 'poly': path.close()
            c.setLineWidth(item[4] if kind == 'poly' else item[3])
            c.setStrokeColor(HexColor(item[3] if kind == 'poly' else item[2]))
            if kind == 'poly': c.setFillColor(HexColor(item[2] or '#ffffff'))
            c.drawPath(path, fill=int(kind == 'poly'), stroke=1)
        elif kind == 'circle':
            _,x,y,r,fill,stroke = item
            c.setFillColor(HexColor(fill)); c.setStrokeColor(HexColor(stroke))
            c.circle(x,y,r,stroke=1,fill=1)
        elif kind == 'text':
            c.saveState()
            c.translate(item[1], item[2]); c.scale(1,-1)
            c.setFillColor(HexColor('#000000')); c.setFont(font, legacy.FS)
            c.drawCentredString(0, -legacy.FS/3, item[3])
            c.restoreState()
    c.showPage(); c.save()
