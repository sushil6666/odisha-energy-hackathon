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
P(1,22,'A dashboard for DISCOM officers that shows who drives the evening peak and which action could cut it, starting with HT consumers.',9.5)
P(1,25,'Independent professional'); P(1,28,'')
t=next(x for x in S[0].shapes if x.has_table).table
for r in list(t._tbl.tr_lst)[2:]: t._tbl.remove(r)
for c,x in enumerate(('[Full name, city]','Team lead, builder','Independent')): cell(1,t,1,c,x)
# 2
P(2,9,'Odisha has surplus energy in solar hours and a deficit at peak¹. TPCODL alone has 7.93 lakh smart meters²: 3.8 crore readings daily if half-hourly.')
P(2,14,'Most readings are stored, not used (Applicant Guide). Time-of-day rates (±10%) cover smart-metered consumers above 10 kW³.')
P(2,19,"Only 23% of TPCODL's consumers have smart meters²; billing history must fill gaps. Heat and festivals change usage.")
P(2,24,'Tariff-category averages. Measures: wrong-hour energy, peak-driver agreement and full-data run time.')
src(2,'OERC: ¹FY26 order; ²May 2026 review; ³FY27 order')
# 3
P(3,9,'Planners see named consumer groups, their share of the evening peak and one costed action each and whom to contact, aiming for under two minutes.')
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
P(4,9,'Links each group to its kW at peak and a rupee action. Covers billing-only consumers and shows uncertainty.')
P(4,14,'Latest months and one feeder stay locked until final testing. Meters never cross that feeder split.')
P(4,16,'Energy put in wrong hour',par=1,size=9); P(4,18,'Tariff-category average: measure first',par=1,size=9); P(4,20,'Half the baseline error',par=1,size=9)
P(4,25,'[2-3 factual lines of experience]')
t=next(x for x in S[3].shapes if x.has_table).table
for r,(a,b) in enumerate([('Missing readings','Flag gaps; test with gaps added'),('Unstable groups','Fewer groups; show confidence'),('Sharing the savings','DISCOM and GRIDCO agree before pilot')],1):
    cell(4,t,r,0,a); cell(4,t,r,1,b)
# 5
P(5,7,'₹27 lakh'); P(5,8,'Before outreach cost. Assumed ₹1.80/unit net of ₹1.20 tariff change. Low ₹3 lakh, high ₹115 lakh.',10)
P(5,10,'Energy moved (MWh per year)'); P(5,11,'1,512 MWh'); P(5,12,'TPCODL HT sales 2,420 MU¹ × assumed 25% at peak × 0.25% shifted.',10)
sh(5,10).text_frame.paragraphs[0].runs[0].font.color.rgb=ORG
sh(5,14).text_frame.paragraphs[0].runs[0].text='Average peak cut (kW)'; P(5,15,'~690 kW'); P(5,16,'1,512 MWh over 365 six-hour peaks.',10)
for i in (7,11,15): sh(5,i).text_frame.paragraphs[0].runs[0].font.color.rgb=NAVY
P(5,19,'Planner reviews peak drivers. Division officer approves offers.')
P(5,22,'₹14 lakh/year assumed: ₹9 lakh support, ₹5 lakh computing.')
P(5,25,'HT and other time-of-day consumers first; homes later if tariffs allow.')
P(5,28,'Masked data stays on approved machines behind sign-in. Reasons shown. Officers approve offers.')
src(5,'¹OERC May 2026. Low 0.1% × ₹0.50; high 0.5% × ₹3.80')
# 6
P(6,105,'DISCOM and GRIDCO. GRIDCO buys cheaper power while the DISCOM gives up tariff, so they must share savings.')
P(6,110,'Cost saving. Yearly fee ₹14 lakh (assumed). Savings reach 40%, 80%, then 100% of ₹27 lakh, before outreach cost. About 5,300 contacts at ₹50 a year would erase profit.')
P(6,115,'One division, four months: pipeline, groups, peak dashboard, trial design. ₹10 lakh (assumed): ₹7 lakh development, ₹3 lakh computing and testing.',10.5)
cost=[10,14,14,14]; sav=[0,11,22,27]; net=[b-a for a,b in zip(cost,sav)]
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
print('net',net,'roi',roi,'irr',lo,'payback',24+12*5/13,'BE',sum(cost)/sum(sav),'mwh',2419.66*1000*.25*.0025,'lakh',2419.66*1000*.25*.0025*1.8e3/1e5)
P(6,126,f'{round(roi*100)}% over 3 years',par=1); P(6,128,f'About {round(lo*100)}%, MVP as year 0',par=1); P(6,130,'About 29 months after go-live',par=1)
src(6,'All costs assumed. Low case ROI −87%. Break-even at 87% of expected savings.')
for n,ids,z in ((2,(9,14,19,24),13.5),(4,(9,),11.5),(5,(19,22,25,28),12.5),(6,(105,110),11.5)):
    for i in ids:
        for r in sh(n,i).text_frame.paragraphs[0].runs: r.font.size=Pt(z)
for n in (2,5,6): sh(n,4).text_frame.paragraphs[0].runs[0].font.size=Pt(9)
for n in (2,5): sh(n,4).left=I(5.95); sh(n,4).width=I(3.55)
notes(1,'')
notes(2,'Surplus in solar hours, deficit in peak: OERC tariff order FY 2025-26. Time-of-day tariff, 10% less in solar hours and 10% more in peak hours, above 10 kW contract demand except irrigation, pumping and agriculture: OERC tariff order FY 2026-27. TPCODL 7,93,363 smart meters, 23% of consumers: OERC review, May 2026. 7,93,363 x 48 = 3.8 crore; actual interval may differ.')
notes(3,'Stage 1 uses no challenge data. Stage 2 uses only the masked data supplied.')
notes(4,'No results are claimed. The prototype has run on made-up data only. Measure: share of daily energy predicted in the wrong hour, on unseen months and an unseen feeder. The target is our own; the baseline is measured in Stage 2.')
notes(5,'HT sales FY 2025-26: 2,419.66 MU (OERC review of TPCODL). 25% at peak = 6 of 24 hours, flat-load assumption. We treat HT sales as a stand-in for time-of-day consumers; the dataset may allow a better count. 0.25% of peak energy = 1,512 MWh, over 365 x 6 hours = 691 kW average.\nMoney: assumed Rs 3 supply-cost gap less about Rs 1.20 (20% of the Rs 5.85 HT energy charge) = Rs 1.80; x 1,512 MWh = Rs 27 lakh. Low 605 MWh x Rs 0.50 = Rs 3 lakh. High 3,025 MWh x Rs 3.80 = Rs 115 lakh. GRIDCO told OERC that peak market price frequently hovers around Rs 10 per kWh (GRIDCO order FY 2026-27). Shift share and price gap are assumptions to test in a pilot. Homes are excluded from the figures. Outreach to consumers is not deducted; no consumer count is available yet. At an assumed Rs 50 a year per contact, a consumer needs about 30 kWh per evening in the peak to repay it: 50 / (365 x 0.25% x Rs 1.80). Smaller consumers need a cheaper channel.')
notes(6,f'All costs are assumptions. Net {net}. ROI = {sum(net)}/{sum(cost)}. IRR: MVP as year 0. Payback = 24 months + 5/13 of year 3. Break-even = 52/60. Contact limit: (60 - 52) lakh / 3 years / Rs 50 = about 5,300 contacts a year. Low case (Rs 3 lakh a year) never repays; high case scales savings by 115/27.')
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
