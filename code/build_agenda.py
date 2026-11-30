"""Agenda de l'Assemblée (séance + commissions) pour les 21 prochains jours, avec le titre des textes examinés.
Télécharge les données ouvertes (agenda, dossiers législatifs, organes) et écrit agenda.js (window.AGENDA)."""
import json, zipfile, io, os, re, sys, time, urllib.request, datetime as dt
B = 'https://data.assemblee-nationale.fr/static/openData/repository/17/'
def get(path):
    for k in range(3):
        try: return zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(B + path, timeout=300).read()))
        except Exception as e:
            if k == 2: raise
            time.sleep(5)
OUT = os.environ.get('OUT') or 'agenda.js'
LOC = os.environ.get('LOCAL_ZIPS')  # dossier contenant déjà les zips (tests)
def Z(path, local):
    return zipfile.ZipFile(os.path.join(LOC, local)) if LOC else get(path)
ag = Z('vp/reunions/Agenda.json.zip', 'Agenda.zip')
dos = Z('loi/dossiers_legislatifs/Dossiers_Legislatifs.json.zip', 'Dossiers.zip')
org = Z('amo/tous_acteurs_tous_mandats_tous_organes_historique/AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip', 'AMO30.zip')
O = {}
for n in org.namelist():
    if '/organe/' in n:
        o = json.loads(org.read(n))['organe']; O[o['uid']] = (o['libelle'], o['codeType'], o.get('libelleAbrege') or '')
DOS = {}
for n in dos.namelist():
    if '/dossierParlementaire/' in n:
        d = json.loads(dos.read(n))['dossierParlementaire']
        DOS[d['uid']] = dict(t=(d.get('titreDossier') or {}).get('titre') or '', p=((d.get('procedureParlementaire') or {}).get('libelle') or ''))
CAT = {'ASSEMBLEE': 'Séance publique', 'COMPER': 'Commission permanente', 'CNPE': "Commission d'enquête", 'CNPS': 'Commission spéciale',
       'MISINFO': "Mission d'information", 'MISINFOCOM': "Mission d'information", 'MISINFOPRE': "Mission d'information", 'DELEG': 'Délégation',
       'DELEGBUREAU': 'Délégation du Bureau', 'OFFPAR': 'Office parlementaire', 'GE': "Groupe d'études", 'GA': "Groupe d'amitié", 'GEVI': "Groupe d'études",
       'CMP': 'Commission mixte paritaire', 'CONFPT': 'Conférence des présidents', 'BUREAU': 'Bureau', 'API': 'Assemblée internationale', 'COMNL': 'Commission',
       'ORGEXTPARL': 'Organisme extraparlementaire', 'GP': 'Groupe politique'}
def nature(t):
    t = t.lower()
    for k, v in [('table ronde', 'Table ronde'), ('audition', 'Audition'), ('amendements', 'Examen des amendements'), ('examen', 'Examen de texte'), ('discussion', 'Discussion'),
                 ('questions au gouvernement', 'Questions au Gouvernement'), ('questions', 'Questions'), ('communication', 'Communication'), ('nomination', 'Nominations'),
                 ('vote', 'Vote'), ('déplacement', 'Déplacement'), ('rapport', 'Rapport')]:
        if k in t: return v
    return ''
def lst(x): return x if isinstance(x, list) else ([x] if x else [])
today = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)
d0 = (today - dt.timedelta(days=1)).date().isoformat(); d1 = (today + dt.timedelta(days=21)).date().isoformat()
items = []
for n in ag.namelist():
    r = json.loads(ag.read(n))['reunion']; st = r['timeStampDebut']
    if not (d0 <= st[:10] <= d1) or r['cycleDeVie']['etat'] == 'Supprimé': continue
    o = r.get('organeReuniRef')
    if not o: continue
    odj = r.get('ODJ') or {}; pts = []; dossiers = []
    for p in lst((odj.get('pointsODJ') or {}).get('pointODJ')):
        if p['cycleDeVie']['etat'] in ('Supprimé', 'Annulé') or not p.get('objet'): continue
        refs = [x for x in lst((p.get('dossiersLegislatifsRefs') or {}).get('dossierRef'))]
        txt = p['objet'].strip()
        ds = [dict(u=x, t=DOS[x]['t'], p=DOS[x]['p']) for x in refs if x in DOS]
        pts.append(dict(o=txt, d=ds))
        for x in ds:
            if x['u'] not in [y['u'] for y in dossiers]: dossiers.append(x)
    if not pts:
        for key in ('convocationODJ', 'resumeODJ'):
            it = (odj.get(key) or {}).get('item') if isinstance(odj.get(key), dict) else None
            pts = [dict(o=str(x), d=[]) for x in lst(it)]
            if pts: break
    # fusionne les points identiques (« Examen du texte » répété) en gardant les titres de dossiers
    merged = []
    for p in pts:
        m = next((q for q in merged if q['o'] == p['o']), None)
        if m: m['d'] += [x for x in p['d'] if x['u'] not in [y['u'] for y in m['d']]]
        else: merged.append(p)
    seance = r['@xsi:type'] == 'seance_type'
    lib, ct, ab = O.get(o, ('', '', ''))
    lieu = ' '.join(((r.get('lieu') or {}).get('libelleLong') or '').split())
    items.append(dict(t=st[:16], f=(r.get('timeStampFin') or '')[11:16], o=o, ol='Séance publique' if seance else (lib or 'Instance temporaire'),
                      k='Séance publique' if seance else CAT.get(ct, 'Mission ou commission temporaire'), p=[dict(o=x['o'][:500], d=x['d'][:4]) for x in merged[:8]],
                      e=r['cycleDeVie']['etat'], s=seance, n='Séance publique' if seance else nature(' '.join(x['o'] for x in merged[:2])), l=lieu[:120],
                      pr=r.get('ouverturePresse') == 'true', v=r.get('captationVideo') == 'true', u=r['uid']))
items.sort(key=lambda x: (x['t'], x['ol']))
s = json.dumps(dict(built=time.strftime('%Y-%m-%dT%H:%M', time.gmtime()), items=items), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
open(OUT, 'w').write('window.AGENDA=' + s + ';')
print(len(items), sum(1 for i in items if any(p['d'] for p in i['p'])), sum(1 for i in items if i['ol'] == 'Instance temporaire'), len(s))
