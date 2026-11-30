"""Suit la feuille jaune en direct (dérouleur de la Direction de la séance) et publie jaune.json.

Le fichier de l'Assemblée (/local/derouleur/derouleur.json) n'autorise pas la lecture depuis un autre site :
ce script le recopie dans le dépôt dès qu'il change (orateurs inscrits, orateur à la tribune, ordre d'appel).
Il tourne en boucle pendant une session GitHub Actions (au plus ~5 h 45) et pousse un commit à chaque changement."""
import json, os, subprocess, sys, time, urllib.request, datetime, zoneinfo
URL = 'https://www.assemblee-nationale.fr/local/derouleur/derouleur.json'
OUT = os.environ.get('OUT', 'jaune.json')
STEP = int(os.environ.get('STEP', '40'))
LIMIT = float(os.environ.get('LIMIT_MIN', '345')) * 60
PARIS = zoneinfo.ZoneInfo('Europe/Paris')

def fetch():
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0 (Legiscope)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))

def slim(raw):
    r = raw['racine']; ph = []
    for p in r['contenu'].get('phase') or []:
        L = []
        for l in p.get('ligne') or []:
            o = {'t': l.get('ligne_type'), 'l': l.get('ligne_libelle_1', '')}
            if l.get('ligne_libelle_2'): o['g'] = l['ligne_libelle_2']
            if l.get('ligne_duree'): o['m'] = l['ligne_duree']
            if l.get('texte_bibard'): o['b'] = l['texte_bibard']
            if l.get('ligne_amendement_uid'): o['u'] = l['ligne_amendement_uid']
            if l.get('depute_tribun_id'): o['d'] = l['depute_tribun_id']
            if l.get('ligne_video_highlighted') == 'true': o['h'] = 1
            L.append(o)
        ph.append({'type': p.get('phase_type'), 'lib': p.get('phase_libelle', ''), 'l': L})
    return {'id': r['jaune'].get('id'), 'date': r['jaune'].get('jaune_date_time'), 'phases': ph}

def git(*a):
    return subprocess.run(['git', *a], capture_output=True, text=True)

def push(msg):
    git('add', OUT)
    if git('diff', '--cached', '--quiet').returncode == 0: return
    git('commit', '-q', '-m', msg)
    for i in range(4):
        git('pull', '-q', '--rebase')
        if git('push', '-q').returncode == 0: return
        time.sleep(5 * (i + 1))
    print('push impossible', file=sys.stderr)

t0 = time.time(); last = None; once = '--once' in sys.argv
while True:
    try:
        cur = slim(fetch())
        key = json.dumps(cur, sort_keys=True, ensure_ascii=False)
        if key != last:
            last = key
            now = datetime.datetime.now(PARIS).strftime('%Y-%m-%dT%H:%M:%S')
            with open(OUT, 'w', encoding='utf-8') as f:
                json.dump({'seen': now, **cur}, f, ensure_ascii=False, separators=(',', ':'))
            hl = [l['l'] for p in cur['phases'] for l in p['l'] if l.get('h') and l['t'] != 'LIBRE']
            print(now, 'changement', hl, flush=True)
            if not once: push('Feuille jaune : ' + (hl[-1] if hl else 'mise à jour'))
    except Exception as e:
        print('erreur', e, flush=True)
    if once or time.time() - t0 > LIMIT: break
    if datetime.datetime.now(PARIS).hour < 7: break  # nuit : on s'arrête
    time.sleep(STEP)
