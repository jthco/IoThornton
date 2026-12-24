"""Groupo 0.2: desktop Master, Govee bulbs and network slider sensors."""
import argparse
import colorsys
import http.server
import ipaddress
import json
import secrets
import re
import socket
import threading
import time
from pathlib import Path

GROUP = "239.255.255.250"
SCAN_PORT, RX_PORT, DEVICE_PORT = 4001, 4002, 4003
ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(24)

def packet(cmd, data):
    return json.dumps({"msg": {"cmd": cmd, "data": data}}, separators=(",", ":")).encode()

def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"

class World:
    def __init__(self, interface=None, simulate=False):
        self.lock = threading.RLock()
        self.devices = {}
        self.nodes = {}
        self.interface = interface
        self.simulate = simulate
        self.running = True
        self.chase = False
        self.speed = 35
        self.phase = 0
        self.sock = None
        self.last_scan = 0
        self.error = ""
        if simulate:
            for i in range(1, 9):
                self.devices[f"sim-{i}"] = {"id":f"sim-{i}","number":i,"model":"H6008 demo","ip":None,"on":False,"brightness":60,"color":"#ffc080","seen":time.time(),"status_seen":time.time(),"pending":False}
        else:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            try:
                self.sock.bind(("",RX_PORT))
                self.sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,1)
                iface=interface or "0.0.0.0"
                if interface:
                    self.sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,socket.inet_aton(interface))
                self.sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton(GROUP)+socket.inet_aton(iface))
                self.sock.settimeout(.5)
            except OSError:
                self.sock.close()
                raise
            threading.Thread(target=self.receive, daemon=True).start()
            self.scan()
        threading.Thread(target=self.background, daemon=True).start()

    def send(self, ip, cmd, data, port=DEVICE_PORT):
        if self.simulate:return
        self.sock.sendto(packet(cmd,data),(ip,port))

    def scan(self):
        with self.lock:
            self.last_scan=time.time()
        self.send(GROUP,"scan",{"account_topic":"reserve"},SCAN_PORT)

    def receive(self):
        while self.running:
            try:
                buf,addr=self.sock.recvfrom(8192)
                message=json.loads(buf)["msg"]
                if not isinstance(message,dict):continue
                cmd,data=message["cmd"],message.get("data",{})
                if not isinstance(data,dict):continue
                self.ingest(cmd,data,addr[0])
            except (socket.timeout,ValueError,KeyError,TypeError,UnicodeError):continue
            except OSError:
                if not self.running:break
                time.sleep(.5)

    def ingest(self,cmd,data,ip):
        with self.lock:
            if cmd=="scan":
                ident=data.get("device")
                if not isinstance(ident,str) or not ident:return
                old=self.devices.get(ident)
                if old is None:
                    old={"id":ident,"number":len(self.devices)+1,"on":None,"brightness":None,"color":None,"pending":False,"status_seen":None}
                    self.devices[ident]=old
                old.update(ip=ip,model=str(data.get("sku","Govee")),seen=time.time())
                self.send(ip,"devStatus",{})
            elif cmd=="devStatus":
                for d in self.devices.values():
                    if d["ip"]!=ip:continue
                    if data.get("onOff") in (0,1):d["on"]=bool(data["onOff"])
                    b=data.get("brightness")
                    if type(b) in (int,float) and 0<=b<=100:d["brightness"]=int(b)
                    c=data.get("color")
                    if isinstance(c,dict) and all(type(c.get(k)) is int and 0<=c[k]<=255 for k in "rgb"):
                        d["color"]="#%02x%02x%02x"%(c["r"],c["g"],c["b"])
                    d.update(seen=time.time(),status_seen=time.time(),pending=False)
                    break

    def snapshot(self):
        with self.lock:
            return {"version":"0.2","role":"master","simulation":self.simulate,"chase":self.chase,"speed":self.speed,"error":self.error,
                    "devices":[dict(d,online=self.simulate or time.time()-d["seen"]<90) for d in sorted(self.devices.values(),key=lambda x:x["number"])],
                    "nodes":[dict(n,values=list(n["values"]),bindings=list(n["bindings"]),online=time.time()-n["seen"]<35) for n in self.nodes.values()]}

    def action(self,action):
        kind=action.get("kind")
        with self.lock:
            if kind=="register":
                ident=action.get("node")
                role=action.get("role")
                if not isinstance(ident,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",ident):raise ValueError("Invalid node ID")
                if role not in ("master","controller","sliders","gyro"):raise ValueError("Invalid role")
                if ident not in self.nodes:
                    self.nodes[ident]={"id":ident,"number":len(self.nodes)+1,"role":role,"values":[0,0,0,0],"bindings":[None,None,None,None],"seen":time.time()}
                self.nodes[ident].update(role=role,seen=time.time())
                return
            if kind in ("slider","binding"):
                ident=action.get("node")
                channel=action.get("channel")
                if type(channel) is not int or not 0<=channel<4:raise ValueError("Invalid slider channel")
                n=self.nodes.get(ident) if isinstance(ident,str) else None
                if not n or n["role"]!="sliders":raise ValueError("Unknown slider node")
                value=action.get("value")
                if kind=="binding":
                    if value not in (None,"brightness","speed"):raise ValueError("Invalid binding")
                    n["bindings"][channel]=value
                else:
                    if type(value) is not int or not 0<=value<=100:raise ValueError("Slider values must be 0–100")
                    n["values"][channel]=value
                    n["seen"]=time.time()
                    binding=n["bindings"][channel]
                    if binding=="brightness":
                        for d in self.devices.values():self.apply(d,"brightness",max(1,value))
                    elif binding=="speed":self.speed=value
                return
            if kind=="scan":
                self.scan();return
            if kind=="speed":
                value=action.get("value")
                if type(value) is not int or not 0<=value<=100:raise ValueError("Speed must be 0–100")
                self.speed=value;return
            if kind=="chase":
                value=action.get("value")
                if type(value) is not bool:raise ValueError("Invalid chase state")
                self.chase=value
                if value:
                    for d in self.devices.values():self.apply(d,"on",True)
                return
            ident=action.get("id")
            if ident=="all":targets=list(self.devices.values())
            elif ident in self.devices:targets=[self.devices[ident]]
            else:raise ValueError("Unknown bulb")
            value=action.get("value")
            if kind=="on" and type(value) is not bool:raise ValueError("Invalid on/off value")
            if kind=="brightness" and (type(value) is not int or not 1<=value<=100):raise ValueError("Brightness must be 1–100")
            if kind=="color":
                if not isinstance(value,str) or len(value)!=7 or not value.startswith("#"):raise ValueError("Expected #RRGGBB")
                try:int(value[1:],16)
                except ValueError:raise ValueError("Invalid colour") from None
            if kind not in ("on","brightness","color"):raise ValueError("Unsupported command")
            if kind=="color" or (kind=="on" and not value):self.chase=False
            for d in targets:self.apply(d,kind,value)

    def apply(self,d,kind,value):
        if kind=="on":cmd,data="turn",{"value":int(value)}
        elif kind=="brightness":cmd,data="brightness",{"value":value}
        else:
            rgb={k:int(value[1+i*2:3+i*2],16) for i,k in enumerate("rgb")}
            cmd,data="colorwc",{"color":rgb,"colorTemInKelvin":0}
        self.send(d["ip"],cmd,data)
        d[kind]=value
        d["pending"]=not self.simulate

    def background(self):
        poll_at=0
        next_frame=0
        while self.running:
            try:
                now=time.time()
                with self.lock:
                    if now-self.last_scan>30 and not self.simulate:self.scan()
                    if now>=poll_at:
                        if not self.simulate:
                            for d in self.devices.values():self.send(d["ip"],"devStatus",{})
                        poll_at=now+2
                    if self.chase and now>=next_frame:
                        targets=list(sorted(self.devices.values(),key=lambda d:d["number"]))
                        for i,d in enumerate(targets):
                            hue=(self.phase/360+i/max(1,len(targets)))%1
                            r,g,b=colorsys.hsv_to_rgb(hue,1,1)
                            self.apply(d,"color","#%02x%02x%02x"%(round(r*255),round(g*255),round(b*255)))
                        self.phase=(self.phase+15)%360
                        next_frame=now+(.9-.008*self.speed)
                time.sleep(.05)
            except OSError as e:
                self.error=str(e);time.sleep(1)

    def close(self):
        self.running=False
        if self.sock:self.sock.close()

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def response(self,status,data,mime="application/json"):
        if mime=="application/json":data=json.dumps(data).encode()
        self.send_response(status);self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=="/":
            body=(ROOT/"index.html").read_text(encoding="utf-8").replace("__GROUPOTOKEN__",TOKEN)
            self.response(200,body.encode(),"text/html; charset=utf-8")
        elif self.path=="/api/world":self.response(200,self.server.world.snapshot())
        else:self.response(404,{"error":"Not found"})
    def do_POST(self):
        if self.path!="/api/action":self.response(404,{"error":"Not found"});return
        if self.headers.get("X-Groupo-Token")!=TOKEN or self.headers.get("Content-Type","").split(";")[0]!="application/json":
            self.response(403,{"error":"Invalid request token"});return
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=4096:raise ValueError("Invalid request size")
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError("Expected a JSON object")
            self.server.world.action(data)
            self.response(200,self.server.world.snapshot())
        except (ValueError,TypeError,KeyError,OSError) as e:self.response(400,{"error":str(e)})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate",action="store_true",help="Use eight virtual bulbs; no LAN discovery or control")
    parser.add_argument("--bind",default="0.0.0.0",help="HTTP bind address; use 127.0.0.1 for desktop only")
    parser.add_argument("--port",type=int,default=8081)
    parser.add_argument("--interface",help="Optional IPv4 address of the LAN adapter")
    args=parser.parse_args()
    if args.interface:ipaddress.IPv4Address(args.interface)
    try:world=World(args.interface,args.simulate)
    except OSError as e:raise SystemExit(f"Cannot open Govee UDP port 4002: {e}\nClose other LAN controllers and retry.")
    try:
        server=http.server.ThreadingHTTPServer((args.bind,args.port),Handler)
        server.world=world
        print(f"Groupo 0.2 — {'SIMULATION' if args.simulate else 'LAN CONTROL'}",flush=True)
        print(f"Desktop: http://localhost:{args.port}",flush=True)
        if args.bind!="127.0.0.1":print(f"Phone: http://{args.interface or lan_ip()}:{args.port} (trusted LAN only)",flush=True)
        print("Ctrl+C to stop.",flush=True)
        server.serve_forever()
    except KeyboardInterrupt:pass
    finally:world.close()
if __name__=="__main__":main()
