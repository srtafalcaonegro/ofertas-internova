/* Internova: efeitos visuais. Tudo desliga se a pessoa pediu menos movimento no aparelho. */
(() => {
  const calmo = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const toque = window.matchMedia('(hover: none)').matches;
  document.documentElement.classList.add('fx');

  /* 1. Entrada suave ao rolar */
  const alvos = document.querySelectorAll('.titulo, .cartao, .feat, .passo, .pacote, .faq details, .psi, .outros div, .print, .exemplo ul, .foto.banner, .passos-foto');
  if (calmo || !('IntersectionObserver' in window)) {
    alvos.forEach(el => el.classList.add('vis'));
  } else {
    alvos.forEach(el => {
      el.classList.add('rv');
      const irmaos = [...el.parentElement.children].filter(c => c.matches('.cartao, .passo, .pacote, details, .outros div'));
      const i = irmaos.indexOf(el);
      if (i > 0) el.style.transitionDelay = Math.min(i, 6) * 80 + 'ms';
    });
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { const t = e.target; t.classList.add('vis'); io.unobserve(t); setTimeout(() => { t.style.transitionDelay = ''; }, 1400); }
    }), { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    alvos.forEach(el => io.observe(el));
  }

  /* 2. Brilho que segue o mouse nos cartões */
  if (!toque) {
    document.querySelectorAll('.cartao, .pacote:not(.top), .passo, .outros div').forEach(el => {
      el.classList.add('luz');
      el.addEventListener('pointermove', ev => {
        const r = el.getBoundingClientRect();
        el.style.setProperty('--mx', ev.clientX - r.left + 'px');
        el.style.setProperty('--my', ev.clientY - r.top + 'px');
      });
    });
  }

  /* 3. Céu de estrelas no topo, com constelação perto do mouse */
  document.querySelectorAll('.abertura, .topo-pag').forEach(sec => {
    const cv = document.createElement('canvas');
    cv.className = 'ceu';
    cv.setAttribute('aria-hidden', 'true');
    sec.prepend(cv);
    const ctx = cv.getContext('2d');
    let W = 0, H = 0, dpr = 1, estrelas = [], mouse = null, vivo = true;
    const criar = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = sec.clientWidth; H = sec.clientHeight;
      cv.width = W * dpr; cv.height = H * dpr;
      cv.style.width = W + 'px'; cv.style.height = H + 'px';
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.round(Math.min(110, W * H / 9000));
      estrelas = Array.from({ length: n }, () => ({
        x: Math.random() * W, y: Math.random() * H,
        r: Math.random() * 1.3 + 0.3,
        f: Math.random() * Math.PI * 2, v: 0.6 + Math.random() * 1.4,
        vx: (Math.random() - 0.5) * 0.08, vy: (Math.random() - 0.5) * 0.08,
        nova: 0
      }));
    };
    const estrela4 = (x, y, r) => {
      ctx.beginPath();
      ctx.moveTo(x, y - r);
      ctx.quadraticCurveTo(x + r * 0.12, y - r * 0.12, x + r, y);
      ctx.quadraticCurveTo(x + r * 0.12, y + r * 0.12, x, y + r);
      ctx.quadraticCurveTo(x - r * 0.12, y + r * 0.12, x - r, y);
      ctx.quadraticCurveTo(x - r * 0.12, y - r * 0.12, x, y - r);
      ctx.fill();
    };
    const desenhar = t => {
      ctx.clearRect(0, 0, W, H);
      if (!calmo && Math.random() < 0.006) {
        const s = estrelas[(Math.random() * estrelas.length) | 0];
        if (s) s.nova = 1;
      }
      for (const s of estrelas) {
        if (!calmo) {
          s.x += s.vx; s.y += s.vy;
          if (s.x < 0) s.x = W; if (s.x > W) s.x = 0;
          if (s.y < 0) s.y = H; if (s.y > H) s.y = 0;
        }
        const brilho = calmo ? 0.6 : 0.35 + 0.35 * Math.sin(t / 1000 * s.v + s.f);
        ctx.fillStyle = `rgba(255,214,170,${brilho})`;
        ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
        if (s.nova > 0) {
          ctx.fillStyle = `rgba(255,184,107,${s.nova})`;
          estrela4(s.x, s.y, 3 + 9 * Math.sin(s.nova * Math.PI));
          s.nova -= 0.008;
        }
      }
      if (mouse) {
        const perto = estrelas.filter(s => Math.hypot(s.x - mouse.x, s.y - mouse.y) < 150);
        ctx.lineWidth = 0.7;
        for (let i = 0; i < perto.length; i++) {
          const a = perto[i];
          const da = Math.hypot(a.x - mouse.x, a.y - mouse.y);
          ctx.strokeStyle = `rgba(255,184,107,${0.45 * (1 - da / 150)})`;
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(mouse.x, mouse.y); ctx.stroke();
          for (let j = i + 1; j < perto.length; j++) {
            const b = perto[j], d = Math.hypot(a.x - b.x, a.y - b.y);
            if (d < 90) {
              ctx.strokeStyle = `rgba(255,184,107,${0.25 * (1 - d / 90)})`;
              ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
            }
          }
        }
      }
      if (!calmo && vivo) requestAnimationFrame(desenhar);
    };
    criar();
    const ro = new ResizeObserver(() => { criar(); if (calmo) desenhar(0); });
    ro.observe(sec);
    if (!toque) {
      sec.addEventListener('pointermove', ev => {
        const r = sec.getBoundingClientRect();
        mouse = { x: ev.clientX - r.left, y: ev.clientY - r.top };
      });
      sec.addEventListener('pointerleave', () => { mouse = null; });
    }
    const vis = new IntersectionObserver(es => {
      const antes = vivo; vivo = es[0].isIntersecting;
      if (vivo && !antes && !calmo) requestAnimationFrame(desenhar);
    });
    vis.observe(sec);
    requestAnimationFrame(desenhar);
  });

  /* 4. Palavra que se "decodifica" ao abrir */
  if (!calmo) {
    const chars = '!<>-_\\/[]{}=+*^?#01';
    document.querySelectorAll('[data-codigo]').forEach(el => {
      const final = el.textContent;
      let quadro = 0;
      const total = 36;
      const passo = () => {
        el.textContent = [...final].map((c, i) => {
          if (c === ' ') return c;
          return quadro / total > i / final.length ? c : chars[(Math.random() * chars.length) | 0];
        }).join('');
        if (++quadro <= total) setTimeout(passo, 40);
        else el.textContent = final;
      };
      setTimeout(passo, 500);
    });
  }

  /* 5. Terminal que inclina com o mouse */
  const term = document.querySelector('.term');
  const hero = document.querySelector('.abertura');
  if (term && hero && !calmo && !toque) {
    hero.addEventListener('pointermove', ev => {
      const r = hero.getBoundingClientRect();
      const x = (ev.clientX - r.left) / r.width - 0.5;
      const y = (ev.clientY - r.top) / r.height - 0.5;
      term.style.transform = `perspective(1000px) rotateY(${x * -8}deg) rotateX(${y * 6}deg)`;
    });
    hero.addEventListener('pointerleave', () => { term.style.transform = ''; });
  }

  /* 6. Botões magnéticos */
  if (!calmo && !toque) {
    document.querySelectorAll('.abertura .btn, .contato .btn').forEach(b => {
      b.addEventListener('pointermove', ev => {
        const r = b.getBoundingClientRect();
        const x = ev.clientX - r.left - r.width / 2, y = ev.clientY - r.top - r.height / 2;
        b.style.transform = `translate(${x * 0.18}px, ${y * 0.25}px)`;
      });
      b.addEventListener('pointerleave', () => { b.style.transform = ''; });
    });
  }

  /* 7. Barra de progresso de leitura */
  const barra = document.createElement('div');
  barra.className = 'progresso';
  barra.setAttribute('aria-hidden', 'true');
  document.body.appendChild(barra);
  const atualiza = () => {
    const h = document.documentElement.scrollHeight - innerHeight;
    barra.style.transform = `scaleX(${h > 0 ? scrollY / h : 0})`;
  };
  addEventListener('scroll', atualiza, { passive: true });
  atualiza();
})();
