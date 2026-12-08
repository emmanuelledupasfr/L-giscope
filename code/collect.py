"""Collecteur continu de Légiscope (tourne dans GitHub Actions, sessions d'environ 6 heures enchaînées).

Toutes les 30 secondes :
- recopie la feuille jaune numérique de la Direction de la séance (orateurs inscrits, ligne en cours) dans jaune.json,
  car ce fichier n'est pas lisible directement depuis un navigateur ;
- interroge eLiasse (« prochain à discuter » de chaque organe, puis le dérouleur des textes en cours) ;
- consigne chaque changement observé dans journal/AAAA-MM-JJ.jsonl, avec l'heure de détection et l'heure du
  relevé précédent : l'événement a eu lieu entre les deux (« prev » → « t »). Rien n'est inventé ni extrapolé.
- publie live.json : état courant + événements du jour, lu par l'application.
"""
import json, os, re, subprocess, sys, time, urllib.request, datetime, zoneinfo
JAUNE = 'https://www.assemblee-nationale.fr/local/derouleur/derouleur.json'
EL = 'https://eliasse.assemblee-nationale.fr/api-eliasse/'
STEP = int(os.environ.get('STEP', '30'))
LIMIT = float(os.environ.get('LIMIT_MIN', '345')) * 60
PARIS = zoneinfo.ZoneInfo('Europe/Paris')
ONCE = '--once' in sys.argv
os.makedirs('journal', exist_ok=True)

def now(): return datetime.datetime.now(PARIS).strftime('%Y-%m-%dT%H:%M:%S')
def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Legiscope)', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=25) as r: return json.loads(r.read().decode('utf-8'))
def git(*a): return subprocess.run(['git', *a], capture_output=True, text=True)
def push(msg, files):
    git('add', *files)
    if git('diff', '--cached', '--quiet').returncode == 0: return
    git('commit', '-q', '-m', msg)
    for i in range(4):
        git('pull', '-q', '--rebase', '-X', 'theirs')
        if git('push', '-q').returncode == 0: return
        time.sleep(5 * (i + 1))
    print('push impossible', file=sys.stderr, flush=True)

def slim(raw):
    r = raw['racine']; ph = []
    lst = lambda x: x if isinstance(x, list) else ([x] if isinstance(x, dict) else [])  # un seul élément : l'AN publie un objet, pas une liste
    for p in lst((r.get('contenu') or {}).get('phase')):
        L = []
        for l in lst(p.get('ligne')):
            o = {'t': l.get('ligne_type'), 'l': l.get('ligne_libelle_1', '')}
            for k, s in (('ligne_libelle_2', 'g'), ('ligne_duree', 'm'), ('texte_bibard', 'b'), ('ligne_amendement_uid', 'u'), ('depute_tribun_id', 'd'), ('ligne_amdts_identiques', 'i')):
                if l.get(k): o[s] = l[k]
            if l.get('ligne_video_highlighted') == 'true': o['h'] = 1
            L.append(o)
        ph.append({'type': p.get('phase_type'), 'lib': p.get('phase_libelle', ''), 'l': L})
    return {'id': r['jaune'].get('id'), 'date': r['jaune'].get('jaune_date_time'), 'extract': r['jaune'].get('extract_date_time', '')[:19], 'phases': ph}

def jcur(j):
    c = None
    for p in j['phases']:
        bib = next((l['b'] for l in p['l'] if l.get('b')), '')
        for l in p['l']:
            if l.get('h') and l['t'] != 'LIBRE': c = (p, l, bib)
    if not c: return None
    p, l, bib = c
    if not bib:  # la phase de discussion générale n'a pas de numéro : on le prend sur la phase d'articles du même texte
        bib = next((x.get('b') for q in j['phases'] if q['lib'] == p['lib'] for x in q['l'] if x.get('b')), '')
    return {'type': l['t'], 'who': l['l'], 'grp': l.get('g', ''), 'min': l.get('m', ''), 'am': l.get('u', ''), 'phase': p['type'], 'lib': p['lib'], 'bib': bib}

# état persistant (permet de reprendre après une coupure sans perdre ni dupliquer d'événements)
ST = 'journal/state.json'
try: state = json.load(open(ST))
except Exception: state = {}
state.setdefault('sorts', {}); state.setdefault('prochains', {}); state.setdefault('cur', None); state.setdefault('steps', [])
last_poll = state.get('last_poll')

def log(ev):
    ev = {'t': now(), 'prev': last_poll, **ev}
    with open('journal/' + ev['t'][:10] + '.jsonl', 'a', encoding='utf-8') as f: f.write(json.dumps(ev, ensure_ascii=False) + '\n')
    print(ev, flush=True); return ev

t0 = time.time(); last_jkey = None; last_beat = 0; it = 0; errors = {}
while True:
    it += 1; changed = []; label = None; health = {}
    # 1) feuille jaune
    try:
        j = slim(get(JAUNE + '?t=%d' % time.time())); health['jaune'] = 'ok'
        if j['extract'] and j['extract'] < state.get('jextract', ''):  # copie périmée servie par un cache du site : ignorée
            raise ValueError('copie en cache plus ancienne que la précédente (%s)' % j['extract'])
        state['jextract'] = j['extract'] or state.get('jextract', '')
        key = json.dumps({k: v for k, v in j.items() if k != 'extract'}, sort_keys=True, ensure_ascii=False)
        if key != last_jkey:
            last_jkey = key
            json.dump({'seen': now(), **j}, open('jaune.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); changed.append('jaune.json')
        c = jcur(j)
        if c != state['cur']:
            if c: log({'k': 'ligne', **c}); label = c['who']
            state['cur'] = c; changed.append('j')
        steps = [[p['type'], re.sub(r'\s*\([^)]*\)\s*$', '', p['lib'])] for p in j['phases']]
        if steps != state['steps']:
            gone = [s for s in state['steps'] if s not in steps]
            for s in gone: log({'k': 'etape-close', 'phase': s[0], 'lib': s[1]})
            state['steps'] = steps; changed.append('j')
        health['jaune_extract'] = j['extract']
    except ValueError as e: health['jaune'] = 'ok'; health['jaune_extract'] = state.get('jextract', '')
    except Exception as e: health['jaune'] = 'erreur'; errors['jaune'] = str(e)[:200]
    # 2) eLiasse : prochain à discuter par organe
    try:
        P = get(EL + 'prochainadiscuter'); health['eliasse'] = 'ok'
        active = set()
        for x in P:
            o = x.get('uidOrgane'); v = [x.get('uidExamen'), x.get('uidAmendement')]
            if x.get('uidAmendement'): active.add(x['uidExamen'])
            if state['prochains'].get(o) != v:
                if x.get('uidAmendement') and o in state['prochains']: log({'k': 'appel', 'org': o, 'ex': v[0], 'am': v[1]})
                state['prochains'][o] = v; changed.append('j')
        # 3) dérouleurs des textes en cours (sorts)
        for ex in sorted(active):
            try: d = get(EL + 'examens/' + ex + '/derouleur')
            except Exception as e: errors['der'] = str(e)[:200]; continue
            prev = state['sorts'].get(ex); cur = {}
            for p in d.get('places') or []:
                for a in p.get('amendements') or []: cur[a['uid']] = [a.get('numero'), a.get('sort') or '']
            if prev is not None:
                for u, (n, s) in cur.items():
                    if s and (u not in prev or prev[u][1] != s): log({'k': 'sort', 'ex': ex, 'am': u, 'num': n, 'sort': s})
            if prev != cur: state['sorts'][ex] = cur; changed.append('j')
    except Exception as e: health['eliasse'] = 'erreur'; errors['eliasse'] = str(e)[:200]
    last_poll = now(); state['last_poll'] = last_poll
    beat = time.time() - last_beat > 300
    if changed or beat:
        last_beat = time.time()
        today = last_poll[:10]
        try: evs = [json.loads(l) for l in open('journal/' + today + '.jsonl', encoding='utf-8')]
        except Exception: evs = []
        json.dump(state, open(ST, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        json.dump({'seen': last_poll, 'step': STEP, 'health': health, 'errors': errors, 'cur': state['cur'], 'prochains': state['prochains'], 'events': evs[-400:]},
                  open('live.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        if not ONCE: push('Direct : ' + (label or ('événements' if changed else 'collecteur actif')), ['jaune.json', 'live.json', 'journal'])
    if ONCE or time.time() - t0 > LIMIT: break
    h = datetime.datetime.now(PARIS).hour
    if 2 <= h < 7: break
    time.sleep(STEP)
