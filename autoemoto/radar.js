// Radar Auto e Moto: votos e recados nas páginas de produto (a página principal tem o mesmo código embutido).
(function () {
  var SB = 'https://ucujbgkwzuednwfzhvbg.supabase.co', SBK = 'sb_publishable_MeKSVlQtUgXMzCJLf5g_fw_h4VbdPKx';
  function rpc(fn, corpo) {
    return fetch(SB + '/rest/v1/rpc/' + fn, {method: 'POST', headers: {apikey: SBK, 'Content-Type': 'application/json'}, body: JSON.stringify(corpo || {})});
  }
  var meus = {}; try { meus = JSON.parse(localStorage.getItem('votos') || '{}'); } catch (e) {}
  var aparelho = '';
  try { aparelho = localStorage.getItem('aparelho') || ''; if (!aparelho) { aparelho = crypto.randomUUID(); localStorage.setItem('aparelho', aparelho); } } catch (e) { aparelho = crypto.randomUUID(); }
  var ic = {
    '1': '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.2"/></svg>',
    '2': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8.7 3.6A6 6 0 0 1 18 8c0 4.3 1.2 6.6 2 7.6M6.3 6.3A6 6 0 0 0 6 8c0 7-3 9-3 9h14"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/><path d="m2 2 20 20"/></svg>',
    '-1': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.1 4.9A10 10 0 1 1 4.9 19.1"/><path d="M16.2 7.8A6 6 0 1 1 7.8 16.2"/><circle cx="12" cy="12" r="1.5"/><path d="m13 11 6-6"/></svg>'
  };
  var caixa = document.querySelector('.voto'), prova = document.querySelector('.prova');
  if (!caixa) return;
  var id = caixa.dataset.id, compras = 0;
  caixa.querySelectorAll('button').forEach(function (b) { b.insertAdjacentHTML('afterbegin', ic[b.dataset.v]); });
  function desenha() {
    caixa.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(meus[id] === +b.dataset.v)); });
    prova.hidden = !compras;
    prova.textContent = compras + (compras === 1 ? ' pessoa acertou no alvo' : ' pessoas acertaram no alvo');
  }
  rpc('contagens').then(function (r) { return r.ok ? r.json() : []; }).then(function (c) {
    c.forEach(function (x) { if (x.oferta_id === id) compras = x.compras; }); desenha();
  }).catch(desenha);
  caixa.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    var v = +b.dataset.v, antes = meus[id] || 0, novo = antes === v ? 0 : v;
    if (antes === 1) compras = Math.max(0, compras - 1);
    if (novo === 1) compras++;
    if (novo) meus[id] = novo; else delete meus[id];
    try { localStorage.setItem('votos', JSON.stringify(meus)); } catch (e2) {}
    rpc('votar', {p_oferta: id, p_aparelho: aparelho, p_voto: novo}).catch(function () {});
    desenha();
  });
  var dlg = document.getElementById('recado'), form = document.getElementById('recForm');
  document.querySelector('.recado-link').addEventListener('click', function (e) {
    form.reset(); document.getElementById('recOk').textContent = ''; document.getElementById('recEnviar').disabled = false;
    document.getElementById('recSobre').textContent = 'Sobre: ' + e.currentTarget.dataset.t; dlg.showModal();
  });
  document.getElementById('recFechar').addEventListener('click', function () { dlg.close(); });
  form.addEventListener('submit', function (e) {
    e.preventDefault(); var f = new FormData(form); document.getElementById('recEnviar').disabled = true;
    rpc('enviar_recado', {p_oferta: id, p_tipo: f.get('tipo'), p_texto: f.get('texto') || '', p_contato: f.get('contato') || ''})
      .then(function (r) { if (!r.ok) throw 0; document.getElementById('recOk').textContent = 'Recebido, obrigado! A gente confere em breve.'; setTimeout(function () { dlg.close(); }, 1800); })
      .catch(function () { document.getElementById('recOk').textContent = 'Não deu pra enviar agora. Tente de novo em instantes.'; document.getElementById('recEnviar').disabled = false; });
  });
})();
