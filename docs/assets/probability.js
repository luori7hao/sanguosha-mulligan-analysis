/* Abstract finite-deck models, not claims about server rules. r means EXTRA
 * refreshes. Stop when the starting-hand event is met, then draw d from the
 * remaining deck. For d>0,t>1 this policy is not claimed globally optimal.
 * draw-first excludes only the CURRENT own hand. No network/dependencies.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else if (typeof define === 'function' && define.amd) define([], factory);
  else root.SGSProbability = factory();
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  function integer(name, v, min, max) {
    if (!Number.isSafeInteger(v) || v < min || v > max)
      throw new RangeError(name + ' must be an integer in [' + min + ', ' + max + ']');
    return v;
  }
  function object(v) {
    if (!v || typeof v !== 'object' || Array.isArray(v)) throw new TypeError('options must be an object');
    return v;
  }
  function denseArray(name, values) {
    for (let i = 0; i < values.length; i++)
      if (!Object.prototype.hasOwnProperty.call(values, i))
        throw new TypeError(name + ' must contain every array position (no holes)');
    return values;
  }
  function mechanism(v) {
    if (!['return-first', 'draw-first'].includes(v)) throw new RangeError('model must be return-first or draw-first');
  }
  // Neumaier summation and direct positive event sums avoid 1-almost-one tails.
  function accumulator() {
    let s = 0, c = 0;
    return { add(x) { const v = s + x; c += Math.abs(s) >= Math.abs(x) ? (s - v) + x : (x - v) + s; s = v; }, value() { return s + c; } };
  }
  function sum(values) { const a = accumulator(); for (const v of values) a.add(v); return a.value(); }
  function probability(p) {
    if (!Number.isFinite(p) || p < -1e-12 || p > 1 + 1e-12) throw new Error('Probability calculation lost normalization');
    return Math.max(0, Math.min(1, p));
  }
  /** Array indexed by k, normalized mode-centered recurrence; n can reach N. */
  function hypergeomDistribution(N, K, n) {
    integer('N', N, 0, 10000); integer('K', K, 0, N); integer('n', n, 0, N);
    const lo = Math.max(0, n - N + K), hi = Math.min(n, K), q = new Array(n + 1).fill(0);
    const mode = Math.min(hi, Math.max(lo, Math.floor((n + 1) * (K + 1) / (N + 2))));
    q[mode] = 1;
    for (let k = mode; k > lo; k--) q[k - 1] = q[k] * (k * (N - K - n + k)) / ((K - k + 1) * (n - k + 1));
    for (let k = mode; k < hi; k++) q[k + 1] = q[k] * ((K - k) * (n - k)) / ((k + 1) * (N - K - n + k + 1));
    const z = sum(q); return q.map(p => p / z);
  }
  function hypergeom(N, K, n, k) {
    integer('k', k, 0, 10000); const q = hypergeomDistribution(N, K, n); return k < q.length ? q[k] : 0;
  }
  function hypergeomTail(N, K, n, t) {
    integer('t', t, 0, Number.MAX_SAFE_INTEGER); return probability(sum(hypergeomDistribution(N, K, n).slice(t)));
  }
  function categoriesCheck(categories, n) {
    if (!Array.isArray(categories) || !categories.length) throw new TypeError('categories must be a nonempty array of disjoint population counts');
    denseArray('categories', categories);
    categories.forEach((v, i) => integer('categories[' + i + ']', v, 0, 10000));
    const N = sum(categories); integer('total population', N, 0, 10000); integer('n', n, 0, N); return N;
  }
  /** Multivariate hypergeometric PMF using conditional category draws. */
  function multiHypergeom(categories, n, counts) {
    let N = categoriesCheck(categories, n);
    if (!Array.isArray(counts) || counts.length !== categories.length) throw new TypeError('counts must match categories');
    denseArray('counts', counts);
    counts.forEach((v, i) => integer('counts[' + i + ']', v, 0, 10000));
    if (sum(counts) !== n || counts.some((v, i) => v > categories[i])) return 0;
    let left = n, p = 1;
    for (let i = 0; i < categories.length - 1; i++) { p *= hypergeom(N, categories[i], left, counts[i]); N -= categories[i]; left -= counts[i]; }
    return probability(p);
  }
  /** Enumeration: <=3 categories, n<=30; entries {counts, probability}. */
  function multiHypergeomDistribution(categories, n) {
    const N = categoriesCheck(categories, n);
    if (categories.length > 3 || n > 30) throw new RangeError('distribution enumeration supports at most 3 categories and n <= 30');
    const out = [];
    function visit(i, population, left, counts, p) {
      if (i === categories.length - 1) { if (left <= categories[i]) out.push({ counts: counts.concat(left), probability: p }); return; }
      const q = hypergeomDistribution(population, categories[i], left);
      for (let k = 0; k < q.length; k++) if (q[k] > 0) visit(i + 1, population - categories[i], left - k, counts.concat(k), p * q[k]);
    }
    visit(0, N, n, [], 1); return out;
  }
  function validateHand(N, h, r, d) {
    integer('h', h, 0, 30); integer('r', r, 0, 50); integer('d', d, 0, 30);
    if (h + d > N) throw new RangeError('available population must contain h + d cards');
  }
  function singleCore(N, K, h, r, d, t, model) {
    // Check feasibility only for a reachable refresh: an already successful
    // first hand needs no free h-card pool even if r>0.
    if (model === 'draw-first' && r > 0 && N < 2 * h && Math.max(0, h - N + K) < t)
      throw new RangeError('draw-first refresh requires at least 2*h available cards');
    if (K === 0 || t > h + d || t > K) return 0;
    const initial = hypergeomDistribution(N, K, h), won = accumulator(), transitions = new Map();
    let active = initial.map((p, k) => k < t ? p : 0);
    initial.forEach((p, k) => { if (k >= t) won.add(p); });
    for (let step = 0; step < r; step++) {
      const next = new Array(h + 1).fill(0);
      if (model === 'return-first') {
        const mass = sum(active); initial.forEach((p, k) => { if (k >= t) won.add(mass * p); else next[k] = mass * p; });
      } else active.forEach((mass, old) => {
        if (mass === 0) return;
        if (!transitions.has(old)) transitions.set(old, hypergeomDistribution(N - h, K - old, h));
        transitions.get(old).forEach((p, k) => { if (k >= t) won.add(mass * p); else next[k] += mass * p; });
      });
      active = next;
    }
    active.forEach((mass, k) => { if (mass > 0) won.add(mass * hypergeomTail(N - h, K - k, d, t - k)); });
    return probability(won.value());
  }
  /** none is the single-player available population, NOT a full three-seat game.
   * fixed locks o cards with b targets. random mixes hypergeometric B exactly.
   */
  function successProbability(opts) {
    const { N, K, h = 4, r = 0, d = 0, t = 1, model = 'return-first', opponents = 'none', o = 0, b = 0 } = object(opts);
    integer('N', N, 1, 10000); integer('K', K, 0, N); integer('t', t, 0, Number.MAX_SAFE_INTEGER);
    mechanism(model); integer('o', o, 0, N); integer('b', b, 0, Math.min(o, K));
    if (!['none', 'fixed', 'random'].includes(opponents)) throw new RangeError('opponents must be none, fixed, or random');
    if (opponents === 'none' && (o !== 0 || b !== 0)) throw new RangeError('opponents=none requires o=b=0');
    if (opponents === 'random' && b !== 0) throw new RangeError('random opponents mix over B; do not specify b');
    if (opponents === 'fixed' && o - b > N - K) throw new RangeError('fixed opponent non-target count exceeds N-K');
    validateHand(N - o, h, r, d);
    // At least zero targets is certain; still validate every option first.
    if (t === 0) return 1;
    if (opponents !== 'random') return singleCore(N - o, K - b, h, r, d, t, model);
    const q = hypergeomDistribution(N, K, o), result = accumulator();
    q.forEach((p, B) => { if (p > 0) result.add(p * singleCore(N - o, K - B, h, r, d, t, model)); });
    return probability(result.value());
  }
  const farmerEvents = { union: (p, w) => p + w >= 2, 'same-kind': (p, w) => p >= 2 || w >= 2, 'one-each': (p, w) => p >= 1 && w >= 1 };
  function farmerProbability(opts) {
    const { N, P, W, h = 4, r = 0, event = 'union', model = 'return-first' } = object(opts);
    integer('N', N, 1, 10000); integer('P', P, 0, N); integer('W', W, 0, N - P);
    mechanism(model); validateHand(N, h, r, 0);
    if (!Object.prototype.hasOwnProperty.call(farmerEvents, event)) throw new RangeError('event must be union, same-kind, or one-each');
    const good = farmerEvents[event], stride = h + 1, won = accumulator(), cache = new Map();
    const initial = multiHypergeomDistribution([P, W, N - P - W], h); let active = new Map();
    for (const e of initial) { const [p, w] = e.counts; if (good(p, w)) won.add(e.probability); else active.set(p * stride + w, e.probability); }
    if (model === 'draw-first' && r > 0 && N < 2 * h && active.size > 0)
      throw new RangeError('draw-first refresh requires at least 2*h available cards');
    for (let step = 0; step < r; step++) {
      const next = new Map();
      function distribute(mass, q) {
        for (const e of q) {
          const [p, w] = e.counts, value = mass * e.probability;
          if (good(p, w)) won.add(value); else { const key = p * stride + w; next.set(key, (next.get(key) || 0) + value); }
        }
      }
      if (model === 'return-first') distribute(sum(active.values()), initial);
      else for (const [key, mass] of active) {
        const p = Math.floor(key / stride), w = key % stride;
        if (!cache.has(key)) cache.set(key, multiHypergeomDistribution([P - p, W - w, N - P - W - (h - p - w)], h));
        distribute(mass, cache.get(key));
      }
      active = next;
    }
    return probability(won.value());
  }

  /** Exact three-seat finite-state scheduled MODEL experiment. Seat 0 landlord.
   * order: permutation [0,1,2] => round-robin; otherwise literal refresh slots
   * with counts equal to refreshes. Successful players' later slots are no-ops.
   * farmerPolicy or farmerPolicies: defense-only / defense-or-ak / ak-only.
   * d (alias d3) = landlord's final draw, default 3; no extra farmer draws.
   * Two-category DP bounded to N160 KA2 KG19 h4 r<=7 or N<=18,h<=3.
   * Pure AK supports larger bounded cases. No claimed server scheduling.
   */
  function multiPlayerRace(opts) {
    object(opts);
    const { N, KA, KG = 0, h = 4, model = 'return-first', refreshes = [7, 7, 7], order = [0, 1, 2], farmerPolicy = 'defense-only' } = opts;
    const d = opts.d === undefined ? (opts.d3 === undefined ? 3 : opts.d3) : opts.d;
    if (opts.d !== undefined && opts.d3 !== undefined && opts.d !== opts.d3) throw new RangeError('d and d3 must agree');
    integer('N', N, 1, 10000); integer('KA', KA, 0, N); integer('KG', KG, 0, N - KA);
    integer('h', h, 0, 30); integer('d', d, 0, 30); mechanism(model);
    if (N < 3 * h + d) throw new RangeError('shared population must contain 3*h + d cards');
    if (!Array.isArray(refreshes) || refreshes.length !== 3) throw new TypeError('refreshes must contain three integers');
    denseArray('refreshes', refreshes);
    refreshes.forEach((r, i) => integer('refreshes[' + i + ']', r, 0, 50));
    const policies = opts.farmerPolicies === undefined ? [farmerPolicy, farmerPolicy] : opts.farmerPolicies;
    if (!Array.isArray(policies) || policies.length !== 2 || policies.some(p => !['defense-only', 'defense-or-ak', 'ak-only'].includes(p)))
      throw new RangeError('farmer policies must be two defense-only, defense-or-ak, or ak-only values');
    denseArray('farmerPolicies', policies);
    if (!Array.isArray(order)) throw new TypeError('order must be a permutation or explicit refresh slot list');
    denseArray('order', order);
    order.forEach((v, i) => integer('order[' + i + ']', v, 0, 2));
    let schedule;
    if (order.length === 3 && new Set(order).size === 3) {
      schedule = [];
      for (let round = 0; round < Math.max(...refreshes); round++) for (const i of order) if (round < refreshes[i]) schedule.push(i);
    } else {
      const counts = [0, 0, 0]; order.forEach(i => counts[i]++);
      if (counts.some((v, i) => v !== refreshes[i])) throw new RangeError('explicit order counts must match refreshes');
      schedule = order.slice();
    }
    if (KG > 0 && !(N <= 18 && h <= 3) && !(N === 160 && KA === 2 && KG === 19 && h === 4 && Math.max(...refreshes) <= 7))
      throw new RangeError('two-category shared DP is limited to small decks or N160 KA2 KG19 h4 r<=7');
    let types = 0;
    for (let a = 0; a <= Math.min(h, KA); a++) for (let g = 0; g <= Math.min(h - a, KG); g++) types++;
    if (types ** 3 > 100000 || types ** 4 * Math.max(1, schedule.length) > 20000000)
      throw new RangeError('shared DP state/work bound exceeded; reduce h, categories, or refreshes');
    const stride = h + 1, radix = stride * stride;
    function keyOf(v) { return (v[0] * stride + v[1]) * radix * radix + (v[2] * stride + v[3]) * radix + v[4] * stride + v[5]; }
    function add(map, v, p) {
      const key = keyOf(v), entry = map.get(key); if (entry) entry.p += p; else map.set(key, { v, p });
    }
    // Joint initial deal is without replacement, not independent marginals.
    let states = new Map([[0, { v: [0, 0, 0, 0, 0, 0], p: 1 }]]);
    const cache = new Map();
    function draws(A, G, population) {
      const key = population + '/' + A + '/' + G;
      if (!cache.has(key)) cache.set(key, multiHypergeomDistribution([A, G, population - A - G], h));
      return cache.get(key);
    }
    for (let seat = 0; seat < 3; seat++) {
      const next = new Map();
      for (const { v, p } of states.values()) {
        const A = v[0] + v[2] + v[4], G = v[1] + v[3] + v[5];
        for (const e of draws(KA - A, KG - G, N - seat * h)) {
          const w = v.slice(); w[seat * 2] = e.counts[0]; w[seat * 2 + 1] = e.counts[1]; add(next, w, p * e.probability);
        }
      }
      states = next;
    }
    function stop(v, seat) {
      const a = v[seat * 2], g = v[seat * 2 + 1]; if (seat === 0) return a >= 1;
      const policy = policies[seat - 1]; return policy === 'ak-only' ? a >= 1 : g >= 2 || (policy === 'defense-or-ak' && a >= 1);
    }
    const massByStep = [sum(Array.from(states.values(), e => e.p))], stateCountsByStep = [states.size];
    for (const seat of schedule) {
      const next = new Map();
      for (const { v, p } of states.values()) {
        if (stop(v, seat)) { add(next, v, p); continue; }
        if (model === 'draw-first' && N < 4 * h) throw new RangeError('shared draw-first refresh requires N >= 4*h');
        let A = v[0] + v[2] + v[4], G = v[1] + v[3] + v[5];
        if (model === 'return-first') { A -= v[seat * 2]; G -= v[seat * 2 + 1]; }
        const population = N - 3 * h + (model === 'return-first' ? h : 0);
        for (const e of draws(KA - A, KG - G, population)) {
          const w = v.slice(); w[seat * 2] = e.counts[0]; w[seat * 2 + 1] = e.counts[1]; add(next, w, p * e.probability);
        }
      }
      states = next;
      const mass = sum(Array.from(states.values(), e => e.p));
      if (Math.abs(mass - 1) > 1e-11) throw new Error('shared DP lost probability mass');
      massByStep.push(mass); stateCountsByStep.push(states.size);
    }
    const landlord = accumulator(), f1 = accumulator(), f2 = accumulator(), both = accumulator(), all = accumulator(), lf1 = accumulator(), lf2 = accumulator(), ak1 = accumulator(), ak2 = accumulator();
    for (const { v, p } of states.values()) {
      const A = v[0] + v[2] + v[4], l = v[0] > 0 ? 1 : hypergeomTail(N - 3 * h, KA - A, d, 1), g1 = v[3] >= 2, g2 = v[5] >= 2;
      landlord.add(p * l);
      if (v[2] > 0) ak1.add(p); if (v[4] > 0) ak2.add(p);
      if (g1) { f1.add(p); lf1.add(p * l); } if (g2) { f2.add(p); lf2.add(p * l); }
      if (g1 && g2) { both.add(p); all.add(p * l); }
    }
    return { landlordAK: probability(landlord.value()), farmerGood: [probability(f1.value()), probability(f2.value())],
      farmerAK: [probability(ak1.value()), probability(ak2.value())],
      bothFarmersGood: probability(both.value()), landlordAndFarmerGood: [probability(lf1.value()), probability(lf2.value())], joint: probability(all.value()), jointProbability: probability(all.value()),
      mass: massByStep[massByStep.length - 1], massByStep, stateCountsByStep, stateCount: states.size, peakStateCount: Math.max(...stateCountsByStep), schedule, farmerPolicies: policies.slice(), model };
  }
  return Object.freeze({ successProbability, farmerProbability, multiPlayerRace, hypergeom, hypergeomDistribution, hypergeomTail, multiHypergeom, multiHypergeomDistribution });
}));
