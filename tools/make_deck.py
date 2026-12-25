"""Build docs/pitch-deck.pptx: the customer presentation, with speaker notes. Needs python-pptx."""
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hub import assess, config  # noqa: E402

INK, BRAND, SOFT, MUTED, WHITE, AMBER = (RGBColor.from_string(c) for c in ("17222B", "0F4C5C", "E3EEF0", "5A6872", "FFFFFF", "D9932B"))
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
TITLE_ONLY = prs.slide_layouts[5]


def write(shape, lines, size=20, color=INK, bold=False, gap=8, align=PP_ALIGN.LEFT):
    tf = shape.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        text, b, c, s = line if isinstance(line, tuple) else (line, bold, color, size)
        run = para.add_run()
        run.text = text
        run.font.size, run.font.bold, run.font.color.rgb, run.font.name = Pt(s), b, c, "Calibri"
        para.space_after, para.alignment = Pt(gap), align
    return shape


def box(s, x, y, w, h, lines, fill=None, **kw):
    if fill is None:
        return write(s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)), lines, **kw)
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    sh.shadow.inherit = False
    sh.text_frame.margin_left = sh.text_frame.margin_right = Inches(.2)
    sh.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    return write(sh, lines, **kw)


def slide(title, notes):
    s = prs.slides.add_slide(TITLE_ONLY)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(.7), Inches(.5), Inches(11.9), Inches(1)
    t.text_frame.word_wrap, t.text_frame.vertical_anchor = True, MSO_ANCHOR.TOP
    t.text = title
    for p in t.text_frame.paragraphs:
        p.alignment = 1
        for r in p.runs:
            r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(32), True, INK, "Calibri"
    box(s, .7, 6.95, 11.9, .35, "Brightwater Mechanical is a fictional customer. Figures are assumptions unless marked measured.", size=11, color=MUTED)
    s.notes_slide.notes_text_frame.text = notes
    return s


def arrow(s, x1, y1, x2, y2):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb, c.line.width = BRAND, Pt(2)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd", {"type": "triangle"}))


b = config.BUSINESS
case = assess.business_case(assess.Answers(company="B", contracts_per_month=b["contracts_per_month"], minutes_per_contract=b["manual_minutes_per_contract"], rework_percent=b["rework_rate"] * 100,
                                           rework_minutes=b["rework_minutes"], hourly_cost=b["loaded_hourly_cost"], days_to_first_contact=3.5, systems=3))

s = slide("Call every new customer within one day", "Open with the goal Dana gave us, not with the product. Ask: is that still the number you'd judge this on?")
s.background.fill.solid()
s.background.fill.fore_color.rgb = BRAND
s.shapes.title.top, s.shapes.title.height = Inches(2.4), Inches(1.4)
for r in s.shapes.title.text_frame.paragraphs[0].runs:
    r.font.size, r.font.color.rgb = Pt(46), WHITE
box(s, .7, 3.9, 11, 1, "A proposal for Brightwater Mechanical", size=24, color=SOFT)
for r in s.shapes[1].text_frame.paragraphs[0].runs:
    r.font.color.rgb = SOFT

s = slide("Today a new customer waits three and a half days for a first call", "Use their words. Pause after the Harbour Foods line and let Priya react. Ask Tom whether the missing contact still happens every week.")
for i, (n, t) in enumerate([("3.5 days", "from signing to the first call"), ("7 steps", "done by hand, with the customer typed in twice"), ("12%", "of contracts need fixing afterwards")]):
    box(s, .7 + i * 4.05, 1.9, 3.8, 2, [(n, True, BRAND, 40), (t, False, INK, 18)], fill=SOFT)
box(s, .7, 4.4, 11.9, 2, ["Harbour Foods Ltd and Harbor Foods Limited were billed as two customers for four months.", "The service desk often learns about a customer when that customer calls to complain."], size=20)

s = slide(f"That is about {case['hours_today']:.0f} staff hours a year", "Walk through the arithmetic slowly. If they disagree with an input, change it live on the Discover page. A number they corrected is a number they believe.")
box(s, .7, 1.9, 5.7, 4.2, [("The arithmetic", True, BRAND, 20), "540 contracts a year", "65 minutes of handling each", "Plus 90 minutes to fix 12% of them", (f"{case['hours_today']:.0f} hours, or ${case['cost_today']:,.0f}", True, INK, 24)], fill=SOFT, size=20)
box(s, 6.9, 1.9, 5.7, 4.2, [("What we left out", True, BRAND, 20), "Double billing, and the calls it causes", "Customers who wait and lose patience", "We couldn't put an honest number on these. You may be able to."], size=20)

s = slide("One hub does the retyping and asks people when it isn't sure", "Keep this to one minute. Trace the numbers with your finger. For Elise: nothing gets an admin login, and data only flows out of the CRM apart from the status.")
box(s, .7, 2.9, 2.7, 1.5, [("CRM", True, INK, 20), ("Sales closes the deal", False, MUTED, 15)], fill=SOFT)
box(s, 5.1, 2.1, 3.1, 3.1, [("Handoff hub", True, WHITE, 22), ("Checks the details", False, WHITE, 16), ("Looks for duplicates", False, WHITE, 16), ("Retries when a system is down", False, WHITE, 16)], fill=BRAND)
box(s, 9.9, 1.9, 2.7, 1.4, [("Billing", True, INK, 20), ("Customer created or linked", False, MUTED, 15)], fill=SOFT)
box(s, 9.9, 4.0, 2.7, 1.4, [("Service desk", True, INK, 20), ("Case opened, ready to call", False, MUTED, 15)], fill=SOFT)
arrow(s, 3.4, 3.35, 5.1, 3.35), arrow(s, 5.1, 4.0, 3.4, 4.0), arrow(s, 8.2, 2.7, 9.9, 2.6), arrow(s, 8.2, 4.5, 9.9, 4.7)
box(s, 3.4, 2.9, 1.7, .4, "Deal", size=14, color=MUTED), box(s, 3.4, 4.05, 1.7, .4, "Status", size=14, color=MUTED)
box(s, .7, 5.7, 11.9, .9, "People step in twice: to fill in missing details, and to decide possible duplicates.", size=20)

s = slide("Billing decides whether two customers are the same", "Switch to the live demo here if you can: close Harbor Foods, open Duplicates. Hand the decision to Priya: which would you choose?")
s.shapes.add_picture(str(ROOT / "docs/images/review.png"), Inches(.7), Inches(1.65), height=Inches(5.1))
box(s, 9.6, 1.8, 3.1, 4.5, ["The spelling differs, so the hub stops.", "It shows why it thinks they match.", "Your team decides, and the decision is recorded."], size=19, gap=16)

s = slide("When something breaks, the customer isn't lost", "For Elise. Offer to cause a failure live: take billing down in the sandbox, then close a deal. Doing it live is more convincing than this slide.")
for i, (a, c) in enumerate([("Billing is restarting", "The hub waits and tries again. Finished steps are not repeated."), ("The reply gets lost", "The hub finds the record it already made, so there is still only one customer."), ("It keeps failing", "IT sees which system, why, and what to do. A ticket collects the facts for them.")]):
    box(s, .7, 1.75 + i * 1.65, 4, 1.4, a, fill=BRAND, size=21, color=WHITE, bold=True)
    box(s, 4.7, 1.75 + i * 1.65, 7.9, 1.4, c, fill=SOFT, size=19)

s = slide("Six checks will tell us both whether it works", "Agree these before building. If they add a seventh, write it down now. All six pass on my test systems. That says nothing yet about yours, which is the reason for a proof of concept.")
for i, (name, owner, _) in enumerate(__import__("hub.poc", fromlist=["CRITERIA"]).CRITERIA):
    x, y = .7 + (i % 2) * 6.1, 1.75 + (i // 2) * 1.5
    box(s, x, y, 5.8, 1.25, [(name, True, INK, 17), (f"Matters most to {owner}", False, MUTED, 14)], fill=SOFT, gap=2)
box(s, .7, 6.3, 11.9, .5, "Measured: all six pass on the test systems. Yours come next.", size=18, color=BRAND, bold=True)

s = slide("The savings are real but modest at your size", "Say this plainly. Being the one to point out the weak spot earns trust. The cautious case takes over two years, so the decision rests on customer experience and double billing as much as on hours.")
rows = [("", *(c["name"].capitalize() for c in case["scenarios"])), ("Hours saved a year", *(f"{c['hours_saved']:.0f}" for c in case["scenarios"])), ("Net benefit a year", *(f"${c['net']:,.0f}" for c in case["scenarios"])),
        ("Build cost, once", *(f"${c['build']:,.0f}" for c in case["scenarios"])), ("Pays back in", *(f"{c['payback_months']:.0f} months" for c in case["scenarios"]))]
t = s.shapes.add_table(5, 4, Inches(.7), Inches(1.8), Inches(11.9), Inches(3.4)).table
for r, row in enumerate(rows):
    for c, v in enumerate(row):
        cell = t.cell(r, c)
        cell.text = v
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = BRAND if r == 0 else SOFT if r % 2 else WHITE
        para = cell.text_frame.paragraphs[0]
        para.alignment = 1 if c == 0 else 3
        for run in para.runs:
            run.font.size, run.font.bold, run.font.name, run.font.color.rgb = Pt(19), r == 0 or c == 0, "Calibri", WHITE if r == 0 else INK
box(s, .7, 5.5, 11.9, 1.2, "Volume changes this most. At 100 contracts a month, the same build cost covers more than twice the work.", size=20)

s = slide("A two-week proof of concept needs three things from you", "Stop talking after the ask. If they hesitate, find out which of the three is hard. It is usually the test accounts.")
for i, (n, t1, t2) in enumerate([("1", "Test accounts", "Limited logins for the CRM and service desk test systems. Owner: Elise"), ("2", "Two hours", "Priya and Marcus agree the field mapping and matching rules"), ("3", "A date", "30 minutes with everyone at the end of week two to look at the six checks")]):
    box(s, .7, 1.8 + i * 1.4, .9, 1.15, n, fill=BRAND, size=28, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    box(s, 1.6, 1.8 + i * 1.4, 11, 1.15, [(t1, True, INK, 20), (t2, False, MUTED, 17)], fill=SOFT, gap=2)
box(s, .7, 6.15, 11.9, .6, "Can we book the week-one session today?", size=22, color=BRAND, bold=True)

prs.save(ROOT / "docs" / "pitch-deck.pptx")
print(len(prs.slides), "slides")
