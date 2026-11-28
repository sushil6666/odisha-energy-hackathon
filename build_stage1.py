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
P(1,13,'GridSathi'); P(1,16,'Independent professional')
P(1,19,'6. Consumer Grievance Intelligence System')
P(1,22,'A complaint desk assistant for DISCOM officers that reads Odia and English complaints, spots danger first and routes each to the right office within minutes.',9.5)
P(1,25,'Independent professional'); P(1,28,'')
t=next(x for x in S[0].shapes if x.has_table).table
for r in list(t._tbl.tr_lst)[2:]: t._tbl.remove(r)
for c,x in enumerate(('Sushil Behera, Dhenkanal','Team lead, builder','Independent')): cell(1,t,1,c,x)
# 2
P(2,9,"DISCOMs serving 95 lakh consumers¹ handled 18 lakh outage and billing cases in 2022-23². Electrical accidents killed 80 people, staff included, in FY26³: danger cannot wait.")
P(2,14,'Mostly sorted by hand (Applicant Guide). TPCODL resolved 33% of bill complaints on time², citing meter delays.')
P(2,19,"Mixed scripts, noisy labels. DISCOMs cite cyclones, nor’westers¹. TPSODL has scattered settlements, large tribal population¹.")
P(2,24,"Keyword rules and first routing. Measures: category-average accuracy, safety recall, false alarms, routing.")
src(2,'OERC: ¹tariff order FY26; ²2022-23 standards; ³FY26 reviews')
LINKS={'¹tariff order FY26':'https://www.orierc.org/CuteSoft_Client/writereaddata/upload/DISCOM_TARIFF_ORDER_FY_2025-26.pdf',
 '²2022-23 standards':'https://www.tpcentralodisha.com/pdf/customerzone/tariff_regulations/performance/Guaranteed_Standards22_23.pdf',
 '³FY26 reviews':'https://www.orierc.org/CuteSoft_Client/writereaddata/upload/PerfomanceTPCODLuptoMar2026.pdf'}
def link_runs(n,i,links):  # split the source line into runs; each footnote part becomes a clickable link
    q=sh(n,i).text_frame.paragraphs[0]; r0=q.runs[0]; txt=r0.text
    parts=re.split('('+'|'.join(map(re.escape,links))+')',txt)
    prev=r0._r
    for k in parts[1:]:
        if k: c=copy.deepcopy(r0._r); prev.addnext(c); prev=c
    r0.text=parts[0]
    for r,k in zip(q.runs[1:],[k for k in parts[1:] if k]):
        r.text=k
        if k in links: r.hyperlink.address=links[k]
link_runs(2,4,LINKS)
# 3
P(3,9,'Agents and section officers see category, urgency, office and reason. Danger alerts go out at once; repeats merge into one ticket, matched to outage logs.')
P(3,14,'Word and character patterns suit mixed script. Safety words, even misspelt, only raise urgency. Multilingual models join only if they win.')
P(3,25,'Complaint text, outcomes, locations, routing trail, time limits and office list.')
P(3,27,'Outage logs, call transcripts, feedback and event calendar.')
P(3,32,'Build an officer screen and scoring service. Train on earlier months; test unseen months by language and channel. Check safety labels by hand; compare with keyword rules. Time an officer with and without suggestions.',10.5)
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
lab(3.12,4.09,2.1,'Confident cases and danger alerts',NAVY)
line(4.17,4.84,4.17,4.95,col=ORG); line(4.17,4.95,3.04,4.95,col=ORG); line(3.04,4.95,3.04,4.84,True,ORG)
lab(1.52,4.86,1.45,'Overrides improve the AI',ORG)
# 4
rm(4,4)
P(4,9,"A separate safety check favours catching danger. Category, urgency, office and repeats share one flow. Automates only when category and office are both sure.")
P(4,14,'Latest months stay locked, after a one-day gap. We also measure personal details removed.')
P(4,16,'Safety recall; automated accuracy; routing minutes',par=1,size=9); P(4,18,'Keyword rules, recorded time: measure first',par=1,size=9); P(4,20,'Recall 95% floor, 99% target; automated 95%',par=1,size=9)
P(4,25,'Data platform architect, 14+ years: Snowflake, dbt, AWS. Fluent Odia.')
t=next(x for x in S[3].shapes if x.has_table).table
for r,(a,b) in enumerate([('Noisy labels','Hand-check a sample'),('Few danger examples','Rules, model and safety question'),('Weak Odia results','Unsure cases go to people')],1):
    cell(4,t,r,0,a); cell(4,t,r,1,b)
# 5
P(5,7,'₹54 lakh')
P(5,8,'All four DISCOMs, staff time at assumed ₹100/hour. Low ₹24 lakh, high ₹84 lakh.',10)
P(5,10,'System cost per 1,000 cases'); P(5,11,'~₹1,330'); P(5,12,'Assumed ₹24 lakh yearly cost ÷ 18.03 lakh cases¹.',10)
for i in (10,): sh(5,i).text_frame.paragraphs[0].runs[0].font.color.rgb=ORG
P(5,15,'~1,040 hours'); P(5,16,'18.03 lakh cases¹ × assumed 60% automated × 3 minutes.',10)
for i in (7,11,15): sh(5,i).text_frame.paragraphs[0].runs[0].font.color.rgb=NAVY
P(5,19,'Section officers confirm alerts and correct routing.')
P(5,22,'₹12 lakh/year for TPCODL, ₹24 lakh for four (assumed): support and hosting.')
P(5,25,'One TPCODL division in shadow mode, then all 20 tracking satisfaction, then four DISCOMs.')
P(5,28,'Runs on utility servers. Reasons shown. People can re-route any case.')
src(5,'¹OERC 2022-23. Low 40% × 2 min; high 70% × 4 min')
# 6
P(6,105,'DISCOMs, sharing one system: less sorting time and earlier danger alerts. Safety value and delay payments are not counted.')
P(6,110,'Saves staff time, not cash. Year 1 TPCODL; year 2 adds TPNODL; year 3 adds the rest. New areas start at half benefit.')
P(6,115,'One division, four months: intake, triage, routing, officer screen. ₹8 lakh (assumed): ₹6 lakh development, ₹2 lakh labelling and hosting.',10.5)
cost=[8,12,16,24]; sav=[0,8,25,44]; net=[b-a for a,b in zip(cost,sav)]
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
print('net',net,'roi',roi,'irr',lo,'payback',24+12*3/20,'BE',sum(cost)/sum(sav))
P(6,126,f'{round(roi*100)}% over 3 years',par=1); P(6,128,f'About {round(lo*100)}%, MVP as year 0',par=1); P(6,130,'About 26 months after go-live',par=1)
src(6,'All costs assumed. Low case ROI −43%; high case about 100%. Break-even 78%.')
for i in (126,128,130): pass
# notes: workings, not instructions
for n,ids,z in ((2,(9,14,19,24),13.5),(4,(9,),11.5),(5,(19,22,25,28),12.5),(6,(105,110),11.5)):
    for i in ids:
        for r in sh(n,i).text_frame.paragraphs[0].runs: r.font.size=Pt(z)
for n in (2,5,6): sh(n,4).text_frame.paragraphs[0].runs[0].font.size=Pt(9)
for n in (2,5): sh(n,4).left=I(5.95); sh(n,4).width=I(3.55)
notes(1,'')
notes(2,'Sources and workings.\n95 lakh consumers: OERC tariff order FY 2025-26.\n18 lakh = fuse-off 10,01,650 + line breakdown 3,12,718 + major breakdown 15,295 + transformer failure 8,589 + bill complaints 4,64,995 = 18,03,247 across four DISCOMs in 2022-23, including cases carried over (OERC, as reported on affidavit).\nTPCODL bill complaints 2022-23: 37,604 of 1,12,476 resolved within the specified time.\nDeaths 2025-26: TPCODL 31, TPNODL 19, TPSODL 6, TPWODL 24 (OERC annual performance reviews, May 2026). Includes DISCOM staff. Cyclones and nor\'westers: DISCOM submission in the OERC tariff order FY 2025-26 (p. 31), made about billing. TPSODL large tribal population and scattered settlement: same order, p. 158. Sorting by hand: Applicant Guide, Problem 6. We do not claim a complaint came before each accident.')
S[1].notes_slide.notes_text_frame.text+='\nLinks. Consumers: '+LINKS['¹tariff order FY26']+' (pp. 54, 65). Cases: '+LINKS['²2022-23 standards']+' (OERC, performance of DISCOMs 2022-23, on affidavit). Deaths: '+', '.join(f'https://www.orierc.org/CuteSoft_Client/writereaddata/upload/Perfomance{d}uptoMar2026.pdf' for d in ('TPCODL','TPNODL','TPSODL','TPWODL'))
notes(3,'Stage 1 uses no challenge data. Stage 2 uses only the masked data supplied.')
notes(4,'No results are claimed. The prototype has run on made-up data only. Danger alerts are never merged or automated. The 95-99% range was given by the organisers as industry standard in an e-mail reply; no exact pass mark was given.')
notes(5,'Cases 2022-23 (OERC, as reported on affidavit, carry-overs included): TPCODL 5,35,781; TPNODL 5,87,522; TPWODL 4,16,155; TPSODL 2,63,789; total 18,03,247. We assume each case needs sorting once.\nExpected: 60% x 3 min = 54,097 hours = 1,040 a week = Rs 54 lakh at Rs 100. Low: 40% x 2 min = 24,043 hours = Rs 24 lakh. High: 70% x 4 min = 84,152 hours = Rs 84 lakh.\nCost per 1,000: Rs 24 lakh / 18.03 lakh = Rs 1,331.\nDelay payments under the draft OERC Standards of Performance Regulations (August 2025) are left out: no final version was found and TPCODL links bill delays to meters.\nAutomation, minutes, wage and costs are assumptions to test in a pilot.')
notes(6,f'All costs are assumptions. Yearly staff-time saving at expected case, Rs lakh: TPCODL 16.1, TPNODL 17.6, TPWODL 12.5, TPSODL 7.9. Year 1 = half TPCODL; year 2 = TPCODL + half TPNODL; year 3 = both + half of the other two. Full Rs 54 lakh comes in year 4. Cost = Rs 12 lakh + Rs 4 lakh per added DISCOM. Net {net}. ROI = {sum(net)}/{sum(cost)}. IRR: MVP as year 0. Payback = 24 months + 3/20 of year 3. Low case ROI -43%, high case 100%. Low case scales savings by 24/54, high by 84/54.')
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
