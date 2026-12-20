// gtag より前に全ページで動く。GA4 で見つけたボットの群れだけを計測から外し、数字を実態に近づける。
// 2026-11 時点の直近 90 日で、次の群れはどれもエンゲージメントがほぼ 0 だった。
// - 画面 800x600 と参照元 aocr.org: 同じ群れ (Chrome 146.0.0.0 の丸めた版・米国とシンガポール)
// - 画面 1600x1600: Chrome 99 で同じ地域からトップに直接来る群れ
// - 画面 1280x1200: 2026-12 に来た、シンガポールの Windows Chrome から direct で来る群れ（12-14〜12-20 の週に 135 人）
// 自動操作のブラウザ (navigator.webdriver) も外す。人の閲覧は外さないよう、条件は狭く保つ。
(() => {
  const id = document.currentScript.dataset.gaId;
  if (!id) return;
  const w = window.screen?.width;
  const h = window.screen?.height;
  let referrer = '';
  try {
    referrer = document.referrer ? new URL(document.referrer).hostname : '';
  } catch {
    referrer = '';
  }
  const bot = navigator.webdriver === true
    || (w === 800 && h === 600)
    || (w === 1600 && h === 1600)
    || (w === 1280 && h === 1200)
    || /(?:^|\.)aocr\.org$/.test(referrer);
  if (bot) window[`ga-disable-${id}`] = true;
})();
