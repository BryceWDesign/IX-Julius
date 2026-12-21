"""Post-primary alternative: spend expansions on recent successful prefixes first."""
from .adapt import expand,validate,LIMIT,CAPACITY
from .reconstruct import catalog
from .core import require,fingerprint


class Recent:
    def __init__(self,remember=True):
        self.remember=remember
        self.bank=[]

    def decide(self,cohorts):
        data=validate(cohorts)
        before=tuple(self.bank)
        scores={}
        scanned=[]
        # If a depth-three path cannot grow, its prefix can regenerate it.
        preferred=[p[:LIMIT-1] for p in reversed(before)]
        def rank(p):return scores[p],len(p),p
        while len(scanned)<LIMIT:
            if not scanned:parent=()
            else:
                if min(scores.values())==(0,0):break
                candidates=[p for p in preferred if p not in scanned]
                parent=candidates[0] if candidates else min(
                    (p for p in scores if len(p)<LIMIT and p not in scanned),key=rank)
            scanned.append(parent)
            for code,value in zip(catalog(),expand(data,parent),strict=True):
                path=parent+(code,) if code else parent
                scores[path]=value
        best=min(scores,key=rank)
        path=best if scores[best]==(0,0) else ()
        if path and self.remember:
            if path in self.bank:self.bank.remove(path)
            self.bank.append(path)
            self.bank=self.bank[-CAPACITY:]
        work=len(scanned)*len(catalog())
        require(work<=993,'budget')
        return dict(selected=path,scans=scanned,prior=before,after=tuple(self.bank),
                    source=fingerprint(data),work=work)
