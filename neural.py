"""Optional neural backend; no network access during auditing."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'models'
class Neural:
    def __init__(self):
        from sentence_transformers import SentenceTransformer
        from transformers import AutoTokenizer,AutoModelForSequenceClassification
        import torch
        self.torch=torch
        self.encoder=SentenceTransformer(str(ROOT/'minilm'),device='cpu',local_files_only=True)
        self.tokenizer=AutoTokenizer.from_pretrained(str(ROOT/'deberta'),local_files_only=True)
        self.model=AutoModelForSequenceClassification.from_pretrained(str(ROOT/'deberta'),local_files_only=True).eval()
    def embed(self,texts):return self.encoder.encode(texts,normalize_embeddings=True,show_progress_bar=False)
    def predict(self,pairs):
        out=[]
        for start in range(0,len(pairs),8):
            batch=pairs[start:start+8]; x=self.tokenizer([p[0] for p in batch],[p[1] for p in batch],padding=True,truncation=True,max_length=384,return_tensors='pt')
            with self.torch.inference_mode(): scores=self.torch.softmax(self.model(**x).logits,dim=-1).tolist()
            out.extend(dict(zip(['contradiction','entailment','neutral'],s)) for s in scores)
        return out
