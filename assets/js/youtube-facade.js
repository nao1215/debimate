// YouTube のサムネイル (layouts/partials/youtube_facade.html) を押したら、本物のプレイヤーに差し替えて再生する。
// 再生しない読者には YouTube の読み込みが起きない。
(() => {
  document.addEventListener('click', e => {
    const button = e.target.closest?.('.yt-facade-play');
    if (!button) return;
    const url = new URL(button.dataset.src);
    url.searchParams.set('autoplay', '1');
    const frame = document.createElement('iframe');
    frame.src = url.href;
    frame.title = button.dataset.title || 'YouTube の動画';
    frame.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
    frame.allowFullscreen = true;
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    button.replaceWith(frame);
    frame.focus();
  });
})();
