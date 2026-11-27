"""Exact rational and labeled-deck tests; no third-party packages or JS internals."""
from fractions import Fraction
import importlib.util
import json
from math import comb, sqrt
from pathlib import Path
import unittest
import sys
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('sgs_independent_reference', ROOT / 'scripts' / 'calculate.py')
ref = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ref)


class IndependentReferenceTests(unittest.TestCase):
    def test_hypergeometric_normalization_and_mean(self):
        for N in range(1, 12):
            for K in range(N+1):
                for h in range(N+1):
                    law = ref.hypergeom(N, K, h)
                    self.assertEqual(sum(p for _, p in law), 1)
                    self.assertEqual(sum(x*p for x, p in law), Fraction(h*K, N))

    def test_multivariate_normalization(self):
        for N in range(1, 9):
            for P in range(N+1):
                for W in range(N-P+1):
                    for h in range(min(N, 4)+1):
                        self.assertEqual(sum(p for _, p in ref.category_law(N, P, W, h)), 1)

    def test_single_labeled_exhaustive(self):
        for model in ref.MODELS:
            for N, K, h, r, d, t in [(6, 2, 2, 2, 1, 2), (5, 1, 1, 3, 1, 1),
                                    (6, 3, 2, 1, 1, 3), (4, 2, 0, 2, 2, 2),
                                    (4, 4, 1, 1, 1, 2)]:
                with self.subTest(model=model, N=N, K=K, t=t):
                    params = dict(N=N, K=K, h=h, r=r, d=d, t=t, model=model)
                    self.assertEqual(ref.success_probability(**params), ref.brute_single(**params))

    def test_farmer_labeled_exhaustive(self):
        for model in ref.MODELS:
            for event in ref.EVENTS:
                for P, W in [(2, 1), (0, 3), (3, 3)]:
                    params = dict(N=6, P=P, W=W, h=2, r=2, event=event, model=model)
                    with self.subTest(**params):
                        self.assertEqual(ref.farmer_probability(**params), ref.brute_farmer(**params))
                        dist = ref.farmer_outcome_distribution(**params)
                        brute = ref.brute_farmer_outcomes(**params)
                        self.assertEqual(dist['success'], brute['success'])
                        self.assertEqual(dist['zero'], brute['zero'])
                        self.assertEqual(dist['nonzeroFail'], brute['nonzeroFail'])
                        self.assertEqual(dist['success']+dist['fail'], 1)

    def test_farmer_bricked_zero_scenario(self):
        for model in ref.MODELS:
            for r in (0, 3, 7):
                dist = ref.farmer_outcome_distribution(N=160, P=12, W=7, h=4, r=r, event='union', model=model)
                self.assertEqual(dist['success'], ref.farmer_probability(N=160, P=12, W=7, h=4, r=r, event='union', model=model))
                self.assertEqual(dist['success']+dist['zero']+dist['nonzeroFail'], 1)
                self.assertEqual(dist['zero']+dist['nonzeroFail'], dist['fail'])
            from_one = ref.farmer_outcome_distribution(N=160, P=12, W=7, h=4, r=7, event='union', model=model, initial_hand=(1, 0))
            self.assertEqual(from_one['success']+from_one['fail'], 1)
            if model == 'return-first':
                prev = ref.farmer_outcome_distribution(N=160, P=12, W=7, h=4, r=6, event='union', model=model)
                self.assertEqual(from_one['zero'], prev['zero'])

    def test_fixed_and_random_labeled_opponents(self):
        for model in ref.MODELS:
            for opponents, b in [('fixed', 0), ('fixed', 1), ('fixed', 2), ('random', 0)]:
                params = dict(N=7, K=2, h=2, r=2, d=1, t=2, model=model, opponents=opponents, o=2, b=b)
                with self.subTest(**params):
                    self.assertEqual(ref.success_probability(**params), ref.brute_single(**params))

    def test_random_opponents_exact_mixture_not_average_card_count(self):
        params = dict(N=160, K=2, h=4, r=7, d=3, t=1, opponents='random', o=8)
        for model in ref.MODELS:
            mixed = sum(weight*ref.success_probability(N=160, K=2, h=4, r=7, d=3, t=1,
                                                       opponents='fixed', o=8, b=B, model=model)
                        for B, weight in ref.hypergeom(160, 2, 8))
            self.assertEqual(ref.success_probability(**params, model=model), mixed)
            self.assertNotEqual(mixed, ref.success_probability(N=160, K=2, h=4, r=7, d=3, t=1, model=model))
            self.assertEqual(ref.success_probability(**{**params, 'r': 0}, model=model), ref.tail(160, 2, 7, 1))

    def test_zero_refreshes_is_combined_without_replacement_draw(self):
        for model in ref.MODELS:
            for t in (1, 2, 3, 5):
                self.assertEqual(ref.success_probability(N=20, K=5, h=3, r=0, d=2, t=t, model=model),
                                 ref.tail(20, 5, 5, t))

    def test_seven_extra_refreshes_mean_eight_hands(self):
        q0 = Fraction(comb(158, 4), comb(160, 4))
        q_draw = Fraction(comb(154, 4), comb(156, 4))
        q_extra = Fraction(comb(154, 3), comb(156, 3))
        self.assertEqual(ref.success_probability(N=160, K=2, h=4, r=7, d=3), 1-q0**8*q_extra)
        self.assertEqual(ref.success_probability(N=160, K=2, h=4, r=7, d=3, model='draw-first'), 1-q0*q_draw**7*q_extra)

    def test_draw_first_threshold_two_is_not_constant_failure_power(self):
        law = ref.hypergeom(8, 3, 2)
        q0 = sum(p for x, p in law if x < 2)
        q1 = sum(p*sum(w for y, w in ref.hypergeom(6, 3-x, 2) if y < 2) for x, p in law if x < 2)/q0
        wrong = 1-q0*q1*q1
        correct = ref.success_probability(N=8, K=3, h=2, r=2, t=2, model='draw-first')
        self.assertNotEqual(correct, wrong)
        self.assertEqual(correct, ref.brute_single(N=8, K=3, h=2, r=2, t=2, model='draw-first'))

    def test_previous_hands_are_returned_not_permanently_excluded(self):
        p = ref.success_probability(N=8, K=1, h=2, r=2, model='draw-first')
        self.assertEqual(p, Fraction(2, 3))
        self.assertNotEqual(p, ref.tail(8, 1, 6, 1))

    def test_boundary_and_tiny_probability(self):
        for model in ref.MODELS:
            self.assertEqual(ref.success_probability(N=20, K=0, h=2, r=50, d=3, model=model), 0)
            self.assertEqual(ref.success_probability(N=20, K=20, h=2, r=50, d=3, t=5, model=model), 1)
            self.assertEqual(ref.success_probability(N=20, K=2, h=2, r=50, d=3, t=3, model=model), 0)
            self.assertEqual(ref.success_probability(N=10000, K=2, h=1, r=50, d=1, t=2, model=model), Fraction(1, 49995000))
            self.assertEqual(ref.success_probability(N=10000, K=1, h=1, r=0, model=model), Fraction(1, 10000))
            self.assertEqual(ref.farmer_probability(N=20, P=0, W=0, h=4, r=7, model=model), 0)
            self.assertEqual(ref.farmer_probability(N=20, P=20, W=0, h=2, r=7, event='one-each', model=model), 0)
            self.assertEqual(ref.farmer_probability(N=20, P=20, W=0, h=2, r=7, event='same-kind', model=model), 1)

    def test_certain_event_none_normalization_and_r0_capacity(self):
        for model in ref.MODELS:
            p = dict(N=5, K=2, h=4, r=0, d=1, model=model)
            self.assertEqual(ref.success_probability(**p, t=0), 1)
            self.assertEqual(ref.success_probability(**p, t=2), 1)
            self.assertEqual(ref.success_probability(**p, t=2, opponents='none', o=999, b=-99), 1)
            self.assertEqual(ref.brute_single(**p, t=0), 1)
            self.assertEqual(ref.success_probability(N=5, K=0, h=4, r=7, d=1, t=0, model=model), 1)
        with self.assertRaises(ValueError):
            ref.success_probability(N=5, K=0, h=4, r=0, d=2, t=0)

    def test_certain_farmer_events_need_no_unused_refresh_pool(self):
        for event in ('union', 'same-kind'):
            self.assertEqual(ref.farmer_probability(N=5, P=2, W=3, h=4, r=7, model='draw-first', event=event), 1)
        self.assertEqual(ref.farmer_probability(N=5, P=2, W=3, h=4, r=7, model='draw-first', event='one-each'), 1)
        with self.assertRaises(ValueError):
            ref.farmer_probability(N=5, P=5, W=0, h=4, r=7, model='draw-first', event='one-each')

    def test_three_farmer_events_are_distinct_and_overlap(self):
        probabilities = [ref.farmer_probability(N=160, P=12, W=7, h=4, r=0, event=e) for e in ref.EVENTS]
        union, same, each = probabilities
        self.assertGreater(union, same)
        self.assertGreater(union, each)
        overlap = sum(p for (a, b), p in ref.category_law(160, 12, 7, 4) if (a >= 2 or b >= 2) and a >= 1 and b >= 1)
        self.assertEqual(union, same+each-overlap)
        self.assertGreater(overlap, 0)

    def test_monotonic_refresh_success(self):
        for model in ref.MODELS:
            values = [ref.success_probability(N=160, K=2, h=4, r=r, d=3, model=model) for r in range(8)]
            self.assertEqual(values, sorted(values))
            for event in ref.EVENTS:
                values = [ref.farmer_probability(N=160, P=12, W=7, h=4, r=r, event=event, model=model) for r in range(8)]
                self.assertEqual(values, sorted(values))

    def test_invalid_parameters(self):
        invalid = [{'N': 0}, {'N': 10001}, {'K': 21}, {'K': -1}, {'h': 31}, {'r': 51},
                   {'d': 31}, {'t': -1}, {'r': 0.5}, {'K': True}, {'model': 'permanent'},
                   {'opponents': 'bad'},
                   {'opponents': 'random', 'o': 2, 'b': 1},
                   {'opponents': 'fixed', 'o': 2, 'b': 2, 'K': 1},
                   {'opponents': 'fixed', 'o': 4, 'b': 0, 'K': 19},
                   {'h': 19, 'd': 2}, {'h': 11, 'r': 1, 'd': 0, 'model': 'draw-first'}]
        for patch in invalid:
            with self.subTest(**patch), self.assertRaisesRegex(ValueError, '.+'):
                ref.success_probability(**{**dict(N=20, K=2, h=2, r=0, d=1), **patch})
        for patch in [{'P': 21}, {'W': 21}, {'P': 14, 'W': 7}, {'event': 'invalid'}, {'W': 1.5}]:
            with self.subTest(**patch), self.assertRaisesRegex(ValueError, '.+'):
                ref.farmer_probability(**{**dict(N=20, P=2, W=3), **patch})

    def test_shared_labeled_history_enumeration(self):
        for model in ref.MODELS:
            for policy in ref.POLICIES:
                params = dict(N=6, KA=2, KG=1, h=1, refreshes=(1, 1, 1), order=(1, 2, 0),
                              model=model, farmerPolicy=policy, d=1)
                exact, brute = ref.multi_player_race(**params), ref.brute_race(**params)
                self.assertEqual(exact['mass'], 1)
                self.assertEqual(exact['landlordAK'], brute['landlordAK'])
                self.assertEqual(exact['farmerGood'], [brute['farmer1Good'], brute['farmer2Good']])
                self.assertEqual(exact['bothFarmersGood'], brute['bothFarmersGood'])
                self.assertEqual(exact['jointProbability'], brute['jointProbability'])

    def test_shared_two_good_events_nontrivial_labeled_enumeration(self):
        # No-refresh deal still tests the joint category law and final pool.
        params = dict(N=8, KA=1, KG=4, h=2, refreshes=(0, 0, 0), d=1, farmerPolicy='defense-only')
        exact, brute = ref.multi_player_race(**params), ref.brute_race(**params)
        self.assertEqual(exact['farmerGood'], [brute['farmer1Good'], brute['farmer2Good']])
        self.assertEqual(exact['jointProbability'], brute['jointProbability'])
        self.assertGreater(exact['jointProbability'], 0)
        self.assertLess(exact['jointProbability'], exact['bothFarmersGood'])

    def test_shared_two_good_refreshes_labeled_enumeration(self):
        for model in ref.MODELS:
            for policy in ref.POLICIES:
                params = dict(N=8, KA=1, KG=4, h=2, refreshes=(0, 1, 0), order=(2, 1, 0),
                              d=1, model=model, farmerPolicy=policy)
                exact, brute = ref.multi_player_race(**params), ref.brute_race(**params)
                for key in ('landlordAK', 'bothFarmersGood', 'jointProbability', 'mass'):
                    self.assertEqual(exact[key], brute[key])
                self.assertEqual(exact['farmerGood'], [brute['farmer1Good'], brute['farmer2Good']])
                self.assertGreater(exact['jointProbability'], 0)

    def test_independent_float_shared_vs_fraction(self):
        for model in ref.MODELS:
            params = dict(N=10, KA=2, KG=4, h=2, refreshes=(2, 1, 2), order=(2, 0, 1),
                          model=model, farmerPolicy='defense-or-ak', d=1)
            exact = ref.multi_player_race(**params, exact=True)
            approx = ref.multi_player_race(**params, exact=False)
            for key in ('landlordAK', 'bothFarmersGood', 'jointProbability', 'mass'):
                self.assertLessEqual(abs(float(exact[key])-approx[key]), 1e-12)
            for key in ('farmerGood', 'farmerAK', 'landlordAndFarmerGood'):
                for a, b in zip(exact[key], approx[key]):
                    self.assertLessEqual(abs(float(a)-b), 1e-12)

    def test_shared_order_and_schedule_change_outcomes(self):
        params = dict(N=30, KA=2, KG=0, h=2, refreshes=(3, 3, 3), d=1, farmerPolicy='ak-only')
        first = ref.multi_player_race(**params, order=(0, 1, 2))
        last = ref.multi_player_race(**params, order=(1, 2, 0))
        blocks = ref.multi_player_race(**params, order=(0, 1, 2), schedule='blocks')
        self.assertNotEqual(first['landlordAK'], last['landlordAK'])
        self.assertNotEqual(first['landlordAK'], blocks['landlordAK'])
        self.assertEqual(first['mass'], 1)
        self.assertEqual(last['mass'], 1)
        self.assertEqual(blocks['mass'], 1)

    def test_shared_public_aliases_explicit_order_and_mixed_policies(self):
        base = dict(N=8, KA=1, KG=4, h=2, refreshes=(0, 1, 1), d=1,
                    farmerPolicies=('defense-only', 'ak-only'))
        for model in ref.MODELS:
            a = ref.multi_player_race(**base, order=(1, 2, 0), model=model)
            b = ref.multi_player_race(**{k: v for k, v in base.items() if k != 'd'}, d3=1, order=(1, 2), model=model)
            self.assertEqual(a, b)
            brute = ref.brute_race(**base, order=(1, 2), model=model)
            self.assertEqual(a['landlordAK'], brute['landlordAK'])
            self.assertEqual(a['jointProbability'], brute['jointProbability'])
            fixed = ref.multi_player_race(N=160, KA=2, KG=0, h=4, refreshes=(7, 0, 0), d=3,
                                         farmerPolicy='ak-only', model=model)
            single = ref.success_probability(N=160, K=2, h=4, r=7, d=3, model=model, opponents='random', o=8)
            self.assertEqual(fixed['landlordAK'], single)
        self.assertEqual(ref.multi_player_race(N=6, KA=6, KG=0, h=2, refreshes=(7, 7, 7), d=0,
                                             farmerPolicy='ak-only', model='draw-first')['landlordAK'], 1)

    def test_shared_domain_guard(self):
        for patch in [{'N': 161, 'KG': 19}, {'N': 160, 'KG': 20}, {'N': 160, 'KA': 3, 'KG': 19},
                      {'N': 160, 'KG': 19, 'refreshes': (8, 7, 7)}, {'order': (0, 0, 1)},
                      {'refreshes': (7, 7)}, {'N': 12, 'h': 4, 'd': 1}, {'d': 1, 'd3': 2}, {'farmerPolicies': ['ak-only']}]:
            with self.subTest(**patch), self.assertRaises(ValueError):
                ref.multi_player_race(**{**dict(N=160, KA=2, KG=0), **patch})

    def test_public_exact_case_numbers(self):
        data = json.loads(ref.RESULTS.read_text(encoding='utf-8'))
        self.assertEqual(data['modelMetadata']['date'], '2026-11-24')
        self.assertEqual(data['modelMetadata']['candidateHands'], 8)
        for group in ('singleCases', 'farmerCases', 'opponentCases', 'sensitivityCases', 'referenceCases'):
            for row in data[group]:
                if row['api'] is None:
                    p = ref.tail(row['params']['N'], row['params']['K'], row['params']['distinctDraws'], 1)
                else:
                    function = ref.success_probability if row['api'] == 'successProbability' else ref.farmer_probability
                    p = function(**row['params'])
                self.assertEqual(p, Fraction(int(row['exact']['numerator']), int(row['exact']['denominator'])))
                self.assertEqual(float(p), row['probability'])
        for row in data['competitionCases']:
            result = row['results']
            self.assertLessEqual(abs(result['mass']-1), 1e-12)
            self.assertLessEqual(result['jointProbability'], min(result['landlordAK'], result['bothFarmersGood']))
            if row['params']['KG'] == 0:
                self.assertEqual(result['arithmetic'], 'exact-rational')
                self.assertEqual(result['farmerGood'], [0, 0])
            else:
                self.assertEqual(result['arithmetic'], 'independent-float-finite-state')
        self.assertEqual(len(data['verification']['monteCarlo']), 6)
        for experiment in data['verification']['monteCarlo']:
            self.assertEqual(experiment['trials'], 100000)
            self.assertEqual(experiment['seed'], 20261124)
            for outcome in experiment['outcomes'].values():
                self.assertEqual(outcome['wilson95'], ref.wilson(outcome['count'], experiment['trials']))

    def test_physical_monte_carlo_is_seeded_and_near_theory(self):
        params = dict(N=12, K=2, h=2, r=2, d=1, t=1, model='draw-first')
        experiment = ref.monte_carlo('successProbability', params, trials=5000)
        self.assertEqual(experiment, ref.monte_carlo('successProbability', params, trials=5000))
        p = float(ref.success_probability(**params))
        estimate = experiment['outcomes']['success']['estimate']
        self.assertLess(abs(estimate-p), 6*sqrt(p*(1-p)/5000))
        rng = ref.random.Random(12)
        pool = list(range(20))
        a, b = ref.physical_draw(pool, 4, rng), ref.physical_draw(pool, 4, rng)
        self.assertEqual(len(set(a+b+pool)), 20)
        self.assertFalse(set(a) & set(b))

    def test_verifier_fails_on_error_nonfinite_or_excess_tolerance(self):
        import contextlib
        import io
        from types import SimpleNamespace
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location('reference_verifier', ROOT / 'scripts' / 'verify_reference.py')
        verifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verifier)
        row = dict(id='deliberate-unit-fixture', api='successProbability', params={})
        for output in ({'id': row['id'], 'result': 0.6}, {'id': row['id'], 'result': None},
                       {'id': row['id'], 'error': 'RangeError: deliberate unit fixture'}):
            out, err = io.StringIO(), io.StringIO()
            run = SimpleNamespace(returncode=0, stdout=json.dumps([output]), stderr='')
            with patch.object(verifier, 'public_cases', return_value=[row]),                  patch.object(verifier, 'independent_expected', return_value=0.5),                  patch.object(verifier.subprocess, 'run', return_value=run),                  contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(verifier.main([]), 1)
            self.assertIn('FAIL:', out.getvalue())
            self.assertIn('deliberate-unit-fixture', err.getvalue())

    def test_result_comparison_is_structural_and_nan_safe(self):
        self.assertIsNone(ref.compare_results({'x': [0.2, '12', 100]}, {'x': [0.2+1e-16, '12', 100]}))
        self.assertIsNotNone(ref.compare_results({'x': [0.2, '12', 101]}, {'x': [0.2, '12', 100]}))
        self.assertIsNotNone(ref.compare_results({'x': float('nan')}, {'x': 0.2}))
        self.assertIsNotNone(ref.compare_results({}, {'x': 0.2}))

    def test_wilson_boundaries(self):
        self.assertEqual(ref.wilson(0, 1000)[0], 0)
        self.assertEqual(ref.wilson(1000, 1000)[1], 1)
        self.assertGreater(ref.wilson(0, 1000)[1], 0)
        self.assertLess(ref.wilson(1000, 1000)[0], 1)


if __name__ == '__main__':
    unittest.main()
