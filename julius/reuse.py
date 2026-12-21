"""Choose a representation before audit. Never retry after seeing audit feedback."""
from .reconstruct import catalog,training_scores,search


def choose(train,rep):
    scores=training_scores(tuple((tuple(x),v) for x,v in train))
    if scores[0]==0:return 'raw',()
    if scores[rep['selected']]==0:return 'reuse',catalog()[rep['selected']]
    return 'refit',catalog()[search([train])['index']]
