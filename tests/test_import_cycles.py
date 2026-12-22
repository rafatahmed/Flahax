# SPDX-FileCopyrightText: 2026 Flaha. Created by Rafat A. Al Khashan.
# SPDX-License-Identifier: Apache-2.0
# Disclaimer: planning software provided without warranty (Apache-2.0, section 7);
# its results are calculations, not dosing instructions.
"""Guard the two internal import graphs without executing package code (#555)."""

import ast
from pathlib import Path
import unittest

PACKAGE = Path(__file__).resolve().parents[1] / 'src' / 'flahax'

# Each group may shrink, split or disappear. Narrow this list as cycles are removed.
BASELINE = (
    {
        'catalogue_chemistry',
        'engine',
        'label_reconciliation',
        'material_chemistry',
        'materials',
        'nutrient_acceptance',
        'product_conversion',
    },
    {'mix_cli', 'mix_results', 'mix_tui'},
    {'joint_polishing', 'joint_solver'},
    {'joint_workflow', 'ph_adjustment'},
    {'fertilizer_equilibrium', 'mixed_equilibrium', 'trace_equilibrium'},
    {'ph_evidence', 'stock_evidence'},
)


def imports(node, deferred=False):
    """Yield internal targets, source lines and whether an enclosing function defers them."""
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name.startswith('flahax.'):
                yield alias.name.split('.')[1], alias.lineno, deferred
    elif isinstance(node, ast.ImportFrom):
        if node.level == 1:
            module = node.module
        elif node.level == 0 and node.module == 'flahax':
            module = None
        elif node.level == 0 and node.module.startswith('flahax.'):
            module = node.module.removeprefix('flahax.')
        else:
            return
        if module:
            yield module.split('.')[0], node.lineno, deferred
        else:
            for alias in node.names:
                yield alias.name, alias.lineno, deferred
    else:
        deferred = deferred or isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        for child in ast.iter_child_nodes(node):
            yield from imports(child, deferred)


def reachable(graph, start):
    seen = set()
    pending = [start]
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph[name])
    return seen


def cyclic_groups(graph):
    """Two modules share a strongly connected component if each reaches the other."""
    paths = {name: reachable(graph, name) for name in graph}
    remaining = set(graph)
    while remaining:
        name = min(remaining)
        group = {other for other in paths[name] if name in paths[other]}
        remaining -= group
        if len(group) > 1:
            yield group


def violations(sources, baseline):
    direct, all_edges = [], []
    for name, source in sources.items():
        for target, line, deferred in imports(ast.parse(source, filename=f'{name}.py')):
            if target in sources:
                edge = (name, line, target)
                all_edges.append(edge)
                if not deferred:
                    direct.append(edge)

    failures = []
    for edges, allowed_groups, label in (
        (direct, (), 'Module-level cycle'),
        (all_edges, baseline, 'Cycle including deferred imports'),
    ):
        graph = {name: set() for name in sources}
        for name, _, target in edges:
            graph[name].add(target)
        for group in cyclic_groups(graph):
            if any(group <= allowed for allowed in allowed_groups):
                continue
            lines = [f'{label}: {", ".join(sorted(group))}']
            lines.extend(
                f'  {name}.py:{line} -> {target}'
                for name, line, target in sorted(edges)
                if name in group and target in group
            )
            failures.append('\n'.join(lines))
    return failures


class ImportCycleTests(unittest.TestCase):
    def test_application_modules_do_not_import_cli_adapters(self):
        for name in ('mix_store', 'mix_session', 'lab_workbook', 'planning_request'):
            path = PACKAGE / f'{name}.py'
            for target, line, _ in imports(ast.parse(path.read_bytes())):
                self.assertFalse(target.endswith('_cli'), f'{path.name}:{line} -> {target}')

    def test_package_imports(self):
        sources = {path.stem: path.read_bytes() for path in PACKAGE.glob('*.py')}
        self.assertIn('__init__', sources)
        failures = violations(sources, BASELINE)
        if failures:
            self.fail('\n\n'.join(failures))

    def test_module_scope_cycle_fails_even_inside_an_allowed_group(self):
        sources = {
            'a': 'from .b import helper',
            'b': 'class Example:\n    import flahax.a as peer',
        }
        self.assertEqual(
            violations(sources, [{'a', 'b'}]),
            ['Module-level cycle: a, b\n  a.py:1 -> b\n  b.py:2 -> a'],
        )

    def test_deferred_relative_alias_and_async_function(self):
        sources = {
            'a': 'def choose():\n    from . import version, b as peer',
            'b': 'async def run():\n    from flahax import a as other',
        }
        self.assertEqual(
            violations(sources, []),
            ['Cycle including deferred imports: a, b\n  a.py:2 -> b\n  b.py:2 -> a'],
        )
        self.assertEqual(violations(sources, [{'a', 'b'}]), [])

    def test_split_reduction_and_removal_are_allowed(self):
        sources = {
            'a': 'from flahax.b import helper',
            'b': 'def back():\n    from . import a',
            'c': 'from . import d',
            'd': 'def back():\n    from . import c',
        }
        self.assertEqual(violations(sources, [{'a', 'b', 'c', 'd', 'e'}]), [])
        self.assertEqual(violations({'a': 'from . import b', 'b': ''}, [{'a', 'b'}]), [])

    def test_growth_and_member_replacement_fail_even_when_group_count_falls(self):
        sources = {
            'a': 'from . import b',
            'b': 'def back():\n    from . import a, c',
            'c': 'from . import b',
            'outside': 'from . import a',
        }
        self.assertEqual(
            violations(sources, [{'a', 'b'}, {'c', 'd'}]),
            [
                'Cycle including deferred imports: a, b, c\n'
                '  a.py:1 -> b\n  b.py:2 -> a\n  b.py:2 -> c\n  c.py:1 -> b'
            ],
        )
        self.assertEqual(len(violations(sources, [{'a', 'b', 'd'}])), 1)

    def test_external_imports_and_singletons_do_not_create_groups(self):
        sources = {
            'a': 'import b, other.b\nfrom other import b\nfrom . import a\nfrom .. import b',
            'b': 'from . import a',
        }
        self.assertEqual(violations(sources, []), [])
