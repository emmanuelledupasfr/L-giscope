"""Orateur probable par groupe pour chaque texte : le député du groupe ayant déposé le plus d'amendements sur le dossier (commission + séance), hors rapporteurs."""
import pickle, json, collections, sys
sys.path.insert(0, '/tmp/claude-0/an')
AM = pickle.load(open('/tmp/claude-0/an/am.pkl', 'rb'))
from model import deps, groups, GIDS
ex2dos = {}; cnt = collections.defaultdict(lambda: collections.defaultdict(collections.Counter)); raps = collections.defaultdict(set)
for a in AM:
    if a.get('ex') and a.get('dossier'): ex2dos[a['ex']] = a['dossier']
    if a['typeAuteur'] == 'Rapporteur' and a['auteur']: raps[a['dossier']].add(a['auteur'])
for a in AM:
    if a['typeAuteur'] != 'Député' or not a['auteur'] or a['auteur'] not in deps: continue
    if a['auteur'] in raps[a['dossier']]: continue
    g = deps[a['auteur']]['group']
    if g in groups: cnt[a['dossier']][groups[g]['abbr']][a['auteur']] += 1
out = {}
for d, by in cnt.items():
    out[d] = {ab: [f"{deps[u]['civ']} {deps[u]['prenom']} {deps[u]['nom']}", n] for ab, c in by.items() for u, n in [c.most_common(1)[0]]}
s = json.dumps(dict(ex2dos=ex2dos, ora=out), ensure_ascii=False, separators=(',', ':'))
open('/tmp/claude-0/an/app/orateurs.js', 'w').write('window.ORATEURS=' + s + ';')
print(len(ex2dos), len(out), len(s))
