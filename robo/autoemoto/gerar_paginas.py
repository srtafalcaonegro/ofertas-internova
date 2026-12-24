"""Gera uma página para cada oferta (oferta/<nome>/index.html) com o gráfico de preço dos últimos 30 dias.

Roda depois do robô (atualizar_ofertas.py). Lê ofertas.json e dados/historico.json, apaga a pasta
oferta/ inteira e cria de novo só com as ofertas de agora. Também:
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

RAIZ = Path(__file__).resolve().parent.parent.parent / "autoemoto"  # a página fica em ofertas.internova.com.br/autoemoto/
SITE = "https://ofertas.internova.com.br/autoemoto/"
PASTA = RAIZ / "oferta"
DIAS = 30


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


def pagina(o, dias, atualizado):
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
                 'Veja o gráfico de preço dos últimos 30 dias no Radar Auto e Moto.')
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
<title>{esc(titulo)} | Radar Auto e Moto</title>
<meta name="description" content="{esc(descricao)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Radar Auto e Moto">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descricao)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(o.get("img") or SITE + "logo/og-radar.png")}">
<meta name="theme-color" content="#15171b">
<link rel="icon" type="image/png" href="../../img/ruru/favicon-ruru.png"><link rel="apple-touch-icon" href="../../img/ruru/apple-touch-ruru.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500&family=Barlow+Condensed:wght@600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../oferta.css">
<!-- Contador de visitas GoatCounter: sem cookies e sem dados pessoais. Painel: https://radarinternova.goatcounter.com -->
<script data-goatcounter="https://radarinternova.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
<script type="application/ld+json">{ld_json}</script>
</head>
<body>
<header class="barra"><div class="box">
  <a class="marca" href="../../" aria-label="Radar Auto e Moto, todas as ofertas"><img src="../../logo/radar-icone.svg" alt="" width="40" height="40"><span><span class="nome">Radar Auto e Moto</span><span class="tag">// by internova</span></span></a>
  <nav><a href="../../">Todas as ofertas</a></nav>
</div></header>

<main class="box">
  <a class="voltar" href="../../">← Todas as ofertas</a>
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
      <p class="quando">{esc(desde)} · preços conferidos em {esc(atualizado)}</p>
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

  <p class="aviso">Os produtos são vendidos pelas próprias lojas, e não pela Internova. Este link é de afiliado: se você comprar, podemos ganhar uma comissão, sem custo extra para você. O preço pode mudar a qualquer momento na loja.</p>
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

<footer><div class="box"><span>© 2026 Internova IT Services</span><span><a href="https://www.internova.com.br/">www.internova.com.br</a></span></div></footer>
<script src="../../radar.js" defer></script>
</body>
</html>
'''


def main():
    dados = json.loads((RAIZ / "ofertas.json").read_text(encoding="utf-8"))
    arq_hist = RAIZ / "dados" / "historico.json"
    hist = json.loads(arq_hist.read_text(encoding="utf-8")).get("listings", {}) if arq_hist.exists() else {}
    try:
        atual = datetime.fromisoformat(dados.get("atualizado") or "")
        atualizado = atual.strftime("%d/%m às %Hh%M")
        hoje = atual.date()
    except ValueError:
        atualizado, hoje = "hoje", date.today()
    corte = (hoje - timedelta(days=DIAS - 1)).isoformat()

    if PASTA.exists():
        shutil.rmtree(PASTA)
    usados, urls = set(), [SITE]
    for o in dados.get("ofertas", []):
        if not o.get("id") or not o.get("link"):
            continue
        nome = nome_da_pagina(o)
        while nome in usados:
            nome += "-2"
        usados.add(nome)
        o["pg"] = f"oferta/{nome}/"
        d = hist.get(o["id"], {}).get("d", {})
        dias = sorted((k, float(v)) for k, v in d.items() if k >= corte)
        if not dias or dias[-1][0] != hoje.isoformat():
            dias.append((hoje.isoformat(), float(o["hoje"])))
        destino = PASTA / nome / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(pagina(o, dias, atualizado), encoding="utf-8")
        urls.append(SITE + o["pg"])

    (RAIZ / "ofertas.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    dia = hoje.isoformat()
    linhas = "\n".join(f"  <url><loc>{esc(u)}</loc><lastmod>{dia}</lastmod></url>" for u in urls)
    (RAIZ / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f"{linhas}\n</urlset>\n", encoding="utf-8")
    print(f"{len(urls) - 1} páginas de produto geradas")


if __name__ == "__main__":
    main()
