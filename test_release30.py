from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from verify30 import ROOT, inventory
from julius.core import ContractError


class Release(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root/'sample.txt'
        self.file.write_bytes(b'abc')
        self.manifest = self.root/'SHA256SUMS'
        self.digest = sha256(b'abc').hexdigest()
        self.manifest.write_text(self.digest+'  sample.txt\n',encoding='utf8')

    def test_content(self):
        self.assertEqual(inventory(self.root),1)
        self.file.write_bytes(b'drift')
        with self.assertRaises(ContractError):
            inventory(self.root)

    def test_extra(self):
        (self.root/'private.db').touch()
        with self.assertRaises(ContractError):
            inventory(self.root)

    def test_paths(self):
        for name in ('../sample.txt','C:/a','aux.txt','a\\b','/test','name.'):
            self.manifest.write_text(self.digest+'  '+name, encoding='utf8')
            with self.assertRaises(ContractError):
                inventory(self.root)

    def test_duplicate(self):
        self.manifest.write_text(self.manifest.read_text(encoding='utf8')+self.digest+'  SAMPLE.TXT',encoding='utf8')
        with self.assertRaises(ContractError):
            inventory(self.root)

    def cli(self,*args):
        return subprocess.check_output([sys.executable,'-B','-m','julius',*args],cwd=ROOT)

    def test_runtime(self):
        path = self.root/'store with spaces.db'
        state = json.loads(self.cli('runtime',path,'init'))
        self.assertEqual(state['mode'],'resting')
        self.assertEqual(state,json.loads(self.cli('runtime',path,'status')))

    def test_routes(self):
        for cmd in ('inquiry','simulate','transfer','fixed','adaptive'):
            self.assertIn(b'usage:',self.cli(cmd,'--help'))

    def test_demo(self):
        self.assertEqual(json.loads(self.cli('demo')),json.loads((ROOT/'demo30.json').read_bytes()))
