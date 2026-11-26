'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const api = require('../docs/assets/probability.js');
const models = ['return-first', 'draw-first'];
function near(actual, expected, eps = 1e-12) {
  assert.ok(Number.isFinite(actual) && Math.abs(actual - expected) <= eps, `${actual} != ${expected} (tol ${eps})`);
}
function choose(n, k) {
  if (k < 0 || k > n) return 0n;
  k = Math.min(k, n - k); let v = 1n;
  for (let i = 1; i <= k; i++) v = v * BigInt(n - k + i) / BigInt(i);
  return v;
}
function gcd(a, b) { while (b) [a, b] = [b, a % b]; return a; }
function fraction(n, d = 1n) { const g = gcd(n, d); return [n / g, d / g]; }
const zero = [0n, 1n], one = [1n, 1n];
function plus(a, b) { return fraction(a[0] * b[1] + b[0] * a[1], a[1] * b[1]); }
function times(a, b) { return fraction(a[0] * b[0], a[1] * b[1]); }
function numeric(a) { return Number(a[0]) / Number(a[1]); }
function exactHG(N, K, n, k) { return fraction(choose(K, k) * choose(N - K, n - k), choose(N, n)); }
function exactSingle({ N, K, h, r, d, t, model }) {
  const memo = new Map();
  function follow(k, remaining) {
    if (k >= t) return one;
    if (!remaining) {
      let p = zero;
      for (let x = Math.max(0, t - k); x <= Math.min(d, K - k); x++) p = plus(p, exactHG(N - h, K - k, d, x));
      return p;
    }
    const key = `${k}/${remaining}`; if (memo.has(key)) return memo.get(key);
    let p = zero;
    for (let x = 0; x <= h; x++) {
      const q = model === 'return-first' ? exactHG(N, K, h, x) : exactHG(N - h, K - k, h, x);
      if (q[0]) p = plus(p, times(q, follow(x, remaining - 1)));
    }
    memo.set(key, p); return p;
  }
  let p = zero;
  for (let k = 0; k <= h; k++) { const q = exactHG(N, K, h, k); if (q[0]) p = plus(p, times(q, follow(k, r))); }
  return p;
}
function subsets(cards, n) {
  const out = [];
  function walk(start, left, current) {
    if (!left) { out.push(current.slice()); return; }
    for (let i = start; i <= cards.length - left; i++) { current.push(cards[i]); walk(i + 1, left - 1, current); current.pop(); }
  }
  walk(0, n, []); return out;
}
// Physical, uniquely identified cards: no count-state formulas from the module.
function enumerateSingle({ N, K, h, r, d, t, model, P, W, event }) {
  const deck = Array.from({ length: N }, (_, i) => i);
  function won(hand) {
    if (!event) return hand.filter(i => i < K).length >= t;
    const p = hand.filter(i => i < P).length, w = hand.filter(i => i >= P && i < P + W).length;
    return event === 'union' ? p + w >= 2 : event === 'same-kind' ? p >= 2 || w >= 2 : p >= 1 && w >= 1;
  }
  function visit(hand, remaining) {
    if (won(hand)) return one;
    if (remaining) {
      const pool = model === 'return-first' ? deck : deck.filter(i => !hand.includes(i));
      const offered = subsets(pool, h); let total = zero;
      for (const next of offered) total = plus(total, visit(next, remaining - 1));
      return times(total, fraction(1n, BigInt(offered.length)));
    }
    if (event) return zero;
    const extras = subsets(deck.filter(i => !hand.includes(i)), d);
    return fraction(BigInt(extras.filter(extra => won(hand.concat(extra))).length), BigInt(extras.length));
  }
  const initial = subsets(deck, h); let total = zero;
  for (const hand of initial) total = plus(total, visit(hand, r));
  return times(total, fraction(1n, BigInt(initial.length)));
}
function enumerateRace(opts) {
  const { N, KA, KG, h, model, refreshes, order, farmerPolicy, d } = opts;
  const deck = Array.from({ length: N }, (_, i) => i), sums = { landlordAK: zero, farmerGood: [zero, zero], bothFarmersGood: zero, joint: zero };
  const schedule = [];
  for (let round = 0; round < Math.max(...refreshes); round++) for (const i of order) if (round < refreshes[i]) schedule.push(i);
  const a = hand => hand.filter(i => i < KA).length;
  const g = hand => hand.filter(i => i >= KA && i < KA + KG).length;
  function stopped(hand, seat) { return seat === 0 || farmerPolicy === 'ak-only' ? a(hand) > 0 : g(hand) >= 2 || (farmerPolicy === 'defense-or-ak' && a(hand) > 0); }
  function finish(hands, weight) {
    const pool = deck.filter(i => !hands.some(hand => hand.includes(i))), extras = subsets(pool, d);
    const l = fraction(BigInt(extras.filter(e => a(hands[0].concat(e)) > 0).length), BigInt(extras.length));
    const first = g(hands[1]) >= 2, second = g(hands[2]) >= 2;
    sums.landlordAK = plus(sums.landlordAK, times(weight, l));
    if (first) sums.farmerGood[0] = plus(sums.farmerGood[0], weight);
    if (second) sums.farmerGood[1] = plus(sums.farmerGood[1], weight);
    if (first && second) { sums.bothFarmersGood = plus(sums.bothFarmersGood, weight); sums.joint = plus(sums.joint, times(weight, l)); }
  }
  function step(hands, slot, weight) {
    if (slot === schedule.length) { finish(hands, weight); return; }
    const seat = schedule[slot];
    if (stopped(hands[seat], seat)) { step(hands, slot + 1, weight); return; }
    const pool = deck.filter(i => !hands.some((hand, s) => (s !== seat || model === 'draw-first') && hand.includes(i)));
    const choices = subsets(pool, h), w = times(weight, fraction(1n, BigInt(choices.length)));
    for (const hand of choices) { const next = hands.slice(); next[seat] = hand; step(next, slot + 1, w); }
  }
  function deal(hands, weight) {
    if (hands.length === 3) { step(hands, 0, weight); return; }
    const pool = deck.filter(i => !hands.some(hand => hand.includes(i))), choices = subsets(pool, h);
    for (const hand of choices) deal(hands.concat([hand]), times(weight, fraction(1n, BigInt(choices.length))));
  }
  deal([], one); return sums;
}

test('UMD exports through Node, browser global, and AMD', () => {
  const source = fs.readFileSync(path.join(__dirname, '../docs/assets/probability.js'), 'utf8');
  const browser = {}; vm.runInNewContext(source, browser);
  assert.equal(typeof browser.SGSProbability.successProbability, 'function');
  near(browser.SGSProbability.successProbability({ N: 10, K: 1, h: 2 }), 0.2);
  let amd; const define = (deps, factory) => { amd = factory(); }; define.amd = {};
  vm.runInNewContext(source, { define }); assert.equal(typeof amd.multiPlayerRace, 'function');
  assert.ok(Object.isFrozen(api));
});

test('hypergeometric normalization and every small-deck PMF against exact BigInt combinations', () => {
  for (let N = 0; N <= 14; N++) for (let K = 0; K <= N; K++) for (let n = 0; n <= N; n++) {
    const q = api.hypergeomDistribution(N, K, n);
    near(q.reduce((a, b) => a + b, 0), 1);
    for (let k = 0; k <= n; k++) near(q[k], numeric(exactHG(N, K, n, k)));
  }
});

test('large-population mode recurrence preserves mass and rare direct tails', () => {
  for (const [N, K, n] of [[10000, 5000, 5000], [10000, 2, 30], [10000, 9998, 30], [10000, 5000, 30]]) {
    const q = api.hypergeomDistribution(N, K, n); near(q.reduce((a, b) => a + b, 0), 1);
    assert.ok(q.every(p => p >= 0 && p <= 1));
  }
  const rare = api.hypergeomTail(10000, 30, 30, 30), exact = 1 / Number(choose(10000, 30));
  assert.ok(rare > 0); near(rare / exact, 1, 2e-14);
  const options = { N: 10000, K: 30, h: 30, r: 0, d: 0, t: 30 };
  near(api.successProbability(options) / exact, 1, 2e-14);
});

test('multicategory normalization and rational combinatorial values', () => {
  for (let a = 0; a <= 4; a++) for (let b = 0; b <= 4; b++) for (let c = 0; c <= 3; c++) {
    for (let n = 0; n <= Math.min(4, a + b + c); n++) {
      const q = api.multiHypergeomDistribution([a, b, c], n);
      near(q.reduce((s, e) => s + e.probability, 0), 1);
      for (const e of q) {
        const [x, y, z] = e.counts, expected = numeric(fraction(choose(a, x) * choose(b, y) * choose(c, z), choose(a + b + c, n)));
        near(e.probability, expected); near(api.multiHypergeom([a, b, c], n, e.counts), expected);
      }
    }
  }
  near(api.multiHypergeom([2, 2, 2, 2], 4, [1, 1, 1, 1]), 16 / 70);
  near(api.multiHypergeom([2, 2], 2, [1, 0]), 0);
  near(api.multiHypergeom([2, 2], 3, [3, 0]), 0);
});

test('r=0 means one hand plus final draws; both mechanisms agree with a combined sample', () => {
  for (const model of models) for (let t = 1; t <= 5; t++) {
    const opts = { N: 13, K: 5, h: 3, r: 0, d: 2, t, model };
    near(api.successProbability(opts), api.hypergeomTail(13, 5, 5, t));
    near(api.successProbability(opts), numeric(exactSingle(opts)));
  }
});

test('t=0 is certain under both mechanisms and every valid opponent mode', () => {
  const cases = [
    { N: 6, K: 0, h: 4, r: 7, d: 0, opponents: 'none' },
    { N: 6, K: 3, h: 4, r: 7, d: 0, opponents: 'fixed', o: 2, b: 2 },
    { N: 6, K: 3, h: 4, r: 7, d: 0, opponents: 'random', o: 2 },
    { N: 1, K: 0, h: 0, r: 0, d: 1, opponents: 'none' }
  ];
  for (const model of models) for (const options of cases) {
    assert.equal(api.successProbability({ ...options, t: 0, model }), 1);
  }
  for (const model of models) {
    const options = { N: 6, K: 0, h: 4, r: 7, d: 0, t: 0, model };
    near(api.successProbability(options), numeric(exactSingle(options)));
    near(api.successProbability(options), numeric(enumerateSingle(options)));
  }
});

test('t=0 still validates card supply, integers, mechanisms and opponent counts', () => {
  const options = { N: 6, K: 3, h: 4, r: 7, d: 0, t: 0 };
  for (const patch of [{ h: 7 }, { d: 3 }, { r: -1 }, { r: 1.5 }, { model: 'bad' },
    { opponents: 'bad' }, { opponents: 'none', o: 1 }, { opponents: 'random', o: 2, b: 1 },
    { opponents: 'fixed', o: 4, b: 0 }, { opponents: 'fixed', o: 2, b: 3 }]) {
    assert.throws(() => api.successProbability({ ...options, ...patch }), { name: 'RangeError' });
  }
});

test('seven extra refreshes mean eight candidate hands, not seven', () => {
  const N = 160, K = 2, h = 4, d = 3, r = 7;
  const q0 = Number(choose(N - K, h)) / Number(choose(N, h));
  const drawFail = Number(choose(N - h - K, d)) / Number(choose(N - h, d));
  near(api.successProbability({ N, K, h, d, r, model: 'return-first' }), 1 - q0 ** 8 * drawFail);
  const refreshFail = Number(choose(N - h - K, h)) / Number(choose(N - h, h));
  near(api.successProbability({ N, K, h, d, r, model: 'draw-first' }), 1 - q0 * refreshFail ** 7 * drawFail);
});

test('at least one, at least two, and general t have exact rational small-deck references', () => {
  for (const model of models) for (const t of [1, 2, 3, 4]) for (const d of [0, 1, 2]) for (const r of [0, 1, 2, 5]) {
    const opts = { N: 9, K: 4, h: 3, r, d, t, model };
    near(api.successProbability(opts), numeric(exactSingle(opts)));
  }
});

test('individual-card exhaustive enumeration verifies repeats, stopping, and final ownership', () => {
  for (const model of models) for (const t of [1, 2, 3]) {
    const opts = { N: 6, K: 3, h: 2, r: 2, d: 1, t, model };
    const brute = enumerateSingle(opts), rational = exactSingle(opts);
    assert.deepEqual(brute, rational); near(api.successProbability(opts), numeric(brute));
  }
});

test('t>=2 draw-first uses changing count states, not a constant failure-probability power', () => {
  const opts = { N: 10, K: 4, h: 3, r: 3, d: 0, t: 2, model: 'draw-first' };
  const actual = api.successProbability(opts), naive = 1 - (1 - api.hypergeomTail(10, 4, 3, 2)) ** 4;
  near(actual, numeric(exactSingle(opts))); assert.ok(Math.abs(actual - naive) > 0.01);
  // Failed hands with k=0 versus k=1 have different transition laws.
  assert.notEqual(api.hypergeomTail(7, 4, 3, 2), api.hypergeomTail(7, 3, 3, 2));
  for (let old = 0; old < 2; old++) near(api.hypergeomDistribution(7, 4 - old, 3).reduce((a, b) => a + b, 0), 1);
});

test('previous discarded hands return; permanent exclusion is a different counterexample', () => {
  const opts = { N: 8, K: 1, h: 2, r: 2, d: 0, t: 1, model: 'draw-first' };
  const actual = api.successProbability(opts);
  near(actual, 2 / 3); near(actual, numeric(enumerateSingle(opts)));
  const permanent = 6 / 8; assert.ok(Math.abs(actual - permanent) > 0.08);
  // With a single target, after two failed hands a specific card from the first
  // hand is back in the next free pool (whereas no adjacent hand can repeat it).
  assert.ok(subsets([0, 1, 4, 5, 6, 7], 2).some(hand => hand.includes(0)));
});

test('35-card permanent-exclusion scenario is only sensitivity, not either real model', () => {
  const opts = { N: 160, K: 2, h: 4, r: 7, d: 3, t: 1 };
  const counterexample = api.hypergeomTail(160, 2, 35, 1);
  assert.ok(counterexample > api.successProbability({ ...opts, model: 'draw-first' }));
  assert.ok(counterexample > api.successProbability({ ...opts, model: 'return-first' }));
});

test('K=0, all targets, impossible t, empty hand, r=0, and exhausted free pool', () => {
  for (const model of models) {
    near(api.successProbability({ N: 20, K: 0, h: 4, r: 50, d: 3, model }), 0);
    near(api.successProbability({ N: 20, K: 20, h: 4, r: 50, d: 3, t: 7, model }), 1);
    near(api.successProbability({ N: 20, K: 3, h: 4, r: 50, d: 3, t: 4, model }), 0);
    near(api.successProbability({ N: 20, K: 10, h: 4, r: 50, d: 3, t: 8, model }), 0);
    near(api.successProbability({ N: 5, K: 2, h: 0, r: 50, d: 2, t: 1, model }), 0.7);
    near(api.successProbability({ N: 4, K: 2, h: 4, r: 0, d: 0, t: 2, model }), 1);
    near(api.successProbability({ N: 4, K: 2, h: 2, r: 0, d: 2, t: 2, model }), 1);
  }
});

test('three farmer events differ and direct rational single-hand counts agree', () => {
  const options = { N: 10, P: 3, W: 2, h: 3, r: 0 };
  const values = {};
  for (const event of ['union', 'same-kind', 'one-each']) {
    values[event] = api.farmerProbability({ ...options, event });
    near(values[event], numeric(enumerateSingle({ ...options, event, model: 'return-first' })));
  }
  near(values.union, api.hypergeomTail(10, 5, 3, 2));
  assert.ok(values.union > values['same-kind'] && values.union > values['one-each']);
  assert.notEqual(values['same-kind'], values['one-each']);
  // The latter two events overlap when h>=3; adding them double-counts.
  assert.ok(values['same-kind'] + values['one-each'] > values.union);
});

test('farmer identity enumeration verifies all three events and both refresh mechanisms', () => {
  for (const model of models) for (const event of ['union', 'same-kind', 'one-each']) {
    const opts = { N: 6, P: 2, W: 1, h: 2, r: 2, event, model };
    near(api.farmerProbability(opts), numeric(enumerateSingle(opts)));
  }
});

test('farmer union equals generic t=2 DP; events have sensible zero/all boundaries', () => {
  for (const model of models) for (let r = 0; r <= 7; r++) {
    near(api.farmerProbability({ N: 160, P: 12, W: 7, h: 4, r, model, event: 'union' }),
      api.successProbability({ N: 160, K: 19, h: 4, r, d: 0, t: 2, model }));
    near(api.farmerProbability({ N: 10, P: 0, W: 0, h: 2, r, model }), 0);
    near(api.farmerProbability({ N: 10, P: 10, W: 0, h: 2, r, model }), 1);
    near(api.farmerProbability({ N: 10, P: 10, W: 0, h: 2, r, model, event: 'one-each' }), 0);
    near(api.farmerProbability({ N: 10, P: 5, W: 5, h: 1, r, model }), 0);
  }
});

test('fixed opponents exactly reduce available N and K, including all targets locked', () => {
  for (const model of models) for (const b of [0, 1, 2]) {
    const opts = { N: 160, K: 2, h: 4, r: 7, d: 3, t: 1, model, opponents: 'fixed', o: 8, b };
    near(api.successProbability(opts), api.successProbability({ ...opts, N: 152, K: 2 - b, opponents: 'none', o: 0, b: 0 }));
    if (b === 2) near(api.successProbability(opts), 0);
  }
  assert.notEqual(api.successProbability({ N: 160, K: 2, r: 7, d: 3 }), api.successProbability({ N: 160, K: 2, r: 7, d: 3, opponents: 'fixed', o: 8, b: 0 }));
});

test('random opponents use the full hypergeometric B mixture, independently rational checked', () => {
  for (const model of models) {
    const opts = { N: 12, K: 6, h: 2, r: 3, d: 1, t: 2, model, opponents: 'random', o: 4 };
    let mixed = zero;
    for (let b = 0; b <= 4; b++) mixed = plus(mixed, times(exactHG(12, 6, 4, b), exactSingle({ ...opts, N: 8, K: 6 - b })));
    const actual = api.successProbability(opts); near(actual, numeric(mixed));
    const plugMean = api.successProbability({ ...opts, opponents: 'fixed', b: 2 });
    assert.ok(Math.abs(actual - plugMean) > 0.005);
    for (let r = 0; r <= 7; r++) {
      const publicOpts = { N: 160, K: 2, h: 4, r, d: 3, t: 1, model, opponents: 'random', o: 8 };
      const weights = api.hypergeomDistribution(160, 2, 8);
      const expected = weights.reduce((total, weight, b) => total + (weight === 0 ? 0 : weight * api.successProbability({ ...publicOpts, opponents: 'fixed', b })), 0);
      near(api.successProbability(publicOpts), expected);
    }
  }
});

test('random locked opponents r=0 equal the original marginal, and N161 is supported', () => {
  for (const model of models) {
    near(api.successProbability({ N: 30, K: 8, h: 4, r: 0, d: 3, t: 3, opponents: 'random', o: 8, model }), api.hypergeomTail(30, 8, 7, 3));
    const value = api.successProbability({ N: 161, K: 2, h: 4, r: 7, d: 3, model }); assert.ok(value > 0 && value < 1);
  }
});

test('pure AK shared race matches exact physical-card enumeration for order and d', () => {
  for (const model of models) for (const order of [[0, 1, 2], [2, 1, 0]]) {
    const opts = { N: 5, KA: 1, KG: 0, h: 1, refreshes: [1, 1, 1], order, d: 1, farmerPolicy: 'ak-only', model };
    const actual = api.multiPlayerRace(opts), brute = enumerateRace(opts);
    near(actual.landlordAK, numeric(brute.landlordAK));
    near(actual.farmerGood[0], 0); near(actual.farmerGood[1], 0); near(actual.joint, 0);
    for (const mass of actual.massByStep) near(mass, 1);
  }
});

test('two-category shared race physical enumeration verifies retained opponents and farmer policies', () => {
  for (const model of models) for (const farmerPolicy of ['defense-only', 'defense-or-ak', 'ak-only']) {
    const opts = { N: 8, KA: 1, KG: 4, h: 2, refreshes: [1, 0, 0], order: [0, 1, 2], d: 1, farmerPolicy, model };
    const actual = api.multiPlayerRace(opts), brute = enumerateRace(opts);
    near(actual.landlordAK, numeric(brute.landlordAK));
    actual.farmerGood.forEach((v, i) => near(v, numeric(brute.farmerGood[i])));
    near(actual.bothFarmersGood, numeric(brute.bothFarmersGood)); near(actual.joint, numeric(brute.joint));
  }
  // Exercise actual farmer refreshes with a smaller identity deck.
  for (const model of models) for (const farmerPolicy of ['defense-only', 'defense-or-ak', 'ak-only']) {
    const opts = { N: 5, KA: 1, KG: 2, h: 1, refreshes: [1, 1, 1], order: [1, 0, 2], d: 1, farmerPolicy, model };
    near(api.multiPlayerRace(opts).landlordAK, numeric(enumerateRace(opts).landlordAK));
  }
});

test('scheduled AK competition is order-dependent, not independent player lotteries', () => {
  for (const model of models) {
    const opts = { N: 160, KA: 2, KG: 0, h: 4, refreshes: [7, 7, 7], d: 3, farmerPolicy: 'ak-only', model };
    const early = api.multiPlayerRace({ ...opts, order: [0, 1, 2] });
    const late = api.multiPlayerRace({ ...opts, order: [1, 2, 0] });
    assert.ok(early.landlordAK > late.landlordAK);
    assert.ok(early.landlordAK < api.successProbability({ N: 160, K: 2, h: 4, r: 7, d: 3, model }));
    const literal = api.multiPlayerRace({ ...opts, order: early.schedule }); near(literal.landlordAK, early.landlordAK);
    for (const mass of early.massByStep) near(mass, 1);
  }
});

test('no opponent refreshes reduce shared race to strict random locked opponent mixture', () => {
  for (const model of models) {
    const actual = api.multiPlayerRace({ N: 160, KA: 2, KG: 0, h: 4, refreshes: [7, 0, 0], d: 3, model, farmerPolicy: 'ak-only' });
    near(actual.landlordAK, api.successProbability({ N: 160, K: 2, h: 4, r: 7, d: 3, model, opponents: 'random', o: 8 }));
  }
});

test('full AK/good benchmark: every step mass, joint bounds, and asymmetric order', () => {
  for (const model of models) for (const farmerPolicy of ['defense-only', 'defense-or-ak', 'ak-only']) {
    const opts = { N: 160, KA: 2, KG: 19, h: 4, refreshes: [7, 7, 7], d: 3, model, farmerPolicy };
    const result = api.multiPlayerRace(opts); near(result.mass, 1);
    assert.equal(result.massByStep.length, 22); assert.equal(result.schedule.length, 21);
    result.massByStep.forEach(mass => near(mass, 1));
    assert.ok(result.joint <= result.landlordAK && result.joint <= result.bothFarmersGood);
    assert.ok(result.bothFarmersGood <= Math.min(...result.farmerGood));
    for (let i = 0; i < 2; i++) assert.ok(result.landlordAndFarmerGood[i] <= Math.min(result.landlordAK, result.farmerGood[i]));
    assert.ok(result.stateCountsByStep.every(count => count <= 1728));
  }
});

test('shared initial marginals, zero targets, and final draw use the free pool', () => {
  for (const model of models) {
    const result = api.multiPlayerRace({ N: 160, KA: 2, KG: 19, h: 4, refreshes: [0, 0, 0], d: 3, model });
    near(result.landlordAK, api.hypergeomTail(160, 2, 7, 1));
    result.farmerGood.forEach(p => near(p, api.hypergeomTail(160, 19, 4, 2)));
    near(result.mass, 1); assert.equal(result.massByStep.length, 1);
    const zeroTargets = api.multiPlayerRace({ N: 8, KA: 0, KG: 0, h: 2, refreshes: [2, 2, 2], d: 2, model });
    near(zeroTargets.landlordAK, 0); near(zeroTargets.joint, 0); near(zeroTargets.mass, 1);
    near(api.multiPlayerRace({ N: 6, KA: 6, KG: 0, h: 2, refreshes: [0, 0, 0], d: 0, model }).landlordAK, 1);
  }
});

test('input validation throws meaningful errors instead of rounding or ignoring model choices', () => {
  const valid = { N: 160, K: 2, h: 4, r: 7, d: 3 };
  for (const patch of [{ N: 10001 }, { N: 0 }, { K: 161 }, { K: -1 }, { h: 31 }, { h: 4.5 }, { r: 51 }, { d: 31 }, { t: -1 }, { t: 0.5 }, { model: 'permanent' }, { opponents: 'bogus' }, { opponents: 'fixed', o: 8, b: 3 }, { opponents: 'fixed', o: 159, b: 0 }, { o: 8 }, { opponents: 'random', o: 8, b: 1 }])
    assert.throws(() => api.successProbability({ ...valid, ...patch }), { name: 'RangeError' });
  assert.throws(() => api.successProbability(null), /options/);
  assert.throws(() => api.successProbability({ N: 5, K: 1, h: 3, r: 1, model: 'draw-first' }), /2\*h/);
  assert.throws(() => api.successProbability({ N: 5, K: 1, h: 3, d: 3 }), /h \+ d/);
  assert.throws(() => api.farmerProbability({ N: 10, P: 8, W: 3 }), /W/);
  assert.throws(() => api.farmerProbability({ N: 10, P: 1, W: 1, event: 'bad' }), /event/);
  assert.throws(() => api.hypergeom(10, 2, 11, 1), /n/);
  assert.throws(() => api.multiHypergeom([3, 4], 2, [2]), /counts/);
  assert.throws(() => api.multiHypergeomDistribution([1, 1, 1, 1], 2), /3 categories/);
});

test('shared API rejects oversized DP and ambiguous or impossible schedules', () => {
  const valid = { N: 160, KA: 2, KG: 19, h: 4, refreshes: [1, 1, 1], d: 3 };
  for (const patch of [{ KG: 159 }, { farmerPolicy: 'bad' }, { farmerPolicies: ['ak-only'] }, { order: [0, 0, 1] }, { order: [0, 1, 3] }, { refreshes: [1, 1] }, { refreshes: [51, 0, 0] }, { d: 3, d3: 2 }, { N: 161 }, { refreshes: [8, 7, 7] }])
    assert.throws(() => api.multiPlayerRace({ ...valid, ...patch }));
  assert.throws(() => api.multiPlayerRace({ N: 7, KA: 1, KG: 0, h: 2, refreshes: [1, 0, 0], model: 'draw-first', d: 0 }), /4\*h/);
  assert.throws(() => api.multiPlayerRace({ N: 1000, KA: 100, KG: 0, h: 30, refreshes: [50, 50, 50] }), /bound/);
  const uneven = api.multiPlayerRace({ N: 160, KA: 2, KG: 0, refreshes: [2, 0, 1], order: [2, 0, 1], d3: 3 });
  assert.deepEqual(uneven.schedule, [2, 0, 0]);
});

test('successful first hands do not require an unused draw-first refresh pool', () => {
  near(api.successProbability({ N: 4, K: 4, h: 4, r: 7, d: 0, model: 'draw-first' }), 1);
  near(api.successProbability({ N: 4, K: 3, h: 3, r: 7, d: 0, t: 2, model: 'draw-first' }), 1);
  near(api.farmerProbability({ N: 4, P: 4, W: 0, h: 4, r: 7, model: 'draw-first' }), 1);
  near(api.farmerProbability({ N: 4, P: 2, W: 2, h: 4, r: 7, event: 'one-each', model: 'draw-first' }), 1);
  const result = api.multiPlayerRace({ N: 6, KA: 6, KG: 0, h: 2, refreshes: [7, 7, 7], d: 0, model: 'draw-first', farmerPolicy: 'ak-only' });
  near(result.landlordAK, 1); result.farmerAK.forEach(p => near(p, 1)); result.massByStep.forEach(p => near(p, 1));
  assert.throws(() => api.farmerProbability({ N: 4, P: 1, W: 0, h: 3, r: 1, model: 'draw-first' }), /2*h/);
});

test('one-target race has exact rational order-sensitive probabilities', () => {
  const options = { N: 4, KA: 1, KG: 0, h: 1, refreshes: [1, 1, 1], d: 0, farmerPolicy: 'ak-only' };
  near(api.multiPlayerRace({ ...options, order: [0, 1, 2], model: 'return-first' }).landlordAK, 3 / 8);
  near(api.multiPlayerRace({ ...options, order: [1, 2, 0], model: 'return-first' }).landlordAK, 9 / 32);
  near(api.multiPlayerRace({ ...options, order: [0, 1, 2], model: 'draw-first' }).landlordAK, 1 / 2);
  near(api.multiPlayerRace({ ...options, order: [1, 2, 0], model: 'draw-first' }).landlordAK, 1 / 4);
});

test('two farmers really refresh and stop on good>=2: physical identity joint check', () => {
  for (const model of models) for (const farmerPolicy of ['defense-only', 'defense-or-ak', 'ak-only']) {
    const opts = { N: 8, KA: 1, KG: 4, h: 2, refreshes: [0, 1, 1], order: [1, 2, 0], d: 1, farmerPolicy, model };
    const actual = api.multiPlayerRace(opts), brute = enumerateRace(opts);
    near(actual.landlordAK, numeric(brute.landlordAK));
    actual.farmerGood.forEach((p, i) => near(p, numeric(brute.farmerGood[i])));
    near(actual.bothFarmersGood, numeric(brute.bothFarmersGood)); near(actual.joint, numeric(brute.joint));
    near(actual.joint, actual.jointProbability); actual.massByStep.forEach(p => near(p, 1));
  }
});

// Read independent results if present; do not execute the Python reference.
test('optional published reference rows are cross-checked when available', t => {
  const filename = path.join(__dirname, '../docs/data/results.json');
  if (!fs.existsSync(filename)) { t.skip('Independent results.json is not present yet'); return; }
  const data = JSON.parse(fs.readFileSync(filename, 'utf8')); let checked = 0;
  for (const section of ['singleCases', 'farmerCases', 'opponentCases', 'sensitivityCases', 'referenceCases', 'competitionCases']) {
    for (const row of data[section] || []) {
      const opts = row.params || row.options || row.parameters;
      if (!opts) continue;
      if (row.results && opts.KA !== undefined) {
        const result = api.multiPlayerRace(opts);
        for (const key of ['landlordAK', 'bothFarmersGood', 'jointProbability', 'mass']) near(result[key], row.results[key]);
        for (const key of ['farmerGood', 'farmerAK', 'landlordAndFarmerGood'])
          if (row.results[key]) row.results[key].forEach((p, i) => near(result[key][i], p));
        checked++;
      } else if (typeof row.probability === 'number') {
        if (opts.distinctDraws !== undefined) near(api.hypergeomTail(opts.N, opts.K, opts.distinctDraws, opts.t), row.probability);
        else if (opts.K !== undefined) near(api.successProbability(opts), row.probability);
        else if (opts.P !== undefined && opts.W !== undefined) near(api.farmerProbability(opts), row.probability);
        else continue;
        checked++;
      }
    }
  }
  if (!checked) t.skip('Reference exists but has no supported probability rows');
  else t.diagnostic('Cross-checked ' + checked + ' independent reference rows');
});

// DOM + queued worker stand-ins exercise the unchanged page script and its real
// math module without browsers, screenshots, network calls or invented results.
function siteHarness(options = {}) {
  class Element {
    constructor() {
      this.value = ''; this.textContent = ''; this.children = [];
      this.attributes = new Map(); this.handlers = new Map(); this.style = {};
      this.hidden = false; this.disabled = false; this.clientWidth = 700;
      this.classList = { add() {} };
    }
    addEventListener(type, fn) {
      if (!this.handlers.has(type)) this.handlers.set(type, []);
      this.handlers.get(type).push(fn);
    }
    dispatch(type, event = {}) { for (const fn of this.handlers.get(type) || []) fn(event); }
    setAttribute(name, value) { this.attributes.set(name, String(value)); }
    getAttribute(name) { return this.attributes.get(name) ?? null; }
    removeAttribute(name) { this.attributes.delete(name); }
    querySelectorAll() { return []; }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children = children; }
    focus() {}
  }
  const elements = new Map(), get = id => {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  const defaults = { N: 160, K: 2, h: 4, r: 7, d: 3, t: 1, o: 0, b: 0, opponents: 'none', ...options };
  const fields = { N: 'deck-size', K: 'target-count', h: 'hand-size', r: 'refresh-count', d: 'draw-count', t: 'threshold', o: 'opponent-count', b: 'opponent-targets', opponents: 'opponents-select' };
  for (const [key, id] of Object.entries(fields)) get(id).value = String(defaults[key]);
  get('preset-select').value = 'custom';
  for (const id of ['current-results', 'chart-container', 'curve-table-wrapper', 'cancel-button']) get(id).hidden = true;
  get('results-region').setAttribute('aria-busy', 'false');
  get('probability-module').textContent = fs.readFileSync(path.join(__dirname, '../docs/assets/probability.js'), 'utf8');
  const window = new Element(), workers = [], blobs = new Map(), timers = new Map(), revoked = [];
  let nextId = 0;
  class Worker {
    constructor(url) {
      this.terminated = false; this.posted = null;
      const sandbox = { postMessage: data => this.onmessage?.({ data }) };
      sandbox.self = sandbox;
      this.context = vm.createContext(sandbox);
      vm.runInContext(blobs.get(url).parts.join(''), this.context);
      workers.push(this);
    }
    postMessage(data) { this.posted = data; }
    terminate() { this.terminated = true; }
    flush() {
      assert.equal(this.terminated, false, 'only live workers can compute');
      this.context.pending = this.posted;
      vm.runInContext('self.onmessage({ data: pending })', this.context);
    }
  }
  const sandbox = {
    window, document: {
      readyState: 'complete', documentElement: new Element(),
      getElementById: get, querySelectorAll: () => [],
      createElement: () => new Element(), createElementNS: () => new Element(),
      createTextNode: text => ({ textContent: text })
    }, Worker, Blob: class { constructor(parts) { this.parts = parts; } },
    URL: {
      createObjectURL(blob) { const url = `blob:test-${++nextId}`; blobs.set(url, blob); return url; },
      revokeObjectURL(url) { revoked.push(url); blobs.delete(url); }
    },
    setTimeout(fn) { const id = ++nextId; timers.set(id, fn); return id; },
    clearTimeout(id) { timers.delete(id); }
  };
  window.SGSProbability = api;
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../docs/assets/site.js'), 'utf8'), sandbox);
  return {
    get, workers, timers, revoked, window,
    submit() { get('probability-form').dispatch('submit', { preventDefault() {} }); }
  };
}

test('page accepts N4 K4 h4 r7 d0 t1 and both complete curves are certain', () => {
  const page = siteHarness({ N: 4, K: 4, h: 4, r: 7, d: 0, t: 1 });
  assert.equal(page.workers.length, 1, 'no unconditional 2h rejection');
  page.workers[0].flush();
  assert.equal(page.get('form-errors').hidden, true);
  assert.equal(page.get('return-first-result').textContent, '100.0000%');
  assert.equal(page.get('draw-first-result').textContent, '100.0000%');
  assert.equal(page.get('curve-table-body').children.length, 8);
  assert.equal(page.get('results-region').getAttribute('aria-busy'), 'false');
  assert.match(page.get('calculation-status').textContent, /已完成/);
});

test('page t=0 agrees with the API for none, fixed, and random opponent curves', () => {
  for (const opponents of ['none', 'fixed', 'random']) {
    const page = siteHarness({ N: 6, K: 0, h: 4, r: 7, d: 0, t: 0, o: 2, b: 0, opponents });
    assert.equal(page.workers.length, 1);
    page.workers[0].flush();
    assert.equal(page.get('return-first-result').textContent, '100.0000%');
    assert.equal(page.get('draw-first-result').textContent, '100.0000%');
  }
});

test('page reports the failing model and refresh when the requested budget is not feasible', () => {
  const page = siteHarness({ N: 5, K: 1, h: 3, r: 1, d: 0, t: 1 });
  assert.equal(page.workers.length, 1, 'math decides reachable-refresh feasibility');
  page.workers[0].flush();
  assert.match(page.get('calculation-status').textContent, /先抽新牌再放回在 r = 1/);
  assert.match(page.get('calculation-status').textContent, /2\*h/);
  assert.equal(page.get('current-results').hidden, true);
  assert.equal(page.get('curve-table-body').children.length, 0);
  assert.equal(page.get('results-region').getAttribute('aria-busy'), 'false');
  assert.equal(page.get('calculate-button').disabled, false);
});

test('pagehide interrupts work and BFCache pageshow permits explicit retry without stale callbacks', () => {
  const page = siteHarness();
  const interrupted = page.workers[0], timeout = [...page.timers.values()][0];
  assert.equal(page.get('results-region').getAttribute('aria-busy'), 'true');
  page.window.dispatch('pagehide', { persisted: true });
  const status = page.get('calculation-status').textContent;
  assert.match(status, /计算已中断/);
  assert.equal(interrupted.terminated, true);
  assert.equal(page.timers.size, 0);
  assert.equal(page.revoked.length, 1);
  assert.equal(page.get('results-region').getAttribute('aria-busy'), 'false');
  assert.equal(page.get('calculate-button').disabled, false);
  assert.equal(page.get('cancel-button').hidden, true);
  // Even already-queued callbacks cannot restore the abandoned job's status.
  interrupted.onmessage({ data: { job: interrupted.posted.job, kind: 'progress', completed: 1, total: 8 } });
  interrupted.onerror(); timeout();
  assert.equal(page.get('calculation-status').textContent, status);
  page.window.dispatch('pageshow', { persisted: true });
  assert.equal(page.workers.length, 1, 'no silent recomputation or module fetch');
  page.submit();
  assert.equal(page.workers.length, 2);
  page.workers[1].flush();
  assert.match(page.get('calculation-status').textContent, /已完成/);
  assert.equal(page.get('results-region').getAttribute('aria-busy'), 'false');
});

test('pagehide preserves completed results and interrupted retries never fabricate replacements', () => {
  const page = siteHarness();
  page.workers[0].flush();
  const result = page.get('return-first-result').textContent;
  const table = page.get('curve-table-body').children;
  const completedStatus = page.get('calculation-status').textContent;
  page.window.dispatch('pagehide', { persisted: true });
  page.window.dispatch('pageshow', { persisted: true });
  assert.equal(page.workers.length, 1);
  assert.equal(page.get('calculation-status').textContent, completedStatus);
  page.submit();
  page.window.dispatch('pagehide', { persisted: false });
  assert.match(page.get('calculation-status').textContent, /计算已中断.*保留上一次/);
  assert.equal(page.get('return-first-result').textContent, result);
  assert.equal(page.get('curve-table-body').children, table);
});

test('sparse schedules, budgets, and farmer policies cannot silently change the model', () => {
  for (const model of models) {
    const base = { N: 8, KA: 1, KG: 4, h: 2, refreshes: [1, 1, 1], order: [0, 1, 2], d: 1, model };
    assert.deepEqual(api.multiPlayerRace(base).schedule, [0, 1, 2]);
    for (const malformed of [
      { refreshes: [1, , 1] },
      { order: [0, , 2] },
      { farmerPolicies: [, 'ak-only'] },
      { refreshes: new Array(3) },
      { order: new Array(3) },
      { farmerPolicies: new Array(2) },
    ]) assert.throws(() => api.multiPlayerRace({ ...base, ...malformed }), /holes/);
  }
});

test('categorical probability inputs also reject missing array positions', () => {
  assert.throws(() => api.multiHypergeom([2, , 2], 2, [1, 0, 1]), /holes/);
  assert.throws(() => api.multiHypergeom([2, 2, 2], 2, [1, , 1]), /holes/);
  assert.throws(() => api.multiHypergeomDistribution([2, , 2], 2), /holes/);
  near(api.multiHypergeom([2, 2, 2], 2, [1, 0, 1]), 4 / 15);
});


test('zero-budget page never requests unreachable hypothetical refreshes', () => {
  const page = siteHarness({ N: 5, K: 2, h: 4, r: 0, d: 1, t: 2 });
  page.workers[0].flush();
  assert.equal(page.get('return-first-result').textContent, '100.0000%');
  assert.equal(page.get('draw-first-result').textContent, '100.0000%');
  assert.equal(page.get('curve-table-body').children.length, 1);
  assert.equal(page.get('chart-refresh').max, '0');
  assert.match(page.get('calculation-status').textContent, /已完成 r = 0–0/);
  function finiteGeometry(el) {
    for (const name of ['d', 'x', 'y', 'cx', 'cy', 'x1', 'x2', 'y1', 'y2'])
      assert.doesNotMatch(el.getAttribute(name) || '', /NaN|Infinity/);
    for (const child of el.children) finiteGeometry(child);
  }
  finiteGeometry(page.get('probability-chart'));
});
