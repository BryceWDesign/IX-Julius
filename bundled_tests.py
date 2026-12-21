"""Test the actual public command paths, not prerecorded engine replies."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from julius.bundled import verify_tree, verified_roots
from julius.core import ContractError
from study23 import examples, outputs, read, ROOT


class Bundled(unittest.TestCase):
    def test_tree_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root/'engine.py'
            p.write_bytes(b'original')
            expected = {p.name:hashlib.sha256(b'original').hexdigest()}
            verify_tree(root, expected)
            p.write_bytes(b'changed')
            with self.assertRaises(ContractError):
                verify_tree(root, expected)
            p.write_bytes(b'original')
            (root/'untracked.py').touch()
            with self.assertRaises(ContractError):
                verify_tree(root, expected)

    def test_pinned_source(self):
        roots = verified_roots()
        self.assertTrue((roots['zero']/'ix_zero'/'cumulative_v10.py').is_file())
        self.assertTrue((roots['vincent']/'vincent'/'factorization.py').is_file())

    def cli(self,*args):
        return json.loads(subprocess.check_output([sys.executable,'-B','-m','julius',*args],cwd=ROOT))

    def test_live_three_domains_no_archives(self):
        records = read(ROOT/'fresh20.gz')
        for (key, request) in examples():
            filename = ROOT/('example-'+request['domain']+'.json')
            self.assertEqual(self.cli('live',filename),records[key])

    def test_persistent_submit_no_archives(self):
        key, request = next(examples())
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/'julius.db'
            self.cli('runtime',db,'init')
            self.cli('runtime',db,'mode','interactive')
            result = self.cli('runtime',db,'submit','job',ROOT/'example-bits.json',
                              '--scope','demo','--revision','v1','--origin','host',
                              '--in-mode','interactive')
            got = self.cli('runtime',db,'show','job')
            self.assertEqual(result['job'],got)
            self.assertEqual(got['outputs'],outputs(read(ROOT/'fresh20.gz')[key]))
