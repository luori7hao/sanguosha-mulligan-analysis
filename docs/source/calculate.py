#!/usr/bin/env python3
"""Independent standard-library reference for explicitly hypothetical deck models.

Stop on the opening-hand target; otherwise use all extra refreshes, then draw d.
Ordinary published cases and pure-AK competition use exact rational arithmetic.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import json
from math import comb, fsum, isfinite, sqrt
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'docs' / 'data' / 'results.json'
MODELS = ('return-first', 'draw-first')
EVENTS = ('union', 'same-kind', 'one-each')
POLICIES = ('defense-only', 'defense-or-ak', 'ak-only')
ZERO, ONE = Fraction(0), Fraction(1)


def integer(name, value, low=0, high=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f'{name} must be an integer')
    if value < low or (high is not None and value > high):
        raise ValueError(f'{name} must be in [{low}, {high if high is not None else "infinity"}]')
    return value


@lru_cache(maxsize=32768)
def hypergeom(N, K, n):
    """Finite law evaluated directly, never one minus a near-one probability."""
    if not (0 <= K <= N and 0 <= n <= N):
        raise ValueError('hypergeometric pool cannot supply the requested draw')
    denom = comb(N, n)
    return tuple((x, Fraction(comb(K, x)*comb(N-K, n-x), denom))
                 for x in range(max(0, n-(N-K)), min(K, n)+1))


def tail(N, K, n, t):
    return sum((p for x, p in hypergeom(N, K, n) if x >= t), ZERO)


def validate_single(N, K, h, r, d, t, model, opponents, o, b):
    for name, value, low, high in [('N', N, 1, 10000), ('K', K, 0, N), ('h', h, 0, 30),
                                 ('r', r, 0, 50), ('d', d, 0, 30), ('t', t, 0, None)]:
        integer(name, value, low, high)
    if model not in MODELS:
        raise ValueError('model must be return-first or draw-first')
    if opponents not in ('none', 'fixed', 'random'):
        raise ValueError('opponents must be none, fixed, or random')
    if opponents == 'none':
        o, b = 0, 0
    else:
        integer('o', o, 0, N)
        integer('b', b, 0, o)
        if opponents == 'random' and b:
            raise ValueError('random opponents mix over B; do not specify a fixed b')
        if opponents == 'fixed' and (b > K or o-b > N-K):
            raise ValueError('fixed opponent cards are incompatible with K and N')
    M = N-o
    if h+d > M:
        raise ValueError('free population must supply the kept h cards and d extra cards')
    minimumK = K-b if opponents != 'random' else max(0, K-o)
    minimumHand = max(0, h-(M-minimumK))
    if r and t > minimumHand and model == 'draw-first' and 2*h > M:
        raise ValueError('draw-first refresh requires at least 2*h unlocked cards')
    return o, b


def _single(N, K, h, r, d, t, model):
    active, success = {}, ZERO
    for x, p in hypergeom(N, K, h):
        if x >= t:
            success += p
        else:
            active[x] = p
    for _ in range(r):
        new = defaultdict(Fraction)
        for x, mass in active.items():
            law = hypergeom(N, K, h) if model == 'return-first' else hypergeom(N-h, K-x, h)
            for y, weight in law:
                if y >= t:
                    success += mass*weight
                else:
                    new[y] += mass*weight
        active = new
    success += sum((p*tail(N-h, K-x, d, t-x) for x, p in active.items()), ZERO)
    return success


def success_probability(*, N, K, h=4, r=0, d=0, t=1, model='return-first', opponents='none', o=0, b=0):
    o, b = validate_single(N, K, h, r, d, t, model, opponents, o, b)
    if t == 0:
        return ONE
    if opponents == 'random':
        return sum((w*_single(N-o, K-B, h, r, d, t, model) for B, w in hypergeom(N, K, o)), ZERO)
    return _single(N-o, K-b, h, r, d, t, model)


@lru_cache(maxsize=32768)
def category_law(N, A, G, h, exact=True):
    if not (A >= 0 and G >= 0 and A+G <= N and 0 <= h <= N):
        raise ValueError('category pool cannot supply draw')
    den, law = comb(N, h), []
    for a in range(min(A, h)+1):
        for g in range(min(G, h-a)+1):
            other = h-a-g
            if other <= N-A-G:
                num = comb(A, a)*comb(G, g)*comb(N-A-G, other)
                law.append(((a, g), Fraction(num, den) if exact else num/den))
    return tuple(law)


def farmer_event(p, w, event):
    if event == 'union':
        return p+w >= 2
    if event == 'same-kind':
        return p >= 2 or w >= 2
    if event == 'one-each':
        return p >= 1 and w >= 1
    raise ValueError('event must be union, same-kind, or one-each')


def farmer_probability(*, N, P, W, h=4, r=0, event='union', model='return-first'):
    validate_single(N, P, h, r, 0, 0, model, 'none', 0, 0)
    integer('W', W, 0, N)
    if P+W > N:
        raise ValueError('P and W are disjoint categories, so P+W must not exceed N')
    farmer_event(0, 0, event)
    active, success = {}, ZERO
    for hand, weight in category_law(N, P, W, h):
        if farmer_event(*hand, event):
            success += weight
        else:
            active[hand] = weight
    if active and r and model == 'draw-first' and 2*h > N:
        raise ValueError('draw-first farmer refresh requires at least 2*h cards unless the opening event is certain')
    for _ in range(r):
        new = defaultdict(Fraction)
        for (p, w), mass in active.items():
            law = category_law(N, P, W, h) if model == 'return-first' else category_law(N-h, P-p, W-w, h)
            for hand, weight in law:
                if farmer_event(*hand, event):
                    success += mass*weight
                else:
                    new[hand] += mass*weight
        active = new
    return success


def farmer_outcome_distribution(*, N, P, W, h=4, r=0, event='union', model='return-first', initial_hand=None):
    """Return exact rational breakdown of final outcomes (success, zero, nonzeroFail, fail)."""
    validate_single(N, P, h, r, 0, 0, model, 'none', 0, 0)
    integer('W', W, 0, N)
    if P+W > N:
        raise ValueError('P and W are disjoint categories, so P+W must not exceed N')
    farmer_event(0, 0, event)
    active, success = {}, ZERO
    if initial_hand is None:
        for hand, weight in category_law(N, P, W, h):
            if farmer_event(*hand, event):
                success += weight
            else:
                active[hand] = weight
    else:
        p0, w0 = initial_hand
        integer('p0', p0, 0, P)
        integer('w0', w0, 0, W)
        if p0+w0 > h or h-p0-w0 > N-P-W:
            raise ValueError('initial_hand counts are incompatible with deck and hand size')
        if farmer_event(p0, w0, event):
            success = ONE
        else:
            active[(p0, w0)] = ONE
    if active and r and model == 'draw-first' and 2*h > N:
        raise ValueError('draw-first farmer refresh requires at least 2*h cards unless the opening event is certain')
    for _ in range(r):
        new = defaultdict(Fraction)
        for (p, w), mass in active.items():
            law = category_law(N, P, W, h) if model == 'return-first' else category_law(N-h, P-p, W-w, h)
            for hand, weight in law:
                if farmer_event(*hand, event):
                    success += mass*weight
                else:
                    new[hand] += mass*weight
        active = new
    zero = active.get((0, 0), ZERO)
    fail = sum(active.values(), ZERO)
    nonzero_fail = fail-zero
    return {
        'success': success,
        'zero': zero,
        'nonzeroFail': nonzero_fail,
        'fail': fail,
        'zeroGivenFail': zero/fail if fail else None,
    }


def action_schedule(order, refreshes, schedule='round-robin'):
    if schedule not in ('round-robin', 'blocks'):
        raise ValueError('schedule must be round-robin or blocks')
    if not isinstance(order, (tuple, list)) or any(type(i) is not int or i not in (0, 1, 2) for i in order):
        raise ValueError('order must contain only integer seats 0,1,2')
    if len(order) == 3 and sorted(order) == [0, 1, 2]:
        if schedule == 'blocks':
            return tuple(i for i in order for _ in range(refreshes[i]))
        return tuple(i for round_ in range(max(refreshes, default=0)) for i in order if round_ < refreshes[i])
    if schedule != 'round-robin' or any(order.count(i) != refreshes[i] for i in range(3)):
        raise ValueError('explicit order counts must match refreshes; do not combine it with blocks')
    return tuple(order)


def player_success(state, i, policy):
    a, g = state[2*i:2*i+2]
    if i == 0:
        return a >= 1
    if not isinstance(policy, str):
        policy = policy[i-1]
    if policy == 'ak-only':
        return a >= 1
    return g >= 2 if policy == 'defense-only' else g >= 2 or a >= 1


def resolve_race_options(d, d3, farmerPolicy, farmerPolicies):
    if d is not None and d3 is not None and d != d3:
        raise ValueError('d and d3 must agree')
    d = d if d is not None else d3 if d3 is not None else 3
    policies = (farmerPolicy, farmerPolicy) if farmerPolicies is None else farmerPolicies
    if not isinstance(policies, (tuple, list)) or len(policies) != 2 or any(p not in POLICIES for p in policies):
        raise ValueError('farmer policies must be two defense-only, defense-or-ak, or ak-only values')
    return d, tuple(policies)


def validate_competition(N, KA, KG, h, refreshes, order, model, farmerPolicy, d, schedule):
    for name, value, low, high in [('N', N, 1, 10000), ('KA', KA, 0, N), ('KG', KG, 0, N-KA), ('h', h, 0, 30), ('d', d, 0, 30)]:
        integer(name, value, low, high)
    if not isinstance(refreshes, (tuple, list)) or len(refreshes) != 3:
        raise ValueError('refreshes must have three entries')
    for r in refreshes:
        integer('refreshes entry', r, 0, 50)
    if model not in MODELS or any(p not in POLICIES for p in farmerPolicy):
        raise ValueError('unknown model or farmerPolicy')
    if 3*h+d > N:
        raise ValueError('shared free pool is too small for the requested final draws')
    if max(refreshes) and model == 'draw-first' and 4*h > N:
        for hand, _ in category_law(N, KA, KG, h):
            state = hand*3
            if any(refreshes[i] and not player_success(state, i, farmerPolicy) for i in range(3)):
                raise ValueError('draw-first shared refresh requires at least 4*h cards unless all scheduled seats certainly stop')
    action_schedule(order, refreshes, schedule)


def multi_player_race(*, N, KA, KG=0, h=4, refreshes=(7, 7, 7), order=(0, 1, 2),
                            model='return-first', farmerPolicy='defense-only', d=None, d3=None, farmerPolicies=None, schedule='round-robin', exact=None):
    """State=(a0,g0,a1,g1,a2,g2); initial deal seats 0,1,2; order only refreshes.

    Pure AK is rational; two-category large examples use positive float sums.
    jointProbability ALWAYS means landlordAK AND farmer1Good AND farmer2Good.
    """
    d, farmerPolicy = resolve_race_options(d, d3, farmerPolicy, farmerPolicies)
    validate_competition(N, KA, KG, h, refreshes, order, model, farmerPolicy, d, schedule)
    if exact is None:
        exact = KG == 0 or N <= 12
    if KG and N > 12 and not (N <= 160 and KA <= 2 and KG <= 19 and h <= 4 and max(refreshes) <= 7):
        raise ValueError('two-category DP requires N<=160, KA<=2, KG<=19, h<=4, r<=7')
    if exact and KG and N > 12:
        raise ValueError('exact=True for two-category competition requires N<=12')
    if KG == 0 and (min(KA, h)+1)**3 > 5000:
        raise ValueError('pure-AK reference state budget exceeded; use KA<=2 for published cases')
    one = ONE if exact else 1.0
    states = {(): one}
    for i in range(3):
        new = defaultdict(Fraction if exact else float)
        for state, mass in states.items():
            A, G = KA-sum(state[::2]), KG-sum(state[1::2])
            for hand, weight in category_law(N-i*h, A, G, h, exact):
                new[state+hand] += mass*weight
        states = new
    peak_states = len(states)
    for i in action_schedule(order, refreshes, schedule):
        new = defaultdict(Fraction if exact else float)
        for state, mass in states.items():
            if player_success(state, i, farmerPolicy):
                new[state] += mass
                continue
            a, g = state[2*i:2*i+2]
            A, G = KA-sum(state[::2]), KG-sum(state[1::2])
            pool = N-3*h
            if model == 'return-first':
                pool, A, G = pool+h, A+a, G+g
            for hand, weight in category_law(pool, A, G, h, exact):
                new[state[:2*i]+hand+state[2*i+2:]] += mass*weight
        states = new
        peak_states = max(peak_states, len(states))
    total = lambda terms: sum(terms, ZERO) if exact else fsum(terms)
    rows = []
    for state, mass in states.items():
        p = one if state[0] else tail(N-3*h, KA-sum(state[::2]), d, 1)
        rows.append((state, mass, p if exact else float(p)))
    return {
        'landlordAK': total(mass*p for _, mass, p in rows),
        'farmerGood': [total(mass for st, mass, _ in rows if st[2*i+1] >= 2) for i in (1, 2)],
        'farmerAK': [total(mass for st, mass, _ in rows if st[2*i] >= 1) for i in (1, 2)],
        'bothFarmersGood': total(mass for st, mass, _ in rows if st[3] >= 2 and st[5] >= 2),
        'jointProbability': total(mass*p for st, mass, p in rows if st[3] >= 2 and st[5] >= 2),
        'landlordAndFarmerGood': [total(mass*p for st, mass, p in rows if st[2*i+1] >= 2) for i in (1, 2)],
        'mass': total(states.values()), 'stateCount': len(states), 'peakStateCount': peak_states,
        'arithmetic': 'exact-rational' if exact else 'independent-float-finite-state',
    }


def brute_single(*, N, K, h, r, d=0, t=1, model='return-first', opponents='none', o=0, b=0):
    """Enumerate labeled physical subsets, not the count-state recurrence."""
    o, b = validate_single(N, K, h, r, d, t, model, opponents, o, b)
    deck = frozenset(range(N))
    def solve(unlocked):
        def targets(hand):
            return sum(c < K for c in hand)
        @lru_cache(maxsize=None)
        def finish(hand, left):
            hand = frozenset(hand)
            if targets(hand) >= t:
                return ONE
            if left:
                pool = unlocked if model == 'return-first' else unlocked-hand
                options = tuple(combinations(sorted(pool), h))
                return sum((finish(v, left-1) for v in options), ZERO)/len(options)
            options = tuple(combinations(sorted(unlocked-hand), d))
            return Fraction(sum(targets(hand)+targets(extra) >= t for extra in options), len(options))
        hands = tuple(combinations(sorted(unlocked), h))
        return sum((finish(hand, r) for hand in hands), ZERO)/len(hands)
    if opponents == 'none':
        return solve(deck)
    if opponents == 'fixed':
        locked = frozenset(list(range(b))+list(range(K, K+o-b)))
        return solve(deck-locked)
    locked_hands = tuple(combinations(range(N), o))
    return sum((solve(deck-frozenset(locked)) for locked in locked_hands), ZERO)/len(locked_hands)


def brute_farmer(*, N, P, W, h, r, event, model):
    farmer_probability(N=N, P=P, W=W, h=h, r=r, event=event, model=model)
    deck = frozenset(range(N))
    def good(hand):
        return farmer_event(sum(c < P for c in hand), sum(P <= c < P+W for c in hand), event)
    @lru_cache(maxsize=None)
    def recurse(hand, left):
        if good(hand):
            return ONE
        if not left:
            return ZERO
        pool = deck if model == 'return-first' else deck-frozenset(hand)
        hands = tuple(combinations(sorted(pool), h))
        return sum((recurse(v, left-1) for v in hands), ZERO)/len(hands)
    hands = tuple(combinations(range(N), h))
    return sum((recurse(hand, r) for hand in hands), ZERO)/len(hands)


def brute_farmer_outcomes(*, N, P, W, h, r, event, model):
    """Labeled physical-card enumeration returning (success, zero, nonzeroFail)."""
    farmer_probability(N=N, P=P, W=W, h=h, r=r, event=event, model=model)
    deck = frozenset(range(N))
    def counts(hand):
        return sum(c < P for c in hand), sum(P <= c < P+W for c in hand)
    @lru_cache(maxsize=None)
    def recurse(hand, left):
        p, w = counts(hand)
        if farmer_event(p, w, event):
            return (ONE, ZERO, ZERO)
        if not left:
            return (ZERO, ONE, ZERO) if p+w == 0 else (ZERO, ZERO, ONE)
        pool = deck if model == 'return-first' else deck-frozenset(hand)
        hands = tuple(combinations(sorted(pool), h))
        s_sum = z_sum = nz_sum = ZERO
        for v in hands:
            s, z, nz = recurse(v, left-1)
            s_sum += s
            z_sum += z
            nz_sum += nz
        n = len(hands)
        return (s_sum/n, z_sum/n, nz_sum/n)
    hands = tuple(combinations(range(N), h))
    s_sum = z_sum = nz_sum = ZERO
    for hand in hands:
        s, z, nz = recurse(hand, r)
        s_sum += s
        z_sum += z
        nz_sum += nz
    n = len(hands)
    return {'success': s_sum/n, 'zero': z_sum/n, 'nonzeroFail': nz_sum/n}


def brute_race(*, N, KA, KG=0, h=1, refreshes=(1, 1, 1), order=(0, 1, 2),
                      model='return-first', farmerPolicy='defense-only', d=None, d3=None, farmerPolicies=None, schedule='round-robin'):
    """Tiny-deck reference with individual identities and complete histories."""
    d, farmerPolicy = resolve_race_options(d, d3, farmerPolicy, farmerPolicies)
    validate_competition(N, KA, KG, h, refreshes, order, model, farmerPolicy, d, schedule)
    if N > 9:
        raise ValueError('labeled exhaustive competition reference requires N<=9')
    deck, actions = frozenset(range(N)), action_schedule(order, refreshes, schedule)
    def counts(hands):
        return tuple(v for hand in hands for v in (sum(c < KA for c in hand), sum(KA <= c < KA+KG for c in hand)))
    names = ('landlordAK', 'farmer1Good', 'farmer2Good', 'bothFarmersGood', 'jointProbability', 'mass')
    @lru_cache(maxsize=None)
    def finish(hands, step):
        state = counts(hands)
        if step == len(actions):
            pool = deck-frozenset(c for hand in hands for c in hand)
            extras = tuple(combinations(sorted(pool), d))
            ak = Fraction(sum(state[0] >= 1 or any(c < KA for c in extra) for extra in extras), len(extras))
            f1, f2 = state[3] >= 2, state[5] >= 2
            return (ak, Fraction(f1), Fraction(f2), Fraction(f1 and f2), ak*(f1 and f2), ONE)
        i = actions[step]
        if player_success(state, i, farmerPolicy):
            return finish(hands, step+1)
        excluded = frozenset(c for j, hand in enumerate(hands) for c in hand if model == 'draw-first' or j != i)
        options = tuple(combinations(sorted(deck-excluded), h))
        sums = [ZERO]*len(names)
        for hand in options:
            row = finish(hands[:i]+(hand,)+hands[i+1:], step+1)
            sums = [a+b for a, b in zip(sums, row)]
        return tuple(v/len(options) for v in sums)
    def deal(hands, pool):
        if len(hands) == 3:
            return finish(hands, 0)
        options = tuple(combinations(sorted(pool), h))
        sums = [ZERO]*len(names)
        for hand in options:
            row = deal(hands+(hand,), pool-frozenset(hand))
            sums = [a+b for a, b in zip(sums, row)]
        return tuple(v/len(options) for v in sums)
    return dict(zip(names, deal((), deck)))


def wilson(successes, trials):
    z = 1.959963984540054
    integer('trials', trials, 1)
    integer('successes', successes, 0, trials)
    p, denom = successes/trials, 1+z*z/trials
    middle = (p+z*z/(2*trials))/denom
    radius = z*sqrt(p*(1-p)/trials+z*z/(4*trials*trials))/denom
    return [0.0 if successes == 0 else max(0.0, middle-radius),
            1.0 if successes == trials else min(1.0, middle+radius)]


def physical_draw(pool, n, rng):
    """Uniform draw by swapping individual labeled cards out of the pool."""
    hand = []
    for _ in range(n):
        j = rng.randrange(len(pool))
        hand.append(pool[j])
        pool[j] = pool[-1]
        pool.pop()
    return hand


def monte_carlo(api, params, trials=100000, seed=20261124):
    """Independent physical-card experiment; never Bernoulli(theory_p)."""
    integer('trials', trials, 1)
    rng = random.Random(seed)
    model, N, h = params['model'], params['N'], params['h']
    if api not in ('successProbability', 'farmerProbability', 'multiPlayerRace'):
        raise ValueError('unsupported simulation API')
    shared = api == 'multiPlayerRace'
    if shared:
        shared_d, policies = resolve_race_options(params.get('d'), params.get('d3'),
                                               params.get('farmerPolicy', 'defense-only'), params.get('farmerPolicies'))
        validate_competition(N, params['KA'], params.get('KG', 0), h, params['refreshes'], params['order'], model,
                             policies, shared_d, params.get('schedule', 'round-robin'))
    elif api == 'successProbability':
        validate_single(N, params['K'], h, params['r'], params['d'], params['t'], model,
                        params.get('opponents', 'none'), params.get('o', 0), params.get('b', 0))
    else:
        farmer_probability(**{**params, 'r': 0})
    keys = ['landlordAK', 'farmer1Good', 'farmer2Good', 'bothFarmersGood', 'jointProbability'] if shared else ['success']
    counts = dict.fromkeys(keys, 0)
    for _ in range(trials):
        pool = list(range(N))
        if shared:
            KA, KG = params['KA'], params.get('KG', 0)
            hands = [physical_draw(pool, h, rng) for _ in range(3)]
            for i in action_schedule(params['order'], params['refreshes'], params.get('schedule', 'round-robin')):
                st = tuple(v for hand in hands for v in (sum(c < KA for c in hand), sum(KA <= c < KA+KG for c in hand)))
                if player_success(st, i, policies):
                    continue
                old = hands[i]
                if model == 'return-first':
                    pool.extend(old)
                hands[i] = physical_draw(pool, h, rng)
                if model == 'draw-first':
                    pool.extend(old)
            extra = physical_draw(pool, shared_d, rng)
            ak = any(c < KA for c in hands[0]+extra)
            f1 = sum(KA <= c < KA+KG for c in hands[1]) >= 2
            f2 = sum(KA <= c < KA+KG for c in hands[2]) >= 2
            flags = [ak, f1, f2, f1 and f2, ak and f1 and f2]
        else:
            if api == 'successProbability':
                K = params['K']
                opponents = params.get('opponents', 'none')
                if opponents == 'random':
                    physical_draw(pool, params['o'], rng)
                elif opponents == 'fixed':
                    locked = set(list(range(params['b']))+list(range(K, K+params['o']-params['b'])))
                    pool = [c for c in pool if c not in locked]
                target = lambda hand: sum(c < K for c in hand) >= params['t']
            else:
                P, W = params['P'], params['W']
                target = lambda hand: farmer_event(sum(c < P for c in hand), sum(P <= c < P+W for c in hand), params['event'])
            hand = physical_draw(pool, h, rng)
            for _ in range(params['r']):
                if target(hand):
                    break
                old = hand
                if model == 'return-first':
                    pool.extend(old)
                hand = physical_draw(pool, h, rng)
                if model == 'draw-first':
                    pool.extend(old)
            if api == 'successProbability':
                hand += physical_draw(pool, params['d'], rng)
            flags = [target(hand)]
        for key, flag in zip(keys, flags):
            counts[key] += bool(flag)
    return {'seed': seed, 'trials': trials, 'method': 'physical-labeled-cards-without-replacement',
            'interpretation': 'seeded model experiment; not server measurements',
            'outcomes': {key: {'count': n, 'estimate': n/trials, 'wilson95': wilson(n, trials)} for key, n in counts.items()}}


def rational(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def case(id_, api, params, **extra):
    if api == 'successProbability' and params.get('opponents') == 'none':
        if params.get('o', 0) != 0 or params.get('b', 0) != 0:
            extra['inputNormalization'] = {'ignoredOpponentFields': {'o': params.get('o', 0), 'b': params.get('b', 0)},
                                           'note': 'Unused opponent fields are explicitly canonicalized to o=b=0 before public API calls.'}
        params = {**params, 'o': 0, 'b': 0}
    p = success_probability(**params) if api == 'successProbability' else farmer_probability(**params)
    return {'id': id_, 'api': api, 'params': params, 'probability': float(p), 'exact': rational(p), **extra}


def competition_case(id_, params):
    output = multi_player_race(**params)
    data = {key: ([float(v) for v in value] if isinstance(value, list) else float(value) if isinstance(value, Fraction) else value)
            for key, value in output.items()}
    if output['arithmetic'] == 'exact-rational':
        data['exact'] = {key: ([rational(v) for v in value] if isinstance(value, list) else rational(value))
                         for key, value in output.items() if isinstance(value, (Fraction, list))}
    return {'id': id_, 'api': 'multiPlayerRace', 'params': params, 'results': data}


def build_results(with_simulation=True, trials=100000):
    singles, farmers, opponents, sensitivity, competition, references = [], [], [], [], [], []
    for model in MODELS:
        for r in range(8):
            singles.append(case(f'ak-160-{model}-r{r}', 'successProbability',
                                dict(N=160, K=2, h=4, r=r, d=3, t=1, model=model, opponents='none', o=0, b=0)))
            for event in EVENTS:
                farmers.append(case(f'farmer-{event}-{model}-r{r}', 'farmerProbability',
                                    dict(N=160, P=12, W=7, h=4, r=r, event=event, model=model)))
        for r in range(8):
            sensitivity.append(case(f'ak-161-{model}-r{r}', 'successProbability', dict(N=161, K=2, h=4, r=r, d=3, t=1, model=model)))
        for b in range(3):
            opponents.append(case(f'fixed-o8-b{b}-{model}', 'successProbability',
                                  dict(N=160, K=2, h=4, r=7, d=3, t=1, model=model, opponents='fixed', o=8, b=b)))
        opponents.append(case(f'random-o8-{model}', 'successProbability',
                              dict(N=160, K=2, h=4, r=7, d=3, t=1, model=model, opponents='random', o=8, b=0),
                              mixing=[{'B': B, 'weight': float(w), 'exact': rational(w)} for B, w in hypergeom(160, 2, 8)]))
        for N, K, h, r, d, t in [(8, 3, 2, 2, 1, 2), (10, 4, 3, 3, 2, 3), (10000, 2, 1, 50, 1, 2),
                                (160, 2, 4, 0, 3, 3), (160, 0, 4, 7, 3, 1), (20, 20, 2, 2, 1, 2), (20, 3, 0, 2, 3, 1), (5, 0, 4, 0, 1, 0), (5, 2, 4, 0, 1, 2), (5, 0, 4, 7, 1, 0), (5, 5, 4, 7, 1, 1)]:
            references.append(case(f'reference-{N}-{K}-{h}-{r}-{d}-{t}-{model}', 'successProbability',
                                   dict(N=N, K=K, h=h, r=r, d=d, t=t, model=model)))
        for label, K in [('peach', 12), ('nullification', 7)]:
            for budget in (3, 7):
                sensitivity.append(case(f'only-{label}-{model}-r{budget}', 'successProbability',
                                        dict(N=160, K=K, h=4, r=budget, d=0, t=2, model=model)))
        for refreshes in ([7, 7, 7], [7, 3, 3]):
            suffix = '' if refreshes == [7, 7, 7] else '-budget733'
            for policy, KG in [('ak-only', 0), ('defense-only', 19), ('defense-or-ak', 19), ('ak-only', 19)]:
                for order in ([0, 1, 2], [1, 2, 0]):
                    params = dict(N=160, KA=2, KG=KG, h=4, refreshes=refreshes, order=order,
                                  model=model, farmerPolicy=policy, d=3)
                    competition.append(competition_case(f'competition-{model}-{policy}-kg{KG}-order{"".join(map(str, order))}{suffix}', params))
    for model in MODELS:
        references.append(case(f'none-ignored-opponents-{model}', 'successProbability',
                               dict(N=12, K=3, h=2, r=2, d=1, t=2, model=model, opponents='none', o=8, b=7)))
    p = tail(160, 2, 35, 1)
    sensitivity.append({'id': 'permanent-exclusion-counterexample-35', 'api': None,
                        'params': {'N': 160, 'K': 2, 'h': 4, 'r': 7, 'd': 3, 't': 1, 'distinctDraws': 35},
                        'probability': float(p), 'exact': rational(p),
                        'interpretation': 'Counterexample only: the seven rejected hands stay excluded; eight candidate hands plus 3 extra cards are 35 distinct cards; not either replacement mechanism.'})
    exhaustive = []
    for model in MODELS:
        params = dict(N=6, K=2, h=2, r=2, d=1, t=2, model=model)
        p, brute = success_probability(**params), brute_single(**params)
        assert p == brute
        exhaustive.append({'api': 'successProbability', 'params': params, 'probability': float(p), 'exact': rational(p), 'labeledEnumerationMatches': True})
        for event in EVENTS:
            params = dict(N=6, P=2, W=1, h=2, r=1, event=event, model=model)
            p, brute = farmer_probability(**params), brute_farmer(**params)
            assert p == brute
            exhaustive.append({'api': 'farmerProbability', 'params': params, 'probability': float(p), 'exact': rational(p), 'labeledEnumerationMatches': True})
        params = dict(N=6, KA=2, KG=1, h=1, refreshes=[1, 1, 1], order=[1, 2, 0], model=model, farmerPolicy='defense-or-ak', d=1)
        ref, brute = multi_player_race(**params), brute_race(**params)
        assert all(ref[k] == brute[k] for k in ('landlordAK', 'bothFarmersGood', 'jointProbability', 'mass'))
        approximate = multi_player_race(**params, exact=False)
        err = max(abs(float(ref[k])-approximate[k]) for k in ('landlordAK', 'bothFarmersGood', 'jointProbability', 'mass'))
        exhaustive.append({'api': 'multiPlayerRace', 'params': params, 'landlordAK': float(ref['landlordAK']),
                           'exact': rational(ref['landlordAK']), 'results': competition_case('tiny', params)['results'],
                           'labeledEnumerationMatches': True, 'floatMaxError': err})
        params = dict(N=8, KA=1, KG=4, h=2, refreshes=[0, 1, 1], order=[1, 2, 0], model=model,
                      farmerPolicy='defense-or-ak', d=1)
        ref, brute = multi_player_race(**params), brute_race(**params)
        assert ref['farmerGood'] == [brute['farmer1Good'], brute['farmer2Good']]
        assert all(ref[k] == brute[k] for k in ('landlordAK', 'bothFarmersGood', 'jointProbability', 'mass'))
        approximate = multi_player_race(**params, exact=False)
        err = max(abs(float(ref[k])-approximate[k]) for k in ('landlordAK', 'bothFarmersGood', 'jointProbability', 'mass'))
        exhaustive.append({'api': 'multiPlayerRace', 'params': params, 'results': competition_case('tiny-good', params)['results'],
                           'labeledEnumerationMatches': True, 'floatMaxError': err})
    headline = {model: {'landlordAK': next(c['probability'] for c in singles if c['params']['model'] == model and c['params']['r'] == 7),
                        'farmerUnion': next(c['probability'] for c in farmers if c['params']['model'] == model and c['params']['r'] == 7 and c['params']['event'] == 'union')} for model in MODELS}
    result = {'schemaVersion': 1,
              'modelMetadata': {'date': '2026-11-24', 'N160': 'calculation benchmark only; not a verified current game deck',
                                'openingHandSize': 4, 'extraRefreshes': 7, 'candidateHands': 8,
                                'stoppingPolicy': 'Stop on the opening-hand target; otherwise use all r extra refreshes. No global optimality claim for d>0,t>1.',
                                'mechanisms': {'return-first': 'Return own previous hand and uniformly reshuffle before drawing replacement.',
                                               'draw-first': 'Draw excluding only the immediately preceding own hand, then return the old hand.'},
                                'opponentsNone': 'Single-player unlocked population, not a complete three-player game. Published API inputs explicitly canonicalize unused o,b to zero.',
                                'randomOpponents': 'Uniform o-card hand locked once; exact hypergeometric B mixture, never substitution of E[B].',
                                'farmerCategories': 'P=12 and W=7 are disjoint; no farmer extra draw.',
                                'sharedModel': 'Initial joint without-replacement deal in seats 0,1,2. Explicit order governs refreshes. Success stops own refreshes; opponents current hands stay excluded. Landlord d=3 excludes all three final hands.',
                                'jointProbabilityEvent': 'landlord final AK>=1 AND farmer1 good>=2 AND farmer2 good>=2',
                                'arithmetic': 'single/farmer/static-opponent and pure-AK competition: Fraction/math.comb; full two-category shared DP: independent positive float summation.',
                                'simulation': 'Physical labeled-card seeded model experiment, not game-server measurements.', 'referenceLimits': 'Single/farmer: N<=10000, h/d<=30, r<=50. Large two-category shared: N<=160, KA<=2, KG<=19, h<=4, refreshes<=7; exact two-category requires N<=12. Pure-AK reference has a 5000-state preflight budget.', 'tolerance': 1e-12},
              'headline': headline, 'singleCases': singles, 'farmerCases': farmers, 'opponentCases': opponents,
              'sensitivityCases': sensitivity, 'referenceCases': references, 'competitionCases': competition,
              'verification': {'smallDeckExhaustive': exhaustive, 'monteCarlo': []}}
    if with_simulation:
        selected = [c for c in singles if c['params']['r'] == 7]
        selected += [c for c in farmers if c['params']['r'] == 7 and c['params']['event'] == 'union']
        selected += [c for c in competition if c['params']['KG'] == 19 and c['params']['farmerPolicy'] == 'defense-or-ak' and c['params']['order'] == [0, 1, 2] and c['params']['refreshes'] == [7, 7, 7]]
        for c in selected:
            experiment = monte_carlo(c['api'], c['params'], trials=trials)
            theory = {'success': c['probability']} if c['api'] != 'multiPlayerRace' else {
                'landlordAK': c['results']['landlordAK'], 'farmer1Good': c['results']['farmerGood'][0],
                'farmer2Good': c['results']['farmerGood'][1], 'bothFarmersGood': c['results']['bothFarmersGood'], 'jointProbability': c['results']['jointProbability']}
            for key, value in theory.items():
                row = experiment['outcomes'][key]
                row['theory'] = value
                row['theoryInsideWilson95'] = row['wilson95'][0] <= value <= row['wilson95'][1]
            result['verification']['monteCarlo'].append({'caseId': c['id'], **experiment})
    return result


def compare_results(current, expected, path='$', tolerance=1e-12):
    """Structural/rational/MC counts must match; floats permit platform rounding."""
    if isinstance(expected, dict):
        if not isinstance(current, dict) or current.keys() != expected.keys():
            return f'{path}: object keys differ'
        for key in expected:
            mismatch = compare_results(current[key], expected[key], f'{path}.{key}', tolerance)
            if mismatch:
                return mismatch
    elif isinstance(expected, list):
        if not isinstance(current, list) or len(current) != len(expected):
            return f'{path}: list lengths differ'
        for index, value in enumerate(expected):
            mismatch = compare_results(current[index], value, f'{path}[{index}]', tolerance)
            if mismatch:
                return mismatch
    elif isinstance(expected, float):
        if type(current) not in (int, float) or not isfinite(current) or abs(current-expected) > tolerance:
            return f'{path}: expected {expected}, got {current}'
    elif type(current) is not type(expected) or current != expected:
        return f'{path}: expected {expected!r}, got {current!r}'
    return None


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--write', action='store_true')
    action.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    data = build_results()
    if args.write:
        RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')
        print(f'Wrote {RESULTS}')
        print(json.dumps(data['headline'], ensure_ascii=False))
        return 0
    if not RESULTS.exists():
        print(f'Missing {RESULTS}; run calculate.py --write', file=sys.stderr)
        return 1
    mismatch = compare_results(json.loads(RESULTS.read_text(encoding='utf-8')), data)
    if mismatch:
        print(mismatch, file=sys.stderr)
        return 1
    print('PASS: public results match independent rational/finite-state recomputation and seeded physical simulation.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
