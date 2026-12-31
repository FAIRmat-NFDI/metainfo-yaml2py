import ast
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import yaml

from metainfoyaml2py.metainfoyaml2py import parse_section, yaml2py


class TestNames(TestCase):
    def test_section_and_quantity_names(self):
        code = parse_section('Sample Data', {
            'quantities': {
                'Peak  Height': {'type': 'integer'},
                'Peak\nArea': {'type': 'integer'},
                'sampleID': {'type': 'string'},
                'phase': {'type': {'type_kind': 'Enum', 'type_data': ['Phase One']}},
                'mode': {'type': "MEnum('Mode One', 'Mode Two')"},
            }
        })
        ast.parse(code)
        self.assertIn('class sample_data(', code)
        self.assertIn('peak_height = Quantity(', code)
        self.assertIn('peak_area = Quantity(', code)
        self.assertIn('sampleID = Quantity(', code)
        self.assertIn("MEnum(['Phase One'])", code)
        self.assertIn("MEnum('Mode One', 'Mode Two')", code)

    def test_section_references(self):
        code = parse_section('MeasurementRun', {
            'base_section': '#/Sample Data',
            'quantities': {
                'reference': {'type': '#/Sample Data'},
                'other': {'type': 'Sample Data'},
            },
            'sub_sections': {'Input Sample': {'section': '#/Sample Data'}},
        })
        ast.parse(code)
        self.assertIn('class MeasurementRun(sample_data,', code)
        self.assertEqual(code.count('type=sample_data,'), 2)
        self.assertIn('input_sample = SubSection(', code)
        self.assertIn('section_def=sample_data,', code)

    def test_field_names_cannot_overwrite_each_other(self):
        with self.assertRaisesRegex(ValueError, 'peak_height'):
            parse_section('Peak', {
                'quantities': {'Peak Height': {'type': 'integer'}},
                'sub_sections': {'peak_height': {'section': 'Height'}},
            })

    def test_invalid_converted_names_are_reported(self):
        for name in ('3D Sample', 'class ', '   '):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, 'Python identifier'):
                    parse_section(name, {})

    def test_conflicting_sections_are_rejected_before_writing(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'sample.yaml'
            source.write_text(
                'definitions:\n  sections:\n    Sample Data: {}\n    sample_data: {}\n'
            )
            with self.assertRaisesRegex(ValueError, 'sample_data'):
                yaml2py(str(source), tmp)
            self.assertFalse((Path(tmp) / 'sample.py').exists())

    def test_plugin_refers_to_generated_class(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'sample.yaml'
            source.write_text('definitions:\n  sections:\n    Sample Data: {}\n')
            yaml2py(str(source), tmp, normalizers=True, plugin=True)

            plugin = Path(tmp) / 'sample_plugin'
            code = (plugin / 'src/sample/schema.py').read_text(encoding='utf8')
            ast.parse(code)
            self.assertIn('class sample_data(', code)
            archive = plugin / 'tests/data/test_sample_data.archive.yaml'
            data = yaml.safe_load(archive.read_text())
            self.assertEqual(data['data']['m_def'], 'sample.sample_data')
