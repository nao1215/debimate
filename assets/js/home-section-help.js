// 区分の見出しの「?」（layouts/partials/home_section_heading.html）。タップで説明を開け閉めし、
// 外を押すか Esc で閉じる。マウスを載せた時と Tab で選んだ時は CSS だけで出る。
document.addEventListener('click', (event) => {
  const button = event.target.closest?.('.home-section-help');
  document.querySelectorAll('.home-section-help[aria-expanded="true"]').forEach((open) => {
    if (open !== button) open.setAttribute('aria-expanded', 'false');
  });
  if (button) button.setAttribute('aria-expanded', String(button.getAttribute('aria-expanded') !== 'true'));
});
document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  document.querySelectorAll('.home-section-help[aria-expanded="true"]').forEach((open) => open.setAttribute('aria-expanded', 'false'));
});
