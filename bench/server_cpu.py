"""Time per decision on a server CPU, one thread, every request different. Linux only.

This is the script behind the published times (results/server-cpu-c7i-large.json). To time the same
workload on your own machine, macOS or Linux, with nothing to download, run: sparrow-decider bench

Run in a clean venv: pip install sparrow-decider && python bench/server_cpu.py
Downloads three models from Hugging Face into /opt (needs write access).
"""
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS"): os.environ[k]="1"
import time,json,urllib.request,platform
t=time.perf_counter(); from sparrow_decider import Decider; imp=time.perf_counter()-t
import sparrow_decider,numpy
from importlib.metadata import version
cpu=[l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0]
out={"cpu":cpu,"version":version("sparrow-decider"),"numpy":numpy.__version__,"python":platform.python_version(),"threads":1,"import_s":round(imp,3),"models":{}}
short="I was charged twice for order 1182, I want my money back"  # 12 words; the key below says 11, a miscount kept so old and new result files match
long=" ".join(["Hello, I placed an order last week and the tracking page has not changed since Monday."]*12)
q={"t":{"type":"choice","instructions":"Which team should handle this ticket?","criteria":{"billing":"charges, invoices and refunds","technical":"errors, crashes and bugs","account":"login, password and profile","sales":"plans, pricing and upgrades"}}}
def run(d,s,n):
    for i in range(20): d.ask(f"{i} {s}",q)
    x=[]
    for i in range(n):
        m=f"{i} {s}"; a=time.perf_counter(); r=d.ask(m,q); x.append((time.perf_counter()-a)*1e3)
    x.sort(); return {"n":n,"p50":round(x[n//2],3),"p95":round(x[int(n*.95)],3),"p99":round(x[int(n*.99)],3)}
def models():
    yield "nano-general(bundled)",None
    for m in ("micro-general","tiny-general","small-general"):
        try:
            fs=[f["rfilename"] for f in json.load(urllib.request.urlopen(f"https://huggingface.co/api/models/sparrow-decider/sparrow-{m}"))["siblings"]]
            f=[f for f in fs if f.endswith(".sparrow")][-1]; p="/opt/"+os.path.basename(f)
            urllib.request.urlretrieve(f"https://huggingface.co/sparrow-decider/sparrow-{m}/resolve/main/{f}",p); yield os.path.basename(f),p
        except Exception as e: out["models"][m]={"error":repr(e)}
for name,p in models():
    a=time.perf_counter(); d=Decider.load(p) if p else Decider.load(); l=time.perf_counter()-a
    n=2000 if ("nano" in name or "micro" in name) else 300
    out["models"][name]={"load_s":round(l,3),"short_11_words":run(d,short,n),"long_about_180_words":run(d,long,n)}
print("\nSPARROWJSON "+json.dumps(out)+" ENDJSON",flush=True)
