#!/usr/bin/env python3
"""
Build the one-page triage report as a PowerPoint file for Canva import.

Why a .pptx: Canva imports it as an editable design with real text boxes, which a
PDF or image does not. Upload it, fix the fonts if Canva asks, and it is ready.

    PYTHONPATH=/tmp/opencode/pylibs python3 tools/build-report-template.py

Writes triage/report-template.pptx (A4 portrait, 210 x 297 mm).
The copy is the filled fridge example, so the lengths are realistic. Overwrite it.
"""

import sys
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.util import Mm, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
    from pptx.enum.shapes import MSO_SHAPE
except ImportError:
    sys.exit("python-pptx missing: PYTHONPATH=/tmp/opencode/pylibs python3 ...")

try:
    from PIL import ImageFont
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

# ---------------------------------------------------------------- palette / type

INK = RGBColor(0x14, 0x18, 0x1D)
MUTED = RGBColor(0x5A, 0x64, 0x72)
ACCENT = RGBColor(0xB4, 0x53, 0x0A)
SANS = "Archivo"
MONO = "Space Mono"

TINT_WARM = RGBColor(0xFB, 0xF0, 0xE6)
TINT_GREY = RGBColor(0xF3, 0xF4, 0xF1)

PAGE_W, PAGE_H = 210.0, 297.0
MARGIN = 14.0
COL_W = PAGE_W - 2 * MARGIN

BODY_PT = 9.0
BODY_LEADING = 1.25
HEAD_PT = 7.5
HEAD_SPACE = Pt(6.5)
SECTION_GAP = 2.0  # mm between section blocks


# ---------------------------------------------------------------- measurement

_FONT_CACHE = {}
_FONT_PATHS = {
    False: "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    True: "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
}


def _font(pt, bold):
    if not HAVE_PIL:
        return None
    key = (round(pt, 2), bold)
    if key not in _FONT_CACHE:
        # measure at 4x pt for precision
        _FONT_CACHE[key] = ImageFont.truetype(_FONT_PATHS[bold], int(round(pt * 4)))
    return _FONT_CACHE[key]


def text_mm(text, pt, bold=False):
    f = _font(pt, bold)
    if f is None:
        # crude fallback: 0.5 em average advance
        return len(text) * pt * 0.5 * 0.3528
    return f.getlength(text) / 4.0 * 0.3528


def wrap_lines(text, pt, bold, width_mm):
    words = text.split()
    if not words:
        return 1
    lines, cur = 1, ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_mm(trial, pt, bold) <= width_mm:
            cur = trial
        else:
            lines += 1
            cur = w
    return lines


def block_height_mm(paras, width_mm):
    """paras: list of dicts {runs:[(text, style)], pt, lead, space_before}."""
    h = 0.0
    for p in paras:
        pt = p["pt"]
        lead = pt * p["lead"] * 0.3528
        # measure the paragraph as runs, weighted by the widest run size
        joined = " ".join(t for t, _ in p["runs"])
        widest = max(st.get("pt", p["pt"]) for _, st in p["runs"])
        lines = wrap_lines(joined, widest, p["runs"][0][1].get("bold", False), width_mm)
        h += lines * lead + p["space_before"]
    return h


# ---------------------------------------------------------------- pptx helpers


def add_rect(slide, x, y, w, h, fill, rounded=False, radius=0.18):
    shape = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape, Mm(x), Mm(y), Mm(w), Mm(h))
    if rounded:
        s.adjustments[0] = radius
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if s.has_text_frame:
        s.text_frame.word_wrap = True
    return s


def add_textbox(slide, x, y, w, h):
    tb = slide.shapes.add_textbox(Mm(x), Mm(y), Mm(w), Mm(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    return tb


def write_paras(tf, paras):
    first = True
    for p in paras:
        para = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        para.line_spacing = p["lead"]
        para.space_before = Mm(p["space_before"])
        para.space_after = Pt(0)
        para.alignment = p.get("align", None) or para.alignment
        for text, st in p["runs"]:
            run = para.add_run()
            run.text = text
            f = run.font
            f.name = st.get("font", SANS)
            f.size = Pt(st.get("pt", p["pt"]))
            f.bold = st.get("bold", False)
            f.color.rgb = st.get("color", INK)
            if st.get("caps"):
                f._rPr.set("spc", str(st.get("spc", 120)))


def para(text, pt=BODY_PT, lead=BODY_LEADING, bold=False, color=INK,
         space_before=0, font=SANS, caps=False, spc=120):
    return {
        "pt": pt, "lead": lead, "space_before": space_before,
        "runs": [(text, {"pt": pt, "bold": bold, "color": color, "font": font,
                         "caps": caps, "spc": spc})],
    }


def runs_para(runs, pt=BODY_PT, lead=BODY_LEADING, space_before=0):
    """runs: list of (text, overrides-dict)."""
    return {
        "pt": pt, "lead": lead, "space_before": space_before,
        "runs": [(t, {"pt": pt, **st}) for t, st in runs],
    }


# ---------------------------------------------------------------- content

SECTIONS = [
    ("1 / WHAT YOU TOLD ME", [
        para("Three-way fridge. Works on 240V at the park, won't cool on 12V while "
             "driving. Freezer seems okay. You're at Bargara and move on Friday."),
    ]),
    ("2 / WHAT I THINK IT IS", [
        para("The 12V element, or the 12V feed to the fridge is not reaching it.",
             bold=True),
        para("Confidence: Likely", pt=8.5, color=MUTED),
    ]),
    ("3 / WHY I THINK THAT", [
        para("It cools properly on 240V and the freezer is fine, so the gas circuit "
             "and the cooling unit are both healthy. That leaves the 12V side. In "
             "your photo 3 the fridge terminal block looks dry and undamaged, so I'd "
             "look at the element itself or at the supply \u2013 the fuse at the van "
             "end and the aux pin in your Anderson plug."),
    ]),
    ("4 / SAFETY AND TRAVEL", [
        runs_para([("Safe with limits. ", {"bold": True}),
                   ("Nothing here is a hazard. Run the fridge on gas while you're "
                    "travelling or on 240V when you're plugged in, and treat 12V as "
                    "unavailable. Shut the bottle before a tunnel or a ferry.", {})]),
    ]),
    ("5 / TRY THIS FIRST (FREE)", [
        para("1. Check the 12V fuse for the fridge in the van's fuse panel \u2013 if "
             "it's blown, that's your fault and a $5 fix."),
        para("2. With the van connected to the car and the engine running, test for "
             "12V at the fridge terminal block. No power there means the feed, not "
             "the element."),
        para("\u2192 Stop after 10 minutes. Don't pull the fridge out.", color=MUTED),
    ]),
    ("6 / WHAT IT'LL TAKE TO FIX", [
        para("Likely part: Dometic 12V element, 170W \u00b7 Dometic 2890170521"),
        para("Part price: about $150\u2013$200 supply only. If the feed is the fault "
             "instead, a fuse and a terminal: under $20.", pt=8.5, color=MUTED),
        para("Labour: 1\u20131.5 hours"),
        para("PRICE BAND: $250\u2013$450 fitted", pt=12, bold=True,
             color=ACCENT, space_before=0.8),
        para("Could go higher if: the feed has to be re-run from the tow plug."),
    ]),
    ("7 / DIY OR LICENSED?", [
        para("Mobile repairer \u2013 not a DIY job beyond the checks above.", bold=True),
        para("It's a fridge-out job and doesn't need a workshop or a licensed trade: "
             "no gas or 240V work involved."),
    ]),
]

BRIEF_LINES = [
    "2018 Jayco Silverline, Dometic RMD 8555 3-way fridge.",
    "Fault: cools on 240V, does not cool on 12V while driving. Freezer OK.",
    "Confirmed: gas circuit and cooling unit working on 240V.",
    "Suspected: 12V element or 12V supply/fuse.",
    "Photos and video available. Located Bargara, travelling Friday.",
    "Please quote supply and fit as one fitted price.",
]

CLOSING = [
    ("9 / WHAT WOULD CHANGE MY MIND", [
        para("If it also fails on gas, the cooling unit is suspect, and that's a $900+ "
             "job or a new fridge. Test it on gas before you spend anything."),
    ]),
    ("10 / IF IT TURNS OUT TO BE SOMETHING ELSE", [
        para("Message me. If I got it wrong, re-diagnosis is free and the $39 is "
             "refunded. If I can't give you a clear next step, you don't pay."),
    ]),
]


def build():
    prs = Presentation()
    prs.slide_width = Mm(PAGE_W)
    prs.slide_height = Mm(PAGE_H)
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    # header ------------------------------------------------------------
    kicker = add_textbox(slide, MARGIN, 13, COL_W, 6)
    write_paras(kicker.text_frame, [para("VANPULSE ASSESSMENT", pt=8, bold=True,
                                         color=ACCENT, caps=True, spc=160)])
    van = add_textbox(slide, MARGIN, 18, COL_W, 13)
    write_paras(van.text_frame, [para("2018 Jayco Silverline", pt=24, bold=True,
                                      lead=0.95)])
    meta = add_textbox(slide, MARGIN, 32, COL_W, 6)
    write_paras(meta.text_frame, [para(
        "Report T-014 \u00b7 12 Jan \u00b7 Prepared by Ben",
        pt=8.5, color=MUTED)])

    add_rect(slide, MARGIN, 39, COL_W, 0.8, ACCENT)

    # verdict strip -----------------------------------------------------
    chip_y, chip_h = 44, 10
    widths = [58, 58, 58]
    xs = [MARGIN, MARGIN + 58 + 4, MARGIN + 2 * (58 + 4)]
    chips = [
        ("SAFETY", "Safe with limits", TINT_WARM, ACCENT),
        ("CONFIDENCE", "Likely", TINT_GREY, MUTED),
        ("FIX", "$250\u2013$450", TINT_WARM, ACCENT),
    ]
    for x, w, (label, value, fill, tint) in zip(xs, widths, chips):
        shape = add_rect(slide, x, chip_y, w, chip_h, fill, rounded=True)
        tf = shape.text_frame
        tf.margin_left = Mm(4)
        tf.margin_right = Mm(3)
        tf.margin_top = Mm(1.8)
        tf.margin_bottom = Mm(1)
        tf.word_wrap = True
        write_paras(tf, [
            para(label, pt=6.5, bold=True, color=tint, caps=True, spc=140, lead=1.0),
            para(value, pt=8.5, bold=True, lead=1.05),
        ])

    # body, sections 1-7 ------------------------------------------------
    # shrink body size until it fits above the brief box
    avail = 176.0 - 56.0
    size = BODY_PT
    while True:
        total = sum(block_height_mm(paras, COL_W) + 3.4 + SECTION_GAP
                    for _, paras in SECTIONS)
        if total <= avail or size <= 8.2:
            break
        size -= 0.1
        for _, paras in SECTIONS:
            for p in paras:
                p["pt"] = max(size, p.get("min_pt", 0))
                for i, (t, st) in enumerate(p["runs"]):
                    if st.get("pt", BODY_PT) <= BODY_PT + 0.01:
                        st["pt"] = size

    y = 56.0
    for heading, paras in SECTIONS:
        h = block_height_mm(paras, COL_W)
        head = add_textbox(slide, MARGIN, y, COL_W, 4)
        write_paras(head.text_frame, [para(heading, pt=HEAD_PT, bold=True,
                                           color=ACCENT, caps=True, spc=100,
                                           lead=1.0)])
        body = add_textbox(slide, MARGIN, y + 3.4, COL_W, h)
        write_paras(body.text_frame, paras)
        y += 3.4 + h + SECTION_GAP
    body_end = y

    # section 8 + brief box --------------------------------------------
    brief_head_y = body_end + 0.5
    head = add_textbox(slide, MARGIN, brief_head_y, COL_W, 4)
    write_paras(head.text_frame, [para("8 / YOUR BRIEF \u2013 SEND THIS TO ANY REPAIRER",
                                       pt=HEAD_PT, bold=True, color=ACCENT,
                                       caps=True, spc=100, lead=1.0)])
    box_y = brief_head_y + 5.0
    box_h = 6 * (8.5 * 1.3 * 0.3528) + 5.6
    add_rect(slide, MARGIN, box_y, COL_W, box_h, TINT_GREY)
    brief = add_textbox(slide, MARGIN + 4, box_y + 2.6, COL_W - 8, box_h - 4)
    write_paras(brief.text_frame, [
        para(line, pt=8.5, lead=1.3, font=MONO, color=INK) for line in BRIEF_LINES
    ])

    # sections 9-10 -----------------------------------------------------
    y = box_y + box_h + 3.0
    for heading, paras in CLOSING:
        h = block_height_mm(paras, COL_W)
        head = add_textbox(slide, MARGIN, y, COL_W, 4)
        write_paras(head.text_frame, [para(heading, pt=HEAD_PT, bold=True,
                                           color=ACCENT, caps=True, spc=100,
                                           lead=1.0)])
        body = add_textbox(slide, MARGIN, y + 3.4, COL_W, h)
        write_paras(body.text_frame, paras)
        y += 3.4 + h + SECTION_GAP

    # footer ------------------------------------------------------------
    foot = add_textbox(slide, MARGIN, 246, COL_W, 16)
    write_paras(foot.text_frame, [para(
        "This is a remote opinion based on your description, photos and video. It is "
        "not an inspection or a certificate. Gas and electrical work must be carried "
        "out by a licensed tradesperson. Part prices are indicative retail at the time "
        "of writing, supply only, freight extra. Valid for 30 days.",
        pt=7, color=MUTED, lead=1.35)])
    sig = add_textbox(slide, MARGIN, 263, COL_W, 7)
    write_paras(sig.text_frame, [para("Ben \u00b7 0490 828 476", pt=9, bold=True)])

    # notes -------------------------------------------------------------
    notes = slide.notes_slide.notes_text_frame
    notes.text = (
        "Canva import: Upload this file, open it, then set the page size to A4 "
        "(210 x 297 mm) if Canva asks. Fonts are Archivo and Space Mono - both are "
        "in Canva. If a box shows a substitute font, select all and reapply.\n"
        "Colours: ink #14181D, secondary #5A6472, accent #B4530A, "
        "tint #FBF0E6 / #F3F4F1.\n"
        "Duplicate the page per job. The copy here is the filled fridge example - "
        "overwrite it, don't rewrite the structure."
    )

    prs.core_properties.title = "Triage report - one page"
    prs.core_properties.author = "Ben"

    out = Path(__file__).resolve().parent.parent / "triage" / "report-template.pptx"
    prs.save(out)
    print(f"saved {out}")
    print(f"body size used: {size:.1f}pt, sections 1-7 end at {body_end:.0f}mm, "
          f"brief box {box_y:.0f}-{box_y + box_h:.0f}mm")
    if not HAVE_PIL:
        print("warning: PIL not found, layout heights are estimates")


if __name__ == "__main__":
    build()
