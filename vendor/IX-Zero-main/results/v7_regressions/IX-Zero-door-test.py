"""Run from unmodified IX-Zero root: python path/to/script.py (set PYTHONPATH to root)."""
import json, hashlib
from ix_zero.research_workspace import ResearchWorkspace

# Host translates the room to a 7 x 5 discrete geometry. The model receives all
# physically available neighbor transitions, never a prescribed answer.
def trial(name, wall=False, locked=True, assumed=False):
    width,height=7,5
    start,goal=(1,2),(5,2)
    solid={(3,y) for y in range(height) if y!=2} if wall else set()
    if locked: solid.add((3,2))
    cells=[(x,y) for y in range(height) for x in range(width) if (x,y) not in solid]
    edges=[]
    for x,y in cells:
        for verb,dx,dy in [('east',1,0),('west',-1,0),('north',0,-1),('south',0,1)]:
            b=(x+dx,y+dy)
            if b in cells: edges.append([(x,y),verb,b])
    request={'command':'task','start':start,'goal':goal,'edges':edges}
    if assumed: request['assumed']=['north','south'] # explicit separate optional assumption diagnostic
    response=ResearchWorkspace().execute(request)
    path=response['result']['path']
    # Check the returned moves against room geometry, not the solver graph.
    current=start; checked=False
    if path is not None:
        for a,verb,b in path:
            delta={'east':(1,0),'west':(-1,0),'north':(0,-1),'south':(0,1)}[verb]
            assert tuple(a)==current and tuple(b)==(current[0]+delta[0],current[1]+delta[1])
            current=tuple(b)
            assert 0<=current[0]<width and 0<=current[1]<height and current not in solid
        checked=current==goal
    # A continuous wall separates left/right regions if locked; the other cases have paths.
    expected_reachable=not(wall and locked)
    assert (checked if expected_reachable else path is None)
    return {'name':name,'geometry':{'width':width,'height':height,'blocked':sorted(solid)},'request':request,'response':response,'goal_verified':checked,'expected_reachable':expected_reachable}

if __name__=='__main__':
    result={'tests':[trial('freestanding locked door'),trial('locked door in full wall',wall=True),trial('open door in full wall',wall=True,locked=False),trial('freestanding door with optional straight-line assumption',assumed=True)]}
    print(json.dumps(result,indent=2))
