"""Single-probe adapter. Own a detached calibration snapshot for one review."""
from .core import require,normalize
from .memory import Memory
from .evidence import Review


class PanelMemory:
    def __init__(self,context,snapshot,head,x,reports,method):
        self.memory=Memory.restore(snapshot,context,head)
        require(context[2]=='bits','probe type')
        self.x=normalize('bits',x)
        require(self.memory.recall(self.x,predictions=True) is None,'previous evidence')
        self._review=Review(head,self.x,reports,method)
        self.receipt=self._review.key
        y=self._review.release(head,self.x,self.receipt)
        self.node=None if y is None else self.memory.record('observation','panel/'+self.receipt,self.x,y)

    def withdraw(self,reporter):
        # Never expose the old decision after a known input is retired.
        try:
            self._review.withdraw(reporter)
            if self.node is not None and self.memory.active(self.node):
                self.memory.withdraw(self.node,'panel input withdrawn')
        except Exception:
            # Drop this local snapshot if invalidation cannot be completed.
            self.memory=None
            raise
