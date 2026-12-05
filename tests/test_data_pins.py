# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""The packaged data files change only together with this file, and the
stored total nitrogen agrees with the stored nitrogen forms (#502).
"""

import hashlib
import json
import math
from pathlib import Path
import unittest

from flahax.nitrogen import NITROGEN_FORMS, TOTAL_NITROGEN_TOLERANCE

DATA = Path(__file__).resolve().parents[1] / 'src' / 'flahax' / 'data'

# SHA-256 of the file bytes (LF line endings). A pin shows that a value changed,
# not that it is right: when a change is intended, check it against its source
# and update the digest in the same commit.
PINS = {
    'chemistry_25c.json': 'd8496bdc0b23a762d4edb4543b8ea09b2699207ae30f72af7ebeebf0449e174f',
    'conductivity_mccleskey2012.json': (
        '7f5e88deb3d23798588113988611e7d729318f570651655051a1e3d08024a3ca'
    ),
    'library.json': '01498915ca7056a0381b12658904ba5ea2ea59a1ee96c1ba86fe4ea3e6c8c0cc',
    'material_identities.json': '8d547b14cbf677dac30297b98394db555dca9245b04401e00bffa0724526dd74',
    'solubility.json': '857c6f7b4aa7c73209b25b8848b5da4f66436c8b22814d650fd64a52cb0bf001',
    'steiner_1961_evidence.json': (
        'a0c6c1e572593fb3ffdf4012af51d9cb710e3b9caedd34c51d0202c521bde38a'
    ),
}


class DataPinTests(unittest.TestCase):
    def test_every_packaged_json_file_is_pinned(self):
        self.assertEqual(sorted(p.name for p in DATA.glob('*.json')), sorted(PINS))

    def test_every_packaged_json_file_matches_its_pin(self):
        for name, digest in PINS.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((DATA / name).read_bytes()).hexdigest(), digest)


class StoredTotalNitrogenTests(unittest.TestCase):
    def test_total_nitrogen_is_the_sum_of_the_forms(self):
        library = json.loads((DATA / 'library.json').read_text(encoding='utf-8'))
        sections = (
            ('formulas', 'targets'),
            ('salts', 'elements'),
            ('retiredProductReferences', 'elements'),
        )
        for section, field in sections:
            stored = [row for row in library[section] if 'totalN' in row]
            self.assertTrue(stored, section)
            for row in stored:
                with self.subTest(section=section, name=row['name']):
                    forms = math.fsum(row[field].get(form, 0) for form in NITROGEN_FORMS)
                    self.assertTrue(
                        math.isclose(row['totalN'], forms, rel_tol=TOTAL_NITROGEN_TOLERANCE),
                        (row['totalN'], forms),
                    )


if __name__ == '__main__':
    unittest.main()
