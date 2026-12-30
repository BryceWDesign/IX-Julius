"""Bounded read-only public internet access through the bundled IX-Zero transport.
No outside model, credentials, private-network access, or executable web content.
"""
from pathlib import Path
import json, subprocess, sys, re
ROOT=Path(__file__).resolve().parents[1]
WORKER=ROOT/'semantic_web_worker.py'

def request(kind, subject, prop=''):
    # Send only the explicitly resolved concept/property, never the chat history.
    if kind=='page':
        from urllib.parse import urlsplit
        try:
            p=urlsplit(subject)
            if len(subject)>4096 or p.scheme!='https' or not p.hostname or p.username is not None or p.password is not None or p.port not in (None,443):return {'status':'invalid','records':[]}
        except ValueError:return {'status':'invalid','records':[]}
    elif not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '\-]{0,79}",subject) or (prop and not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '\-]{0,79}",prop)):
        return {'status':'invalid','records':[]}
    try:
        p=subprocess.run([sys.executable,'-I','-B',str(WORKER)],input=json.dumps({'kind':kind,'subject':subject,'property':prop}),text=True,capture_output=True,timeout=18,check=True)
        value=json.loads(p.stdout)
        if not isinstance(value,dict):raise ValueError('invalid response')
        return value
    except subprocess.TimeoutExpired:return {'status':'timeout','records':[]}
    except (subprocess.SubprocessError,ValueError,OSError) as exc:return {'status':'unavailable','records':[],'detail':type(exc).__name__}
