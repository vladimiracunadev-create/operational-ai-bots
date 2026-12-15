import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ubf.runtime import Runtime, load_bots

CONFIG=Path(__file__).resolve().parents[1]/'config'/'bots.json'
class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.now=1000.; self.rt=Runtime(self.tmp.name,CONFIG,lambda:self.now)
    def tearDown(self): self.rt.close(); self.tmp.cleanup()
    def test_causal_chain_and_artifacts(self):
        eid=self.rt.emit('order.created',{'status':'confirmed','order_id':'A-1'},event_id='order-1')
        self.assertEqual(self.rt.work(),2); tr=self.rt.trace(eid)
        self.assertEqual(len(tr['events']),2); self.assertEqual(tr['events'][1]['parent_id'],eid)
        self.assertEqual(json.loads(tr['events'][1]['payload'])['order_id'],'A-1'); self.assertEqual(len(tr['actions']),5); self.assertTrue(all(r['status']=='succeeded' for r in tr['runs']))
        self.assertEqual(len(list(self.rt.artifacts.glob('*.json'))),2)
    def test_dedup_and_filter(self):
        self.rt.emit('order.created',{'status':'pending'},event_id='a'); self.assertEqual(self.rt.work(),0)
        for _ in range(2): self.rt.emit('order.created',{'status':'confirmed'},event_id='b')
        self.assertEqual(self.rt.work(),2)
        with self.assertRaises(ValueError): self.rt.emit('order.created',{'status':'pending'},event_id='b')
    def test_manual_pause_and_cancel(self):
        eid=self.rt.manual('manual-report',{}); rid=self.rt.trace(eid)['runs'][0]['id']
        self.rt.control('manual-report',False); self.assertEqual(self.rt.work(),0)
        with self.assertRaises(ValueError): self.rt.manual('manual-report',{})
        self.rt.control('manual-report',True); self.rt.cancel(rid); self.assertEqual(self.rt.work(),0)
        self.assertEqual(self.rt.trace(eid)['runs'][0]['status'],'cancelled')
    def test_schedule_persist_and_coalesce(self):
        self.now+=185; self.assertEqual(self.rt.schedule(),1); self.assertEqual(self.rt.schedule(),0); self.assertEqual(self.rt.work(),1)
        self.rt.close(); self.rt=Runtime(self.tmp.name,CONFIG,lambda:self.now); self.assertEqual(self.rt.schedule(),0)
        self.now+=60; self.assertEqual(self.rt.schedule(),1)
    def test_inbox(self):
        (self.rt.inbox/'data.json').write_text('{"x": 1}'); (self.rt.inbox/'bad.json').write_text('no json')
        self.assertEqual(self.rt.scan_inbox(),1); self.assertEqual(self.rt.scan_inbox(),0); self.assertEqual(self.rt.work(),1)
        (self.rt.inbox/'data.json').write_text('{"x": 2}'); self.assertEqual(self.rt.scan_inbox(),1)
    def test_retry_and_resume_steps(self):
        eid=self.rt.emit('order.created',{'status':'confirmed'}); original=self.rt._action
        def fail(run,idx,a,event):
            if idx==1: raise OSError('simulado')
            return original(run,idx,a,event)
        with patch.object(self.rt,'_action',side_effect=fail): self.assertEqual(self.rt.work(),1)
        self.assertEqual(len(self.rt.trace(eid)['actions']),1); self.now+=5
        self.assertEqual(self.rt.work(),2); trace=self.rt.trace(eid)
        self.assertEqual(len(trace['actions']),5); self.assertEqual(trace['runs'][0]['attempts'],2)
    def test_lease_recovery(self):
        eid=self.rt.emit('order.created',{'status':'confirmed'}); self.rt._claim(); self.now+=61
        self.assertEqual(self.rt.work(),2); self.assertEqual(self.rt.trace(eid)['runs'][0]['attempts'],2)
    def test_validation(self):
        with self.assertRaises(ValueError): self.rt.emit('../bad',{})
        with self.assertRaises(ValueError): self.rt.emit('valid',[])
        with self.assertRaises(ValueError): self.rt.manual('order-capture',{})
    def test_disabled_capture_remains_audited(self):
        self.rt.control('order-capture',False); eid=self.rt.emit('order.created',{'status':'confirmed'})
        self.assertEqual(len(self.rt.trace(eid)['events']),1); self.assertEqual(self.rt.work(),0)
    def test_depth_limit(self):
        config=Path(self.tmp.name)/'loop.json'; config.write_text(json.dumps([{'id':'loop','triggers':[{'type':'event','event':'loop'}],'actions':[{'type':'emit','event':'loop'}]}])); self.rt.close(); self.rt=Runtime(self.tmp.name,config,lambda:self.now)
        eid=self.rt.emit('loop',{}); self.assertEqual(self.rt.work(),9); trace=self.rt.trace(eid); self.assertEqual(len(trace['events']),9); self.assertEqual(trace['runs'][-1]['status'],'failed')

if __name__=='__main__': unittest.main()
