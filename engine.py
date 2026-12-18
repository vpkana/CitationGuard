"""CitationGuard: page-aware citation extraction, retrieval and conservative verification."""
from __future__ import annotations
import re, math, io, time
from collections import Counter
from dataclasses import dataclass, asdict
from difflib import SequenceMatcher
import fitz

CIT = re.compile(r'\[\s*\d+(?:\s*(?:[,;\-–—])\s*\d+)*\s*\]')
REF = re.compile(r'^\s*\[(\d+)\]\s*(.*)')
HEAD = re.compile(r'^\s*(?:\d+\.?\s+|[IVX]+\.?\s+)?(?:references|bibliography|literature cited)\s*[:.]?\s*$',re.I)
DOI = re.compile(r'10\.\d{4,9}/[-._;()/:A-Z0-9]+',re.I)
STOP = set('a an the of to in on at for by with and or is are was were be been being as that this these those it its from which we our their has have had can may than then using study studies paper results result approach method'.split())
NUM = re.compile(r'(?<![\w.])[-+]?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:%|ms\b|seconds?\b|minutes?\b|samples?\b|participants?\b|patients?\b|records?\b|MB\b|GB\b|kg\b|epochs?\b)?',re.I)

def norm(s): return re.sub(r'\s+', ' ', s).strip()
def words(s): return [w for w in re.findall(r'[a-z0-9]+(?:\.[0-9]+)?',s.lower()) if w not in STOP]
def clean(s): return norm(CIT.sub('',s)).strip(' .;')
def citation_ids(s):
    out=[]
    for m in CIT.finditer(s):
        for p in re.split(r'[,;]',m.group()[1:-1]):
            ns=list(map(int,re.findall(r'\d+',p)))
            if len(ns)==2 and 0<=ns[1]-ns[0]<=50: out.extend(range(ns[0],ns[1]+1))
            else: out.extend(ns)
    return sorted(set(out))

def sentences(s):
    # Keep decimals, common abbreviations and trailing bracket citations attached.
    s=norm(s); s=re.sub(r'([.!?])\s+(\[\s*\d[^\]]*\])',r' \2\1 ',s)
    protect={'et al.':'et al<DOT>','e.g.':'e<DOT>g<DOT>','i.e.':'i<DOT>e<DOT>','Fig.':'Fig<DOT>','Dr.':'Dr<DOT>','vs.':'vs<DOT>','Eq.':'Eq<DOT>'}
    for a,b in protect.items(): s=s.replace(a,b)
    return [x.replace('<DOT>','.') for x in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9\[])',s) if x.strip()]

def extract_pdf(data:bytes):
    if not data.startswith(b'%PDF'): raise ValueError('Please upload a valid PDF file.')
    with fitz.open(stream=data,filetype='pdf') as d:
        if d.is_encrypted: raise ValueError('Password-protected PDF is not supported.')
        if len(d)>250: raise ValueError('Maximum 250 pages per PDF.')
        pages=[]
        for p in d:
            # Column-aware block order; only use left/right separation if enough blocks on both sides.
            blocks=[b for b in p.get_text('blocks') if b[6]==0]
            mid=p.rect.width/2
            left=[b for b in blocks if b[2]<=mid+12]; right=[b for b in blocks if b[0]>=mid-12 and b not in left]
            if len(left)>=2 and len(right)>=2:
                spanning=[b for b in blocks if b not in left and b not in right]
                top=[b for b in spanning if b[1]<min(min(x[1] for x in left),min(x[1] for x in right))]
                order=sorted(top,key=lambda b:b[1])+sorted(left,key=lambda b:b[1])+sorted(right,key=lambda b:b[1])+sorted([b for b in spanning if b not in top],key=lambda b:b[1])
            else: order=sorted(blocks,key=lambda b:(b[1],b[0]))
            title=norm((d.metadata or {}).get('title','') or '')
            t='\n'.join(b[4].strip() for b in order if not (title and norm(b[4])==title))
            pages.append(re.sub(r'(?<=\w)-\n(?=[a-z])','',t))
        if sum(len(p.strip()) for p in pages)<30: raise ValueError('No selectable text found. OCR/scanned PDFs are not supported in this version.')
        return {'pages':pages,'title':(d.metadata or {}).get('title','') or ''}

def parse_manuscript(pages):
    refs={}; claims=[]; inrefs=False; current=None
    for pn,txt in enumerate(pages,1):
        body=[]
        for line in txt.splitlines():
            if HEAD.match(line): inrefs=True; continue
            if inrefs:
                m=REF.match(line)
                if m: current=int(m[1]); refs[current]=m[2].strip()
                elif current is not None: refs[current]=norm(refs[current]+' '+line)
            else: body.append(line)
        for s in sentences('\n'.join(body)):
            ids=citation_ids(s); c=clean(s)
            if ids and len(words(c))>=3:
                for n in ids: claims.append({'id':len(claims)+1,'reference':n,'page':pn,'claim':c,'context':s})
    return claims,refs

def source_chunks(pages):
    out=[]; inrefs=False
    for pn,txt in enumerate(pages,1):
        body=[]
        for l in txt.splitlines():
            if HEAD.match(l): inrefs=True; break
            body.append(l)
        if not inrefs or body:
            ss=sentences('\n'.join(body))
            for i,s in enumerate(ss):
                if len(words(s))>=3:
                    # Limit size for neural inference, preserve page and direct text.
                    for start in range(0,len(s.split()),100):
                        text=' '.join(s.split()[start:start+120])
                        if len(words(text))>=3: out.append({'page':pn,'text':text})
        if inrefs: break
    return out

def cosine(a,b):
    d=sum(v*b.get(k,0) for k,v in a.items()); z=math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values()))
    return d/z if z else 0.

def chargrams(s):
    t=' '+re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()+' '
    return Counter(t[i:i+3] for i in range(max(0,len(t)-2)))

class Index:
    def __init__(self,chunks,neural=None):
        self.chunks=chunks; self.tfs=[Counter(words(x['text'])) for x in chunks]; self.df=Counter(k for c in self.tfs for k in c); self.n=len(chunks)
        self.avg=sum(map(lambda c:sum(c.values()),self.tfs))/max(self.n,1) or 1
        self.cg=[chargrams(x['text']) for x in chunks]; self.neural=neural
        self.emb=neural.embed([x['text'] for x in chunks]) if neural and chunks else None
    def search(self,claim,k=5,mode='hybrid'):
        if not self.n:return []
        q=Counter(words(claim)); g=chargrams(claim); bm=[]; sim=[]
        for i,tf in enumerate(self.tfs):
            dl=sum(tf.values()); score=0
            for w in q:
                f=tf[w]; df=self.df[w]; idf=math.log(1+(self.n-df+.5)/(df+.5)); score+=idf*f*2.5/(f+1.5*(.25+.75*dl/self.avg)) if f else 0
            bm.append(score); sim.append(cosine(g,self.cg[i]))
        if self.neural:
            sim=(self.emb @ self.neural.embed([claim])[0]).tolist()
        rb=sorted(range(self.n),key=lambda i:(-bm[i],i)); rs=sorted(range(self.n),key=lambda i:(-sim[i],i)); br={v:i for i,v in enumerate(rb)}; sr={v:i for i,v in enumerate(rs)}
        fusion=lambda i:1/(60+br[i]+1)+1/(60+sr[i]+1)
        order=rb if mode=='bm25' else rs if mode=='similarity' else sorted(range(self.n),key=lambda i:(-fusion(i),-bm[i],i))
        return [dict(self.chunks[i],bm25=round(bm[i],4),similarity=round(sim[i],4),rrf=round(fusion(i),6)) for i in order[:k]]

def numbers(s):
    out=[]
    for m in NUM.finditer(s):
        raw=m.group().strip(); n=re.match(r'[-+]?\d+(?:,\d{3})*(?:\.\d+)?',raw); unit=raw[n.end():].strip().lower().rstrip('s')
        out.append((float(n.group().replace(',','')),unit,raw))
    return out

def canonical(s): return ' '.join(re.findall(r'[a-z0-9]+(?:\.[0-9]+)?|%',clean(s).lower()))
def masked(s): return canonical(NUM.sub(lambda m:' NUMBER '+re.sub(r'[-+\d,.]','',m.group()).strip()+' ',s))

def rule_verdict(claim,evidence):
    c,e=canonical(claim),canonical(evidence)
    if c==e and len(c.split())>=4:return ('SUPPORTED','Exact normalized textual match; inspect surrounding context.')
    nc,ne=numbers(claim),numbers(evidence)
    if len(nc)==len(ne)==1 and nc[0][1] and nc[0][1]==ne[0][1] and nc[0][0]!=ne[0][0] and masked(claim)==masked(evidence):
        return ('CONTRADICTED',f'Aligned statement has different values: {nc[0][2]} vs {ne[0][2]}. Verify experiment and units.')
    # Require near-identical wording with only an explicit negation difference.
    negate=lambda s:re.sub(r'\b(?:not|never)\b\s*','',s)
    if negate(c)==negate(e) and c!=e and bool(re.search(r'\b(?:not|never)\b',c))!=bool(re.search(r'\b(?:not|never)\b',e)):
        return ('CONTRADICTED','Aligned wording differs by explicit negation; inspect context.')
    return ('INSUFFICIENT','No decisive match in the tested offline rules. Manual review required.')

def verify(claim,hits,neural=None,threshold=.80):
    votes=[]
    preds=neural.predict([(h['text'],claim) for h in hits]) if neural and hits else [None]*len(hits)
    for h,p in zip(hits,preds):
        verdict,reason=rule_verdict(claim,h['text']); method='rule'
        if verdict=='INSUFFICIENT' and p:
            label=max(p,key=p.get)
            if p[label]>=threshold and (h['bm25']>0 or h['similarity']>=.45) and label!='neutral':
                verdict={'entailment':'SUPPORTED','contradiction':'CONTRADICTED'}[label]; reason='Neural inference above configured threshold; not a calibrated probability.'; method='neural'
        votes.append(dict(h,verdict=verdict,reason=reason,method=method,nli=p))
    decisive={v['verdict'] for v in votes if v['verdict']!='INSUFFICIENT'}
    if len(decisive)>1:return 'INSUFFICIENT','Conflicting evidence found; inspect source context.',votes
    if decisive:
        label=next(iter(decisive)); v=next(x for x in votes if x['verdict']==label); return label,v['reason'],[v]+[x for x in votes if x is not v]
    return 'INSUFFICIENT','No decisive evidence retrieved. This is not proof that the claim is false.',votes

def audit(manuscript,sources,neural=None,threshold=.80,mode='hybrid'):
    start=time.perf_counter(); claims,refs=parse_manuscript(manuscript['pages']); indices={int(n):Index(source_chunks(doc['pages']),neural) for n,doc in sources.items()}; rows=[]
    for c in claims:
        n=c['reference']; base=dict(c,bibliography=refs.get(n,''),source=sources.get(n,{}).get('name',''))
        if n not in indices: rows.append(dict(base,verdict='MISSING SOURCE',reason='No source PDF assigned to this reference. This does not establish that the publication is nonexistent.',evidence=[])); continue
        hits=indices[n].search(c['claim'],5,mode); verdict,reason,votes=verify(c['claim'],hits,neural,threshold)
        rows.append(dict(base,verdict=verdict,reason=reason,evidence=votes))
    return {'rows':rows,'references':{str(n):v for n,v in refs.items()},'counts':dict(Counter(r['verdict'] for r in rows)),'engine':'MiniLM + DeBERTa + rules' if neural else 'BM25 + character trigram cosine + rules','seconds':round(time.perf_counter()-start,3),'warnings':['Reference numbers are user-assigned; verify bibliographic identity.','Verdicts are review suggestions, not definitive factual judgments.','Numbered citations only; text extraction may lose layout or table context.']+(['No neural weights loaded; offline rules abstain on paraphrases.'] if not neural else [])}
