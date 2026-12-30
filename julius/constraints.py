"""Qualitative constraint checks for simple, explicitly described situations."""
import re

NOUN=r'(?:[a-z][a-z-]* ){0,2}[a-z][a-z-]*'
DET=r'(?:(?:the|my|your|an|a) )?'
DIMENSIONS={
    'large':('size',1),'big':('size',1),'small':('size',-1),
    'wide':('width',1),'narrow':('width',-1),
    'tall':('height',1),'short':('height',-1),
    'long':('length',1),'thick':('thickness',1),'thin':('thickness',-1),
}
FIT=re.compile(DET+'('+NOUN+r") (?:would not|wouldn't|did not|didn't|does not|doesn't|cannot|can't|could not|couldn't|will not|won't) "
               r"(?:fit|go|pass|slide|squeeze) (?:inside|into|in|through|under) "+DET+'('+NOUN+r') '
               r'(?:because|since|as) it (?:is|was) too ([a-z]+)[.?,] (?:what|which (?:one|object|item)) (?:is|was) too ([a-z]+)')
EMPTY=re.compile(r"(?:if|when) (?:i|we|you) (tip|flip|tilt|turn|pour from|empty|shake|invert) "+DET+
                 r"(empty|sealed|closed|full) ("+NOUN+r"?)(?: upside down| over)?,? "
                 r"(?:will|can|would|does|could) "+DET+r"([a-z]+) (?:spill|fall|pour|flow|leak|come|drop|run)(?: [a-z -]+)?(?:[.?] why)?")


def solve(t):
    m=FIT.fullmatch(t)
    if m and m[3] in DIMENSIONS and m[4] in DIMENSIONS:
        item,space,reason,query=m.groups()
        dim,sign=DIMENSIONS[reason]
        if DIMENSIONS[query]!=(dim,sign) or item==space:
            return 'Clarification','Which dimension and object should I compare?','The stated constraint and question are ambiguous.'
        target=item if sign>0 else space
        why=f'For the {item} to fit, its {dim} must not exceed the available {dim} of the {space}.'
        return 'Fit constraint','The '+target+' is the likely referent.',why+' I assumed the usual rigid-object interpretation.'
    m=EMPTY.fullmatch(t)
    if m:
        action,state,container,content=m.groups()
        container=container.removesuffix(' upside down').removesuffix(' over')
        if state=='empty':
            return ('Contents',f'No {content} can spill from the empty {container} itself.',
                    'The starting contents are zero and the described action adds nothing. I assume nothing else enters.')
        if state in ('sealed','closed'):
            return ('Contents','Nothing should escape if the seal remains intact.',
                    'I assumed a closed boundary with no leaks or openings.')
        return ('Clarification',f'Does the {container} contain {content}, and is it open?',
                'Full does not specify the material or whether it can leave.')
    return None
