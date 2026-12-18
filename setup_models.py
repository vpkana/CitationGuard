"""Run once with internet access, after installing requirements-neural.txt."""
from neural import ROOT
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer, AutoModelForSequenceClassification
ROOT.mkdir(exist_ok=True)
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2',device='cpu').save(str(ROOT/'minilm'))
name='cross-encoder/nli-deberta-v3-small'
AutoTokenizer.from_pretrained(name).save_pretrained(ROOT/'deberta')
AutoModelForSequenceClassification.from_pretrained(name).save_pretrained(ROOT/'deberta')
from neural import Neural
n=Neural(); print(n.predict([('The trial enrolled 100 patients.','The trial enrolled 100 patients.')]))
print('Neural models installed. Restart server and select Neural mode.')
