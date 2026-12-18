"""Generate authored fixtures; not published papers or empirical research."""
from pathlib import Path
import fitz,json,base64
root=Path(__file__).parent/'examples'; root.mkdir(exist_ok=True)
def pdf(name,title,lines):
    path=root/name;d=fitz.open();p=d.new_page();p.insert_text((54,65),title,fontsize=17);y=100
    for line in lines:
        if not line:y+=17;continue
        import textwrap
        for l in textwrap.wrap(line,90):p.insert_text((54,y),l,fontsize=11);y+=17
        y+=9
    d.set_metadata({'title':title});d.save(path);d.close();return {'name':name,'data':base64.b64encode(path.read_bytes()).decode()}
a=pdf('source_1.pdf','Authored fixture: Latency experiment',['This document is an authored test fixture, not a real publication.','The proposed scheduler reduced inference latency by 20%.','The evaluation used 1,000 samples.','The scheduler can not reduce memory consumption.','The experiment used a single server.'])
b=pdf('source_2.pdf','Authored fixture: Retrieval experiment',['This document is an authored test fixture, not a real publication.','The retrieval model achieved an accuracy of 89%.','The retrieval model was evaluated on English documents.','The evaluation used a fixed set of queries.'])
m=pdf('manuscript.pdf','CitationGuard integration test manuscript',['The proposed scheduler reduced inference latency by 20% [1].','The evaluation used 10,000 samples [1].','The scheduler can reduce memory consumption [1].','The proposed scheduler improved energy efficiency [1].','The retrieval model achieved an accuracy of 98% [2].','The retrieval model was evaluated on English documents [2].','The architecture improves multilingual reasoning [3].','','References','[1] Authored fixture: Latency experiment.','[2] Authored fixture: Retrieval experiment.','[3] Unassigned example reference.'])
(root/'example.json').write_text(json.dumps({'manuscript':m,'sources':{'1':a,'2':b}}))
