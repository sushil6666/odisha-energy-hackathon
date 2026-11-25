import copy,re,sys
from pptx import Presentation
from pptx.util import Inches as I, Pt
from pptx.dml.color import RGBColor as C
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree
NAVY=C(0x22,0x30,0x65); INK=C(0x1F,0x29,0x37); RED=C(0xC0,0x1F,0x1F); ORG=C(0xDB,0x5E,0x31)
p=Presentation(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'official','Stage1-template.pptx'))
S=list(p.slides)
def sh(n,i): return next(x for x in S[n-1].shapes if x.shape_id==i)
added={}
def put(n,tf,txt,size=None,count=True,par=0,bold=None):
    q=tf.paragraphs[par]; r=q.runs[0] if q.runs else q.add_run()
    for x in q.runs[1:]: x._r.getparent().remove(x._r)
    r.text=txt; r.font.color.rgb=RED if '[' in txt else INK
    if size:r.font.size=Pt(size)
    if bold is not None:r.font.bold=bold
    if count: added.setdefault(n,[]).append(txt)
def P(n,i,txt,size=None,**k): put(n,sh(n,i).text_frame,txt,size,**k)
def rm(n,i): e=sh(n,i)._element; e.getparent().remove(e)
def cell(n,t,r,c,txt,size=None,count=True):
    tf=t.cell(r,c).text_frame; q=tf.paragraphs[0]
    if not q.runs and r>1:
        src=t.cell(1,c).text_frame.paragraphs[0]
        new=copy.deepcopy(src._p); q._p.getparent().replace(q._p,new)
    put(n,tf,txt,size,count)
def src(n,txt):  # reuse the word-hint box as the source line
    P(n,4,txt,8.5); 
def notes(n,txt):
    S[n-1].notes_slide.notes_text_frame.text=txt

for i in (5,6,10,31): rm(1,i)
P(1,13,'[Team name]'); P(1,16,'Independent professional')
P(1,19,'2. Smart Meter Data Analytics for Consumer Insights')
P(1,22,'A dashboard for DISCOM officers that shows who drives the evening peak and which action could cut it.',9.5)
P(1,25,'Independent professional'); P(1,28,'')
t=next(x for x in S[0].shapes if x.has_table).table
for r in list(t._tbl.tr_lst)[2:]: t._tbl.remove(r)
for c,x in enumerate(('[Full name, city]','Team lead, builder','Independent')): cell(1,t,1,c,x)
# 2
P(2,9,'Odisha has surplus energy in solar hours and a deficit at peak¹. TPCODL alone has 7.93 lakh smart meters², yet who drives the peak is unclear.')
P(2,14,'Most readings are stored, not used. Time-of-day rates cover smart-metered consumers above 10 kW¹.')
P(2,19,"Only 23% of TPCODL's consumers have smart meters²; billing history must fill gaps. Heat and festivals change usage.")
P(2,24,'Tariff-category averages. Measures: segment stability, peak-driver agreement and full-data run time.')
src(2,'OERC: ¹FY26 tariff order; ²May 2026 review')
# 3
P(3,9,'Planners see named consumer groups, their share of the evening peak and one costed action each, in under two minutes.')
P(3,14,'Cluster daily load shapes into stable groups. A classifier extends them to billing-only consumers with a confidence score.')
P(3,25,'Masked readings, consumer profile, tariff, billing and network mapping.')
P(3,27,'Meter events, reading-quality flags and urban or rural tag.')
P(3,32,'Build the pipeline and dashboard. Test on later unseen months and an unseen feeder. Time the full run; compare with tariff-category averages. Ask an officer to find the main peak driver.',10.5)
rm(3,4); rm(3,19)
s=S[2].shapes
def box(x,w,txt,fill,fg,y=4.4,h=0.44):
    b=s.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,I(x),I(y),I(w),I(h)); b.name='Flow: '+txt
    b.adjustments[0]=.12; b.fill.solid(); b.fill.fore_color.rgb=fill; b.line.color.rgb=NAVY; b.line.width=Pt(.75); b.shadow.inherit=False
    f=b.text_frame; f.word_wrap=True; f.margin_left=f.margin_right=I(.03); f.margin_top=f.margin_bottom=0; f.vertical_anchor=MSO_ANCHOR.MIDDLE
    q=f.paragraphs[0]; q.alignment=PP_ALIGN.CENTER; r=q.add_run(); r.text=txt; r.font.size=Pt(9); r.font.name='Calibri'; r.font.color.rgb=fg
def line(x1,y1,x2,y2,head=False,col=NAVY):
    c=s.add_connector(MSO_CONNECTOR.STRAIGHT,I(x1),I(y1),I(x2),I(y2)); c.line.color.rgb=col; c.line.width=Pt(1.25); c.name='Flow line'
    if head: etree.SubElement(c.line._get_or_add_ln(),qn('a:tailEnd')).set('type','triangle')
def lab(x,y,w,txt,col):
    b=s.add_textbox(I(x),I(y),I(w),I(.18)); f=b.text_frame; f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0
    r=f.paragraphs[0].add_run(); r.text=txt; r.font.size=Pt(9); r.font.name='Calibri'; r.font.color.rgb=col; b.name='Flow label'
W=C(255,255,255); X=[(.65,.72),(1.52,.9),(2.57,.95),(3.67,1.0),(4.82,.75)]
for (x,w),(tx,f,g) in zip(X,[('Masked readings',W,INK),('Clean and flag gaps',W,INK),('ML: groups, peak share',NAVY,W),('Officer reviews actions',C(0xFB,0xE4,0xDA),INK),('Approved offer',W,INK)]): box(x,w,tx,f,g)
for a,b in zip(X,X[1:]): line(a[0]+a[1],4.62,b[0],4.62,True)
line(1.97,4.27,1.97,4.4,True); line(2.5,4.27,1.97,4.27); lab(2.56,4.18,2.2,'Billing history, tariff, network',NAVY)
line(4.17,4.84,4.17,4.95,col=ORG); line(4.17,4.95,3.04,4.95,col=ORG); line(3.04,4.95,3.04,4.84,True,ORG)
lab(1.45,4.86,1.5,'Corrections improve groups',ORG)
# 4
rm(4,4)
P(4,9,'Links each group to its kW at peak and a rupee action. Covers billing-only consumers too and shows uncertainty.')
P(4,14,'Latest months and one feeder stay locked until final testing. Meters never cross that feeder split.')
P(4,16,'Same segment in unseen months',par=1,size=9); P(4,18,'Tariff groups: measure first',par=1,size=9); P(4,20,'At least 80%',par=1,size=9)
P(4,25,'[2-3 factual lines of experience]')
t=next(x for x in S[3].shapes if x.has_table).table
for r,(a,b) in enumerate([('Missing readings','Flag gaps; test with gaps added'),('Unstable groups','Fewer groups; show confidence'),('Wrong action','Officer approves; small trial first')],1):
    cell(4,t,r,0,a); cell(4,t,r,1,b)
# 5
P(5,7,'₹33 lakh'); P(5,8,'₹29 lakh shifted energy at assumed ₹3/unit net + ₹4 lakh analyst time at ₹100/hour.',10)
P(5,10,'Energy moved (MWh per year)'); P(5,11,'952 MWh'); P(5,12,'7.93 lakh meters¹ × assumed 2% × 0.5 kWh × 120 evenings.',10)
sh(5,10).text_frame.paragraphs[0].runs[0].font.color.rgb=ORG
P(5,15,'80 hours'); P(5,16,'Assumed: 20 divisions × 4 reporting hours a week.',10)
for i in (7,11,15): sh(5,i).text_frame.paragraphs[0].runs[0].font.color.rgb=NAVY
P(5,19,'Planner reviews peak drivers. Division officer approves offers.')
P(5,22,'₹14 lakh/year assumed: ₹9 lakh support, ₹5 lakh computing.')
P(5,25,'One TPCODL division, then all 20, then four DISCOMs.')
P(5,28,'Masked data stays on approved machines. Reasons shown. Officers approve offers.')
src(5,'¹OERC May 2026. Peak market price often near ₹10 (GRIDCO, OERC FY27 order)')
# 6
P(6,105,'DISCOM and GRIDCO: cheaper evening supply. GRIDCO buys the power, so the saving must be shared.')
P(6,110,'Cost saving, not new revenue. Yearly fee ₹14 lakh (assumed). Savings reach 40%, 80%, then 100% of ₹33 lakh.')
P(6,115,'One division, four months: pipeline, groups, peak dashboard, trial design. ₹10 lakh (assumed): ₹7 lakh development, ₹3 lakh computing and testing.',10.5)
cost=[10,14,14,14]; sav=[0,13,26,33]; net=[b-a for a,b in zip(cost,sav)]
def f(v): return '₹0' if v==0 else '₹%d lakh'%v if v>0 else '−₹%d lakh'%-v
t=next(x for x in S[5].shapes if x.has_table).table
for c in range(4):
    for r,row in enumerate((cost,sav,net),1): cell(6,t,r,c+1,f(row[c]),9.5,count=False)
for c in range(1,5): t.cell(3,c).text_frame.paragraphs[0].runs[0].font.bold=True
for r in (1,2,3): t.cell(r,0).text_frame.paragraphs[0].runs[0].font.color.rgb=INK
roi=sum(net)/sum(cost); lo,hi=0,5
for _ in range(99):
    m=(lo+hi)/2
    if sum(v/(1+m)**k for k,v in enumerate(net))>0: lo=m
    else: hi=m
print('net',net,'roi',roi,'irr',lo,'payback',12+12*11/12,'BE',sum(cost)/sum(sav),'mwh',793363*.02*.5*120/1000,'lakh',793363*.02*.5*120*3/1e5,'time',80*52*100/1e5)
P(6,126,f'{round(roi*100)}% over 3 years',par=1); P(6,128,f'About {round(lo*100)}%, MVP as year 0',par=1); P(6,130,'About 23 months after go-live',par=1)
src(6,'Breaks even at 72% of savings. Needs 2% of smart-metered consumers to shift use.')
notes(1,'')
notes(2,'Sources: surplus in solar hours, deficit in peak and the above-10 kW time-of-day rule: OERC tariff order FY 2025-26, Issue of Enhancement of ToD Benefit. TPCODL 7,93,363 smart meters, 23% of consumers: OERC annual performance review of TPCODL, May 2026.')
notes(3,'Stage 1 uses no challenge data. Stage 2 uses only the masked data supplied.')
notes(4,'No results are claimed. 80% is our own target; the baseline is measured in Stage 2.')
notes(5,'Energy: 7,93,363 x 2% x 0.5 kWh x 120 evenings = 952 MWh moved, not saved. Money: 9.52 lakh units x Rs 3 = Rs 28.6 lakh. Rs 3 is an assumed gap of Rs 4 less an assumed Rs 1 consumer incentive. GRIDCO told OERC that peak-hour market price frequently hovers around Rs 10 per kWh (GRIDCO tariff order FY 2026-27). Time: 80 x 52 x Rs 100 = Rs 4.2 lakh. 2%, 0.5 kWh, 120 evenings, Rs 3, hours and wage are assumptions to test in a pilot.')
notes(6,f'All costs are assumptions. Net cash flow (Rs lakh): {net}. ROI = {sum(net)}/{sum(cost)}. IRR solves the four yearly flows with the MVP as year 0. Payback = 12 months + 11/12 of year 2.')
for _s in S[:6]:
    for _e in _s._element.iter(qn('p:cNvPr')):
        if re.match('Prompt|Word budget',_e.get('name','')): _e.set('name','Answer text %s'%_e.get('id'))
# delete 7
L=p.slides._sldIdLst; e=L[6]; p.part.drop_rel(e.rId); L.remove(e)
p.core_properties.title='Stage 1 concept: Problem 2'
p.save(sys.argv[1])
lim={1:60,2:80,3:100,4:90,5:100,6:100}
for n in range(1,7): print(n,len(re.findall(r'\S+',' '.join(x for x in added[n] if x))),'<',lim[n])
for n,x in added.items():
    for y in x:
        if re.search(r', (and|or|but|etc)\b',y): print('COMMA',y)
