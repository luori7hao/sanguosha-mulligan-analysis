#!/usr/bin/env python3
"""Compare independent references through ONLY the JS public API, never internals.

Missing Node/module, an API error, non-finite output or discrepancy fails.
"""
from __future__ import annotations
import argparse
from fractions import Fraction
import importlib.util
import json
from math import isfinite
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'docs' / 'data' / 'results.json'
MODULE = ROOT / 'docs' / 'assets' / 'probability.js'
SPEC = importlib.util.spec_from_file_location('sgs_independent_reference', ROOT / 'scripts' / 'calculate.py')
REFERENCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REFERENCE)
PROBABILITY_KEYS = ('landlordAK', 'farmerGood', 'farmerAK', 'bothFarmersGood',
                    'landlordAndFarmerGood', 'jointProbability', 'mass')
NODE_BRIDGE = r"""
'use strict';
const fs = require('node:fs');
const api = require(process.argv[1]);
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = cases.map(c => {
  try {
    if (typeof api[c.api] !== 'function') throw new Error('Missing public API '+c.api);
    return { id: c.id, result: api[c.api](c.params) };
  } catch (error) {
    return { id: c.id, error: String(error.name)+': '+String(error.message) };
  }
});
process.stdout.write(JSON.stringify(out));
"""


def numeric_pairs(actual, expected, path):
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            raise ValueError(f'{path}: wrong array shape')
        for i, (a, e) in enumerate(zip(actual, expected)):
            yield from numeric_pairs(a, e, f'{path}[{i}]')
    else:
        if type(actual) not in (int, float) or not isfinite(actual):
            raise ValueError(f'{path}: expected finite Number, received {actual!r}')
        if not -1e-12 <= actual <= 1+1e-12:
            raise ValueError(f'{path}: probability/mass outside [0,1]')
        yield path, abs(actual-float(expected))


def public_cases(data):
    cases = []
    for group in ('singleCases', 'farmerCases', 'opponentCases', 'sensitivityCases', 'referenceCases', 'competitionCases'):
        for index, row in enumerate(data[group]):
            if row['api'] is not None:
                cases.append({**row, 'id': row.get('id', f'{group}[{index}]')})
    for i, row in enumerate(data['verification']['smallDeckExhaustive']):
        cases.append({**row, 'id': f'smallDeckExhaustive[{i}]'})
    return cases


def independent_expected(row, tolerance):
    if row['api'] in ('successProbability', 'farmerProbability'):
        function = REFERENCE.success_probability if row['api'] == 'successProbability' else REFERENCE.farmer_probability
        value = function(**row['params'])
        rational = row.get('exact')
        if rational is None or value != Fraction(int(rational['numerator']), int(rational['denominator'])):
            raise ValueError('published exact fraction does not match independent recomputation')
        if abs(float(value)-row['probability']) > tolerance:
            raise ValueError('published Number does not match independent rational recomputation')
        return float(value)
    if row['api'] != 'multiPlayerRace':
        raise ValueError(f'unknown reference API {row["api"]}')
    computed = REFERENCE.multi_player_race(**row['params'])
    published = row['results']
    for key in PROBABILITY_KEYS:
        if any(error > tolerance for _, error in numeric_pairs(published[key], computed[key], key)):
            raise ValueError(f'published shared field {key} does not match independent recomputation')
        if computed['arithmetic'] == 'exact-rational':
            exact = published['exact'][key]
            values = computed[key] if isinstance(computed[key], list) else [computed[key]]
            fractions = exact if isinstance(exact, list) else [exact]
            if any(v != Fraction(int(f['numerator']), int(f['denominator'])) for v, f in zip(values, fractions)):
                raise ValueError(f'published shared exact fraction {key} is stale')
    return {key: computed[key] for key in PROBABILITY_KEYS}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', type=Path, default=MODULE)
    parser.add_argument('--results', type=Path, default=RESULTS)
    parser.add_argument('--tolerance', type=float, default=1e-12)
    args = parser.parse_args(argv)
    if not isfinite(args.tolerance) or args.tolerance <= 0:
        parser.error('tolerance must be finite and positive')
    if not args.module.is_file():
        print(f'WAITING: JS module is missing: {args.module}', file=sys.stderr)
        return 2
    try:
        data = json.loads(args.results.read_text(encoding='utf-8'))
        cases = public_cases(data)
        expectations = [independent_expected(c, args.tolerance) for c in cases]
        payload = [{key: row[key] for key in ('id', 'api', 'params')} for row in cases]
        run = subprocess.run(['node', '-e', NODE_BRIDGE, str(args.module.resolve())],
                             input=json.dumps(payload, ensure_ascii=False), text=True, encoding='utf-8',
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT, timeout=180, check=False)
        if run.returncode:
            print(f'FAIL: Node exited {run.returncode}: {run.stderr.strip()}', file=sys.stderr)
            return 2
        outputs = json.loads(run.stdout)
        if not isinstance(outputs, list) or len(outputs) != len(cases):
            raise ValueError('Node bridge returned wrong case count')
        errors, maximum, worst, numbers = [], 0.0, 'none (all identical)', 0
        for row, output, expected in zip(cases, outputs, expectations):
            if output.get('id') != row['id']:
                raise ValueError('Node bridge returned cases out of order')
            if 'error' in output:
                errors.append(f'{row["id"]}: {output["error"]}')
                continue
            actual = output['result']
            try:
                if row['api'] == 'multiPlayerRace':
                    if not isinstance(actual, dict):
                        raise ValueError('shared API must return an object')
                    pairs = [p for k in PROBABILITY_KEYS for p in numeric_pairs(actual[k], expected[k], f'{row["id"]}.{k}')]
                else:
                    pairs = list(numeric_pairs(actual, expected, row['id']))
                for path, error in pairs:
                    numbers += 1
                    if error > maximum:
                        maximum, worst = error, path
                    if error > args.tolerance:
                        errors.append(f'{path}: absolute error {error:.17g} > {args.tolerance:.17g}')
            except (KeyError, ValueError, TypeError) as error:
                errors.append(f'{row["id"]}: {error}')
        status = 'FAIL' if errors else 'PASS'
        print(f'{status}: {len(cases)} cases, {numbers} numeric comparisons, max error {maximum:.17g}, tolerance {args.tolerance:.17g}')
        print(f'Worst comparison: {worst}')
        for error in errors:
            print(error, file=sys.stderr)
        return 1 if errors else 0
    except FileNotFoundError as error:
        print(f'WAITING: required Node executable or result file is missing: {error}', file=sys.stderr)
        return 2
    except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
