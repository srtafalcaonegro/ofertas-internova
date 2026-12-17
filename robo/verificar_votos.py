"""Confere os votos dos visitantes (Supabase) depois que o robô atualiza as ofertas.

Clique nenhum tira oferta do ar. Quando uma oferta junta 3+ alertas ("Não vale" + "Acabou")
e mais alertas do que compras, a página manda ela pro fim da lista com o selo "Em verificação".
Este script olha essas ofertas DEPOIS que o robô já conferiu o preço de novo:
- se a oferta saiu do ofertas.json, o próprio preço resolveu (subiu ou acabou): nada a fazer;
- se continua lá com alertas, abre um aviso (issue) no GitHub, que chega por e-mail para a dona do repo.
Usa só a chave pública do Supabase (a mesma da página). Não precisa de segredo.
"""
import json
import os
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SB = "https://ucujbgkwzuednwfzhvbg.supabase.co"
SBK = "sb_publishable_MeKSVlQtUgXMzCJLf5g_fw_h4VbdPKx"
ROTULO = "verificar-oferta"


def pedir(url, metodo="GET", corpo=None, cab=None):
    req = urllib.request.Request(url, method=metodo, headers=cab or {},
                                 data=json.dumps(corpo).encode() if corpo is not None else None)
    with urllib.request.urlopen(req, timeout=30) as r:
        txt = r.read().decode()
        return json.loads(txt) if txt else None


def main():
    contagens = pedir(SB + "/rest/v1/rpc/contagens", "POST", {},
                      {"apikey": SBK, "Content-Type": "application/json"}) or []
    ofertas = {o.get("id"): o for o in json.loads((RAIZ / "ofertas.json").read_text())["ofertas"]}
    suspeitas = []
    for c in contagens:
        alertas = c["naovale"] + c["avisos"]
        o = ofertas.get(c["oferta_id"])
        if o and alertas >= 3 and alertas > c["compras"]:
            suspeitas.append((o, c))
    print(f"{len(contagens)} ofertas com votos, {len(suspeitas)} em verificação")

    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not suspeitas or not token or not repo:
        return
    gh = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
          "Content-Type": "application/json"}
    abertas = pedir(f"https://api.github.com/repos/{repo}/issues?state=open&labels={ROTULO}&per_page=100",
                    cab=gh) or []
    ja = " ".join(i["title"] for i in abertas)
    for o, c in suspeitas:
        if o["id"] in ja:
            continue
        pct = round((1 - o["hoje"] / o["costume"]) * 100)
        corpo = (f"Visitantes marcaram esta oferta e o robô conferiu o preço de novo: ela continua na página.\n\n"
                 f"**{o['t']}** ({o['loja']})\n"
                 f"Hoje R$ {o['hoje']:.2f} · costuma custar R$ {o['costume']:.2f} · -{pct}%\n\n"
                 f"Votos (30 dias): Comprei {c['compras']} · Não vale {c['naovale']} · Acabou {c['avisos']}\n\n"
                 f"Link: {o['link']}\n\n"
                 "O que fazer: abra o link. Se o desconto não for real, peça ao Claude para bloquear este anúncio (ou ponha o id em dados/bloqueados.json). "
                 "Se estiver tudo certo, feche este aviso.")
        pedir(f"https://api.github.com/repos/{repo}/issues", "POST",
              {"title": f"Conferir oferta: {o['t'][:60]} [{o['id']}]", "body": corpo, "labels": [ROTULO]}, gh)
        print("aviso aberto:", o["id"])


if __name__ == "__main__":
    main()
