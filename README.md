# Ofertas Internova

Site estático de ofertas em https://ofertas.internova.com.br (GitHub Pages, ramo main, raiz).

- `index.html`: a página. Lê `ofertas.json` e mostra os cartões.
- `ofertas.json`: lista de ofertas. Por enquanto é exemplo; depois será atualizado por um robô.
- `style.css`, `effects.js`, `favicon.svg`: visual da Internova (cópia do site principal).
- `CNAME`: domínio do Pages.
- `robots.txt`: bloqueia o Google até as ofertas estarem ao vivo.

Nunca coloque chaves, senhas ou tokens neste repositório: ele é público.

## Robô das ofertas
- `robo/atualizar_ofertas.py` roda sozinho no GitHub Actions a cada 6 horas (`.github/workflows/ofertas.yml`).
- Usa a API de afiliados da Shopee. As chaves ficam em Settings > Secrets and variables > Actions, com os nomes `SHOPEE_APP_ID` e `SHOPEE_SECRET`.
- `dados/historico.json` guarda o preço de cada anúncio por dia (90 dias). O desconto é calculado contra esse histórico, não contra o "De:" da loja.
- Para rodar na hora: aba Actions > Atualizar ofertas > Run workflow.
