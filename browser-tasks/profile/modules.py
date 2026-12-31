# Chromium trace -> thread CPU time per phase, thread and module. A slice's self time (tdur minus its children) goes to its own module,
# or to the module of the nearest enclosing slice that has one.
import json,re,bisect,collections as C
RULES=[('gc',r'GC|Scaveng|MarkCompact|Oilpan|^CppGC|Heap::'),('accessibility',r'Accessib|AXObject|^AX'),('style',r'UpdateLayoutTree|RecalculateStyle|RecalcStyle|StyleEngine|InvalidateStyle|ScheduleStyle'),
 ('layout',r'^Layout$|PerformLayout|LocalFrameView::(performLayout|layout)|LayoutShift|InvalidateLayout|IntersectionObserver'),('paint',r'^Paint$|PrePaint|PaintArtifact|Layerize|UpdateLayerTree|^Commit$|RunPaint|PaintTiming'),
 ('raster',r'Raster|DecodeImage|Decode Image|ImageDecode|Skia|Tile'),('compositor',r'Compositor|LayerTreeHost|ProxyMain|ProxyImpl|SingleThreadProxy|Scheduler::|BeginFrame|DrawFrame|ActivateLayerTree|Viz|Display::|SurfaceAggregat|FrameSink'),
 ('gpu',r'GPU|Gpu|gpu|CommandBuffer|SwapBuffers|GLES|SkiaRenderer|SkiaOutput'),('compile',r'[Cc]ompile|ParseFunction|v8\.parse|Deserialize'),('html parse',r'ParseHTML|HTMLDocumentParser|ParseAuthorStyleSheet|CSSParser'),
 ('script',r'EvaluateScript|FunctionCall|EventDispatch|TimerFire|FireAnimationFrame|RunMicrotasks|V8\.|v8\.|FireIdleCallback|XHR'),('network',r'Resource|URLLoader|network|Http|Socket')]
# Tasks without a telling name are classified by where they were posted from, or by the IPC interface they serve.
SRC=[('gc',r'heap/|/gc|scaveng'),('compile',r'v8/src/(maglev|baseline|compiler|codegen|compiler-dispatcher|turbo)|script_streamer|code_cache'),('raster',r'cc/raster|cc/tiles|image_decod'),('compositor',r'^cc/|components/viz|platform/widget/compositing'),
 ('driver commands',r'devtools'),('html parse',r'html/parser'),('input',r'widget/input|core/input|dom/events'),('network',r'^net/|services/network|loader|url_request'),('gpu',r'^gpu/|^ui/gl|skia'),
 ('tracing',r'tracing|trace_event|memory_instrumentation'),('browser features',r'autofill|subresource_filter|font_|^chrome/|^components/|spellcheck|safe_browsing|metrics|storage|leveldb|sql'),('script',r'dom_timer|core/scheduler|script/'),('ipc',r'^ipc/|^mojo/')]
RX=[(m,re.compile(r)) for m,r in RULES]; SX=[(m,re.compile(r)) for m,r in SRC]; cache={}
def by_source(e):
    a=e.get('args') or {}; t=(a.get('chrome_mojo_event_info') or {}).get('mojo_interface_tag') or ''
    if 'DevTools' in t: return 'driver commands'   # Playwright's injected scripts (snapshot, element lookup) run inside this message
    if t.startswith('tracing.'): return 'tracing'
    if t: return next((m for p,m in(('viz.','compositor'),('network.','network'),('blink.mojom.WidgetInput','input'),('autofill.','browser features'),('gpu.','gpu'),('font_','browser features')) if t.startswith(p)),'ipc')
    f=a.get('src_file'); return f and next((m for m,r in SX if r.search(f)),None)
def module(n):
    if n not in cache: cache[n]=next((m for m,r in RX if r.search(n)),None)
    return cache[n]
def reduce(path,marks):
    E=json.load(open(path)); E=E['traceEvents'] if isinstance(E,dict) else E; P,T={},{}
    for e in E:
        if e.get('ph')=='M':
            if e['name']=='process_name': P[e['pid']]=e['args']['name']
            if e['name']=='thread_name': T[e['pid'],e['tid']]=e['args']['name']
    ends=[m['t1'] for m in marks]; labels=[m['l'] for m in marks]; th=C.defaultdict(list); names=C.Counter()
    # B/E pairs -> X
    st=C.defaultdict(list)
    for e in sorted((e for e in E if e.get('ph') in('B','E')),key=lambda e:e['ts']):
        k=(e['pid'],e['tid'])
        if e['ph']=='B': st[k].append(e)
        elif st[k]:
            b=st[k].pop()
            if 'tts' in b and 'tts' in e: th[k].append((b['ts'],e['ts']-b['ts'],e['tts']-b['tts'],b['name'],module(b['name']) or by_source(b)))
    for e in E:
        if e.get('ph')=='X' and 'tdur' in e: th[e['pid'],e['tid']].append((e['ts'],e['dur'],e['tdur'],e['name'],module(e['name']) or by_source(e)))
    out=C.Counter()
    for k,v in th.items():
        v.sort(key=lambda x:(x[0],-x[1])); stack=[]   # [end, module, index]
        self_=[x[2] for x in v]; mod=[None]*len(v)
        for i,(ts,d,td,n,mm) in enumerate(v):
            while stack and stack[-1][0]<=ts: stack.pop()
            if stack: self_[stack[-1][2]]-=td
            mod[i]=mm or (stack[-1][1] if stack else None); stack.append((ts+d,mod[i],i))
        for i,(ts,d,td,n,mm) in enumerate(v):
            j=bisect.bisect_left(ends,ts); l=labels[j] if j<len(labels) else 'after'
            out[f"{l}|{P.get(k[0],'?')}|{T.get(k,'?')}|{mod[i] or 'other'}"]+=max(0,self_[i])
            if mod[i] is None: names[n]+=max(0,self_[i])
    return dict(cpu_us=dict(out),unclassified=names.most_common(25),events=len(E))
