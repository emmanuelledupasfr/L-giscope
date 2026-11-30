"""Pré-charge les fiches d'amendements (dispositif, exposé, cosignataires, article visé) des textes en cours dans eLiasse.
Sortie : app/fiches.js  (window.FICHES = {a: {uid: fiche}, r: {cle: html simplifié}})"""
import json, urllib.request, os, ssl, re, html, sys, time
B = 'https://eliasse.assemblee-nationale.fr/api-eliasse/'
handlers = []
if os.environ.get('HTTPS_PROXY'):
    handlers.append(urllib.request.ProxyHandler({'https': os.environ['HTTPS_PROXY']}))
ca = '/root/.ccr/ca-bundle.crt'
handlers.append(urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()))
op = urllib.request.build_opener(*handlers)
def g(p):
    for k in range(3):
        try: return json.load(op.open(B + p, timeout=60))
        except Exception as e:
            if k == 2: raise
            time.sleep(2)
P = re.compile(r'<p\b([^>]*)>(.*?)</p>', re.S)
def txt(s): return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', s)).split())
def simplify(h):
    out = []
    for attrs, inner in P.findall(h or ''):
        t = txt(inner)
        if not t: continue
        if 'a9ArticleNum' in attrs: out.append('<p class="a9ArticleNum">%s</p>' % html.escape(t)); continue
        m = re.search(r'<span class="aEloiPastille"[^>]*>(.*?)</span>', inner, re.S)
        if m:
            pa = txt(m.group(1)); body = txt(inner.replace(m.group(0), '', 1))
            out.append('<p class="aLoiTexte"><span class="aEloiPastille">%s </span>%s</p>' % (html.escape(pa), html.escape(body)))
        else:
            out.append('<p>%s</p>' % html.escape(t))
    return ''.join(out)
def clean_html(h):  # dispositif / exposé : on ne garde que des paragraphes de texte
    ps = [txt(x) for _, x in P.findall(h or '')] or [txt(h or '')]
    return ''.join('<p>%s</p>' % html.escape(p) for p in ps if p)
examens = g('examens')
target = examens
A, R = {}, {}
PER = {}
for e in target:
    mine = PER.setdefault(e['uid'], [])
    d = g('examens/%s/derouleur' % e['uid'])
    uids = [a['uid'] for p in d['places'] for a in p['amendements']]
    mine.extend(uids)
    for u in uids:
        if u in A: continue
        try: r = g('textes/%s/examens/%s/amendements/%s/with_neighbors' % (e['texte']['uid'], e['uid'], u))
        except Exception as ex: print('err', u, ex, file=sys.stderr); continue
        for a in (r if isinstance(r, list) else [r]):
            dv = a.get('division') or {}
            key = e['uid'] + '|' + (dv.get('divisionRef') or '')
            if key not in R and a.get('contenuHtmlDuTexteDeReference'): R[key] = simplify(a['contenuHtmlDuTexteDeReference'])
            A[a['uid']] = dict(t=dv.get('titre'), aa=dv.get('avantApres'), au=(a.get('auteur') or {}).get('libelle'), ar=(a.get('auteur') or {}).get('ref'),
                               ta=(a.get('auteur') or {}).get('typeAuteur'), c=[[c.get('uid'), c.get('libelle'), (c.get('prenom') or '') + ' ' + (c.get('nom') or '')] for c in (a.get('cosignataires') or [])],
                               d=clean_html(a.get('dispositif')), x=clean_html(a.get('exposeSommaire')), r=key, p=a.get('numeroParent'))
    print(e['uid'], len(uids), file=sys.stderr)
out = 'window.FICHES=' + json.dumps(dict(a=A, r=R, built=time.strftime('%Y-%m-%dT%H:%M')), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c') + ';'
open(os.environ.get('OUT') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app', 'fiches.js'), 'w').write(out)
print(len(A), len(R), len(out))

# Un fichier par texte (chargé par l'application seulement quand on ouvre ce texte) + un index des versions
import hashlib
SPLIT = os.environ.get('SPLIT')
if SPLIT:
    os.makedirs(SPLIT, exist_ok=True)
    built = time.strftime('%Y-%m-%dT%H:%M'); idx = {}
    for ex, uids in PER.items():
        a = {u: A[u] for u in uids if u in A}
        r = {k: v for k, v in R.items() if k.startswith(ex + '|')}
        body = json.dumps(dict(a=a, r=r), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        fn = os.path.join(SPLIT, ex + '.json')
        old = open(fn, encoding='utf-8').read() if os.path.exists(fn) else None
        if old != body: open(fn, 'w', encoding='utf-8').write(body)
        idx[ex] = {'n': len(a), 'h': hashlib.md5(body.encode()).hexdigest()[:10]}
    json.dump({'built': built, 'ex': idx}, open(os.path.join(SPLIT, 'index.json'), 'w'), separators=(',', ':'))
    print('split', len(idx), file=sys.stderr)
