"""Optional post-study release policy for a Repair transaction."""
from .core import require


def release(transaction,expected,mode='immediate'):
    require(mode in ('immediate','delay_trial','delay_all'),'publication mode')
    values=transaction.read(expected)
    if len(transaction.events)==2 and (mode=='delay_all' or
            (mode=='delay_trial' and transaction.events[1][2]=='provisional')):
        return [None]*8
    return values
