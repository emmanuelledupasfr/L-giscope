"""Backtest du moteur temporel de Légiscope sur un journal du collecteur (journal/AAAA-MM-JJ.jsonl).
À chaque sort constaté, on prévoit l'heure de passage des blocs suivants avec les seules données connues à cet instant,
puis on compare à l'heure réelle (appel ou fin du bloc précédent). Dérouleurs eLiasse attendus dans /tmp/claude-0/an/bt/<examen>.json."""
import json, datetime, itertools, sys, math
J='/home/user/l-giscope/journal/2026-11-30.jsonl'
E=[json.loads(l) for l in open(J)]
P=lambda t: datetime.datetime.fromisoformat(t).timestamp()/60  # minutes
DONE=lambda s: s and s not in ('Aucun','En discussion')
LOST=lambda s: any(x in (s or '') for x in ('Non soutenu','Retiré','Tombé','Irrecevable'))
# séances publiques du 30/11 : 16h00 (fin estimée 20h00), 21h30 (fin 23h59)
CAL=[(P('2026-11-30T16:00:00'),P('2026-11-30T20:00:00')),(P('2026-11-30T21:30:00'),P('2026-11-30T23:59:00'))]
def place(t0,mins,cal):
    if not cal: return t0+mins
    t=t0; rest=mins; i=next((k for k,s in enumerate(cal) if s[1]>t),None)
    if i is None: return t+rest
    while rest>0 and i<len(cal):
        st,en=cal[i]
        if t<st: t=st
        room=en-t
        if rest<=room: return t+rest
        rest-=max(0,room); i+=1
        if i<len(cal): t=cal[i][0]
    return t+rest
def flat_of(ex):
    d=json.load(open('/tmp/claude-0/an/bt/%s.json'%ex)); out=[]
    for p in d['places']:
        for a in p['amendements']:
            if a.get('estVisible') is not False: out.append(a)
    return out
def blocks(flat):
    B=[];cur=None
    for i,a in enumerate(flat):
        dc,idn=a.get('positionDiscussionCommune'),a.get('positionDiscussionIdentique')
        if dc and dc!='Premier' and cur and cur['k']=='dc' and cur['o']: cur['m'].append(i)
        elif dc=='Premier': cur={'k':'dc','m':[i],'o':True}; B.append(cur)
        elif a.get('estSousAmendement') and cur: cur['m'].append(i)
        elif idn and idn!='Premier' and cur and cur['k']=='id' and cur['o']: cur['m'].append(i)
        elif idn=='Premier': cur={'k':'id','m':[i],'o':True}; B.append(cur)
        else: cur={'k':'one','m':[i],'o':False}; B.append(cur)
        if cur['k']=='dc' and dc=='Dernier': cur['o']=False
        if cur['k']=='id' and idn=='Dernier' and not dc: cur['o']=False
    return B
def run(ex,prm,cal,pace=23.5,verbose=False):
    flat=flat_of(ex); B=blocks(flat); idx={a['uid']:i for i,a in enumerate(flat)}
    S={}; A={}
    for e in E:
        if e.get('ex')!=ex: continue
        if e['k']=='sort' and e['am'] in idx and e['am'] not in S and DONE(e['sort']): S[e['am']]=(P(e['t']), e.get('prev') and P(e['t'])-P(e['prev'])<=1.5, e['sort'])
        if e['k']=='appel' and e['am'] in idx and e['am'] not in A: A[e['am']]=P(e['t'])
    # vérité terrain : début réel d'un bloc = premier appel d'un membre, sinon fin du bloc précédent
    end=[max(S[flat[i]['uid']][0] for i in b['m']) if all(flat[i]['uid'] in S for i in b['m']) else None for b in B]
    start=[]
    for j,b in enumerate(B):
        ap=[A[flat[i]['uid']] for i in b['m'] if flat[i]['uid'] in A]
        cand=([min(ap)] if ap else [])+([end[j-1]] if j and end[j-1] is not None else [])
        start.append(min(cand) if cand else None)
    taus=sorted(set(v[0] for v in S.values()))
    res=[]
    for tau in taus:
        doneU={u for u,v in S.items() if v[0]<=tau}
        isd=lambda a: a['uid'] in doneU
        dA=[a for a in flat if isd(a)]
        r=sum(LOST(S[a['uid']][2]) for a in dA)/len(dA) if len(dA)>=8 else 0.2
        W=[]
        for b in B:
            w=0
            for jj,i in enumerate(b['m']):
                base=1 if jj==0 else (prm['dc'] if b['k']=='dc' else (prm['id'] if b['k']=='id' else 0.6))
                w+=base*(1 if isd(flat[i]) else 1-prm['lost']*r)
            W.append(w)
        c=len(flat)/max(1,sum(W)); m0=60/pace; prior=[w*c*m0 for w in W]
        ends=[e_ if (e_ is not None and e_<=tau and all(S[flat[i]['uid']][1] for i in B[j]['m'])) else None for j,e_ in enumerate(end)]
        so=sp=n=0; last=None
        for j in range(len(B)):
            if ends[j] is None: continue
            if last is not None:
                d=ends[j]-ends[last]; pr=sum(prior[last+1:j+1])
                if 0<d<25 and j-last<=3: so+=d; sp+=pr; n+=1
            last=j
        kObs=so/sp if sp>0 else 1; k=min(3,max(0.3,(n*kObs+prm['shr'])/(n+prm['shr'])))
        lastd=max([j for j,b in enumerate(B) if any(isd(flat[i]) for i in b['m'])] or [-1])
        ft=next((j for j,b in enumerate(B) if j>=lastd and any(not isd(flat[i]) for i in b['m'])),None)
        if ft is None: continue
        le=max([x for x in ends if x is not None] or [0]); el=tau-le if le and tau-le<45 else 0
        cum=0; v=0
        for j in range(ft,len(B)):
            if all(isd(flat[i]) for i in B[j]['m']): continue
            d=prior[j]*k; sd=math.sqrt(v+(prm['sys']*cum)**2)
            if start[j] is not None and start[j]>tau+0.5:
                mid=place(tau,cum,cal); lo=place(tau,max(0,cum-sd),cal); hi=place(tau,cum+sd,cal)
                res.append(dict(h=start[j]-tau,err=mid-start[j],inr=lo<=start[j]<=hi,w=hi-lo))
            dj=d if not(j==ft and el) else max(d*0.25,d-el)
            cum+=dj; v+=(prm['cv']*dj)**2
    return res
def summ(res):
    out={}
    for name,lo,hi in (('<30 min',0,30),('30-90 min',30,90),('90-240 min',90,240)):
        R=[x for x in res if lo<=x['h']<hi]
        if R: out[name]=(len(R),sum(abs(x['err']) for x in R)/len(R),sum(x['err'] for x in R)/len(R),sum(x['inr'] for x in R)/len(R),sum(x['w'] for x in R)/len(R))
    return out
SETS=[('EXANR5L17PO838901B3495P0D1',CAL),('EXANR5L17PO838901BTC3496P0D1',CAL),('EXANR5L17PO420120B3488P0D1',[])]
BASE=dict(dc=0.55,id=0.3,lost=0.7,cv=0.7,sys=0.15,shr=3)
def total(prm,show=False):
    allr=[];score=0
    for ex,cal in SETS:
        r=run(ex,prm,cal); allr+=r
        if show: print(ex[-14:],summ(r))
    s=summ(allr)
    if show: print('TOTAL',s)
    mae=sum(x['err'].__abs__() for x in allr)/len(allr); cov=sum(x['inr'] for x in allr)/len(allr)
    return mae,cov,s
if __name__=='__main__' and 0:
    print('== base'); print(total(BASE,True)[:2])
    best=None
    for dc,idn,cv,sysv,shr in itertools.product([0.3,0.55,0.8],[0.15,0.3,0.5],[0.7,1.0,1.4],[0.15,0.25],[1,3,6]):
        prm=dict(dc=dc,id=idn,lost=0.7,cv=cv,sys=sysv,shr=shr); mae,cov,_=total(prm)
        sc=mae+30*abs(cov-0.68)   # précision, et une fourchette qui couvre ~68 % des cas
        if not best or sc<best[0]: best=(sc,prm,mae,cov)
    print('== best',best); total(best[1],True)
