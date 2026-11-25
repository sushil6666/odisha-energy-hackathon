"""Made-up data in the published shape. Not based on any challenge record."""
import numpy as np, pandas as pd
from common.safe import SYNTH, Refused, data_dir, safe_main

R = np.random.default_rng(7)
T = {  # category -> (sub_category, danger, English, Odia, mixed)
 "interruption": [("no_supply",0,"no power since morning in our area","ସକାଳୁ ବିଜୁଳି ନାହିଁ","sakalu current nahi amara gaan re"),
   ("no_supply",0,"light gone transformer side whole village dark","ଗାଁରେ ଅନ୍ଧାର ଲାଇନ ନାହିଁ","line nahi pura gaan andhara")],
 "voltage": [("low_voltage",0,"voltage very low fan not running","ଭୋଲଟେଜ କମ ଫ୍ୟାନ ଚାଲୁନି","voltage kam fan chaluni")],
 "metering": [("meter_fault",0,"meter display not working","ମିଟର ଖରାପ ହୋଇଛି","meter kharap display nahi")],
 "billing": [("wrong_bill",0,"bill amount too high this month","ବିଲ ବହୁତ ଅଧିକ ଆସିଛି","bill bahut adhika asichi")],
 "disconnection": [("reconnect",0,"paid dues but supply not reconnected","ଟଙ୍କା ଦେଲି ସଂଯୋଗ ହେଲାନି","paisa deli reconnect helani")],
 "new_connection": [("new_conn",0,"applied for new connection no reply","ନୂଆ ସଂଯୋଗ ଆବେଦନ କରିଛି","nua connection apply karichi")],
 "safety": [("fallen_wire",1,"live wire fallen on road near school","ତାର ଛିଣ୍ଡି ରାସ୍ତାରେ ପଡିଛି","tara chhindi rasta re padichi"),
   ("sparking",1,"sparking from pole very scary","ଖୁଣ୍ଟରୁ ନିଆଁ ଝୁଲ ବାହାରୁଛି","khunta ru spark baharuchi"),
   ("transformer_fire",1,"transformer caught fire smoke coming","ଟ୍ରାନ୍ସଫର୍ମରରେ ନିଆଁ","transformer re nia lagichi"),
   ("electric_shock",1,"cow got current touching pole stay","ଖୁଣ୍ଟ ଛୁଇଁ କରେଣ୍ଟ ମାରିଲା","khunta chhuin current marila")]}
EXTRA = {"en":["please help","urgent","third time calling","kindly check",""],"or":["ଦୟାକରି ଦେଖନ୍ତୁ","ଶୀଘ୍ର",""],"mixed":["please dekhantu","jaldi karantu",""]}


def noisy(s):
    s = list(s)
    if len(s) > 8 and R.random() < .45:
        s.pop(int(R.integers(len(s))))
    return "".join(s)


def p6(n=6000):
    cats = list(T); pr = [.33,.1,.12,.2,.06,.1,.09]
    start = pd.Timestamp("2025-01-01"); rows=[]; trail=[]; truth=[]
    secs=[f"S{i:02d}" for i in range(12)]
    i=0
    while i<n:
        c=R.choice(cats,p=pr); sub,d,*tx=T[c][R.integers(len(T[c]))]
        sec=R.choice(secs); t0=start+pd.Timedelta(minutes=int(R.integers(365*1440)))
        burst=int(R.integers(3,9)) if c=="interruption" and R.random()<.12 else 1
        for _ in range(burst):
            lang=R.choice(["en","or","mixed"],p=[.4,.3,.3]); text=tx[["en","or","mixed"].index(lang)]
            if R.random()<.25:  # vague text that no model can fully resolve
                text={"en":"electricity problem please send someone","or":"ବିଜୁଳି ସମସ୍ୟା ଅଛି","mixed":"current problem achi loka pathantu"}[lang]
            text=noisy(f"{text} {R.choice(EXTRA[lang])}".strip())
            t=t0+pd.Timedelta(minutes=int(R.integers(0,90)))
            lab=c if R.random()>.12 else R.choice([x for x in cats if x!=c])
            final={"billing":"BILL","metering":"MTR","new_connection":"NSC","disconnection":"BILL","safety":"SAFE"}.get(c,"OPS")+"_"+sec
            first=final if R.random()>.2 else "OPS_"+R.choice(secs)
            hrs=float(R.gamma(2,4))
            rows.append(dict(complaint_id=f"C{i:06d}",created_at=t,channel=R.choice(["call_centre","app","web","whatsapp","walk_in"]),
              complaint_text=text,category=lab,sub_category=sub if lab==c else "other",status="closed",closed_at=t+pd.Timedelta(hours=hrs),
              resolution_remarks="attended",reopened=bool(R.random()<.05),circle="K1",division="D"+sec[1],subdivision="SD"+sec[1:],section=sec,
              urban_rural=R.choice(["urban","rural"]),consumer_category=R.choice(["domestic","commercial","irrigation"])))
            trail.append(dict(complaint_id=f"C{i:06d}",seq=1,office=first,assigned_at=t+pd.Timedelta(minutes=5)))
            if first!=final: trail.append(dict(complaint_id=f"C{i:06d}",seq=2,office=final,assigned_at=t+pd.Timedelta(hours=hrs/2)))
            truth.append(dict(complaint_id=f"C{i:06d}",true_category=c,true_danger=bool(d),true_office=final,language=lang,
              true_fault=f"F{len(truth)}" if burst==1 else f"B{t0.value}_{sec}")); i+=1
    early=[k for k,r in enumerate(rows) if r["created_at"]<pd.Timestamp("2025-09-01")]
    hand=[dict(complaint_id=truth[k]["complaint_id"],category=truth[k]["true_category"],danger=truth[k]["true_danger"]) for k in R.choice(early,500,replace=False)]
    lim=[dict(category=c,urban_rural=u,hours=float(h)) for c,u,h in [("interruption","urban",6),("interruption","rural",24),("voltage","any",360),("metering","any",168),("billing","any",720),("disconnection","any",4),("new_connection","any",720),("safety","any",1)]]
    # Outage log: most real bursts, logged a little late, some still open, plus outages nobody complained about.
    Q=np.random.default_rng(11); b=pd.DataFrame(dict(f=[t["true_fault"] for t in truth],s=[r["section"] for r in rows],t=[r["created_at"] for r in rows])); b=b[b.f.str.startswith("B")].groupby("f").agg(s=("s","first"),t=("t","min"))
    olog=[dict(section=r.s,start_at=r.t+pd.Timedelta(minutes=int(Q.integers(-10,20))),mins=int(Q.integers(95,240))) for r in b.itertuples() if Q.random()<.85]
    olog+=[dict(section=Q.choice(secs),start_at=start+pd.Timedelta(minutes=int(Q.integers(365*1440))),mins=int(Q.integers(20,180))) for _ in range(150)]
    olog=[dict(outage_id=f"OUT{k:04d}",section=x["section"],start_at=x["start_at"],end_at=x["start_at"]+pd.Timedelta(minutes=x["mins"]) if Q.random()>.1 else pd.NaT) for k,x in enumerate(olog)]
    return {"p6_outage_log":olog,"p6_time_limits":lim,"p6_handcheck":hand,"p6_complaints":rows,"p6_routing":trail,"p6_truth":truth}


def p2(m=1000,days=120):
    H=np.arange(48)/2
    g=lambda mu,s:np.exp(-((H-mu)**2)/(2*s*s))
    A={"evening_home":.15+.35*g(7,1.2)+1.0*g(20,1.8),"day_shop":.1+1.0*g(13,3.2),"early_pump":.05+1.1*g(5,1.6),"flat_load":np.full(48,.5)}
    names=list(A); D=pd.date_range("2025-03-01",periods=days); rd=[]; pf=[]; bl=[]; tr=[]
    for i in range(m):
        a=R.choice(names,p=[.5,.22,.13,.15]); size=float(R.lognormal(0,.4))*(4 if a in("day_shop","flat_load") and R.random()<.6 else 1); smart=R.random()<.7
        cat={"evening_home":"domestic","day_shop":"commercial","early_pump":"irrigation","flat_load":"commercial"}[a]
        if R.random()<.15: cat="domestic"
        fid=f"FD{R.integers(1,6)}"; mid=f"M{i:04d}"
        pf.append(dict(meter_id=mid,consumer_category=cat,sanctioned_load_kw=round(size*3,1),tod_applicable=size*3>10 and cat!="irrigation",transformer_id=f"{fid}_T{R.integers(3)}",feeder_id=fid,division_id="D1",has_smart_meter=smart)); tr.append(dict(meter_id=mid,true_segment=a))
        base=np.array([A[a]*size*(1+.15*(a=="evening_home")*(d.month>=5))*(1.1 if d.day_of_week>4 and a=="evening_home" else 1) for d in D])
        k=np.clip(base*R.lognormal(0,.25,base.shape),0,None)*.5
        mon=pd.Series(k.sum(1),index=D).groupby(D.to_period("M")).sum()
        bl += [dict(meter_id=mid,bill_month=str(p),billed_kwh=round(float(v),1)) for p,v in mon.items()]
        if smart:
            ts=np.add.outer(D.values,(np.arange(48)*30).astype("timedelta64[m]")).ravel(); kk=k.ravel(); keep=R.random(len(kk))>.02
            x=pd.DataFrame(dict(meter_id=mid,read_at=ts[keep],kwh=kk[keep].round(4))); rd.append(pd.concat([x,x.sample(5,random_state=i)]))
    # Planted faults, own random stream so everything else stays the same.
    Q=np.random.default_rng(5); kinds=["stopped","stuck","silent","bill mismatch","over load"]; ft=[]; sm=[k for k in range(len(rd))]; load={x["meter_id"]:x["sanctioned_load_kw"] for x in pf}
    for n,k in enumerate(Q.choice(sm,60,replace=False)):
        x=rd[k].copy(); mid=x.meter_id.iloc[0]; kind=kinds[n%5]; a=D[0]+pd.Timedelta(days=int(Q.integers(5,45))); w=x.read_at.between(a,a+pd.Timedelta(days=int(Q.integers(9,20))))
        if kind=="stopped": x.loc[w,"kwh"]=0.0
        if kind=="stuck": x.loc[w,"kwh"]=.25
        if kind=="silent": x=x[~w]
        if kind=="over load": x.loc[w&(x.read_at.dt.hour==20),"kwh"]=load[mid]*1.2
        if kind=="bill mismatch":
            for r in bl:
                if r["meter_id"]==mid: r["billed_kwh"]=round(r["billed_kwh"]*.5,1)
        rd[k]=x; ft.append(dict(meter_id=mid,problem=kind))
    return {"p2_fault_truth":ft,"p2_readings":pd.concat(rd),"p2_profile":pf,"p2_billing":bl,"p2_truth":tr}


@safe_main
def main():
    d=data_dir()
    if d!=SYNTH.resolve(): raise Refused("Generator writes only to the synthetic folder.")
    (d/"raw").mkdir(parents=True,exist_ok=True); (d/"SYNTHETIC").write_text("made-up data\n")
    for f in ("label_sample.parquet","labels.sqlite","officer_log.sqlite","p2_review.sqlite","timing.sqlite"): (d/f).unlink(missing_ok=True)
    for k,v in {**p6(),**p2()}.items():
        x=pd.DataFrame(v)
        for c in x.select_dtypes("datetime"): x[c]=x[c].astype("datetime64[us]")
        x.to_parquet(d/"raw"/f"{k}.parquet",index=False); print(k,len(x))
if __name__=="__main__": main()
