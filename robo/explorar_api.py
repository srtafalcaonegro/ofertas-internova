"""Só leitura: lista o que a API de afiliados da Shopee oferece (nomes de consultas e campos). Não imprime chaves."""
import hashlib, json, os, time, urllib.request
API = "https://open-api.affiliate.shopee.com.br/graphql"
app_id, segredo = os.environ["SHOPEE_APP_ID"], os.environ["SHOPEE_SECRET"]

def q(query):
    payload = json.dumps({"query": query}, separators=(",", ":"))
    ts = int(time.time())
    sig = hashlib.sha256(f"{app_id}{ts}{payload}{segredo}".encode()).hexdigest()
    req = urllib.request.Request(API, data=payload.encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={sig}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        return {"erro": str(e)[:300]}

T='{nodes{itemId productName priceMin priceDiscountRate sales ratingStar} pageInfo{hasNextPage}}'
for nome, query in [
    ("campanhas_tipo1_relampago", '{shopeeOfferV2(keyword:"relampago",sortType:1,page:1,limit:20){nodes{offerName offerType offerLink periodStartTime periodEndTime commissionRate}}}'),
    ("campanhas_flash", '{shopeeOfferV2(keyword:"flash",sortType:1,page:1,limit:20){nodes{offerName offerType offerLink periodStartTime periodEndTime commissionRate}}}'),
    ("campanhas_todas_sort2", '{shopeeOfferV2(sortType:2,page:1,limit:50){nodes{offerName offerType periodStartTime periodEndTime commissionRate}}}'),
    ("lojas", '{shopOfferV2(sortType:2,page:1,limit:10){nodes{shopName commissionRate ratingStar shopType periodEndTime offerLink}}}'),
]+[("listType%d"%k, '{productOfferV2(listType:%d,sortType:2,page:1,limit:50)%s}'%(k,T)) for k in (0,1,2,3,4)]:
    print("=====", nome)
    r=q(query)
    if nome.startswith("listType") and "data" in r and r["data"].get("productOfferV2"):
        ns=r["data"]["productOfferV2"]["nodes"]
        ds=sorted([n.get("priceDiscountRate") or 0 for n in ns],reverse=True)
        print(len(ns),"itens; descontos:",ds[:25], "| exemplos:", [n["productName"][:40] for n in ns[:4]])
    else:
        print(json.dumps(r, ensure_ascii=False)[:2500])
    time.sleep(2)
