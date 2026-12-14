const toggle = document.querySelector('.menu-toggle');
const nav = document.querySelector('.nav');
toggle?.addEventListener('click', () => {
  const open = nav.classList.toggle('open');
  toggle.setAttribute('aria-expanded', String(open));
  toggle.textContent = open ? '×' : '☰';
});
nav?.querySelectorAll('a').forEach((a) =>
  a.addEventListener('click', () => {
    nav.classList.remove('open');
    toggle?.setAttribute('aria-expanded', 'false');
    if (toggle) toggle.textContent = '☰';
  })
);

// Lightbox for photos and Photo Poems
const lb = document.getElementById('lightbox');
const lbInner = lb?.querySelector('.lightbox-inner');
const lbImg = lb?.querySelector('.lightbox-img');
const lbTitle = lb?.querySelector('.lightbox-caption');
const lbMeta = lb?.querySelector('.lightbox-meta');
const lbPoem = lb?.querySelector('.lightbox-poem-text');
const lbClose = lb?.querySelector('.lightbox-close');

function openLightbox({ src, title, meta, poem }) {
  if (!lb || !lbImg) return;
  lbImg.src = src;
  lbImg.alt = title || '';
  if (lbTitle) lbTitle.textContent = title || '';
  if (lbMeta) lbMeta.textContent = meta || '';
  if (poem) {
    lbInner?.classList.add('has-poem');
    if (lbPoem) {
      lbPoem.textContent = poem;
      lbPoem.style.display = 'block';
    }
  } else {
    lbInner?.classList.remove('has-poem');
    if (lbPoem) {
      lbPoem.textContent = '';
      lbPoem.style.display = 'none';
    }
  }
  lb.classList.add('open');
  document.body.style.overflow = 'hidden';
}

function closeLightbox() {
  if (!lb) return;
  lb.classList.remove('open');
  document.body.style.overflow = '';
}

lbClose?.addEventListener('click', closeLightbox);
lb?.addEventListener('click', (e) => {
  if (e.target === lb) closeLightbox();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeLightbox();
});

document.querySelectorAll('[data-lightbox]').forEach((el) => {
  el.addEventListener('click', (e) => {
    e.preventDefault();
    openLightbox({
      src: el.dataset.src || el.querySelector('img')?.src || '',
      title: el.dataset.title || el.querySelector('strong')?.textContent || '',
      meta: el.dataset.meta || '',
      poem: el.dataset.poem || '',
    });
  });
});

document.querySelectorAll('[data-more-poems]').forEach((btn) =>
  btn.addEventListener('click', (e) => {
    e.preventDefault();
    const grid = document.querySelector(btn.dataset.morePoems);
    const extra = JSON.parse(btn.dataset.items || '[]');
    extra.forEach((p) => {
      const art = document.createElement('article');
      art.className = 'poem-card';
      art.innerHTML = `<div class="poem-card-frame"><img loading="lazy" src="${p.img}" alt="${p.title}"></div><div class="poem-card-body"><div class="poem-card-meta"><span>NO. ${p.num}</span><span>${p.meta}</span></div><h2>${p.title}</h2><p class="poem-stanza">${p.poem}</p><span class="poem-read-hint">작품 크게 보기 ↗</span></div>`;
      art.addEventListener('click', () =>
        openLightbox({ src: p.img, title: p.title, meta: `PHOTO POEM ${p.num} · ${p.meta}`, poem: p.poem })
      );
      grid.appendChild(art);
    });
    btn.closest('.section-more')?.remove();
  })
);

document.querySelectorAll('[data-more-essays]').forEach((btn) =>
  btn.addEventListener('click', (e) => {
    e.preventDefault();
    const list = document.querySelector(btn.dataset.moreEssays);
    const extra = JSON.parse(btn.dataset.items || '[]');
    extra.forEach((item) => {
      const art = document.createElement('article');
      art.className = 'essay-row';
      art.innerHTML = `<a class="essay-thumb" href="essay-view.html" aria-label="${item.title}"><img loading="lazy" src="${item.img}" alt="${item.title}"></a><div class="essay-copy"><div class="essay-meta"><span>${item.tag}</span><span>·</span><span>${item.date}</span></div><h2><a href="essay-view.html">${item.title}</a></h2><p>${item.desc}</p></div>`;
      list.appendChild(art);
    });
    btn.closest('.section-more')?.remove();
  })
);

document.querySelectorAll('[data-more]').forEach((btn) =>
  btn.addEventListener('click', () => {
    const grid = document.querySelector(btn.dataset.more);
    const extra = JSON.parse(btn.dataset.images);
    extra.forEach((item) => {
      const a = document.createElement('a');
      a.href = '#';
      a.dataset.lightbox = '1';
      a.dataset.src = item[0];
      a.dataset.title = item[1];
      a.dataset.meta = item[2];
      a.innerHTML = `<div class="image"><img loading="lazy" src="${item[0]}" alt="${item[1]}"></div><div class="meta"><strong>${item[1]}</strong><span>${item[2]}</span></div>`;
      a.addEventListener('click', (e) => {
        e.preventDefault();
        openLightbox({ src: item[0], title: item[1], meta: item[2] });
      });
      grid.appendChild(a);
    });
    btn.style.display = 'none';
  })
);
