import json, threading, unittest, urllib.request, urllib.error, tempfile, time
from pathlib import Path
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
    def test_gyro_world(self):
        node='gyro-phone'
        result=self.action({'kind':'register','node':node,'role':'gyro'})
        self.assertEqual(result['nodes'][0]['angles'],[0,0,0])
        self.action({'kind':'gyro_binding','node':node,'channel':0,'value':'speed'})
        self.action({'kind':'gyro_binding','node':node,'channel':2,'value':'brightness'})
        result=self.action({'kind':'gyro','node':node,'angles':[180,-90,45]})
        self.assertEqual(result['nodes'][0]['angles'],[180,-90,45])
        self.assertEqual(result['speed'],50)
        self.assertTrue(all(d['brightness']==75 for d in result['devices']))
        for bad in ([0,0,91],[0,0],['2',0,0],[0,float('nan'),0]):
            with self.assertRaises(urllib.error.HTTPError) as e:self.action({'kind':'gyro','node':node,'angles':bad})
            self.assertEqual(e.exception.code,400)
    def test_pages_pairing(self):
        origin=groupo.PAGES_ORIGIN
        def req(path='/api/world',method='GET',token=None,site=origin,body=None):
            headers={'Origin':site}
            if token:headers['X-Groupo-Token']=token
            if body:headers['Content-Type']='application/json'
            return urllib.request.urlopen(urllib.request.Request(self.url+path,method=method,headers=headers,data=json.dumps(body).encode() if body else None))
        with self.assertRaises(urllib.error.HTTPError) as e:req(token=groupo.TOKEN)
        self.assertEqual(e.exception.code,403)
        self.server.allow_pages=True
        with req(method='OPTIONS') as r:
            self.assertEqual(r.status,204)
            self.assertEqual(r.headers['Access-Control-Allow-Origin'],origin)
        with self.assertRaises(urllib.error.HTTPError) as e:req()
        self.assertEqual(e.exception.code,403)
        with req(token=groupo.TOKEN) as r:
            self.assertEqual(r.headers['Access-Control-Allow-Origin'],origin)
            data=json.load(r);self.assertEqual(data['version'],'0.5');self.assertTrue(data['pages_enabled'])
        with req('/api/action','POST',groupo.TOKEN,body={'kind':'register','node':'pages-phone','role':'gyro'}) as r:
            self.assertEqual(json.load(r)['nodes'][0]['role'],'gyro')
        with self.assertRaises(urllib.error.HTTPError) as e:req(token=groupo.TOKEN,site='https://evil.example')
        self.assertEqual(e.exception.code,403)
        with self.assertRaises(urllib.error.HTTPError) as e:req('/',token=groupo.TOKEN)
        self.assertEqual(e.exception.code,403)
    def test_stable_bulb_numbers(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"bulbs.json"
            registry=groupo.BulbRegistry(path)
            self.assertEqual([registry.number_for(i) for i in ("a","b","c")],[1,2,3])
            again=groupo.BulbRegistry(path)
            self.assertEqual([again.number_for(i) for i in ("c","a","b","d")],[3,1,2,4])
            self.assertEqual(json.loads(path.read_text())["numbers"],{"a":1,"b":2,"c":3,"d":4})
    def test_police_lights(self):
        self.assertEqual(groupo.police_timing(0),("fast",0.35))
        self.assertEqual(groupo.police_timing(4),("slow",0.85))
        self.assertEqual(groupo.police_timing(8),("fast",0.35))
        self.assertEqual([groupo.police_colour(n,0) for n in range(1,5)],["#ff0000","#0000ff","#ff0000","#0000ff"])
        self.assertEqual([groupo.police_colour(n,1) for n in range(1,5)],["#0000ff","#ff0000","#0000ff","#ff0000"])
        self.action({'kind':'chase','value':True})
        result=self.action({'kind':'police','value':True})
        self.assertTrue(result['police']);self.assertFalse(result['chase'])
        self.assertTrue(all(d['on'] for d in result['devices']))
        deadlines=time.monotonic()+1
        observed=set()
        while time.monotonic()<deadlines and len(observed)<2:
            world=self.world.snapshot()
            c=tuple(d['color'] for d in world['devices'])
            if c in (tuple(groupo.police_colour(n,phase) for n in range(1,9)) for phase in (0,1)):observed.add(c)
            time.sleep(.02)
        self.assertEqual(len(observed),2)
        result=self.action({'kind':'on','value':False,'id':'sim-3'})
        self.assertFalse(result['police']);self.assertFalse(result['devices'][2]['on'])
        self.action({'kind':'police','value':True})
        result=self.action({'kind':'chase','value':True})
        self.assertTrue(result['chase']);self.assertFalse(result['police'])
        self.action({'kind':'chase','value':False})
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
