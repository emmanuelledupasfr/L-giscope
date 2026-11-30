"""« Feuille jaune » de la Direction de la Séance : organisation des discussions générales (temps du rapporteur, temps par groupe).
Source : https://www.assemblee-nationale.fr/dyn/static/17/seance/discussion_generale.pdf  → feuille.js (window.FEUILLE)."""
import re, json, os, subprocess, sys, time, urllib.request, tempfile
URL = 'https://www.assemblee-nationale.fr/dyn/static/17/seance/discussion_generale.pdf'
OUT = os.environ.get('OUT') or 'feuille.js'
pdf = os.environ.get('PDF')
if not pdf:
    pdf = tempfile.mktemp(suffix='.pdf'); open(pdf, 'wb').write(urllib.request.urlopen(URL, timeout=120).read())
txt = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True, check=True).stdout
GRP = r'(RN|EPR|LFI-NFP|SOC|DR|EcoS|ECOS|Dem|DEM|HOR|LIOT|GDR|UDR|NI)'
MOIS = {m: i + 1 for i, m in enumerate('janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split())}
START = re.compile(r"^(Proposition de|Projet de|Deuxième lecture|Nouvelle lecture|Lecture définitive|Troisième lecture|Sous réserve|Débat|Texte)", re.I)
items, day, block = [], None, []
edition = re.search(r'PARIS, le (\d+)(?:er)? (\w+) (\d{4})', txt)
def flush():
    global block
    if not block: return
    gp, per, ni, notes = {}, None, None, []
    for it in block:
        r = it.pop('_r')
        for m in re.finditer(GRP + r'\s+(\d+)\s*’', r): gp[m.group(1).upper()] = int(m.group(2))
        m = re.search(r'(\d+)\s*’\s*par groupe', r); per = per or (int(m.group(1)) if m else None)
        m = re.search(r'(\d+)\s*’\s*pour un député non inscrit', r); ni = ni or (int(m.group(1)) if m else None)
    for it in block:
        it.update(groups=gp, per=per, ni=ni); items.append(it)
    block = []
cur = None; right = ''
for line in txt.split('\n'):
    if '\f' in line: line = line.replace('\f', '')
    m = re.match(r'^\s*-?\s*du (lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche) (\d+)(?:er)? (\w+) (\d{4})', line)
    if m:
        flush(); cur = None
        day = '%s-%02d-%02d' % (m.group(4), MOIS.get(m.group(3).lower(), 0), int(m.group(2))); continue
    if 'Temps d’organisation' in line or "Temps d'organisation" in line:
        flush(); cur = None; continue
    if not day: continue
    cut = re.search(r'\s{3,}(?:' + GRP + r'\s+\d|\d+\s*’\s*(?:par groupe|pour)|et \d+\s*’|\d+\s*’\s*\(\*\))', line)
    L, R = (line[:cut.start()], line[cut.start():]) if cut else (line, '')
    # les lignes « groupe  5’ » peuvent déborder à gauche de la colonne 60 : on cherche partout
    rr = R + ' ' + ' '.join(x.group(0) for x in re.finditer(GRP + r'\s+\d+\s*’', L))
    if block: block[-1]['_r'] += ' ' + rr
    l = L.strip()
    if re.match(r'^\(\*\)|^\(date limite|^\d+$', l): 
        if l.startswith('(date limite'): flush(); cur = None
        continue
    m = re.match(r'^Temps (?:du |de la |de chacun des |de chacune des |de l’)?(.*?)\s*:\s*(\d+)\s*’', l)
    if m and cur is not None:
        cur['rap'].append([m.group(1).strip(), int(m.group(2))]); cur['_open'] = False; continue
    if START.match(l):
        cur = dict(date=day, title=l, rap=[], _open=True, _r=rr); block.append(cur); continue
    if cur is not None and cur.get('_open') and l and not re.match(r'^Temps', l):
        cur['title'] += ' ' + l
flush()
for it in items:
    it.pop('_open', None); it['title'] = re.sub(r'\s+', ' ', it['title']).strip()
ed = '%s-%02d-%02d' % (edition.group(3), MOIS.get(edition.group(2).lower(), 0), int(edition.group(1))) if edition else ''
s = json.dumps(dict(built=time.strftime('%Y-%m-%dT%H:%M', time.gmtime()), edition=ed, src=URL, items=items), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
open(OUT, 'w').write('window.FEUILLE=' + s + ';')
print(len(items), ed)
for it in items[:60]: print(it['date'], it['rap'], it['per'], it['ni'], len(it['groups']), it['title'][:80])
