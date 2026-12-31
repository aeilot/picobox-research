import sys,importlib.util as I,json
s=I.spec_from_file_location('v',sys.argv[1]); m=I.module_from_spec(s); s.loader.exec_module(m)
try: ok,msg=m.verify('http://localhost:8000')
except Exception as e: ok,msg=False,'EXC '+repr(e)
print(json.dumps([bool(ok),str(msg)[:300]]))
