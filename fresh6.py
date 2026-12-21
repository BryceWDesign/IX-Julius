from study6 import trial,parents,ThreadPoolExecutor,canonical,gzip,Path,sys,LAYOUTS
FRESH=range(62000,62024)
if __name__=='__main__':
    jobs=[(s,l) for s in FRESH for l in LAYOUTS]
    with parents(sys.argv[2:]) as paths,ThreadPoolExecutor(4) as ex:
        rows=list(ex.map(lambda pair:trial(*pair,paths),jobs))
    with Path(sys.argv[1]).open('xb') as out:out.write(gzip.compress(canonical(rows),mtime=0))
