"""Evaluate on SciFact dev JSONL. python benchmark.py /path/to/data [--neural] [--limit 50]."""
import argparse,json,time
from pathlib import Path
from collections import Counter
from engine import Index,verify
def read(p):return [json.loads(x) for x in p.read_text(encoding='utf8').splitlines() if x.strip()]
def run(path,neural=None,limit=None):
    corpus={int(x['doc_id']):x for x in read(path/'corpus.jsonl')};claims=read(path/'claims_dev.jsonl');claims=claims[:limit] if limit else claims
    scores={m:Counter() for m in ['bm25','similarity','hybrid']}; pairs=[];start=time.perf_counter();cache={}
    for item in claims:
        evid=item.get('evidence',{}); ids=set(map(int,item.get('cited_doc_ids',[])))|set(map(int,evid))
        for n in sorted(ids):
            if n not in corpus:continue
            sets=evid.get(str(n),[]);labels={x['label'] for x in sets};gold='SUPPORTED' if labels=={'SUPPORT'} else 'CONTRADICTED' if labels=={'CONTRADICT'} else 'INSUFFICIENT'
            if len(labels)>1:continue
            if n not in cache:cache[n]=Index([{'page':1,'text':s,'sentence':i} for i,s in enumerate(corpus[n]['abstract'])],neural)
            index=cache[n]; rationales=set(i for x in sets for i in x['sentences']); claim=item['claim']
            for mode in scores:
                hits=index.search(claim,5,mode)
                if rationales:
                    scores[mode]['gold_pairs']+=1;scores[mode]['hit@5']+=int(bool(rationales & {h['sentence'] for h in hits}));scores[mode]['recalled_sentences']+=len(rationales & {h['sentence'] for h in hits});scores[mode]['gold_sentences']+=len(rationales)
                if mode=='hybrid':
                    pred,_,_=verify(claim,hits,neural);pairs.append((gold,pred))
    labs=['SUPPORTED','CONTRADICTED','INSUFFICIENT'];matrix={g:{p:sum(a==g and b==p for a,b in pairs) for p in labs} for g in labs};f1={};precision={};recall={}
    for l in labs:
        tp=matrix[l][l];fp=sum(matrix[g][l] for g in labs if g!=l);fn=sum(matrix[l][p] for p in labs if p!=l);precision[l]=tp/max(1,tp+fp);recall[l]=tp/max(1,tp+fn);f1[l]=2*tp/max(1,2*tp+fp+fn)
    return {'benchmark':'SciFact dev, cited-document abstract retrieval, not full PDF audit','neural':bool(neural),'pairs':len(pairs),'retrieval':{m:{'evidence_hit_at_5':c['hit@5']/max(1,c['gold_pairs']),'sentence_recall_at_5':c['recalled_sentences']/max(1,c['gold_sentences']),'gold_pairs':c['gold_pairs']} for m,c in scores.items()},'accuracy':sum(a==b for a,b in pairs)/max(1,len(pairs)),'macro_f1':sum(f1.values())/3,'precision':precision,'recall':recall,'confusion':matrix,'seconds':round(time.perf_counter()-start,2)}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('--neural',action='store_true');p.add_argument('--limit',type=int);a=p.parse_args();n=None
    if a.neural:
        from neural import Neural
        n=Neural()
    r=run(a.data,n,a.limit);Path('benchmark_results.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
