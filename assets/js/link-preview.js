// 本文の内部リンクにマウスを置くと、リンク先の題・説明・画像を小さく見せる。
//
// 負担を抑えるための決まり:
// - PC だけ (hover できて細かいポインタを持つ端末)。タッチ端末では何もしない
// - 400ms 止まった時だけ取りに行く。通り過ぎただけでは通信しない
// - 1 ページ 1 回だけ取得し、結果は開いている間メモリに置く
// - ページ内アンカー・画像や PDF などのファイルは対象外
// - 外部リンクは、scripts/fetch_link_previews.py が事前に取得した OGP を
//   Hugo がページに埋め込んだもの (#link-preview-external) だけを出す。
//   閲覧時に外部サイトへは一切取りに行かない
// - 例外として github.com/nao1215/<repo> は、デプロイ時に取った GitHub の
//   repo 一覧 (ビルド時に作る小さな JSON) からカードを出す。
//   閲覧時に GitHub へは一切取りに行かない
(() => {
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
  if (!window.fetch || !window.DOMParser) return;

  const SITE_HOSTS = new Set(['debimate.jp', 'www.debimate.jp', location.hostname]);
  const FILE_EXT = /\.(png|jpe?g|gif|webp|avif|svg|pdf|zip|gz|xml|json|txt|mp4|webm)$/i;
  const SHOW_DELAY = 400;
  const HIDE_DELAY = 150;
  const cache = new Map();
  const ossURL = document.currentScript?.dataset.oss || '';
  let ossCatalog = null;
  let external = new Map();
  try {
    const list = JSON.parse(document.getElementById('link-preview-external')?.textContent || '[]');
    external = new Map(list.map(entry => [entry.href, entry]));
  } catch { /* 埋め込みが壊れていてもカードを出さないだけ */ }

  // 本番の絶対 URL も、手元のプレビューでは手元を見に行く。
  const toLocal = href => {
    const url = new URL(href, location.href);
    if (!SITE_HOSTS.has(url.hostname)) return null;
    return new URL(url.pathname + url.search, location.origin);
  };

  // github.com/nao1215/<repo> (その下の README やファイルも含む) なら repo 名。
  const ossRepo = href => {
    if (!ossURL) return '';
    const url = new URL(href, location.href);
    if (url.hostname !== 'github.com') return '';
    const m = url.pathname.match(/^\/nao1215\/([^/]+)/i);
    return m ? m[1].replace(/\.git$/, '').toLowerCase() : '';
  };

  const target = a => {
    if (a.closest('.link-card') || a.querySelector('img, svg, picture, video')) return null;
    const raw = a.getAttribute('href') || '';
    if (raw.startsWith('#') || a.hasAttribute('download')) return null;
    const repo = ossRepo(a.href);
    if (repo) return { repo };
    const ext = external.get(raw);
    if (ext) return { ext };
    const url = toLocal(a.href);
    if (!url || FILE_EXT.test(url.pathname)) return null;
    if (url.pathname === location.pathname) return null;
    return url;
  };

  const meta = (doc, prop) =>
    doc.querySelector(`meta[property="${prop}"]`)?.getAttribute('content')?.trim() || '';

  const loadOSS = repo => {
    ossCatalog ||= fetch(ossURL).then(res => (res.ok ? res.json() : {})).catch(() => ({}));
    return ossCatalog.then(catalog => {
      const p = catalog[repo];
      if (!p) return null;
      return { title: p.name, description: p.description, oss: p };
    });
  };

  const load = url => {
    if (url.repo) return loadOSS(url.repo);
    if (url.ext) return Promise.resolve(url.ext);
    const key = url.pathname;
    if (!cache.has(key)) {
      cache.set(key, fetch(url, { credentials: 'same-origin' })
        .then(res => {
          if (!res.ok || !(res.headers.get('content-type') || '').includes('text/html')) return null;
          return res.text();
        })
        .then(html => {
          if (!html) return null;
          const doc = new DOMParser().parseFromString(html, 'text/html');
          const title = meta(doc, 'og:title') || doc.title;
          if (!title) return null;
          const image = meta(doc, 'og:image');
          return {
            title,
            description: meta(doc, 'og:description'),
            image: image ? toLocal(image)?.href || '' : '',
          };
        })
        .catch(() => null));
    }
    return cache.get(key);
  };

  const box = document.createElement('div');
  box.className = 'link-preview';
  box.setAttribute('aria-hidden', 'true');
  box.hidden = true;
  document.body.appendChild(box);

  let current = null;
  let showTimer = 0;
  let hideTimer = 0;

  const render = data => {
    box.replaceChildren();
    if (data.image) {
      const img = document.createElement('img');
      img.className = 'link-preview-image';
      img.src = data.image;
      img.alt = '';
      img.decoding = 'async';
      img.addEventListener('error', () => img.remove());
      box.appendChild(img);
    }
    const body = document.createElement('div');
    body.className = 'link-preview-body';
    const title = document.createElement('div');
    title.className = 'link-preview-title';
    title.textContent = data.title;
    body.appendChild(title);
    if (data.oss) {
      const meta = document.createElement('div');
      meta.className = 'link-preview-meta';
      const dot = document.createElement('i');
      dot.className = 'oss-lang-dot';
      if (data.oss.color) dot.style.background = data.oss.color;
      if (data.oss.language) meta.append(dot, data.oss.language, '  ');
      meta.append(`★ ${data.oss.stars}`);
      if (data.oss.archived) meta.append('  アーカイブ済み');
      body.appendChild(meta);
    }
    if (data.site || data.fetched) {
      const meta = document.createElement('div');
      meta.className = 'link-preview-meta link-preview-source';
      const [y, m, d] = (data.fetched || '').split('-').map(Number);
      const fetched = y ? `${y}年${m}月${d}日取得` : '';
      meta.textContent = [data.site, fetched].filter(Boolean).join('・');
      body.appendChild(meta);
    }
    if (data.description) {
      const desc = document.createElement('div');
      desc.className = 'link-preview-desc';
      desc.textContent = data.description;
      body.appendChild(desc);
    }
    box.appendChild(body);
  };

  // リンクの下に出す。下が足りなければ上に出す。
  const place = a => {
    const rect = a.getClientRects()[0] || a.getBoundingClientRect();
    const width = box.offsetWidth;
    const height = box.offsetHeight;
    const gap = 8;
    let left = Math.min(rect.left, document.documentElement.clientWidth - width - gap);
    left = Math.max(gap, left);
    let top = rect.bottom + gap;
    if (top + height > window.innerHeight && rect.top - gap - height > 0) top = rect.top - gap - height;
    box.style.left = `${left + window.scrollX}px`;
    box.style.top = `${top + window.scrollY}px`;
  };

  const hide = () => {
    clearTimeout(showTimer);
    current = null;
    box.hidden = true;
  };

  const show = (a, url) => {
    clearTimeout(hideTimer);
    clearTimeout(showTimer);
    current = a;
    showTimer = setTimeout(async () => {
      const data = await load(url);
      if (current !== a || !data) return;
      render(data);
      box.hidden = false;
      place(a);
    }, SHOW_DELAY);
  };

  const scheduleHide = () => {
    clearTimeout(hideTimer);
    hideTimer = setTimeout(hide, HIDE_DELAY);
  };

  const content = document.querySelector('.post-content');
  if (!content) return;

  const enter = event => {
    const a = event.target.closest?.('a[href]');
    if (!a || !content.contains(a)) return;
    const url = target(a);
    if (url) show(a, url);
  };
  const leave = event => {
    const a = event.target.closest?.('a[href]');
    if (a && a === current && !a.contains(event.relatedTarget)) scheduleHide();
  };

  content.addEventListener('mouseover', enter);
  content.addEventListener('mouseout', leave);
  content.addEventListener('focusin', enter);
  content.addEventListener('focusout', leave);
  // 吹き出しに乗せている間は消さない (読み切れるように)。
  box.addEventListener('mouseenter', () => clearTimeout(hideTimer));
  box.addEventListener('mouseleave', scheduleHide);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') hide(); });
  window.addEventListener('scroll', () => { if (!box.hidden) hide(); }, { passive: true });
})();
