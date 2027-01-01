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
    modes=q.add_mutually_exclusive_group()
    modes.add_argument('--regulated',action='store_true',help='budget-aware mission-only dispatch; pause if no feasible route')
    modes.add_argument('--planned',action='store_true',help='optimize shared mission prerequisites and explicitly ordered IDs')
    q.add_argument('--priority',action='append',default=[],metavar='ID',help='repeat in descending priority order; requires --planned')
    q=sub.add_parser('inquire');q.add_argument('checkpoint',type=Path);sources(q)
    q.add_argument('--steps',type=int,default=16);q.add_argument('--seconds',type=int,default=120)
    q=sub.add_parser('challenge');q.add_argument('checkpoint',type=Path);q.add_argument('hypothesis');sources(q)
    q.add_argument('--steps',type=int,default=4);q.add_argument('--seconds',type=int,default=120)
    q=sub.add_parser('challenge-plan');q.add_argument('checkpoint',type=Path);q.add_argument('hypothesis');sources(q)
    q=sub.add_parser('investigate');q.add_argument('checkpoint',type=Path);q.add_argument('hypothesis');sources(q)
    q.add_argument('--steps',type=int,default=4);q.add_argument('--seconds',type=int,default=120)
    q=sub.add_parser('investigation-plan');q.add_argument('checkpoint',type=Path);q.add_argument('hypothesis');sources(q)
    q=sub.add_parser('submit');q.add_argument('checkpoint',type=Path);q.add_argument('missions',type=Path)
    q=sub.add_parser('population-audit');q.add_argument('checkpoint',type=Path);q.add_argument('mission')
    q=sub.add_parser('lifelong-recall');q.add_argument('checkpoint',type=Path);q.add_argument('skill');q.add_argument('inputs',type=Path)
    q=sub.add_parser('lifelong-history');q.add_argument('checkpoint',type=Path)
    q=sub.add_parser('lifelong-audit');q.add_argument('checkpoint',type=Path)
    q=sub.add_parser('population-history');q.add_argument('checkpoint',type=Path)
    q=sub.add_parser('hypothesis-plan');q.add_argument('checkpoint',type=Path);q.add_argument('--limit',type=int,default=2)
    q=sub.add_parser('queue-hypotheses');q.add_argument('checkpoint',type=Path);q.add_argument('--limit',type=int,default=2)
    q=sub.add_parser('queue-reviews');q.add_argument('checkpoint',type=Path)
    q.add_argument('--limit',type=int,default=4)
    q=sub.add_parser('associate');q.add_argument('checkpoint',type=Path)
    q.add_argument('cue');q.add_argument('target');q.add_argument('--scope',default='general')
    q.add_argument('--max-hops',type=int,default=4)
    q=sub.add_parser('regulation');q.add_argument('checkpoint',type=Path);q.add_argument('--steps',type=int,default=32)
    q=sub.add_parser('plan');q.add_argument('checkpoint',type=Path);q.add_argument('--steps',type=int,default=32)
    q.add_argument('--priority',action='append',default=[],metavar='ID')
    for op in ('status','workspace','trace','results','evaluate','association-memory','reflection','inquiry-plan','inquiry-history','inquiry-audit','hypothesis-history','challenge-history','challenge-audit','investigation-history','investigation-audit'):
        q=sub.add_parser(op);q.add_argument('checkpoint',type=Path)
        if op in ('evaluate','inquiry-plan','inquiry-audit','challenge-audit','investigation-audit'):sources(q)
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
            out=db.run(h,steps=a.steps,seconds=a.seconds,stop_on_missions=a.until_missions,regulated=a.regulated,planned=a.planned,priorities=a.priority)
    elif a.op=='inquire':
        h=host(a);require(a.checkpoint.is_file(),'initialize unified checkpoint first')
        with UnifiedStore(a.checkpoint) as db:out=db.inquire(h,steps=a.steps,seconds=a.seconds)
    elif a.op=='challenge':
        h=host(a);require(a.checkpoint.is_file(),'initialize unified checkpoint first')
        with UnifiedStore(a.checkpoint) as db:out=db.challenge(h,a.hypothesis,steps=a.steps,seconds=a.seconds)
    elif a.op=='investigate':
        h=host(a);require(a.checkpoint.is_file(),'initialize unified checkpoint first')
        with UnifiedStore(a.checkpoint) as db:out=db.investigate(h,a.hypothesis,steps=a.steps,seconds=a.seconds)
    elif a.op=='queue-hypotheses':
        require(a.checkpoint.is_file(),'initialize unified checkpoint first')
        with UnifiedStore(a.checkpoint) as db:out=db.queue_hypotheses(a.limit)
    elif a.op=='queue-reviews':
        require(a.checkpoint.is_file(),'initialize unified checkpoint first')
        with UnifiedStore(a.checkpoint) as db:out=db.queue_reviews(a.limit)
    elif a.op=='submit':
        require(a.checkpoint.is_file() and a.missions.is_file() and a.missions.stat().st_size<=1_000_000 and
                a.checkpoint.resolve()!=a.missions.resolve(),'mission file/checkpoint identity or size')
        requests=json.loads(a.missions.read_bytes())
        with UnifiedStore(a.checkpoint) as db:out=db.submit(requests)
    else:
        s=read_state(a.checkpoint)
        if a.op=='status':out=summary(s)
        elif a.op=='workspace':
            from julius.cognitive_workspace import project
            out=project(s)
        elif a.op=='regulation':
            from julius.regulation import project
            out=project(s,a.steps)
        elif a.op=='plan':
            from julius.executive import project
            out=project(s,a.steps,a.priority)
        elif a.op=='inquiry-plan':
            from julius.targeted_inquiry import project
            out=project(s,host(a))
        elif a.op=='inquiry-audit':
            from julius.targeted_inquiry import audit
            out=audit(s,host(a))
        elif a.op=='inquiry-history':
            from julius.targeted_inquiry import history
            out=history(s)
        elif a.op=='challenge-plan':
            from julius.evidence_challenge import project
            out=project(s,host(a),a.hypothesis)
        elif a.op=='challenge-history':
            from julius.evidence_challenge import history
            out=history(s)
        elif a.op=='challenge-audit':
            from julius.evidence_challenge import audit
            out=audit(s,host(a))
        elif a.op=='investigation-plan':
            from julius.adaptive_inquiry import project
            out=project(s,host(a),a.hypothesis)
        elif a.op=='investigation-history':
            from julius.adaptive_inquiry import history
            out=history(s)
        elif a.op=='investigation-audit':
            from julius.adaptive_inquiry import audit
            out=audit(s,host(a))
        elif a.op=='lifelong-recall':
            from julius.lifelong import recall
            require(a.inputs.is_file() and a.inputs.stat().st_size<=100_000 and a.inputs.resolve()!=a.checkpoint.resolve(),'lifelong recall file')
            out=recall(s,a.skill,json.loads(a.inputs.read_bytes()))
        elif a.op=='lifelong-history':
            from julius.lifelong import history
            out=history(s)
        elif a.op=='lifelong-audit':
            from julius.lifelong import audit
            out=audit(s)
        elif a.op=='population-history':
            from julius.population_mission import history
            out=history(s)
        elif a.op=='population-audit':
            from julius.population_mission import audit
            out=audit(s,a.mission)
        elif a.op=='hypothesis-plan':
            from julius.hypothesis import portfolio
            out=portfolio(s,a.limit)
        elif a.op=='hypothesis-history':
            from julius.hypothesis import history
            out=history(s)
        elif a.op=='reflection':
            from julius.metacognition import project
            out=project(s)
        elif a.op=='associate':
            from julius.association import request,peek
            out=peek(s,request(a.cue,a.target,a.scope,a.max_hops))
        elif a.op=='association-memory':
            from julius.association import view
            out=view(s)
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
