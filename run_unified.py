"""Foreground cooperative cognition with explicit authorized local source fixtures."""
import argparse
import json
from pathlib import Path

from julius.core import require
from julius.unified import Hosts,summary,POLICIES
from julius.unified_store import UnifiedStore,read_state
from julius.knowledge_sources import Corpus
from run_asc import load_world
from run_expansion import load as load_curriculum

ROOT=Path(__file__).resolve().parent


def sources(p):
    p.add_argument('--knowledge-manifest',type=Path,default=ROOT/'knowledge_demo/manifest.json')
    p.add_argument('--curriculum',type=Path,default=ROOT/'example-expansion.json')
    p.add_argument('--world',type=Path,default=ROOT/'example-asc.json')


def host(a):
    paths={a.knowledge_manifest.resolve(),a.curriculum.resolve(),a.world.resolve()}
    require(a.checkpoint.resolve() not in paths,'checkpoint overlaps host input')
    corpus=Corpus(a.knowledge_manifest)
    require(a.checkpoint.resolve() not in corpus.paths,'checkpoint overlaps source text')
    return Hosts(corpus,load_curriculum(a.curriculum),load_world(a.world))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='op',required=True)
    q=sub.add_parser('init');q.add_argument('checkpoint',type=Path);sources(q)
    q.add_argument('--policy',choices=POLICIES,default='adaptive')
    q.add_argument('--research-limit',type=int,default=64)
    q.add_argument('--per-source',type=int,default=10)
    q.add_argument('--internal-limit',type=int,default=8)
    q.add_argument('--search-budget',type=int,default=14000)
    q.add_argument('--import-knowledge',type=Path,help='read-only existing matching knowledge checkpoint')
    q.add_argument('--import-expansion',type=Path,help='read-only existing matching expansion checkpoint')
    q.add_argument('--import-research',type=Path,help='read-only compatible ASC checkpoint with pinned completed library')
    q=sub.add_parser('run');q.add_argument('checkpoint',type=Path);sources(q)
    q.add_argument('--steps',type=int,default=32);q.add_argument('--seconds',type=int,default=120)
    q.add_argument('--no-cache',action='store_true');q.add_argument('--until-missions',action='store_true')
    q=sub.add_parser('submit');q.add_argument('checkpoint',type=Path);q.add_argument('missions',type=Path)
    for op in ('status','trace','results','evaluate'):
        q=sub.add_parser(op);q.add_argument('checkpoint',type=Path)
        if op=='evaluate':sources(q)
    a=p.parse_args(argv)
    if a.op=='init':
        h=host(a)
        paths=[p.resolve() for p in (a.import_knowledge,a.import_expansion,a.import_research) if p is not None]
        require(len(paths)==len(set(paths)) and a.checkpoint.resolve() not in paths,'import/checkpoint paths must differ')
        from julius.knowledge_store import read_state as read_knowledge
        from julius.expansion_store import read_state as read_expansion
        from julius.unified_store import read_research_seed
        k=read_knowledge(a.import_knowledge) if a.import_knowledge else None
        e=read_expansion(a.import_expansion) if a.import_expansion else None
        r=read_research_seed(a.import_research) if a.import_research else None
        with UnifiedStore(a.checkpoint) as db:
            out=db.initialize(h,policy=a.policy,research_limit=a.research_limit,
                              per_source=a.per_source,internal_limit=a.internal_limit,budget=a.search_budget,
                              knowledge_seed=k,expansion_seed=e,research_seed=r)
    elif a.op=='run':
        h=host(a);require(a.checkpoint.is_file(),'initialize unified checkpoint first')
        with UnifiedStore(a.checkpoint,cache=not a.no_cache) as db:
            out=db.run(h,steps=a.steps,seconds=a.seconds,stop_on_missions=a.until_missions)
    elif a.op=='submit':
        require(a.checkpoint.is_file() and a.missions.is_file() and a.missions.stat().st_size<=1_000_000 and
                a.checkpoint.resolve()!=a.missions.resolve(),'mission file/checkpoint identity or size')
        requests=json.loads(a.missions.read_bytes())
        with UnifiedStore(a.checkpoint) as db:out=db.submit(requests)
    else:
        s=read_state(a.checkpoint)
        if a.op=='status':out=summary(s)
        elif a.op=='trace':out=s['trace']
        elif a.op=='results':out=s['missions']
        else:
            h=host(a);require(s['identity']==h.identity(),'host identity mismatch')
            from julius.expansion import summarize
            out=dict(expansion={k:dict(summary=summarize(v),tasks=v) for k,v in h.curriculum.evaluate(
                s['expansion']['library'],s['expansion']['budget']).items()},
                research=h.world.score(s['research']) if s['research'] else None)
    print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))


if __name__=='__main__':main()
