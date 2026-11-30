// ---------- amendement : lecture du dispositif et consolidation ----------
const cleanT=s=>String(s||'').replace(/[  ]/g,' ').replace(/‑/g,'-').replace(/[’]/g,"'").replace(/\s+/g,' ').trim();
function htmlParas(h){if(!h)return [];const doc=new DOMParser().parseFromString(h,'text/html');const ps=[...doc.querySelectorAll('p')];
  return (ps.length?ps.map(p=>p.textContent):[doc.body.textContent]).map(cleanT).filter(x=>x&&x!=='');}
function refArticle(h){
  if(!h)return null;const doc=new DOMParser().parseFromString(h,'text/html');
  const title=cleanT((doc.querySelector('.a9ArticleNum')||{}).textContent||'');
  const al=[];doc.querySelectorAll('p').forEach(p=>{const pa=p.querySelector('.aEloiPastille');const t=cleanT(p.textContent);if(!t)return;
    if(pa){const n=+(cleanT(pa.textContent).replace(/[()]/g,''));al.push({n,segs:[{t:cleanT(t.replace(cleanT(pa.textContent),'')),k:'='}],st:'='});}
    else if(al.length&&!p.classList.contains('a9ArticleNum')&&/^[«"]/.test(t))al[al.length-1].segs[0].t+=' '+t;});
  return al.length?{title,al}:null;
}
const unq=s=>cleanT(s).replace(/^[«"]\s*/,'').replace(/\s*[»"]\s*[.;,]?\s*$/,'').trim();
const quotes=s=>[...s.matchAll(/«\s*([^»]*?)\s*»/g)].map(m=>cleanT(m[1]));
const ENUM=/^((?:[IVX]+|[A-Z])\s*\.?\s*[–-]\s*|\d+°\s*(?:bis|ter)?\s*|[a-z]\)\s*)+/;
function needQ(tl){
  if(/substituer|sont? remplac|est remplac/.test(tl))return 2;
  if(/(apr[eè]s|avant) (?:la (?:premi[eè]re |deuxi[eè]me |seconde |derni[eè]re )?occurrence d[ue]s? |les |le |la |l')?(mots?|r[ée]f[ée]rences?|ann[ée]e|signe|nombre|chiffre)\b/.test(tl))return 2;
  if(/supprimer (?:les mots|le mot|la r[ée]f[ée]rence|les r[ée]f[ée]rences)/.test(tl))return 1;
  if(/(ajouter|ins[ée]rer) (?:les mots|le mot|la phrase|les phrases)|compl[ée]ter .*par (?:les mots|le mot|la phrase|les phrases|une phrase)/.test(tl))return 1;
  return 0;
}
function parseOps(disp){
  const ps=htmlParas(disp), ops=[];let cur=null, ctxAl=null, rest=false;
  for(let i=0;i<ps.length;i++){
    const raw=ps[i];
    if(rest){cur.content.push(unq(raw.replace(ENUM,'')));continue;}
    let t=raw.replace(ENUM,'').trim().replace(/^en cons[ée]quence,?\s*/i,'');t=t.charAt(0).toUpperCase()+t.slice(1);
    if(/^[«"]/.test(t)&&cur&&cur.wants){cur.content.push(unq(t));continue;}
    let tl=t.toLowerCase();
    const need=needQ(tl);
    while(need&&quotes(t).length<need&&i+1<ps.length){i++;t+=' '+ps[i];}
    tl=t.toLowerCase();
    const alm=tl.match(/alin[ée]as?\s+(\d+)(?:\s+(?:à|et)\s+(\d+))?/);
    if(alm)ctxAl=[+alm[1],alm[2]?+alm[2]:+alm[1],/\bet\b/.test(alm[0])];
    const q=quotes(t); let op=null;
    const pos=/premi[eè]re phrase/.test(tl)?1:(/(deuxi[eè]me|seconde) phrase/.test(tl)?2:0);
    if(/^supprimer cet article/.test(tl))op={k:'delart'};
    else if(/^r[ée]diger ainsi cet article/.test(tl)){op={k:'rewrite',content:[]};cur=op;rest=true;op.src=raw;ops.push(op);continue;}
    else if(/^(apr[eè]s|avant) l'article/.test(tl)&&/ins[ée]rer/.test(tl)){op={k:'newart',content:[]};cur=op;rest=true;op.src=raw;ops.push(op);continue;}
    else if(/supprimer (?:l'alin[ée]a|les alin[ée]as)/.test(tl)&&alm)op={k:'delal',a:ctxAl};
    else if(/^substituer aux? alin[ée]as?/.test(tl)&&alm)op={k:'repal',a:ctxAl,range:true,content:q.length?[q.join(' ')]:[],wants:!q.length};
    else if(/^r[ée]diger ainsi les alin[ée]as/.test(tl)&&alm)op={k:'repal',a:ctxAl,range:true,content:q.length?[q.join(' ')]:[],wants:!q.length};
    else if(/^supprimer la (premi[eè]re|deuxi[eè]me|seconde|troisi[eè]me|derni[eè]re) phrase/.test(tl)&&alm&&!q.length)op={k:'delphr',a:ctxAl,n:/premi/.test(tl)?1:(/deuxi|seconde/.test(tl)?2:(/troisi/.test(tl)?3:-1))};
    else if(/r[ée]diger ainsi l'alin[ée]a/.test(tl)&&alm)op={k:'repal',a:ctxAl,content:q.length?[q.join(' ')]:[],wants:!q.length};
    else if(/^(apr[eè]s|avant) l'alin[ée]a/.test(tl)&&/ins[ée]r/.test(tl)&&alm)op={k:'insal',before:/^avant/.test(tl),a:ctxAl,content:[],wants:true};
    else if(/^compl[ée]ter cet article/.test(tl))op={k:'append',content:q.length?[q.join(' ')]:[],wants:!q.length};
    else if(need===2&&/substituer|remplac/.test(tl)&&q.length>=2&&ctxAl)op={k:'subst',a:ctxAl,from:q[0],to:q[1]};
    else if(need===1&&/supprimer/.test(tl)&&q.length&&ctxAl)op={k:'delw',a:ctxAl,w:q};
    else if(need===2&&q.length>=2&&ctxAl)op={k:'insw',a:ctxAl,after:q[0],w:q[1],before:/\bavant\b/.test(tl.split('«')[0])};
    else if(need===1&&/^au d[ée]but/.test(tl)&&q.length&&ctxAl)op={k:'preal',a:ctxAl,w:q.join(' ')};
    else if(need===1&&q.length&&ctxAl)op={k:'appal',a:ctxAl,pos:/^apr[eè]s la/.test(tl)?pos:0,content:[q.join(' ')]};
    else if(/compl[ée]ter (?:l'alin[ée]a|cet alin[ée]a)/.test(tl)&&ctxAl)op={k:'appal',a:ctxAl,pos:0,content:[],wants:true};
    else if(/^[àa] (?:la (?:premi[eè]re|deuxi[eè]me|seconde|derni[eè]re) phrase de )?l'alin[ée]a\s+\d+\s*:?$/.test(tl)||/^l'alin[ée]a\s+\d+ est ainsi modifi/.test(tl))op={k:'ctx'};
    if(op){if(op.k!=='ctx'){op.src=t;ops.push(op);}cur=op.wants?op:null;}
    else {ops.push({k:'?',src:t});cur=null;}
  }
  return ops;
}
function consolidate(ref,disp){
  const ops=parseOps(disp);
  const res={ops,unknown:ops.filter(o=>o.k==='?'),deleted:false,newart:null,al:ref?JSON.parse(JSON.stringify(ref.al)):[]};
  const idx=n=>res.al.findIndex(x=>x.n===n&&x.st!=='+');
  const targets=a=>{const out=[];if(a[2]){[a[0],a[1]].forEach(n=>{const i=idx(n);if(i>=0)out.push(i)});}else for(let n=a[0];n<=a[1];n++){const i=idx(n);if(i>=0)out.push(i);}return out;};
  const fail=o=>res.unknown.push(o);
  function inSegs(item,find,fn){for(let s=0;s<item.segs.length;s++){const g=item.segs[s];if(g.k!=='=')continue;const p=g.t.indexOf(find);if(p<0)continue;
      const before=g.t.slice(0,p),after=g.t.slice(p+find.length);const mid=fn(find);item.segs.splice(s,1,...[{t:before,k:'='},...mid,{t:after,k:'='}].filter(x=>x.t!==''));return true;}return false;}
  for(const o of ops){
    if(o.k==='?')continue;
    if(o.k==='delart'){res.deleted=true;res.al.forEach(x=>{x.st='-';x.segs=[{t:x.segs.map(s=>s.t).join(''),k:'-'}]});continue;}
    if(o.k==='newart'){res.newart=o.content;continue;}
    if(!ref){fail(o);continue;}
    if(o.k==='rewrite'){res.al.forEach(x=>{x.st='-';x.segs=[{t:x.segs.map(s=>s.t).join(''),k:'-'}]});o.content.forEach(c=>res.al.push({n:null,st:'+',segs:[{t:c,k:'+'}]}));continue;}
    if(o.k==='append'){o.content.forEach(c=>res.al.push({n:null,st:'+',segs:[{t:c,k:'+'}]}));continue;}
    const T=targets(o.a); if(!T.length){fail(o);continue;}
    if(o.k==='delal'){T.forEach(i=>{const x=res.al[i];x.st='-';x.segs=[{t:x.segs.map(s=>s.t).join(''),k:'-'}]});continue;}
    if(o.k==='repal'&&o.range){T.forEach(i=>{const x=res.al[i];x.st='-';x.segs=[{t:x.segs.map(s=>s.t).join(''),k:'-'}]});res.al.splice(T[T.length-1]+1,0,...o.content.map(c=>({n:null,st:'+',segs:[{t:c,k:'+'}]})));continue;}
    if(o.k==='repal'){const i=T[0],x=res.al[i];x.segs=[{t:x.segs.map(s=>s.t).join(''),k:'-'},{t:' ',k:'='},...o.content.map(c=>({t:c,k:'+'}))];x.st='~';continue;}
    if(o.k==='insal'){let i=o.before?T[0]:T[T.length-1]+1;while(!o.before&&res.al[i]&&res.al[i].st==='+')i++;res.al.splice(i,0,...o.content.map(c=>({n:null,st:'+',segs:[{t:c,k:'+'}]})));continue;}
    if(o.k==='appal'){const x=res.al[T[T.length-1]];
      if(o.pos){let txt=x.segs.map(s=>s.t).join(''),cnt=0,cut=-1;const re=/[.!?»](\s)/g;let m;while((m=re.exec(txt))){cnt++;if(cnt===o.pos){cut=m.index+1;break;}}
        if(cut>0&&x.segs.length===1&&x.segs[0].k==='='){x.segs=[{t:txt.slice(0,cut),k:'='},{t:' '+o.content.join(' '),k:'+'},{t:txt.slice(cut),k:'='}];x.st='~';continue;}}
      o.content.forEach(c=>x.segs.push({t:' '+c,k:'+'}));x.st='~';continue;}
    if(o.k==='delphr'){const x=res.al[T[0]];if(x.segs.length!==1||x.segs[0].k!=='='){fail(o);continue;}
      const ph=x.segs[0].t.match(/[^.!?]+(?:[.!?]+(?:\s+|$)|$)/g)||[];const n=o.n<0?ph.length:o.n;if(n<1||n>ph.length){fail(o);continue;}
      x.segs=ph.map((p,j)=>({t:p,k:j===n-1?'-':'='}));x.st='~';continue;}
    if(o.k==='preal'){const x=res.al[T[0]];x.segs.unshift({t:o.w+' ',k:'+'});x.st='~';continue;}
    if(o.k==='subst'){if(!T.some(i=>inSegs(res.al[i],o.from,f=>[{t:f,k:'-'},{t:o.to,k:'+'}])))fail(o);else T.forEach(i=>res.al[i].st=res.al[i].st==='='?'~':res.al[i].st);continue;}
    if(o.k==='delw'){let ok=true;o.w.forEach(w=>{if(!T.some(i=>inSegs(res.al[i],w,f=>[{t:f,k:'-'}])))ok=false;});if(!ok)fail(o);else T.forEach(i=>res.al[i].st='~');continue;}
    if(o.k==='insw'){if(!T.some(i=>inSegs(res.al[i],o.after,f=>o.before?[{t:o.w+' ',k:'+'},{t:f,k:'='}]:[{t:f,k:'='},{t:' '+o.w,k:'+'}])))fail(o);else T.forEach(i=>res.al[i].st='~');continue;}
  }
  return res;
}
function opSummary(disp){
  const ops=parseOps(disp);if(!ops.length)return '';const k=ops[0].k;
  return {delart:"Supprime l'article",rewrite:"Réécrit entièrement l'article",newart:'Crée un article additionnel',delal:'Supprime un ou plusieurs alinéas',repal:'Réécrit un alinéa',insal:'Insère un ou plusieurs alinéas',append:"Complète l'article",subst:'Modifie la rédaction',delw:'Supprime des mots',insw:'Ajoute des mots',appal:'Complète un alinéa',preal:'Modifie le début d’un alinéa','?':'Modifie le texte'}[k]+(ops.length>1?` (${ops.length} modifications)`:'');
}
function codeRefs(text){const out=new Set();const re=/articles?\s+((?:L|R|D|LO)\.?\s*\d+(?:-\d+)*)[^.;]{0,80}?\b(code\s+(?:de |des |du |d')[a-zéèêàçôîû' -]{3,60}?)(?=[,.;:)]|\s+(?:est|sont|ainsi|par|dans|et)\b)/gi;
  let m;while((m=re.exec(text))){out.add(cleanT(m[1]).replace(/\s+/g,' ')+'|'+cleanT(m[2]));}return [...out].slice(0,6).map(x=>x.split('|'));}
