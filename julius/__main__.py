"""IX-Julius research runtime. Run from the extracted repository root."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
from . import __version__ as VERSION
TOOLS = {'semantic': 'run_semantic', 'understand': 'run_understanding', 'assess': 'assessment/run', 'unified': 'run_unified', 'genesis': 'run_genesis', 'concepts': 'run_concepts', 'chat': 'run_chat', 'detective': 'run_detective', 'collision': 'run_collision', 'analogy': 'run_analogy', 'flex': 'run_flex', 'explore': 'run_explore', 'runtime': 'run_bundled', 'inquiry': 'run24', 'simulate': 'run25',
         'transfer': 'run26', 'fixed': 'run27', 'adaptive': 'run28',
         'route': 'run_route', 'select': 'run_select', 'plastic': 'run_plastic', 'discover': 'run_discover', 'continual': 'run_continual', 'neural': 'run_neural', 'population': 'run_population', 'verify': 'verify_bundled'}


def demo():
    from .experiment import Simulations
    from .modes import create
    from .adaptive_nos import AdaptiveMemory
    spec = json.loads((ROOT/'example25.json').read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'demo.db'
        create(path)
        q = Simulations(path)
        q.switch('exploratory', q.status()['anchor'])
        v = q.start('first', spec, q.status()['anchor'])
        trace = []
        # Recover the fixture's actual majority coordinates from its generator.
        from study24 import world
        known, targets, observe = world(251003, 'majority')
        from .core import canonical, require
        require(canonical([known, targets]) == canonical([spec['known'], spec['targets']]), 'fixture')
        def finish(db, name, v):
            while v['decision']['question'] is not None:
                x = tuple(v['decision']['question'])
                require(x not in targets, 'protected input')
                y = observe(x)
                trace.append(dict(stage=name, input=''.join(map(str,x)), observed=y))
                v = db.answer(name, v['anchor'], v['source'], y, db.status()['anchor'])
            answers = v['decision']['answers']
            require(all(a is None or a == observe(t) for a,t in zip(answers,targets,strict=True)), 'demo drift')
            return len(answers)-answers.count(None)
        first = finish(q, 'first', v)
        db = AdaptiveMemory(path)
        db.switch('consolidation', db.status()['anchor'])
        r = db.archive('history', ['first'], db.status()['anchor'])
        db.switch('exploratory', db.status()['anchor'])
        req = dict(source=spec['source'], memory='history', anchor=r['anchor'],
                   known=[], targets=spec['targets'])
        w = db.start('second', req, db.status()['anchor'])
        second = finish(db, 'second', w)
        return dict(version=VERSION, environment='synthetic majority', targets=len(targets),
                    observations=trace, first_correct=first, imported=w['imported'],
                    final_correct=second, mode=db.status()['mode'])


def main():
    parser = argparse.ArgumentParser(prog='python -m julius', description=__doc__)
    parser.add_argument('--version', action='version', version='1.1.0')
    parser.add_argument('command', choices=['demo','live','engine',*TOOLS])
    parser.add_argument('args', nargs=argparse.REMAINDER)
    ns = parser.parse_args()
    if ns.command == 'demo':
        if ns.args:
            parser.error('demo takes no arguments')
        print(json.dumps(demo(), indent=2))
    elif ns.command == 'live':
        if len(ns.args) != 1:
            parser.error('live REQUEST.json')
        from .bundled import infer
        request = json.loads(Path(ns.args[0]).read_bytes())
        print(json.dumps(infer(request), indent=2, sort_keys=True))
    elif ns.command == 'engine':
        if not ns.args or ns.args[0] not in ('zero', 'vincent'):
            parser.error('engine {zero,vincent} [engine arguments]')
        from .bundled import parents
        engine = ns.args[0]
        module = {'zero': 'ix_zero', 'vincent': 'vincent'}[engine]
        with parents() as roots:
            # Direct parent CLI access; integrated jobs still use the isolated
            # Julius worker and validation protocol.
            launch = ('import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); '
                      'runpy.run_module(sys.argv.pop(1),run_name="__main__",alter_sys=True)')
            return subprocess.call([sys.executable, '-I', '-B', '-c', launch,
                                    str(roots[engine]), module, *ns.args[1:]])
    else:
        script = ROOT/(TOOLS[ns.command]+'.py')
        return subprocess.call([sys.executable, '-B', script, *ns.args])


if __name__ == '__main__':
    sys.exit(main())
