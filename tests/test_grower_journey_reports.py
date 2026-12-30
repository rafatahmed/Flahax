# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The grower journey: review reasons, remedies, acceptance replays and console output."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flahax.batch_cli import main
from flahax.batch_request import BatchOptions, run_batch
from flahax.engine import load_library
from tests.grower_journey_support import NITRIC_65, check_grower_outputs, tomato


class ReportReviewTests(unittest.TestCase):
    def test_signed_difference_handles_a_tiny_shortfall_and_a_zero_target(self):
        from flahax.result_wording import miss_difference

        self.assertEqual(miss_difference(3, 2.99996445), '-0.00003555 mg/L (-0.001185%)')
        self.assertEqual(
            miss_difference(0, 0.000002),
            '+0.000002 mg/L; relative difference undefined (zero target)',
        )

    def test_saved_summary_respects_declared_limits_and_ammonium_allowance(self):
        from flahax.result_wording import review_reason

        summary = dict(
            formulation=dict(
                rows=[
                    dict(symbol='K', target=100, final=100),
                    dict(symbol='Cl', target=None, final=1),
                    dict(symbol='Na', target=None, final=1),
                    dict(symbol='N_NH4', target=None, final=1),
                ],
                ammonium_allowance={'mgPerL': 8},
            ),
            limits=[dict(symbol='Cl', balancingChangesDecision=False)],
            ph={'unadjusted_ph': 5.8},
            stages={},
            solubility=[],
            tanks={'mixture_approved': False},
        )
        self.assertEqual(
            review_reason(summary),
            'All nutrient targets met. Sodium has no declared maximum. '
            'Mixed-stock solubility is unverified.',
        )

    def test_old_report_with_a_changed_water_limit_names_the_qualification(self):
        from flahax.result_wording import review_reason
        from flahax.report_format import number

        summary = dict(
            formulation=dict(rows=[dict(symbol='N_NH4', target=None, final=1)]),
            limits=[
                dict(symbol='Cl', balancingChangesDecision=True, note='Check the water analysis.')
            ],
            ph=None,
            stages={
                'chemistry': {'status': 'requires_review', 'message': 'Water basis needs review.'}
            },
            solubility=[],
            tanks={'mixture_approved': True},
        )
        reason = review_reason(summary)
        self.assertIn('Ammonium nitrogen has no declared maximum.', reason)
        self.assertIn('Water basis needs review.', reason)
        self.assertIn('Check the water analysis.', reason)
        self.assertNotIn('Mixed-stock', reason)
        self.assertEqual(number('unavailable'), 'unavailable')

    def test_on_target_cli_and_mix_sheet_do_not_prepare_a_reagent(self):
        from flahax.grower_sheet import render_mix_sheet

        with (
            tempfile.TemporaryDirectory() as temp,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            folder = Path(temp) / 'report'
            code = main(
                [
                    '--water',
                    'ro',
                    '--formula',
                    'Tomato (Howard Resh)',
                    '--ph',
                    '4.8927367',
                    '--acid',
                    NITRIC_65,
                    '--output',
                    str(folder),
                ]
            )
            summary = json.loads((folder / 'summary.json').read_text())
        self.assertEqual(code, 0)
        self.assertIn('no reagent needed', out.getvalue())
        html = render_mix_sheet(summary, 2)
        self.assertNotIn('after acid', html)
        self.assertIn('No pH reagent is needed.', html)
        self.assertNotIn('Acid container: add', html)

    def test_status_reasons_and_tiny_signed_miss(self):
        from flahax.report_html import render_batch_sheet, render_report
        from flahax.grower_sheet import render_mix_sheet

        cases = [
            (
                'Lettuce 2 (Howard Resh)',
                'Nitrate nitrogen is 4.681',
                'below target',
                '+0.00002781 mg/L',
                dict(range_percent=0),  # with no range every miss counts, however small
            ),
            (
                'Melons (Douglas Peckenpaugh)',
                'All nutrient targets met.',
                'Sodium has no declared maximum',
                None,
                {},
            ),
            (
                'Pepper (Howard Resh)',
                'All nutrient targets met.',
                'Sodium has no declared maximum',
                None,
                {},
            ),
        ]
        for name, lead, detail, delta, changes in cases:
            with self.subTest(name=name):
                summary = tomato(formula=name, **changes)
                for render in (
                    render_report,
                    render_batch_sheet,
                    lambda s: render_mix_sheet(s, 2),
                ):
                    html = render(summary)
                    status = (
                        html.split('requires review</strong>', 1)[-1]
                        if render == render_report
                        else html.split('Review required.</b>', 1)[-1]
                    )
                    near = status[:650]
                    self.assertIn(lead, near)
                    self.assertIn(detail, near)
                    # The mixed-stock caveat is a standing qualification, no longer a reason.
                    self.assertNotIn('Mixed-stock solubility is unverified', near)
                    if name.startswith('Lettuce 2'):
                        # The unchecked stock solubility is now the preparation verdict.
                        shown = html.split('Full calculation evidence')[0]
                        self.assertIn('Preparation: not verified', shown)
                        self.assertIn('Iron EDDHA', shown)
                    if delta:
                        self.assertIn(delta, html.split('Full calculation evidence')[0])
        # Inside the default range the same tiny deviation is not a miss: no mg/L figure for it.
        inside = tomato(formula='Lettuce 2 (Howard Resh)')
        for render in (render_report, render_batch_sheet, lambda s: render_mix_sheet(s, 2)):
            self.assertNotIn(
                '+0.00002781 mg/L', render(inside).split('Full calculation evidence')[0]
            )


class RemedyTests(unittest.TestCase):
    def test_volumetric_batch_requires_a_selected_ph_recipe(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp)
            (root / 'reagents.json').write_text('[]', encoding='utf-8')
            (root / 'volumetric.json').write_text('{}', encoding='utf-8')
            out = root / 'batch'
            main(
                [
                    '--water',
                    'ro',
                    '--formula',
                    'Tomato (Howard Resh)',
                    '--reagents',
                    str(root / 'reagents.json'),
                    '--volumetric-stocks',
                    str(root / 'volumetric.json'),
                    '--output',
                    str(out),
                ]
            )
            summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
            sheet = (out / 'batch-sheet.html').read_text(encoding='utf-8')
        # No pH recipe can be selected, so rounded stock verification cannot run: a model-basis
        # review (the recipe stands), and the status says what the matrix says.
        self.assertEqual(summary['status'], 'requires_review')
        self.assertEqual(summary['status'], summary['matrix']['recipe'])
        stage = summary['stages']['volumetric_stocks']
        self.assertEqual(stage['status'], 'blocked')
        self.assertEqual(stage['error_code'], 'ph_recipe_required')
        self.assertIsNone(summary['volumetric_stocks'])
        self.assertNotIn('Weigh and dissolve', sheet)

    def test_batch_can_try_a_broader_available_inventory(self):
        salts = load_library()['salts']
        kept = next(p for p in salts if p['name'] == 'Potassium Nitrate')
        extra = next(p for p in salts if p['name'] == 'Potassium Sulfate')
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp)
            for filename, data in (
                ('products.json', [kept]),
                ('alternatives.json', [extra]),
                ('targets.json', {'K': 100, 'S': 30}),
                ('reagents.json', []),
            ):
                (root / filename).write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'search budget must be positive'):
                run_batch(
                    BatchOptions(
                        water='ro',
                        products=str(root / 'products.json'),
                        targets=str(root / 'targets.json'),
                        alternative_products=str(root / 'alternatives.json'),
                        alternative_search_budget=0,
                    )
                )
            out = root / 'batch'
            main(
                [
                    '--water',
                    'ro',
                    '--products',
                    str(root / 'products.json'),
                    '--alternative-search-budget',
                    '2',
                    '--alternative-search-preference',
                    'product_count',
                    '--alternative-products',
                    str(root / 'alternatives.json'),
                    '--targets',
                    str(root / 'targets.json'),
                    '--reagents',
                    str(root / 'reagents.json'),
                    '--output',
                    str(out),
                ]
            )
            result = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
        trial = result['remedies']['options'][0]
        self.assertEqual(trial['id'], 'catalogue:available-product-search')
        self.assertEqual(result['remedies']['ranking_preferences'], ['product_count'])
        self.assertEqual(trial['status'], 'evaluated_candidate')
        candidate = json.loads(trial['snapshot'])
        self.assertTrue(candidate['workflow']['recommendation']['feasible'])
        self.assertIn(extra['id'], candidate['workflow']['recommendation']['saltIds'])

    def test_report_identifies_bounded_search_result(self):
        from flahax.report_html import remedy_section

        section = remedy_section(
            {
                'remedies': {
                    'best_candidate_id': '<test source>',
                    'options': [
                        {
                            'id': '<test source>',
                            'status': 'evaluated_candidate',
                            'next_action': 'Review the proposed doses',
                        }
                    ],
                }
            }
        )
        self.assertIn('Best candidate found in this bounded search: &lt;test source&gt;.', section)

    def test_available_products_remain_searchable_when_blend_chemistry_is_unavailable(self):
        from flahax.delivery_contracts import DeliveryError

        salts = {product['name']: product for product in load_library()['salts']}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, data in (
                ('water', {'mg_per_litre': {}, 'measured_ph': 7}),
                ('products', [salts['Potassium Nitrate']]),
                ('alternatives', [salts['Potassium Sulfate']]),
                ('targets', {'K': 100, 'S': 30}),
                ('reagents', []),
            ):
                (root / f'{name}.json').write_text(json.dumps(data), encoding='utf-8')
            with patch(
                'flahax.water_input.balance_water_analysis',
                side_effect=DeliveryError('invalid_value', 'Blend chemistry unavailable'),
            ):
                result = run_batch(
                    BatchOptions(
                        water=str(root / 'water.json'),
                        water_share=50,
                        products=str(root / 'products.json'),
                        alternative_products=str(root / 'alternatives.json'),
                        targets=str(root / 'targets.json'),
                        reagents=str(root / 'reagents.json'),
                    )
                )
        recipe = json.loads(result['remedies']['options'][0]['snapshot'])
        self.assertTrue(recipe['workflow']['recommendation']['feasible'])
        self.assertIsNone(recipe['inputs']['equilibrium'])
        self.assertNotIn('joint', recipe['inputs']['ph_adjustment'])

    def test_confirmed_product_id_reruns_only_that_alternative(self):
        salts = load_library()['salts']
        kept = next(p for p in salts if p['name'] == 'Potassium Nitrate')
        extra = next(p for p in salts if p['name'] == 'Potassium Sulfate')
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp)
            products = root / 'products.json'
            targets = root / 'targets.json'
            products.write_text(json.dumps([kept]), encoding='utf-8')
            targets.write_text(json.dumps({'K': 100, 'S': 30}), encoding='utf-8')
            out = root / 'batch'
            main(
                [
                    '--water',
                    'ro',
                    '--products',
                    str(products),
                    '--targets',
                    str(targets),
                    '--output',
                    str(out),
                    '--confirmed-product',
                    extra['id'],
                    '--acid',
                    'HNO3:0.60:1.37:aqueous:0.40',
                ]
            )
            result = json.loads((out / 'summary.json').read_text())
        self.assertNotIn(extra['id'], [s['id'] for s in result['formulation']['salts']])
        remedies = result['remedies']
        self.assertEqual(remedies['evaluations'], 1)
        evaluated = [o for o in remedies['options'] if o['status'] != 'potential_remedy']
        self.assertEqual(len(evaluated), 1)
        option = evaluated[0]
        self.assertEqual(option['id'], 'catalogue:Potassium Sulfate')
        self.assertIn(option['status'], ('evaluated_candidate', 'evaluated_no_resolution'))
        self.assertTrue(option['calculation_id'])
        snapshot = json.loads(option['snapshot'])
        self.assertIn(extra['id'], [salt['id'] for salt in snapshot['inputs']['salts']])
        ph = snapshot['workflow']['stages']['ph_adjustment']['value']
        chosen = next(c for c in ph['candidates'] if c['product_id'] == ph['selected_product_id'])
        self.assertEqual(chosen['joint_result']['status'], 'numerical_candidate')

    def test_saved_session_preserves_confirmations_and_rejects_malformed_options(self):
        from flahax.mix_store import Store, bind_session
        from flahax.mix_cli import options_for
        from flahax.delivery_contracts import DeliveryError
        from tests.mix_cli_support import GOOD_SESSION

        salt = next(s for s in load_library()['salts'] if s['name'] == 'Potassium Sulfate')
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            session = GOOD_SESSION | {
                'confirmed_products': [salt['id']],
                'max_solid_reagent_grams': 30,
            }
            replay = options_for(store, bind_session(store, session))
            self.assertEqual(replay.confirmed_products, [salt['id']])
            self.assertEqual(replay.max_solid_reagent_grams, 30)
            for change in ({'confirmed_products': 'bad'}, {'max_solid_reagent_grams': -1}):
                with self.assertRaises(DeliveryError):
                    options_for(store, GOOD_SESSION | change)
        for ids in ('not a list', ['missing'], [salt['id'], salt['id']]):
            from flahax.batch_request import left_out_products

            with self.assertRaises(DeliveryError):
                left_out_products(load_library(), [], ids)

    def test_a_restricted_product_list_lists_the_catalogue_products_left_out(self):
        library = load_library()
        kept = [s for s in library['salts'] if s['name'] != 'Potassium Sulfate']
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'products.json'
            path.write_text(json.dumps(kept), encoding='utf-8')
            summary = tomato(products=str(path))
        options = {o['id']: o for o in summary['remedies']['options']}
        self.assertIn('catalogue:Potassium Sulfate', options)
        self.assertEqual(options['catalogue:Potassium Sulfate']['status'], 'potential_remedy')
        self.assertIn('availability', options['catalogue:Potassium Sulfate']['next_action'])

    def test_the_whole_catalogue_leaves_nothing_to_offer(self):
        self.assertEqual(tomato()['remedies']['options'], [])


class CurrentEdtaAcceptanceTests(unittest.TestCase):
    def test_packaged_lettuce_edta_batch_reports_phase_and_stock_qualifications(self):
        edta = {'Iron EDTA', 'Mn EDTA', 'Zn EDTA', 'Copper EDTA'}
        products = [
            product
            for product in load_library()['salts']
            if product.get('role') != 'ph_reagent'
            and (
                not {'Fe', 'Mn', 'Zn', 'Cu'} & set(product['elements']) or product['name'] in edta
            )
        ]
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp)
            available = root / 'products.json'
            available.write_text(json.dumps(products), encoding='utf-8')
            out = root / 'batch'
            code = main(
                [
                    '--formula',
                    'Lettuce 2 (Howard Resh)',
                    '--water',
                    'ro',
                    '--volume',
                    '10000',
                    '--ratio',
                    '100',
                    '--ph',
                    '5.8',
                    '--products',
                    str(available),
                    '--ammonium-allowance',
                    '0',
                    '--trace-sodium',
                    '0',
                    '--output',
                    str(out),
                ]
            )
            self.assertEqual(code, 0)
            summary = json.loads((out / 'summary.json').read_text())
            check_grower_outputs(
                self,
                summary,
                (out / 'report.html').read_text(encoding='utf-8'),
                (out / 'batch-sheet.html').read_text(encoding='utf-8'),
            )
        self.assertIn('MnHPO4', [r['phase'] for r in summary['chemistry']['information']])
        self.assertNotIn('MnHPO4', [r['phase'] for r in summary['chemistry']['risk']])
        manganese = [r for r in summary['solubility'] if r['product'] == 'Mn EDTA']
        self.assertTrue(manganese)
        for row in manganese:
            self.assertEqual(row['status'], 'not_comparable')
            self.assertEqual(row['limit_g_per_l'], 400)
            self.assertIsNone(row['qualification']['solution_limit_g_per_l'])
            self.assertIn('concentration basis', row['qualification']['unverified'])
        self.assertFalse(summary['tanks']['mixture_approved'])
        self.assertEqual(summary['status'], 'requires_review')


class SavedCucumberAcceptanceTests(unittest.TestCase):
    def test_original_saved_inputs_replay_through_mix(self):
        from flahax.mix_cli import main as mix
        from flahax.mix_store import Store, migrate_session

        fixtures = Path(__file__).parent / 'fixtures' / 'grower'
        original = json.loads((fixtures / 'cucumber-session.json').read_text())
        certificate = json.loads((fixtures / 'hno3-65.json').read_text())
        frozen = json.dumps(original, sort_keys=True)
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / 'home')
            store.save('acids', 'hno3-65', certificate)
            # Replay the saved grower view, then request full output for
            # the same inputs.
            for depth in (original['depth'], 3):
                with self.subTest(depth=depth):
                    migrated = migrate_session(
                        store, original | {'depth': depth, 'reagent_store': 'catalogue'}
                    )
                    store.save('sessions', 'cucumber', migrated)
                    out = Path(temp) / f'output-{depth}'
                    code = mix(
                        ['sessions/cucumber', '--plain', '--output', str(out)],
                        store=store,
                        ask=lambda prompt: self.fail('Saved-session replay asked: ' + prompt),
                        say=lambda *args: None,
                    )
                    self.assertEqual(code, 0)
                    summary = json.loads((out / 'summary.json').read_text())
                    sheet = (out / 'batch-sheet.html').read_text(encoding='utf-8')
                    self.assertIn('Cucumber (Howard Resh)', sheet)
                    self.assertIn('Calculation complete, not physically validated', sheet)
                    self.assertIn(summary['ph']['selected']['product'], sheet)
                    self.assertEqual(summary['title'], 'Cucumber (Howard Resh)')
                    # The 1000 L nutrient tanks supply the run; refill
                    # the 100 L reagent tank.
                    self.assertEqual(summary['batch_litres'], 100000)
                    self.assertEqual(
                        summary['volumes']['prepared_litres'], {'A': 1000, 'B': 1000, 'acid': 100}
                    )
                    self.assertEqual(summary['reagent_preparation']['fills'], 10)
                    self.assertEqual(summary['reagent_preparation']['refills'], 9)
                    self.assertEqual(summary['ph']['target_ph'], 5.9)
                    self.assertAlmostEqual(summary['chemistry']['final_ph'], 5.9, delta=1e-4)
                    joint = summary['ph']['selected']['joint']
                    self.assertIn(
                        joint['reason'], ('residual_criteria_met', 'first_order_stationarity')
                    )
                    self.assertLessEqual(abs(joint['chargeResidual']), joint['chargeTolerance'])
                    self.assertEqual(migrated['spec'], original['spec'])
                    self.assertEqual(migrated['acids'], ['hno3-65'])
                    if depth == 3:
                        report = (out / 'report.html').read_text(encoding='utf-8')
                        check_grower_outputs(self, summary, report, sheet)
        self.assertEqual(json.dumps(original, sort_keys=True), frozen)


class ConsoleTests(unittest.TestCase):
    def test_a_solid_reagent_prints_its_mass_not_a_missing_volume(self):
        out = io.StringIO()
        # Exercise the console with a selected solid independently of
        # catalogue ranking.
        summary = dict(
            title='solid test',
            status='requires_review',
            tanks={'tanks': []},
            batch_litres=1000,
            ph={
                'direction': 'base',
                'selected': {
                    'product': 'Potassium Bicarbonate',
                    'volume_ml_per_batch': None,
                    'mass_g_per_batch': 12.5,
                },
            },
        )
        with (
            tempfile.TemporaryDirectory() as folder,
            contextlib.redirect_stdout(out),
            patch('flahax.batch_cli.build', return_value=({}, summary)),
        ):
            code = main(
                [
                    '--water',
                    'ro',
                    '--formula',
                    'Tomato (Howard Resh)',
                    '--acid',
                    NITRIC_65,
                    '--output',
                    str(Path(folder) / 'sheet'),
                ]
            )
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertNotIn('Not available', text)
        self.assertRegex(text, r'pH: [\d.,]+ ?g Potassium Bicarbonate per 1000 L')


if __name__ == '__main__':
    unittest.main()
