// Barra do topo: abre e fecha o menu de categorias e a busca do celular (HTML em robo/topo.py).
(function () {
  var topo = document.getElementById('topo');
  if (!topo) return;
  var abre = document.getElementById('tpAbre'), painel = document.getElementById('tpPainel');
  var lupa = document.getElementById('tpLupa'), busca = document.getElementById('tpBusca'), campo = document.getElementById('busca');
  function fotos() { topo.classList.add('fotos'); }
  function menu(sim) {
    if (sim) { fotos(); procurar(false); }
    topo.classList.toggle('aberto', sim);
    abre.setAttribute('aria-expanded', String(sim));
  }
  function procurar(sim) {
    if (sim) menu(false);
    busca.classList.toggle('aberta', sim);
    lupa.setAttribute('aria-expanded', String(sim));
    if (sim) campo.focus();
  }
  function aberto() { return topo.classList.contains('aberto'); }
  abre.addEventListener('pointerenter', fotos);
  abre.addEventListener('focus', fotos);
  abre.addEventListener('click', function () { menu(!aberto()); });
  lupa.addEventListener('click', function () { procurar(!busca.classList.contains('aberta')); });
  document.getElementById('tpFundo').addEventListener('click', function () { menu(false); });
  painel.addEventListener('click', function (e) { if (e.target.closest('a')) menu(false); });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (aberto()) { menu(false); abre.focus(); } else if (busca.classList.contains('aberta')) { procurar(false); lupa.focus(); }
  });
  // foco saiu da barra pelo teclado: fecha
  topo.addEventListener('focusout', function (e) { if (aberto() && e.relatedTarget && !topo.contains(e.relatedTarget)) menu(false); });
  window.addEventListener('pageshow', function (e) { if (e.persisted) menu(false); });
  // marca onde a pessoa está
  var aqui = location.pathname.replace(/index\.html$/, '');
  topo.querySelectorAll('.tp-nav a,.tp-links a,.tp-cats a').forEach(function (a) {
    if (a.getAttribute('href') === aqui) a.setAttribute('aria-current', 'page');
  });
  abre.classList.toggle('atual', /^\/(categoria|pokemon)\//.test(aqui));
})();
