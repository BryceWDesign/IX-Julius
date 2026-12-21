"""Compare source reports without access to labels, generator or engine outputs."""
from .core import token, require, normalize, fingerprint

METHODS=('single','majority','unanimous','declared','history','withhold')


def normalize_reports(reports):
    require(type(reports) in (list,tuple) and 1<=len(reports)<=64,'report count')
    unique={}
    for r in reports:
        require(type(r) is dict and set(r)=={'id','origins','past','value'},'fields')
        name=r['id']
        require(token(name),'reporter')
        origins,past=r['origins'],r['past']
        require(type(origins) in (list,tuple) and 1<=len(origins)<=16 and all(map(token,origins)),'lineage')
        require(type(past) in (list,tuple) and len(past)==24 and
                all(type(v) is int and v in (0,1) for v in (*past,r['value'])),'binary stream')
        row=(tuple(sorted(set(origins))),tuple(past),r['value'])
        require(name not in unique or unique[name]==row,'equivocation')
        unique[name]=row
    return dict(sorted(unique.items()))


def components(rows,history):
    # Closing transitively prevents a bridge between two lineages casting a third vote.
    groups=[]
    for name,(roots,past,_) in rows.items():
        linked={name}
        remaining=[]
        for group in groups:
            if any(set(roots).intersection(rows[j][0]) or (history and past==rows[j][1]) for j in group):
                linked.update(group)
            else:
                remaining.append(group)
        groups=remaining+[linked]
    return sorted(sorted(g) for g in groups)


def resolve(reports,method):
    rows=normalize_reports(reports)
    require(method in METHODS,'policy')
    groups=components(rows,method=='history') if method in ('declared','history') else [[i] for i in rows]
    votes=[]
    for group in groups:
        bits={rows[j][2] for j in group}
        votes.append(next(iter(bits)) if len(bits)==1 else None)
    zero,one=votes.count(0),votes.count(1)
    if method=='withhold':
        value=None
    elif method=='single':
        value=votes[0]
    elif method=='unanimous':
        value=votes[0] if len(votes)>=2 and len(set(votes))==1 else None
    elif method=='majority':
        value=int(one>zero) if one!=zero else None
    else:
        value=int(one>zero) if max(one,zero)>=2 and one!=zero else None
    return dict(groups=groups,votes=votes,value=value,inputs=fingerprint(rows))


class Review:
    """One aligned batch per scoped probe. A withdrawal voids the entire old decision."""
    def __init__(self,context,x,reports,method):
        require(token(context),'scope')
        self._context=(context,normalize('bits',x))
        self._result=resolve(reports,method)
        self._key=fingerprint([self._context,method,self._result])
        self._withdrawn=set()

    @property
    def key(self):
        return self._key

    def withdraw(self,name):
        require(any(name in group for group in self._result['groups']),'unrecognized reporter')
        self._withdrawn.add(name)

    def release(self,context,x,key):
        require((context,normalize("bits",x))==self._context and key==self.key,'mismatched receipt')
        return None if self._withdrawn else self._result['value']
