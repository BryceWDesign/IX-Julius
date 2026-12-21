"""Learn an ordered pair of reversible coordinate changes from labeled cohorts."""
from .core import require,fingerprint
from .reconstruct import catalog,training_scores,transform,DOMAIN


def best(cohorts,prior=()):
    require(len(cohorts) in (3,6),'cohort count')
    scores=[training_scores(tuple((transform(x,prior),y) for x,y in cohort)) for cohort in cohorts]
    ranks=[(sum(e>0 for e in column),sum(column)) for column in zip(*scores)]
    top=min(ranks)
    chosen=ranks.index(top)
    return dict(code=catalog()[chosen],rank=top,unchanged=ranks[0],ties=ranks.count(top),
                partitions=len(cohorts)*len(ranks)*15,receipt=fingerprint([prior,cohorts,ranks]))


def chain(first,second):
    parent=best(first)
    child=best(second,parent['code'])
    return dict(parent=parent,child=child,dependency=fingerprint(parent))


def mapping(pair):
    a,b=pair
    return tuple(transform(transform(x,a),b) for x in DOMAIN)


class Capability:
    """A staged program and a content-bound, separately removable prerequisite."""
    def __init__(self,record):
        require(record['dependency']==fingerprint(record['parent']),'wrong prerequisite')
        self.key=record['dependency']
        self._a=tuple(record['parent']['code'])
        self._b=tuple(record['child']['code'])
        require(self._a in catalog() and self._b in catalog(),'edit')
        self._present=True

    def remove(self):
        self._present=False

    def restore(self,parent):
        require(fingerprint(parent)==self.key,'substitution')
        self._present=True

    def program(self):
        require(self._present,'missing prerequisite')
        return self._a,self._b

    def ablate(self):
        require(not self._present,'remove first')
        return (),self._b

    def compile(self):
        table=mapping(self.program())
        require(len(set(table))==64,'noninvertible')
        return table
