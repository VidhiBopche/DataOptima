import unittest
from src.collectors.actual_aws import collect
class Client:
    def get_paginator(self,name): return self
    def paginate(self,**kw): return [{'Contents':[{'Key':'folder/','Size':0},{'Key':'file','Size':1024}]}]
    def list_jobs(self,**kw): return {'JobNames':[]}
class Session:
    def client(self,*args,**kwargs): return Client()
class TestActual(unittest.TestCase):
    def test_snapshot(self):
        rows=collect(Session(),'demo','us-east-1'); self.assertEqual({r['kind']:r['value'] for r in rows},{'S3_OBJECT_COUNT':1,'S3_BYTES':1024,'GLUE_JOBS_SAMPLE':0}); self.assertTrue(all(r['source']=='AWS_ACTUAL' for r in rows))
if __name__=='__main__': unittest.main()
