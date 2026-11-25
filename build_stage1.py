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
# 1
for i in (5,6,10,31): rm(1,i)
P(1,13,'[Team name]'); P(1,16,'Independent professional')
P(1,19,'6. Consumer Grievance Intelligence System')
P(1,22,'A complaint desk assistant for DISCOM officers that spots danger first and routes each complaint correctly within minutes.',9.5)
P(1,25,'Independent professional'); P(1,28,'')
t=next(x for x in S[0].shapes if x.has_table).table
for r in list(t._tbl.tr_lst)[2:]: t._tbl.remove(r)
for c,x in enumerate(('[Full name, city]','Team lead, builder','Independent')): cell(1,t,1,c,x)
# 2
P(2,9,"Odisha's 95 lakh consumers¹ logged 17.8 lakh outage and billing cases in 2022-23². Electrical accidents killed 80 people in FY26³: danger calls cannot wait.")
P(2,14,'Mostly hand sorting. TPCODL resolved 33% of bill complaints on time², citing meter-related billing delays.')
P(2,19,'Odia, English and mixed script; noisy labels; one outage can create hundreds of tickets.')
P(2,24,"Keyword rules and first routing. Measures: category-average accuracy, safety recall, false alarms and routing accuracy.")
src(2,'OERC: ¹tariff order FY26; ²2022-23 standards; ³FY26 reviews')
# 3
P(3,9,'Agents and section officers see category, urgency, office and reason. Danger calls come first; repeats merge into one ticket.')
P(3,14,'A small multilingual text model learns from past complaints. Safety keywords can raise urgency, never lower it. Runs offline on modest hardware.')
P(3,25,'Complaint text, outcomes, locations, routing trail, time limits and office list.')
P(3,27,'Outage logs, call transcripts, feedback and event calendar.')
P(3,32,'Build an officer screen and scoring service. Train on earlier months; test on later unseen months by language and channel. Check safety labels by hand; compare with keyword rules.',10.5)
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
for (x,w),(tx,f,g) in zip(X,[('Complaint text',W,INK),('Strip personal details',W,INK),('AI: type, urgency, office',NAVY,W),('Officer checks danger, unsure',C(0xFB,0xE4,0xDA),INK),('Right office',W,INK)]): box(x,w,tx,f,g)
for a,b in zip(X,X[1:]): line(a[0]+a[1],4.62,b[0],4.62,True)
line(3.04,4.4,3.04,4.26); line(3.04,4.26,5.2,4.26); line(5.2,4.26,5.2,4.4,True)
lab(3.15,4.09,2.0,'Confident, non-danger cases',NAVY)
line(4.17,4.84,4.17,4.95,col=ORG); line(4.17,4.95,3.04,4.95,col=ORG); line(3.04,4.95,3.04,4.84,True,ORG)
lab(1.52,4.86,1.45,'Overrides improve the AI',ORG)
# 4
rm(4,4)
P(4,9,"One flow for category, urgency, office and repeats. A separate safety check favours catching danger. Each result shows its reason.")
P(4,14,'Latest months stay locked until final testing. Repeat complaints never span training and testing.')
P(4,16,'Safety recall, false alarms',par=1); P(4,18,'Keyword rules: measure first',par=1,size=9); P(4,20,'95% floor, 99% target',par=1,size=9)
P(4,25,'[2-3 factual lines of experience]')
t=next(x for x in S[3].shapes if x.has_table).table
for r,(a,b) in enumerate([('Noisy labels','Hand-check a sample'),('Few danger examples','Rules plus model; person confirms'),('Weak Odia results','Unsure cases go to people')],1):
    cell(4,t,r,0,a); cell(4,t,r,1,b)
# 5
P(5,7,'₹31 lakh',count=True)
P(5,8,'TPCODL: ₹16 lakh staff time at assumed ₹100/hour + ₹15 lakh delay payments².',10)
P(5,10,'Safety recall (target)'); P(5,11,'95–99%'); P(5,12,'False alarms reported too. No MWh claimed.',10)
for i in (10,): sh(5,i).text_frame.paragraphs[0].runs[0].font.color.rgb=ORG
P(5,15,'~310 hours'); P(5,16,'TPCODL: 5.36 lakh cases¹ × assumed 60% automated × 3 minutes.',10)
for i in (7,11,15): sh(5,i).text_frame.paragraphs[0].runs[0].font.color.rgb=NAVY
P(5,19,'Agents confirm danger alerts. Section officers correct routing.')
P(5,22,'₹12 lakh/year assumed: ₹8 lakh support, ₹4 lakh hosting. ₹2.2 per case.')
P(5,25,'One TPCODL division in shadow mode, then all 20, then four DISCOMs.')
P(5,28,'Data stays on approved machines. Reasons shown. People check danger cases.')
src(5,'¹OERC 2022-23. ²Assumed 10% of 74,872 late bill cases × 2 days × draft ₹100/day (OERC 2025)')
# 6
P(6,105,'The DISCOM: less sorting time, fewer delay payments, earlier danger alerts. Safety value is not priced in.')
P(6,110,'Cost saving, not new revenue. Yearly fee ₹12 lakh (assumed). Savings reach 40%, 80%, then 100% of ₹31 lakh.')
P(6,115,'One division, four months: intake, triage, routing, officer screen. ₹8 lakh (assumed): ₹6 lakh development, ₹2 lakh labelling and hosting.',10.5)
cost=[8,12,12,12]; sav=[0,12,25,31]; net=[b-a for a,b in zip(cost,sav)]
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
print('net',net,'roi',roi,'irr',lo,'payback',12+12*8/net[2],'BE',sum(cost)/sum(sav),'time-only',sum(sav)*16/31)
P(6,126,f'{round(roi*100)}% over 3 years',par=1); P(6,128,f'About {round(lo*100)}%, MVP as year 0',par=1); P(6,130,'About 20 months after go-live',par=1)
src(6,'Breaks even at 65% of savings. Without the draft OERC rules, it does not repay in 3 years.')
for i in (126,128,130): pass
# notes: workings, not instructions
notes(1,'')
notes(2,'Sources and workings.\n95 lakh consumers: OERC tariff order FY 2025-26.\n17.8 lakh = fuse-off 10,01,650 + line breakdown 2,92,718 + major breakdown 15,295 + transformer failure 8,589 + bill complaints 4,64,995 = 17,83,247 across four DISCOMs in 2022-23, including cases carried over (OERC, as reported on affidavit).\nTPCODL bill complaints 2022-23: 37,604 of 1,12,476 resolved within the specified time.\nDeaths 2025-26: TPCODL 31, TPNODL 19, TPSODL 6, TPWODL 24 (OERC annual performance reviews, May 2026). Includes DISCOM staff. We do not claim a complaint came before each accident.')
notes(3,'Stage 1 uses no challenge data. Stage 2 uses only the masked data supplied.')
notes(4,'No results are claimed. The 95-99% range was given by the organisers as industry standard in an e-mail reply; no exact pass mark was given.')
notes(5,'TPCODL 2022-23 cases: 54,239 + 2,25,071 fuse-off, 25,011 + 1,16,926 line breakdown, 235 + 1,823 transformer failure, 1,12,476 bills = 5,35,781.\nTime: 5,35,781 x 60% x 3 min = 16,073 hours a year = 309 a week. At Rs 100 = Rs 16.1 lakh.\nDelay payments: TPCODL bill cases late or unresolved 44,255 + 30,617 = 74,872; 10% x 2 days x Rs 100 = Rs 15.0 lakh. Rs 100 a day is from the draft OERC Standards of Performance Regulations (20 August 2025). A final notification was not found.\nCost per case: Rs 12 lakh / 5.36 lakh = Rs 2.2, about Rs 2,240 per 1,000 complaints.\nAll percentages, minutes and wage are assumptions to test in a pilot.')
notes(6,f'All costs are assumptions. Net cash flow (Rs lakh): {net}. ROI = {sum(net)}/{sum(cost)}. IRR solves the four yearly flows with the MVP as year 0. Payback = 12 months + 8/{net[2]} of year 2. Staff time alone: about Rs 35 lakh of savings against Rs 44 lakh of cost.')
for _s in S[:6]:
    for _e in _s._element.iter(qn('p:cNvPr')):
        if re.match('Prompt|Word budget',_e.get('name','')): _e.set('name','Answer text %s'%_e.get('id'))
# delete 7
L=p.slides._sldIdLst; e=L[6]; p.part.drop_rel(e.rId); L.remove(e)
p.core_properties.title='Stage 1 concept: Problem 6'
p.save(sys.argv[1])
lim={1:60,2:80,3:100,4:90,5:100,6:100}
for n in range(1,7): print(n,len(re.findall(r'\S+',' '.join(x for x in added[n] if x))),'<',lim[n])
for n,x in added.items():
    for y in x:
        if re.search(r', (and|or|but|etc)\b',y): print('COMMA',y)
