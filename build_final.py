"""Stage 2 final decks (up to 12 slides each), built on the official template's look.
Usage: python build_final.py p6|p2 OUT.pptx
Screenshots come from the browser checks of the PUBLIC demos (made-up data only):
  $OEH_SHOTS/GridSathi_ui_check_p6/*.png and $OEH_SHOTS/GridSathi_ui_check/*.png  (OEH_SHOTS defaults to ~/Downloads).
Every number is an aggregate from the technical notes (Terms 8.8); workings are in the speaker notes."""
import copy, io, os, re, sys
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as C
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches as I, Pt
from lxml import etree

NAVY = C(0x22, 0x30, 0x65); INK = C(0x1F, 0x29, 0x37); ORG = C(0xDB, 0x5E, 0x31); CARD = C(0xF3, 0xF6, 0xFA)
BLUE = C(0xE6, 0xF3, 0xFA); GREY = C(0x6B, 0x72, 0x80); LGREY = C(0xB8, 0xBF, 0xCA); WHITE = C(255, 255, 255); SERIES = C(0x34, 0x50, 0x9C)
ROOT = Path(__file__).resolve().parent
SHOTS = Path(os.environ.get("OEH_SHOTS", Path.home() / "Downloads"))
OERC = "https://www.orierc.org/CuteSoft_Client/writereaddata/upload/"
URL = {"FY27": OERC + "DISCOM_TARIFF_ORDER_FY_2026-27.pdf", "FY26": OERC + "DISCOM_TARIFF_ORDER_FY_2025-26.pdf",
       "GS": "https://www.tpcentralodisha.com/pdf/customerzone/tariff_regulations/performance/Guaranteed_Standards22_23.pdf",
       "REV": OERC + "PerfomanceTPCODLuptoMar2026.pdf"}
TEXT = []   # every visible sentence, for the comma check


class Deck:
    def __init__(self, n_total):
        self.p = Presentation(ROOT / "official" / "Stage1-template.pptx"); self.N = n_total
        L = self.p.slides._sldIdLst
        for e in list(L)[1:]: self.p.part.drop_rel(e.rId); L.remove(e)
        self.n = 1

    # ---------- slide frame ----------
    def slide(self, tag, title, notes=""):
        s = self.p.slides.add_slide(self.p.slide_layouts[2]); self.n += 1; self.s = s
        ph = next(iter(s.placeholders), None)
        if ph is not None: ph.left, ph.top, ph.width, ph.height = I(.5), I(.5), I(9), I(.55); self.text(ph.text_frame, title, 26, NAVY, bold=True)
        else: self.box(.5, .5, 9, .55, title, 26, NAVY, bold=True)
        self.box(.5, .26, 6, .22, tag.upper(), 10, ORG, bold=True, spacing=True)
        self.box(6.5, 5.22, 3, .2, f"Final submission · slide {self.n} of {self.N}", 8, GREY, align=PP_ALIGN.RIGHT)
        if notes: s.notes_slide.notes_text_frame.text = notes
        return s

    def text(self, tf, txt, size, col=INK, bold=False, align=None, spacing=False, count=True):
        tf.word_wrap = True; q = tf.paragraphs[0]
        for r in list(q.runs): r._r.getparent().remove(r._r)
        parts = txt if isinstance(txt, list) else [txt]
        for k, part in enumerate(parts):
            q = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            if align is not None: q.alignment = align
            if k: q.space_before = Pt(4)
            for seg, b in self.bold_split(part):
                r = q.add_run(); r.text = seg; r.font.size = Pt(size); r.font.name = "Calibri"; r.font.color.rgb = col; r.font.bold = bold or b
                if spacing: r.font._element.set("spc", "100")
            if count: TEXT.append(part.replace("**", ""))

    @staticmethod
    def bold_split(t):
        out = []; b = False
        for seg in t.split("**"):
            if seg: out.append((seg, b))
            b = not b
        return out

    def box(self, x, y, w, h, txt, size=12, col=INK, bold=False, align=None, spacing=False, anchor=MSO_ANCHOR.TOP, count=True):
        b = self.s.shapes.add_textbox(I(x), I(y), I(w), I(h)); f = b.text_frame
        f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0; f.vertical_anchor = anchor
        self.text(f, txt, size, col, bold, align, spacing, count); return b

    def rect(self, x, y, w, h, fill=CARD, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, adj=.06):
        r = self.s.shapes.add_shape(shape, I(x), I(y), I(w), I(h))
        if shape == MSO_SHAPE.ROUNDED_RECTANGLE: r.adjustments[0] = adj
        r.fill.solid(); r.fill.fore_color.rgb = fill; r.shadow.inherit = False
        if line: r.line.color.rgb = line; r.line.width = Pt(.75)
        else: r.line.fill.background()
        return r

    def card(self, x, y, w, h, num, label, body, size=12, fill=CARD):
        self.rect(x, y, w, h, fill)
        if num:
            self.rect(x + .2, y + .16, .28, .28, NAVY, shape=MSO_SHAPE.OVAL)
            self.box(x + .2, y + .16, .28, .28, str(num), 10, WHITE, True, PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, count=False)
        lx = x + (.58 if num else .2)
        self.box(lx, y + .16, w - (lx - x) - .15, .28, label, 13, NAVY, True, anchor=MSO_ANCHOR.MIDDLE)
        self.box(x + .2, y + .56, w - .4, h - .66, body, size)

    def tile(self, x, y, w, h, label, value, body, size=10):
        self.rect(x, y, w, h)
        self.box(x + .18, y + .12, w - .3, .22, label, 10, ORG, True)
        self.box(x + .18, y + .34, w - .3, .45, value, 22, NAVY, True)
        self.box(x + .18, y + .84, w - .3, h - .9, body, size)

    def source(self, txt, links):
        b = self.box(5.2, .22, 4.3, .5, txt, 8.5, INK, align=PP_ALIGN.RIGHT, count=False)
        q = b.text_frame.paragraphs[0]; r0 = q.runs[0]; whole = r0.text
        parts = [x for x in re.split("(" + "|".join(map(re.escape, links)) + ")", whole) if x]
        r0.text = parts[0]; prev = r0
        for k in parts[1:]:
            c = copy.deepcopy(r0._r); prev._r.addnext(c); prev = [r for r in q.runs if r._r is c][0]; prev.text = k
        for r in q.runs:
            if r.text in links: r.hyperlink.address = links[r.text]

    def picture(self, path, crop, x, y, w=None, h=None, caption=None, link=None):
        im = Image.open(path).crop(crop); buf = io.BytesIO(); im.save(buf, "PNG"); buf.seek(0)
        pic = self.s.shapes.add_picture(buf, I(x), I(y), I(w) if w else None, I(h) if h else None)
        pic.line.color.rgb = LGREY; pic.line.width = Pt(.75)
        if caption:
            cb = self.box(x, y + pic.height / 914400 + .05, pic.width / 914400, .2, caption, 8.5, GREY)
            if link: r = cb.text_frame.paragraphs[0].add_run(); r.text = link; r.font.size = Pt(8.5); r.font.color.rgb = NAVY; r.hyperlink.address = "https://" + link
        return pic

    def table(self, x, y, w, rows, widths, size=10, bold_rows=(), head_fill=NAVY):
        t = self.s.shapes.add_table(len(rows), len(rows[0]), I(x), I(y), I(w), I(.3 * len(rows))).table
        tblPr = t._tbl.tblPr; tblPr.set("bandRow", "0"); tblPr.set("firstRow", "0")
        for j, cw in enumerate(widths): t.columns[j].width = I(cw)
        for i, row in enumerate(rows):
            t.rows[i].height = I(.28)
            for j, v in enumerate(row):
                c = t.cell(i, j); c.margin_left = c.margin_right = I(.08); c.margin_top = c.margin_bottom = I(.03)
                c.fill.solid(); c.fill.fore_color.rgb = head_fill if i == 0 else (CARD if i % 2 else WHITE)
                self.text(c.text_frame, str(v), size, WHITE if i == 0 else INK, bold=(i == 0 or i in bold_rows), count=False)
        return t

    def bars(self, x, y, w, h, cats, series, fmt='0.00', colours=(LGREY, SERIES), legend=True, horizontal=True, size=10, highlight=None):
        cd = CategoryChartData(); cd.categories = cats
        for name, vals in series: cd.add_series(name, vals)
        ch = self.s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED, I(x), I(y), I(w), I(h), cd).chart
        ch.font.size = Pt(size); ch.font.name = "Calibri"; ch.font.color.rgb = INK
        ch.has_title = False; ch.has_legend = legend and len(series) > 1
        if ch.has_legend: ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(size)
        va = ch.value_axis; va.visible = False; va.has_major_gridlines = False
        ca = ch.category_axis; ca.format.line.color.rgb = LGREY; ca.has_major_gridlines = False; ca.tick_labels.font.size = Pt(size)
        if horizontal: ca.reverse_order = True   # first category on top
        plot = ch.plots[0]; plot.gap_width = 60; plot.overlap = -10
        for k, s in enumerate(ch.series):
            s.format.fill.solid(); s.format.fill.fore_color.rgb = colours[k % len(colours)]
            s.data_labels.show_value = True; s.data_labels.number_format = fmt; s.data_labels.number_format_is_linked = False
            s.data_labels.font.size = Pt(size); s.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
            if highlight is not None:
                for i in range(len(cats)):
                    pt = s.points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = SERIES if i == highlight else LGREY
        return ch

    def flow(self, items, y, h=.6, x0=.5, x1=9.5, gap=.22, size=10):
        """items: (text, fill, fg). Boxes left to right with arrows."""
        w = (x1 - x0 - gap * (len(items) - 1)) / len(items); xs = []
        for k, (t, f, g) in enumerate(items):
            x = x0 + k * (w + gap); xs.append(x)
            b = self.rect(x, y, w, h, f, NAVY, adj=.12); tf = b.text_frame; tf.margin_left = tf.margin_right = I(.05)
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE; self.text(tf, t, size, g, align=PP_ALIGN.CENTER)
            if k: self.arrow(x - gap, y + h / 2, x, y + h / 2)
        return xs, w

    def arrow(self, x1, y1, x2, y2, col=NAVY):
        c = self.s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2)); c.line.color.rgb = col; c.line.width = Pt(1.25)
        etree.SubElement(c.line._get_or_add_ln(), qn("a:tailEnd")).set("type", "triangle")

    def title_slide(self, problem, pitch, notes=""):
        s = self.p.slides[0]
        def by(name): return next(x for x in s.shapes if x.name == name)
        def put(shape, txt, size=None):
            q = shape.text_frame.paragraphs[0]; r = q.runs[0] if q.runs else q.add_run()
            for x in q.runs[1:]: x._r.getparent().remove(x._r)
            r.text = txt; r.font.color.rgb = INK
            if size: r.font.size = Pt(size)
        tag = by("Stage tag"); q = tag.text_frame.paragraphs[0]; q.runs[0].text = "STAGE 2 · FINAL SUBMISSION"
        fq = by("Footer slide counter").text_frame.paragraphs[0]; fq.runs[0].text = f"Final submission · slide 1 of {self.N}"
        for x in fq.runs[1:]: x._r.getparent().remove(x._r)
        for x in q.runs[1:]: x._r.getparent().remove(x._r)
        for i in (5, 6, 10, 31):   # logo placeholder box, its text and the word-budget hints (as in Stage 1)
            e = next((x for x in s.shapes if x.shape_id == i), None)
            if e is not None: e._element.getparent().remove(e._element)
        ids = {x.shape_id: x for x in s.shapes}
        put(ids[13], "GridSathi"); put(ids[16], "Independent professional"); put(ids[19], problem)
        put(ids[22], pitch, 9.5); put(ids[25], "Independent professional"); put(ids[28], "5DH9-J64H")
        t = next(x for x in s.shapes if x.has_table).table
        for r in list(t._tbl.tr_lst)[2:]: t._tbl.remove(r)
        for c, v in enumerate(("Sushil Behera, Dhenkanal", "Team lead, builder", "Independent")):
            q = t.cell(1, c).text_frame.paragraphs[0]; r = q.runs[0] if q.runs else q.add_run(); r.text = v; r.font.color.rgb = INK
        for e in s._element.iter(qn("p:cNvPr")):
            if re.match("Prompt|Word budget", e.get("name", "")): e.set("name", "Answer text %s" % e.get("id"))
        s.notes_slide.notes_text_frame.text = notes
        TEXT.append(pitch)

    def save(self, out, title):
        self.p.core_properties.title = title; self.p.save(out)


def irr(net):
    lo, hi = -.99, 5
    for _ in range(200):
        m = (lo + hi) / 2
        if sum(v / (1 + m) ** k for k, v in enumerate(net)) > 0: lo = m
        else: hi = m
    return lo


def lakh(v): return "₹0" if round(v) == 0 else ("₹%d lakh" % round(v) if v > 0 else "−₹%d lakh" % round(-v))


# =====================================================================================  P6
def p6(out):
    d = Deck(11); sh = SHOTS / "GridSathi_ui_check_p6"; DEMO = "odisha-energy-hackathon-p6-dashboard.streamlit.app"
    d.title_slide("6. Consumer Grievance Intelligence System",
                  "A complaint desk for DISCOM officers: it ranks likely emergencies, flags deadline risks and files confident complaints automatically, from intake fields alone.",
                  "Stage 2 final deck. Every figure is an aggregate from the technical note (Terms 8.8). Screenshots come from the public demo on made-up complaints.")

    d.slide("Problem understanding", "The problem and what the data allowed",
            "18 lakh = fuse-off 10,01,650 + line breakdown 3,12,718 + major breakdown 15,295 + transformer failure 8,589 + bill complaints 4,64,995 = 18,03,247 cases "
            "across four DISCOMs in 2022-23 (OERC, performance on affidavit). TPCODL bill complaints: 37,604 of 1,12,476 resolved on time. Deaths FY26: TPCODL 31, TPNODL 19, "
            "TPSODL 6, TPWODL 24 (OERC reviews, May 2026), staff included. Released data: 742,132 training + 91,685 validation + 122,466 hidden-test complaints = 956,283.")
    d.card(.5, 1.2, 4.4, 1.85, 1, "Who it affects", "DISCOMs handled **18 lakh** outage and billing cases in 2022-23¹. Electrical accidents killed **80 people** in FY26²: danger cannot wait.", 13)
    d.card(5.1, 1.2, 4.4, 1.85, 2, "How it is handled now", "Complaints are sorted by hand (Applicant Guide). TPCODL resolved 33% of bill complaints on time¹.", 13)
    d.card(.5, 3.2, 4.4, 1.85, 3, "What the released data holds", "9.6 lakh complaints, April 2025 to March 2026. **No complaint text:** only time, channel, place, segment and consumer category.", 13)
    d.card(5.1, 3.2, 4.4, 1.85, 4, "So we built an intake model", "The moment a complaint arrives: type, office, sub-type and hours to close; an emergency watch list; a deadline-risk flag; safe automation.", 13, BLUE)
    d.source("OERC: ¹2022-23 standards; ²FY26 reviews", {"¹2022-23 standards": URL["GS"], "²FY26 reviews": URL["REV"]})

    d.slide("What we built", "A complaint desk for section officers",
            "Screenshot from the public demo on made-up complaints (IDs SYN6...). The same code runs on the real masked complaints on the team's own computer only.")
    d.picture(sh / "01_replay_day.png", (340, 110, 1340, 940), .5, 1.15, h=3.75, caption="Public demo on made-up complaints: ", link=DEMO)
    lanes = [("Emergency watch list", "ranked; a person decides"), ("Needs an officer", "ranked by deadline risk"),
             ("Filed automatically", "only when confident; never an emergency"), ("Outage bursts", "3+ complaints from a section in an hour: one fault, one crew"),
             ("Decisions log", "every confirm or override is saved")]
    for k, (a, b) in enumerate(lanes):
        y = 1.15 + k * .76; d.rect(5.2, y, 4.3, .66)
        d.box(5.38, y + .08, 4.0, .25, a, 12, NAVY, True); d.box(5.38, y + .34, 4.0, .3, b, 10.5)

    d.slide("Technical approach", "How it works",
            "Model: scikit-learn HistGradientBoostingClassifier with native categories; rare types weighted by inverse frequency (square root); per-type log offsets tuned on December for macro-F1. "
            "Burst counts: complaints from the same section, sub-division and division in the previous 15, 60, 180 and 1,440 minutes, by channel. "
            "Hours: type probabilities with training weights removed, mixed over each type's recent hour distribution; we take the value with the lowest expected absolute error.")
    W, B, O = (WHITE, INK), (NAVY, WHITE), (C(0xFB, 0xE4, 0xDA), INK)
    d.flow([("Complaint arrives: time, channel, place, category", *W), ("Intake features + burst counts (15 min to 1 day)", *W),
            ("Gradient-boosted models", *B), ("Type → office rule, sub-type, hours", *W), ("Lanes on the desk", *W), ("Officer confirms or overrides", *O)], 1.25, .75, size=10)
    d.box(.5, 2.1, 9, .25, "Beside the type model: an emergency score, a deadline-breach risk and a confidence gate for automation. Overrides go to the decisions log as new labels.", 11, GREY)
    d.card(.5, 2.6, 2.9, 2.45, 1, "Office follows type", "In every labelled month the office is fixed by the type. We predict the type and map it: one model routes.", 14)
    d.card(3.55, 2.6, 2.9, 2.45, 2, "Bursts see outages", "Many calls from one section within an hour are the signature of an area outage. Intake counts let the model see it.", 14)
    d.card(6.6, 2.6, 2.9, 2.45, 3, "Honest testing", "Trained April to November 2025. Every threshold set on December. Reported once on January 2026, which no setting had seen.", 14, BLUE)

    d.slide("Results on unseen data", "January 2026: 47,070 complaints no setting had seen",
            "Simple rules: type by channel (macro-F1 0.296; organiser baseline about 0.29); office by the same rule (0.659); breach by the past rate of the TRUE type (0.526, optimistic). "
            "Office accuracy is 0.4 points below the simple rule (0.984 against 0.988) while office macro-F1 is higher. Resolution hours MAE 113.2 h against 120.3 h for one number for all. "
            "Hidden test file for February-March: 122,466 rows, passes every Data Guide rule.")
    d.box(.5, 1.15, 4.8, .25, "GridSathi against the simple rule (higher is better)", 12, NAVY, True)
    d.bars(.4, 1.4, 5.0, 3.0, ["Complaint type, macro-F1", "Office, macro-F1", "Deadline breach, avg. precision"],
           [("Simple rule", (.296, .659, .526)), ("GridSathi", (.466, .735, .683))])
    d.box(.5, 4.5, 4.8, .55, "Hours to close: mean error 113 h against 120 h. Many complaints are closed in bulk on single days, which limits any intake model.", 10, GREY)
    for k, (lab, val, body) in enumerate([("Filed automatically", "20.8%", "of complaints at **95.6%** accuracy. Never an emergency."),
                                          ("Emergency watch list", "71%", "of emergencies caught at 65 flags per 1,000 complaints."),
                                          ("Deadline flags", "72%", "of flags are real misses (base rate 48%).")]):
        d.tile(5.7, 1.15 + k * 1.32, 3.8, 1.2, lab, val, body, 10.5)

    d.slide("Honest limits", "Emergencies need the complaint's words",
            "Emergency model average precision 0.165 against 0.003 for chance (55 times). Recall and alerts per 1,000 on January: 0.53 to 0.62 at 30 to 40; 0.71 at 65; 0.82 to 0.84 at 140 to 150; 0.92 at about 400. "
            "Sub-type weak spots: Arrears wrong F1 0.00, High Voltage 0.03. Knowing the true type still gives 98.9 h mean error on hours because of bulk closures (20,703 on 10 August 2025).")
    d.box(.5, 1.15, 4.8, .25, "Alerts per 1,000 complaints to reach each catch rate", 12, NAVY, True)
    d.bars(.4, 1.4, 5.0, 3.1, ["Catch 53-62%", "Catch 71% (on screen)", "Catch 82-84%", "Catch 92%"], [("Alerts per 1,000", (35, 65, 145, 400))], fmt="0", highlight=1)
    d.card(5.7, 1.15, 3.8, 1.25, None, "The model ranks well", "Emergencies rank 55 times better than chance. A watch list, not a promise of recall.", 11)
    d.card(5.7, 2.5, 3.8, 1.25, None, "95-99% needs text", "Without words no model tells a fallen wire from a routine fuse call on the same street.", 11)
    d.card(5.7, 3.85, 3.8, 1.2, None, "Our recommendation", "Add an emergency option to the IVRS menu and the app or send the text to the model.", 11, BLUE)

    d.slide("Explainable, with a person in charge", "Every complaint opens a card",
            "The card shown is a made-up complaint from the public demo. In replay (January) the card shows the true answer; live (February-March) does not.")
    d.picture(sh / "02_complaint_card.png", (340, 960, 1340, 1360), .5, 1.2, w=6.2, caption="Public demo on made-up complaints: ", link=DEMO)
    for k, (a, b) in enumerate([("Prediction", "type, sub-type, office and confidence"), ("Why", "what this channel and this section usually bring, plus any burst"),
                                ("Deadline", "expected hours against the OERC limit"), ("Decision", "confirm or override; saved to an append-only log")]):
        y = 1.2 + k * .95; d.rect(6.95, y, 2.55, .85)
        d.box(7.1, y + .08, 2.3, .25, a, 12, NAVY, True); d.box(7.1, y + .34, 2.3, .5, b, 10)
    d.box(.5, 4.2, 6.2, .8, "Replay mode shows the true answer beside each prediction, so officers and the jury see where the model is right and where it is wrong.", 11)

    d.slide("Innovation", "What is new",
            "Rules search: TF-IDF retrieval over public OERC PDFs (tariff orders FY27 and FY26, guaranteed standards 2022-23); 15 of 15 test questions have the right page in the top 3.")
    for k, (a, b) in enumerate([("Routing as a rule found in the data", "Office follows type in every labelled month, so routing needs no second model and cannot contradict the type."),
                                ("Intake can see outages", "Burst counts by section, sub-division and division turn many calls into one fault and one crew."),
                                ("Hours built for bulk closures", "Type probabilities mixed over recent closing habits; we choose the value with the lowest expected error."),
                                ("Rules with the page cited", "Officers ask about time limits and get the OERC passage and page. It generates nothing.")]):
        d.card(.5 + (k % 2) * 4.6, 1.2 + (k // 2) * 1.95, 4.4, 1.8, k + 1, a, b, 15)

    cases, auto, mins, wage = 1803247, .208, 3, 100
    hrs = cases * auto * mins / 60; val = hrs * wage / 1e5
    d.slide("Impact", "Value measured, not assumed",
            f"Staff time: 18,03,247 cases (OERC 2022-23) x 20.8% measured automation x 3 minutes = {hrs:,.0f} hours = Rs {val:.1f} lakh at an assumed Rs 100 an hour. "
            "Low (2 minutes) Rs 12.5 lakh; high (4 minutes) Rs 25.0 lakh. Running cost Rs 24 lakh a year (assumed: support and hosting, four DISCOMs). "
            "With text, the Stage 1 assumption of 60% automation gives Rs 54 lakh (low Rs 24 lakh, high Rs 84 lakh).")
    d.tile(.5, 1.2, 2.9, 1.75, "Money (₹ per year)", f"₹{val:.1f} lakh", "Staff time at an assumed ₹100/hour. Low ₹12.5 lakh, high ₹25.0 lakh.")
    d.tile(3.55, 1.2, 2.9, 1.75, "Time (hours per year)", f"{hrs:,.0f}", "18.03 lakh cases¹ × 20.8% measured × 3 minutes.")
    d.tile(6.6, 1.2, 2.9, 1.75, "With complaint text", "₹54 lakh", "Stage 1 assumption of 60% automation. Low ₹24 lakh, high ₹84 lakh.")
    d.card(.5, 3.15, 4.4, 1.9, None, "Not counted in rupees", "Deadline flags before the deadline, outage bursts sent to one crew and an emergency list ranked 55 times better than chance.", 14)
    d.card(5.1, 3.15, 4.4, 1.9, None, "What it means", "On intake fields alone staff time covers about **three-quarters** of the assumed ₹24 lakh running cost. Complaint text is the step change.", 14, BLUE)
    d.source("¹OERC 2022-23 standards", {"¹OERC 2022-23 standards": URL["GS"]})

    cost = [8, 12, 16, 24]; full = [0, 8.05, 24.9, 43.9]   # Stage 1 ramp at Rs 54 lakh: half TPCODL; + half TPNODL; + half of the other two
    s_in = [x * val / 54 for x in full]; s_tx = full
    n_in = [b - a for a, b in zip(cost, s_in)]; n_tx = [b - a for a, b in zip(cost, s_tx)]
    roi_in, roi_tx = sum(n_in) / sum(cost), sum(n_tx) / sum(cost); be = sum(cost) / sum(s_tx) * .60
    d.slide("Business case and commercial viability", "Business case: intake only and with text",
            f"All costs assumed, as in Stage 1: MVP Rs 8 lakh; Rs 12 lakh a year for TPCODL plus Rs 4 lakh per added DISCOM. Ramp as Stage 1: year 1 half TPCODL; year 2 TPCODL + half TPNODL; "
            f"year 3 both + half of the other two. Intake-only savings scale the Stage 1 ramp by {val:.1f}/54. Net intake only {[round(x, 1) for x in n_in]}, ROI {roi_in:.0%}. "
            f"Net with text {[round(x, 1) for x in n_tx]}, ROI {roi_tx:.0%}, IRR {irr(n_tx):.0%} (MVP as year 0), payback about 26 months after go-live. "
            f"Break-even automation = 60% x {sum(cost)}/{sum(s_tx):.1f} = {be:.0%}.")
    d.table(.5, 1.2, 5.6, [["₹ lakh (rough)", "MVP", "Year 1", "Year 2", "Year 3"], ["Cost (assumed)"] + [lakh(x) for x in cost],
                           ["Saving, intake only (measured)"] + [lakh(x) for x in s_in], ["Net, intake only"] + [lakh(x) for x in n_in],
                           ["Saving, with text (assumed 60%)"] + [lakh(x) for x in s_tx], ["Net, with text"] + [lakh(x) for x in n_tx]],
            [2.2, .85, .85, .85, .85], 10, bold_rows=(3, 5))
    d.box(.5, 3.1, 5.6, .5, "Who pays: DISCOMs sharing one system. MVP: one division for four months, ₹8 lakh (assumed).", 11)
    d.box(.5, 3.65, 5.6, .9, f"Break-even needs about **{be:.0%}** of complaints filed automatically. Intake fields reach 21%; complaint text is the way to close the gap.", 11)
    d.tile(6.35, 1.2, 3.15, 1.15, "Intake only (measured)", f"ROI −{-roi_in:.0%}", "No payback in three years on staff time alone.")
    d.tile(6.35, 2.5, 3.15, 1.6, "With complaint text", f"ROI {roi_tx:.0%}", f"IRR about {irr(n_tx):.0%}, MVP as year 0. Payback about 26 months after go-live.")
    d.box(6.35, 4.25, 3.15, .7, "All costs assumed. Savings use measured automation where we have it.", 9, GREY)

    d.slide("Security, privacy and adoption", "Safe to run and ready to pilot",
            "Data stays outside the repository on the team's computer; the repository's allow-list admits code only. Programs print only counts, scores and class names; errors show type and line, never values. "
            "Data and every derived file will be deleted by 31 January 2027 (Terms 8.9). Libraries with licences and the AI tool used are declared in the technical note (Terms 9.3 and 9.4).")
    d.card(.5, 1.2, 2.9, 2.2, 1, "Data protected", "Challenge data never leaves the team's computer. Outputs are counts and scores. The public demo runs on made-up complaints.", 13)
    d.card(3.55, 1.2, 2.9, 2.2, 2, "A person in charge", "Emergencies are never filed automatically. Every decision can be opened and overridden. The log stores choices, not free text.", 13)
    d.card(6.6, 1.2, 2.9, 2.2, 3, "Pilot and scale", "One TPCODL division in shadow mode: minutes per complaint with and without the desk. Then all four DISCOMs.", 13, BLUE)
    d.card(.5, 3.55, 9, 1.5, None, "Speed and reach", "All 9.6 lakh complaints: features and a model in about 5 minutes on a laptop; the full test run in about 10. A new complaint is a table lookup plus one model call. The same code fits any DISCOM with the same intake fields.", 13)
    d.save(out, "Stage 2 final: Problem 6")


# =====================================================================================  P2
def p2(out):
    d = Deck(10); sh = SHOTS / "GridSathi_ui_check"; DEMO = "odisha-energy-hackathon-gridsathi.streamlit.app"
    d.title_slide("2. Smart Meter Data Analytics for Consumer Insights",
                  "A dashboard for DISCOM planners: which consumer group drives the OERC peak window and which action could cut it, with a 15-minute forecast.",
                  "Stage 2 final deck. Every figure is an aggregate from the technical note (Terms 8.8). Screenshots come from the public demo on made-up meters.")

    d.slide("Problem understanding", "The problem and the question we answer",
            "Surplus in solar hours and deficit in peak: OERC tariff order FY 2025-26. Time-of-day periods and tariff: OERC tariff order FY 2026-27, paras 509 and 510: "
            "solar hours 08:00-16:00 at 10% less; peak 18:00-24:00 at 1.1 times; smart-metered consumers above 10 kW contract demand except irrigation, pumping and agriculture.")
    d.card(.5, 1.2, 4.4, 1.85, 1, "Who it affects", "Odisha has surplus power in solar hours and a deficit at peak¹. The time-of-day tariff is **10% less 08-16** and **1.1× 18-24**².", 13)
    d.card(5.1, 1.2, 4.4, 1.85, 2, "How it is handled now", "Smart-meter readings are mostly stored, not used (Applicant Guide). Planning uses tariff-category averages.", 13)
    d.card(.5, 3.2, 4.4, 1.85, 3, "What the released data holds", "15-minute readings of **1,094 meters** (40 million readings), daily registers of **~22,000 meters**, outages and meter events.", 13)
    d.card(5.1, 3.2, 4.4, 1.85, 4, "The officer's question", "Who drives our peak and what should we do about it? Answered in OERC's own time periods.", 13, BLUE)
    d.source("OERC: ¹tariff order FY26; ²tariff order FY27, paras 509-510", {"¹tariff order FY26": URL["FY26"], "²tariff order FY27, paras 509-510": URL["FY27"]})

    d.slide("What we built", "A peak-driver dashboard for planners",
            "Screenshot from the public demo on made-up meters. The same code runs on the real masked data on the team's own computer only.")
    d.picture(sh / "01_peak_driver.png", (340, 110, 1340, 1040), .5, 1.15, h=3.75, caption="Public demo on made-up meters: ", link=DEMO)
    for k, (a, b) in enumerate([("Peak driver", "which group fills 18:00-24:00"), ("Consumer groups", "seven named load patterns"),
                                ("Meters to check", "no use, gaps, over contract load, high voltage"), ("Actions", "who, what, expected effect, with the rule"),
                                ("Rules", "OERC passage and page for any question")]):
        y = 1.15 + k * .76; d.rect(5.2, y, 4.3, .66)
        d.box(5.38, y + .08, 4.0, .25, a, 12, NAVY, True); d.box(5.38, y + .34, 4.0, .3, b, 10.5)

    d.slide("Technical approach", "How it works",
            "Shape: average weekday profile (24 hours, scaled to the meter's mean), Sunday ratio, summer (Apr-Jun) against winter (Dec-Jan). K-means on Sep 2025 to Jul 2026. "
            "The number of groups is the largest that stays the same on random 60% refits (average adjusted Rand index at least 0.9) with no group under 1.5% of meters. "
            "Names come from fixed rules written before looking at which group is which. Forecast: gradient boosting on 7, 28 and 56-day profiles, level-scaled, weighted by level so the loss matches WAPE.")
    W, B = (WHITE, INK), (NAVY, WHITE)
    d.flow([("15-minute readings, 1,094 meters", *W), ("Each meter's shape: day, Sunday, season", *W), ("Stable groups, k-means", *B),
            ("Named by fixed rules", *W), ("Register model: 20,934 meters", *B), ("Peak driver, checks, actions", *W)], 1.25, .75, size=10)
    d.card(.5, 2.3, 2.9, 2.75, 1, "Groups that hold", "The number of groups is the largest that stays the same when refitted on random samples.", 14)
    d.card(3.55, 2.3, 2.9, 2.75, 2, "From 1,094 to 20,934", "Register meters record OERC's time-of-day zones. A classifier places every register meter in a group.", 14)
    d.card(6.6, 2.3, 2.9, 2.75, 3, "October forecast", "One model per month ahead, using the released outage log and meter events known for October.", 14, BLUE)

    d.slide("Results", "One group drives the OERC peak window",
            "Shares on 1,093 meters with full daily data, Sep 2025 to Jul 2026. Peak-window driver = share of 18:00-24:00 energy minus share of all energy: large and steady +4.5 points, "
            "daytime +0.4, summer cooling +0.1, closed on Sundays -2.3, early-morning pumping -2.8. Energy in solar hours 38%, in peak hours 26%. Busiest hour 12:00, 1.22 times the daily average.")
    d.box(.5, 1.15, 5.0, .25, "Share of all energy against share of peak-window energy (%)", 12, NAVY, True)
    d.bars(.4, 1.4, 5.2, 3.6, ["Large and steady", "Daytime use", "Closed on Sundays", "Summer cooling", "Early-morning pumping"],
           [("All energy", (62, 21, 7, 5, 4)), ("18:00-24:00 energy", (67, 22, 5, 5, 1))], fmt="0", colours=(LGREY, SERIES))
    d.card(5.8, 1.15, 3.7, 1.2, None, "Midday is the busiest hour", "12:00, inside solar hours: load the state wants.", 11)
    d.card(5.8, 2.45, 3.7, 1.25, None, "The evening driver", "Large and steady users: 62% of energy, 67% at peak. The biggest gap in every division.", 11)
    d.card(5.8, 3.8, 3.7, 1.25, None, "Ready for the ToD tariff", "515 of 1,093 meters are eligible. They carry 62% of peak-window energy.", 11, BLUE)

    d.slide("Validation", "Do the groups hold?",
            "Month by month: 91 to 95% of meters fall in the same group when one month alone is used; 93 to 94% in Aug and Sep 2026, not used to learn the groups. "
            "Across divisions: groups learned on one division match 71 to 88% of meters elsewhere. Registers: 93% accuracy, macro-F1 0.89, 5-fold cross-validation, against 41% for the largest group. "
            "Made-up meters from six hand-written shapes: the planted groups are recovered exactly.")
    for k, (lab, v, b) in enumerate([("Month by month", "91-95%", "of meters stay in their group. 93-94% in unseen months."),
                                     ("Across divisions", "71-88%", "match when groups are learned on one division alone."),
                                     ("From registers alone", "93%", "accuracy (macro-F1 0.89) against 41% for the largest group."),
                                     ("On known answers", "Exact", "recovery of groups planted in made-up meters.")]):
        d.tile(.5 + k * 2.29, 1.2, 2.12, 1.75, lab, v, b, 10.5)
    d.box(.5, 3.15, 9, .25, "All 20,934 register meters with at least 60 clean days, by group (%)", 12, NAVY, True)
    d.bars(.4, 3.35, 9.2, 1.75, ["Large and steady", "Daytime", "Pumping", "Summer cooling", "Closed Sundays", "Little use", "Winter-season"],
           [("Share of register meters", (39, 20, 13, 10, 10, 5, 3))], fmt="0", horizontal=False, colours=(SERIES,), size=9)

    d.slide("Forecast", "15-minute forecast for October 2026",
            "September 2026 with history to 31 August: 3,003,761 intervals. Error by week ahead 0.24, 0.26, 0.26, 0.29, 0.26. Last October used 6% less per day than September; "
            "we scale by half of that (x0.97): a full x0.94 would have cost 0.016 WAPE if no drop came, x0.97 at most 0.005. File: 3,001,065 rows, one per test key, all non-negative.")
    d.box(.5, 1.15, 5.0, .25, "September 2026, not used for training: WAPE (lower is better)", 12, NAVY, True)
    d.bars(.4, 1.4, 5.2, 3.0, ["Same slot 28 days earlier (organisers' rule)", "Each meter's 28-day median", "Median cut by outage share", "GridSathi model"],
           [("WAPE", (.368, .287, .268, .263))], fmt="0.000", highlight=3)
    d.box(.5, 4.5, 5.0, .5, "28% lower error than the organisers' rule. Weekly error 0.24 to 0.29 across the month.", 10.5, GREY)
    d.card(5.8, 1.15, 3.7, 1.9, None, "What the model sees", "Each meter's last 7, 28 and 56 days, scaled by its level, plus the released outage log and meter events.", 11)
    d.card(5.8, 3.15, 3.7, 1.9, None, "October adjustment", "Last October used 6% less than September. We scale by half that drop (×0.97) to limit the cost of being wrong.", 11, BLUE)

    d.slide("Actions", "What an officer can do next",
            "Effects in kW use one stated assumption: a consumer who joins moves 10% of peak-hour use into solar hours. Unusual meters are a reason for a person to look, not a finding of fault.")
    d.table(.5, 1.2, 9, [["Who", "Action", "Expected effect"],
                         ["Large and steady (443; 230 ToD-eligible)", "Show peak-hour share and the ToD bill effect of moving use to solar hours", "33 kW off the peak per 100 who join"],
                         ["Closed on Sundays; early-morning pumping", "No peak action: keep their use in solar hours", "48-55% of their use stays in solar hours"],
                         ["44 meters above contract load", "Re-assess connected load; revise the contract", "223 kW above contract (95th percentile)"],
                         ["196 meters with no use or no readings", "Field check: faulty meter, cut supply or empty premises", "196 visits"],
                         ["29 transformers with several high-voltage meters", "Check the transformer tap setting", "109 meters above 253 V for 10%+ of readings"],
                         ["30 exporting meters", "Confirm net-metering records", "120 MWh exported a year"]],
            [2.8, 3.6, 2.6], 11.5)
    d.box(.5, 4.55, 9, .45, "Each action links to the OERC rule behind it. Unusual meters are a reason for a person to look, not a finding of fault.", 10.5, GREY)

    mwh, rate = 72, 1.80
    d.slide("Impact and business case", "Impact and business case",
            "33 kW over 6 peak hours x 365 = 72 MWh a year per 100 who join; x Rs 1.80 a unit (assumed: Rs 3 supply-cost gap less a Rs 1.20 rebate, 20% of the Rs 5.85 HT energy charge) = Rs 1.3 lakh. "
            "State case unchanged from Stage 1: HT sales 6,266.52 MU (OERC reviews, May 2026) x 25% at peak x 0.25% moved = 3,917 MWh x Rs 1.80 = Rs 70.5 lakh less Rs 7.5 lakh outreach = Rs 63 lakh. "
            "The sample measures 26% of energy in peak hours, against the 25% assumed. Costs assumed: MVP Rs 10 lakh; Rs 14 lakh TPCODL + Rs 4 lakh per added DISCOM.")
    cost = [10, 14, 18, 26]; sav = [0, 9, 28, 49]; net = [b - a for a, b in zip(cost, sav)]; roi = sum(net) / sum(cost)
    d.tile(.5, 1.2, 2.9, 1.45, "Per 100 consumers who join", "33 kW", f"off the peak: {mwh} MWh, about ₹{mwh * rate / 100:.1f} lakh a year.")
    d.tile(3.55, 1.2, 2.9, 1.45, "Four DISCOMs, per year", "₹63 lakh", "after outreach. Stage 1 case; low −₹7 lakh, high ₹293 lakh.")
    d.tile(6.6, 1.2, 2.9, 1.45, "Measured support", "26%", "of energy in peak hours (25% assumed); 62% of it ToD-eligible.")
    d.table(.5, 2.85, 5.6, [["₹ lakh (rough)", "MVP", "Year 1", "Year 2", "Year 3"], ["Cost (assumed)"] + [lakh(x) for x in cost],
                            ["Saving after outreach"] + [lakh(x) for x in sav], ["Net cash flow"] + [lakh(x) for x in net]],
            [2.0, .9, .9, .9, .9], 10, bold_rows=(3,))
    d.box(.5, 4.15, 5.6, .85, "Who pays: DISCOM and GRIDCO. GRIDCO buys less costly power while the DISCOM gives up tariff, so they agree a split before the pilot.", 10.5)
    d.tile(6.35, 2.85, 3.15, 2.2, "Key metrics", f"ROI {roi:.0%}", f"over 3 years. IRR about {irr(net):.0%}, MVP as year 0. Payback about 27 months after go-live. All costs assumed.")

    d.slide("Security, privacy and adoption", "Safe to run and ready to pilot",
            "Pilot: enrolled consumers against a random waiting group; at 20% usage variation, 95% confidence and 80% power a 5% shift needs about 250 consumers in each group. "
            "Data and every derived file will be deleted by 31 January 2027. Libraries with licences and the AI tool used are declared in the technical note (Terms 9.3 and 9.4).")
    d.card(.5, 1.2, 2.9, 2.2, 1, "Data protected", "Challenge data never leaves the team's computer. Outputs are aggregates. The public demo runs on made-up meters.", 13)
    d.card(3.55, 1.2, 2.9, 2.2, 2, "A person decides", "Every flag is a reason to look, not a finding of fault. Officers approve every action.", 13)
    d.card(6.6, 1.2, 2.9, 2.2, 3, "Pilot", "TPCODL consumers who join against a random waiting group: measured shift, not assumed.", 13, BLUE)
    d.card(.5, 3.55, 4.4, 1.5, None, "Speed", "40 million readings: groups and checks in about 40 seconds; 22,000 registers in about 75; the October forecast in about 10 minutes.", 13)
    d.card(5.1, 3.55, 4.4, 1.5, None, "Limits", "The sample is mostly general purpose and domestic. No weather or transformer ratings. Shift and value are assumptions.", 13)
    d.save(out, "Stage 2 final: Problem 2")


if __name__ == "__main__":
    {"p6": p6, "p2": p2}[sys.argv[1]](sys.argv[2])
    for t in TEXT:
        if re.search(r", (and|or|but|etc)\b", t): print("COMMA:", t)
    print("saved", sys.argv[2])
