"""Native definition-driven public research; no external language model."""
import argparse,json
from pathlib import Path
from julius.semantic_reasoning import Reasoner
from julius.universal_semantics import Universal
from julius.conversation import initial,respond
from julius.understanding_dialogue import respond as understand
from julius.dialogue import converse

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('question',help='question or explicit web research: topic')
    p.add_argument('--offline',action='store_true')
    p.add_argument('--cache',type=Path,default=Path.home()/'.ix-julius'/'semantic.sqlite3')
    a=p.parse_args()
    def native(question,state):
        return understand(state,question) or converse(state,question,1,respond)
    r=Universal(Reasoner(web=not a.offline,cache=a.cache)).standalone(a.question,initial(),native)
    print(json.dumps(r or {'status':'unsupported','text':'No supported semantic interpretation.'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
