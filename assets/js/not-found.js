// 404 のページで、URL の語に近いページを最大 4 件、カードで示す (layouts/404.html)。
// 英数字の語は単語単位で比べる (2-gram だと contact と contract のような部分一致まで拾う)。
// 区切りの無い日本語は、連続する 2 文字の組がどれだけ重なるかで比べる。
(() => {
  const script = document.currentScript;
  const box = document.querySelector('.not-found-suggest');
  if (!script || !box || !window.fetch) return;

  // URL によく出るが、ページを見分ける役に立たない語
  const NOISE = new Set(['post', 'posts', 'ja', 'en', 'notes', 'ml', 'weeknotes', 'tag', 'tags', 'category',
    'categories', 'page', 'index', 'htm', 'html', 'php', 'amp', 'feed', 'www', 'the', 'and', 'for']);
  const decode = s => {
    try { return decodeURIComponent(s); } catch { return s; }
  };
  // 語に分ける。英数字は 2 文字以上の単語、それ以外は連続する文字の塊。日付は捨てる。
  const words = s => decode(s).toLowerCase()
    .replace(/\d{4}[-/]\d{1,2}[-/]\d{1,2}/g, ' ')
    .match(/[a-z0-9]+|[^\sa-z0-9/_\-.,:;!?'"()[\]{}（）「」『』【】、。・：]+/g) || [];
  const grams = word => {
    const set = new Set();
    for (let i = 0; i < word.length - 1; i++) set.add(word.slice(i, i + 2));
    return set;
  };
  const isAscii = w => /^[a-z0-9]+$/.test(w);

  const suggest = () => {
    // ボットが叩く探りの URL (WordPress の管理画面・PHP など) には候補を出さない
    if (/\.(?:php|aspx?|cgi|env|ini|bak|sql)$|(?:^|\/)(?:wp-|xmlrpc|admin|login|\.git)/i.test(location.pathname)) return;
    const keep = w => !NOISE.has(w) && (isAscii(w) ? w.length >= 3 && !/^\d+$/.test(w) : w.length >= 2);
    // URL の最後の部分はページ固有の名前なので、セクション名などより 2 倍重く見る
    const segments = location.pathname.split('/').filter(Boolean);
    const last = segments.pop() || '';
    const query = [
      ...words(segments.join('/')).filter(keep).map(w => ({ w, weight: 1 })),
      ...words(last).filter(keep).map(w => ({ w, weight: 2 })),
    ];
    if (!query.length) return;
    const total = query.reduce((n, q) => n + q.weight, 0);

    // 1 ページの点数 = URL の語ごとの一致の割合 (0〜1) の重み付き平均
    const score = (asciiWords, text) => {
      let sum = 0;
      for (const { w, weight } of query) {
        let hit = 0;
        if (isAscii(w)) {
          if (asciiWords.has(w)) hit = 1;
          else if (w.length >= 4 && [...asciiWords].some(t => t.length >= 4 && (t.startsWith(w) || w.startsWith(t)))) hit = 0.8;
        } else {
          const g = grams(w);
          let n = 0;
          for (const x of g) if (text.includes(x)) n++;
          hit = n / g.size;
        }
        sum += hit * weight;
      }
      return sum / total;
    };

    fetch(script.dataset.pages)
      .then(res => (res.ok ? res.json() : []))
      .then(pages => {
        const scored = [];
        // [URL, タイトル, タグ, URL, タイトル, タグ, ...] の平らな配列 (layouts/404.html)
        for (let i = 0; i + 2 < pages.length; i += 3) {
          const [url, title, tags] = pages.slice(i, i + 3);
          const text = decode(`${url} ${title} ${tags}`).toLowerCase();
          const s = score(new Set(words(text).filter(isAscii)), text);
          // 語の半分を超えて当たったページだけを出す (セクション名だけの一致は 0.5 で落ちる)
          if (s > 0.5) scored.push({ url, title, s });
        }
        scored.sort((a, b) => b.s - a.s);
        // 「次に読む」と同じ 4 件にして、PC では 1 段に収める
        const picked = scored.slice(0, 4);
        if (!picked.length) return null;
        // 候補がある時だけカードの HTML を読み込む
        return fetch(script.dataset.cards)
          .then(res => (res.ok ? res.json() : []))
          .then(flat => {
            const cards = new Map();
            for (let i = 0; i + 1 < flat.length; i += 2) cards.set(flat[i], flat[i + 1]);
            const list = box.querySelector('.related-posts-list');
            list.innerHTML = picked.map(({ url }) => cards.get(url) || '').join('');
            box.hidden = !list.children.length;
          });
      })
      .catch(() => {});
  };

  // 一覧のページ送りは件数を変えると後ろのページが消える（Weeknotes を 1 回 4 週にした 2026-11-30 など）。
  // 消えたページ番号に来たら、その一覧の先頭へ移す
  const pager = location.pathname.match(/^(\/(?:weeknotes|post)\/)page\/\d+\/?$/);
  if (pager) {
    location.replace(pager[1]);
    return;
  }
  // WordPress 時代の URL の末尾に /embed/ などを付けたもの。外した URL に転送ページ (aliases) があれば移る。
  const tail = location.pathname.match(/^(\/.+\/)(?:embed|amp|feed)\/?$/);
  if (tail) {
    fetch(tail[1], { method: 'HEAD' })
      .then(res => {
        if (res.ok) location.replace(tail[1] + location.search + location.hash);
        else suggest();
      })
      .catch(suggest);
  } else {
    suggest();
  }
})();
