"""Full public release verification with the locally included native engines."""
import argparse
from pathlib import Path
import json
import subprocess
import sys
import shutil
import tempfile
import os
from julius.bundled import parents
from julius.core import canonical, require
from study_bundled import study, sparse
from verify30 import verify as historical, inventory

ROOT = Path(__file__).resolve().parent


def native():
    subprocess.run([sys.executable,"-B","-m","unittest","understanding_tests","semantic_tests","universal_tests","composition_tests","-v"],cwd=ROOT,check=True)
    subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","assessment","-p","test_assessment.py","-v"],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-B','-m','unittest','-v','bundled_tests','neural_tests','stream_tests','discovery_tests','plastic_tests','selection_tests','routing_tests','exploration_tests','flexibility_tests','analogy_tests','collision_tests','detective_tests','chat_tests','language_tests','concept_tests','english_tests','genesis_tests','asc_tests','knowledge_tests','expansion_tests','dialogue_tests','unified_tests','cognitive_workspace_tests','association_tests','scenario_tests','regulation_tests','executive_tests','metacognition_tests','targeted_inquiry_tests','hypothesis_tests','evidence_challenge_tests','adaptive_inquiry_tests','population_tests','lifelong_tests'],
                   cwd=ROOT,check=True)
    with parents() as roots:
        main = study(roots)
        require(canonical(main) == canonical(json.loads((ROOT/'summary29.json').read_bytes())),
                'native integration drift')
        print('LIVE 72 integrated cases match:', json.dumps(main['counts'],sort_keys=True), flush=True)
        coverage = dict(sparse(roots))
        require(canonical(coverage) == canonical(json.loads((ROOT/'coverage29.json').read_bytes())),
                'native sparse coverage drift')
        print('LIVE 12 sparse inquiry cases match:', json.dumps(coverage,sort_keys=True), flush=True)


def source_tests():
    with parents() as roots:
        for engine, root in roots.items():
            print('Running included', engine, 'unit suite', flush=True)
            # Upstream tests may create state or child-process bytecode.
            # Run them on a disposable exact copy, never inside the inventory.
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp)/root.name
                shutil.copytree(root, copy)
                subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests'],
                               cwd=copy,check=True,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--offline', action='store_true', help='historical replay only')
    mode.add_argument('--native-only', action='store_true', help='live engine integration only')
    mode.add_argument('--source-tests', action='store_true', help='both included engine unit suites')
    args = parser.parse_args()
    if args.offline:
        historical([])
    elif args.native_only:
        print('Manifest entries verified', inventory(ROOT), flush=True)
        native()
    elif args.source_tests:
        source_tests()
    else:
        historical([])
        native()
        source_tests()
        inventory(ROOT)
        print('STANDALONE RELEASE VERIFIED', sys.version.split()[0], flush=True)


if __name__ == '__main__':
    main()
