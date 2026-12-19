"""NIGHTFALL — standalone Python voxel horror game.

Install (Python 3.10+; tested with Python 3.12):
    python -m pip install ursina==7.0.0
Run:
    python nightfall.py

WASD move | mouse look | Space jump | Shift sprint
1-5 select | left click mine/attack | right click place
E/I inventory | F flashlight | R ignite beacon | Esc pause/unlock
[ / ] brightness | M mute | F11 fullscreen

Inventory: click a material, then click a quick slot or press 1-5.
The game pauses while the inventory is open. Click Resume to relock.
128 x 128 map; village (-32,-5), deep lake (24,-20), lava (37,25).
Right-click an empty bucket to collect water/lava; right-click a full one to pour.
Water flows up to 7 blocks horizontally; lava up to 4, and both fall downward.
Water + lava creates obsidian (lava source) or stone (flow).
After 60 continuous seconds fully underwater: 10 damage/second for all creatures.
Lava: 25 damage immediately on contact and every 0.5 seconds.
Sword: 18 damage. Crossbow: 24 damage, unlimited bolts.
All creatures get knockback and a 0.5-second red hit tint. Monsters never teleport.

Saves: ~/Nightfall/nightfall_save.json (independent of the browser game).
All textures and sounds are generated locally. No asset downloads needed.
Original Dweller-inspired AI, not an official Minecraft mod or Java mod port.

Optional validation:
    python nightfall.py --self-test
    python nightfall.py --smoke-test
"""
from __future__ import annotations
import atexit
from collections import deque
import heapq
import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import sys
import tempfile
import wave

RADIUS, MAX_Y, CHUNK = 64, 26, 8
SAVE_FILE = Path.home() / 'Nightfall' / 'nightfall_save.json'
ITEMS = [(0,'Pickaxe'),(2,'Dirt'),(3,'Stone'),(6,'Planks'),(4,'Pine wood'),
         (10,'Torch'),(1,'Grass'),(5,'Leaves'),(7,'Stone brick'),(8,'Gravel'),
         (13,'Iron sword'),(14,'Crossbow'),(15,'Empty bucket'),(16,'Water bucket'),(17,'Lava bucket'),(18,'Obsidian')]
INITIAL = [None,64,64,64,32,20,0,0,0,0,None,None,3,0,0,16]
PALETTE = {1:(.31,.43,.24),2:(.40,.29,.19),3:(.48,.50,.51),4:(.36,.25,.15),
           5:(.19,.34,.24),6:(.56,.39,.23),7:(.30,.34,.36),8:(.57,.51,.39),9:(.14,.17,.19),18:(.13,.075,.20)}
FACES = [((1,0,0),((1,0,1),(1,0,0),(1,1,0),(1,1,1))),
         ((-1,0,0),((0,0,0),(0,0,1),(0,1,1),(0,1,0))),
         ((0,1,0),((0,1,1),(1,1,1),(1,1,0),(0,1,0))),
         ((0,-1,0),((0,0,0),(1,0,0),(1,0,1),(0,0,1))),
         ((0,0,1),((0,0,1),(1,0,1),(1,1,1),(0,1,1))),
         ((0,0,-1),((1,0,0),(0,0,0),(0,1,0),(1,1,0)))]

def clamp(v,lo,hi): return max(lo,min(hi,v))
def noise(x,z):
    n=math.sin(x*127.1+z*311.7)*43758.5453
    return n-math.floor(n)
def terrain_height(x,z):
    if abs(x)<10 and abs(z)<12: return 3
    return max(2,int(3.5+math.sin(x*.15)*1.9+math.sin(z*.13)*1.4+math.sin((x+z)*.22)*.7))
def distance(a,b): return math.sqrt(sum((a[i]-b[i])**2 for i in range(3)))

class Fluids:
    """Finite, source-fed cellular flow. Removing a source drains its downstream flow."""
    WATER, LAVA = 11, 12
    def __init__(self, world):
        self.world=world; self.cells={}; self.sources={}; self.queue=deque(); self.queued=set(); self.dirty=set()
    @staticmethod
    def adjacent(p):
        x,y,z=p
        return ((x+1,y,z),(x-1,y,z),(x,y,z+1),(x,y,z-1),(x,y+1,z),(x,y-1,z))
    def valid(self,p):return -RADIUS<=p[0]<RADIUS and 1<=p[1]<MAX_Y-1 and -RADIUS<=p[2]<RADIUS
    def enqueue(self,p):
        if self.valid(p) and p not in self.queued:self.queued.add(p);self.queue.append(p)
    def wake(self,p):
        self.enqueue(p)
        for q in self.adjacent(p):self.enqueue(q)
    def changed(self,p):
        self.dirty.add((p[0]//CHUNK,p[2]//CHUNK))
        for q in self.adjacent(p):self.dirty.add((q[0]//CHUNK,q[2]//CHUNK))
        self.wake(p)
    def source(self,p,kind):
        p=tuple(map(int,p))
        if not self.valid(p) or self.world.get(*p):return False
        other=self.cells.get(p)
        if other and other[0]!=kind:
            self.solidify(p,18 if other[0]==self.LAVA and p in self.sources else 3);return True
        self.sources[p]=kind;self.cells[p]=(kind,7 if kind==self.WATER else 4);self.changed(p);return True
    def collect(self,p):
        p=tuple(p);fluid=self.cells.pop(p,None)
        if fluid:self.sources.pop(p,None);self.changed(p);return fluid[0]
        return None
    def solidify(self,p,kind):
        self.sources.pop(p,None);self.cells.pop(p,None)
        self.world.put(*p,kind,record=True);self.changed(p)
    def step(self,budget=400):
        processed=0
        while self.queue and processed<budget:
            p=self.queue.popleft();self.queued.discard(p);processed+=1
            old=self.cells.get(p)
            if self.world.get(*p):
                if old:self.cells.pop(p,None);self.sources.pop(p,None);self.changed(p)
                continue
            if old and old[0]==self.LAVA and any(self.cells.get(q,(0,0))[0]==self.WATER for q in self.adjacent(p)):
                self.solidify(p,18 if p in self.sources else 3);continue
            if p in self.sources:new=(self.sources[p],7 if self.sources[p]==self.WATER else 4)
            else:
                above=self.cells.get((p[0],p[1]+1,p[2]));new=None
                if above:new=(above[0],7 if above[0]==self.WATER else 4)
                else:
                    for q in self.adjacent(p)[:4]:
                        f=self.cells.get(q)
                        if not f or f[1]<=1:continue
                        below=(q[0],q[1]-1,q[2]);supported=self.world.get(*below) or below in self.cells or q in self.sources
                        if not supported:continue
                        candidate=(f[0],f[1]-1)
                        if new and new[0]!=candidate[0]:
                            # Water/lava contact becomes a solid boundary.
                            self.solidify(p,3);new=None;break
                        if new is None or candidate[1]>new[1]:new=candidate
            if self.world.get(*p):continue
            if new!=old:
                if new:self.cells[p]=new
                else:self.cells.pop(p,None)
                self.changed(p)
        return processed
    def at(self,x,y,z):
        p=(math.floor(x),math.floor(y),math.floor(z));f=self.cells.get(p)
        if not f:return 0
        top=p[1]+f[1]/(7 if f[0]==self.WATER else 4)
        return f[0] if y<top-.005 else 0
    def full_water(self,p,height=1.75,radius=.27):
        samples=max(1,math.ceil(height/.3))
        return all(self.at(p[0]+dx,p[1]+.025+(height-.05)*i/samples,p[2]+dz)==self.WATER
                   for dx in (-radius,radius) for dz in (-radius,radius) for i in range(samples+1))
    def touching_lava(self,p,height=1.75,radius=.27):
        for x in range(math.floor(p[0]-radius),math.floor(p[0]+radius)+1):
            for z in range(math.floor(p[2]-radius),math.floor(p[2]+radius)+1):
                for y in range(math.floor(p[1]),math.floor(p[1]+height)+1):
                    f=self.cells.get((x,y,z))
                    if f and f[0]==self.LAVA and y+f[1]/4>p[1]+.01:return True
        return False


class World:
    def __init__(self):
        self.blocks={}; self.edits=[]; self.dirty=set(); self.torches=[]; self.beacons=[]
        self.fluids=Fluids(self); self.generate()
    def get(self,x,y,z): return self.blocks.get((int(x),int(y),int(z)),0)
    def put(self,x,y,z,kind,record=False):
        key=(int(x),int(y),int(z))
        if kind: self.blocks[key]=kind
        else: self.blocks.pop(key,None)
        if record:
            self.edits.append([*key,kind])
            if hasattr(self,'fluids'):self.fluids.wake(key)
            for dx,dz in ((0,0),(1,0),(-1,0),(0,1),(0,-1)):
                self.dirty.add(((key[0]+dx)//CHUNK,(key[2]+dz)//CHUNK))
    def generate(self):
        for x in range(-RADIUS,RADIUS):
            for z in range(-RADIUS,RADIUS):
                h=terrain_height(x,z)
                if (x+15)**2/40+(z+6)**2/70<1: h=1
                for y in range(h+1): self.put(x,y,z,9 if y==0 else 1 if y==h else 2 if y>=h-2 else 3)
                if abs(x)<2 and -2<=z<26: self.put(x,h,z,8)
        for x in range(-RADIUS+2,RADIUS-2):
            for z in range(-RADIUS+2,RADIUS-2):
                if noise(x,z)>.968 and math.hypot(x,z)>11 and abs(x)>4 and (x+15)**2/60+(z+6)**2/90>=1:
                    y=terrain_height(x,z)+1; h=5+int(noise(z,x)*4)
                    for k in range(h): self.put(x,y+k,z,4)
                    for k in range(2,h+3):
                        r=max(0,(h+2-k)//2)
                        for a in range(-r,r+1):
                            for b in range(-r,r+1):
                                if abs(a)+abs(b)<=r+1 and not self.get(x+a,y+k,z+b): self.put(x+a,y+k,z+b,5)
        for x in range(-5,4):
            for z in range(-10,-3):
                self.put(x,3,z,6)
                if x in (-5,3) or z in (-10,-4):
                    for y in range(4,8):
                        if z==-4 and x in (-1,0) and y<7: continue
                        if x in (-5,3) and z in (-8,-7) and y==6: continue
                        self.put(x,y,z,4 if x in (-5,3) and z in (-10,-4) else 6)
        for x in range(-6,5):
            for z in range(-11,-2):
                if not (x>1 and z<-8): self.put(x,8+(5-abs(x+1))//2,z,7)
        for y in range(8,13): self.put(-4,y,-9,7)
        for x,z in ((15,1),(-14,17),(5,-24)):
            y=terrain_height(x,z)+1
            self.beacons.append(dict(x=x,y=y,z=z,on=False))
            for a in range(-1,2):
                for b in range(-1,2): self.put(x+a,y,z+b,7)
            self.put(x,y+1,z,7); self.put(x,y+2,z,7)
        for n in range(8):
            x,z=11+n%3*3,-13-(n//3)*4; y=terrain_height(x,z)+1
            for a,b in ((0,0),(0,1),(-1,1),(1,1),(0,2)): self.put(x+a,y+b,z,3)
        self.torches=[[-2.5,5.8,-3.4],[2.4,5.8,-3.4]]
        self.add_village(); self.add_pools()
        for _ in range(80):
            if not self.fluids.queue:break
            self.fluids.step(600)
        self.dirty={(x//CHUNK,z//CHUNK) for x,_,z in self.blocks}
    def blocked(self,x,y,z,height=1.75,radius=.27):
        if abs(x)>RADIUS-.4 or abs(z)>RADIUS-.4 or y<0: return True
        for bx in range(math.floor(x-radius),math.floor(x+radius)+1):
            for bz in range(math.floor(z-radius),math.floor(z+radius)+1):
                for by in range(math.floor(y+.02),math.floor(y+height)+1):
                    if self.get(bx,by,bz): return True
        return False
    def floor_at(self,x,z,near_y,height=2.7):
        for y in range(round(near_y)+1,max(1,round(near_y)-3)-1,-1):
            if self.get(math.floor(x),y-1,math.floor(z)) and not self.blocked(x,y,z,height): return y
        return None
    def clear_line(self,a,b):
        steps=max(1,math.ceil(distance(a,b)/.18))
        for i in range(1,steps):
            p=[math.floor(a[j]+(b[j]-a[j])*i/steps) for j in range(3)]
            if self.get(*p): return False
        return True
    def ray(self,eye,direction,reach=5.5,liquids=False):
        previous=None
        for i in range(1,int(reach/.035)):
            p=tuple(math.floor(eye[j]+direction[j]*i*.035) for j in range(3))
            if self.get(*p) or (liquids and p in self.fluids.cells): return p,previous,i*.035
            previous=p
        return None
    def protected(self,p):
        return p[1]==0 or any(abs(p[0]-b['x'])<=1 and abs(p[2]-b['z'])<=1 and b['y']<=p[1]<=b['y']+2 for b in self.beacons)
    def lights(self):
        return [(*p,3.4) for p in self.torches]+[(b['x']+.5,b['y']+3.5,b['z']+.5,5) for b in self.beacons if b['on']]
    def safe(self,p):
        return any(math.hypot(p[0]-l[0],p[2]-l[2])<l[3] and abs(p[1]-l[1])<5 and
                   self.clear_line((p[0],p[1]+1.5,p[2]),l[:3]) for l in self.lights())

    def spawn_point(self,x,z,height=1.75):
        for radius in range(9):
            for dx,dz in ((radius,0),(-radius,0),(0,radius),(0,-radius)):
                xx,zz=math.floor(x+dx)+.5,math.floor(z+dz)+.5
                for y in range(MAX_Y-3,0,-1):
                    if self.get(math.floor(xx),y-1,math.floor(zz)) and not self.blocked(xx,y,zz,height):return [xx,float(y),zz]
        return [.5,4.,9.5]
    def add_village(self):
        # A flat, walkable village west of the original cabin.
        self.village=(-32,-5)
        for x in range(-48,-16):
            for z in range(-23,14):
                for y in range(4,MAX_Y):self.put(x,y,z,0)
                for y in range(4):self.put(x,y,z,9 if y==0 else 1 if y==3 else 2)
                if abs(x+32)<=1 or abs(z+5)<=1:self.put(x,3,z,8)
        self.houses=[]
        for hx,hz in ((-44,-18),(-27,-18),(-44,3),(-27,3)):
            self.houses.append((hx,hz))
            for x in range(hx,hx+7):
                for z in range(hz,hz+7):
                    self.put(x,3,z,6)
                    if x in (hx,hx+6) or z in (hz,hz+6):
                        for y in range(4,8):
                            if z==hz+6 and x in (hx+3,hx+4) and y<7:continue
                            if x in (hx,hx+6) and z in (hz+2,hz+3) and y==6:continue
                            self.put(x,y,z,4 if x in (hx,hx+6) and z in (hz,hz+6) else 6)
                    self.put(x,8,z,7)
            for x in range(hx-1,hx+8):
                for z in range(hz-1,hz+8):self.put(x,9 if abs(x-hx-3)<2 else 8,z,7)
            self.torches.append([hx+2.5,5.8,hz+6.6])
        # Open central well: water can be collected with a bucket.
        for x in range(-34,-29):
            for z in range(-7,-2):
                edge=x in (-34,-30) or z in (-7,-3)
                for y in range(1,5):self.put(x,y,z,7 if edge else 0)
                if not edge:self.put(x,0,z,9);self.fluids.source((x,3,z),11)
        for x,z in ((-32,-17),(-32,7),(-44,-5),(-20,-5)):
            self.put(x,4,z,4);self.put(x,5,z,4);self.torches.append([x+.5,6.2,z+.5])
        self.villager_spawns=[(-37,-5),(-27,-5),(-32,-12),(-32,3),(-39,-3),(-25,-3)]
        self.golem_spawns=[(-32,-10),(-32,1)]
    def add_pools(self):
        # Shallow original pond, plus a deep swimming lake and a lava basin.
        for x in range(-22,-8):
            for z in range(-15,4):
                if (x+15)**2/40+(z+6)**2/70<1:self.fluids.source((x,2,z),11)
        for cx,cz,r,top,kind in ((24,-20,6,4,11),(37,25,4,3,12)):
            for x in range(cx-r-1,cx+r+2):
                for z in range(cz-r-1,cz+r+2):
                    inside=(x-cx)**2+(z-cz)**2<=r*r
                    ring=(x-cx)**2+(z-cz)**2<=(r+1.5)**2
                    if not ring:continue
                    for y in range(2,MAX_Y):self.put(x,y,z,0)
                    self.put(x,1,z,3)
                    if inside:self.fluids.source((x,top,z),kind)
                    else:
                        for y in range(2,top+1):self.put(x,y,z,3)


class Body:
    """Shared continuous movement, hit feedback, and liquid hazards for every creature."""
    def __init__(self,world,pos,hp,height=1.9,radius=.28):
        self.world=world;self.pos=list(pos);self.home=list(pos);self.hp=float(hp);self.max_hp=float(hp)
        self.height=height;self.radius=radius;self.path=[];self.repath=0.;self.knock=[0.,0.]
        self.hit_flash=0.;self.underwater=0.;self.lava_cooldown=0.;self.drown_cooldown=0.;self.dead_time=0.
        self.facing=0.;self.vy=0.;self.last_attacker=None;self.attack_cooldown=0.;self.visible=True
    @property
    def alive(self):return self.hp>0
    def damage(self,amount,source=None,force=5.):
        if not self.alive:return
        self.hp=max(0,self.hp-amount);self.hit_flash=.5
        if source is not None:
            self.last_attacker=list(source);dx,dz=self.pos[0]-source[0],self.pos[2]-source[2];length=math.hypot(dx,dz) or 1
            self.knock=[dx/length*force,dz/length*force]
        if self.hp<=0:self.path=[]
    def hazards(self,dt):
        self.hit_flash=max(0,self.hit_flash-dt);self.attack_cooldown=max(0,self.attack_cooldown-dt)
        if not self.alive:self.dead_time+=dt;return
        self.lava_cooldown=max(0,self.lava_cooldown-dt);self.drown_cooldown=max(0,self.drown_cooldown-dt)
        liquid=self.world.fluids
        if liquid.full_water(self.pos,self.height,self.radius):self.underwater+=dt
        else:self.underwater=0.;self.drown_cooldown=0.
        if self.underwater>=60 and self.drown_cooldown<=0:self.damage(10);self.drown_cooldown=1.
        if liquid.touching_lava(self.pos,self.height,self.radius) and self.lava_cooldown<=0:self.damage(25);self.lava_cooldown=.5
        dx,dz=self.knock[0]*dt,self.knock[1]*dt
        for axis,delta in ((0,dx),(2,dz)):
            steps=max(1,math.ceil(abs(delta)/.1))
            for _ in range(steps):
                p=self.pos[:];p[axis]+=delta/steps
                if self.world.blocked(*p,self.height,self.radius):break
                self.pos=p
        damping=math.exp(-7*dt);self.knock=[v*damping for v in self.knock]
        wet=liquid.at(self.pos[0],self.pos[1]+.6,self.pos[2])==11
        self.vy=max(-2 if wet else -14,self.vy-(5 if wet else 20)*dt)
        steps=max(1,math.ceil(abs(self.vy*dt)/.1))
        for _ in range(steps):
            y=self.pos[1]+self.vy*dt/steps
            if self.world.blocked(self.pos[0],y,self.pos[2],self.height,self.radius):self.vy=0.;break
            self.pos[1]=y
    def route(self,target):
        start=(math.floor(self.pos[0]),round(self.pos[1]),math.floor(self.pos[2]))
        def heuristic(n):return math.hypot(n[0]+.5-target[0],n[2]+.5-target[2])
        queue=[(heuristic(start),0.,start)];costs={start:0.};parents={};best=start;count=0
        while queue and count<380:
            _,cost,n=heapq.heappop(queue);count+=1
            if cost>costs[n]:continue
            if heuristic(n)<heuristic(best):best=n
            if heuristic(n)<.8:best=n;break
            for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
                x,z=n[0]+dx,n[2]+dz;y=self.world.floor_at(x+.5,z+.5,n[1],self.height)
                if y is None:continue
                other=(x,y,z);fluid=self.world.fluids.at(x+.5,y+.05,z+.5)
                danger=35 if fluid==12 else 2 if fluid==11 else 0
                new=cost+1+abs(y-n[1])*.4+danger
                if new>=costs.get(other,math.inf):continue
                costs[other]=new;parents[other]=n;heapq.heappush(queue,(new+heuristic(other),new,other))
        path=[]
        while best in parents:path.append((best[0]+.5,best[1],best[2]+.5));best=parents[best]
        self.path=path[::-1]
    def walk(self,target,speed,dt):
        if not self.alive or math.hypot(*self.knock)>.5:return
        self.repath-=dt
        if self.repath<=0:self.route(target);self.repath=1.1
        if not self.path:return
        n=self.path[0];dx,dz=n[0]-self.pos[0],n[2]-self.pos[2];dist=math.hypot(dx,dz)
        if dist<.08:self.path.pop(0);return
        speed*=.60 if self.world.fluids.at(self.pos[0],self.pos[1]+.2,self.pos[2])==11 else 1
        step=min(dist,speed*dt);x,z=self.pos[0]+dx/dist*step,self.pos[2]+dz/dist*step
        y=self.world.floor_at(x,z,max(self.pos[1],n[1]),self.height)
        if y is None:self.repath=0.;return
        self.facing=math.degrees(math.atan2(dx,dz))
        if y>self.pos[1]+.05:
            raised=min(float(y),self.pos[1]+6*dt)
            if not self.world.blocked(self.pos[0],raised,self.pos[2],self.height,self.radius):self.pos[1]=raised;self.vy=0.
            if self.pos[1]<y-.02:return
        if self.world.blocked(x,self.pos[1],z,self.height,self.radius):self.repath=0.;return
        self.pos[0]=x;self.pos[2]=z

class Stalker(Body):
    """No teleport/spawn loop: the monster always walks from its current location."""
    def __init__(self,world,cue=lambda *args:None,pos=None):
        super().__init__(world,pos or world.spawn_point(18,20,2.7),60,2.7)
        self.cue=cue;self.kind='dweller';self.state='roam';self.wait=12.;self.timer=0.;self.stun=0.
        self.stare=0.;self.lit=0.;self.lost=0.;self.hits=0;self.noise=None;self.last_seen=None
        self.intensity=0.;self.beat=0.;self.patrol=list(self.home);self.calm=0.;self.patrol_number=0
    def transition(self,state):
        self.state=state;self.timer=0.;self.stare=0.;self.path=[];self.repath=0.
        if state=='chase':self.cue('roar','The Dweller is chasing! Find light or an iron golem.')
        if state=='retreat':
            self.calm=10.;self.cue('hiss','It is retreating on foot. Keep your distance.')
            p=self.last_seen or self.last_attacker or self.home;dx,dz=self.pos[0]-p[0],self.pos[2]-p[2];l=math.hypot(dx,dz) or 1
            self.patrol=[clamp(self.pos[0]+dx/l*12,-RADIUS+2,RADIUS-2),self.pos[1],clamp(self.pos[2]+dz/l*12,-RADIUS+2,RADIUS-2)]
    def hear(self,p,strength):self.noise=[list(p),strength,5.]
    def damage(self,amount,source=None,force=5.):
        super().damage(amount,source,force);self.hits+=1;self.stun=.4
        if not self.alive:self.state='dead';self.intensity=0.;return
        if source is not None:self.last_seen=list(source);self.transition('retreat' if self.hits>=2 else 'chase')
    def hit(self):self.damage(6)
    def update(self,dt,p,d,flashlight,won,hurt):
        self.hazards(dt)
        if not self.alive:return
        self.timer+=dt;self.wait=max(0,self.wait-dt);self.stun=max(0,self.stun-dt);self.calm=max(0,self.calm-dt)
        if self.noise:
            self.noise[2]-=dt
            if self.noise[2]<=0:self.noise=None
        eye=(p[0],p[1]+1.62,p[2]);head=(self.pos[0],self.pos[1]+2.45,self.pos[2])
        dist=math.hypot(p[0]-self.pos[0],p[2]-self.pos[2]);v=[head[i]-eye[i] for i in range(3)];length=distance(head,eye) or 1
        visible=self.world.clear_line(eye,head);watched=visible and sum(v[i]*d[i] for i in range(3))/length>.84
        self.stare=max(0,self.stare+dt*(1 if watched else -1));lit=watched and flashlight and dist<11
        self.lit=max(0,self.lit+dt*(1 if lit else -1.5));safe=self.world.safe(p)
        self.intensity=0 if won else max(.45,1-dist/24) if self.state=='chase' else .3 if watched and dist<24 else 0
        self.beat-=dt
        if self.beat<=0 and dist<18 and not won:self.cue('heartbeat' if self.state=='chase' else 'step','');self.beat=.85 if self.state=='chase' else 4.
        if self.state!='retreat' and (self.lit>1.35 or (safe and dist<9) or self.world.safe(self.pos)):
            self.last_seen=list(p);self.transition('retreat')
        if won and self.state not in ('roam','retreat'):self.transition('roam')
        heard=self.noise is not None and distance(self.pos,self.noise[0])<self.noise[1]
        if self.state=='roam':
            if not won and self.wait<=0 and self.calm<=0 and ((visible and dist<23) or heard):self.transition('watch');self.cue('whisper','There is something moving between the trees.')
            elif self.timer>6 or distance(self.pos,self.patrol)<1:
                self.patrol_number+=1;a=self.patrol_number*2.4
                self.patrol=[clamp(self.home[0]+math.sin(a)*9,-60,60),self.pos[1],clamp(self.home[2]+math.cos(a)*9,-60,60)];self.timer=0
            self.walk(self.patrol,1.1,dt)
        elif self.state=='watch':
            self.facing=math.degrees(math.atan2(p[0]-self.pos[0],p[2]-self.pos[2]))
            if self.timer>3.5:self.transition('stalk')
        elif self.state=='stalk':
            if not safe and ((visible and dist<5) or self.stare>2.5 or (heard and dist<12)):self.last_seen=list(p);self.transition('chase')
            elif not watched and self.stun<=0:
                target=p if visible else self.noise[0] if heard else self.last_seen
                if target is not None:self.walk(target,1.7,dt)
            if self.timer>30 and dist>22:self.transition('roam')
        elif self.state=='chase':
            if visible:self.last_seen=list(p);self.lost=0
            else:self.lost+=dt
            if self.stun<=0:self.walk(self.last_seen or p,4.2,dt)
            if dist<1.25 and abs(p[1]-self.pos[1])<1.3 and not safe and self.stun<=0 and self.attack_cooldown<=0 and self.world.clear_line(eye,(self.pos[0],self.pos[1]+1.6,self.pos[2])):
                hurt(18);self.attack_cooldown=1.1
            if self.lost>7 or self.timer>22:self.transition('retreat')
        elif self.state=='retreat':
            self.walk(self.patrol,4.8,dt)
            if self.timer>9:self.transition('roam');self.lit=0.;self.hits=0

class Villager(Body):
    def __init__(self,world,pos,number=0):
        super().__init__(world,pos,30,1.9);self.kind='villager';self.number=number;self.target=list(pos);self.wait=number*.7;self.age=0.
    def update(self,dt,enemies,player):
        self.hazards(dt)
        if not self.alive:return
        self.wait-=dt;self.age+=dt
        threats=[e for e in enemies if e.alive and distance(e.pos,self.pos)<11]
        source=min(threats,key=lambda e:distance(e.pos,self.pos)).pos if threats else self.last_attacker if self.hit_flash>0 else None
        if source:
            dx,dz=self.pos[0]-source[0],self.pos[2]-source[2];l=math.hypot(dx,dz) or 1
            self.target=[clamp(self.pos[0]+dx/l*7,-60,60),self.pos[1],clamp(self.pos[2]+dz/l*7,-60,60)];self.wait=2.;self.walk(self.target,2.4,dt)
        elif self.wait<=0:
            if distance(self.pos,self.target)<.9 or self.wait<-9:
                a=self.age*.7+self.number*2.3;self.target=[self.home[0]+math.sin(a)*6,self.home[1],self.home[2]+math.cos(a)*6];self.wait=1.5
            else:self.walk(self.target,1.15,dt)

class Golem(Body):
    def __init__(self,world,pos):super().__init__(world,pos,160,2.8,.40);self.kind='golem'
    def update(self,dt,enemies,villagers,player):
        self.hazards(dt)
        if not self.alive:return
        candidates=[e for e in enemies if e.alive and distance(e.pos,self.pos)<19 and
                    (distance(e.pos,player)<16 or any(v.alive and distance(e.pos,v.pos)<15 for v in villagers) or distance(e.pos,self.home)<16)]
        if candidates:
            enemy=min(candidates,key=lambda e:distance(e.pos,self.pos));self.walk(enemy.pos,2.7,dt)
            if distance(self.pos,enemy.pos)<2.6 and self.attack_cooldown<=0 and self.world.clear_line((self.pos[0],self.pos[1]+1.8,self.pos[2]),(enemy.pos[0],enemy.pos[1]+1.7,enemy.pos[2])):
                enemy.damage(24,self.pos,9.);self.attack_cooldown=1.1
        elif distance(self.pos,self.home)>2:self.walk(self.home,1.3,dt)


def self_test():
    world=World()
    assert RADIUS==64 and len(world.villager_spawns)==6 and len(world.golem_spawns)==2
    assert not world.blocked(.5,4,9.5) and world.blocked(.5,3.9,9.5)
    assert world.ray((.5,5.62,9.5),(0,-1,0))[0]==(0,3,9)
    def flat_world():
        w=World.__new__(World)
        w.blocks={(x,0,z):3 for x in range(-20,21) for z in range(-20,21)}
        w.edits=[];w.dirty=set();w.torches=[];w.beacons=[];w.fluids=Fluids(w)
        return w
    w=flat_world();f=w.fluids
    assert f.source((0,3,0),11)
    for _ in range(30):f.step(2000)
    assert f.at(.5,1.5,.5)==11 and any(p[0]>1 for p in f.cells)
    assert f.collect((0,3,0))==11
    for _ in range(50):f.step(2000)
    assert not f.cells, 'Flow must drain when its source is collected'
    f.source((0,1,0),12);f.source((1,1,0),11);f.step(2000)
    assert w.get(0,1,0)==18
    w=flat_world()
    for x in range(-2,3):
        for z in range(-2,3):
            for y in range(1,5):w.fluids.cells[x,y,z]=(11,7)
    b=Body(w,(.5,1,.5),100)
    for _ in range(590):b.hazards(.1)
    assert b.hp==100 and b.underwater>58
    for _ in range(12):b.hazards(.1)
    assert b.hp==90
    w.fluids.cells.clear();b.hazards(.1);assert b.underwater==0
    w.fluids.cells[0,1,0]=(12,4);b.hazards(.01);assert b.hp==65
    w=flat_world();b=Body(w,(.5,1,.5),100)
    b.damage(18,(-1,1,.5));assert b.hit_flash==.5
    for _ in range(51):b.hazards(.01)
    assert b.pos[0]>.5 and b.hit_flash==0 and b.hp==82
    for x in range(-2,3):
        for y in range(1,5):w.blocks[x,y,4]=3
    ai=Stalker(w,pos=(.5,1,8.5));ai.route((.5,1,.5))
    assert ai.path and any(abs(math.floor(n[0]))>=3 for n in ai.path)
    assert all(not w.blocked(*n,2.7) for n in ai.path)
    w=flat_world();ai=Stalker(w,pos=(.5,1,8.5));ai.state='chase'
    for _ in range(400):
        previous=ai.pos[:];ai.update(.025,(.5,1,.5),(0,0,1),False,False,lambda n:None)
        assert distance(previous,ai.pos)<.2 and ai.visible, 'Monster moved discontinuously'
    golem=Golem(w,(2.5,1,2.5));enemy=Stalker(w,pos=(3.5,1,2.5))
    golem.update(.025,[enemy],[],(.5,1,.5))
    assert enemy.hp==36 and enemy.hit_flash==.5 and math.hypot(*enemy.knock)>0
    villager=Villager(w,(-5.5,1,-5.5));start=villager.pos[:]
    for _ in range(200):villager.update(.05,[],(.5,1,.5))
    assert distance(start,villager.pos)>.5
    print('PASS: large world, village, collision, fluid flow/drain/mixing, 60-second drowning, immediate lava damage, knockback, hit flash, navigation, continuous monsters, golem defense, villager wandering.')

if '--self-test' in sys.argv:
    self_test(); sys.exit(0)

try:
    from ursina import (Ursina,Entity,Mesh,Texture,Shader,Text,Button,Slider,Vec2,Vec3,Vec4,
                        color,camera,mouse,held_keys,time,window,application,scene,destroy,Audio,DirectionalLight)
    from panda3d.core import PNMImage,SamplerState,loadPrcFileData,Filename
except ImportError:
    raise SystemExit('Install the engine first:\n  python -m pip install ursina==7.0.0')

SMOKE='--smoke-test' in sys.argv
if SMOKE:
    loadPrcFileData('', 'window-type offscreen\nload-display p3headlessgl\naudio-library-name null\nsync-video false')
else:
    loadPrcFileData('', 'sync-video true\nframebuffer-multisample 1\nmultisamples 2')

# Native GLSL lighting: shadow-mapped moon, flashlight cone, eight warm lights, distance fog.
LIGHT_STRUCT='''uniform struct {vec4 position;vec3 color;vec3 attenuation;vec3 spotDirection;
float spotCosCutoff;float spotExponent;sampler2DShadow shadowMap;mat4 shadowViewMatrix;} p3d_LightSource[1];'''
VERTEX='''#version 150
'''+LIGHT_STRUCT+'''
uniform mat4 p3d_ModelViewProjectionMatrix,p3d_ModelMatrix,p3d_ModelViewMatrix;
in vec4 p3d_Vertex,p3d_Color;in vec3 p3d_Normal;in vec2 p3d_MultiTexCoord0;
out vec3 pos,nor;out vec4 vc,shadow_pos;out vec2 uv;
void main(){gl_Position=p3d_ModelViewProjectionMatrix*p3d_Vertex;
pos=(p3d_ModelMatrix*p3d_Vertex).xyz;nor=normalize(mat3(p3d_ModelMatrix)*p3d_Normal);
vc=p3d_Color;uv=p3d_MultiTexCoord0;shadow_pos=p3d_LightSource[0].shadowViewMatrix*p3d_ModelViewMatrix*p3d_Vertex;}'''
FRAGMENT='''#version 150
'''+LIGHT_STRUCT+'''
uniform sampler2D p3d_Texture0;uniform vec4 p3d_ColorScale;
uniform vec3 eye,aim;uniform float lamp,brightness,dawn,clock_time,fluid_surface;
uniform vec4 torch0,torch1,torch2,torch3,torch4,torch5,torch6,torch7;
in vec3 pos,nor;in vec4 vc,shadow_pos;in vec2 uv;out vec4 p3d_FragColor;
void main(){vec3 n=normalize(nor),v=normalize(eye-pos),moon=normalize(vec3(-.5,.9,-.25));
float dist=distance(eye,pos),shade=0.;vec4 sc=shadow_pos;sc.z-=.001;
for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){
vec4 q=sc;q.xy+=vec2(float(x),float(y))/2048.*sc.w;shade+=textureProj(p3d_LightSource[0].shadowMap,q);}
shade=shade/9.;vec3 lighting=vec3(.24,.29,.32)+vec3(.4,.53,.7)*max(0.,dot(n,moon))*(.2+.8*shade);
float cone=smoothstep(.82,.977,dot(normalize(pos-eye),aim));
lighting+=vec3(1.,.9,.67)*lamp*cone*min(3.,22./(dist*dist+.8))*(.2+.8*max(0.,dot(n,v)));
vec4 torches[8]=vec4[8](torch0,torch1,torch2,torch3,torch4,torch5,torch6,torch7);
for(int i=0;i<8;i++){vec3 l=torches[i].xyz-pos;float d=length(l);
lighting+=vec3(1.,.47,.12)*torches[i].w*7./(d*d+1.)*max(.15,dot(n,normalize(l)))*(1.+.05*sin(clock_time*6.+float(i)));}
lighting+=dawn*vec3(.65,.48,.28);vec4 base=texture(p3d_Texture0,uv)*vc*p3d_ColorScale;
vec3 c=base.rgb*lighting;
if(fluid_surface>.5){float ripple=sin(pos.x*3.+clock_time*2.)*cos(pos.z*2.5+clock_time*1.5);
if(base.r>base.b*2.)c=base.rgb*(1.5+.15*ripple);
else{vec3 wn=normalize(n+vec3(ripple*.09,0.,ripple*.06));c+=vec3(.25,.34,.38)*pow(max(0.,dot(reflect(-moon,wn),v)),48.);}}
float fog=1.-exp(-dist*dist*.00065);
c=mix(c,mix(vec3(.055,.095,.12),vec3(.25,.30,.29),dawn),fog);c*=brightness;
c=c/(c+vec3(.65));c=pow(max(c,vec3(0.)),vec3(.82));p3d_FragColor=vec4(c,base.a);
}'''

class Nightfall:
    def __init__(self):
        self.world=World(); self.create_actors()
        self.counts=INITIAL[:]; self.slots=[0,10,11,12,3]; self.selected=0; self.pending=None
        self.mode='menu'; self.hp=100.; self.stamina=100.; self.vy=0.; self.grounded=False
        self.cooldown=0.; self.damage_cooldown=0.; self.elapsed=0.; self.save_timer=0.; self.toast_timer=0.
        self.flashlight=True; self.brightness=1.25; self.won=False; self.dawn=0.; self.muted=False; self.footstep=0.
        self.chunks={}; self.fluid_meshes={}; self.bolts=[]; self.fluid_timer=0.; self.underwater=0.; self.lava_timer=0.; self.drown_timer=0.; self.decorations=[]; self.beacon_models=[]; self.sounds={}
        self.root=Entity(); self.player=Entity(position=(.5,4,9.5),rotation_y=180)
        camera.parent=self.player; camera.position=(0,1.62,0); camera.rotation=(0,0,0); camera.fov=82; camera.clip_plane_far=160
        self.shader=Shader(language=Shader.GLSL,vertex=VERTEX,fragment=FRAGMENT,default_input={'fluid_surface':0.})
        self.texture=self.make_texture(); self.load_game(); self.build_dirty(); self.build_decor(); self.build_fluid_meshes(); self.build_dweller()
        self.moon=DirectionalLight(shadows=False); self.moon.look_at(Vec3(.5,-.9,.25)); self.moon.color=color.rgb32(190,210,240)
        self.moon.shadow_map_resolution=Vec2(2048,2048); self.moon.shadows=True; self.moon.update_bounds(self.root)
        self.make_sounds(); self.build_ui(); self.set_mode('menu'); self.update_shader()
        if not SMOKE: window.title='NIGHTFALL | Voxel Horror Survival'; window.color=color.rgb32(30,43,49)
    def make_texture(self):
        from PIL import Image
        image=Image.new('RGBA',(16,16))
        for x in range(16):
            for y in range(16):
                v=int((.76+noise(x,y)*.24)*255); image.putpixel((x,y),(v,v,v,255))
        tex=Texture(image); tex.filtering=None; return tex
    def lit_box(self,parent,pos,scale,rgb):
        return Entity(parent=parent,model='cube',position=pos,scale=scale,color=color.rgb32(*(int(v*255) for v in rgb)),texture=self.texture,shader=self.shader)
    def build_dirty(self):
        for cx,cz in list(self.world.dirty):
            vertices=[]; normals=[]; uvs=[]; colors=[]
            for x in range(cx*CHUNK,(cx+1)*CHUNK):
                for z in range(cz*CHUNK,(cz+1)*CHUNK):
                    for y in range(MAX_Y):
                        kind=self.world.get(x,y,z)
                        if not kind: continue
                        for normal,corners in FACES:
                            if self.world.get(x+normal[0],y+normal[1],z+normal[2]): continue
                            rgb=PALETTE[2] if kind==1 and normal[1]!=1 else PALETTE[kind]
                            factor=.90+noise(x*5+y,z)*.12; c=Vec4(*(v*factor for v in rgb),1)
                            # Counterclockwise winding matches the outward face normals.
                            for i in (0,2,1,0,3,2):
                                q=corners[i]; vertices.append((x+q[0],y+q[1],z+q[2]));normals.append(normal)
                                uvs.append(((0,0),(1,0),(1,1),(0,1))[i]);colors.append(c)
            if (cx,cz) in self.chunks: destroy(self.chunks.pop((cx,cz)))
            if vertices:
                self.chunks[(cx,cz)]=Entity(parent=self.root,model=Mesh(vertices=vertices,normals=normals,uvs=uvs,colors=colors,mode='triangle',static=True),texture=self.texture,shader=self.shader)
        self.world.dirty.clear()
    def build_decor(self):
        for e in self.decorations: destroy(e)
        self.decorations=[]; self.beacon_models=[]
        for x,y,z in self.world.torches:
            stick=self.lit_box(self.root,(x,y-.4,z),(.12,.8,.12),(.34,.2,.09)); self.decorations.append(stick)
            fire=Entity(parent=self.root,model='cube',position=(x,y,z),scale=(.22,.3,.22),color=color.rgb32(255,180,55),unlit=True)
            fire.hide(0b0001);self.decorations.append(fire)
        for b in self.world.beacons:
            e=Entity(parent=self.root,model='cube',position=(b['x']+.5,b['y']+3.4,b['z']+.5),scale=(.6,.35,.6),color=color.rgb32(255,185,65) if b['on'] else color.rgb32(160,133,77),unlit=True)
            e.hide(0b0001);self.decorations.append(e);self.beacon_models.append(e)
    def create_actors(self):
        self.enemies=[Stalker(self.world,self.cue,self.world.spawn_point(x,z,2.7)) for x,z in ((18,20),(-10,-32),(40,-20))]
        self.ai=self.enemies[0]
        self.villagers=[Villager(self.world,self.world.spawn_point(x,z,1.9),i) for i,(x,z) in enumerate(self.world.villager_spawns)]
        self.golems=[Golem(self.world,self.world.spawn_point(x,z,2.8)) for x,z in self.world.golem_spawns]
    def all_bodies(self):return self.enemies+self.villagers+self.golems
    def build_dweller(self):
        for m in getattr(self,'actor_models',{}).values():destroy(m['root'])
        self.actor_models={}
        for body in self.all_bodies():
            root=Entity(position=Vec3(*body.pos));parts=[];legs=[];arms=[]
            def box(pos,scale,rgb):
                e=self.lit_box(root,pos,scale,rgb);parts.append((e,rgb));return e
            if body.kind=='dweller':
                skin=(.40,.41,.33);dark=(.065,.075,.06)
                for pos,scale,c in [((0,1.6,0),(.43,1.0,.33),skin),((0,2.0,0),(.70,.25,.32),skin),((0,2.43,0),(.63,.56,.49),skin),((0,2.31,.255),(.44,.13,.035),dark)]:box(pos,scale,c)
                for i in range(4):box((0,1.28+i*.18,.18),(.46,.05,.025),dark)
                for i in range(5):box((-.17+i*.085,2.35,.275),(.035,.06,.025),(.8,.79,.65))
                for x in (-.18,.18):legs.append(box((x,.58,0),(.18,1.15,.25),skin))
                for x in (-.47,.47):
                    arms.append(box((x,1.35,.02),(.17,1.35,.23),skin))
                    for i in range(3):box((x+(i-1)*.055,.52,.13),(.035,.3,.06),dark)
                for x in (-.15,.15):box((x,2.54,.25),(.14,.055,.04),(.93,.96,.7))
            elif body.kind=='villager':
                cloth=(.41,.25,.16);skin=(.64,.47,.32)
                box((0,1.0,0),(.6,.75,.4),cloth);box((0,1.60,0),(.57,.60,.50),skin)
                box((0,1.53,.34),(.14,.27,.25),skin);box((0,1.2,.25),(.68,.17,.22),cloth)
                for x in (-.13,.13):box((x,1.7,.26),(.1,.055,.03),(.11,.19,.08))
                box((0,1.78,.265),(.46,.055,.035),(.19,.13,.08))
                for x in (-.16,.16):legs.append(box((x,.35,0),(.25,.7,.32),(.20,.15,.11)))
            else:
                iron=(.74,.76,.67);vine=(.22,.35,.15)
                box((0,1.6,0),(.95,1.15,.55),iron);box((0,2.51,.04),(.55,.58,.52),iron)
                box((0,2.43,.37),(.16,.23,.2),iron)
                for x in (-.14,.14):box((x,2.59,.32),(.09,.05,.035),(.58,.12,.08))
                for x in (-.28,.28):legs.append(box((x,.47,0),(.35,.94,.4),iron))
                for x in (-.69,.69):arms.append(box((x,1.47,0),(.35,1.6,.42),iron))
                for x,y in ((-.3,1.2),(-.3,1.45),(-.2,1.7),(.3,1.9)):box((x,y,.29),(.13,.27,.045),vine)
            self.actor_models[body]=dict(root=root,parts=parts,legs=legs,arms=arms,red=False,last=body.pos[:])
        self.creature=self.actor_models[self.ai]['root']
    def build_fluid_meshes(self,limit=None):
        dirty=list(self.world.fluids.dirty)
        if limit is not None:dirty=dirty[:limit]
        for cx,cz in dirty:
            verts=[];norms=[];uvs=[];cols=[]
            for (x,y,z),(kind,level) in self.world.fluids.cells.items():
                if x//CHUNK!=cx or z//CHUNK!=cz:continue
                h=level/(7 if kind==11 else 4);rgb=(.18,.44,.62) if kind==11 else (.96,.27,.035)
                for normal,corners in FACES:
                    q=(x+normal[0],y+normal[1],z+normal[2]);other=self.world.fluids.cells.get(q)
                    if self.world.get(*q):continue
                    if other and other[0]==kind and (normal[1] or other[1]>=level):continue
                    for i in (0,2,1,0,3,2):
                        p=corners[i];verts.append((x+p[0],y+p[1]*h,z+p[2]));norms.append(normal)
                        uvs.append(((0,0),(1,0),(1,1),(0,1))[i]);cols.append(Vec4(*rgb,1))
            old=self.fluid_meshes.pop((cx,cz),None)
            if old:destroy(old)
            if verts:
                self.fluid_meshes[(cx,cz)]=Entity(parent=self.root,model=Mesh(vertices=verts,normals=norms,uvs=uvs,colors=cols,mode='triangle',static=True),texture=self.texture,shader=self.shader)
                self.fluid_meshes[(cx,cz)].set_shader_input('fluid_surface',1.)
            self.world.fluids.dirty.discard((cx,cz))
    def animate_bodies(self,dt):
        for body,model in self.actor_models.items():
            root=model['root'];root.enabled=body.alive or body.dead_time<2.5
            root.x=body.pos[0];root.z=body.pos[2];root.y+=(body.pos[1]-root.y)*min(1,dt*12)
            root.rotation_y=body.facing
            if not body.alive:root.rotation_z=min(85,body.dead_time*120)
            red=body.hit_flash>0
            if red!=model['red']:
                for part,rgb in model['parts']:part.color=Vec4(rgb[0],rgb[1]*(.55 if red else 1),rgb[2]*(.55 if red else 1),1)
                model['red']=red
            moved=math.hypot(body.pos[0]-model['last'][0],body.pos[2]-model['last'][2])>.001
            gait=math.sin(self.elapsed*(12 if body.kind=='dweller' and body.state=='chase' else 6))*.14 if moved and body.alive else 0
            for i,leg in enumerate(model['legs']):leg.z=gait*(1 if i else -1)
            for i,arm in enumerate(model['arms']):arm.rotation_x=(-40 if body.attack_cooldown>.8 else 0)+gait*60*(1 if i else -1)
            model['last']=body.pos[:]
    def make_sounds(self):
        if SMOKE:return
        folder=Path(tempfile.mkdtemp(prefix='nightfall_audio_'));atexit.register(shutil.rmtree,folder,ignore_errors=True)
        rng=random.Random(13)
        settings={'wind':(4,46,.11),'step':(.14,85,.4),'hit':(.15,135,.4),'roar':(.9,57,.65),
                  'hiss':(.65,280,.25),'whisper':(.7,210,.16),'heartbeat':(.22,43,.45),'ignite':(.4,440,.3)}
        for name,(seconds,freq,volume) in settings.items():
            path=folder/(name+'.wav');samples=[];previous=0.
            for i in range(int(22050*seconds)):
                t=i/22050;env=1 if name=='wind' else math.sin(math.pi*t/seconds)**.7
                previous=previous*.93+rng.uniform(-1,1)*.07
                v=math.sin(t*math.tau*freq*(1-.25*t/seconds))*.6+previous*3
                samples.append(struct.pack('<h',int(clamp(v*env*volume,-1,1)*32767)))
            with wave.open(str(path),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(22050);f.writeframes(b''.join(samples))
            self.sounds[name]=Audio(str(path),autoplay=False,loop=name=='wind',volume=.45 if name=='wind' else .7)
        self.sounds['wind'].play()
    def cue(self,name,message=''):
        if message and hasattr(self,'toast'):self.toast.text=message;self.toast_timer=3.5
        if not self.muted and name in self.sounds:self.sounds[name].stop();self.sounds[name].play()
    def build_ui(self):
        self.hud=Entity(parent=camera.ui)
        self.screen_tint=Entity(parent=self.hud,model='quad',scale=(4,2),z=.5,color=color.clear)
        self.cross=Text(parent=self.hud,text='+',origin=(0,0),scale=1.5,color=color.rgba32(238,247,226,210))
        self.title=Text(parent=self.hud,text='NIGHTFALL',position=(-.76,.46),scale=1.3,color=color.rgb32(205,221,184))
        self.objective=Text(parent=self.hud,position=(-.76,.40),scale=.75)
        self.stats=Text(parent=self.hud,position=(-.45,-.32),scale=.85)
        self.target=Text(parent=self.hud,origin=(0,0),y=-.06,scale=.9)
        self.threat=Text(parent=self.hud,origin=(0,0),y=.28,scale=1.05,color=color.rgb32(236,163,145))
        self.toast=Text(parent=camera.ui,origin=(0,0),y=.2,scale=1.1,color=color.rgb32(225,228,194))
        self.quick=[]
        for i in range(5):
            self.quick.append(Button(parent=self.hud,position=((i-2)*.115,-.41),scale=(.105,.095),color=color.rgba32(30,45,44,220),on_click=lambda i=i:self.select(i)))
        Text(parent=self.hud,text='1-5 equip | LMB attack / shoot | RMB build / bucket | E inventory | Space swim',origin=(0,0),y=-.48,scale=.7)
        self.menu=Entity(parent=camera.ui)
        Entity(parent=self.menu,model='quad',scale=(4,2),color=color.rgba32(5,13,18,210),z=.5)
        Text(parent=self.menu,text='N I G H T F A L L',origin=(0,0),y=.31,scale=2.3,color=color.rgb32(211,225,188))
        self.menu_info=Text(parent=self.menu,text='Village: X -32, Z -5. Golems defend you and the villagers.\nLake: 24, -20. Lava: 37, 25. Collect liquids with a bucket.\nIgnite three beacons, then return to the original cabin.',origin=(0,0),y=.17,scale=.95)
        self.resume_button=Button(parent=self.menu,text='Enter forest',scale=(.42,.065),y=.04,color=color.rgb32(139,164,119),on_click=self.resume)
        Button(parent=self.menu,text='New world',scale=(.42,.055),y=-.04,on_click=self.confirm_reset)
        Button(parent=self.menu,text='Save and quit',scale=(.42,.055),y=-.11,on_click=self.quit)
        self.bright_slider=Slider(parent=self.menu,min=.75,max=2,default=self.brightness,step=.05,position=(-.21,-.22),scale=.42,dynamic=True)
        self.bright_slider.on_value_changed=lambda:setattr(self,'brightness',self.bright_slider.value)
        Text(parent=self.menu,text='Brightness',origin=(0,0),y=-.18,scale=.8)
        Text(parent=self.menu,text='WASD + mouse | Space jump | Shift sprint\nE inventory | Esc releases mouse | F11 fullscreen',origin=(0,0),y=-.33,scale=.85)
        self.inventory_panel=Entity(parent=camera.ui,enabled=False)
        Entity(parent=self.inventory_panel,model='quad',scale=(1.36,.98),color=color.rgba32(16,30,32,249),z=.5)
        Text(parent=self.inventory_panel,text='INVENTORY',origin=(0,0),y=.43,scale=1.6)
        self.inv_help=Text(parent=self.inventory_panel,origin=(0,0),y=.35,scale=.8)
        self.inv_buttons=[]
        for i,(kind,name) in enumerate(ITEMS):
            b=Button(parent=self.inventory_panel,position=((i%5-2)*.24,.235-(i//5)*.12),scale=(.22,.105),on_click=lambda i=i:self.pick_inventory(i))
            self.inv_buttons.append(b)
        self.inv_slots=[]
        for i in range(5):
            self.inv_slots.append(Button(parent=self.inventory_panel,position=((i-2)*.24,-.29),scale=(.22,.09),on_click=lambda i=i:self.assign(i)))
        Button(parent=self.inventory_panel,text='Resume - lock mouse',position=(0,-.42),scale=(.4,.055),color=color.rgb32(139,164,119),on_click=self.resume)
        self.refresh_inventory()
    def refresh_inventory(self):
        for i,idx in enumerate(self.slots):
            name=ITEMS[idx][1];count=self.counts[idx];label=f'{i+1}\n{name}\n'+('Infinite' if ITEMS[idx][0]==14 else 'Tool' if count is None else str(count))
            for buttons in (self.quick,self.inv_slots):
                buttons[i].text=label;buttons[i].text_entity.world_scale=Vec3(12)
                buttons[i].color=color.rgb32(105,130,88) if i==self.selected else color.rgb32(30,46,44)
        for i,b in enumerate(self.inv_buttons):
            b.text=ITEMS[i][1]+'\n'+('Infinite' if ITEMS[i][0]==14 else 'Tool' if self.counts[i] is None else str(self.counts[i]));b.text_entity.world_scale=Vec3(16)
            b.color=color.rgb32(105,130,88) if i==self.pending else color.rgb32(33,50,48)
        self.inv_help.text=('Click an item, then press 1-5 or click a quick slot.' if self.pending is None else f'{ITEMS[self.pending][1]} selected. Choose a quick slot (1-5).')
    def select(self,i):self.selected=i;self.refresh_inventory()
    def pick_inventory(self,i):self.pending=i;self.refresh_inventory()
    def assign(self,i):
        if self.pending is not None:
            if self.pending in self.slots:
                old=self.slots.index(self.pending);self.slots[old]=self.slots[i]
            self.slots[i]=self.pending;self.pending=None
        self.selected=i;self.refresh_inventory();self.save_game()
    def set_mode(self,mode):
        self.mode=mode;self.hud.enabled=mode=='play';self.menu.enabled=mode in ('menu','dead','confirm')
        self.inventory_panel.enabled=mode=='inventory';self.toast.enabled=mode=='play'
        if not SMOKE:mouse.locked=mode=='play';mouse.visible=mode!='play'
        if mode!='play':self.save_game()
    def resume(self):
        if self.mode in ('dead','confirm'):self.new_game()
        self.resume_button.text='Resume - lock mouse';self.pending=None;self.set_mode('play')
        if not SMOKE:mouse.position=(0,0)
    def confirm_reset(self):
        self.set_mode('confirm');self.menu_info.text='Start over and replace your saved world?\nClick CONFIRM NEW WORLD below.\nPress Esc to cancel.';self.resume_button.text='CONFIRM NEW WORLD'
    def new_game(self):
        for bolt in self.bolts:destroy(bolt['model'])
        self.bolts=[]
        for mesh in self.fluid_meshes.values():destroy(mesh)
        self.fluid_meshes={};self.world=World();self.create_actors();self.counts=INITIAL[:];self.slots=[0,10,11,12,3];self.selected=0
        self.hp=100.;self.stamina=100.;self.vy=0.;self.won=False;self.dawn=0.;self.elapsed=0.;self.underwater=0.;self.lava_timer=0.;self.drown_timer=0.
        self.player.position=(.5,4,9.5);self.player.rotation_y=180;camera.rotation_x=0
        self.build_dirty();self.build_decor();self.build_fluid_meshes();self.build_dweller();self.refresh_inventory()
        self.menu_info.text='Village: -32, -5 | Lake: 24, -20 | Lava: 37, 25\nCollect materials, build shelter, and stay near the golems.\nIgnite three beacons, then return to the cabin.'
    def input(self,key):
        if key=='f11' and not SMOKE:window.fullscreen=not window.fullscreen
        if key=='m':
            self.muted=not self.muted
            for name,sound in self.sounds.items():sound.volume=0 if self.muted else .45 if name=='wind' else .7
        if key in ('[',']'):self.brightness=clamp(self.brightness+(.1 if key==']' else -.1),.75,2)
        if key=='escape':
            if self.mode=='play' or self.mode=='inventory':self.set_mode('menu')
            elif self.mode=='confirm':self.mode='menu';self.menu_info.text='Ignite the three beacons and return to the cabin.';self.resume_button.text='Resume - lock mouse'
            elif self.mode=='menu':self.resume()
            return
        if key in ('e','i'):
            if self.mode=='play':self.pending=None;self.refresh_inventory();self.set_mode('inventory')
            elif self.mode=='inventory':self.resume()
            return
        if key in ('1','2','3','4','5'):
            if self.mode=='inventory':self.assign(int(key)-1)
            elif self.mode=='play':self.select(int(key)-1)
        if self.mode!='play':return
        if key=='space' and self.grounded:self.vy=7.5;self.grounded=False
        if key=='f':self.flashlight=not self.flashlight
        if key=='r':self.ignite()
        if key=='left mouse down':self.mine()
        if key=='right mouse down':self.place()
        if key=='scroll up':self.select((self.selected-1)%5)
        if key=='scroll down':self.select((self.selected+1)%5)
    def eye_and_aim(self):return tuple(camera.world_position),tuple(camera.forward)
    def noise_event(self,strength):
        for enemy in self.enemies:enemy.hear(tuple(self.player.position),strength)
    def mine(self):
        if self.cooldown>0:return
        idx=self.slots[self.selected];kind=ITEMS[idx][0]
        if kind==14:self.fire_crossbow();return
        self.cooldown=.34 if kind==13 else .25;eye,d=self.eye_and_aim();hit=self.world.ray(eye,d);self.noise_event(16)
        candidates=[]
        for body in self.all_bodies():
            if not body.alive:continue
            target=(body.pos[0],body.pos[1]+body.height*.57,body.pos[2]);v=[target[i]-eye[i] for i in range(3)];length=distance(target,eye)
            if .01<length<3.4 and sum(v[i]*d[i] for i in range(3))/length>.82 and (not hit or hit[2]>length-.4):candidates.append((length,body))
        if candidates:
            body=min(candidates,key=lambda p:p[0])[1];body.damage(18 if kind==13 else 6,tuple(self.player.position),7 if kind==13 else 4)
            self.cue('hit','Hit '+body.kind+'.');return
        if kind in (13,15,16,17) or not hit:return
        p=hit[0];block=self.world.get(*p)
        if self.world.protected(p):self.cue('','This stone cannot be broken.');return
        self.world.put(*p,0,record=True)
        item=next((i for i,value in enumerate(ITEMS) if value[0]==block),1);self.counts[item]+=1
        self.build_dirty();self.refresh_inventory();self.cue('hit')
    def fire_crossbow(self):
        if self.cooldown>0:return
        self.cooldown=.65;eye,d=self.eye_and_aim();pos=[eye[i]+d[i]*.45 for i in range(3)]
        bolt=Entity(parent=self.root,model='cube',position=Vec3(*pos),scale=(.045,.045,.55),color=color.rgb32(215,184,125),texture=self.texture,shader=self.shader)
        bolt.look_at(Vec3(*(pos[i]+d[i] for i in range(3))))
        self.bolts.append(dict(pos=pos,vel=[v*45 for v in d],age=0.,model=bolt));self.noise_event(20);self.cue('hit')
    def update_bolts(self,dt):
        for bolt in self.bolts[:]:
            bolt['age']+=dt;bolt['vel'][1]-=2.2*dt;velocity=bolt['vel'];steps=max(1,math.ceil(math.sqrt(sum(v*v for v in velocity))*dt/.14));remove=bolt['age']>4
            for _ in range(steps):
                if remove:break
                pos=[bolt['pos'][i]+velocity[i]*dt/steps for i in range(3)];bolt['pos']=pos
                if self.world.get(*(math.floor(v) for v in pos)) or abs(pos[0])>=RADIUS or abs(pos[2])>=RADIUS:remove=True;break
                for body in self.all_bodies():
                    if body.alive and math.hypot(pos[0]-body.pos[0],pos[2]-body.pos[2])<body.radius+.15 and body.pos[1]-.05<pos[1]<body.pos[1]+body.height:
                        body.damage(24,tuple(self.player.position),8);self.cue('hit');remove=True;break
            bolt['model'].position=Vec3(*bolt['pos'])
            if remove:destroy(bolt['model']);self.bolts.remove(bolt)
    def switch_bucket_slot(self,item_index):
        if item_index in self.slots:
            other=self.slots.index(item_index);self.slots[other]=self.slots[self.selected]
        self.slots[self.selected]=item_index
    def use_bucket(self,kind,idx):
        if not self.counts[idx]:self.cue('','No bucket of that type.');return
        hit=self.world.ray(*self.eye_and_aim(),liquids=True)
        if not hit:self.cue('','Aim at nearby water, lava, or a block surface.');return
        if kind==15:
            liquid=self.world.fluids.collect(hit[0])
            if not liquid:self.cue('','Aim directly at water or lava to collect it.');return
            out=13 if liquid==11 else 14;self.counts[idx]-=1;self.counts[out]+=1;self.switch_bucket_slot(out)
            self.cue('','Collected '+('water' if liquid==11 else 'lava')+'.')
        else:
            p=hit[1]
            if p is None:return
            if not self.world.fluids.source(p,11 if kind==16 else 12):return
            self.counts[idx]-=1;self.counts[12]+=1;self.switch_bucket_slot(12);self.cue('','Bucket emptied. The liquid will flow.')
        self.cooldown=.25;self.refresh_inventory();self.build_fluid_meshes(4)
    def place(self):
        if self.cooldown>0:return
        idx=self.slots[self.selected];kind=ITEMS[idx][0]
        if kind in (15,16,17):self.use_bucket(kind,idx);return
        if kind in (0,13,14):self.cue('','Choose a block, torch, or bucket in the inventory (E).');return
        if not self.counts[idx]:self.cue('','You have no more of that material.');return
        hit=self.world.ray(*self.eye_and_aim())
        if not hit or hit[1] is None:self.cue('','Aim at a nearby block surface.');return
        p=hit[1]
        if p[1]<1 or p[1]>=MAX_Y-1 or abs(p[0])>=RADIUS or abs(p[2])>=RADIUS:return
        if kind==10:
            if len(self.world.torches)>=50:self.cue('','There are already 50 torches in the world.');return
            self.world.torches.append([p[0]+.5,p[1]+.85,p[2]+.5]);self.build_decor()
        else:
            self.world.put(*p,kind)
            if self.world.blocked(*self.player.position):self.world.put(*p,0);return
            self.world.put(*p,kind,record=True);self.build_dirty()
        self.counts[idx]-=1;self.cooldown=.2;self.refresh_inventory();self.noise_event(10);self.cue('step')
    def player_hazards(self,dt):
        self.lava_timer=max(0,self.lava_timer-dt);self.drown_timer=max(0,self.drown_timer-dt)
        p=tuple(self.player.position);fluids=self.world.fluids
        if fluids.full_water(p):self.underwater+=dt
        else:self.underwater=0.;self.drown_timer=0.
        if self.underwater>=60 and self.drown_timer<=0:self.hurt(10,hazard=True);self.drown_timer=1.;self.cue('','Drowning! Swim up with Space.')
        if fluids.touching_lava(p) and self.lava_timer<=0:self.hurt(25,hazard=True);self.lava_timer=.5;self.cue('','Lava burns instantly! Get out!')
        if self.mode=='play':
            submerged=fluids.at(*camera.world_position)==11
            self.screen_tint.color=color.rgba32(25,80,135,65) if submerged else color.rgba32(170,25,15,55) if self.damage_cooldown>.6 else color.clear
    def ignite(self):
        for b in self.world.beacons:
            if not b['on'] and math.hypot(self.player.x-b['x']-.5,self.player.z-b['z']-.5)<4.5:
                b['on']=True;self.build_decor();self.cue('ignite','Beacon lit. '+('Return to the cabin!' if all(q['on'] for q in self.world.beacons) else 'Keep going.'))
                self.save_game();return
        self.cue('','Move close to a golden beacon and press R.')
    def hurt(self,n,hazard=False):
        if (self.damage_cooldown>0 and not hazard) or self.mode!='play':return
        self.hp=max(0,self.hp-n);self.damage_cooldown=1.;self.cue('roar','It is too close!')
        if self.hp<=0:
            self.set_mode('dead');self.menu_info.text='The forest took you.\nBuild cover and keep a torch nearby.\nA steady flashlight beam makes the Dweller retreat.';self.resume_button.text='Try again'
    def move_axis(self,axis,amount):
        steps=max(1,math.ceil(abs(amount)/.12));delta=amount/steps
        for _ in range(steps):
            p=list(self.player.position);p[axis]+=delta
            if not self.world.blocked(*p):self.player.position=Vec3(*p)
            elif axis!=1 and self.grounded and not self.world.blocked(p[0],p[1]+1.01,p[2]):p[1]+=1.01;self.player.position=Vec3(*p)
            else:
                if axis==1:
                    if delta<0:self.grounded=True
                    self.vy=0
                break
    def save_game(self):
        if SMOKE or self.mode in ('dead','confirm') or self.hp<=0:return
        actors=[dict(pos=b.pos,hp=b.hp,home=b.home,underwater=b.underwater) for b in self.all_bodies()]
        data=dict(version=2,edits=self.world.edits,torches=self.world.torches,beacons=[b['on'] for b in self.world.beacons],
                  player=list(self.player.position),yaw=self.player.rotation_y,pitch=camera.rotation_x,counts=self.counts,slots=self.slots,selected=self.selected,
                  hp=self.hp,elapsed=self.elapsed,won=self.won,brightness=self.brightness,underwater=self.underwater,actors=actors,
                  fluid_cells=[[*p,*f] for p,f in self.world.fluids.cells.items()],fluid_sources=[[*p,k] for p,k in self.world.fluids.sources.items()])
        try:
            SAVE_FILE.parent.mkdir(parents=True,exist_ok=True);temp=SAVE_FILE.with_suffix('.tmp');temp.write_text(json.dumps(data),encoding='utf-8');os.replace(temp,SAVE_FILE)
        except OSError:
            if hasattr(self,'toast'):self.cue('','Save failed: check write access to '+str(SAVE_FILE.parent))
    def load_game(self):
        if not SAVE_FILE.exists() or SMOKE:return
        try:
            s=json.loads(SAVE_FILE.read_text(encoding='utf-8'))
            for edit in s.get('edits',[]):
                if len(edit)==4 and edit[3] in (0,*PALETTE.keys()):self.world.put(*edit,record=True)
            self.world.torches=s.get('torches',self.world.torches)[:50]
            for b,on in zip(self.world.beacons,s.get('beacons',[])):b['on']=bool(on)
            p=s.get('player',[.5,4,9.5]);self.player.position=Vec3(*p) if not self.world.blocked(*p) else Vec3(.5,4,9.5)
            self.player.rotation_y=float(s.get('yaw',180));camera.rotation_x=clamp(float(s.get('pitch',0)),-87,87)
            for i,value in enumerate(s.get('counts',[])):
                if i>=len(INITIAL):break
                self.counts[i]=None if INITIAL[i] is None else max(0,int(value or 0))
            slots=s.get('slots',self.slots)
            if len(slots)==5 and len(set(slots))==5 and all(isinstance(i,int) and 0<=i<len(ITEMS) for i in slots):self.slots=slots
            self.selected=clamp(int(s.get('selected',0)),0,4);self.hp=clamp(float(s.get('hp',100)),1,100)
            self.elapsed=float(s.get('elapsed',0));self.won=bool(s.get('won',False));self.brightness=clamp(float(s.get('brightness',1.25)),.75,2)
            self.underwater=max(0,float(s.get('underwater',0)))
            for body,values in zip(self.all_bodies(),s.get('actors',[])):
                p=values['pos']
                if len(p)==3 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in p):body.pos=list(p)
                body.hp=clamp(float(values.get('hp',body.hp)),0,body.max_hp);body.underwater=max(0,float(values.get('underwater',0)))
            if s.get('version',1)>=2:
                f=self.world.fluids;f.cells.clear();f.sources.clear();f.queue.clear();f.queued.clear()
                for x,y,z,kind,level in s.get('fluid_cells',[]):
                    p=(int(x),int(y),int(z))
                    if f.valid(p) and kind in (11,12) and not self.world.get(*p):f.cells[p]=(kind,int(clamp(level,1,7 if kind==11 else 4)))
                for x,y,z,kind in s.get('fluid_sources',[]):
                    p=(int(x),int(y),int(z))
                    if f.valid(p) and kind in (11,12) and not self.world.get(*p):f.sources[p]=kind
                for p in f.cells:f.changed(p)
        except (ValueError,TypeError,KeyError,OSError):print('Save could not be fully restored. Starting from the last valid data.')
    def quit(self):self.save_game();application.quit()
    def update_shader(self):
        eye,aim=self.eye_and_aim();scene.set_shader_input('eye',Vec3(*eye));scene.set_shader_input('aim',Vec3(*aim))
        scene.set_shader_input('lamp',float(self.flashlight)*(1-max(e.intensity for e in self.enemies)*.08*(.5+.5*math.sin(self.elapsed*5))))
        scene.set_shader_input('brightness',self.brightness);scene.set_shader_input('dawn',self.dawn);scene.set_shader_input('clock_time',self.elapsed)
        lights=sorted(self.world.lights(),key=lambda l:distance(l[:3],eye))
        for i in range(8):scene.set_shader_input('torch'+str(i),Vec4(*lights[i][:3],1) if i<len(lights) else Vec4(0,0,0,0))
    def update(self,dt):
        dt=min(dt,.035)
        if self.toast_timer>0:
            self.toast_timer-=dt
            if self.toast_timer<=0:self.toast.text=''
        if self.mode=='play':
            if not SMOKE and hasattr(app.win,'getProperties') and not app.win.getProperties().getForeground():self.set_mode('menu');return
            self.elapsed+=dt;self.cooldown=max(0,self.cooldown-dt);self.damage_cooldown=max(0,self.damage_cooldown-dt)
            if not SMOKE:self.player.rotation_y+=mouse.velocity[0]*40;camera.rotation_x=clamp(camera.rotation_x-mouse.velocity[1]*40,-87,87)
            self.fluid_timer+=dt
            if self.fluid_timer>=.13:
                self.fluid_timer=0;self.world.fluids.step(450)
                if self.world.dirty:self.build_dirty()
            if self.world.fluids.dirty:self.build_fluid_meshes(2)
            in_water=self.world.fluids.at(self.player.x,self.player.y+.8,self.player.z)==11
            f=held_keys['w']-held_keys['s'];s=held_keys['d']-held_keys['a'];mag=math.hypot(f,s)
            if mag>1:f/=mag;s/=mag
            sprint=bool((held_keys['shift'] or held_keys['left shift'] or held_keys['right shift']) and mag>.1 and self.stamina>5 and not in_water)
            speed=(6 if sprint else 3.5)*(.6 if in_water else 1)
            self.stamina=clamp(self.stamina+dt*(-22 if sprint else 15),0,100);angle=math.radians(self.player.rotation_y)
            self.move_axis(0,(math.sin(angle)*f+math.cos(angle)*s)*speed*dt);self.move_axis(2,(math.cos(angle)*f-math.sin(angle)*s)*speed*dt)
            if in_water:self.vy=3. if held_keys['space'] else max(-2.,self.vy-5*dt)
            else:self.vy-=20*dt
            self.grounded=False;self.move_axis(1,self.vy*dt)
            if self.player.y<1:self.player.position=(.5,4,9.5);self.vy=0
            if mag>.1 and self.grounded:
                self.footstep+=dt
                if self.footstep>(.27 if sprint else .43):self.cue('step');self.footstep=0
            if sprint:self.noise_event(20)
            self.player_hazards(dt)
            if self.mode!='play':return
            for enemy in self.enemies:
                enemy.update(dt,tuple(self.player.position),tuple(camera.forward),self.flashlight,self.won,self.hurt)
                if not enemy.alive:continue
                nearby=[v for v in self.villagers if v.alive and distance(v.pos,enemy.pos)<11]
                if nearby and distance(enemy.pos,tuple(self.player.position))>8 and enemy.state!='retreat' and not self.won:
                    victim=min(nearby,key=lambda v:distance(v.pos,enemy.pos));enemy.state='hunt';enemy.walk(victim.pos,2.5,dt)
                    if distance(victim.pos,enemy.pos)<1.4 and enemy.attack_cooldown<=0 and self.world.clear_line((enemy.pos[0],enemy.pos[1]+1.6,enemy.pos[2]),(victim.pos[0],victim.pos[1]+1.4,victim.pos[2])):
                        victim.damage(10,enemy.pos,5);enemy.attack_cooldown=1.2
                elif enemy.state=='hunt':enemy.transition('chase' if distance(enemy.pos,tuple(self.player.position))<12 else 'roam')
            for villager in self.villagers:villager.update(dt,self.enemies,tuple(self.player.position))
            for golem in self.golems:golem.update(dt,self.enemies,self.villagers,tuple(self.player.position))
            self.update_bolts(dt)
            if all(b['on'] for b in self.world.beacons) and -4.5<self.player.x<3.5 and -10.5<self.player.z<-3.8 and not self.won:
                self.won=True;self.cue('ignite','You survived the night. Keep exploring the village and building.');self.save_game()
            if self.won:self.hp=min(100,self.hp+dt*2)
            self.save_timer+=dt
            if self.save_timer>10:self.save_game();self.save_timer=0
            n=sum(b['on'] for b in self.world.beacons)
            self.objective.text=('SURVIVED - Free exploration' if self.won else 'Return to the cabin' if n==3 else f'Beacons: {n}/3 | R to ignite: 15,1 / -14,17 / 5,-24')+'\nVillage -32,-5 | Lake 24,-20 | Lava 37,25'
            air=f'  AIR {max(0,math.ceil(60-self.underwater))}s' if self.underwater>0 else ''
            self.stats.text=f'HP {int(self.hp):3d}  STAMINA {int(self.stamina):3d}  X {int(self.player.x)} Z {int(self.player.z)}'+air
            hit=self.world.ray(*self.eye_and_aim(),liquids=True)
            block=self.world.get(*hit[0]) if hit else 0
            self.target.text=next((name for kind,name in ITEMS if kind==block),'') if block else ('Water' if self.world.fluids.cells.get(hit[0],(0,0))[0]==11 else 'Lava') if hit else ''
            self.threat.text='RUN. FIND FIRELIGHT OR A GOLEM.' if any(e.alive and e.state=='chase' for e in self.enemies) else 'Something is watching...' if any(e.alive and e.intensity>.18 for e in self.enemies) else ''
            self.cross.color=color.rgb32(240,130,110) if self.damage_cooldown>.7 else color.rgb32(232,240,217)
        self.animate_bodies(dt if self.mode=='play' else 0)
        self.dawn+=(float(self.won)*.85-self.dawn)*dt*.15;self.update_shader()

if __name__=='__main__':
    app=Ursina(borderless=False,fullscreen=False,size=(1280,800),development_mode=False,editor_ui_enabled=False,show_ursina_splash=False,window_type='offscreen' if SMOKE else 'onscreen')
    game=Nightfall()
    def update():game.update(time.dt)
    def input(key):game.input(key)
    if SMOKE:
        camera.ui_lens.set_film_size(32,20)
        game.set_mode('play')
        for _ in range(12):game.update(.016);app.taskMgr.step();app.graphicsEngine.renderFrame()
        print('PASS: native engine initialized; voxel meshes, shader, UI and frames rendered.')
        if '--capture' in sys.argv:
            output=Path(sys.argv[sys.argv.index('--capture')+1]);app.win.saveScreenshot(Filename.from_os_specific(str(output.resolve())))
        app.destroy()
    else:
        try:app.run()
        finally:game.save_game()
