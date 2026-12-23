"""Só leitura: descobre as categorias de auto e moto na API de afiliados da Shopee. Não imprime chaves."""
import collections, hashlib, json, os, time, urllib.request
API = "https://open-api.affiliate.shopee.com.br/graphql"
app_id, segredo = os.environ["SHOPEE_APP_ID"], os.environ["SHOPEE_SECRET"]
def q(query):
    payload = json.dumps({"query": query}, separators=(",", ":"))
    ts = int(time.time())
    sig = hashlib.sha256(f"{app_id}{ts}{payload}{segredo}".encode()).hexdigest()
    req = urllib.request.Request(API, data=payload.encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={sig}"})
    for t in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode())
            if not d.get("errors"): return d
        except Exception as e:
            d = {"erro": str(e)[:200]}
        time.sleep(4)
    return d
cont = collections.Counter(); nomes = collections.defaultdict(list)
for termo in ["capacete moto", "jaqueta motociclista", "bau moto", "pneu moto", "oleo motor", "aspirador automotivo",
              "central multimidia", "som automotivo", "cera automotiva", "capa banco carro", "camera de re", "suporte celular carro"]:
    d = q('{productOfferV2(keyword:%s,sortType:2,page:1,limit:20){nodes{productName productCatIds}}}' % json.dumps(termo))
    for n in (d.get("data") or {}).get("productOfferV2", {}).get("nodes", []):
        ids = n.get("productCatIds") or []
        for nivel, c in enumerate(ids[:2]):
            cont[(nivel, c)] += 1
            if len(nomes[(nivel, c)]) < 3: nomes[(nivel, c)].append(n["productName"][:40])
    time.sleep(1.5)
for k, v in cont.most_common(25):
    print("=====", k, v, nomes[k])
for c in [k[1] for k, _ in cont.most_common(6) if k[0] == 0][:2] + [k[1] for k, _ in cont.most_common(12) if k[0] == 1][:4]:
    d = q('{productOfferV2(productCatId:%d,sortType:2,page:1,limit:50){nodes{productName priceDiscountRate} pageInfo{hasNextPage}}}' % c)
    ns = (d.get("data") or {}).get("productOfferV2", {}).get("nodes", [])
    print("===== cat", c, len(ns), (d.get("data") or {}).get("productOfferV2", {}).get("pageInfo"), [n["productName"][:35] for n in ns[:5]], str(d.get("errors") or d.get("erro") or "")[:200])
    time.sleep(1.5)
