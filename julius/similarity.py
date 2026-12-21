"""Exploratory linkage. Agreement can also reflect genuinely good sensors."""
from .evidence import normalize_reports,resolve


def nearby(reports):
    rows=normalize_reports(reports)
    # Treat at most two differences in 24 answers as a possible shared channel.
    # Keep the original ID space separate from generated edge identifiers.
    links={k:set() for k in rows}
    for i,(a,(oa,ha,_)) in enumerate(rows.items()):
        for j,(b,(ob,hb,_)) in enumerate(rows.items()):
            if j<=i:continue
            if set(oa)&set(ob) or sum(x!=y for x,y in zip(ha,hb,strict=True))<=2:
                links[a].add(b)
                links[b].add(a)
    grouped=[]
    while links:
        pending=[next(iter(links))]
        members=set()
        while pending:
            k=pending.pop()
            if k not in members:
                members.add(k)
                pending.extend(links.pop(k)-members)
        tag=str(len(grouped))
        for k in sorted(members):
            _,past,y=rows[k]
            grouped.append(dict(id=k,origins=[tag],past=past,value=y))
    return resolve(grouped,'declared')
