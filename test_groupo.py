import json, threading, unittest, urllib.request, urllib.error
import groupo

class Integration(unittest.TestCase):
    def setUp(self):
        self.world=groupo.World(simulate=True)
        self.server=groupo.http.server.ThreadingHTTPServer(('127.0.0.1',0),groupo.Handler)
        self.server.world=self.world
        self.url=f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.world.close()
    def action(self,body,token=groupo.TOKEN):
        rq=urllib.request.Request(self.url+'/api/action',json.dumps(body).encode(),headers={'Content-Type':'application/json','X-Groupo-Token':token})
        with urllib.request.urlopen(rq) as r:return json.load(r)
    def test_world_and_html(self):
        with urllib.request.urlopen(self.url+'/api/world') as r:world=json.load(r)
        self.assertEqual(len(world['devices']),8)
        with urllib.request.urlopen(self.url+'/') as r:self.assertIn(groupo.TOKEN,r.read().decode())
        result=self.action({'kind':'on','id':'all','value':True})
        self.assertTrue(all(x['on'] for x in result['devices']))
        result=self.action({'kind':'color','id':'sim-2','value':'#ff0000'})
        self.assertEqual(result['devices'][1]['color'],'#ff0000')
        self.assertNotEqual(result['devices'][0]['color'],'#ff0000')
        result=self.action({'kind':'brightness','id':'all','value':42})
        self.assertTrue(all(x['brightness']==42 for x in result['devices']))
        result=self.action({'kind':'speed','value':75})
        self.assertEqual(result['speed'],75)
        result=self.action({'kind':'chase','value':True})
        self.assertTrue(result['chase'])
        result=self.action({'kind':'on','id':'all','value':False})
        self.assertFalse(result['chase'])
    def test_slider_world(self):
        node='phone-sliders'
        result=self.action({'kind':'register','node':node,'role':'sliders'})
        self.assertEqual(result['nodes'][0]['values'],[0,0,0,0])
        self.action({'kind':'register','node':'desktop-controller','role':'master'})
        result=self.action({'kind':'slider','node':node,'channel':0,'value':65})
        self.assertEqual(result['nodes'][0]['values'],[65,0,0,0])
        self.assertEqual(result['devices'][0]['brightness'],60)
        self.action({'kind':'binding','node':node,'channel':0,'value':'brightness'})
        result=self.action({'kind':'slider','node':node,'channel':0,'value':45})
        self.assertTrue(all(d['brightness']==45 for d in result['devices']))
        self.action({'kind':'binding','node':node,'channel':1,'value':'speed'})
        result=self.action({'kind':'slider','node':node,'channel':1,'value':80})
        self.assertEqual(result['speed'],80)
        self.assertFalse(result['chase'])
        with urllib.request.urlopen(self.url+'/api/world') as r:
            other_client=json.load(r)
        self.assertEqual(other_client['nodes'][0]['values'],[45,80,0,0])
        self.assertEqual(other_client['speed'],80)
        result=self.action({'kind':'register','node':node,'role':'sliders'})
        self.assertEqual(result['nodes'][0]['bindings'],['brightness','speed',None,None])
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.action({'kind':'slider','node':node,'channel':4,'value':99})
        self.assertEqual(e.exception.code,400)
    def test_invalid_actions(self):
        with self.assertRaises(urllib.error.HTTPError) as e:self.action({'kind':'brightness','id':'all','value':200})
        self.assertEqual(e.exception.code,400)
        with self.assertRaises(urllib.error.HTTPError) as e:self.action({'kind':'scan'},'wrong')
        self.assertEqual(e.exception.code,403)
    def test_protocol_samples(self):
        self.world.simulate=False
        sent=[]
        self.world.send=lambda ip,cmd,data,port=4003:sent.append((ip,cmd,data,port))
        self.world.ingest('scan',{'device':'aabbcc','sku':'H6008'},'192.168.0.20')
        self.assertIn(('192.168.0.20','devStatus',{},4003),sent)
        self.world.ingest('devStatus',{'onOff':1,'brightness':55,'color':{'r':3,'g':6,'b':9}},'192.168.0.20')
        self.assertEqual(self.world.devices['aabbcc']['color'],'#030609')
        self.world.action({'kind':'color','id':'aabbcc','value':'#102030'})
        self.assertIn(('192.168.0.20','colorwc',{'color':{'r':16,'g':32,'b':48},'colorTemInKelvin':0},4003),sent)
if __name__=='__main__':unittest.main()
