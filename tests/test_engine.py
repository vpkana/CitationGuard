import json, unittest
from pathlib import Path
from engine import citation_ids,parse_manuscript,rule_verdict,audit,extract_pdf,Index
from server import decode
ROOT=Path(__file__).resolve().parents[1]
class EngineTests(unittest.TestCase):
    def test_ranges(self):self.assertEqual(citation_ids('x [1, 3–5] and [2]'),[1,2,3,4,5])
    def test_reference_exclusion(self):
        c,r=parse_manuscript(['The algorithm improves accuracy [1, 2].\nReferences\n[1] Alpha.\n[2] Beta.']);self.assertEqual(len(c),2);self.assertEqual(r[2],'Beta.')
    def test_decimal(self):self.assertEqual(rule_verdict('The model improves accuracy by 3.5%','The model improves accuracy by 35%')[0],'CONTRADICTED')
    def test_context_difference(self):self.assertEqual(rule_verdict('The model improves accuracy by 20%','The model reduces latency by 30%')[0],'INSUFFICIENT')
    def test_missing_pdf(self):self.assertRaises(ValueError,extract_pdf,b'not pdf')
    def test_example(self):
        j=json.loads((ROOT/'examples/example.json').read_text());r=audit(decode(j['manuscript']),{int(k):decode(v) for k,v in j['sources'].items()});self.assertEqual([x['verdict'] for x in r['rows']],['SUPPORTED','CONTRADICTED','CONTRADICTED','INSUFFICIENT','CONTRADICTED','SUPPORTED','MISSING SOURCE']);self.assertEqual(r['rows'][0]['evidence'][0]['page'],1)
    def test_retrieval(self):
        i=Index([{'text':'The patient recovered after therapy.','page':1},{'text':'The scheduler reduced latency.','page':2}]);self.assertEqual(i.search('The scheduler reduced latency',1)[0]['page'],2)
    def test_conflicting(self):
        r=audit({'pages':['The scheduler reduced latency by 20% [1].']},{1:{'pages':['The scheduler reduced latency by 20%. The scheduler reduced latency by 30%.'],'name':'test'}});self.assertEqual(r['rows'][0]['verdict'],'INSUFFICIENT')
if __name__=='__main__':unittest.main()
