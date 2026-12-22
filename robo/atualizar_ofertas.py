"""Robô das ofertas da Internova (roda no GitHub Actions, sem depender do Mac).

O que ele faz a cada rodada:
1. Pergunta à API de afiliados da Shopee pelos produtos mais vendidos de alguns termos.
2. Guarda o preço de hoje de cada anúncio em dados/historico.json.
3. Compara o preço de hoje com o "preço de costume" do próprio anúncio (histórico),
   nunca com o "De:" da loja.
4. Escreve ofertas.json só com o que está bem abaixo do costume. A página lê esse arquivo.

As chaves da Shopee vêm dos Secrets do GitHub (SHOPEE_APP_ID e SHOPEE_SECRET).
Nunca escreva as chaves neste arquivo: o repositório é público.
"""
import hashlib
import json
import os
import statistics
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HISTORICO = RAIZ / "dados" / "historico.json"
OFERTAS = RAIZ / "ofertas.json"
API = "https://open-api.affiliate.shopee.com.br/graphql"
BRT = timezone(timedelta(hours=-3))

REGRAS = {
    "desconto_minimo": 20,      # % abaixo do preço de costume para entrar na página
    "costume_minimo": 40.0,     # ignora produto de preço de costume menor que isso (R$)
    "dias_minimos": 3,          # dias anteriores de histórico exigidos
    "nota_minima": 4.5,
    "vendas_minimas": 20,
    "termos_por_rodada": 30,   # termos em rodízio: a API às vezes demora; todos passam em ~3 rodadas
    "desconto_loja_minimo": 50,  # vitrine da Shopee: desconto anunciado pela própria loja (selo "Desconto da loja")
    "desconto_loja_maximo": 80,  # acima disso o "De:" quase sempre é inflado (ex.: R$ 699 -> R$ 69)
    "paginas_vitrine": 10,       # páginas de 50 produtos em cada lista da vitrine (sem termo de busca)
    "max_ofertas": 60,
    "guardar_dias": 90,
}

# termo de busca -> categoria mostrada na página
TERMOS = {
    "fone bluetooth": "Eletrônicos", "smartwatch": "Eletrônicos", "caixa de som": "Eletrônicos",
    "power bank": "Eletrônicos", "camera": "Eletrônicos", "celular": "Celulares", "tablet": "Celulares",
    "smart tv": "TV e vídeo", "notebook": "Informática", "monitor": "Informática",
    "teclado mecanico": "Informática", "mouse gamer": "Informática", "ssd": "Informática",
    "videogame": "Games", "controle ps5": "Games", "cadeira gamer": "Games",
    "air fryer": "Cozinha", "cafeteira": "Cozinha", "liquidificador": "Cozinha", "panela": "Cozinha",
    "jogo de panelas": "Cozinha", "panela eletrica": "Cozinha", "micro-ondas": "Cozinha",
    "aspirador robo": "Casa", "ventilador": "Casa", "jogo de cama": "Casa", "toalha": "Casa",
    "colchao": "Casa", "geladeira": "Casa", "ar condicionado": "Casa",
    "perfume": "Beleza", "perfume importado": "Beleza", "secador de cabelo": "Beleza",
    "chapinha": "Beleza", "maquiagem": "Beleza", "protetor solar": "Beleza",
    "tenis": "Moda", "mochila": "Moda", "relogio": "Moda", "oculos de sol": "Moda",
    "bolsa feminina": "Moda", "mala de viagem": "Moda",
    "lego": "Brinquedos", "boneca": "Brinquedos",
    "furadeira": "Ferramentas", "parafusadeira": "Ferramentas", "kit ferramentas": "Ferramentas",
    "creatina": "Esporte", "whey": "Esporte",
    # mais termos (22/12): bebê, pet, games, casa, esporte
    "fralda": "Bebê", "carrinho de bebe": "Bebê", "cadeirinha carro": "Bebê", "baba eletronica": "Bebê",
    "mamadeira": "Bebê", "bomba tira leite": "Bebê", "kit berco": "Bebê",
    "racao": "Pet", "areia para gato": "Pet", "arranhador": "Pet", "cama pet": "Pet", "petisco cachorro": "Pet",
    "headset gamer": "Games", "nintendo switch": "Games", "jogo ps5": "Games",
    "robo aspirador": "Casa", "organizador": "Casa", "luminaria": "Casa", "edredom": "Casa",
    "garrafa termica": "Cozinha", "mixer": "Cozinha", "sanduicheira": "Cozinha",
    "bicicleta": "Esporte", "esteira": "Esporte", "tapete yoga": "Esporte",
    "escova secadora": "Beleza", "barbeador": "Beleza", "skincare": "Beleza",
    "carregador portatil": "Eletrônicos", "echo dot": "Eletrônicos", "kindle": "Eletrônicos",
}

# palavras que indicam que não é o produto inteiro e novo
PULAR = ["compativel", "compatible", "pelicula", "capinha", "adesivo", "skin", "manual", "livro",
         "peca de reposicao", "pecas de reposicao", "refil", "reposicao", "usado", "usada",
         "recondicionado", "seminovo", "vitrine", "mostruario", "replica", "amostra", "miniatura",
         "chaveiro", "decant", "ebook", "assinatura", "vale presente", "gift card"]

CAMPOS = ("nodes{itemId productName priceMin priceMax ratingStar sales shopName shopType "
          "productLink offerLink imageUrl priceDiscountRate}")


def sem_acento(texto):
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def pular(titulo):
    t = " " + sem_acento(titulo) + " "
    return any(" " + p + " " in t or " " + p + "s " in t for p in PULAR)


def consultar(app_id, segredo, termo=None, lista=None, pagina=1):
    """Busca por termo, ou (lista=0/2) a vitrine de afiliados da Shopee sem termo, página a página."""
    filtro = "keyword:%s" % json.dumps(termo) if termo else "listType:%d" % lista
    return chamar(app_id, segredo, "{productOfferV2(%s,sortType:2,page:%d,limit:50){%s}}"
                  % (filtro, pagina, CAMPOS))["productOfferV2"]["nodes"]


def chamar(app_id, segredo, query):
    payload = json.dumps({"query": query}, separators=(",", ":"))
    ultimo = None
    for tentativa in range(3):
        ts = int(time.time())
        assinatura = hashlib.sha256(f"{app_id}{ts}{payload}{segredo}".encode()).hexdigest()
        req = urllib.request.Request(API, data=payload.encode(), method="POST", headers={
            "Content-Type": "application/json",
            "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={assinatura}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                dados = json.loads(r.read().decode())
            if not dados.get("errors"):
                return dados["data"]
            ultimo = str(dados["errors"])[:160]
        except Exception as e:  # a API às vezes responde "System Error" e passa na tentativa seguinte
            ultimo = str(e)[:160]
        time.sleep(4 + 4 * tentativa)
    raise RuntimeError(ultimo)


def anuncio_bom(n):
    pmin, pmax = float(n.get("priceMin") or 0), float(n.get("priceMax") or 0)
    if not pmin or (pmax and pmax > pmin * 1.3):
        return False  # variações com preços muito diferentes: o "a partir de" engana
    try:
        nota = float(n.get("ratingStar") or 0)
    except ValueError:
        nota = 0
    return (nota >= REGRAS["nota_minima"] and int(n.get("sales") or 0) >= REGRAS["vendas_minimas"]
            and n.get("productLink") and n.get("offerLink") and not pular(n.get("productName") or ""))


def preco_de_costume(dias, ate):
    """Mediana dos dias antes de `ate`. Se o preço subiu logo antes, vale o valor mais antigo."""
    hoje = datetime.fromisoformat(ate).date()
    inicio = (hoje - timedelta(days=REGRAS["guardar_dias"])).isoformat()
    semana = (hoje - timedelta(days=7)).isoformat()
    antes = [(k, v) for k, v in dias.items() if inicio <= k < ate]
    if len(antes) < REGRAS["dias_minimos"]:
        return None
    precos = [v for _, v in antes]
    if max(precos) > 2.5 * min(precos):
        return None  # preço instável: variação trocada ou anúncio reaproveitado
    ref = statistics.median(precos)
    antigos = [v for k, v in antes if k < semana]
    if len(antigos) >= REGRAS["dias_minimos"]:
        ref = min(ref, statistics.median(antigos))
    return ref


CAMPOS_PAGINA = ("t", "loja", "cat", "costume", "hoje", "link", "img", "nota", "desc", "id", "desde", "conferido")


PALAVRAS_EXTRAS = {"tenis": "Moda", "tênis": "Moda", "camiseta": "Moda", "jaqueta": "Moda", "bota": "Moda",
                   "sandalia": "Moda", "mochila": "Moda", "relogio": "Moda", "perfume": "Beleza",
                   "secador": "Beleza", "chapinha": "Beleza", "fone": "Eletrônicos", "caixa de som": "Eletrônicos",
                   "carregador": "Eletrônicos", "notebook": "Informática", "monitor": "Informática",
                   "teclado": "Informática", "mouse": "Informática", "ssd": "Informática", "babá eletrônica": "Casa",
                   "baba eletronica": "Casa", "aspirador": "Casa", "ventilador": "Casa", "cafeteira": "Cozinha",
                   "liquidificador": "Cozinha", "panela": "Cozinha", "fritadeira": "Cozinha", "air fryer": "Cozinha",
                   "furadeira": "Ferramentas", "parafusadeira": "Ferramentas", "bicicleta": "Esporte",
                   "halter": "Esporte", "brinquedo": "Brinquedos", "lego": "Brinquedos", "boneca": "Brinquedos",
                   "natal": "Casa", "lixeira": "Casa", "banheiro": "Casa", "pet": "Pet", "luminaria": "Casa",
                   "lampada": "Casa", "led": "Casa", "organizador": "Casa", "toalha": "Casa", "lencol": "Casa",
                   "travesseiro": "Casa", "edredom": "Casa", "cadeira": "Casa", "mesa": "Casa", "cortina": "Casa",
                   "tapete": "Casa", "cueca": "Moda", "calcinha": "Moda", "meia": "Moda", "vestido": "Moda",
                   "calca": "Moda", "bermuda": "Moda", "short": "Moda", "blusa": "Moda", "moletom": "Moda",
                   "chinelo": "Moda", "sapato": "Moda", "bolsa": "Moda", "oculos": "Moda", "gloss": "Beleza",
                   "batom": "Beleza", "serum": "Beleza", "creme": "Beleza", "shampoo": "Beleza", "maquiagem": "Beleza",
                   "hidratante": "Beleza", "protetor solar": "Beleza", "massageador": "Beleza", "barbeador": "Beleza",
                   "carrinho": "Brinquedos", "dinossauro": "Brinquedos", "controle remoto": "Brinquedos",
                   "pelucia": "Brinquedos", "quebra-cabeca": "Brinquedos", "camping": "Esporte", "pesca": "Esporte",
                   "garrafa": "Cozinha", "copo": "Cozinha", "pote": "Cozinha", "faca": "Cozinha", "frigideira": "Cozinha",
                   "smartwatch": "Eletrônicos", "camera": "Eletrônicos", "celular": "Celulares", "capinha": "Celulares",
                   "ps5": "Games", "xbox": "Games", "nintendo": "Games", "suplemento": "Esporte", "creatina": "Esporte",
                   "bebe": "Bebê", "berco": "Bebê", "infantil": "Bebê", "maternidade": "Bebê", "chupeta": "Bebê",
                   "cachorro": "Pet", "gato": "Pet", "caes": "Pet", "coleira": "Pet", "aquario": "Pet"}


def categoria_pelo_titulo(titulo):
    """Oferta de fora sem categoria: tenta adivinhar pelas palavras do título (termos de busca da
    Shopee + algumas palavras comuns). Só usa categorias que já existem na página."""
    t = " " + sem_acento(titulo or "") + " "
    existentes = set(TERMOS.values())
    for termo, cat in sorted(TERMOS.items(), key=lambda kv: -len(kv[0])):
        if " " + sem_acento(termo) in t:
            return cat
    for palavra, cat in sorted(PALAVRAS_EXTRAS.items(), key=lambda kv: -len(kv[0])):
        if " " + sem_acento(palavra) in t and cat in existentes:
            return cat
    return "Outros"


def ofertas_de_fora(agora):
    """Junta ofertas de outras lojas que o buscador do Mac envia para dados/<loja>_ofertas.json
    (mesmo formato do ofertas.json). Só usa arquivo atualizado nas últimas 26 horas e só os
    campos que a página mostra (a comissão, por exemplo, não vai para o site)."""
    juntas = []
    for arq in sorted((RAIZ / "dados").glob("*_ofertas.json")):
        try:
            dados = json.loads(arq.read_text(encoding="utf-8"))
            quando = datetime.fromisoformat(dados.get("atualizado", ""))
        except Exception as e:
            print(f"{arq.name}: ignorado ({e})")
            continue
        if quando.tzinfo is None:
            quando = quando.replace(tzinfo=BRT)
        if agora - quando > timedelta(hours=26):
            print(f"{arq.name}: velho demais ({dados.get('atualizado')}), ignorado")
            continue
        aceitas = 0
        for o in dados.get("ofertas", []):
            # promessa da página: só desconto comparado com o histórico do próprio anúncio.
            # Exceção (Gabi, 17/12): oferta sem histórico entra se tiver link de afiliado
            # ("afiliado": true) e desconto anunciado de 50%+; a página mostra "Desconto da loja".
            conferido = o.get("desconto_conferido") is True
            if not conferido and not (o.get("afiliado") is True and REGRAS["desconto_loja_minimo"]
                                      <= float(o.get("desc") or 0) <= REGRAS["desconto_loja_maximo"]):
                continue
            try:
                if not (o.get("link") and o.get("t") and float(o["hoje"]) < float(o["costume"])):
                    continue
            except (KeyError, TypeError, ValueError):
                continue
            item = {k: o.get(k) for k in CAMPOS_PAGINA}
            item["cat"] = item.get("cat") or categoria_pelo_titulo(item["t"])
            item["conferido"] = conferido
            juntas.append(item)
            aceitas += 1
        print(f"{arq.name}: {len(dados.get('ofertas', []))} ofertas lidas, {aceitas} aceitas")
    return juntas


def main():
    app_id, segredo = os.environ.get("SHOPEE_APP_ID"), os.environ.get("SHOPEE_SECRET")
    if not app_id or not segredo:
        print("Sem SHOPEE_APP_ID/SHOPEE_SECRET nos Secrets do GitHub: nada a fazer.")
        return 0
    agora = datetime.now(BRT)
    hoje = agora.date().isoformat()
    hist = json.loads(HISTORICO.read_text(encoding="utf-8")) if HISTORICO.exists() else {}
    anuncios = hist.setdefault("listings", {})

    lista = list(TERMOS)
    inicio = hist.get("proximo_termo", 0) % len(lista)
    termos = [lista[(inicio + i) % len(lista)] for i in range(min(REGRAS["termos_por_rodada"], len(lista)))]
    hist["proximo_termo"] = (inicio + len(termos)) % len(lista)

    lidos = erros = 0

    def guardar(n, cat):
        nonlocal lidos
        if not anuncio_bom(n):
            return
        chave = "shopee:" + str(n["itemId"])
        item = anuncios.setdefault(chave, {"t": "", "s": "shopee", "u": "", "d": {}})
        preco = float(n["priceMin"])
        item.update(t=(n.get("productName") or "")[:160], u=n["productLink"], a=n["offerLink"],
                    i=n.get("imageUrl") or "", r=n.get("ratingStar") or "",
                    visto=agora.isoformat(timespec="minutes"))
        try:
            dl = int(n.get("priceDiscountRate") or 0)
        except (TypeError, ValueError):
            dl = 0
        if dl > 0:
            item["dl"] = dl  # desconto anunciado pela loja hoje (%)
        else:
            item.pop("dl", None)
        item.setdefault("c", cat or categoria_pelo_titulo(item["t"]))  # categoria da 1ª vez que achou
        item["d"][hoje] = min(preco, item["d"].get(hoje, preco))
        lidos += 1

    comeco = time.time()
    for termo in termos:
        if time.time() - comeco > 9 * 60:
            print(f"tempo da busca por termo esgotado; parou antes de '{termo}'", flush=True)
            break
        try:
            nos = consultar(app_id, segredo, termo=termo)
        except Exception as e:
            erros += 1
            print(f"'{termo}': erro {e}")
            continue
        for n in nos:
            guardar(n, TERMOS[termo])
        time.sleep(1.5)

    # vitrine de afiliados da Shopee, sem termo: pega o que está vendendo, de qualquer categoria
    vitrine = 0
    for lista in (2, 0):
        for pagina in range(1, REGRAS["paginas_vitrine"] + 1):
            try:
                nos = consultar(app_id, segredo, lista=lista, pagina=pagina)
            except Exception as e:
                print(f"vitrine {lista} pág. {pagina}: erro {e}")
                break
            for n in nos:
                guardar(n, None)
            vitrine += len(nos)
            time.sleep(1.2)
            if len(nos) < 50 or time.time() - comeco > 16 * 60:
                break

    # link de afiliado da página de ofertas relâmpago da Shopee (para o botão no topo da página)
    relampago = None
    try:
        relampago = chamar(app_id, segredo, 'mutation{generateShortLink(input:{originUrl:"https://shopee.com.br/flash_sale",'
                           'subIds:["radar"]}){shortLink}}')["generateShortLink"]["shortLink"]
    except Exception as e:
        print(f"link das ofertas relâmpago: erro {e}")

    # limpa histórico antigo
    corte = (agora.date() - timedelta(days=REGRAS["guardar_dias"])).isoformat()
    for chave in list(anuncios):
        anuncios[chave]["d"] = {k: v for k, v in anuncios[chave]["d"].items() if k >= corte}
        if not anuncios[chave]["d"]:
            del anuncios[chave]

    # ofertas: preço visto nas últimas 24 h, bem abaixo do costume
    limite = (agora - timedelta(hours=24)).isoformat(timespec="minutes")
    ofertas = []
    for chave, item in anuncios.items():
        if not chave.startswith("shopee:"):
            continue  # outras lojas só guardam histórico (para o gráfico), as ofertas vêm de dados/*_ofertas.json
        if not item.get("a") or item.get("visto", "") < limite:
            item.pop("od", None)
            continue
        ultimo_dia = max(item["d"])
        preco = item["d"][ultimo_dia]
        ref = preco_de_costume(item["d"], ultimo_dia)
        conferido = bool(ref and ref >= REGRAS["costume_minimo"]
                         and (1 - preco / ref) * 100 >= REGRAS["desconto_minimo"])
        if not conferido:
            # sem histórico suficiente: entra só com desconto anunciado pela loja de 50%+ (como no ML)
            dl = item.get("dl", 0) if ultimo_dia == hoje else 0
            ref = preco / (1 - dl / 100) if 0 < dl < 95 else None
            if (not ref or dl < REGRAS["desconto_loja_minimo"] or dl > REGRAS["desconto_loja_maximo"]
                    or ref < REGRAS["costume_minimo"]):
                item.pop("od", None)  # deixou de ser oferta: o "desde" recomeça se voltar
                continue
        desconto = (1 - preco / ref) * 100
        item.setdefault("od", agora.isoformat(timespec="minutes"))
        try:
            nota = round(float(item.get("r") or 0), 1)
        except ValueError:
            nota = None
        ofertas.append({"t": item["t"], "loja": "Shopee", "cat": item.get("c") or "Outros",
                        "costume": round(ref, 2), "hoje": round(preco, 2), "link": item["a"],
                        "img": item.get("i") or "", "nota": nota, "desc": round(desconto),
                        "id": chave, "desde": item["od"], "conferido": conferido})
    # preço conferido no histórico vem primeiro; depois "desconto da loja" da Shopee e do ML,
    # intercalados (uma de cada loja) para nenhuma tomar a página sozinha
    conferidas = sorted([o for o in ofertas if o["conferido"]], key=lambda o: -o["desc"])
    de_fora = ofertas_de_fora(agora)
    conferidas += sorted([o for o in de_fora if o.get("conferido")], key=lambda o: -float(o.get("desc") or 0))
    filas = [sorted([o for o in ofertas if not o["conferido"]], key=lambda o: -o["desc"]),
             sorted([o for o in de_fora if not o.get("conferido")], key=lambda o: -float(o.get("desc") or 0))]
    da_loja = []
    while any(filas):
        for fila in filas:
            if fila:
                da_loja.append(fila.pop(0))
    ofertas = conferidas + da_loja
    # anúncios bloqueados à mão (ex.: desconto falso confirmado depois de um aviso dos visitantes)
    arq_bloq = RAIZ / "dados" / "bloqueados.json"
    bloqueados = set(json.loads(arq_bloq.read_text(encoding="utf-8")).get("ids", [])) if arq_bloq.exists() else set()
    ofertas = [o for o in ofertas if o.get("id") not in bloqueados]
    ofertas = ofertas[:REGRAS["max_ofertas"]]

    # guarda o preço do dia das ofertas de outras lojas, para o gráfico de 30 dias da página do produto
    for o in ofertas:
        if o.get("id", "").startswith("shopee:") or not o.get("id"):
            continue
        item = anuncios.setdefault(o["id"], {"t": "", "s": o["id"].split(":")[0], "u": "", "d": {}})
        item.update(t=o["t"][:160], i=o.get("img") or "", visto=agora.isoformat(timespec="minutes"))
        item["d"][hoje] = min(float(o["hoje"]), item["d"].get(hoje, float(o["hoje"])))

    HISTORICO.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    OFERTAS.write_text(json.dumps({"atualizado": agora.isoformat(timespec="minutes"), "exemplo": False,
                                   "relampago": relampago, "ofertas": ofertas}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(termos)} termos + vitrine ({vitrine} produtos), {lidos} anúncios lidos, {erros} erros, "
          f"{len(ofertas)} ofertas na página ({sum(o['conferido'] for o in ofertas)} com preço conferido, "
          f"{sum(o['loja'] == 'Shopee' for o in ofertas)} da Shopee).")
    return 1 if erros == len(termos) else 0


if __name__ == "__main__":
    sys.exit(main())
