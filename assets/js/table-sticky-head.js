// 画面より縦に長い表は、スクロールしても見出しの行が画面の上に残るようにする。
// 表はテーマの指定で表自体が横スクロールする (display: block + overflow-x: auto) ので、
// th の position: sticky はページのスクロールに付いてこない。そこで見出しの行の複製を
// 画面の上端に固定して重ね、列の幅と横スクロールの位置を元の表に合わせる。
(() => {
  const tables = [...document.querySelectorAll('.post-content .table-wrap > table')]
    .filter(t => t.tHead);
  if (!tables.length) return;

  const heads = tables.map(table => {
    const box = document.createElement('div');
    box.className = 'table-sticky-head';
    box.setAttribute('aria-hidden', 'true');
    box.hidden = true;
    const copy = document.createElement('table');
    copy.append(table.tHead.cloneNode(true));
    box.append(copy);
    document.body.append(box);
    // 元の表を横にスクロールしたら、複製も同じだけずらす
    table.addEventListener('scroll', () => place(item), { passive: true });
    const item = { table, box, copy, active: false };
    return item;
  });

  // 列の幅を元の表に揃える (表示中だけ測る)
  const measure = item => {
    const src = item.table.tHead.rows[0].cells;
    const dst = item.copy.tHead.rows[0].cells;
    item.copy.style.width = `${item.table.scrollWidth}px`;
    for (let i = 0; i < src.length && i < dst.length; i++) {
      const w = `${src[i].getBoundingClientRect().width}px`;
      dst[i].style.width = w;
      dst[i].style.minWidth = w;
      dst[i].style.maxWidth = w;
    }
  };

  const place = item => {
    const { table, box, copy } = item;
    const rect = table.getBoundingClientRect();
    const headH = table.tHead.getBoundingClientRect().height;
    // 見出しが画面の上に隠れ、表の残りがまだ見えている間だけ出す
    const show = table.offsetHeight > window.innerHeight && rect.top < 0 && rect.bottom > headH * 2;
    if (show && !item.active) measure(item);
    item.active = show;
    box.hidden = !show;
    if (!show) return;
    box.style.left = `${rect.left}px`;
    box.style.width = `${table.clientWidth}px`;
    copy.style.transform = `translateX(${-table.scrollLeft}px)`;
  };

  let ticking = false;
  const update = () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      ticking = false;
      heads.forEach(place);
    });
  };

  window.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', () => {
    heads.forEach(item => { item.active = false; });
    update();
  }, { passive: true });
  update();
})();
