// 本文の画像をクリックすると、画面いっぱいに拡大して見せる。
// 縮めて表示している画像 (元の画像か srcset の候補が表示幅より大きいもの) だけが対象。
// リンクの中の画像 (リンクカードなど) は、リンクの動作を優先して対象にしない。
// 拡大用の <dialog> は最初のクリックで作り、それまで DOM にも読み込みにも何も足さない。
(() => {
  if (typeof HTMLDialogElement !== 'function' || !HTMLDialogElement.prototype.showModal) return;
  // 本文の画像、記事の冒頭のカバー画像 (OGP 画像)、Games のカードの画像
  const SCOPE = '.post-content img, .post-single > .entry-cover img, .game-card img';
  const SKIP = 'a, .oss-card-awesome, .nav-preview, .yt-facade';
  // 拡大しても 15% 未満しか大きくならない画像は、開いても見え方が変わらない
  const GAIN = 1.15;
  let dialog;
  let zoomed;
  let caption;
  let opened = 0;

  const largestCandidate = img => {
    let best = img.naturalWidth || 0;
    for (const part of (img.getAttribute('srcset') || '').split(',')) {
      const m = part.trim().match(/\s(\d+)w$/);
      if (m) best = Math.max(best, Number(m[1]));
    }
    return best;
  };

  const captionOf = img => {
    const fig = img.closest('figure');
    return (fig && fig.querySelector('figcaption')?.textContent.trim()) || '';
  };

  // 拡大した時の表示幅 (px)。画面の 96% と、使える最大の画像の幅で頭打ちにする。
  const fitWidth = img => {
    const w = img.naturalWidth || Number(img.getAttribute('width')) || 0;
    const h = img.naturalHeight || Number(img.getAttribute('height')) || 0;
    if (!w || !h) return 0;
    const availW = window.innerWidth * 0.96;
    const availH = window.innerHeight * 0.96 - (captionOf(img) ? 64 : 0);
    return Math.min(largestCandidate(img), availW, availH * (w / h));
  };

  const zoomable = img => {
    if (!(img instanceof HTMLImageElement) || !img.matches(SCOPE) || img.closest(SKIP)) return false;
    if (/\.svg(?:$|[?#])/i.test(img.currentSrc || img.src)) return false;
    const shown = img.getBoundingClientRect().width;
    return shown > 0 && fitWidth(img) > shown * GAIN;
  };

  const build = () => {
    dialog = document.createElement('dialog');
    dialog.className = 'image-zoom';
    dialog.setAttribute('aria-label', '拡大した画像');
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'image-zoom-close';
    close.setAttribute('aria-label', '閉じる');
    close.textContent = '×';
    zoomed = document.createElement('img');
    zoomed.decoding = 'async';
    caption = document.createElement('p');
    caption.className = 'image-zoom-caption';
    dialog.append(close, zoomed, caption);
    // 画像を含め、どこを押しても閉じる。Esc はブラウザ標準で閉じる。
    dialog.addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => zoomed.removeAttribute('src'));
    document.body.append(dialog);
  };

  const open = img => {
    if (!dialog) build();
    const id = ++opened;
    // 手元にある画像を拡大後の幅ですぐ映し、大きい候補が読み込めたら差し替える
    zoomed.style.width = `${Math.round(fitWidth(img))}px`;
    zoomed.src = img.currentSrc || img.src;
    zoomed.alt = img.alt;
    const srcset = img.getAttribute('srcset');
    if (srcset) {
      const big = new Image();
      big.decoding = 'async';
      big.sizes = zoomed.style.width;
      big.srcset = srcset;
      big.onload = () => {
        if (dialog.open && id === opened) zoomed.src = big.currentSrc;
      };
    }
    const text = captionOf(img);
    caption.textContent = text;
    caption.hidden = !text;
    dialog.showModal();
  };

  document.addEventListener('pointerover', e => {
    // 画面の大きさで結果が変わるので、毎回判定し直す
    const img = e.target;
    if (img instanceof HTMLImageElement && img.matches(SCOPE)) {
      img.classList.toggle('is-zoomable', zoomable(img));
    }
  }, { passive: true });

  document.addEventListener('click', e => {
    const img = e.target;
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (!zoomable(img)) return;
    e.preventDefault();
    open(img);
  });
})();
