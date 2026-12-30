"""Independent, seeded fresh tasks; no imports from the assessed implementation."""
import random
import re

def fresh(seed):
    rng=random.Random(seed); public=[]; keys={}
    def add(family,kind,train,targets,oracle):
        ident=f"fresh/{family}/{len(public):03}"
        public.append(dict(id=ident,kind=kind,train=[[x,oracle(x)] for x in train],targets=targets))
        keys[ident]=dict(family=family,expected=[oracle(x) for x in targets])
    # Six independently written rules in / out of the published grammar.
    for name,arity,fn in [
        ("affine",1,lambda x,c:2*x[0]+c),
        ("quadratic",1,lambda x,c:x[0]*x[0]+c*x[0]),
        ("cross_product",2,lambda x,c:x[0]*x[1]+c),
        ("nested_absolute",2,lambda x,c:abs(x[0]-x[1])+abs(x[0]+c)),
        ("modular_shift",2,lambda x,c:(x[0]+c*x[1])%7),
        ("conditional",3,lambda x,c:x[0]+c if x[1]>x[2] else x[0]*x[2]-c),
    ]:
        for _ in range(8):
            c=rng.choice([-3,-2,-1,1,2,3])
            xs=[]
            while len(xs)<12:
                x=[rng.randint(-17,19) for _ in range(arity)]
                if x not in xs:xs.append(x)
            add(name,"numeric",xs[:8],xs[8:],lambda x,c=c,fn=fn:fn(x,c))
    def trans(g):return [list(r) for r in zip(*g)]
    def replace(g,a,b):return [[b if v==a else v for v in r] for r in g]
    for name,fn in [
        ("geometry",lambda g,a,b:trans(g[::-1])),
        ("recolor",lambda g,a,b:replace(g,a,b)),
        ("composition",lambda g,a,b:replace(trans(g[::-1]),a,b)),
        ("object_crop",lambda g,a,b:[r[1:-1] for r in g[1:-1]]),
        ("mirror_extend",lambda g,a,b:[r+r[::-1] for r in g]),
        ("cell_neighborhood",lambda g,a,b:[[sum(g[i][max(0,j-1):j+2])%4 for j in range(len(g[0]))] for i in range(len(g))]),
    ]:
        for _ in range(6):
            a,b=rng.sample(range(4),2);xs=[]
            while len(xs)<8:
                h,w=rng.randint(3,5),rng.randint(3,3) if name=="mirror_extend" else rng.randint(3,5)
                x=[[rng.randrange(4) for _ in range(w)] for _ in range(h)]
                if x not in xs:xs.append(x)
            add(name,"grid",xs[:5],xs[5:],lambda g,a=a,b=b,fn=fn:fn(g,a,b))
    def chat(family,messages,pattern=None,states=()):
        i=f"dialogue/{family}/{len(public):03}"
        public.append(dict(id=i,kind="dialogue",messages=messages))
        keys[i]=dict(family=family,pattern=pattern,states=list(states))
    for obj in ("coins","buttons","marbles","pencils"):
        a,b,c=rng.sample(range(3,25),3);a+=30
        chat("inventory_context",[f"I have {a} {obj}",f"I gave away {b}",f"I received {c} more","How many do I have left?"],rf"\b{a-b+c}\s+{obj}\b")
        chat("natural_paraphrase",[f"I started the morning with {a} {obj}.",f"By lunch I had handed {b} to a neighbor, then came home with {c} extra.","What's my total now?"],rf"\b{a-b+c}\b")
    chat("referent",["Mara owns a kettle and a scarf","The kettle is in cellar","The scarf is in attic","Where is the kettle?","What about the scarf?"],r"\battic\b")
    chat("correction",["The lantern is in shed","Actually, the lantern is in garage","Where is the lantern?"],r"\bgarage\b")
    chat("ambiguous",["I have 17 apples","I have 11 pears","I sold 3"],states=("ambiguous",))
    chat("dispute",["The lantern is in shed","The lantern is in garage","Where is the lantern?"],states=("disputed",))
    chat("unknown",["Where is the violet telescope?"],states=("unknown",))
    chat("arithmetic",["What is 17 times 19?"],r"\b323\b")
    chat("arithmetic",["A dozen boxes each hold 8 eggs. How many eggs are there?"],r"\b96\b")
    chat("temporal",["A takes place before B, and B before C. Does C take place before A?"],r"\bno\b")
    chat("causal",["Why does ice melt faster in a warm room than in a cold one?"],r"\b(heat|thermal|energy|temperature)\b")
    chat("analogy",["What is to a bird as a fin is to a fish?"],r"\bwings?\b")
    chat("counterfactual",["If every ruv is a mip and no mip is a tev, can a ruv be a tev?"],r"\bno\b")
    chat("spatial",["Nia is north of Omar. Omar is west of Pia. Which direction is Nia from Pia?"],r"north.?west")
    chat("pragmatics",["Can you explain why someone might say 'great weather' when it is pouring rain?"],r"\b(sarcasm|sarcastic|irony|ironic)\b")
    chat("concept",["What makes a promise different from a prediction?"],r"\b(commitment|obligation|intend|intention)\b")
    chat("general_knowledge",["Which planet is closest to the Sun?"],r"\bMercury\b")
    chat("general_knowledge",["What process allows green plants to use sunlight to make sugars?"],r"\bphotosynthesis\b")
    return public,keys
