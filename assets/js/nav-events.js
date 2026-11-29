// サイト内のどの場所のリンクから次のページへ移ったかを、場所ごとのイベント名で GA4 に送る。
// イベント名ごとの件数は GA4 の設定を変えずに集計できる (移動先は link_url に入れる)。
// 回遊を増やす変更の前後で、どの場所が使われているかを比べるために使う。
(() => {
  // 上から順に判定する。404 の候補は「次に読む」と同じクラスも持つので先に置く。
  const PLACES = [
    ['.not-found-suggest', 'nav_404_suggest'],
    ['.related-posts', 'nav_related'],
    ['.paginav', 'nav_prev_next'],
    ['.post-content', 'nav_body'],
  ];
  // 「次に読む」などは https://debimate.jp/... の絶対 URL で書かれるので、canonical のドメインも同じサイトとみなす
  let site = location.origin;
  try {
    site = new URL(document.querySelector('link[rel="canonical"]')?.href || location.href).origin;
  } catch {
    site = location.origin;
  }
  document.addEventListener('click', e => {
    if (typeof window.gtag !== 'function') return;
    const link = e.target.closest?.('a[href]');
    if (!link) return;
    let url;
    try {
      url = new URL(link.href, location.href);
    } catch {
      return;
    }
    // 外部リンクは GA4 の拡張計測が数える。同じページ内の移動 (見出しへのリンク) は数えない。
    if ((url.origin !== location.origin && url.origin !== site) || url.pathname === location.pathname) return;
    const place = PLACES.find(([selector]) => link.closest(selector));
    if (place) window.gtag('event', place[1], { link_url: url.pathname });
  }, { capture: true });
})();
