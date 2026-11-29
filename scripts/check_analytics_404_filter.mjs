import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../assets/js/analytics-404-filter.js', import.meta.url), 'utf8');
function disabled(path) {
  const window = { location: { pathname: path } };
  vm.runInNewContext(source, { window, document: { currentScript: { dataset: { measurementId: 'G-TEST' } } } });
  return window['ga-disable-G-TEST'] === true;
}

test('exclude observed missing contact and CMS probes', () => {
  for (const path of ['/contact.php', '/corp/inquiry/', '/%E3%81%8A%E5%95%8F%E5%90%88%E3%81%9B',
    '/magento_version', '/layouts/System/VisitorIdentification.aspx',
    '/typo3/sysext/core/Resources/Public/Images/typo3_orange.svg', '/tags/login/log-in']) {
    assert.equal(disabled(path), true, path);
  }
});

test('retain genuine broken links and malformed URLs for diagnosis', () => {
  for (const path of ['/post/ja/missing-article/', '/tags/linux/page/2/',
    '/post/ja/magento_version/', '/contact-details/', '/post/old/_wp_link_placeholder', '/%ZZ']) {
    assert.equal(disabled(path), false, path);
  }
});

test('production 404 opts out before gtag, while ordinary pages remain tracked', () => {
  const error = readFileSync('public/404.html', 'utf8');
  const home = readFileSync('public/index.html', 'utf8');
  const match = error.match(/<script\b[^>]*data-measurement-id=["']?([^\s"'>]+)["']?[^>]*>([\s\S]*?)<\/script>/);
  assert.ok(match, '404 must contain the inline filter');
  assert.ok(error.indexOf(match[0]) < error.indexOf('googletagmanager.com/gtag/js?'));
  const window = { location: { pathname: '/contact.php' } };
  vm.runInNewContext(match[2], { window, document: { currentScript: { dataset: { measurementId: match[1] } } } });
  assert.equal(window[`ga-disable-${match[1]}`], true);
  assert.ok(!home.includes('data-measurement-id'));
  assert.ok(home.includes('googletagmanager.com/gtag/js?'));
});

// 全ページで gtag より前に動くボットの除外 (assets/js/analytics-bot-filter.js)
const botSource = readFileSync(new URL('../assets/js/analytics-bot-filter.js', import.meta.url), 'utf8');
function botDisabled({ width = 1920, height = 1080, referrer = '', webdriver = false } = {}, source = botSource, id = 'G-TEST') {
  const window = { screen: { width, height } };
  vm.runInNewContext(source, { window, navigator: { webdriver }, URL, document: { referrer, currentScript: { dataset: { gaId: id } } } });
  return window[`ga-disable-${id}`] === true;
}

test('exclude the bot groups observed in GA4', () => {
  assert.equal(botDisabled({ width: 800, height: 600 }), true);
  assert.equal(botDisabled({ width: 1600, height: 1600 }), true);
  assert.equal(botDisabled({ referrer: 'https://aocr.org/foo' }), true);
  assert.equal(botDisabled({ referrer: 'https://www.aocr.org/' }), true);
  assert.equal(botDisabled({ webdriver: true }), true);
});

test('keep ordinary readers tracked', () => {
  for (const c of [{}, { width: 390, height: 844 }, { width: 1600, height: 900 }, { width: 800, height: 1280 },
    { referrer: 'https://www.google.com/' }, { referrer: 'https://login.microsoftonline.com/' },
    { referrer: 'https://notaocr.org/' }, { referrer: 'not a url' }]) {
    assert.equal(botDisabled(c), false, JSON.stringify(c));
  }
});

test('production pages run the bot filter before gtag', () => {
  for (const file of ['public/index.html', 'public/404.html']) {
    const html = readFileSync(file, 'utf8');
    const match = html.match(/<script\b[^>]*data-ga-id=["']?([^\s"'>]+)["']?[^>]*>([\s\S]*?)<\/script>/);
    assert.ok(match, `${file} must contain the bot filter`);
    assert.ok(html.indexOf(match[0]) < html.indexOf('googletagmanager.com/gtag/js?'), file);
    assert.equal(botDisabled({ width: 800, height: 600 }, match[2], match[1]), true, file);
    assert.equal(botDisabled({}, match[2], match[1]), false, file);
  }
});
