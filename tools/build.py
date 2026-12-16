# Portal de postagens (Nossa Loja e Prosperar): calendário previsto x realizado + relatórios + miniaturas.
# Uso: python3 tools/build.py <pasta_de_entrada> [pasta_do_repositorio]
# Lê as entradas, o histórico (dados.json do repositório) e grava dados.json, index.html e thumbs/.
# Entradas (JSON ou texto; todas opcionais, mas as agendas dão o "previsto"):
#   agenda_tt.md, agenda_cortes.md, plano_bs.json   (docs do Projeto)
#   vidiq.json (vidiq_social_post_list) | fb_sched_nl.json, fb_sched_pr.json (list_scheduled_posts)
#   ig_media.json, ig_stories.json, fb_posts.json, fb_stories.json   (Windsor get_data, lista "data")
#   ig_daily.json, fb_daily.json, ig_account.json                    (Windsor get_data, relatórios)
import html, json, os, re, shutil, subprocess, sys, tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=-3))
INI, FIM = datetime(2026, 12, 14, tzinfo=TZ), datetime(2027, 1, 20, tzinfo=TZ)
src = sys.argv[1]
repo = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TH = os.path.join(repo, 'thumbs')
os.makedirs(TH, exist_ok=True)
now = datetime.now(TZ)

def load(name, default=None, base=None):
    p = os.path.join(base or src, name)
    if not os.path.exists(p):
        return default
    txt = open(p, encoding='utf-8').read()
    if name.endswith('.md'):
        return txt
    try:
        d = json.loads(txt)
    except Exception:
        return default
    if isinstance(d, dict) and 'data' in d and isinstance(d['data'], (list, dict)):
        d = d['data']
    return d

def dt_utc(s):
    if not s:
        return None
    s = s.replace('Z', '+00:00')
    if re.search(r'[+-]\d{4}$', s):
        s = s[:-2] + ':' + s[-2:]
    return datetime.fromisoformat(s).astimezone(TZ)

def ano(d, m):
    return 2027 if m == 1 else 2026

def first_line(t):
    for l in (t or '').split('\n'):
        l = l.strip().strip('✨🌟📖 ')
        if l:
            return l[:90]
    return ''

# Produtos: catálogo da NossaLoja.vc (planilha Auditoria-Nossa-Loja, aba Catalogo) em tools/produtos.json.
# Cada item: nome, curto (nome curto para o calendário), url, venda, alias (regex no texto sem acento).
# Um post pode falar de mais de um produto; a ordem do catálogo define o principal.
import unicodedata
CATALOGO = load('produtos.json', [], base=os.path.dirname(os.path.abspath(__file__))) or []
def norm(t):
    t = unicodedata.normalize('NFKD', (t or '').lower()).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9()]+', ' ', t).strip()
REGRAS = []
for c in CATALOGO:
    alvos = [c['alias']] if c.get('alias') else []
    t = norm(c['nome'])
    if len(t) >= 10:
        alvos.append(r'\b' + re.escape(t) + r'\b')
    if alvos:
        REGRAS.append((c['nome'], re.compile('|'.join(alvos))))
RENOMEIA = {'Reis Magos': 'Os três Reis Magos', 'Tire a Trave': 'Tire a Trave do seu Olho', 'O Exemplo': 'O Exemplo na Vida de Quem Prega',
            'O Canto do Sabiá': 'Canto do Sabiá - Biografia do Mestre Florêncio', 'Agenda Enverdecer': 'Agenda Enverdecer - 2023'}
def produtos_de(*txt):
    t = ' ' + norm(' '.join(x or '' for x in txt)) + ' '
    return [nome for nome, rx in REGRAS if rx.search(t)][:3]
def produto_de(*txt):
    l = produtos_de(*txt)
    return l[0] if l else ''

def num(v):
    try:
        return None if v is None or v == '' else float(v)
    except Exception:
        return None

# ---------- Miniaturas ----------
def thumb(rid, url):
    """Baixa a imagem (ou um quadro do vídeo), reduz e guarda em thumbs/<rid>.jpg. Devolve o caminho relativo ou ''."""
    rid = re.sub(r'[^A-Za-z0-9_-]', '', str(rid))
    rel = f'thumbs/{rid}.jpg'
    dst = os.path.join(repo, rel)
    if os.path.exists(dst):
        return rel
    if os.path.exists(dst + '.vazio'):
        return ''
    url = html.unescape(url or '')
    if not url.startswith('http'):
        return ''
    tmp = tempfile.mktemp()
    try:
        subprocess.run(['curl', '-sSL', '-m', '60', '--max-filesize', '80000000', '-o', tmp, url], check=True, timeout=90,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        from PIL import Image
        try:
            im = Image.open(tmp); im.load()
        except Exception:
            fr = tmp + '.jpg'
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '1', '-i', tmp, '-frames:v', '1', fr], check=True, timeout=120)
            im = Image.open(fr); im.load(); os.remove(fr)
        im = im.convert('RGB')
        w = 360
        if im.width > w:
            im = im.resize((w, max(1, round(im.height * w / im.width))))
        from PIL import ImageStat
        if ImageStat.Stat(im.convert('L')).mean[0] < 12:   # quadro preto (capa vazia de vídeo): melhor ficar sem
            open(dst + '.vazio', 'w').close()
            return ''
        im.save(dst, 'JPEG', quality=78)
        return rel
    except Exception as e:
        print('miniatura falhou', rid, type(e).__name__)
        return ''
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

# ---------- Previsto ----------
plan = []
def add(perfil, rede, formato, quando, titulo, origem, texto='', produto=''):
    if quando < INI or quando > FIM:
        return
    kind = 'story' if formato == 'Story' else 'feed'
    pid = f"{perfil[:2]}-{rede[:2]}-{kind}-{quando:%Y%m%d%H%M}-{origem[:3]}"
    n = 2
    base = pid
    while any(p['id'] == pid for p in plan):
        pid = f"{base}-{n}"; n += 1
    prods = [produto] if produto else produtos_de(titulo, texto)
    plan.append(dict(id=pid, perfil=perfil, rede=rede, formato=formato, kind=kind,
                     quando=quando, titulo=titulo, origem=origem, produto=prods[0] if prods else '', produtos=prods))

PERF = {'Nossa Loja': 'Nossa Loja', 'Prosperar': 'Prosperar'}

# 1. Agenda automática: Tire a Trave, Natal, trailers
tt = load('agenda_tt.md', '')
ITEM_TIT = {'trailer': 'Trailer "Tire a Trave do Seu Olho"', 'extrailer': 'Trailer "O Exemplo na Vida de Quem Prega"',
            'reisreel': 'Reel "Os Três Reis Magos"'}
for m in re.finditer(r'^- (v\d+|i\d): ([^|]+)\|', tt, re.M):
    ITEM_TIT.setdefault(m.group(1), m.group(2).strip())
for m in re.finditer(r'^\| (\d\d)/(\d\d) \| (\d\d):(\d\d) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$', tt, re.M):
    d, mo, h, mi, perfil, onde, fmt, item = m.groups()
    q = datetime(ano(int(d), int(mo)), int(mo), int(d), int(h), int(mi), tzinfo=TZ)
    redes = ['Instagram'] if 'só IG' in onde else ['Facebook'] if 'só FB' in onde else ['Instagram', 'Facebook']
    formato = 'Story' if 'story' in fmt else 'Reel/vídeo'
    nome = ITEM_TIT.get(item, item)
    if item.startswith(('natal', 'pas', 'gra', 'reis0')):
        nome = {'natal': 'Story livros de Natal', 'pas': 'Story "O Pastorinho"', 'gra': 'Story "A Graça de Maria"',
                'reis0': 'Story "Os Três Reis Magos"'}[re.match(r'natal|pas|gra|reis0', item).group(0)] + f' ({item})'
    elif item.startswith(('v', 'i')) and formato == 'Story':
        nome = f'Story "Tire a Trave": {nome}'
    for r in redes:
        item_txt = 'tire a trave' if re.match(r'(v|i)\d|trailer$', item) else 'o exemplo na vida' if item == 'extrailer' else f'({item})'
        add(PERF.get(perfil.strip(), perfil.strip()), r, formato, q, nome, 'Agenda automática', item_txt)

# 2. Agenda automática: cortes de "O Exemplo"
co = load('agenda_cortes.md', '')
leg = {m.group(1): first_line(m.group(2)) for m in re.finditer(r'^(L\d\d):\n(.+?)\n', co, re.M)}
for s in re.split(r'^## ', co, flags=re.M):
    if s.startswith('Tarefa A'):
        for m in re.finditer(r'^\| (\d{4})-(\d\d)-(\d\d) \| [^|]+ \| (L\d\d) \|$', s, re.M):
            q = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 12, 0, tzinfo=TZ)
            add('Nossa Loja', 'Instagram', 'Reel/vídeo', q, 'Corte: ' + leg.get(m.group(4), m.group(4)), 'Agenda automática')
    elif s.startswith('Tarefa B') or s.startswith('Tarefa C'):
        perfil, hh = ('Prosperar', 10) if s.startswith('Tarefa B') else ('Nossa Loja', 19)
        for m in re.finditer(r'^\| (\d{4})-(\d\d)-(\d\d) \| [^|]+ \| ([^|]+?) \|$', s, re.M):
            q = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), hh, 0, tzinfo=TZ)
            for r in ('Instagram', 'Facebook'):
                add(perfil, r, 'Story', q, 'Story corte: ' + m.group(4).strip(), 'Agenda automática')

# 3. vidIQ (Instagram da Prosperar)
vq = load('vidiq.json', {}) or {}
for d in (vq.get('destinations') or []):
    if d.get('status') in ('cancelled',):
        continue
    q = dt_utc(d.get('scheduledFor') or d.get('completedAt'))
    if not q:
        continue
    fmt = 'Carrossel' if (d.get('mediaCount') or 1) > 1 else 'Reel/vídeo'
    add('Prosperar', 'Instagram', fmt, q, first_line(d.get('text')), 'vidIQ', d.get('text') or '')

# 4. Facebook agendado direto
for fn, perfil in (('fb_sched_nl.json', 'Nossa Loja'), ('fb_sched_pr.json', 'Prosperar')):
    d = load(fn, {}) or {}
    posts = d.get('posts', d) if isinstance(d, dict) else d
    for p in posts or []:
        q = dt_utc(p.get('scheduled_publish_time') or p.get('created_time'))
        add(perfil, 'Facebook', 'Reel/vídeo', q, first_line(p.get('message')), 'Facebook agendado', p.get('message') or '')

# 5. Business Suite (stories com link, lista mantida no Projeto)
for p in (load('plano_bs.json', []) or []):
    q = datetime.fromisoformat(p['quando']).replace(tzinfo=TZ)
    add(p['perfil'], p['rede'], 'Story', q, p.get('titulo') or 'Story com link', 'Business Suite', '', p.get('produto') or '')

# Histórico: o que já passou fica como estava no arquivo anterior (dados.json do repositório)
ant = load('dados.json', {}, base=repo) or load('anterior.json', {}) or {}
ant_rows = ant.get('rows', []) if isinstance(ant, dict) else []
ant_rel = (ant.get('rel') or {}) if isinstance(ant, dict) else {}
cut = now - timedelta(hours=1)
if os.environ.get('MANTER_PLANO'):   # reconstrução sem as agendas: mantém todo o plano do histórico
    cut = FIM + timedelta(days=1)
def prods_hist(r):
    if r.get('produtos') is not None and 'produtos' in r:
        return r['produtos']
    l = produtos_de(r.get('titulo'))
    old = r.get('produto') or ''
    if not l and old and (old != 'O Exemplo' or r.get('origem') == 'Agenda automática'):
        l = [RENOMEIA.get(old, old)]
    return l
fresh = {p['id']: p for p in plan}   # o que as fontes dizem hoje corrige título e produto de itens antigos
keep = []
for r in ant_rows:
    if r.get('status') == 'Fora do plano' or not r.get('previsto_em'):
        continue
    q = datetime.fromisoformat(r['previsto_em'])
    if r['id'] in fresh:
        r = dict(r, titulo=fresh[r['id']]['titulo'], produtos=fresh[r['id']]['produtos'])
    if q < cut:
        keep.append(dict(id=r['id'], perfil=r['perfil'], rede=r['rede'], formato=r['formato'],
                         kind='story' if r['formato'] == 'Story' else 'feed', quando=q,
                         titulo=r['titulo'], origem=r['origem'], produtos=prods_hist(r)))
for k in keep:
    k['produto'] = k['produtos'][0] if k['produtos'] else ''
if keep:
    ids = {k['id'] for k in keep}
    plan = keep + [p for p in plan if p['quando'] >= cut and p['id'] not in ids]

# ---------- Realizado ----------
ACC = {'nossalojaudv': 'Nossa Loja', 'prosperar.negocios': 'Prosperar'}
def fbacc(n):
    return 'Prosperar' if 'prosperar' in (n or '').lower() else 'Nossa Loja'
IGF = {'REELS': 'Reel/vídeo', 'VIDEO': 'Reel/vídeo', 'CAROUSEL_ALBUM': 'Carrossel', 'IMAGE': 'Imagem'}

posts = {}   # todos os posts conhecidos (relatórios), por id
def post(rid, perfil, rede, formato, q, link, titulo, img, met, texto=''):
    if not q:
        return
    rid = str(rid)
    m = {k: v for k, v in met.items() if v is not None}
    old = posts.get(rid, {})
    prods = produtos_de(titulo, texto) if (texto or formato != 'Story') else (old.get('produtos') or [])
    posts[rid] = dict(id=rid, perfil=perfil, rede=rede, formato=formato, quando=q.isoformat(), data=q.strftime('%Y-%m-%d'),
                      hora=q.strftime('%H:%M'), titulo=titulo or '', link=link or '',
                      produto=prods[0] if prods else '', produtos=prods,
                      thumb=thumb(rid, img) or old.get('thumb', ''), met=m)

for p in ant_rel.get('posts', []):   # histórico primeiro; o que vier das fontes agora substitui
    if 'produtos' not in p:   # histórico gravado antes do catálogo: refaz pelo título
        p['produtos'] = prods_hist(p); p['produto'] = p['produtos'][0] if p['produtos'] else ''
    posts[p['id']] = p

for r in (load('ig_media.json', []) or []):
    if not r.get('media_id'):
        continue
    img = r.get('media_thumbnail_url') or (r.get('media_url') if r.get('media_type') != 'REELS' else '')
    post(r['media_id'], ACC.get(r.get('account_name'), r.get('account_name')), 'Instagram', IGF.get(r.get('media_type'), 'Reel/vídeo'),
         dt_utc(r.get('timestamp')), r.get('media_permalink'), first_line(r.get('media_caption')), img,
         {'Alcance': num(r.get('media_reach')), 'Visualizações': num(r.get('media_views')), 'Curtidas': num(r.get('media_like_count')),
          'Comentários': num(r.get('media_comments_count')), 'Salvamentos': num(r.get('media_saved')), 'Compartilhamentos': num(r.get('media_shares'))},
         r.get('media_caption'))
for r in (load('fb_posts.json', []) or []):
    if not r.get('post_id'):
        continue
    link = r.get('permalink_url') or ''
    post(r['post_id'], fbacc(r.get('account_name')), 'Facebook', 'Reel/vídeo' if '/reel/' in link or num(r.get('post_video_views')) else 'Post',
         dt_utc(r.get('post_created_time')), link, first_line(r.get('post_message')), r.get('full_picture'),
         {'Impressões': num(r.get('post_impressions')), 'Visualizações de vídeo': num(r.get('post_video_views')), 'Reações': num(r.get('post_reactions_total')),
          'Comentários': num(r.get('post_comments_total')), 'Compartilhamentos': num(r.get('post_activity_by_action_type_share')), 'Cliques': num(r.get('post_clicks'))},
         r.get('post_message'))
fb_st = []
for r in (load('fb_stories.json', []) or []):
    if not r.get('story_id'):
        continue
    q = dt_utc(r.get('story_timestamp'))
    post(r['story_id'], fbacc(r.get('account_name')), 'Facebook', 'Story', q, '', 'Story', r.get('story_media_url'),
         {'Alcance': num(r.get('story_reach')), 'Visualizações': num(r.get('story_views'))})
    fb_st.append((fbacc(r.get('account_name')), q, str(r['story_id'])))
for r in (load('ig_stories.json', []) or []):
    if not r.get('story_id'):
        continue
    q = dt_utc(r.get('story_timestamp')); perfil = ACC.get(r.get('account_name'), r.get('account_name'))
    post(r['story_id'], perfil, 'Instagram', 'Story', q, r.get('story_permalink'), 'Story', r.get('story_thumbnail_url'),
         {'Alcance': num(r.get('story_reach')), 'Visualizações': num(r.get('story_views')), 'Respostas': num(r.get('story_replies')),
          'Compartilhamentos': num(r.get('story_shares')), 'Interações': num(r.get('story_interactions'))})
# Story do Instagram sem imagem: usa a do story do Facebook do mesmo perfil e horário (são agendados juntos)
fb_all = [(p['perfil'], datetime.fromisoformat(p['quando']), p['id']) for p in posts.values() if p['rede'] == 'Facebook' and p['formato'] == 'Story' and p.get('thumb')]
for p in posts.values():
    if p['rede'] == 'Instagram' and p['formato'] == 'Story' and not p.get('thumb'):
        q = datetime.fromisoformat(p['quando'])
        c = [f for f in fb_all if f[0] == p['perfil'] and abs((f[1] - q).total_seconds()) <= 900]
        if c:
            c.sort(key=lambda f: abs((f[1] - q).total_seconds()))
            s, d = os.path.join(repo, f'thumbs/{c[0][2]}.jpg'), os.path.join(repo, f"thumbs/{p['id']}.jpg")
            if os.path.exists(s):
                shutil.copyfile(s, d); p['thumb'] = f"thumbs/{p['id']}.jpg"

# Sem imagem (ex.: capa preta de vídeo no Facebook): usa a do mesmo conteúdo do perfil em outra rede, ou a do post do mesmo horário
def emprestar(p, o):
    s, d = os.path.join(repo, o['thumb']), os.path.join(repo, f"thumbs/{p['id']}.jpg")
    if os.path.exists(s):
        shutil.copyfile(s, d); p['thumb'] = f"thumbs/{p['id']}.jpg"
com = [o for o in posts.values() if o.get('thumb')]
for p in posts.values():
    if p.get('thumb'):
        continue
    q = datetime.fromisoformat(p['quando'])
    perto = lambda o, seg: o['perfil'] == p['perfil'] and abs((datetime.fromisoformat(o['quando']) - q).total_seconds()) <= seg
    c = [o for o in com if p['formato'] != 'Story' and o['formato'] != 'Story' and p['titulo'] and o['titulo'] == p['titulo'] and perto(o, 3 * 86400)]
    c = c or [o for o in com if o['formato'] != 'Story' and perto(o, 900)]
    if c:
        c.sort(key=lambda o: abs((datetime.fromisoformat(o['quando']) - q).total_seconds()))
        emprestar(p, c[0])

# realizados dentro da janela do calendário
done = []
for p in posts.values():
    q = datetime.fromisoformat(p['quando'])
    if INI <= q <= FIM:
        m = p['met']
        done.append(dict(perfil=p['perfil'], rede=p['rede'], kind='story' if p['formato'] == 'Story' else 'feed', quando=q,
                         link=p['link'], titulo=p['titulo'], alcance=m.get('Alcance'), views=m.get('Visualizações', m.get('Impressões')),
                         rid=p['id'], met=m, thumb=p.get('thumb', ''), formato=p['formato'], produto=p.get('produto', ''), produtos=p.get('produtos') or []))
seen = {d['rid'] for d in done}
for r in ant_rows:   # realizados registrados antes do histórico de posts existir
    if r.get('realizado_id') and r['realizado_id'] not in seen and r.get('realizado_em'):
        done.append(dict(perfil=r['perfil'], rede=r['rede'], kind='story' if r['formato'] == 'Story' else 'feed',
                         quando=datetime.fromisoformat(r['realizado_em']), link=r.get('link', ''),
                         titulo=r.get('titulo_realizado', ''), alcance=r.get('alcance'), views=r.get('visualizacoes'),
                         rid=r['realizado_id'], met=r.get('metricas') or {}, thumb=r.get('thumb', ''), formato=r['formato'],
                         produto='', produtos=[]))
        seen.add(r['realizado_id'])

def arte(titulo):
    m = re.search(r'\((ex0\d)\)', titulo or '')
    f = f'thumbs/arte-{m.group(1)}.jpg' if m else ''
    return f if f and os.path.exists(os.path.join(repo, f)) else ''

# Casamento previsto x realizado (mesmo perfil, rede e tipo; de 30 min antes a 4 h depois)
plan.sort(key=lambda p: p['quando'])
used = set()
rows = []
for p in plan:
    cand = [d for d in done if d['rid'] not in used and d['perfil'] == p['perfil'] and d['rede'] == p['rede']
            and d['kind'] == p['kind'] and -1800 <= (d['quando'] - p['quando']).total_seconds() <= 4 * 3600]
    cand.sort(key=lambda d: abs((d['quando'] - p['quando']).total_seconds()))
    m = cand[0] if cand else None
    if m:
        used.add(m['rid']); st = 'Realizado'
    elif p['quando'] > now:
        st = 'Agendado'
    elif p['quando'] > now - timedelta(hours=4):
        st = 'Aguardando'
    else:
        st = 'Não saiu'
    rows.append(dict(id=p['id'], perfil=p['perfil'], rede=p['rede'], formato=p['formato'], titulo=p['titulo'],
                     produto=(p.get('produtos') or (m.get('produtos') if m else None) or [''])[0],
                     produtos=p.get('produtos') or (m.get('produtos', []) if m else []),
                     origem=p['origem'], previsto_em=p['quando'].isoformat(), data=p['quando'].strftime('%Y-%m-%d'),
                     hora=p['quando'].strftime('%H:%M'), status=st,
                     realizado_em=m['quando'].isoformat() if m else '', realizado_id=m['rid'] if m else '',
                     link=m['link'] if m else '', titulo_realizado=m['titulo'] if m else '',
                     alcance=m['alcance'] if m else None, visualizacoes=m['views'] if m else None, metricas=m['met'] if m else {},
                     thumb=(m['thumb'] if m else '') or arte(p['titulo']), thumb_tipo='post' if (m and m['thumb']) else 'arte'))
for d in done:
    if d['rid'] in used:
        continue
    rows.append(dict(id='extra-' + d['rid'], perfil=d['perfil'], rede=d['rede'], formato=d.get('formato') or ('Story' if d['kind'] == 'story' else 'Reel/vídeo'),
                     titulo=d['titulo'] or 'Sem título', produto=d.get('produto', ''), produtos=d.get('produtos') or [], origem='Fora do plano', previsto_em='', data=d['quando'].strftime('%Y-%m-%d'),
                     hora=d['quando'].strftime('%H:%M'), status='Fora do plano', realizado_em=d['quando'].isoformat(),
                     realizado_id=d['rid'], link=d['link'], titulo_realizado=d['titulo'],
                     alcance=d['alcance'], visualizacoes=d['views'], metricas=d['met'], thumb=d['thumb'], thumb_tipo='post'))
rows.sort(key=lambda r: (r['data'], r['hora'], r['perfil'], r['rede']))
# o título do post realizado vai para o relatório (story previsto tem nome melhor que "Story")
nome = {r['realizado_id']: r for r in rows if r['realizado_id'] and r['origem'] != 'Fora do plano'}
for p in posts.values():
    if p['id'] in nome:
        if p['formato'] == 'Story':
            p['titulo'] = nome[p['id']]['titulo']
        if not p.get('produtos'):
            p['produtos'] = nome[p['id']].get('produtos') or []
            p['produto'] = p['produtos'][0] if p['produtos'] else ''

# ---------- Relatórios: números por dia e por conta ----------
dias = {(d['d'], d['p'], d['r']): d for d in ant_rel.get('dias', [])}
for r in (load('ig_daily.json', []) or []):
    if not r.get('date'):
        continue
    p = ACC.get(r.get('account_name'), r.get('account_name'))
    dias[(r['date'], p, 'Instagram')] = dict(d=r['date'], p=p, r='Instagram', novos=num(r.get('follower_count_1d')), alcance=num(r.get('reach_1d')),
                                             views=num(r.get('views')), inter=num(r.get('total_interactions')), contas=num(r.get('accounts_engaged')))
for r in (load('fb_daily.json', []) or []):
    if not r.get('date'):
        continue
    p = fbacc(r.get('account_name'))
    dias[(r['date'], p, 'Facebook')] = dict(d=r['date'], p=p, r='Facebook', novos=num(r.get('page_daily_follows')), alcance=None,
                                            views=num(r.get('page_impressions')), inter=num(r.get('page_post_engagements')), seg=num(r.get('page_follows')))
contas = {(c['perfil'], c['rede']): c for c in ant_rel.get('contas', [])}
for r in (load('ig_account.json', []) or []):
    p = ACC.get(r.get('account_name'), r.get('account_name'))
    if num(r.get('followers_count')) is not None:
        contas[(p, 'Instagram')] = dict(perfil=p, rede='Instagram', seguidores=num(r['followers_count']), em=now.strftime('%Y-%m-%d'))
for (d, p, r), v in sorted(dias.items()):
    if r == 'Facebook' and v.get('seg') is not None:
        contas[(p, 'Facebook')] = dict(perfil=p, rede='Facebook', seguidores=v['seg'], em=d)
rel = dict(dias=[dias[k] for k in sorted(dias)], contas=[contas[k] for k in sorted(contas)],
           posts=sorted(posts.values(), key=lambda p: p['quando']))

meta = [{'label': 'Entradas', 'value': 'Agendas automáticas do Projeto, vidIQ, Facebook agendado, lista de stories do Business Suite, Windsor.ai (Instagram e Facebook), artes do Google Drive'},
        {'label': 'Atualizado em', 'value': now.isoformat()},
        {'label': 'Regra', 'value': 'Realizado = post do mesmo perfil, rede e tipo entre 30 min antes e 4 h depois do horário previsto.'}]
catalogo = [dict(nome=c['nome'], curto=c.get('curto') or '', url=c.get('url') or '', venda=c.get('venda')) for c in CATALOGO]
out = {'rows': rows, 'rel': rel, 'meta': meta, 'produtos': catalogo}
json.dump(out, open(os.path.join(repo, 'dados.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
js = json.dumps(out, ensure_ascii=False).replace('</', '<\\/')
t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template.html'), encoding='utf-8').read()
open(os.path.join(repo, 'index.html'), 'w', encoding='utf-8').write(t.replace('/*DATA*/', js, 1))
print(len(rows), dict(Counter(r['status'] for r in rows)), '| posts no relatório:', len(posts), '| dias:', len(dias),
      '| miniaturas:', len([f for f in os.listdir(TH) if f.endswith('.jpg')]))
