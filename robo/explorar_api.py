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
    ("link_relampago", 'mutation{generateShortLink(input:{originUrl:"https://shopee.com.br/flash_sale",subIds:["radar"]}){shortLink}}'),
    ("lt2_pag20", '{productOfferV2(listType:2,sortType:2,page:20,limit:50){nodes{itemId priceDiscountRate} pageInfo{page hasNextPage}}}'),
    ("lt0_pag60", '{productOfferV2(listType:0,sortType:2,page:60,limit:50){nodes{itemId priceDiscountRate} pageInfo{page hasNextPage}}}'),
    ("termo_sort_desconto?", '{productOfferV2(keyword:"fralda",sortType:2,page:1,limit:50){nodes{productName priceMin priceDiscountRate sales}}}'),
]:
    print("=====", nome); r=q(query); print(json.dumps(r, ensure_ascii=False)[:1500]); time.sleep(2)
