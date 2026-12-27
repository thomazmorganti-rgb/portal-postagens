# Portal de postagens (Nossa Loja e Prosperar): calendário previsto x realizado + relatórios + miniaturas.
# Uso: python3 tools/build.py <pasta_de_entrada> [pasta_do_repositorio]
# Lê as entradas, o histórico (dados.json do repositório) e grava dados.json, index.html e thumbs/.
# Entradas (JSON ou texto; todas opcionais, mas as agendas dão o "previsto"):
#   agenda_tt.md, agenda_cortes.md, plano_bs.json   (docs do Projeto)
#   agenda_edificar_paz.md, agenda_lotes_biografias_jan.md, agenda_produtos_nossaloja.md,
#   agenda_leva_24dez.md, agenda_leva_25dez.md   (agendas de feed das tarefas diárias; opcionais)
#   vidiq.json (vidiq_social_post_list) | fb_sched_nl.json, fb_sched_pr.json (list_scheduled_posts)
#   ig_media.json, ig_stories.json, fb_posts.json, fb_stories.json   (Windsor get_data, lista "data")
#   ig_daily.json, fb_daily.json, ig_account.json                    (Windsor get_data, relatórios)
import html, json, os, re, shutil, subprocess, sys, tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=-3))
INI = datetime(2026, 12, 14, tzinfo=TZ)
FIM = max(datetime(2027, 1, 20, tzinfo=TZ), datetime.now(TZ) + timedelta(days=75))   # janela do previsto: até 75 dias à frente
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
# Categorias: as mesmas do menu da NossaLoja.vc (lidas das coleções da loja em 17/12/2026), mais os infoprodutos da Prosperar.
CAT_TREE = [('Livros', ['Biografias', 'Institucional', 'Literatura', 'Infantil']),
            ('Vestuário', ['Camisetas', 'Camisetas Infantil', 'Kit Plantio', 'Acessórios']),
            ('Papelaria e Presentes', ['Agendas', 'Cartões e Posters', 'Presentes']),
            ('Infoprodutos', ['Cursos', 'Documentários'])]
CAT_LOJA = {"a-espiritualidade-de-machado-de-assis-1":"Livros|Livros › Literatura","a-graca-de-maria-1":"Livros|Livros › Literatura","agenda-2016":"Livros|Papelaria e Presentes|Papelaria e Presentes › Agendas","agenda-60-anos-ingles-1":"Papelaria e Presentes|Papelaria e Presentes › Agendas","agenda-60-anos-portugues-1":"Papelaria e Presentes|Papelaria e Presentes › Agendas","agenda-enverdecer-2024":"Papelaria e Presentes|Papelaria e Presentes › Agendas","avental-1":"Vestuário|Vestuário › Kit Plantio","bone-1":"Vestuário|Vestuário › Kit Plantio","bone-infanto-juvenil-1":"Vestuário|Vestuário › Acessórios|Vestuário › Kit Plantio","calca-cargo-caqui-1":"Vestuário|Vestuário › Kit Plantio","calca-cargo-verde-1":"Vestuário|Vestuário › Kit Plantio","calca-infantil-bege-1":"Vestuário|Vestuário › Kit Plantio","calca-infantil-verde-1":"Vestuário|Vestuário › Kit Plantio","camiseta-a-corda-do-meu-coracao-azul-marinho-1":"Vestuário|Vestuário › Camisetas","camiseta-a-corda-do-meu-coracao-baby-look-azul-marinho":"Vestuário|Vestuário › Camisetas","camiseta-ajgc-1":"Vestuário|Vestuário › Camisetas","camiseta-canario-manga-curta-babylook-1":"Vestuário|Vestuário › Camisetas","camiseta-canario-manga-curta-tradicional-1":"Vestuário|Vestuário › Camisetas","camiseta-canario-manga-longa-babylook-1":"Vestuário|Vestuário › Camisetas","camiseta-canario-manga-longa-tradicional-1":"Vestuário|Vestuário › Camisetas","camiseta-casinha-de-caboclo-bege":"Vestuário|Vestuário › Camisetas","camiseta-casinha-de-caboclo-branca-1":"Vestuário|Vestuário › Camisetas","camiseta-deus-e-a-luz-do-meu-caminhao-1":"Vestuário|Vestuário › Camisetas","camiseta-felicidade":"Vestuário|Vestuário › Camisetas","camiseta-globo-bege-1":"Vestuário|Vestuário › Camisetas","camiseta-globo-branca":"Vestuário|Vestuário › Camisetas","camiseta-igrejinha-gg":"Vestuário|Vestuário › Camisetas","camiseta-infantil-agulha-de-marear-1":"Vestuário|Vestuário › Camisetas|Vestuário › Camisetas Infantil","camiseta-infantil-florestal-1":"Vestuário|Vestuário › Camisetas|Vestuário › Kit Plantio","camiseta-infantil-manga-curta-verde-1":"Vestuário|Vestuário › Camisetas|Vestuário › Kit Plantio","camiseta-manga-curta-bege-1":"Vestuário|Vestuário › Camisetas|Vestuário › Kit Plantio","camiseta-manga-curta-verde-1":"Vestuário|Vestuário › Camisetas|Vestuário › Kit Plantio","camiseta-manga-longa-bege-1":"Vestuário|Vestuário › Camisetas|Vestuário › Kit Plantio","camiseta-manga-longa-branca-1":"Vestuário|Vestuário › Camisetas","camiseta-manga-longa-verde-1":"Vestuário|Vestuário › Camisetas|Vestuário › Kit Plantio","camiseta-ne-apui-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-breuzinho-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-castanheira-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-imburana-de-cheiro-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-macaranduba-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-mulateiro-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-organico-adulto-1":"Vestuário|Vestuário › Camisetas","camiseta-ne-organico-infantil":"Vestuário|Vestuário › Camisetas|Vestuário › Camisetas Infantil","camiseta-nosso-mercado-1":"Vestuário|Vestuário › Camisetas","camiseta-oracoes-azul-1":"Vestuário|Vestuário › Camisetas","camiseta-oracoes-verde-1":"Vestuário|Vestuário › Camisetas","camiseta-passarinhos-baby-look-1":"Vestuário|Vestuário › Camisetas","camiseta-passarinhos-padrao-1":"Vestuário|Vestuário › Camisetas","camiseta-paz-no-mundo-p":"Vestuário|Vestuário › Camisetas","camiseta-polo-amarela-prosperar-1":"Vestuário|Vestuário › Camisetas","camiseta-polo-azul-prosperar-1":"Vestuário|Vestuário › Camisetas","camiseta-polo-prosperar-bank-1":"Vestuário|Vestuário › Camisetas","camiseta-som-da-natureza":"Vestuário|Vestuário › Camisetas","camiseta-vitoria":"Vestuário|Vestuário › Camisetas","canto-do-sabia-biografia-do-mestre-florencio":"Livros|Livros › Biografias","contemplando-os-encantos":"Livros","cores-da-floresta-altura-rag-fine-art-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-escada-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-espelho-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-florando-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-igarape-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-luz-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-rainha-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-reflexo-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-rei-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-seringal-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","cores-da-floresta-verde-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","curando-a-tireoide-com-ayurveda-1":"Livros|Livros › Literatura","encantos-da-natureza-1":"Livros|Livros › Infantil","eu-vi-a-lua-1":"Livros|Livros › Biografias|Livros › Institucional","familia-rodas-de-conversas-1":"Livros|Livros › Institucional","gravura-seringal-casa-de-caboclo-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","gravura-seringal-madeira-mamore-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","gravura-seringal-onde-moram-as-andorinhas-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","gravura-seringal-recriacao":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","gravura-seringal-rio-abuna-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","gravura-seringal-sultao-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","gravura-seringal-vila-placido-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","haicai-brasil-1":"Livros|Livros › Literatura","haicai-para-criancas-1":"Livros|Livros › Infantil","hoasca-ciencia-sociedade-e-meio-ambiente-1":"Livros|Livros › Institucional","ima-sg":"Papelaria e Presentes|Papelaria e Presentes › Presentes","jose-o-menino-de-coracao-de-maria-1":"Livros|Livros › Infantil","mestre-adamir-um-pacificador-1":"Livros|Livros › Biografias","mestre-cicero-siga-sua-missao-1":"Livros|Livros › Biografias","mestre-gabriel-coracao-de-maria-e-sua-familia-de-origem-1":"Livros|Livros › Biografias|Livros › Institucional","mestre-gabriel-o-mensageiro-de-deus-1":"Livros|Livros › Biografias|Livros › Institucional","mestre-herculano-o-amansador-1":"Livros|Livros › Biografias","mestre-janico-um-bom-jardineiro-1":"Livros|Livros › Biografias","mestre-manoel-nogueira-memorias-de-um-lutador-1":"Livros|Livros › Biografias","meu-livro-de-oracoes-sao-cosmo-e-sao-damiao-1":"Livros|Livros › Infantil","o-edificar-da-paz-1":"Livros|Livros › Institucional","o-exemplo-na-vida-de-quem-prega-1":"Livros|Livros › Institucional","o-homem-e-o-que-pensa-1":"Livros|Livros › Literatura","o-homem-mais-rico-da-babilonia-1":"Livros|Livros › Literatura","o-indiozinho-tuturutu-1":"Livros|Livros › Infantil","o-milagre-das-plantas-1":"Livros|Livros › Literatura","o-pastorinho-1":"Livros|Livros › Infantil","os-tres-reis-magos-1":"Livros|Livros › Infantil","pacote-com-10-unid-meu-livro-de-oracoes-1":"Livros|Livros › Infantil","pacote-com-25-unid-meu-livro-de-oracoes-1":"Livros|Livros › Infantil","poster-colheita-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","poster-encantos-da-natureza-divina-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","poster-luz-na-terra-1":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","poster-rei-dos-encantos-detalhe-3":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","poster-rei-dos-encantos-detalhe-4":"Papelaria e Presentes|Papelaria e Presentes › Cartões e Posters","revista-institucional-1":"Livros|Livros › Institucional","sementes-germinadas-1":"Livros|Livros › Literatura","subindo-a-escada-do-convento-a-floresta-1":"Livros|Livros › Literatura","tire-a-trave-do-seu-olho":"Livros|Livros › Literatura","um-novo-olhar-1":"Livros|Livros › Literatura","um-segredo-para-a-coruja":"Livros|Livros › Infantil","uniao-do-vegetal-hoasca-fundamentos-e-objetivos-1":"Livros|Livros › Institucional","varadouro-a-historia-de-maria-mulher-seringueira-1":"Livros|Livros › Biografias","vestido-infantil-bege-1":"Vestuário|Vestuário › Kit Plantio","vestido-infantil-verde-1":"Vestuário|Vestuário › Kit Plantio"}
INFO = [  # infoprodutos (substituem os nomes antigos do catálogo, quando existiam)
    dict(antigo='Liderança: A Arte de Servir', nome='Curso Liderança - A Arte de Servir com Simplicidade', curto='Curso Liderança',
         url='https://lideranca.prosperar.org.br/', venda=True, cats=['Infoprodutos', 'Infoprodutos › Cursos'],
         alias=r'a arte de servir|lideranca prosperar|lideranca com amor|story lideranca|um lider tem que'),
    dict(antigo='Mestre Ramos', nome='Documentário O Reinado do Mestre Ramos', curto='O Reinado do Mestre Ramos',
         url='', venda=True, cats=['Infoprodutos', 'Infoprodutos › Documentários'], alias=r'mestre ramos'),
    dict(antigo='Mapas Mentais para Negócios', nome='Curso Mapas Mentais para Negócios', curto='Curso Mapas Mentais',
         url='https://mapasmentais.prosperar.org.br/', venda=True, cats=['Infoprodutos', 'Infoprodutos › Cursos'], alias=r'mapas mentais'),
    dict(antigo='', nome='Curso Cozinha com Béia', curto='Cozinha com Béia',
         url='https://cozinhacombeia.prosperar.org.br/', venda=True, cats=['Infoprodutos', 'Infoprodutos › Cursos'],
         alias=r'cozinha com beia|cozinhacombeia'),
]
CAT_EXTRA = {'Mestre Bartolomeu': ['Livros', 'Livros › Biografias'], 'Livros de Natal': ['Livros', 'Livros › Infantil']}
RENOMEIA = {'Reis Magos': 'Os três Reis Magos', 'Tire a Trave': 'Tire a Trave do seu Olho', 'O Exemplo': 'O Exemplo na Vida de Quem Prega',
            'O Canto do Sabiá': 'Canto do Sabiá - Biografia do Mestre Florêncio', 'Agenda Enverdecer': 'Agenda Enverdecer - 2023'}
for i in INFO:
    a = i.pop('antigo')
    pos = next((k for k, c in enumerate(CATALOGO) if c['nome'] in (a, i['nome'])), None)
    if pos is None:
        CATALOGO.append(i)
    else:
        CATALOGO[pos] = i
    if a:
        RENOMEIA[a] = i['nome']
for c in CATALOGO:
    if not c.get('cats'):
        h = (c.get('url') or '').rsplit('/', 1)[-1]
        c['cats'] = CAT_EXTRA.get(c['nome']) or (CAT_LOJA[h].split('|') if h in CAT_LOJA else [])
ren = lambda l: list(dict.fromkeys(RENOMEIA.get(x, x) for x in (l or [])))
REGRAS = []
for c in CATALOGO:
    alvos = [c['alias']] if c.get('alias') else []
    t = norm(c['nome'])
    if len(t) >= 10:
        alvos.append(r'\b' + re.escape(t) + r'\b')
    if alvos:
        REGRAS.append((c['nome'], re.compile('|'.join(alvos))))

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
def add(perfil, rede, formato, quando, titulo, origem, texto='', produto='', cod=''):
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
                     quando=quando, titulo=titulo, origem=origem, produto=prods[0] if prods else '', produtos=prods, cod=cod))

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
        add(PERF.get(perfil.strip(), perfil.strip()), r, formato, q, nome, 'Agenda automática', item_txt, cod=item.strip())

# 2. Agenda automática: cortes de "O Exemplo"
co = load('agenda_cortes.md', '')
leg = {m.group(1): first_line(m.group(2)) for m in re.finditer(r'^(L\d\d):\n(.+?)\n', co, re.M)}
for s in re.split(r'^## ', co, flags=re.M):
    if s.startswith('Tarefa A'):
        for m in re.finditer(r'^\| (\d{4})-(\d\d)-(\d\d) \| [^|]+ \| (L\d\d) \|$', s, re.M):
            q = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 12, 0, tzinfo=TZ)
            add('Nossa Loja', 'Instagram', 'Reel/vídeo', q, 'Corte: ' + leg.get(m.group(4), m.group(4)), 'Agenda automática', cod=m.group(4))
    elif s.startswith('Tarefa B') or s.startswith('Tarefa C'):
        perfil, hh = ('Prosperar', 10) if s.startswith('Tarefa B') else ('Nossa Loja', 19)
        for m in re.finditer(r'^\| (\d{4})-(\d\d)-(\d\d) \| [^|]+ \| ([^|]+?) \|$', s, re.M):
            q = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), hh, 0, tzinfo=TZ)
            for r in ('Instagram', 'Facebook'):
                add(perfil, r, 'Story', q, 'Story corte: ' + m.group(4).strip(), 'Agenda automática', cod=m.group(4).strip()[:3])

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
    add(p['perfil'], p['rede'], 'Carrossel' if (p.get('titulo') or '').startswith('Carrossel') else 'Story', q, p.get('titulo') or 'Story com link', 'Business Suite', '', p.get('produto') or '')

# 6. Agendas de feed publicadas pelas tarefas diárias (docs claude/agenda_*.md além de Tire a Trave e cortes)
DEST = {'NL': [('Nossa Loja', 'Instagram'), ('Nossa Loja', 'Facebook')],
        'R': [('Nossa Loja', 'Instagram'), ('Prosperar', 'Instagram'), ('Nossa Loja', 'Facebook')],
        'C': [('Nossa Loja', 'Instagram'), ('Prosperar', 'Instagram'), ('Nossa Loja', 'Facebook'), ('Prosperar', 'Facebook')]}
def hora_doc(txt, padrao=(12, 0)):
    m = re.search(r'Hor[áa]rio[^\n:]*: (\d\d):(\d\d)', txt)
    return (int(m.group(1)), int(m.group(2))) if m else padrao
def peca(fmt):
    return 'Carrossel' if 'carross' in fmt.lower() else 'Reel/vídeo'
def destino(cod, fmt):
    cod = cod.strip().upper()
    if cod == 'NL':
        return DEST['NL']
    return DEST['C'] if peca(fmt) == 'Carrossel' else DEST['R']
def extra(nome):
    return load(nome, '') or ''
# O Edificar da Paz: reels, IG dos dois perfis + FB Nossa Loja
ed = extra('agenda_edificar_paz.md')
if ed:
    h, mi = hora_doc(ed, (20, 17))
    for m in re.finditer(r'^\| (\d{4})-(\d\d)-(\d\d) \| [^|]+ \| ([^|]+?) \| (E\d\d) \|$', ed, re.M):
        q = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), h, mi, tzinfo=TZ)
        for perfil, r in DEST['R']:
            add(perfil, r, 'Reel/vídeo', q, 'Reel O Edificar da Paz: ' + m.group(4).strip(), 'Agenda automática', 'o edificar da paz', cod=m.group(5))
# Biografias de janeiro: carrossel (4 destinos) e trailer (3 destinos), datas na tabela
bi = extra('agenda_lotes_biografias_jan.md')
for m in re.finditer(r'^\| (L\d+) \| ([^|]+?) \| [^|]+ \| (\d\d)/(\d\d) (\d\d):(\d\d) \| (\d\d)/(\d\d) (\d\d):(\d\d) \|$', bi, re.M):
    lote, livro = m.group(1), m.group(2).strip()
    for fmt, (d, mo, h, mi) in (('Carrossel', m.group(3, 4, 5, 6)), ('Reel/vídeo', m.group(7, 8, 9, 10))):
        q = datetime(ano(int(d), int(mo)), int(mo), int(d), int(h), int(mi), tzinfo=TZ)
        for perfil, r in (DEST['C'] if fmt == 'Carrossel' else DEST['R']):
            add(perfil, r, fmt, q, ('Carrossel ' if fmt == 'Carrossel' else 'Trailer ') + livro, 'Agenda automática', livro, cod=lote)
# Produtos Nossa Loja e levas de 24/12 e 25/12: | data | conteúdo | peça | [destino] | ...
for nome, padrao in (('agenda_produtos_nossaloja.md', (19, 47)), ('agenda_leva_24dez.md', (12, 17)), ('agenda_leva_25dez.md', (13, 17))):
    txt = extra(nome)
    if not txt:
        continue
    h, mi = hora_doc(txt, padrao)
    for m in re.finditer(r'^\| (\d{4})-(\d\d)-(\d\d) \| ([^|]+?) \| (reel|carrossel) \|(.*)$', txt, re.M | re.I):
        resto = [c.strip() for c in m.group(6).split('|')]
        cod = resto[0] if resto and re.fullmatch(r'NL|LIVRO-[RC]|AMBOS-[RC]', resto[0] or '') else 'NL'
        fmt = peca(m.group(5))
        q = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), h, mi, tzinfo=TZ)
        conteudo = m.group(4).strip()
        for perfil, r in destino(cod, fmt):
            add(perfil, r, fmt, q, ('Carrossel ' if fmt == 'Carrossel' else 'Reel ') + conteudo, 'Agenda automática', conteudo)

# Histórico: o que já passou fica como estava no arquivo anterior (dados.json do repositório)
ant = load('dados.json', {}, base=repo) or load('anterior.json', {}) or {}
ant_rows = ant.get('rows', []) if isinstance(ant, dict) else []
ant_rel = (ant.get('rel') or {}) if isinstance(ant, dict) else {}
cut = now - timedelta(hours=1)
if os.environ.get('MANTER_PLANO'):   # reconstrução sem as agendas: mantém todo o plano do histórico
    cut = FIM + timedelta(days=1)
def prods_hist(r):
    if r.get('produtos') is not None and 'produtos' in r:
        return ren(r['produtos'])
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
    p['produtos'] = prods_hist(p)   # histórico gravado antes do catálogo é refeito pelo título; nomes antigos são renomeados
    p['produto'] = p['produtos'][0] if p['produtos'] else ''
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

# ---------- Arte prevista dos posts agendados ----------
# Miniatura de cada conteúdo antes de sair: thumbs/arte-CHAVE.jpg (quadro do vídeo no vidIQ ou imagem do Drive, 360 px).
# A chave vem do código do item (agendas, "(pas03)" no título) ou do título do conteúdo. Se o arquivo não estiver
# no repositório, a página tenta a miniatura do Drive (só aparece para quem tem acesso ao arquivo no Drive).
ARTES_FEITAS = set("""v01 v02 v05 v06 v07 v08 v12 v13 v15 i1 i2 i3 trailer extrailer reisreel reis01 reis02 reis03 reis05
    L03 L05 L07 L09 L11 L13 L15 s05 s07 s09 s11 s12 s13 s14 s15 s16 pas03 pas04 pas05 gra02 gra03 gra04 gra05
    rei02 rei03 rei04 rei05 jan-car jan01 pas-car gra-car rei-car ex01 ex02 ex03 ex04 ex05 ex06""".split())
ARTE_DRIVE = {  # arquivo de origem no Google Drive (para abrir a arte e para a miniatura do Drive)
    'pas03': '1TZQkSpJmXvQsasK8kdVvZMRcJ9T136if', 'pas04': '1scSkc7Wy5v8tBSYpxlw968cZZC-JUv6S', 'pas05': '11la6XgI-eAgWaAUSRXr1YLlyV9FCmZmw',
    'gra02': '1wTWG0WhLkD8IeP9eAVXunZ4uFAN1IM1-', 'gra03': '16byRrgNCOmZIP79EX99XVbvNk18nmj9m', 'gra04': '1xC750talM3P39YaOjpXHej07LKyohuId',
    'gra05': '1SxT4FFnkrEVKPvrOEVQg5TEiMQzYGEry', 'rei02': '1KMVGcfK9YiJMyUvTXTg_B_PzVkvzT6At', 'rei03': '1xrPjnbDoaj0Xmhx5y19WqckvfaB2GPX8',
    'rei04': '1fo9UaJxXWkcIJWs6c9VJ0T4gUf9y3Ds3', 'rei05': '1XzK1Tj-SmvLA6lMEeXQTI7ghPBVviZ1i', 'jan-car': '1FuMCCES3Sx-jbF8cwTqNctiyWQNukgP9',
    'jan01': '1U1mcr9akeQOsoI_Mi5uyNk1qtQ9Iiqz9', 'pas-car': '1qHIXYL0VL7MwSP1r-RsnfAX15niLicQn', 'gra-car': '1vlyYd-UHMXjsn1hZXCuFWQFPE0uesBD4',
    'rei-car': '1jFBvZx7Uw9qy2zOUWRDaO4LFlToi5wTA',
    'L03': '1ikxxRt3lngNMNT2q-s1TbuFptKD8Owtx', 'L05': '1Gl4plDfWD-eDY2FabL3n_k_sZk8zolrj', 'L07': '1GTMEYrgKzlAdouDdkWn2IhIU4qI-hyhp',
    'L09': '1OYaNb9P9o1iVfSGi7dtDTb9E1Asr1tfX', 'L11': '1y0nx3kjnvu9OITfmSZi6mrluNKtBnpHO', 'L13': '15dOS3UCBC-0nSBLlnkhty5FjIKS0ukoW',
    'L15': '18LngOh_5CVkaA4ujn2ot5Zu4L2ejGdPK'}
CORTE_DRIVE = {  # vídeos do Drive sem quadro guardado (cortes do vidIQ e do Facebook da Prosperar)
    'o exemplo que atravessa geracoes': '1k1MCFTEVayIqnBvjSb6yij5PRSlyof2M', 'do norte para todo o brasil': '1gbHgoBxriNzu5fRKaOKUXF_2Xva3KXVi',
    'mestre gabriel praticava o que pregava': '1Djf1a_Dnja4xLc7eCP5mFx-3EUGvQ9jJ', 'mestre gabriel cedeu casa para a religiao': '1HGGQy8KqkrWroQbA3H4gEagzFTcsi5hB',
    'um desobediente se tornou mestre da udv': '1EMs-XnDMKAnkBGzdU-q79xZyzQ4EZua9', 'judeu buscador encontrou o vegetal': '1X3ZnFzACwtlD1Ub1P37NvcVnRrDmYupg',
    'o trabalho voluntario surpreende': '143TuI2f8HSks2tP_CSeutlhw0QszR2nI', 'o que mudou na segunda edicao': '1OwlRDTq2ABPSmW2Rut79wdmDAUGm9Bfl'}
TITULO_ARTE = {norm(k): v for k, v in {
    'Uma mensagem do autor': 'v01', 'O autor apresenta o livro': 'v02', 'Apresentação do livro': 'v05', 'Muitos temas em um só livro': 'v06',
    'Um presente de Natal para a família': 'v07', 'Um livro para todas as pessoas': 'v08', 'Como surgiu o livro': 'v12',
    'Uma forma de apoiar a Prosperar': 'v13', 'Os ensinamentos de Jesus continuam vivos': 'i1', 'Jesus veio para auxiliar todos nós': 'i2',
    'Diretamente ligado a um ensinamento de Jesus': 'i3', 'Quem você julgou hoje?': 'trailer', 'Trailer "Tire a Trave do Seu Olho"': 'trailer',
    'Se alguém seguisse o seu exemplo, aonde chegaria?': 'extrailer', 'Trailer "O Exemplo na Vida de Quem Prega"': 'extrailer',
    'Seguiram uma estrela. Encontraram o Caminho.': 'reisreel', 'Reel "Os Três Reis Magos"': 'reisreel',
    'A história por trás da legalização': 'L03', 'A primeira semente fora do Brasil': 'L05', 'Mestre Gabriel tratava todos como especiais': 'L07',
    'Mestre Gabriel está na altura de Buda': 'L09', 'História inspiradora de superação da UDV': 'L11', 'Me senti especial pesquisando a UDV': 'L13',
    'O livro tem presença espiritual': 'L15', 'Carrossel Mestre Janico': 'jan-car', 'Story Mestre Janico com link (01)': 'jan01',
    'De onde vinha a luz que acendeu o céu de Belém?': 'pas-car', 'Onde começa uma oração?': 'gra-car',
    'Entre tantas estrelas, como saber qual seguir?': 'rei-car'}.items()}
def tnorm(t):
    t = re.sub(r'^(Corte: |Story "Tire a Trave": |Story corte: )', '', t or '')
    return re.sub(r'[()]', '', norm(first_line(t))).strip()
def chave_arte(p):
    m = re.search(r'\(((?:pas|gra|rei|reis|ex)\d\d)\)', p.get('titulo') or '')
    if m:
        return m.group(1)
    c = (p.get('cod') or '').strip()
    if c in ARTES_FEITAS or c in ARTE_DRIVE:
        return c
    t = tnorm(p.get('titulo'))
    if t in ARTES_FEITAS:
        return t
    return TITULO_ARTE.get(t, '') or TITULO_ARTE.get(norm(p.get('titulo') or ''), '')
TITULO_POST = {}   # conteúdo já publicado em outra rede ou perfil: a imagem real serve de prévia
for o in posts.values():
    if o.get('thumb') and o['formato'] != 'Story' and o.get('titulo'):
        TITULO_POST.setdefault(tnorm(o['titulo']), o['thumb'])
def arte(p):
    """Devolve (miniatura, id no Drive) da arte prevista de um item do plano."""
    k = chave_arte(p)
    drive = ARTE_DRIVE.get(k, '') or CORTE_DRIVE.get(tnorm(p.get('titulo')), '')
    f = f'thumbs/arte-{k}.jpg' if k and re.fullmatch(r'[A-Za-z0-9_-]+', k) else ''
    if f and (k in ARTES_FEITAS or os.path.exists(os.path.join(repo, f))):
        return f, drive
    return TITULO_POST.get(tnorm(p.get('titulo')), ''), drive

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
                     thumb=(m['thumb'] if m else '') or arte(p)[0], drive=arte(p)[1],
                     thumb_tipo='post' if (m and m['thumb']) else 'arte'))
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
catalogo = [dict(nome=c['nome'], curto=c.get('curto') or '', url=c.get('url') or '', venda=c.get('venda'), cats=c.get('cats') or []) for c in CATALOGO]
out = {'rows': rows, 'rel': rel, 'meta': meta, 'produtos': catalogo, 'categorias': [dict(nome=a, subs=b) for a, b in CAT_TREE]}
json.dump(out, open(os.path.join(repo, 'dados.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
js = json.dumps(out, ensure_ascii=False).replace('</', '<\\/')
t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template.html'), encoding='utf-8').read()
open(os.path.join(repo, 'index.html'), 'w', encoding='utf-8').write(t.replace('/*DATA*/', js, 1))
print(len(rows), dict(Counter(r['status'] for r in rows)), '| posts no relatório:', len(posts), '| dias:', len(dias),
      '| miniaturas:', len([f for f in os.listdir(TH) if f.endswith('.jpg')]))
