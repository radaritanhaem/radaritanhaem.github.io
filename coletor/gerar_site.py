"""Gera o portal Transparência Itanhaém a partir da pasta conteudo/.

  conteudo/noticias/*.md  -> /noticia/<endereco>      (mesmo endereço do portal antigo)
  conteudo/edicoes/*.md   -> /edicao/<endereco>        (documentos em PDF)
  conteudo/podcasts/*.md  -> /podcast/<endereco>
  conteudo/videos/*.md    -> /video/<endereco>
  conteudo/eventos/*.md   -> /evento/<endereco>
  conteudo/vagas/*.md     -> /vaga-de-emprego/<endereco>
  conteudo/guia/*.md      -> /guia/<endereco>
  + página inicial, /noticias (todas), /noticias/<categoria>, listas, rss.xml, sitemap.xml, 404.html

Cada arquivo .md tem um cabeçalho (entre ---) e o texto em HTML ou Markdown simples.
A seção da Câmara (/camara) é feita por outro programa e não é tocada aqui.

Uso: python gerar_site.py
"""
import collections, datetime as dt, glob, html, json, os, re, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(RAIZ, "site")
URL = os.environ.get("SITE_URL", "https://www.transparenciaitanhaem.com.br")
PORTAL_ANTIGO = "https://www.transparenciaitanhaem.com.br"
NOME = "Transparência Itanhaém"
TIPOS = {  # pasta: (rota, nome no singular, nome da lista, página da lista)
    "noticias": ("noticia", "Notícia", "Notícias", "noticias"),
    "edicoes": ("edicao", "Documento", "Documentos", "documentos"),
    "podcasts": ("podcast", "Podcast", "Podcasts", "podcasts"),
    "videos": ("video", "Vídeo", "Vídeos", "videos"),
    "eventos": ("evento", "Evento", "Eventos", "eventos"),
    "vagas": ("vaga-de-emprego", "Vaga", "Vagas de emprego", "vagas"),
    "guia": ("guia", "Guia comercial", "Guia comercial", "guia-comercial"),
}
REDES = [("Instagram", "https://www.instagram.com/transparenciaitanhaem_/"), ("Facebook", "https://www.facebook.com/transparenciaitanhaem/"),
         ("YouTube", "https://www.youtube.com/@transparenciaitanhaem"), ("TikTok", "https://www.tiktok.com/@transparenciaitanhaem"),
         ("X", "https://x.com/itanhaem_transp")]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
e = lambda s: html.escape(str(s or ""), quote=True)

def longo(p):
    p = os.path.abspath(p)
    return "\\\\?\\" + p if os.name == "nt" and not p.startswith("\\\\?\\") else p

def slug(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "geral"

def nome_cat(c):
    return c[:1].upper() + c[1:].lower() if c.isupper() else c

def data_br(iso, hora=False):
    if not iso:
        return ""
    d = dt.datetime.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month-1]} de {d.year}" + (f", {d:%H:%M}" if hora else "")

# ---------- leitura ----------
def ler_md(caminho):
    s = open(longo(caminho), encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", s, re.S)
    meta = {}
    try:  # o painel de publicação grava YAML completo (textos longos em várias linhas)
        import yaml
        meta = {k: (v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v)
                for k, v in (yaml.safe_load(m.group(1)) or {}).items()}
        meta = {k: ("" if v is None else v) for k, v in meta.items()}
    except ImportError:
        pass
    for linha in ([] if meta else m.group(1).splitlines()):
        if ":" in linha:
            k, v = linha.split(":", 1); v = v.strip()
            try:
                if v.startswith('"'):
                    meta[k.strip()] = json.loads(v)
                elif len(v) >= 2 and v[0] == v[-1] == "'":
                    meta[k.strip()] = v[1:-1].replace("''", "'")
                else:
                    meta[k.strip()] = v
            except json.JSONDecodeError:
                meta[k.strip()] = v.strip('"')
    meta["corpo"] = m.group(2).strip()
    if not meta.get("endereco"):  # notícia nova feita no painel: o endereço é o nome do arquivo
        meta["endereco"] = os.path.splitext(os.path.basename(caminho))[0]
    meta["endereco"] = slug(meta["endereco"])
    return meta

def markdown(t):
    """Markdown simples para notícias novas (o texto antigo já vem em HTML)."""
    if re.match(r"\s*<", t):
        return t
    def inline(x):
        x = e(x)
        x = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img src="\2" alt="\1">', x)
        x = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', x)
        x = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", x)
        return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*", r"<em>\1</em>", x)
    out = []
    for bloco in re.split(r"\n\s*\n", t.strip()):
        b = bloco.strip()
        yt = re.fullmatch(r"https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{6,})\S*", b)
        if yt:
            out.append(f'<iframe src="https://www.youtube.com/embed/{yt.group(1)}" title="Vídeo" allowfullscreen loading="lazy"></iframe>')
        elif re.match(r"#{2,4} ", b):
            n = len(b.split(" ")[0]); out.append(f"<h{n}>{inline(b[n+1:])}</h{n}>")
        elif all(re.match(r"[-*] ", l) for l in b.splitlines()):
            out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in b.splitlines()) + "</ul>")
        elif b.startswith("> "):
            out.append(f"<blockquote>{inline(b[2:])}</blockquote>")
        else:
            out.append("<p>" + "<br>".join(inline(l) for l in b.splitlines()) + "</p>")
    return "\n".join(out)

def preparar_corpo(c):
    c = markdown(c)
    # vídeos do portal antigo foram comprimidos e ficam no próprio site (site/uploads/medias)
    c = re.sub(r"<video\b(?![^>]*preload)", '<video preload="metadata"', c)
    c = re.sub(r"<(img|iframe)\b(?![^>]*loading=)", r'<\1 loading="lazy"', c)
    c = re.sub(r'<a href="(https?://(?!www\.transparenciaitanhaem)[^"]+)"(?![^>]*target=)', r'<a href="\1" target="_blank" rel="noopener"', c)
    return c

def norm_data(v):
    """Datas do painel vêm como 2026-11-25T10:00 (sem fuso): vira horário de Brasília."""
    v = str(v or "").strip().replace(" ", "T")
    if not v:
        return ""
    if re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        v += "T00:00"
    if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", v):
        v += ":00"
    if not re.search(r"([+-]\d\d:\d\d|Z)$", v):
        v += "-03:00"
    return v

def carregar():
    itens = []
    for pasta, (rota, *_rest) in TIPOS.items():
        for p in glob.glob(os.path.join(RAIZ, "conteudo", pasta, "*.md")):
            m = ler_md(p)
            if str(m.get("rascunho", "")).lower() in ("true", "sim", "1"):
                continue
            m["pasta"], m["rota"] = pasta, rota
            m["url"] = f"/{rota}/{m['endereco']}"
            m["cat"] = nome_cat(m.get("categoria") or "Geral") if pasta == "noticias" else TIPOS[pasta][1]
            m["cat_slug"] = slug(m["cat"])
            m["data"] = norm_data(m.get("data")) or "2025-01-01T00:00:00-03:00"
            m["atualizado"] = norm_data(m.get("atualizado"))
            itens.append(m)
    itens.sort(key=lambda x: x["data"], reverse=True)
    return itens

# ---------- Apoiadores (patrocinadores) ----------
def apoiadores():
    """Patrocinadores ativos e dentro da validade (cadastrados no painel, pasta conteudo/patrocinadores)."""
    hoje = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
    out = []
    for p in glob.glob(os.path.join(RAIZ, "conteudo", "patrocinadores", "*.md")):
        m = ler_md(p)
        if str(m.get("ativo", "true")).lower() in ("false", "não", "nao", "0") or not m.get("logo"):
            continue
        val = str(m.get("validade") or "")[:10]
        if val and val < hoje:
            continue
        try:
            ordem = float(m.get("ordem") or 50)
        except ValueError:
            ordem = 50
        out.append((ordem, str(m.get("nome") or ""), m))
    return [m for _o, _n, m in sorted(out, key=lambda x: (x[0], x[1].lower()))]

def faixa_apoiadores():
    L = apoiadores()
    if not L:
        return ""
    def item(m):
        img = f'<img src="{e(m["logo"])}" alt="{e(m.get("nome"))}" loading="lazy" width="160" height="160">'
        link = str(m.get("link") or "").strip()
        return (f'<li><a href="{e(link)}" target="_blank" rel="noopener sponsored" title="{e(m.get("nome"))}">{img}</a></li>' if link
                else f'<li title="{e(m.get("nome"))}">{img}</li>')
    return f"""<section class="apoiadores" aria-label="Apoiadores do {NOME}"><div class="wrap">
<div class="ap-cab"><h2>Apoiadores do {NOME}</h2><a href="/apoie">Quer apoiar? Saiba como →</a></div>
<ul>{''.join(item(m) for m in L)}</ul>
<p>Os apoiadores ajudam a manter o projeto no ar e não interferem nos dados nem nas notícias.</p>
</div></section>"""

def apoiadores_na_camara():
    p = os.path.join(RAIZ, "site", "camara", "index.html")
    h = open(p, encoding="utf-8").read()
    novo = re.sub(r"<!--apoiadores-->.*?<!--/apoiadores-->", lambda m: "<!--apoiadores-->" + faixa_apoiadores() + "<!--/apoiadores-->", h, flags=re.S)
    if novo != h:
        open(p, "w", encoding="utf-8").write(novo)

def pagina_apoie():
    L = apoiadores()
    logos = "".join(f'<li title="{e(m.get("nome"))}"><img src="{e(m["logo"])}" alt="{e(m.get("nome"))}" loading="lazy" width="160" height="160"></li>' for m in L)
    redes = " · ".join(f'<a href="{u}" target="_blank" rel="noopener">{n}</a>' for n, u in REDES)
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Apoie o projeto</span>
<h1>Apoie o {NOME}</h1>
<p>O {NOME} é um projeto independente que mostra, em linguagem simples, para onde vai o dinheiro público de Itanhaém: Câmara, Prefeitura, Previdência dos servidores, associações que recebem verba pública, pagamentos por decisão da Justiça e alertas do Tribunal de Contas. Tudo com dados oficiais e gratuito para qualquer morador.</p></section>
<div class="tiles-p">
<div><b>6</b><span>raio-x do poder público, atualizados todo dia por robô</span></div>
<div><b>100%</b><span>dados oficiais, com link para cada documento</span></div>
<div><b>Grátis</b><span>para o cidadão, sem cadastro</span></div>
</div>
<section class="prose-p"><h2>Onde a sua marca aparece</h2>
<ul>
<li><b>No site:</b> na faixa de apoiadores, no rodapé de <b>todas as páginas</b> (notícias, Câmara, Prefeitura, Previdência), com link para o seu WhatsApp, Instagram ou site.</li>
<li><b>Nas redes sociais:</b> no rodapé das artes e vídeos publicados no Instagram, Facebook, YouTube e TikTok.</li>
</ul>
<h2>Fale com a gente</h2>
<p>E-mail: <a href="mailto:movimentotransparenciaitanhaem@gmail.com">movimentotransparenciaitanhaem@gmail.com</a><br>Redes: {redes}</p>
</section>
{f'<section class="graf"><h2>Quem já apoia</h2><div class="apoiadores ap-pagina"><ul>{logos}</ul></div></section>' if logos else ''}"""
    return pagina(f"Apoie o projeto | {NOME}", corpo, "/apoie", f"Como apoiar o {NOME}: sua marca no site e nas redes sociais.")

# ---------- pedaços de página ----------
def cabecalho(ativo=""):
    links = [("/", "Início"), ("/noticias", "Notícias"), ("/camara/", "Câmara"), ("/prefeitura/", "Prefeitura"),
             ("/itaprev/", "Previdência"), ("/emendas/", "Emendas"), ("/documentos", "Documentos"), ("/podcasts", "Podcasts"), ("/guia-comercial", "Guia")]
    nav = "".join(f'<a href="{h}"{" aria-current=page" if h == ativo else ""}>{t}</a>' for h, t in links)
    return f"""<header class="topo-site"><div class="wrap topo-in">
  <a class="logo" href="/" aria-label="{NOME}, página inicial"><img src="/marca/transparencia-itanhaem.png" alt="{NOME}" width="500" height="140"></a>
  <nav class="menu" aria-label="Seções do portal">{nav}</nav></div></header>"""

def rodape():
    redes = " · ".join(f'<a href="{u}" target="_blank" rel="noopener">{n}</a>' for n, u in REDES)
    return faixa_apoiadores() + f"""<footer class="rodape-site"><div class="wrap">
  <img src="/marca/transparencia-itanhaem.png" alt="{NOME}" width="500" height="140" loading="lazy">
  <p><b>{NOME}</b>: notícias e fiscalização do poder público de Itanhaém-SP. Projeto independente, sem ligação com a Prefeitura, a Câmara ou partidos.</p>
  <p>{redes}</p>
  <p class="muted">Achou um erro? <a href="https://github.com/radaritanhaem/radaritanhaem.github.io/issues" target="_blank" rel="noopener">Avise aqui</a>. Os dados da Câmara e da Prefeitura vêm só de fontes oficiais, com link para cada documento.</p>
</div></footer>"""

def pagina(titulo, corpo, caminho, desc="", imagem="", ativo="", tipo_og="website", extra_head=""):
    canon = URL + (caminho if caminho != "/index" else "/")
    img = (URL + imagem) if imagem.startswith("/") else imagem
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)[:300]}">
<link rel="canonical" href="{e(canon)}">
<meta property="og:site_name" content="{NOME}"><meta property="og:type" content="{tipo_og}">
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(desc)[:300]}"><meta property="og:url" content="{e(canon)}">
{f'<meta property="og:image" content="{e(img)}"><meta name="twitter:card" content="summary_large_image">' if img else ''}
<link rel="icon" href="/marca/icone.webp" type="image/webp">
<link rel="alternate" type="application/rss+xml" title="{NOME}" href="/rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@700;800;900&family=Public+Sans:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="/assets/estilo.css">{extra_head}
</head><body>
{cabecalho(ativo)}
<main class="wrap">{corpo}</main>
{rodape()}
<script src="/assets/site.js" defer></script>
</body></html>"""

def cartao(m, grande=False):
    capa = f'<img src="{e(m["capa"])}" alt="" loading="lazy">' if m.get("capa") else '<span class="sem-capa"></span>'
    cor = f' style="--cat:{e(m["cor"])}"' if m.get("cor") else ""
    sub = f'<p class="sub">{e(m["subtitulo"])}</p>' if grande and m.get("subtitulo") else ""
    return f"""<article class="cartao{' grande' if grande else ''}"><a href="{e(m['url'])}">
  <div class="capa">{capa}</div>
  <div class="txt"><span class="cat"{cor}>{e(m['cat'])}</span><h3>{e(m['titulo'])}</h3>{sub}<time datetime="{e(m['data'])}">{data_br(m['data'])}</time></div></a></article>"""

def compartilhar(m):
    u = URL + m["url"]
    t = m["titulo"]
    from urllib.parse import quote
    return f"""<div class="compartilhar"><span>Compartilhar:</span>
  <a class="zap" href="https://api.whatsapp.com/send?text={quote(t + ' ' + u)}" target="_blank" rel="noopener">WhatsApp</a>
  <a href="https://www.facebook.com/sharer/sharer.php?u={quote(u)}" target="_blank" rel="noopener">Facebook</a>
  <a href="https://twitter.com/intent/tweet?text={quote(t)}&amp;url={quote(u)}" target="_blank" rel="noopener">X</a>
  <button type="button" data-copiar="{e(u)}">Copiar link</button></div>"""

def pagina_item(m, todos):
    cor = f' style="--cat:{e(m["cor"])}"' if m.get("cor") else ""
    cat_link = f"/noticias/{m['cat_slug']}" if m["pasta"] == "noticias" else "/" + TIPOS[m["pasta"]][3]
    atual = f' · atualizado em {data_br(m["atualizado"], True)}' if m.get("atualizado") and m["atualizado"][:16] != m["data"][:16] else ""
    capa = ""
    if m.get("capa") and m["pasta"] not in ("videos", "podcasts"):
        capa = f'<figure class="capa-materia"><img src="{e(m["capa"])}" alt="" fetchpriority="high"></figure>'
    arquivo = ""
    if m.get("arquivo"):
        arquivo = f"""<p><a class="botao" href="{e(m['arquivo'])}" target="_blank" rel="noopener">Abrir o documento (PDF) ↗</a></p>
<iframe class="pdf" src="{e(m['arquivo'])}" title="{e(m['titulo'])}" loading="lazy"></iframe>"""
    tags = "".join(f'<span class="tag">{e(t.strip())}</span>' for t in (m.get("tags") or "").split(",") if t.strip())
    rel = [x for x in todos if x is not m and x["pasta"] == m["pasta"] and x["cat"] == m["cat"]][:3] or \
          [x for x in todos if x is not m and x["pasta"] == "noticias"][:3]
    corpo = f"""<article class="materia">
<nav class="trilha"><a href="/">Início</a> › <a href="{cat_link}"{cor}>{e(m['cat'])}</a></nav>
<h1>{e(m['titulo'])}</h1>
{f'<p class="linha-fina">{e(m["subtitulo"])}</p>' if m.get('subtitulo') else ''}
<p class="assinatura">Por <b>{e(m.get('autor') or NOME)}</b> · <time datetime="{e(m['data'])}">{data_br(m['data'], True)}</time>{atual}</p>
{compartilhar(m)}
{capa}
<div class="texto">{arquivo}{preparar_corpo(m['corpo'])}</div>
{f'<p class="fonte">Fonte/créditos: {e(m["fonte"])}</p>' if m.get('fonte') else ''}
{f'<div class="tags">{tags}</div>' if tags else ''}
{compartilhar(m)}
</article>
<section class="relacionadas"><h2>Leia também</h2><div class="grade">{''.join(cartao(x) for x in rel)}</div></section>"""
    desc = m.get("subtitulo") or m.get("resumo") or re.sub(r"<[^>]+>", " ", m["corpo"])[:200]
    ld = json.dumps({"@context": "https://schema.org", "@type": "NewsArticle", "headline": m["titulo"], "datePublished": m["data"],
                     "dateModified": m.get("atualizado") or m["data"], "image": [URL + m["capa"]] if m.get("capa") else [],
                     "author": {"@type": "Organization", "name": m.get("autor") or NOME},
                     "publisher": {"@type": "Organization", "name": NOME}}, ensure_ascii=False)
    return pagina(f"{m['titulo']} | {NOME}", corpo, m["url"], desc, m.get("capa", ""), tipo_og="article",
                  extra_head=f'\n<script type="application/ld+json">{ld}</script>')

def pagina_lista(titulo, intro, itens, caminho, ativo="", chips=""):
    corpo = f"""<section class="cab-lista"><h1>{e(titulo)}</h1>{f'<p>{intro}</p>' if intro else ''}{chips}</section>
<div class="grade lista" data-paginar="12">{''.join(cartao(m) for m in itens) or '<p class="muted">Nada publicado ainda.</p>'}</div>"""
    return pagina(f"{titulo} | {NOME}", corpo, caminho, re.sub(r"<[^>]+>", "", intro), ativo=ativo)

def resumo_camara():
    p = os.path.join(SITE, "camara", "dados-site.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding="utf-8"))
    return {"props": len(d["props"]), "salario": d["salario"]["mensal"], "cadeiras": d["salario"]["cadeiras"],
            "folha": (d.get("folha") or {}).get("total_bruto"), "folha_per": f'{(d.get("folha") or {}).get("de","").lower()} a {(d.get("folha") or {}).get("ate","").lower()}',
            "lic": len((d.get("licitacoes") or {}).get("lista", [])), "atualizado": d["atualizado"]}

# ---------- Alertas do Tribunal de Contas (TCE-SP) ----------
NOMES_ORGAO = {"prefeitura": "a Prefeitura de Itanhaém", "camara": "a Câmara Municipal de Itanhaém", "itaprev": "o ITAPREV (previdência dos servidores)"}
VISOR_ASSUNTOS = [("LRF", "Lei de Responsabilidade Fiscal (contas, dívida, pessoal)"), ("ENSINO", "Educação"), ("SAÚDE", "Saúde"),
                  ("CUMPRIMENTO DAS INSTRUÇÕES DO TCE", "Envio de dados e documentos ao TCE"), ("PLANEJAMENTO ORÇAMENTÁRIO", "Planejamento do orçamento")]

def bloco_alertas(orgao):
    p = os.path.join(RAIZ, "dados", "tce_alertas.json")
    if not os.path.exists(p):
        return ""
    d = json.load(open(p, encoding="utf-8"))
    itens = []
    for c in d.get("comunicados", []):
        for a in c.get("alertas", []):
            if a.get("orgao") == orgao:
                quando = re.sub(r"\s*do ano de (\d{4})", r" de \1", c.get("relativo") or a.get("periodo", ""))
                itens.append(f"""<li><b>{e(a['texto'])}.</b> <span class="quando">Referente ao {e(quando)} · Comunicado SDG nº {e(c['numero'])}, de {data_br(c['data'])} · <a href="{e(c['pdf'])}" target="_blank" rel="noopener">documento oficial ↗</a></span></li>""")
    visor = d.get("visor_prefeitura") if orgao == "prefeitura" else None
    vis = [(n, visor.get(k, 0)) for k, n in VISOR_ASSUNTOS] if visor else []
    vis = [(n, v) for n, v in vis if v]
    if not itens and not vis:
        return ""
    tot = sum(v for _n, v in vis)
    bloco_vis = (f"""<p class="sub">No painel Visor do TCE-SP, {NOMES_ORGAO[orgao]} soma <b>{tot} alertas em {d['exercicio']}</b>:</p>
<ul class="visor">{''.join(f'<li><span>{e(n)}</span><b>{v}</b></li>' for n, v in vis)}</ul>
<p class="quando">O Visor mostra a quantidade; o detalhe de cada alerta fica com o órgão. Contagem de {data_br(d.get('visor_coletado_em') or d['coletado_em'])}. <a href="{e(d['fonte_visor'])}" target="_blank" rel="noopener">Ver no Visor ↗</a></p>""" if vis else "")
    bloco_com = (f"""<p class="sub">Alertas publicados pelo TCE-SP no Diário Oficial em {d['exercicio']}:</p><ul class="lista">{''.join(itens)}</ul>""" if itens else "")
    return f"""<section class="alerta-tce" role="note" aria-label="Alertas do Tribunal de Contas do Estado">
<h2><span aria-hidden="true">⚠</span> Alerta do Tribunal de Contas do Estado (TCE-SP)</h2>
<p>O Tribunal de Contas emitiu alertas para {NOMES_ORGAO[orgao]} em {d['exercicio']}.</p>
{bloco_com}{bloco_vis}
<p class="nota">Alerta não é condenação: é um aviso do Tribunal para o órgão corrigir o problema a tempo. O TCE analisa cada caso no julgamento das contas do ano. Atualizado em {data_br(d['coletado_em'])}.</p>
</section>"""

def alertas_na_camara():
    """A página da Câmara é escrita à mão: o quadro entra entre os marcadores <!--alertas-tce--> ... <!--/alertas-tce-->."""
    p = os.path.join(RAIZ, "site", "camara", "index.html")
    h = open(p, encoding="utf-8").read()
    novo = re.sub(r"<!--alertas-tce-->.*?<!--/alertas-tce-->", lambda m: "<!--alertas-tce-->" + bloco_alertas("camara") + "<!--/alertas-tce-->", h, flags=re.S)
    if novo != h:
        open(p, "w", encoding="utf-8").write(novo)

# ---------- Raio-X da Prefeitura ----------
GRUPOS_PREF = [  # (chave, nome, grupos do coletor) na ordem fixa das cores
    ("pessoal", "Salários e encargos", ["pessoal"]),
    ("servicos", "Serviços e contratos", ["servicos"]),
    ("obras", "Obras e equipamentos", ["obras", "equipamentos"]),
    ("material", "Material", ["material"]),
    ("divida", "Dívidas e ações judiciais", ["divida", "sentencas"]),
    ("outros", "Repasses e outros", ["repasses", "outros"]),
]
MESES_C = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
FORN_NOMES = {"46.578.498/0001-75": "Folha de pagamento dos servidores", "08.424.027/0001-13": "Iprev (previdência dos servidores)",
              "29.979.036/0001-40": "INSS"}

def nome_unidade(u):
    u = re.sub(r"-FDO MUNICIPAL SAÚDE", "", u).strip()
    u = re.sub(r"^SECRETARIA (DE |DA |DO )?", "", u)
    t = u.lower().title()
    for a, b in [(" De ", " de "), (" Da ", " da "), (" Do ", " do "), (" E ", " e "), ("Economico", "Econômico"), ("Relações De", "Relações de")]:
        t = t.replace(a, b)
    return t

def mi(v):  # centavos -> texto curto
    r = v / 100
    if r >= 1e6:
        return f"R$ {r/1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {r/1e3:,.0f} mil".replace(",", ".")

def reais(v):
    return "R$ " + f"{v/100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def bloco_compras():
    pc = os.path.join(RAIZ, "dados", "prefeitura_compras.json")
    if not os.path.exists(pc):
        return ""
    d = json.load(open(pc, encoding="utf-8")); L = d["lista"]
    tot = sum(c["homologado"] for c in L)
    return f"""<a class="bloco-fiscal prefeitura" href="/prefeitura/compras/" style="margin-top:4px">
<span class="eyebrow">Compras e licitações</span><h2>O que a Prefeitura está comprando</h2>
<p>{len(L)} compras homologadas em {d['exercicio']}, somando {mi(tot)}. Veja o que foi comprado, quanto já foi pago e para quais empresas.</p>
<span class="ir">Ver todas as compras →</span></a>"""

def _ler_entidades():
    p = os.path.join(RAIZ, "dados", "prefeitura_entidades.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None

def bloco_entidades():
    d = _ler_entidades()
    if not d or not d["entidades"]:
        return ""
    return f"""<a class="bloco-fiscal prefeitura" href="/prefeitura/entidades/" style="margin-top:12px">
<span class="eyebrow">Associações e entidades</span><h2>Entidades sem fins lucrativos que receberam da Prefeitura</h2>
<p>{len(d['entidades'])} associações, fundações, institutos e organizações receberam {mi(d['total'])} em {d['exercicio']} (valor pago). Veja quem recebeu, quanto e de qual secretaria.</p>
<span class="ir">Ver a lista →</span></a>"""

def nome_bonito(n):
    t = n.title() if n.isupper() else n
    return re.sub(r" (De|Da|Do|Dos|Das|E|Em|A|O|Para|Ao)(?= )", lambda m: " " + m.group(1).lower(), t)

def _nome_oficial(x):
    """Mostra o nome da Receita quando ele é bem diferente do nome usado pela Prefeitura (ex.: Instituto Anglicano)."""
    r = x.get("nome_receita") or ""
    a, b = norm_busca(x["nome"]), norm_busca(r)
    if not r or a[:18] == b[:18] or a in b or b in a:
        return ""
    return f'<p class="small muted" style="margin:0">Nome oficial na Receita Federal: <b>{e(nome_bonito(r))}</b></p>'

def _como_pagou(nat):
    n = nat.split(" - ", 1)[-1].strip().capitalize() if " - " in nat else nat
    return re.sub(r"\s+", " ", n)

def pagina_entidades():
    d = _ler_entidades()
    if not d:
        return None
    ano, L = d["exercicio"], d["entidades"]
    mx = max([x["pago"] for x in L] or [1])
    tipos = collections.Counter(x["tipo"] for x in L)
    rank = "".join(f"""<li><a href="#e-{re.sub(r'\D', '', x['cnpj'])}"><span class="nm">{e(nome_bonito(x['nome']))}</span><span class="v">{mi(x['pago'])}</span></a>
<div class="barra" data-tip="{e(x['nome'])}: {reais(x['pago'])}"><i style="width:{100*x['pago']/mx:.1f}%"></i></div></li>""" for x in L[:10])
    cards = []
    for x in L:
        nome = nome_bonito(x["nome"])
        secs = "".join(f"<li><span>{e(nome_unidade(u))}</span><b>{mi(v)}</b></li>" for u, v in x["un"])
        como = "".join(f"<li><span>{e(_como_pagou(n))}</span><b>{mi(v)}</b></li>" for n, v in x["nat"])
        obj = [o for o, _v in x.get("obj", []) if o]
        meses = sorted(x["mes"])
        per = f"{MESES_C[int(meses[0][5:])-1]} a {MESES_C[int(meses[-1][5:])-1]}" if len(meses) > 1 else MESES_C[int(meses[0][5:])-1]
        cards.append(f"""<article class="card-compra" id="e-{re.sub(r'\D', '', x['cnpj'])}">
<div class="cc-topo"><span class="selo">{e(x['tipo'])}</span><span class="muted small">CNPJ {e(x['cnpj'])}</span></div>
<p class="cc-obj">{e(nome)}</p>{_nome_oficial(x)}
<div><span class="cc-valor">{reais(x['pago'])}</span><br><span class="small muted">pagos em {ano}: {x['n']} pagamento{'s' if x['n'] != 1 else ''}, {per}</span></div>
<div class="subt">Secretaria que pagou</div><ol class="forn">{secs}</ol>
<div class="subt">Tipo de despesa</div><ol class="forn">{como}</ol>
{f'<details><summary>O que foi contratado / objeto</summary><ul class="small">{"".join(f"<li>{e(o)}</li>" for o in obj)}</ul></details>' if obj else ''}
</article>""")
    resumo_tipos = ", ".join(f"{n} {t.lower()}{'' if n == 1 else ''}" for t, n in tipos.most_common())
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Raio-X da Prefeitura</span>
<h1>Associações e entidades que receberam dinheiro público</h1>
<p>Entidades sem fins lucrativos (associações, fundações, institutos, organizações religiosas e outras) que <b>receberam pagamentos</b> da Prefeitura de Itanhaém em {ano}. Só valor efetivamente pago, sem empenho. Dados do <a href="{e(d['fonte'])}" target="_blank" rel="noopener">Portal de Dados Abertos da Prefeitura</a>, atualizados em {data_br(d['coletado_em'])}.</p></section>
<div class="tiles-p">
<div><b>{len(L)}</b><span>entidades receberam em {ano}</span></div>
<div><b>{mi(d['total'])}</b><span>pagos a elas no ano</span></div>
<div><b>{d['cnpjs_conferidos']}</b><span>CNPJs que receberam da Prefeitura foram conferidos</span></div>
</div>
<section class="graf"><h2>As 10 que mais receberam</h2><ol class="ranking">{rank}</ol></section>
<section class="graf"><h2>Todas as entidades</h2><p class="muted" style="margin:0 0 10px">{e(resumo_tipos)}. Da que mais recebeu para a que menos recebeu.</p>
<div class="grade-compras">{''.join(cards)}</div></section>
<section class="prose-p"><h2>Como achamos as entidades</h2>
<p>Muitas entidades não têm "associação" no nome. Por isso não procuramos pelo nome: pegamos <b>todos os CNPJs</b> que receberam pagamento da Prefeitura em {ano} e conferimos, no cadastro público da Receita Federal, a <b>natureza jurídica</b> de cada um. Ficam na lista as do grupo "entidades sem fins lucrativos" (associação privada, fundação privada, organização religiosa, organização social, serviço social autônomo e outras). Cartórios e condomínios ficam de fora.</p>
<p>Receber não quer dizer receber doação: a entidade pode ter recebido por <b>serviço prestado</b> (por exemplo, atendimento de saúde ou agente de estágio), por <b>convênio ou termo de parceria</b> ou como <b>subvenção</b>. O "tipo de despesa" de cada cartão mostra como a Prefeitura registrou o pagamento.</p>
<p><b>Câmara Municipal:</b> conferimos os pagamentos da Câmara enviados ao TCE-SP (janeiro a setembro de 2026). A única entidade sem fins lucrativos que recebeu da Câmara nesse período foi o CIEE (agente de integração de estágio), por serviço de intermediação de estagiários. A Câmara não fez repasse a associações.</p>
<p>Encontrou um erro? Avise pela <a href="https://github.com/radaritanhaem/radaritanhaem.github.io/issues" target="_blank" rel="noopener">aba Issues</a>.</p>
</section>"""
    return pagina(f"Associações que receberam da Prefeitura | {NOME}", corpo, "/prefeitura/entidades/",
                  f"Associações e entidades sem fins lucrativos que receberam pagamentos da Prefeitura de Itanhaém em {ano}.", ativo="/prefeitura/")

# ---------- Emendas parlamentares ----------
SIGLAS_AUTOR = {"COM. CULTURA": "Comissão de Cultura (Câmara dos Deputados)",
                "COM. DA SAUDE": "Comissão de Saúde (Câmara dos Deputados)",
                "COM. DE PREVI., ASSIS. SOCI, INFAN., ADOL. E FAMIL": "Comissão de Previdência, Assistência Social, Infância, Adolescência e Família (Câmara dos Deputados)",
                "COM. ASSUNTOS SOCIAIS": "Comissão de Assuntos Sociais (Senado)"}

def _autor(a):
    if a in SIGLAS_AUTOR:
        return SIGLAS_AUTOR[a]
    return nome_bonito(a) if a.isupper() else a

def _tipo_emenda(t):
    t = t.lower()
    if "comiss" in t: return "Emenda de comissão"
    if "bancada" in t: return "Emenda de bancada"
    if "especia" in t: return "Emenda individual (transferência especial, “emenda Pix”)"
    if "individual" in t: return "Emenda individual"
    return t.capitalize()

def _favorecido(f):
    n = f.upper()
    if "FUNDO MUNICIPAL DE SAUDE" in n: return "Fundo Municipal de Saúde (Prefeitura)"
    if "ASSISTENCIA SOCIAL" in n: return "Fundo Municipal de Assistência Social (Prefeitura)"
    if n.startswith("MUNICIPIO DE ITANHAEM"): return "Prefeitura de Itanhaém"
    return nome_bonito(f)

def _ler_emendas():
    p = os.path.join(RAIZ, "dados", "emendas.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None

def bloco_emendas_home():
    d = _ler_emendas()
    if not d:
        return ""
    fed = sum(i["valor"] for i in d["federal"]["itens"])
    return f"""<a class="bloco-fiscal prefeitura" href="/emendas/">
<span class="eyebrow">Emendas parlamentares</span><h2>Quanto os deputados mandaram para Itanhaém</h2>
<p>{mi(fed)} em emendas federais pagas em {d['exercicio']}, com o nome de cada deputado e senador, e as emendas estaduais indicadas para a cidade.</p>
<span class="ir">Ver as emendas →</span></a>"""

def pagina_emendas():
    d = _ler_emendas()
    if not d:
        return None
    ano, F = d["exercicio"], d["federal"]
    fed = sum(i["valor"] for i in F["itens"])
    autores = collections.defaultdict(lambda: {"v": 0, "areas": collections.Counter(), "tipos": set(), "fav": collections.Counter()})
    for i in F["itens"]:
        a = autores[i["autor"]]; a["v"] += i["valor"]; a["areas"][i["area"] or "Não informada"] += i["valor"]
        a["tipos"].add(_tipo_emenda(i["tipo"])); a["fav"][_favorecido(i["favorecido"])] += i["valor"]
    ordem = sorted(autores.items(), key=lambda kv: (-kv[1]["v"], kv[0]))
    mx = max([a["v"] for _k, a in ordem] or [1])
    rank = "".join(f"""<li><span class="linha-r"><span class="nm">{e(_autor(k))}<br><small class="muted">{e(', '.join(sorted(a['tipos'])))} · {e(', '.join(n for n, _v in a['areas'].most_common()))} · para {e(', '.join(n for n, _v in a['fav'].most_common()))}</small></span><span class="v">{mi(a['v'])}</span></span>
<div class="barra" data-tip="{e(_autor(k))}: {reais(a['v'])}"><i style="width:{100*a['v']/mx:.1f}%"></i></div></li>""" for k, a in ordem)
    areas = collections.Counter()
    for i in F["itens"]:
        areas[i["area"] or "Não informada"] += i["valor"]
    mxa = max(areas.values() or [1])
    rank_area = "".join(f"""<li><span class="linha-r"><span class="nm">{e(n)}</span><span class="v">{mi(v)}</span></span><div class="barra"><i style="width:{100*v/mxa:.1f}%"></i></div></li>""" for n, v in areas.most_common())
    hist = {a: v for a, v in F["por_ano"].items() if int(a) >= 2015}
    mxh = max(hist.values() or [1])
    barras_hist = "".join(f"""<div class="col" data-tip="{a}: {reais(v)}" tabindex="0"><span class="v">{mi(v).replace('R$ ','')}</span><i style="height:{max(2,100*v/mxh):.1f}%"></i><span class="m">{a[2:]}</span></div>""" for a, v in sorted(hist.items()))
    # estaduais
    E = d.get("estadual_indicadas") or {}
    est = E.get("itens") or []
    est_tot = sum(i["valor"] for i in est)
    est_aut = collections.defaultdict(list)
    for i in est:
        est_aut[i["autor"]].append(i)
    est_ord = sorted(est_aut.items(), key=lambda kv: (-sum(i["valor"] for i in kv[1]), kv[0]))
    lista_est = "".join(f"""<li><span class="linha-r"><span class="nm">{e(nome_bonito(k))}<br><small class="muted">{e('; '.join((re.sub(r'\b(Ubs|Usf|Upa|Sus|Caps)\b', lambda m: m.group(1).upper(), nome_bonito(i['objeto'])) if i['objeto'] else 'Transferência especial, direto para a Prefeitura') + ' (' + i['beneficiario'] + ', ' + mi(i['valor']) + ')' for i in v))}</small></span><span class="v">{mi(sum(i['valor'] for i in v))}</span></span></li>""" for k, v in est_ord)
    # recebido (TCE)
    R = d["recebido"]
    rec = collections.Counter(); rec_area = collections.Counter()
    for esf, _ap, area, v in R["por"]:
        rec[esf] += v; rec_area[(esf, area)] += v
    m_ult = MESES[max(R["meses_publicados"]) - 1]
    tab_rec = "".join(f"<tr><td>{e(esf)}</td><td>{e(area)}</td><td class=\"r\">{reais(v)}</td></tr>" for (esf, area), v in sorted(rec_area.items(), key=lambda kv: (kv[0][0] != 'União', -kv[1])))
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Emendas parlamentares</span>
<h1>Quanto os deputados mandaram para Itanhaém</h1>
<p><b>Emenda parlamentar</b> é uma parte do orçamento do governo federal ou do Estado que cada deputado ou senador escolhe para onde vai. Aqui você vê quanto chegou a Itanhaém em {ano}, de quem e para quê. Só dados oficiais, atualizados em {data_br(d['coletado_em'])}.</p></section>
<div class="tiles-p">
<div><b>{mi(fed)}</b><span>em emendas federais pagas a Itanhaém em {ano} (governo federal)</span></div>
<div><b>{mi(est_tot)}</b><span>em emendas estaduais indicadas para Itanhaém no orçamento de {ano} (Assembleia)</span></div>
<div><b>{mi(sum(rec.values()))}</b><span>registrados pela Prefeitura como emendas recebidas até {m_ult} (federal {mi(rec.get('União', 0))}, estadual {mi(rec.get('Estado', 0))})</span></div>
</div>
<section class="graf"><h2>Emendas federais: quem mandou em {ano}</h2>
<p class="muted" style="margin:0 0 10px">Deputados federais, senadores e comissões do Congresso. Valor efetivamente pago, segundo o governo federal.</p>
<ol class="ranking">{rank}</ol>
<p class="small muted">Fonte: <a href="{e(F['fonte'])}" target="_blank" rel="noopener">Portal da Transparência do governo federal (CGU)</a>.</p></section>
<section class="graf duas-col"><div><h2>Para qual área</h2><ol class="ranking">{rank_area}</ol></div>
<div><h2>Emendas federais por ano</h2><div class="colunas" role="img" aria-label="Emendas federais pagas a Itanhaém por ano">{barras_hist}</div>
<p class="small muted">Valor pago a Itanhaém (Prefeitura, fundos e entidades da cidade) em cada ano.</p></div></section>
{f'''<section class="graf"><h2>Emendas estaduais indicadas para {ano}</h2>
<p class="muted" style="margin:0 0 10px">Deputados estaduais que indicaram dinheiro do orçamento do Estado para Itanhaém em {ano}. <b>Indicar não quer dizer que já foi pago</b>: o pagamento depende do governo do Estado.</p>
<ol class="ranking">{lista_est}</ol>
<p class="small muted">Fonte: <a href="{e(E['fonte'])}" target="_blank" rel="noopener">lista oficial de emendas impositivas da Assembleia Legislativa (ALESP) ↗</a>.</p></section>''' if est else ''}
<section class="graf"><h2>O que a Prefeitura registrou como recebido</h2>
<p class="muted" style="margin:0 0 10px">Dinheiro de emendas que entrou nas contas da Prefeitura de janeiro a {m_ult} de {ano}, segundo as contas que ela envia ao Tribunal de Contas. Aqui não aparece o nome do parlamentar.</p>
<table class="t-comp"><thead><tr><th>Origem</th><th>Área</th><th class="r">Valor</th></tr></thead><tbody>{tab_rec}</tbody></table>
<p class="small muted">Fonte: <a href="{e(R['fonte'])}" target="_blank" rel="noopener">Tribunal de Contas do Estado (TCE-SP)</a>, receitas com código de emenda parlamentar.</p></section>
<section class="prose-p"><h2>Como ler</h2>
<p><b>Por que os números são diferentes?</b> O governo federal mostra a data em que pagou. A Prefeitura registra a entrada quando o dinheiro chega na conta do município, muitas vezes um a quatro meses depois, e também registra parcelas de emendas e convênios de anos anteriores. Por isso mostramos as duas fontes, cada uma com o seu link.</p>
<p><b>Emenda individual</b> é escolhida por um deputado ou senador. <b>Emenda de comissão</b> é escolhida por uma comissão do Congresso. <b>Transferência especial</b> (“emenda Pix”) cai direto na conta da Prefeitura, sem projeto definido antes.</p>
<p>Mostramos quanto cada parlamentar mandou, sem dizer quem é melhor ou pior. Uma emenda pode ter sido pedida por vereadores, pela Prefeitura ou por entidades; essa informação não aparece nas fontes oficiais.</p>
<p>Encontrou um erro? Avise pela <a href="https://github.com/radaritanhaem/radaritanhaem.github.io/issues" target="_blank" rel="noopener">aba Issues</a>.</p>
</section>"""
    return pagina(f"Emendas parlamentares | {NOME}", corpo, "/emendas/",
                  f"Quanto os deputados e senadores mandaram em emendas para Itanhaém em {ano}, de quem e para quê.", ativo="/emendas/")

# ---------- A Prefeitura na Justiça ----------
TIPOS_JUSTICA = [  # (trecho da natureza, nome simples, explicação)
    ("SENTENÇAS JUDICIAIS DE PEQUENO VALOR", "Dívidas judiciais de pequeno valor (RPV)", "condenações menores, pagas em até 60 dias"),
    ("4.6.90.91", "Precatórios", "condenações maiores, pagas por fila no Tribunal de Justiça"),
    ("DIVERSAS SENTENÇAS", "Outras sentenças", "outros pagamentos mandados pela Justiça"),
    ("DECISÃO JUDICIAL", "Remédios comprados por ordem da Justiça", "quando um morador ganha na Justiça o direito a um remédio"),
    ("SERVIÇOS JUDICIÁRIOS", "Custas, cartórios e serviços judiciais", "taxas de cartório, protesto e custas de processos"),
]
ORGAOS_JUSTICA = {"51.174.001/0001-93": "Tribunal de Justiça de SP (repassa aos credores dos precatórios)",
                  "03.773.524/0001-03": "Justiça do Trabalho, TRT-15 (dívidas trabalhistas)"}

def _tipo_justica(nat):
    for k, n, x in TIPOS_JUSTICA:
        if k in nat:
            return n, x
    return _como_pagou(nat), ""

def _justica():
    pd = os.path.join(RAIZ, "dados", "prefeitura_despesas.json")
    pp = os.path.join(RAIZ, "dados", "prefeitura_precatorios.json")
    d = json.load(open(pd, encoding="utf-8")) if os.path.exists(pd) else {}
    return d, d.get("justica"), (json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else None)

def bloco_justica():
    d, j, p = _justica()
    if not j:
        return ""
    fila = f" Ainda há {mi(p['serie'][-1]['valor'])} em precatórios vencidos na fila." if p else ""
    return f"""<a class="bloco-fiscal prefeitura" href="/prefeitura/justica/" style="margin-top:12px">
<span class="eyebrow">A Prefeitura na Justiça</span><h2>Quanto a Prefeitura pagou por decisões da Justiça</h2>
<p>{mi(j['tot'])} pagos em {d['exercicio']} por ordem judicial (precatórios, dívidas pequenas, remédios e custas).{fila}</p>
<span class="ir">Ver os detalhes →</span></a>"""

def pagina_justica():
    d, j, p = _justica()
    if not j:
        return None
    ano = d["exercicio"]
    tipos = collections.Counter()
    expl = {}
    for nat, v in j["nat"]:
        n, x = _tipo_justica(nat); tipos[n] += v; expl[n] = x
    mx = max(tipos.values())
    rank_tipos = "".join(f"""<li><span class="linha-r"><span class="nm">{e(n)}<br><small class="muted">{e(expl[n])}</small></span><span class="v">{mi(v)}</span></span>
<div class="barra" data-tip="{e(n)}: {reais(v)}"><i style="width:{100*v/mx:.1f}%"></i></div></li>""" for n, v in tipos.most_common())
    meses = sorted(j["mes"]); mxm = max(j["mes"].values())
    barras_mes = "".join(f"""<div class="col" data-tip="{MESES_C[int(m[5:])-1]}/{m[:4]}: {reais(j['mes'][m])}" tabindex="0">
<span class="v">{mi(j['mes'][m]).replace('R$ ','')}</span><i style="height:{max(2,100*j['mes'][m]/mxm):.1f}%"></i><span class="m">{MESES_C[int(m[5:])-1]}</span></div>""" for m in meses)
    quem = []
    for f, v in j["pj"][:12]:
        nm, doc = f.rsplit("|", 1)
        quem.append(f"<li><span>{e(ORGAOS_JUSTICA.get(doc, nome_bonito(nm)))}</span><b>{mi(v)}</b></li>")
    if j.get("pf"):
        quem.append(f"<li><span>Pessoas físicas (nomes não exibidos)</span><b>{mi(j['pf'])}</b></li>")
    secs = "".join(f"<li><span>{e(nome_unidade(u))}</span><b>{mi(v)}</b></li>" for u, v in j["un"])
    bloco_prec = ""
    if p:
        s = p["serie"]; mxp = max(x["valor"] for x in s)
        rot = lambda q: "Começo do ano" if "ANTERIOR" in q.upper() else re.sub(r"(?i)at[ée] o (\d)º quadrimestre", lambda m: {"1": "Até abril", "2": "Até agosto", "3": "Até dezembro"}[m.group(1)], q)
        barras_p = "".join(f"""<li><span class="linha-r"><span class="nm">{e(rot(x['quando']))}</span><span class="v">{mi(x['valor'])}</span></span>
<div class="barra"><i style="width:{100*x['valor']/mxp:.1f}%"></i></div></li>""" for x in s)
        dif = s[0]["valor"] - s[-1]["valor"]
        bloco_prec = f"""<section class="graf"><h2>Quanto ainda falta pagar em precatórios</h2>
<p class="muted" style="margin:0 0 10px">Precatórios vencidos e ainda não pagos pela Prefeitura, segundo o relatório oficial de dívida (Relatório de Gestão Fiscal) entregue ao Tesouro Nacional.{f' A fila diminuiu {mi(dif)} em {ano}.' if dif > 0 else ''}</p>
<ol class="ranking">{barras_p}</ol>
<p class="small muted">Fonte: <a href="{e(p['consulta'])}" target="_blank" rel="noopener">SICONFI / Tesouro Nacional, RGF Anexo 2</a>. Para ver cada precatório da fila, consulte a <a href="https://www.tjsp.jus.br/cac/scp/webRelPublicLstPagPrecatPendentes.aspx" target="_blank" rel="noopener">lista do Tribunal de Justiça de SP ↗</a> (entidade: Prefeitura de Itanhaém).</p></section>"""
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Raio-X da Prefeitura</span>
<h1>A Prefeitura na Justiça</h1>
<p>Quanto a Prefeitura de Itanhaém pagou em {ano} porque a <b>Justiça mandou</b>, e quanto ainda deve em precatórios. Só valor efetivamente pago. Dados do <a href="{e(d['fonte'])}" target="_blank" rel="noopener">Portal de Dados Abertos da Prefeitura</a> e do Tesouro Nacional, atualizados em {data_br(j.get('coletado_em') or d['coletado_em'])}.</p></section>
<div class="tiles-p">
<div><b>{mi(j['tot'])}</b><span>pagos em {ano} por decisão da Justiça</span></div>
<div><b>{j['n']}</b><span>pagamentos</span></div>
{f'<div><b>{mi(p["serie"][-1]["valor"])}</b><span>em precatórios vencidos ainda na fila</span></div>' if p else ''}
</div>
<section class="graf"><h2>Por que a Prefeitura pagou</h2><ol class="ranking">{rank_tipos}</ol></section>
<section class="graf"><h2>Quanto foi pago em cada mês</h2>
<div class="colunas" role="img" aria-label="Pago por decisão judicial em cada mês de {ano}">{barras_mes}</div></section>
<section class="graf duas-col"><div><h2>Quem recebeu</h2><ol class="forn">{''.join(quem)}</ol>
<p class="small muted">Os precatórios são depositados no Tribunal de Justiça, que paga cada credor. Por isso os nomes das pessoas não aparecem.</p></div>
<div><h2>Secretaria que pagou</h2><ol class="forn">{secs}</ol></div></section>
{bloco_prec}
<section class="prose-p"><h2>Como ler</h2>
<p><b>Precatório</b> é uma dívida que a Prefeitura perdeu na Justiça e não pode mais recorrer. Como o valor é alto, ela entra numa fila no Tribunal de Justiça e é paga aos poucos. <b>RPV</b> (requisição de pequeno valor) é uma condenação menor, que tem de ser paga em até 60 dias.</p>
<p>Somamos os pagamentos de {ano} registrados como sentenças judiciais, precatórios, RPV, remédios fornecidos por decisão judicial e serviços judiciários. Pagamentos de anos anteriores ("restos a pagar") não entram.</p>
<p><b>Por que não mostramos a lista de processos?</b> A consulta por nome no Tribunal de Justiça tem verificação contra robôs, e a maioria dos processos é de moradores e servidores. Mostrar essa lista exporia o nome de pessoas.</p>
<p>Encontrou um erro? Avise pela <a href="https://github.com/radaritanhaem/radaritanhaem.github.io/issues" target="_blank" rel="noopener">aba Issues</a>.</p>
</section>"""
    return pagina(f"A Prefeitura na Justiça | {NOME}", corpo, "/prefeitura/justica/",
                  f"Quanto a Prefeitura de Itanhaém pagou por decisões judiciais em {ano} e quanto deve em precatórios.", ativo="/prefeitura/")

def pagina_prefeitura():
    pd = os.path.join(RAIZ, "dados", "prefeitura_despesas.json")
    if not os.path.exists(pd):
        return None
    d = json.load(open(pd, encoding="utf-8"))
    secs = json.load(open(os.path.join(RAIZ, "dados", "prefeitura_secretarios.json"), encoding="utf-8"))
    pc = os.path.join(RAIZ, "dados", "prefeitura_conferencia.json")
    conf = json.load(open(pc, encoding="utf-8")) if os.path.exists(pc) else {}
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from prefeitura import casar
    ano, total = d["exercicio"], d["total"]
    meses = sorted(d["meses"])
    unidades = sorted(d["unidades"].items(), key=lambda kv: -kv[1]["tot"])
    maior = unidades[0]
    # meses
    mx = max(d["meses"].values())
    barras_mes = "".join(f"""<div class="col" data-tip="{MESES_C[int(m[5:])-1]}/{m[:4]}: {reais(d['meses'][m])}" tabindex="0">
<span class="v">{mi(d['meses'][m]).replace('R$ ','')}</span><i style="height:{max(2,100*d['meses'][m]/mx):.1f}%"></i><span class="m">{MESES_C[int(m[5:])-1]}</span></div>""" for m in meses)
    # ranking
    ranking = "".join(f"""<li><a href="#s-{slug(u)}"><span class="nm">{e(nome_unidade(u))}</span><span class="v">{mi(x['tot'])}</span></a>
<div class="barra" data-tip="{e(nome_unidade(u))}: {reais(x['tot'])} ({100*x['tot']/total:.1f}% do total)"><i style="width:{100*x['tot']/maior[1]['tot']:.1f}%"></i></div></li>""" for u, x in unidades)
    # cartões
    legenda = "".join(f'<span><i class="sw g{i+1}"></i>{n}</span>' for i, (_, n, _g) in enumerate(GRUPOS_PREF))
    cards = []
    for u, x in unidades:
        s = casar(u, secs)
        pessoa = (f'<b>{e(s["nome"])}</b><span class="muted">{e(s["cargo"])}{" · " + e(s["formacao"]) if s.get("formacao") else ""}</span>'
                  if s and s.get("nome") else '<b class="muted">Não informado no site da Prefeitura</b>')
        link = f' · <a href="{e(s["pagina"])}" target="_blank" rel="noopener">página oficial ↗</a>' if s else ""
        g = d["grupos"].get(u, {})
        comp = [(i, n, sum(g.get(k, 0) for k in ks)) for i, (_, n, ks) in enumerate(GRUPOS_PREF)]
        pilha = "".join(f'<i class="g{i+1}" style="width:{100*v/x["tot"]:.2f}%" data-tip="{n}: {reais(v)} ({100*v/x["tot"]:.0f}%)"></i>' for i, n, v in comp if v > 0)
        tabela = "".join(f'<tr><td><i class="sw g{i+1}"></i>{n}</td><td class="r">{reais(v)}</td><td class="r">{100*v/x["tot"]:.0f}%</td></tr>' for i, n, v in comp if v > 0)
        mxu = max(x["mes"].values())
        mini = "".join(f'<i style="height:{max(3,100*x["mes"].get(m,0)/mxu):.0f}%" data-tip="{MESES_C[int(m[5:])-1]}: {reais(x["mes"].get(m,0))}"></i>' for m in meses)
        forn = []
        for f, v in x["forn"]:
            if f == "PF":
                nomef = "Pessoas físicas (nomes não exibidos)"
            else:
                nm, doc = f.rsplit("|", 1)
                nomef = FORN_NOMES.get(doc, nm.title() if nm.isupper() else nm)
            forn.append(f"<li><span>{e(nomef)}</span><b>{mi(v)}</b></li>")
        npag = f"{x['n']:,}".replace(",", ".")
        cards.append(f"""<article class="card-sec" id="s-{slug(u)}">
<div class="cab-card"><h3>{e(nome_unidade(u))}</h3><div class="pessoa">{pessoa}</div></div>
<div class="nums"><div><b>{mi(x['tot'])}</b><span>pagos em {ano} ({100*x['tot']/total:.1f}% da Prefeitura)</span></div>
<div><b>{mi(x['tot']/len(meses))}</b><span>por mês, em média</span></div></div>
<div class="mini" aria-label="Pago por mês">{mini}</div><div class="mini-leg"><span>{MESES_C[int(meses[0][5:])-1]}</span><span>{MESES_C[int(meses[-1][5:])-1]}</span></div>
<div class="subt">Para onde vai</div><div class="pilha-sec">{pilha}</div>
<details><summary>Ver valores</summary><table class="t-comp">{tabela}</table></details>
<div class="subt">Quem mais recebeu</div><ol class="forn">{''.join(forn[:6])}</ol>
<p class="small muted" style="margin:0">{npag} pagamentos{link}</p></article>""")
    bate = [k for k, v in conf.items() if v.get("status") == "bate"]
    dif = [k for k, v in conf.items() if v.get("status") == "diferente"]
    falta = [k for k, v in conf.items() if v.get("status") != "bate" and v.get("status") != "diferente"]
    nm = lambda ks: ", ".join(MESES_C[int(k[5:])-1] for k in sorted(ks))
    conferencia = (f"Conferimos o total pago de cada mês com os dados que a Prefeitura manda ao Tribunal de Contas do Estado (TCE-SP): "
                   f"{'<b>bate centavo por centavo</b> em ' + nm(bate) if bate else ''}"
                   f"{'; <b>diferente</b> em ' + nm(dif) if dif else ''}"
                   f"{'. O TCE ainda não publicou ' + nm(falta) if falta else ''}.") if conf else ""
    gasto_pessoal = sum(d["grupos"][u].get("pessoal", 0) for u in d["grupos"])
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Raio-X da Prefeitura</span>
<h1>Para onde vai o dinheiro da Prefeitura</h1>
<p>Tudo o que a Prefeitura de Itanhaém pagou em {ano}, secretaria por secretaria, com o nome de quem comanda cada uma. Dados oficiais do <a href="{e(d['fonte'])}" target="_blank" rel="noopener">Portal de Dados Abertos da Prefeitura</a>, atualizados em {data_br(d['coletado_em'])}.</p></section>
<div class="tiles-p">
<div><b>{mi(total)}</b><span>pagos em {ano} até {d['filtro']['emissao_ate'][:5]}</span></div>
<div><b>{mi(total/len(meses))}</b><span>por mês, em média</span></div>
<div><b>{100*gasto_pessoal/total:.0f}%</b><span>vai para salários e encargos dos servidores</span></div>
<div><b>{100*maior[1]['tot']/total:.0f}%</b><span>fica com {e(nome_unidade(maior[0]))}, a maior secretaria</span></div>
</div>
{bloco_alertas('prefeitura')}
{bloco_compras()}
{bloco_entidades()}
{bloco_justica()}
<section class="graf"><h2>Quanto foi pago em cada mês</h2>
<div class="colunas" role="img" aria-label="Total pago por mês em {ano}">{barras_mes}</div>
<p class="small muted">Pela data do pagamento. Janeiro é baixo porque os pagamentos de despesas do ano anterior não entram nesta conta.</p></section>
<section class="graf"><h2>Quanto cada secretaria recebeu em {ano}</h2><ol class="ranking">{ranking}</ol></section>
<section class="graf"><h2>Secretaria por secretaria</h2>
<p class="muted" style="margin:0 0 10px">Toque numa barra para ver o valor.</p><div class="legenda-p">{legenda}</div>
<div class="grade-sec">{''.join(cards)}</div></section>
<section class="prose-p"><h2>Como funciona</h2>
<p>Usamos a consulta <b>Despesas Orçamentárias, despesa paga</b> do portal oficial da Prefeitura: cada pagamento de {ano}, com data, secretaria, tipo de gasto e quem recebeu. A soma ({reais(total)}) é igual ao total que o próprio portal mostra. São {d['linhas']:,} pagamentos.</p>
<p>{conferencia}</p>
<p><b>"Folha de pagamento dos servidores"</b> aparece quando a Prefeitura paga a si mesma para depois creditar os salários: é assim que o sistema registra a folha. <b>Pessoas físicas</b> que receberam pagamentos (prestadores, auxílios) não têm o nome exibido aqui.</p>
<p>Entram só os pagamentos de despesas criadas em {ano}. Contas de anos anteriores pagas agora ("restos a pagar") ficam de fora. Os secretários são os que aparecem nas páginas oficiais da Prefeitura; quando a página não informa, dizemos isso.</p>
</section>""".replace(f"{d['linhas']:,} pag", f"{d['linhas']:,}".replace(",", ".") + " pag")
    return pagina(f"Raio-X da Prefeitura | {NOME}", corpo, "/prefeitura/",
                  f"Quanto cada secretaria da Prefeitura de Itanhaém gastou em {ano} e quem comanda cada uma.", ativo="/prefeitura/")

# ---------- Raio-X do ITAPREV (previdência dos servidores) ----------
def _grupo_desp_ita(nat):
    if nat.startswith("3.1.90.01"): return "Aposentadorias"
    if nat.startswith("3.1.90.03"): return "Pensões"
    if re.match(r"3\.1\.9[01]\.(11|13|16)|3\.3\.90\.36 - ESTAGI", nat): return "Salários da equipe do instituto"
    if nat.startswith("3.3.90.86"): return "Compensação a outros regimes de previdência"
    if nat.startswith("3.3.90.47"): return "Impostos (PIS/PASEP)"
    return "Custos de funcionamento (aluguel, sistemas, consultorias…)"

def _grupo_rec_ita(cat):
    c = cat.upper()
    if "PARCELAMENTO" in c: return "Parcelamento de dívidas antigas da Prefeitura"
    if "PATRONAL" in c: return "Contribuição da Prefeitura e da Câmara (patronal)"
    if "SERVIDOR" in c: return "Contribuição descontada dos servidores"
    if "COMPENSA" in c: return "Compensação do INSS"
    return "Outras receitas"

def _colunas_duplas(meses, a, b, rot_a, rot_b):
    mx = max([a.get(m, 0) for m in meses] + [b.get(m, 0) for m in meses] + [1])
    cols = "".join(f"""<div class="col2" tabindex="0" data-tip="{MESES_C[int(m[5:])-1]}: {rot_a} {reais(a.get(m,0))} · {rot_b} {reais(b.get(m,0))}">
<div class="par"><i class="g1" style="height:{max(1,100*a.get(m,0)/mx):.1f}%"></i><i class="g2" style="height:{max(1,100*b.get(m,0)/mx):.1f}%"></i></div><span class="m">{MESES_C[int(m[5:])-1]}</span></div>""" for m in meses)
    return f'<div class="leg"><span><span class="dot g1"></span> {rot_a}</span><span><span class="dot g2"></span> {rot_b}</span></div><div class="colunas2">{cols}</div>'

def pagina_itaprev():
    pt, pd = os.path.join(RAIZ, "dados", "itaprev_tce.json"), os.path.join(RAIZ, "dados", "itaprev_despesas.json")
    if not (os.path.exists(pt) and os.path.exists(pd)):
        return None
    t, d = json.load(open(pt, encoding="utf-8")), json.load(open(pd, encoding="utf-8"))
    pf = os.path.join(RAIZ, "dados", "itaprev_folha.json")
    folha = json.load(open(pf, encoding="utf-8")) if os.path.exists(pf) else None
    pc = os.path.join(RAIZ, "dados", "itaprev_compras.json")
    compras = json.load(open(pc, encoding="utf-8")) if os.path.exists(pc) else None
    ano = d["exercicio"]
    mt = sorted(t["meses"])
    entrou = {m: t["meses"][m]["receita_total"] for m in mt}
    saiu = {m: t["meses"][m]["pago"] for m in mt}
    rep_pref = {m: t["meses"][m]["repasses"].get("Prefeitura", 0) for m in mt}
    rep_cam = {m: t["meses"][m]["repasses"].get("Câmara", 0) for m in mt}
    tot_e, tot_s = sum(entrou.values()), sum(saiu.values())
    # receitas por grupo
    rec = collections.Counter()
    for m in mt:
        for cat, v in t["meses"][m]["receitas"].items():
            rec[_grupo_rec_ita(cat)] += v
    # despesas por grupo (portal do instituto, ano inteiro)
    desp = collections.Counter()
    for nat, v in d["nat"]:
        desp[_grupo_desp_ita(nat)] += v
    # empresas (sem o próprio instituto e sem a Receita Federal)
    emp = collections.Counter()
    for k, v in d["forn"]:
        nome, cnpj, nat = k.split("|", 2)
        if cnpj in ("08.424.027/0001-13", "00.394.460/0058-87"):
            continue
        emp[(nome, cnpj, nat.split(" - ", 1)[-1].capitalize())] += v
    def barras(cnt, total):
        mx = max(cnt.values()) if cnt else 1
        return "".join(f"""<li><span class="linha-r"><span class="nm">{e(k)}</span><span class="v">{mi(v)} <small>({100*v/total:.0f}%)</small></span></span>
<div class="barra"><i style="width:{100*v/mx:.1f}%"></i></div></li>""" for k, v in cnt.most_common())
    plano_fin = next((v for k, v in d.get("un", []) if "FINANCEIRO" in k), 0)
    plano_prev = next((v for k, v in d.get("un", []) if "PREVIDENCI" in k), 0)
    ben = desp["Aposentadorias"] + desp["Pensões"]
    adm = desp["Salários da equipe do instituto"] + desp["Custos de funcionamento (aluguel, sistemas, consultorias…)"]
    m_ini, m_fim = MESES[int(mt[0][5:]) - 1], MESES[int(mt[-1][5:]) - 1]
    # quem recebe (folha do instituto)
    bloco_folha = ""
    if folha:
        g = folha["grupos"]
        cards = "".join(f"""<div><b>{str(f"{x['pessoas']:,}").replace(",", ".")}</b><span>{e(x['nome'])}<br>média de {reais(x['media_bruto'])} por mês</span></div>"""
                        for x in g)
        faixas = folha["faixas"]; mxf = max(f["n"] for f in faixas) or 1
        fx = "".join(f"""<li><span class="linha-r"><span class="nm">{e(f['nome'])}</span><span class="v">{f['n']} pessoas</span></span><div class="barra"><i style="width:{100*f['n']/mxf:.1f}%"></i></div></li>""" for f in faixas)
        maiores = "".join(f"<tr><td>{e(x['tipo'])}</td><td class='r'>{reais(x['bruto'])}</td></tr>" for x in folha["maiores"][:10])
        equipe = "".join(f"<tr><td>{e(x['funcao'])}</td><td class='r'>{x['pessoas']}</td><td class='r'>{reais(x['media_bruto'])}</td></tr>" for x in folha["equipe"])
        bloco_folha = f"""<section class="graf"><h2>Quem recebe do instituto</h2>
<p class="muted" style="margin:0">Folha de {e(folha['mes'].lower())} de {folha['exercicio']}. Sem nomes: só o tipo de benefício ou o cargo.</p>
<div class="tiles-p">{cards}</div>
<div class="duas-col"><div><h3 class="sub3">Valor das aposentadorias e pensões</h3><ol class="ranking">{fx}</ol></div>
<div><h3 class="sub3">Os 10 maiores benefícios do mês</h3><div class="tscroll"><table class="t"><thead><tr><th>Tipo</th><th class="r">Valor bruto</th></tr></thead><tbody>{maiores}</tbody></table></div></div></div>
{f'<h3 class="sub3">A equipe do instituto</h3><div class="tscroll"><table class="t"><thead><tr><th>Cargo</th><th class="r">Pessoas</th><th class="r">Média por mês</th></tr></thead><tbody>{equipe}</tbody></table></div>' if equipe else ''}
</section>"""
    bloco_compras = ""
    if compras and compras["lista"]:
        L = sorted(compras["lista"], key=lambda c: c["data"], reverse=True)
        itens = "".join(f"""<article class="card-compra"><div class="cc-topo"><b class="cc-valor">{reais(c['homologado'])}</b><span class="tag">{e(c['modalidade'])}</span></div>
<p class="cc-obj">{e(c['objeto'])}{'…' if len(c['objeto']) >= 88 else ''}</p><p class="small muted" style="margin:0">{c['data'][8:10]}/{c['data'][5:7]}/{c['data'][:4]} · nº {e(c['numero'])} · processo {e(c['processo'])}</p>
<p class="small" style="margin:0"><b>{reais(c['pago'])}</b> já pagos</p></article>""" for c in L)
        bloco_compras = f"""<section class="graf"><h2>Compras e licitações do instituto</h2>
<p class="muted" style="margin:0">{len(L)} compras homologadas em {compras['exercicio']}, somando {reais(sum(c['homologado'] for c in L))}.</p>
<div class="grade-compras">{itens}</div></section>"""
    elif compras is not None:
        bloco_compras = f"""<section class="graf"><h2>Compras e licitações do instituto</h2><p class="muted">O portal do instituto não registra compras homologadas em {compras['exercicio']} até agora.</p></section>"""
    tabela_emp = "".join(f"<tr><td>{e(n.title() if n.isupper() else n)}<div class='small muted'>{e(nat)}</div></td><td class='r'>{reais(v)}</td></tr>" for (n, c, nat), v in emp.most_common(12))
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Raio-X da Previdência</span>
<h1>Para onde vai o dinheiro da aposentadoria dos servidores</h1>
<p>O <b>ITAPREV</b> (Itanhaém Prev) é o instituto que paga as aposentadorias e pensões dos servidores municipais. Ele recebe contribuições dos servidores e da Prefeitura e da Câmara. Dados oficiais do <a href="https://transparenciaonline.gcaspp.com/home" target="_blank" rel="noopener">Portal da Transparência do instituto</a> e do <a href="https://transparencia.tce.sp.gov.br" target="_blank" rel="noopener">Tribunal de Contas (TCE-SP)</a>. Pagamentos do instituto atualizados em {data_br(d['coletado_em'])}.</p></section>
{bloco_alertas('itaprev')}
<div class="tiles-p">
<div><b>{mi(d['total'])}</b><span>pagos pelo instituto em {ano}</span></div>
<div><b>{100*ben/d['total']:.0f}%</b><span>foram para aposentadorias e pensões</span></div>
<div><b>{mi(adm)}</b><span>custo para o instituto funcionar (equipe, aluguel, sistemas, consultorias)</span></div>
<div><b>{mi(tot_e - tot_s)}</b><span>sobrou de {m_ini} a {m_fim} (entrou {mi(tot_e)}, saiu {mi(tot_s)})</span></div>
</div>
<section class="graf"><h2>Entra x sai, mês a mês</h2>{_colunas_duplas(mt, entrou, saiu, "entrou", "saiu")}
<p class="small muted">Dados do Tribunal de Contas, que publica com alguns meses de atraso. Em janeiro quase nada saiu porque a folha de dezembro de {ano-1} entra nas contas do ano anterior.</p></section>
<div class="duas-col">
<section class="graf"><h2>De onde vem o dinheiro</h2><ol class="ranking">{barras(rec, sum(rec.values()))}</ol>
<p class="small muted">"Parcelamento de dívidas antigas" são prestações de contribuições que a Prefeitura deixou de pagar no passado e negociou para pagar em parcelas.</p></section>
<section class="graf"><h2>Para onde vai</h2><ol class="ranking">{barras(desp, sum(desp.values()))}</ol></section>
</div>
<section class="graf"><h2>A Prefeitura está repassando em dia?</h2>
{_colunas_duplas(mt, rep_pref, rep_cam, "Prefeitura pagou ao instituto", "Câmara pagou ao instituto")}
<p class="small muted">Pagamentos feitos pela Prefeitura e pela Câmara ao instituto em cada mês (contribuição patronal e parcelamentos), segundo o Tribunal de Contas. Meses muito abaixo da média, seguidos de meses muito acima, costumam indicar pagamento atrasado e depois acertado. A contribuição descontada do salário dos servidores entra por outro caminho e não aparece neste gráfico.</p></section>
{bloco_folha}
<section class="graf"><h2>Com quem o instituto gasta</h2>
<p class="muted" style="margin:0">Empresas que receberam do instituto em {ano} (sem contar as aposentadorias e pensões).</p>
<div class="tscroll"><table class="t"><thead><tr><th>Empresa e serviço</th><th class="r">Pago em {ano}</th></tr></thead><tbody>{tabela_emp}</tbody></table></div></section>
{bloco_compras}
<section class="prose-p"><h2>Como ler</h2>
<p>O instituto tem dois "caixas": o <b>plano financeiro</b>, dos servidores mais antigos, que paga {mi(plano_fin)} em {ano} e depende das contribuições do mês e de aportes da Prefeitura; e o <b>plano previdenciário</b>, dos mais novos, que paga {mi(plano_prev)} e deve guardar dinheiro aplicado para o futuro.</p>
<p>Os valores vêm de duas fontes oficiais que conferimos entre si: o total pago em cada mês no portal do instituto é igual ao que ele informa ao Tribunal de Contas.</p>
<p>O instituto é alvo da <a href="/noticia/mp-deflagra-operacao-buraco-negro">Operação Buraco Negro</a>, do Ministério Público, que investiga desvios de recursos da previdência. Esta página mostra só os números oficiais e não faz acusações.</p></section>"""
    return pagina(f"Raio-X da Previdência (ITAPREV) | {NOME}", corpo, "/itaprev/",
                  f"Quanto entra e sai do ITAPREV, o instituto de previdência dos servidores de Itanhaém, em {ano}.", ativo="/itaprev/")

GRUPO_MOD = lambda m: "Concorrência" if m.startswith("Concorr") else m

def norm_busca(s):
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()

def pagina_compras():
    pc = os.path.join(RAIZ, "dados", "prefeitura_compras.json")
    if not os.path.exists(pc):
        return None
    d = json.load(open(pc, encoding="utf-8"))
    pd = os.path.join(RAIZ, "dados", "prefeitura_despesas.json")
    procs = json.load(open(pd, encoding="utf-8")).get("processos", {}) if os.path.exists(pd) else {}
    L = sorted(d["lista"], key=lambda c: (c["data"], c["homologado"]), reverse=True)
    tot = sum(c["homologado"] for c in L); pago = sum(c["pago"] for c in L)
    sem_lic = [c for c in L if c["modalidade"] in ("Dispensa", "Inexigibilidade")]
    mods = collections.Counter(GRUPO_MOD(c["modalidade"]) for c in L)
    def data_c(iso):
        return f"{int(iso[8:10])} {MESES_C[int(iso[5:7])-1]} {iso[:4]}" if iso else ""
    def cartao_c(i, c):
        p = procs.get(c["processo_id"], {})
        pct = 100 * c["pago"] / c["homologado"] if c["homologado"] else 0
        forn = []
        for f, v in p.get("forn", [])[:3]:
            nm, doc = f.rsplit("|", 1)
            forn.append(f"<li><span>{e(nm.title() if nm.isupper() else nm)}</span><b>{reais(v)}</b></li>")
        if p.get("pf"):
            forn.append(f"<li><span>Pessoas físicas (nomes não exibidos)</span><b>{reais(p['pf'])}</b></li>")
        un = nome_unidade(p["un"][0][0]) if p.get("un") else ""
        texto = norm_busca(f"{c['objeto']} {c['justificativa']} {un} {' '.join(f for f, _ in p.get('forn', []))} {c['processo']} {c['numero']}")
        extra = f" · {c['itens']} itens" if c["itens"] > 1 else ""
        sec = f" · <b>{e(un)}</b>" if un else ""
        reticencias = "…" if len(c["objeto"]) >= 88 else ""
        quem = f'<div class="subt">Quem recebeu</div><ol class="forn">{"".join(forn)}</ol>' if forn else ""
        just = f'<details><summary>Justificativa</summary><p class="small">{e(c["justificativa"])}</p></details>' if c["justificativa"] else ""
        return f"""<article class="card-compra" id="c-{i}" data-mod="{e(GRUPO_MOD(c['modalidade']))}" data-texto="{e(texto)}">
<div class="cc-topo"><b class="cc-valor">{reais(c['homologado'])}</b><span class="tag">{e(c['modalidade'])}</span></div>
<p class="cc-obj">{e(c['objeto'])}{reticencias}</p>
<p class="small muted" style="margin:0">{data_c(c['data'])} · nº {e(c['numero'])} · processo {e(c['processo'])}{extra}{sec}</p>
<div class="cc-barra" data-tip="{reais(c['pago'])} pagos de {reais(c['homologado'])}"><i style="width:{min(100, pct):.1f}%"></i></div>
<p class="small" style="margin:0"><b>{reais(c['pago'])}</b> já pagos ({pct:.0f}%)</p>
{quem}
{just}
</article>"""
    maiores = sorted(range(len(L)), key=lambda i: -L[i]["homologado"])[:10]
    mx = L[maiores[0]]["homologado"] if L else 1
    rank = "".join(f"""<li><a href="#c-{i}"><span class="nm">{e(L[i]['objeto'][:70])}{'…' if len(L[i]['objeto']) > 70 else ''}</span><span class="v">{mi(L[i]['homologado'])}</span></a>
<div class="barra"><i style="width:{100*L[i]['homologado']/mx:.1f}%"></i></div></li>""" for i in maiores)
    chips = '<button type="button" class="chip" data-fmod="" aria-pressed="true">Todas</button>' + "".join(
        f'<button type="button" class="chip" data-fmod="{e(m)}" aria-pressed="false">{e(m)} ({n})</button>' for m, n in mods.most_common())
    v_sem = mi(sum(c["homologado"] for c in sem_lic))
    corpo = f"""<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Raio-X da Prefeitura</span>
<h1>O que a Prefeitura está comprando</h1>
<p>Todas as compras e contratações homologadas em {d['exercicio']}, com o valor fechado e quanto já foi pago a cada empresa. Dados oficiais do <a href="{e(d['fonte'])}" target="_blank" rel="noopener">Portal de Dados Abertos da Prefeitura</a>, atualizados em {data_br(d['coletado_em'])}. <a href="/prefeitura/">← Voltar ao Raio-X da Prefeitura</a></p></section>
<div class="tiles-p">
<div><b>{len(L)}</b><span>compras homologadas em {d['exercicio']}</span></div>
<div><b>{mi(tot)}</b><span>valor total fechado</span></div>
<div><b>{mi(pago)}</b><span>já pagos ({100*pago/tot:.0f}%)</span></div>
<div><b>{len(sem_lic)}</b><span>sem licitação comum (dispensa ou inexigibilidade), {v_sem}</span></div>
</div>
<section class="graf"><h2>As 10 maiores compras do ano</h2><ol class="ranking">{rank}</ol></section>
<section class="graf"><h2>Todas as compras</h2>
<div class="busca"><input id="q-compra" type="search" placeholder="Buscar: medicamento, uniforme, asfalto, nome da empresa…" autocomplete="off" aria-label="Buscar compra"></div>
<div class="chips">{chips}</div>
<p class="small muted" id="n-compra" style="margin:0"></p>
<div class="grade-compras" id="lista-compras">{''.join(cartao_c(i, c) for i, c in enumerate(L))}</div>
<button type="button" class="btn-mais" id="mais-compras">Mostrar mais</button></section>
<section class="prose-p"><h2>Como ler</h2>
<p><b>Valor fechado (homologado)</b> é o valor final da licitação ou contratação, que pode ser gasto ao longo de meses ou anos. <b>Já pago</b> é o que de fato saiu do caixa até agora. Muitas compras são "registro de preços": a Prefeitura só paga o que usar.</p>
<p><b>Quem recebeu</b> vem dos pagamentos da Prefeitura ligados ao mesmo número de processo. Aparece o nome das empresas (CNPJ é público); pagamentos a pessoas físicas não têm o nome exibido.</p>
<p><b>Dispensa e inexigibilidade</b> são permitidas pela Lei 14.133/2021 em casos previstos (valor baixo, emergência, fornecedor único, artistas). Mesmo assim precisam ser publicadas e justificadas.</p>
<p>O próprio portal da Prefeitura corta a descrição das compras em cerca de 90 letras; por isso alguns textos terminam com "…".</p></section>"""
    return pagina(f"O que a Prefeitura está comprando | {NOME}", corpo, "/prefeitura/compras/",
                  f"{len(L)} compras homologadas pela Prefeitura de Itanhaém em {d['exercicio']}, com valores e empresas que receberam.", ativo="/prefeitura/")

def bloco_itaprev_home():
    pd = os.path.join(RAIZ, "dados", "itaprev_despesas.json")
    if not os.path.exists(pd):
        return ""
    d = json.load(open(pd, encoding="utf-8"))
    pf = os.path.join(RAIZ, "dados", "itaprev_folha.json")
    f = json.load(open(pf, encoding="utf-8")) if os.path.exists(pf) else None
    ben = sum(g["pessoas"] for g in f["grupos"] if g["nome"] in ("Aposentados", "Pensionistas")) if f else None
    nums = f"""<div class="numeros"><div><b>{mi(d['total'])}</b><span>pagos pelo instituto em {d['exercicio']}</span></div>
  {f'<div><b>{ben:,}</b><span>aposentados e pensionistas</span></div>'.replace(",", ".") if ben else ''}
  {f'<div><b>{reais(f["mediana"])}</b><span>metade recebe até esse valor</span></div>' if f else ''}</div>"""
    return f"""<a class="bloco-fiscal itaprev" href="/itaprev/">
  <span class="eyebrow">Raio-X da Previdência</span><h2>Para onde vai o dinheiro da aposentadoria dos servidores</h2>
  {nums}
  <span class="ir">Abrir o Raio-X da Previdência →</span></a>"""

def home(itens):
    nots = [m for m in itens if m["pasta"] == "noticias"]
    destaque, lateral, resto = nots[0], nots[1:5], nots[5:17]
    c = resumo_camara()
    fmt = lambda n: f"{n:,.0f}".replace(",", ".")
    camara = ""
    if c:
        camara = f"""<a class="bloco-fiscal camara" href="/camara/">
  <span class="eyebrow">Raio-X da Câmara</span><h2>O que cada vereador faz, quanto ganha e quem falta</h2>
  <div class="numeros"><div><b>{fmt(c['props'])}</b><span>propostas dos vereadores desde 2025</span></div>
  <div><b>R$ {fmt(c['salario'])}</b><span>salário de cada um dos {c['cadeiras']} vereadores</span></div>
  <div><b>{c['lic']}</b><span>licitações da Câmara desde 2025</span></div></div>
  <span class="ir">Abrir o Raio-X da Câmara →</span></a>"""
    pd = os.path.join(RAIZ, "dados", "prefeitura_despesas.json")
    nums_pref = '<p>Gastos pagos por secretaria, mês a mês, com dados oficiais do portal da Prefeitura e do Tribunal de Contas.</p>'
    if os.path.exists(pd):
        dp = json.load(open(pd, encoding="utf-8"))
        top = max(dp["unidades"].items(), key=lambda kv: kv[1]["tot"])
        nums_pref = f"""<div class="numeros"><div><b>{mi(dp['total'])}</b><span>pagos pela Prefeitura em {dp['exercicio']}</span></div>
  <div><b>{len(dp['unidades'])}</b><span>secretarias e órgãos, cada um com seu secretário</span></div>
  <div><b>{100*top[1]['tot']/dp['total']:.0f}%</b><span>vai para {e(nome_unidade(top[0]))}</span></div></div>"""
    prefeitura = f"""<a class="bloco-fiscal prefeitura" href="/prefeitura/">
  <span class="eyebrow">Raio-X da Prefeitura</span><h2>Quanto cada secretaria gasta e quem comanda cada uma</h2>
  {nums_pref}
  <span class="ir">Abrir o Raio-X da Prefeitura →</span></a>"""
    cats = sorted({(m["cat"], m["cat_slug"]) for m in nots})
    chips = "".join(f'<a class="chip" href="/noticias/{s}">{e(n)}</a>' for n, s in cats)
    outros = [m for m in itens if m["pasta"] in ("edicoes", "podcasts", "videos")][:4]
    corpo = f"""<h1 class="sr">{NOME}: notícias e fiscalização de Itanhaém</h1>
<section class="manchetes">{cartao(destaque, grande=True)}<div class="lateral">{''.join(cartao(m) for m in lateral)}</div></section>
<section class="fiscal">{camara}{prefeitura}{bloco_itaprev_home()}{bloco_emendas_home()}</section>
<section><div class="cab-secao"><h2>Últimas notícias</h2><a href="/noticias">Ver todas →</a></div>
<div class="chips">{chips}</div>
<div class="grade">{''.join(cartao(m) for m in resto)}</div></section>
{f'<section><div class="cab-secao"><h2>Documentos, vídeos e podcasts</h2></div><div class="grade">{"".join(cartao(m) for m in outros)}</div></section>' if outros else ''}"""
    return pagina(f"{NOME} | Notícias e fiscalização de Itanhaém-SP", corpo, "/index",
                  "Notícias de Itanhaém e o Raio-X da Câmara e da Prefeitura, com dados oficiais.", destaque.get("capa", ""), "/")

def rss(itens):
    its = "".join(f"""<item><title>{e(m['titulo'])}</title><link>{URL}{m['url']}</link><guid>{URL}{m['url']}</guid>
<pubDate>{dt.datetime.fromisoformat(m['data']).strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate><description>{e(m.get('subtitulo') or m.get('resumo') or '')}</description></item>"""
                  for m in itens if m["pasta"] == "noticias")
    return f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{NOME}</title><link>{URL}/</link>
<description>Notícias e fiscalização de Itanhaém-SP</description><language>pt-BR</language>{its}</channel></rss>"""

def sitemap(caminhos):
    return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + \
        "".join(f"<url><loc>{URL}{c}</loc></url>" for c in caminhos) + "</urlset>"

def gravar(rel, txt):
    p = os.path.join(SITE, *rel.strip("/").split("/"))
    os.makedirs(longo(os.path.dirname(p)), exist_ok=True)
    with open(longo(p), "w", encoding="utf-8") as f:
        f.write(txt)

def main():
    itens = carregar()
    caminhos = ["/", "/camara/", "/prefeitura/", "/noticias"]
    for m in itens:
        gravar(m["url"] + ".html", pagina_item(m, itens)); caminhos.append(m["url"])
    nots = [m for m in itens if m["pasta"] == "noticias"]
    cats = sorted({(m["cat"], m["cat_slug"]) for m in nots})
    chips = '<div class="chips">' + "".join(f'<a class="chip" href="/noticias/{s}">{e(n)}</a>' for n, s in cats) + "</div>"
    gravar("noticias.html", pagina_lista("Notícias", f"Todas as {len(nots)} notícias, da mais recente para a mais antiga.", nots, "/noticias", "/noticias", chips))
    for n, s in cats:
        lst = [m for m in nots if m["cat_slug"] == s]
        gravar(f"noticias/{s}.html", pagina_lista(n, f"{len(lst)} notícias.", lst, f"/noticias/{s}", "/noticias", chips)); caminhos.append(f"/noticias/{s}")
    for pasta, (rota, um, lista, pag) in TIPOS.items():
        if pasta == "noticias":
            continue
        lst = [m for m in itens if m["pasta"] == pasta]
        gravar(f"{pag}.html", pagina_lista(lista, "", lst, f"/{pag}", f"/{pag}")); caminhos.append(f"/{pag}")
    gravar("index.html", home(itens))
    ita = pagina_itaprev()
    if ita:
        gravar("itaprev/index.html", ita); caminhos.append("/itaprev/")
    comp = pagina_compras()
    if comp:
        gravar("prefeitura/compras/index.html", comp); caminhos.append("/prefeitura/compras/")
    alertas_na_camara()
    apoiadores_na_camara()
    gravar("apoie/index.html", pagina_apoie()); caminhos.append("/apoie")
    em = pagina_emendas()
    if em:
        gravar("emendas/index.html", em); caminhos.append("/emendas/")
    jus = pagina_justica()
    if jus:
        gravar("prefeitura/justica/index.html", jus); caminhos.append("/prefeitura/justica/")
    ent = pagina_entidades()
    if ent:
        gravar("prefeitura/entidades/index.html", ent); caminhos.append("/prefeitura/entidades/")
    pref = pagina_prefeitura()
    if pref:
        gravar("prefeitura/index.html", pref)
    else:  # sem dados da Prefeitura ainda
        gravar("prefeitura/index.html", pagina(f"Raio-X da Prefeitura | {NOME}", """<section class="cab-lista"><span class="eyebrow" style="color:var(--accent)">Em construção</span>
<h1>Raio-X da Prefeitura</h1><p>Em breve: quanto cada secretaria da Prefeitura de Itanhaém gasta por mês, quanto já gastou no ano e quem é o secretário de cada pasta, com dados oficiais.</p>
<p>Enquanto isso, veja o <a href="/camara/">Raio-X da Câmara</a>.</p></section>""", "/prefeitura/", ativo="/prefeitura/"))
    gravar("404.html", pagina(f"Página não encontrada | {NOME}", '<section class="cab-lista"><h1>Página não encontrada</h1><p>O endereço pode ter mudado. <a href="/noticias">Veja todas as notícias</a> ou volte para a <a href="/">página inicial</a>.</p></section>', "/404"))
    gravar("rss.xml", rss(itens)); gravar("sitemap.xml", sitemap(caminhos))
    gravar("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    print(f"site gerado: {len(itens)} publicações, {len(cats)} categorias, {len(caminhos)} páginas no sitemap")

if __name__ == "__main__":
    main()
