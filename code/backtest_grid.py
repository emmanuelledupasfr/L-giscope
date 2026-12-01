import itertools
from bt import total
best=None
for dc,idn,cv,sysv,shr in itertools.product([0.2,0.3,0.4],[0.05,0.1,0.15],[1.4,1.8,2.2],[0.25,0.35],[6,10]):
    prm=dict(dc=dc,id=idn,lost=0.7,cv=cv,sys=sysv,shr=shr); mae,cov,_=total(prm)
    sc=mae+30*abs(cov-0.68)
    if not best or sc<best[0]: best=(sc,prm,mae,cov)
print(best); total(best[1],True)
