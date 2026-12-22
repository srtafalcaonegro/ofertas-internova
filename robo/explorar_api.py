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

for nome, query in [
    ("raiz", '{__type(name:"Query"){fields{name args{name type{name kind ofType{name}}}}}}'),
    ("ProductOfferV2", '{__type(name:"ProductOfferV2"){fields{name}}}'),
    ("ShopeeOfferV2", '{__type(name:"ShopeeOfferV2"){fields{name}}}'),
    ("ShopOfferV2", '{__type(name:"ShopOfferV2"){fields{name}}}'),
    ("teste_desconto", '{productOfferV2(keyword:"air fryer",sortType:2,page:1,limit:3){nodes{itemId productName priceMin priceDiscountRate}}}'),
    ("teste_shopeeOffer", '{shopeeOfferV2(sortType:1,page:1,limit:5){nodes{offerName offerType offerLink imageUrl periodStartTime periodEndTime commissionRate}}}'),
    ("teste_listType", '{productOfferV2(listType:2,sortType:2,page:1,limit:3){nodes{itemId productName priceMin priceDiscountRate}}}'),
]:
    print("=====", nome)
    print(json.dumps(q(query), ensure_ascii=False)[:3000])
    time.sleep(2)
