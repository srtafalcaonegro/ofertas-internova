"""Gera uma página para cada oferta (oferta/<nome>/index.html) com o gráfico de preço dos últimos 30 dias.

Roda depois do robô (atualizar_ofertas.py). Lê ofertas.json e dados/historico.json, apaga a pasta
oferta/ inteira e cria de novo só com as ofertas de agora. Também:
- mantém por 30 dias a página das ofertas que acabaram, com sugestões parecidas (noindex);
- gera páginas fixas de categoria em categoria/<slug>/ e o índice categoria/;
- grava em ofertas.json o campo "pg" (endereço da página) para os cartões da página principal;
- reescreve o sitemap.xml com a página principal e todas as páginas de produto.
Sem chave nem segredo: tudo vem de arquivos do próprio repo.
"""
import html
import json
import re
import shutil
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

from topo import HEAD, INSTA, MENU, TOPO, foto

RAIZ = Path(__file__).resolve().parent.parent
SITE = "https://ofertas.internova.com.br/"
PASTA = RAIZ / "oferta"
DIAS = 30
DIAS_ENCERRADA = 30  # quanto tempo a página de uma oferta que acabou fica no ar (com sugestões)
CATS = [  # categorias com página fixa em /categoria/<slug>/ (não somem quando as ofertas mudam)
    ("Beleza", "beleza", "Maquiagem, perfume, skincare e cuidados com o cabelo com desconto de verdade."),
    ("Casa", "casa", "Organização, decoração, cama, mesa e banho com preço abaixo do normal."),
    ("Cozinha", "cozinha", "Panelas, utensílios, eletroportáteis e acessórios de cozinha em oferta."),
    ("Moda", "moda", "Roupas, calçados, bolsas e acessórios com desconto conferido."),
    ("Esporte", "esporte", "Tênis, roupas de treino, suplementos e equipamentos de academia em promoção."),
    ("Eletrônicos", "eletronicos", "Fones, caixas de som, relógios, carregadores e eletrônicos com desconto."),
    ("Informática", "informatica", "Notebooks, periféricos, armazenamento e acessórios de informática em oferta."),
    ("Brinquedos", "brinquedos", "Brinquedos, jogos e presentes para crianças com preço abaixo do normal."),
    ("Bebê", "bebe", "Fraldas, carrinhos, mamadeiras e itens de bebê em promoção."),
    ("Ferramentas", "ferramentas", "Ferramentas, furadeiras, kits e itens para reforma em oferta."),
]
SLUG = {c: s for c, s, _ in CATS}

# Fundo do topo de cada categoria: fotos profissionais do Unsplash (licença grátis, uso comercial liberado).
# (id da foto, enquadramento). Mais de uma foto = lado a lado; a marcada com "cel" só aparece no celular (grade 2x2).
UNSPLASH = "https://images.unsplash.com/"
TEMAS = {
    "beleza": [("photo-1615634260167-c8cdede054de", "center 60%"), ("photo-1631730359585-38a4935cbec4", "center"),
               ("photo-1617422275563-4cf1103e7d60", "center"), ("photo-1522337956741-4b9ce9700652", "left center", "cel")],
    "casa": [("photo-1698933787134-af2d451985c7", "center")],
    "cozinha": [("photo-1584990347163-2b86b71390d6", "center")],
    "moda": [("photo-1490114538077-0a7f8cb49891", "center")],
    "esporte": [("photo-1591311630200-ffa9120a540f", "center")],
    "eletronicos": [("photo-1559743340-53fc2a036984", "center")],
    "informatica": [("photo-1542315192-1f61a1792f33", "center")],
    "brinquedos": [("photo-1596461404969-9ae70f2830c1", "center")],
    "bebe": [("photo-1766918780914-e19d9de76d85", "center")],
    "ferramentas": [("photo-1683115099413-5b7d85c2950c", "center")],
    "automotivo": [("photo-1444947295498-07f60c19a4ff", "center 60%")],
}


# Ruru, a mascote, em pé ao lado do painel do topo (recorte com fundo transparente em img/ruru/).
RURU = {"beleza": "beleza", "casa": "casa", "moda": "moda", "esporte": "esporte", "eletronicos": "eletronicos",
        "informatica": "eletronicos", "brinquedos": "games", "bebe": "bebe", "cozinha": "eletrodomesticos",
        "automotivo": "auto"}


def ruru_tema(slug, raiz):
    n = RURU.get(slug)
    return (f'<img class="ruru" src="{raiz}img/ruru/ruru-{n}.webp" alt="" width="480" height="640" decoding="async">'
            if n else "")


def fotos_tema(slug):
    fotos = TEMAS.get(slug)
    if not fotos:
        return ""
    larg = 1600 if len(fotos) == 1 else 900
    cel = any(len(f) > 2 for f in fotos)
    itens = "".join(
        f'<i class="{"so-cel" if len(f) > 2 else ""}" style="background-image:url({UNSPLASH}{f[0]}?auto=format&amp;fit=crop&amp;w={larg}&amp;q=70);background-position:{f[1]}"></i>'
        for f in fotos)
    return f'<div class="fotos{" quatro" if cel else ""}" aria-hidden="true">{itens}</div>'

ESTADO = RAIZ / "dados" / "paginas.json"  # lembra as páginas de agora, para saber quais ofertas acabaram


def esc(t):
    return html.escape(str(t if t is not None else ""), quote=True)


def brl(v):
    s = f"{float(v):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def nome_da_pagina(o):
    t = unicodedata.normalize("NFKD", (o.get("t") or "oferta").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    palavras = re.findall(r"[a-z0-9]+", t)
    base = ""
    for p in palavras:
        if len(base) + len(p) + 1 > 60:
            break
        base = f"{base}-{p}" if base else p
    num = re.sub(r"\D", "", o.get("id") or "")
    return f"{base or 'oferta'}-{num}"[:90]


def dd_mm(iso):
    return f"{iso[8:10]}/{iso[5:7]}"


def grafico(dias, costume, hoje_preco):
    """SVG do preço diário (últimos 30 dias). dias = [(AAAA-MM-DD, preço)] em ordem."""
    if len(dias) < 2:
        desde = dd_mm(dias[0][0]) if dias else "hoje"
        return (f'<p class="sem-grafico">Começamos a acompanhar este preço em {desde}. '
                'O gráfico aparece a partir do segundo dia.</p>')
    L, A, ml, mr, mt, mb = 760, 250, 88, 14, 30, 32
    w, h = L - ml - mr, A - mt - mb
    precos = [p for _, p in dias] + [costume]
    lo, hi = min(precos), max(precos)
    folga = (hi - lo) * 0.12 or hi * 0.1 or 1
    lo, hi = max(0, lo - folga), hi + folga
    d0 = date.fromisoformat(dias[0][0])
    total = max(1, (date.fromisoformat(dias[-1][0]) - d0).days)
    x = lambda d: ml + w * (date.fromisoformat(d) - d0).days / total
    y = lambda p: mt + h * (1 - (p - lo) / (hi - lo))
    pts = " ".join(f"{x(d):.1f},{y(p):.1f}" for d, p in dias)
    area = f"M{x(dias[0][0]):.1f},{mt + h} L" + " L".join(f"{x(d):.1f},{y(p):.1f}" for d, p in dias) + f" L{x(dias[-1][0]):.1f},{mt + h} Z"
    yc = y(costume)
    ux, uy = x(dias[-1][0]), y(dias[-1][1])
    menor = min(p for _, p in dias)
    return f'''<svg class="grafico" viewBox="0 0 {L} {A}" role="img" aria-label="Preço nos últimos {DIAS} dias: de {brl(dias[0][1])} em {dd_mm(dias[0][0])} a {brl(dias[-1][1])} hoje; costuma custar {brl(costume)}">
  <line x1="{ml}" y1="{mt + h}" x2="{L - mr}" y2="{mt + h}" class="eixo"/>
  <text x="{ml - 8}" y="{y(hi - folga) + 4:.1f}" class="rot y" text-anchor="end">{esc(brl(hi - folga))}</text>
  <text x="{ml - 8}" y="{y(menor) + 4:.1f}" class="rot y" text-anchor="end">{esc(brl(menor))}</text>
  <line x1="{ml}" y1="{yc:.1f}" x2="{L - mr}" y2="{yc:.1f}" class="costume"/>
  <text x="{L - mr}" y="{yc - 8:.1f}" class="rot costume-t" text-anchor="end">Costuma custar {esc(brl(costume))}</text>
  <path d="{area}" class="area"/>
  <polyline points="{pts}" class="linha"/>
  <circle cx="{ux:.1f}" cy="{uy:.1f}" r="5.5" class="ponto"/>
  <text x="{min(ux, L - mr - 4):.1f}" y="{uy + 22 if uy < mt + 30 else uy - 12:.1f}" class="rot hoje-t" text-anchor="end">Hoje {esc(brl(hoje_preco))}</text>
  <text x="{ml}" y="{A - 8}" class="rot">{dd_mm(dias[0][0])}</text>
  <text x="{L - mr}" y="{A - 8}" class="rot" text-anchor="end">hoje</text>
</svg>'''


def pct_de(o):
    return round((1 - o["hoje"] / o["costume"]) * 100)


def mini(o, raiz, grande=False):
    """Cartão com link para a página da oferta (sugestões e "mais ofertas"; grande=True nas categorias)."""
    img = (f'<img src="{esc(o["img"])}" alt="" loading="lazy" width="300" height="300">'
           if o.get("img") else f'<span class="ph">{esc(o.get("cat"))}</span>')
    fim = (f'<span class="me">Economia de {esc(brl(o["costume"] - o["hoje"]))}</span><span class="mv">Ver oferta</span>'
           if grande else "")
    loja = f'<span class="ml">{esc(o.get("loja") or "")}</span>'
    return (f'<a class="mini" href="{raiz}{esc(o["pg"])}"><span class="mimg">{img}<span class="mdesc">-{pct_de(o)}%</span></span>'
            f'{loja if grande else ""}<span class="mt">{esc(o["t"])}</span><span class="mp"><strong>{esc(brl(o["hoje"]))}</strong> '
            f'<s>{esc(brl(o["costume"]))}</s></span>{fim or loja}</a>')


def parecidas(o, todas, n):
    mesma = [x for x in todas if x is not o and x.get("cat") == o.get("cat")]
    outras = [x for x in todas if x is not o and x.get("cat") != o.get("cat")]
    chave = lambda x: -pct_de(x)
    return (sorted(mesma, key=chave) + sorted(outras, key=chave))[:n]


def caminho(*passos):
    """Início › Categorias › Beleza (o último passo sem endereço é a página atual)."""
    itens = "".join(f'<span aria-hidden="true">›</span>' + (f'<a href="{url}">{esc(n)}</a>' if url else f"<span>{esc(n)}</span>")
                    for n, url in passos)
    return f'<nav class="caminho" aria-label="Você está em"><a href="/">Início</a>{itens}</nav>'


def link_cat(cat, raiz):
    return f'<a href="{raiz}categoria/{SLUG[cat]}/">{esc(cat)}</a>' if cat in SLUG else ""


def pagina(o, dias, todas=()):
    pct = round((1 - o["hoje"] / o["costume"]) * 100)
    eco = o["costume"] - o["hoje"]
    loja = o.get("loja") or "loja"
    prep = "no" if loja.startswith("Mercado") else "na"
    conferido = o.get("conferido") is not False
    selo = ('<span class="origem conf" title="Preço comparado com o histórico do próprio produto">Preço conferido</span>'
            if conferido else
            '<span class="origem loja-d" title="Desconto anunciado pela própria loja">Desconto da loja</span>')
    menor = min([p for _, p in dias] or [o["hoje"]])
    selo_menor = ('<span class="origem menor">Menor preço em 30 dias</span>'
                  if len(dias) >= 7 and o["hoje"] <= menor + 0.005 else "")
    resumo = ""
    if len(dias) >= 2:
        maior = max(p for _, p in dias)
        dmenor = min(dias, key=lambda dp: dp[1])[0]
        resumo = (f'<p class="resumo">Menor preço que vimos em {len(dias)} dias: <strong>{esc(brl(menor))}</strong> '
                  f'({dd_mm(dmenor)}). Maior: {esc(brl(maior))}.</p>')
    nota = f'<span class="estrela">★ {esc(str(o["nota"]).replace(".", ","))}</span>' if o.get("nota") else ""
    img = (f'<img src="{esc(o["img"])}" alt="Foto do produto: {esc(o["t"])}" width="600" height="600">'
           if o.get("img") else f'<span class="ph">{esc(o.get("cat"))}</span>')
    desde = f'Em oferta desde {dd_mm(o["desde"])}' if o.get("desde") else ""
    titulo = f'{o["t"][:70]} por {brl(o["hoje"])} (-{pct}%)'
    descricao = (f'{o["t"][:110]}: {brl(o["hoje"])} na {loja}, costuma custar {brl(o["costume"])}. '
                 'Veja o gráfico de preço dos últimos 30 dias no Radar Internova.')
    url = SITE + o["pg"]
    # dados estruturados (schema.org): ajudam o Google e as IAs a entender que é um produto com preço
    ld = {"@context": "https://schema.org", "@type": "Product", "name": o["t"][:150],
          "description": descricao, "category": o.get("cat") or "",
          "offers": {"@type": "Offer", "price": f'{float(o["hoje"]):.2f}', "priceCurrency": "BRL",
                     "availability": "https://schema.org/InStock", "url": url,
                     "seller": {"@type": "Organization", "name": loja}}}
    if o.get("img"):
        ld["image"] = o["img"]
    ld_json = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titulo)} | Radar Internova</title>
<meta name="description" content="{esc(descricao)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Radar Internova">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descricao)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(o.get("img") or SITE + "logo/og-radar.png")}">
<meta name="theme-color" content="#2a0f1c">
<link rel="icon" type="image/png" href="../../img/ruru/favicon-ruru.png"><link rel="apple-touch-icon" href="../../img/ruru/apple-touch-ruru.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500&family=Space+Grotesk:wght@600;700&family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../oferta.css">
{HEAD}
<!-- Contador de visitas GoatCounter: sem cookies e sem dados pessoais. Painel: https://radarinternova.goatcounter.com -->
<script data-goatcounter="https://radarinternova.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
<script type="application/ld+json">{ld_json}</script>
</head>
<body>
{TOPO}

<main class="box">
  {caminho(("Categorias", "/categoria/"), (o["cat"], f"/categoria/{SLUG[o['cat']]}/")) if o.get("cat") in SLUG else caminho(("Todas as ofertas", "/"))}
  <article class="produto">
    <div class="foto">{img}<span class="desc">-{pct}%</span></div>
    <div class="dados">
      <div class="loja"><span>{esc(loja)}</span>{nota}</div>
      <h1>{esc(o["t"])}</h1>
      <div class="selos-p">{selo}{selo_menor}</div>
      <div class="precos">
        <div class="por">{esc(brl(o["hoje"]))}</div>
        <div class="de">Costuma custar <s>{esc(brl(o["costume"]))}</s></div>
        <div class="eco">Economia de {esc(brl(eco))}</div>
      </div>
      <a class="btn" href="{esc(o["link"])}" target="_blank" rel="sponsored nofollow noopener" data-goatcounter-click="{esc("clique-loja/" + loja + "/" + o["t"][:80])}" data-goatcounter-title="{esc("Clique: " + loja + " - " + o["t"][:80])}">Ver {prep} {esc(loja)}<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9"/></svg></a>
      {f'<p class="quando">{esc(desde)}</p>' if desde else ""}
      <span class="prova" hidden></span>
      <div class="voto" data-id="{esc(o["id"])}">
        <button type="button" class="sim" data-v="1" title="Desconto bom de verdade">No alvo!</button>
        <button type="button" class="fraco" data-v="2" title="Desconto fraco, preço inflado ou não é desconto de verdade">Alarme falso</button>
        <button type="button" class="nao" data-v="-1" title="O preço subiu ou o produto esgotou">Saiu do radar</button>
      </div>
      <button type="button" class="recado-link" data-id="{esc(o["id"])}" data-t="{esc(o["t"])}">Algo errado com esta oferta?</button>
    </div>
  </article>

  <section class="historico" aria-labelledby="tGraf">
    <h2 id="tGraf">Preço nos últimos {DIAS} dias</h2>
    {grafico(dias, o["costume"], o["hoje"])}
    {resumo}
    <p class="nota-graf">{"O preço de costume é a mediana dos dias anteriores deste mesmo anúncio." if conferido else "Aqui o preço de costume é o informado pela loja (ainda não temos histórico suficiente). O gráfico mostra os preços que nós vimos."}</p>
  </section>

  {mais_ofertas(o, todas)}

  <p class="aviso"><strong>#ad · Indicação Radar</strong>. Os produtos são vendidos pelas próprias lojas, e não pela Internova. O preço pode mudar a qualquer momento na loja.</p>
</main>

<dialog id="recado" aria-labelledby="recTit">
  <form id="recForm" method="dialog">
    <h2 id="recTit">Fale com a gente</h2>
    <p class="recSobre" id="recSobre"></p>
    <fieldset><legend>O que aconteceu?</legend>
      <label><input type="radio" name="tipo" value="acabou" checked> O desconto acabou ou o preço mudou</label>
      <label><input type="radio" name="tipo" value="link"> O link não abre</label>
      <label><input type="radio" name="tipo" value="erro"> A página deu erro</label>
      <label><input type="radio" name="tipo" value="outro"> Outra coisa</label>
    </fieldset>
    <label class="campo">Quer contar mais? (opcional)<textarea name="texto" maxlength="500" rows="3"></textarea></label>
    <label class="campo">Seu e-mail, se quiser resposta (opcional)<input type="email" name="contato" maxlength="120" autocomplete="email"></label>
    <p class="recPriv">Usamos o e-mail só para responder este recado.</p>
    <div class="recBotoes"><button type="button" id="recFechar" class="sec">Cancelar</button><button type="submit" id="recEnviar">Enviar</button></div>
    <p class="recOk" id="recOk" role="status"></p>
  </form>
</dialog>

<footer><div class="box"><span>© 2026 Internova IT Services</span>{INSTA}<span><a href="https://www.internova.com.br/">www.internova.com.br</a></span></div></footer>
<script src="../../radar.js" defer></script>
</body>
</html>
'''


def mais_ofertas(o, todas):
    lista = parecidas(o, list(todas), 4)
    if not lista:
        return ""
    cat = o.get("cat")
    tit = f"Mais ofertas de {esc(cat)}" if cat in SLUG else "Mais ofertas"
    ver = (f'<a class="vertudo" href="../../categoria/{SLUG[cat]}/">Ver todas de {esc(cat)} →</a>'
           if cat in SLUG else '<a class="vertudo" href="../../">Ver todas as ofertas →</a>')
    return (f'<section class="mais" aria-labelledby="tMais"><h2 id="tMais">{tit}</h2>'
            f'<div class="minis">{"".join(mini(x, "../../") for x in lista)}</div>{ver}</section>')


def cabeca(titulo, descricao, url, raiz, robots="", ld=None):
    ld_tag = ""
    if ld:
        ld_tag = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    rob = f'<meta name="robots" content="{robots}">' if robots else ""
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descricao)}">
{rob}
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Radar Internova">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descricao)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{SITE}logo/og-radar.png">
<meta name="theme-color" content="#2a0f1c">
<link rel="icon" type="image/png" href="{raiz}img/ruru/favicon-ruru.png"><link rel="apple-touch-icon" href="{raiz}img/ruru/apple-touch-ruru.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500&family=Space+Grotesk:wght@600;700&family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{raiz}oferta.css">
{HEAD}
<!-- Contador de visitas GoatCounter: sem cookies e sem dados pessoais. Painel: https://radarinternova.goatcounter.com -->
<script data-goatcounter="https://radarinternova.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
{ld_tag}
</head>
<body>
{TOPO}
'''


def rodape(raiz):
    cats = " · ".join(link_cat(c, raiz) for c, _, _ in CATS)
    return (f'<footer><div class="box"><span>© 2026 Internova IT Services</span><span class="fcats">{cats}</span>'
            f'{INSTA}<span><a href="https://www.internova.com.br/">www.internova.com.br</a></span></div></footer>\n</body>\n</html>\n')


AVISO = ('<p class="aviso"><strong>#ad · Indicação Radar</strong>. Os produtos são vendidos pelas próprias lojas, '
         'e não pela Internova. O preço pode mudar a qualquer momento na loja.</p>')


AQUI = ' aria-current="page"'


def pagina_categoria(cat, slug, texto, lista, todas):
    url = f"{SITE}categoria/{slug}/"
    n = len(lista)
    titulo = f"Ofertas de {cat} com desconto de verdade | Radar Internova"
    descricao = f"{texto} {n} ofertas de {cat.lower()} conferidas hoje na Shopee e no Mercado Livre." if n else texto
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Ofertas de {cat}", "url": url,
          "mainEntity": {"@type": "ItemList", "numberOfItems": n,
                         "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + o["pg"], "name": o["t"][:150]}
                                             for i, o in enumerate(lista)]}}
    corpo = ("".join(mini(o, "../../", True) for o in lista) if lista else
             '<p class="vazio">Nenhuma oferta boa de verdade nesta categoria agora. Novas ofertas entram várias vezes por dia.</p>')
    irmas = "".join(f'<a href="{u}"{AQUI if u == f"/categoria/{slug}/" else ""}><i style="background-image:url({foto(f, 160, 160)})"></i>{esc(c)}</a>'
                    for c, u, f, _ in MENU)
    # categoria com poucas ofertas não fica vazia: mostra as melhores das outras
    outras = sorted((o for o in todas if o.get("cat") != cat), key=lambda o: -pct_de(o))[:8] if n < 5 else []
    extra = (f'<section class="mais centro"><h2>Boas ofertas de outras categorias</h2><div class="minis grande">'
             f'{"".join(mini(o, "../../", True) for o in outras)}</div></section>' if outras else "")
    return (cabeca(titulo, descricao, url, "../../", ld=ld) +
            f'''<main class="box">
  {caminho(("Categorias", "/categoria/"), (cat, ""))}
  <section class="cat-topo{' tema' if slug in TEMAS else ''}{' com-ruru' if slug in RURU else ''}">{fotos_tema(slug)}{ruru_tema(slug, "../../")}<div class="pn"><span class="selo">{esc(cat)}</span><h1>Ofertas de {esc(cat)}</h1><p>{esc(texto)} Só entra aqui o que está abaixo do preço de costume.</p></div></section>
  <nav class="irmas" aria-label="Outras categorias">{irmas}</nav>
  <div class="minis grande{' poucas' if n < 5 else ''}">{corpo}</div>
  {extra}
  {AVISO}
</main>
''' + rodape("../../"))


def pagina_categorias(contagem):
    url = f"{SITE}categoria/"
    def legenda(nome):
        if nome not in SLUG:  # página própria, fora das ofertas do robô
            return "Cartas, latas e boxes"
        n = contagem.get(nome, 0)
        return f"{n} {'oferta' if n == 1 else 'ofertas'}" if n else "Sem ofertas agora"

    # a categoria com mais ofertas abre o mosaico em tamanho dobrado
    itens = "".join(f'<a href="{u}"><i style="background-image:url({foto(f, 900, 480)});background-position:{pos}"></i>'
                    f"<strong>{esc(c)}</strong><span>{legenda(c)}</span></a>"
                    for c, u, f, pos in sorted(MENU, key=lambda m: -contagem.get(m[0], 0)))
    return (cabeca("Categorias de ofertas | Radar Internova",
                   "Ofertas de beleza, casa, cozinha, moda, esporte, eletrônicos e mais, conferidas todo dia pelo Radar Internova.",
                   url, "../") +
            f'''<main class="box">
  <section class="cats-topo"><h1>O que você quer achar hoje?</h1><p>Escolha uma categoria e veja só o que está abaixo do preço de costume.</p></section>
  <nav class="mosaico" aria-label="Categorias">{itens}</nav>
</main>
''' + rodape("../"))


def pagina_encerrada(r, todas):
    """Oferta que saiu do ar: a página continua (sem ir pro Google) e mostra ofertas parecidas de agora."""
    url = SITE + r["pg"]
    sug = parecidas(r, list(todas), 6)
    img = (f'<img src="{esc(r["img"])}" alt="" width="160" height="160">' if r.get("img") else "")
    ver = (f'<a class="btn" href="../../categoria/{SLUG[r["cat"]]}/">Ver ofertas de {esc(r["cat"])} de agora</a>'
           if r.get("cat") in SLUG else '<a class="btn" href="../../">Ver as ofertas de agora</a>')
    return (cabeca(f'Oferta encerrada: {r["t"][:70]} | Radar Internova',
                   f'A oferta de {r["t"][:100]} acabou. Veja ofertas parecidas de agora no Radar Internova.',
                   url, "../../", robots="noindex, follow") +
            f'''<main class="box">
  {caminho(("Todas as ofertas", "/"))}
  <section class="encerrada">{img}<img class="ruru-enc" src="../../img/ruru/ruru-binoculo.webp" alt="" width="487" height="640"><div><h1>Essa oferta saiu do radar.</h1>
  <p><strong>{esc(r["t"])}</strong> chegou a {esc(brl(r["hoje"]))} até {esc(dd_mm(r["saiu"]))}. O desconto acabou ou o preço voltou ao normal.</p>{ver}</div></section>
  <section class="mais"><h2>Ofertas parecidas de agora</h2><div class="minis">{"".join(mini(x, "../../") for x in sug)}</div></section>
  {AVISO}
</main>
''' + rodape("../../"))


def main():
    dados = json.loads((RAIZ / "ofertas.json").read_text(encoding="utf-8"))
    hist = json.loads((RAIZ / "dados" / "historico.json").read_text(encoding="utf-8")).get("listings", {})
    try:
        atual = datetime.fromisoformat(dados.get("atualizado", ""))
        hoje = atual.date()
    except ValueError:
        hoje = date.today()
    corte = (hoje - timedelta(days=DIAS - 1)).isoformat()

    if PASTA.exists():
        shutil.rmtree(PASTA)
    usados, urls, ativas = set(), [SITE], []
    for o in dados.get("ofertas", []):
        if not o.get("id") or not o.get("link"):
            continue
        nome = nome_da_pagina(o)
        while nome in usados:
            nome += "-2"
        usados.add(nome)
        o["pg"] = f"oferta/{nome}/"
        ativas.append(o)
    for o in ativas:
        d = hist.get(o["id"], {}).get("d", {})
        dias = sorted((k, float(v)) for k, v in d.items() if k >= corte)
        if not dias or dias[-1][0] != hoje.isoformat():
            dias.append((hoje.isoformat(), float(o["hoje"])))
        destino = RAIZ / o["pg"] / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(pagina(o, dias, ativas), encoding="utf-8")
        urls.append(SITE + o["pg"])

    # ofertas que acabaram: a página fica no ar por DIAS_ENCERRADA dias, com sugestões (fora do sitemap)
    try:
        estado = json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        estado = {}
    agora = {o["pg"]: {k: o.get(k) for k in ("t", "cat", "img", "loja", "hoje", "costume", "pg")} for o in ativas}
    encerradas = {pg: r for pg, r in estado.get("encerradas", {}).items()
                  if pg not in agora and r.get("saiu", "") >= (hoje - timedelta(days=DIAS_ENCERRADA)).isoformat()}
    for pg, r in estado.get("ativas", {}).items():
        if pg not in agora and pg not in encerradas:
            encerradas[pg] = dict(r, saiu=hoje.isoformat())
    for pg, r in encerradas.items():
        destino = RAIZ / pg / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(pagina_encerrada(r, ativas), encoding="utf-8")
    ESTADO.write_text(json.dumps({"ativas": agora, "encerradas": encerradas}, ensure_ascii=False, indent=1), encoding="utf-8")

    # páginas fixas de categoria
    pasta_cat = RAIZ / "categoria"
    if pasta_cat.exists():
        shutil.rmtree(pasta_cat)
    contagem = {}
    for cat, slug, texto in CATS:
        lista = sorted((o for o in ativas if o.get("cat") == cat), key=lambda o: -pct_de(o))
        contagem[cat] = len(lista)
        destino = pasta_cat / slug / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(pagina_categoria(cat, slug, texto, lista, ativas), encoding="utf-8")
        urls.append(f"{SITE}categoria/{slug}/")
    (pasta_cat / "index.html").write_text(pagina_categorias(contagem), encoding="utf-8")
    urls.insert(1, f"{SITE}categoria/")
    urls[1:1] = [f"{SITE}{p}/" for p in ("cupons", "pokemon") if (RAIZ / p / "index.html").exists()]

    (RAIZ / "ofertas.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    dia = hoje.isoformat()
    linhas = "\n".join(f"  <url><loc>{esc(u)}</loc><lastmod>{dia}</lastmod></url>" for u in urls)
    (RAIZ / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f"{linhas}\n</urlset>\n", encoding="utf-8")
    print(f"{len(ativas)} páginas de produto, {len(encerradas)} encerradas, {len(CATS)} categorias")


if __name__ == "__main__":
    main()
