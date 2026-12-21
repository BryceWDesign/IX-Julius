"""Select source tasks by shared exact fit without receiving a task order."""
from .core import require,fingerprint
from .reconstruct import training_scores,catalog
from .growth import best


def discover(tasks):
    require(len(tasks)==6,'scope')
    costs=[training_scores(tuple((tuple(x),y) for x,y in t)) for t in tasks]
    ranks=[]
    for errors in zip(*costs):
        ranks.append((-errors.count(0),sum(sorted(errors)[:3]),sum(errors)))
    index=ranks.index(min(ranks))
    group=sorted(range(6),key=lambda i:costs[i][index])[:3]
    rest=[t for i,t in enumerate(tasks) if i not in group]
    first=catalog()[index]
    second=best(rest,first)
    return dict(group=group,first=first,second=second['code'],ties=ranks.count(min(ranks)),
                partitions=len(ranks)*6*15+second['partitions'],digest=fingerprint([tasks,ranks,second]))
