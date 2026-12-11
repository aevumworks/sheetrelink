"""Original, reproducible vector fixtures. No external drawings or embedded fonts."""

from random import Random

from reportlab.pdfgen.canvas import Canvas

# All coordinates are in the same fictional 600 x 360 drawing space. Title
# blocks are deliberately generic so the task cannot be solved by page IDs.
BEFORE = [1, 2, 3, 4, 5, None]
AFTER = [3, 6, 1, 2, 5, 5, None]


def _plan(c, seed, revision):
    rng = Random(seed)
    c.setStrokeColorRGB(.24, .32, .39)
    c.setLineWidth(.75)
    c.rect(10, 10, 580, 340)
    c.line(10, 36, 590, 36)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(20, 20, "STUDIO  /  SCHEMATIC PLAN")
    c.drawRightString(578, 20, "ISSUE B" if revision else "ISSUE A")
    c.setDash(5, 4)
    c.setLineWidth(.4)
    for x in range(54, 570, 82):
        c.line(x, 53, x, 322)
        c.circle(x, 330, 5)
    c.setDash()
    # Split a floor plate recursively, with independent drawing and revision seeds.
    rooms = [(50, 64, 500, 240)]
    for _ in range(12):
        i = max(range(len(rooms)), key=lambda j: rooms[j][2] * rooms[j][3] * rng.uniform(.6, 1))
        x, y, w, h = rooms.pop(i)
        ratio = rng.uniform(.34, .66)
        if w > h * rng.uniform(.8, 1.5):
            a = round(w * ratio)
            rooms.extend([(x, y, a, h), (x + a, y, w - a, h)])
        else:
            a = round(h * ratio)
            rooms.extend([(x, y, w, a), (x, y + a, w, h - a)])
    for i, (x, y, w, h) in enumerate(rooms):
        c.setLineWidth(2.6)
        c.setStrokeColorRGB(.07, .16, .20)
        c.rect(x, y, w, h)
        c.setLineWidth(.85)
        if i % 4 == 0:
            c.rect(x + 5, y + 6, 25, h - 12)
            for k in range(1, 10):
                sy = y + 6 + k * (h - 12) / 10
                c.line(x + 5, sy, x + 30, sy)
        elif i % 4 == 1:
            c.circle(x + w / 2, y + h / 2, min(w, h) * .22)
        elif i % 4 == 2:
            c.rect(x + w * .27, y + h * .3, w * .46, h * .4)
        else:
            c.line(x + 6, y + 6, x + w - 6, y + h - 6)
            c.line(x + w - 6, y + 6, x + 6, y + h - 6)
        if revision and i == 9:
            c.setLineWidth(3)
            c.line(x + w / 2, y, x + w / 2, y + h)
            c.setStrokeColorRGB(.65, .24, .10)
            c.setLineWidth(1.5)
            c.ellipse(x - 8, y - 8, x + w + 8, y + h + 8)
    c.setStrokeColorRGB(.06, .14, .18)
    c.setLineWidth(4)
    c.rect(50, 64, 500, 240)


def write_set(path, sheets, revision=False, rotations=None, offsets=None):
    c = Canvas(str(path), invariant=True, pageCompression=1)
    for index, seed in enumerate(sheets):
        angle = (rotations or {}).get(index, 0)
        rotated = angle % 180 != 0
        w, h = (360, 600) if rotated else (600, 360)
        c.setPageSize((w, h))
        if seed is not None:
            if offsets:
                c.translate(*offsets[index])
            c.translate(w / 2, h / 2)
            c.rotate(angle)
            c.translate(-300, -180)
            _plan(c, seed, revision)
        c.showPage()
    c.save()


def example(folder):
    old, new = folder / "before.pdf", folder / "after.pdf"
    write_set(old, BEFORE)
    write_set(new, AFTER, revision=True, rotations={0: -90})
    return old, new
