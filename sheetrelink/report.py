"""Portable output. Every automatic link is shown once, under its old page."""

import csv
import json

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas


def write_results(result, old, new, folder):
    payload = json.dumps(result, indent=2, allow_nan=False)
    (folder / "pairs.json").write_text(payload + "\n", encoding="utf-8")
    with (folder / "pairs.csv").open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["source", "page", "status", "partner", "best_candidate",
                      "score", "rotate_after_ccw", "runner_up", "runner_up_score", "reason"])
        for side in ("before", "after"):
            for row in result[side]:
                best, second = (row["candidates"] + [{}, {}])[:2]
                out.writerow([side, row["page"], row["state"], row.get("partner"),
                              best.get("page"), best.get("score"), best.get("rotate_after_ccw"),
                              second.get("page"), second.get("score"), row.get("reason")])
    _review(result, old, new, folder / "review.pdf")


def _review(result, old, new, path):
    c = Canvas(str(path), pagesize=(760, 920), invariant=True, pageCompression=1)
    c.setTitle("SheetRelink / Pair review")
    ink, gray, green = "#14323B", "#4F6671", "#006B59"
    colors = {"paired": green, "unpaired": gray, "blank": gray, "review": "#9C4D02"}
    rows = [(False, r) for r in result["before"]]
    rows += [(True, r) for r in result["after"] if r["state"] != "paired"]
    paired = sum(r["state"] == "paired" for r in result["before"])
    total = (len(rows) + 5) // 6

    def text(x, y, value, size=11, color=ink, bold=False):
        c.setFillColor(HexColor(color))
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x, y, value)

    def box(x, y, w, h, color):
        c.setFillColor(HexColor(color))
        c.rect(x, y, w, h, fill=1, stroke=0)

    def thumb(x, y, preview, angle=0):
        if angle:
            preview = preview.rotate(angle, expand=True)
        c.drawImage(ImageReader(preview), x, y, 155, 92, preserveAspectRatio=True, anchor="c")

    for p in range(total):
        box(0, 800, 760, 120, "#103C42")
        text(30, 871, "SheetRelink", 26, "#FFFFFF", True)
        text(30, 833, "Drawing revision map", 16, "#CAF4DF")
        for k, (label, count) in enumerate([("Before", len(old)), ("After", len(new)),
                                              ("Pairs", paired)]):
            x = 445 + k * 99
            text(x, 867, str(count), 22, "#FFFFFF", True)
            text(x, 836, label, 12, "#CAF4DF")
        for x, title in [(30, "Before"), (222, "After"), (411, "Decision"), (543, "Evidence")]:
            text(x, 773, title, 12, gray, True)
        for n, (after_only, row) in enumerate(rows[6 * p:6 * p + 6]):
            top = 760 - n * 114
            box(28, top, 704, 1, "#D5E0E2")
            state = row["state"]
            color = colors[state]
            number = row["page"]
            x = 222 if after_only else 30
            thumb(x, top - 104, (new if after_only else old)[number - 1])
            label = ("After " if after_only else "Before ") + str(number)
            if state == "paired":
                partner = row["partner"]
                angle = row["candidates"][0]["rotate_after_ccw"]
                thumb(222, top - 104, new[partner - 1], angle)
                label = f"{number}  to  {partner}"
            else:
                text(51 if after_only else 243, top - 61, "No confirmed link", 11, gray)
            box(399, top - 78, 3, 46, color)
            text(411, top - 47, state.capitalize(), 15, color, True)
            text(411, top - 68, label, 12)
            if "reason" in row:
                text(411, top - 85, row["reason"], 10, color)
            if state == "blank":
                text(543, top - 55, "Too little usable ink", 11, gray)
            for idx, choice in enumerate(row["candidates"]):
                side = "Before" if after_only else "After"
                text(543, top - 39 - idx * 18, f"{side} {choice['page']}", 11, gray)
                text(629, top - 39 - idx * 18, f"{choice['score']:.3f}", 11, ink, idx == 0)
            if row["candidates"]:
                angle = row["candidates"][0]["rotate_after_ccw"]
                text(543, top - 79, f"After rotation: {angle} deg CCW", 10, gray)
        box(28, 69, 704, 1, "#D5E0E2")
        text(30, 46, "Only Paired rows link sheets. Scores rank candidates and do not measure accuracy.", 11, ink)
        footer = ("PDF annotations excluded in thumbnails. Verify links against original PDFs."
                  if result.get("render_options", {}).get("draw_annots") is False
                  else "Unresolved after pages follow the before set. Verify all links against the original PDFs.")
        text(30, 26, footer, 10, gray)
        text(675, 29, f"{p + 1} / {total}", 12, ink, True)
        c.showPage()
    c.save()
