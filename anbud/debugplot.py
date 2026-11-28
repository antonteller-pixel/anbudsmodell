"""Enkel PNG-plot av geometrier för visuell kontroll."""
from PIL import Image, ImageDraw


def plot(layers, out, size=1600, bounds=None, width=2):
    """layers: lista av (geometrier, färg). Geometrier är shapely-objekt."""
    allg = [g for gs, _ in layers for g in gs]
    if bounds is None:
        xs = [b for g in allg for b in g.bounds]
        bounds = (min(xs[0::4]), min(xs[1::4]), max(xs[2::4]), max(xs[3::4]))
    x0, y0, x1, y1 = bounds
    sc = size / max(x1 - x0, y1 - y0)
    W, H = int((x1 - x0) * sc) + 20, int((y1 - y0) * sc) + 20
    im = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(im)
    T = lambda p: ((p[0] - x0) * sc + 10, (y1 - p[1]) * sc + 10)

    def draw(g, c):
        t = g.geom_type
        if t in ('Polygon',):
            d.polygon([T(p) for p in g.exterior.coords], fill=c)
            for r in g.interiors:
                d.polygon([T(p) for p in r.coords], fill='white')
        elif t in ('LineString', 'LinearRing'):
            d.line([T(p) for p in g.coords], fill=c, width=width)
        elif t == 'Point':
            x, y = T((g.x, g.y)); d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=c)
        elif hasattr(g, 'geoms'):
            for h in g.geoms:
                draw(h, c)
    for gs, c in layers:
        for g in gs:
            draw(g, c)
    im.save(out)
    return out
