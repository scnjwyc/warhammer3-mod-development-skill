"""Focused offline regressions for LOC normalization and resource closure."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


LOC = load('portable_loc', ROOT / 'skills/warhammer-mod-development/scripts/fix_loc_newlines.py')
BUNDLE = load('portable_bundle', ROOT / 'tools/validate_bundle.py')


class Helpers(unittest.TestCase):
    def test_loc_newline_normalization_is_idempotent(self):
        original = 'key\ttext\ttooltip\n#Loc;1;text/db/test\nkey_a\tA' + chr(92) + 'nB\ttrue\n'
        fixed, joins, singles = LOC.normalize(original)
        self.assertEqual((joins, singles), (0, 1))
        self.assertIn('A' + chr(92) * 2 + 'nB', fixed)
        self.assertEqual(LOC.normalize(fixed), (fixed, 0, 0))

    def test_loc_check_does_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.loc.tsv'
            path.write_text('key\ttext\ttooltip\nk\ta' + chr(92) + 'nb\ttrue\n', encoding='utf-8')
            before = path.read_bytes()
            changed, _ = LOC.process(path, write=False)
            self.assertTrue(changed)
            self.assertEqual(before, path.read_bytes())


class ResourceClosure(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'bundle'
        self.skill = self.root / 'skills/warhammer-mod-development'
        self.doc = self.skill / 'references/guide.md'
        self.doc.parent.mkdir(parents=True)
        self.doc.write_text('', encoding='utf-8')
        (self.skill / 'scripts').mkdir()
        (self.skill / 'scripts/helper.py').write_text('pass\n', encoding='utf-8')

    def check(self, text):
        return BUNDLE.check_inline_resources(self.doc, text, self.skill, self.root)

    def test_document_and_skill_relative_resources_resolve(self):
        count, errors = self.check('`scripts/helper.py` and `../scripts/helper.py`')
        self.assertEqual(count, 2)
        self.assertEqual(errors, [])

    def test_missing_code_span_dependency_is_reported(self):
        _, errors = self.check('`python scripts/absent.py --check`')
        self.assertEqual(len(errors), 1)
        self.assertIn('scripts/absent.py', errors[0])

    def test_directory_with_spaces_is_checked_as_one_path(self):
        helper = self.skill / 'scripts/support files/helper.py'
        helper.parent.mkdir()
        helper.write_text('pass\n', encoding='utf-8')
        count, errors = self.check('`scripts/support files/helper.py`')
        self.assertEqual((count, errors), (1, []))
        helper.unlink()
        self.assertEqual(len(self.check('`scripts/support files/helper.py`')[1]), 1)

    def test_existing_file_outside_bundle_is_rejected(self):
        external = self.base / 'scripts/secret.py'
        external.parent.mkdir()
        external.write_text('pass\n', encoding='utf-8')
        reference = os.path.relpath(external, self.doc.parent).replace(os.sep, '/')
        _, errors = self.check(f'`{reference}`')
        self.assertEqual(len(errors), 1)

    def test_fenced_command_and_backslash_dependency_are_checked(self):
        count, errors = self.check('```text\npython scripts\\helper.py\n```')
        self.assertEqual((count, errors), (1, []))
        self.assertEqual(len(self.check('```text\npython scripts\\absent.py\n```')[1]), 1)

    def test_parent_reference_is_rejected_even_without_resource_prefix(self):
        external = self.base / 'private.md'
        external.write_text('private', encoding='utf-8')
        reference = os.path.relpath(external, self.doc.parent).replace(os.sep, '/')
        self.assertEqual(len(self.check(f'`{reference}`')[1]), 1)

    def test_file_uri_and_reference_style_escape_are_rejected(self):
        external = self.base / 'private.md'
        external.write_text('private', encoding='utf-8')
        reference = os.path.relpath(external, self.doc.parent).replace(os.sep, '/')
        _, errors = BUNDLE.check_markdown_links(
            self.doc, f'[external]({external.as_uri()})\n[secret]: {reference}', self.root)
        self.assertEqual(len(errors), 2)

    def test_public_source_url_is_optional_and_internal_link_resolves(self):
        count, errors = BUNDLE.check_markdown_links(
            self.doc, '[code](../scripts/helper.py) [source](https://example.org/source)', self.root)
        self.assertEqual((count, errors), (1, []))

    def test_private_memory_pointer_is_rejected(self):
        text = '\u8be6\u89c1\u8bb0\u5fc6 private-workflow'
        self.assertEqual(len(BUNDLE.check_private_references(self.doc, text, self.root)), 1)

    def test_user_input_placeholder_is_not_a_bundled_dependency(self):
        count, errors = self.check('`sources/<file>`')
        self.assertEqual((count, errors), (0, []))


if __name__ == '__main__':
    unittest.main()
