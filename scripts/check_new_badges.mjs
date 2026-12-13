import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('../assets/js/new-badges.js', import.meta.url), 'utf8');
const badge = date => ({ dataset: { newDate: date }, hidden: true, matches: () => true });
function setup(dates, clock, lists = []) {
  const badges = dates.map(badge);
  let now = Date.parse(clock), mutation, timer;
  const events = {};
  const document = {
    body: {}, hidden: false,
    querySelectorAll: query => (query === '[data-new-limit]' ? lists : badges),
    addEventListener: (name, fn) => { events[name] = fn; },
  };
  vm.runInNewContext(source, {
    document, window: { addEventListener: (name, fn) => { events[name] = fn; } },
    Date: class extends Date { static now() { return now; } },
    MutationObserver: class { constructor(fn) { mutation = fn; } observe() {} },
    setTimeout(fn, delay) { timer = { fn, delay }; return 1; }, clearTimeout() {},
  });
  return { badges, events, document, get timer() { return timer; },
    setClock(value) { now = Date.parse(value); },
    add(date) { const item = badge(date); badges.push(item); mutation([{ addedNodes: [item] }]); return item; },
  };
}

test('Japan calendar days: today and day seven visible; old, future and missing dates hidden', () => {
  const env = setup(['2026-11-03', '2026-10-28', '2026-10-27', '2026-11-04', '', undefined], '2026-11-02T15:00:00Z');
  assert.deepEqual(env.badges.map(b => b.hidden), [false, false, true, true, true, true]);
});

test('inserted cards, midnight expiry and restored tabs use the current date', () => {
  const env = setup([], '2026-11-09T23:59:59+09:00');
  const item = env.add('2026-11-03');
  assert.equal(item.hidden, false);
  assert.equal(env.timer.delay, 1050);
  env.setClock('2026-11-10T00:00:00+09:00');
  env.timer.fn();
  assert.equal(item.hidden, true);
  const recent = env.add('2026-11-10');
  assert.equal(recent.hidden, false);
  env.setClock('2026-11-17T00:00:00+09:00');
  env.events.pageshow();
  assert.equal(recent.hidden, true);
  const latest = env.add('2026-12-01');
  env.setClock('2026-12-08T00:00:00+09:00');
  env.events.visibilitychange();
  assert.equal(latest.hidden, true);
});

test('Weeknotes can stay NEW for 10 days while other cards expire after 7', () => {
  const env = setup(['2026-11-03'], '2026-11-12T23:59:59+09:00');
  assert.equal(env.badges[0].hidden, true);
  env.badges[0].dataset.newDays = '10';
  env.events.pageshow();
  assert.equal(env.badges[0].hidden, false);
  env.setClock('2026-11-13T00:00:00+09:00');
  env.timer.fn();
  assert.equal(env.badges[0].hidden, true);
});

test('a home column shows NEW on its newest three eligible cards only', () => {
  const dates = ['2026-11-20', '2026-11-04', '2026-11-03', '2026-11-03', '2026-11-02', '2026-11-01'];
  let env;
  const column = { dataset: { newLimit: '3' }, querySelectorAll: () => env?.badges ?? [] };
  env = setup(dates, '2026-11-04T12:00:00+09:00', [column]);
  env.events.pageshow();
  // The future card does not use up the limit; the fourth eligible card is hidden.
  assert.deepEqual(env.badges.map(b => b.hidden), [true, false, false, false, true, true]);
  const later = env.add('2026-11-04');
  assert.equal(later.hidden, true);
});
