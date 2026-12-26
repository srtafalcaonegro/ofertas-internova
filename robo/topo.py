"""Barra do topo do Radar: uma só, igual em todas as páginas.

As páginas geradas (oferta/ e categoria/) recebem a barra em gerar_paginas.py. As páginas feitas à mão
(PAGINAS) têm a barra entre <!-- topo --> e <!-- /topo --> e o rodapé entre <!-- rodape --> e
<!-- /rodape -->. Para mudar o menu, o rodapé ou o Instagram, mude aqui e rode:
    python robo/topo.py && python robo/gerar_paginas.py
O visual fica em topo.css e o abrir/fechar em topo.js.
"""
import html
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PAGINAS = ["index.html", "cupons/index.html", "pokemon/index.html", "404.html"]
UNSPLASH = "https://images.unsplash.com/"

# (nome, endereço, foto do Unsplash, enquadramento). A mesma lista monta o menu e a página /categoria/.
MENU = [
    ("Beleza", "/categoria/beleza/", "photo-1615634260167-c8cdede054de", "center 60%"),
    ("Casa", "/categoria/casa/", "photo-1698933787134-af2d451985c7", "center"),
    ("Cozinha", "/categoria/cozinha/", "photo-1584990347163-2b86b71390d6", "center"),
    ("Moda", "/categoria/moda/", "photo-1490114538077-0a7f8cb49891", "center"),
    ("Esporte", "/categoria/esporte/", "photo-1591311630200-ffa9120a540f", "center"),
    ("Eletrônicos", "/categoria/eletronicos/", "photo-1559743340-53fc2a036984", "center"),
    ("Informática", "/categoria/informatica/", "photo-1542315192-1f61a1792f33", "center"),
    ("Ferramentas", "/categoria/ferramentas/", "photo-1683115099413-5b7d85c2950c", "center"),
    ("Brinquedos", "/categoria/brinquedos/", "photo-1596461404969-9ae70f2830c1", "center"),
    ("Pokémon", "/pokemon/", "photo-1613771404721-1f92d799e49f", "center"),
    ("Bebê", "/categoria/bebe/", "photo-1766918780914-e19d9de76d85", "center"),
]

INSTA_USUARIO = "radardaruru"
_INSTA_LINK = (f'<a class="insta" href="https://www.instagram.com/{INSTA_USUARIO}/" target="_blank" rel="me noopener" '
               f'aria-label="Instagram da Ruru, @{INSTA_USUARIO} (abre em outra aba)">'
               '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/>'
               f'<circle cx="12" cy="12" r="4.2"/><path d="M17.2 6.8h.01"/></svg>@{INSTA_USUARIO}</a>')
_CATS = "".join(f'<li><a href="{url}">{html.escape(nome)}</a></li>' for nome, url, _, _ in MENU)
# A hora da atualização (id="atualizado") só é preenchida na página inicial; nas outras o espaço some.
RODAPE = f'''<!-- rodape -->
<footer class="rodape"><div class="box">
  <div class="rp-cima">
    <ul class="rp-cats">{_CATS}</ul>
    <p class="rp-insta"><span>Siga a Ruru</span>{_INSTA_LINK}</p>
  </div>
  <div class="rp-baixo"><span>© 2026 Internova IT Services</span><span id="atualizado"></span><a href="https://www.internova.com.br/">www.internova.com.br</a></div>
</div></footer>
<!-- /rodape -->'''

HEAD = '<link rel="stylesheet" href="/topo.css">\n<script src="/topo.js" defer></script>'


def foto(ident, larg, alt):
    return f"{UNSPLASH}{ident}?auto=format&amp;fit=crop&amp;w={larg}&amp;h={alt}&amp;q=70"


def _itens():
    # a foto entra por variável CSS: só é baixada quando a pessoa abre o menu
    return "".join(
        f'<li style="--i:{i}"><a href="{url}"><i style="--foto:url({foto(f, 420, 260)});background-position:{pos}"></i>'
        f"<span>{html.escape(nome)}</span></a></li>"
        for i, (nome, url, f, pos) in enumerate(MENU))


TOPO = f'''<!-- topo -->
<header class="topo" id="topo">
  <div class="tp-box">
    <a class="tp-marca" href="/" aria-label="Radar Internova, início"><img class="ruru-rosto" src="/img/ruru/ruru-rosto.webp" alt="" width="40" height="40"><span><span class="tp-nome">Radar Internova</span><span class="tp-tag">// buscador de ofertas</span></span></a>
    <nav class="tp-nav" aria-label="Menu principal">
      <a href="/">Início</a>
      <button type="button" id="tpAbre" aria-expanded="false" aria-controls="tpPainel"><span class="tp-risco" aria-hidden="true"><i></i><i></i><i></i></span><span class="tp-g">Categorias</span><span class="tp-p">Menu</span><svg class="tp-seta" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>
      <a href="/cupons/">Cupons</a>
      <a href="/#como">Como funciona</a>
    </nav>
    <button type="button" class="tp-lupa" id="tpLupa" aria-expanded="false" aria-controls="tpBusca" aria-label="Buscar"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg></button>
    <form class="tp-busca" id="tpBusca" action="/" role="search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="busca" name="q" type="search" placeholder="Buscar produto, ex.: air fryer" aria-label="Buscar ofertas" autocomplete="off"></form>
  </div>
  <div class="tp-painel" id="tpPainel"><div class="tp-rola"><div class="tp-dentro">
    <ul class="tp-links"><li><a href="/">Início</a></li><li><a href="/cupons/">Cupons</a></li><li><a href="/#como">Como funciona</a></li></ul>
    <p class="tp-tit">Categorias</p>
    <ul class="tp-cats">{_itens()}<li class="tp-todas" style="--i:{len(MENU)}"><a href="/categoria/"><span>Ver todas <b aria-hidden="true">→</b></span></a></li></ul>
    <p class="tp-insta">Siga a Ruru no Instagram {_INSTA_LINK}</p>
  </div></div></div>
</header>
<div class="tp-fundo" id="tpFundo"></div>
<!-- /topo -->'''


def main():
    for nome in PAGINAS:
        arq = RAIZ / nome
        t = arq.read_text(encoding="utf-8")
        novo, n = re.subn(r"<!-- topo -->.*?<!-- /topo -->", lambda _: TOPO, t, flags=re.S)
        if n != 1:
            raise SystemExit(f"{nome}: esperava 1 barra entre <!-- topo --> e <!-- /topo -->, achei {n}")
        novo, n = re.subn(r"<!-- rodape -->.*?<!-- /rodape -->", lambda _: RODAPE, novo, flags=re.S)
        if n != 1:
            raise SystemExit(f"{nome}: esperava 1 rodapé entre <!-- rodape --> e <!-- /rodape -->, achei {n}")
        if novo != t:
            arq.write_text(novo, encoding="utf-8")
            print("barra e rodapé atualizados:", nome)


if __name__ == "__main__":
    main()
