"""Oddish Hook. Install: pip install pygame   Run: python oddish_hook.py"""
import json
import math
import os
from pathlib import Path
import pygame

pygame.init()
screen = pygame.display.set_mode((1100, 720), pygame.RESIZABLE)
pygame.display.set_caption('Oddish Adventures')
clock = pygame.time.Clock()
world = pygame.Surface((1100, 720))
font = pygame.font.Font(None, 26)
small = pygame.font.Font(None, 20)
big = pygame.font.Font(None, 64)
BG, INK, GREEN, ORANGE = '#f5f2ea', '#294738', '#75a35e', '#ee6944'
save_path = Path(os.getenv('LOCALAPPDATA', str(Path.home()))) / 'OddishHook' / 'bests_25_worlds.json'
try:
    bests = json.loads(save_path.read_text())
    if not isinstance(bests, dict):
        bests = {}
except (OSError, ValueError):
    bests = {}
course = 0
state = 'menu'
TOTAL_LEVELS = 25
REGIONS = ('MOUNTAINS','GRASSLAND','DEEP SEA','MAGMA CHAMBER','GALAXY')
LEVEL_NAMES = ('First Peaks','Pine Pass','Cloud Crossing','Alpine Sprint','Summit Swing',
               'Meadow Hop','Clover Fields','Willow Way','Wildflower Run','Sunset Plains',
               'Coral Cove','Kelp Crossing','Shark Lagoon','Sunken Arches','Abyss Escape',
               'Ember Entry','Basalt Bridges','Molten Falls','Furnace Flight','Core Escape',
               'Starlight Hop','Orbital Steel','Alien Outpost','Nebula Run','Galaxy Escape')
SWING_DELAY = .7
GRAVITY = 600.0
GALAXY_GRAVITY_SCALE = 0.5
ALIEN_FIRE_INTERVAL = 5.0
ALIEN_SHOT_SPEED = 140.0
ALIEN_DAMAGE = 15
SHARK_DAMAGE = 50
METEOR_DAMAGE = 75
METEOR_INTERVAL = 4.0
FINISH_TOP = -900.0
FINISH_BOTTOM = 470.0
MAX_SPEED = 780.0
HOOK_RANGE = 410.0
FIXED_DT = 1/240
BUMPER_CLEARANCE = 80.0
ICE_BOUNCE_FACTOR = 0.45
REEL_COOLDOWN = 0.05
REEL_DISTANCE = 16
MIN_ROPE_LENGTH = 36
MAX_HEALTH = 100
LAVA_DAMAGE = 25
DAMAGE_COOLDOWN = 1.0
HEAL_DELAY = 3.0
HEAL_RATE = 5.0
COMBO_WINDOW = 3.0
COMBO_GAIN = 1.0
BASE_BOUNCE_POWER = 10.0
POWER_SCALE = 60.0
MAX_COMBO = 6
BOUNCE_SPEED = BASE_BOUNCE_POWER * POWER_SCALE


# Five distinct route shapes per world: steps, climb, wide swings, zigzag, remix.
LEVEL_ROUTES = (((132, 165, 158, 167, 155, 178),
  (255, 235, 267, 203, 240, 232, 233),
  (460.0, 466.0, 450.0, 436.5, 451.0, 447.5)),
 ((167, 180, 193, 182, 180, 193, 167, 170),
  (255, 210, 177, 103, 75, 127, 153, 210, 262),
  (447.5, 408.5, 355.0, 304.0, 316.0, 355.0, 396.5, 451.0)),
 ((187, 275, 238, 282, 210, 278, 187),
  (255, 180, 167, 208, 140, 207, 163, 245),
  (432.5, 388.5, 402.5, 389.0, 388.5, 400.0, 419.0)),
 ((162, 185, 208, 172, 210, 183, 187, 185, 183),
  (250, 155, 252, 113, 220, 152, 233, 160, 242, 238),
  (417.5, 418.5, 397.5, 381.5, 401.0, 407.5, 411.5, 416.0, 455.0)),
 ((137, 165, 223, 257, 205, 183, 227, 270, 203, 157, 175),
  (255, 240, 207, 128, 95, 167, 203, 135, 197, 223, 215, 262),
  (462.5, 438.5, 382.5, 326.5, 346.0, 400.0, 384.0, 381.0, 425.0, 434.0, 453.5)),
 ((145, 178, 147, 180, 168, 167),
  (255, 247, 243, 215, 252, 208, 245),
  (466.0, 460.0, 444.0, 448.5, 445.0, 441.5)),
 ((180, 193, 182, 195, 193, 182, 180, 183),
  (255, 222, 153, 115, 87, 103, 165, 222, 238),
  (453.5, 402.5, 349.0, 316.0, 310.0, 349.0, 408.5, 445.0)),
 ((200, 288, 227, 295, 223, 267, 200),
  (255, 192, 143, 220, 152, 183, 175, 257),
  (438.5, 382.5, 396.5, 401.0, 382.5, 394.0, 431.0)),
 ((175, 198, 197, 185, 223, 172, 200, 198, 172),
  (250, 167, 228, 125, 232, 128, 245, 172, 218, 250),
  (423.5, 412.5, 391.5, 393.5, 395.0, 401.5, 423.5, 410.0, 449.0)),
 ((150, 178, 212, 270, 218, 172, 240, 283, 192, 170, 188),
  (255, 252, 183, 140, 107, 143, 215, 147, 173, 235, 227, 238),
  (468.5, 432.5, 376.5, 338.5, 340.0, 394.0, 396.0, 375.0, 419.0, 446.0, 447.5)),
 ((158, 167, 160, 193, 157, 180),
  (255, 223, 255, 227, 228, 220, 257),
  (454.0, 454.0, 456.0, 442.5, 439.0, 453.5)),
 ((193, 182, 195, 208, 182, 195, 193, 172),
  (255, 198, 165, 127, 63, 115, 177, 198, 250),
  (441.5, 396.5, 361.0, 310.0, 304.0, 361.0, 402.5, 439.0)),
 ((213, 277, 240, 308, 212, 280, 213),
  (255, 168, 155, 232, 128, 195, 187, 233),
  (426.5, 376.5, 408.5, 395.0, 376.5, 406.0, 425.0)),
 ((188, 187, 210, 198, 212, 185, 213, 187, 185),
  (250, 143, 240, 137, 208, 140, 257, 148, 230, 262),
  (411.5, 406.5, 403.5, 387.5, 389.0, 413.5, 417.5, 404.0, 461.0)),
 ((163, 167, 225, 283, 207, 185, 253, 272, 205, 183, 177),
  (255, 228, 195, 152, 83, 155, 227, 123, 185, 247, 203, 250),
  (456.5, 426.5, 388.5, 332.5, 334.0, 406.0, 390.0, 369.0, 431.0, 440.0, 441.5)),
 ((147, 180, 173, 182, 170, 193),
  (255, 235, 267, 203, 240, 232, 233),
  (460.0, 466.0, 450.0, 436.5, 451.0, 447.5)),
 ((182, 195, 208, 197, 195, 208, 182, 185),
  (255, 210, 177, 103, 75, 127, 153, 210, 262),
  (447.5, 408.5, 355.0, 304.0, 316.0, 355.0, 396.5, 451.0)),
 ((202, 290, 253, 297, 225, 293, 202),
  (255, 180, 167, 208, 140, 207, 163, 245),
  (432.5, 388.5, 402.5, 389.0, 388.5, 400.0, 419.0)),
 ((177, 200, 223, 187, 225, 198, 202, 200, 198),
  (250, 155, 252, 113, 220, 152, 233, 160, 242, 238),
  (417.5, 418.5, 397.5, 381.5, 401.0, 407.5, 411.5, 416.0, 455.0)),
 ((152, 180, 238, 272, 220, 198, 242, 285, 218, 172, 190),
  (255, 240, 207, 128, 95, 167, 203, 135, 197, 223, 215, 262),
  (462.5, 438.5, 382.5, 326.5, 346.0, 400.0, 384.0, 381.0, 425.0, 434.0, 453.5)),
 ((160, 193, 162, 195, 183, 182),
  (255, 247, 243, 215, 252, 208, 245),
  (466.0, 460.0, 444.0, 448.5, 445.0, 441.5)),
 ((195, 208, 197, 210, 208, 197, 195, 198),
  (255, 222, 153, 115, 87, 103, 165, 222, 238),
  (453.5, 402.5, 349.0, 316.0, 310.0, 349.0, 408.5, 445.0)),
 ((215, 303, 242, 310, 238, 282, 215),
  (255, 192, 143, 220, 152, 183, 175, 257),
  (438.5, 382.5, 396.5, 401.0, 382.5, 394.0, 431.0)),
 ((190, 213, 212, 200, 238, 187, 215, 213, 187),
  (250, 167, 228, 125, 232, 128, 245, 172, 218, 250),
  (423.5, 412.5, 391.5, 393.5, 395.0, 401.5, 423.5, 410.0, 449.0)),
 ((165, 193, 227, 285, 233, 187, 255, 298, 207, 185, 203),
  (255, 252, 183, 140, 107, 143, 215, 147, 173, 235, 227, 238),
  (468.5, 432.5, 376.5, 338.5, 340.0, 394.0, 396.0, 375.0, 419.0, 446.0, 447.5)))


def reset(play=True):
    global ultra_pads,pos,vel,camera,camera_y,elapsed,rope,held,state,anchors,finish,pads,boosts,trail,grounded_start,state_time,hook_ready_at,bounce_combo,last_bounce_time,last_reel_time,curves,walls,lava_zones,ice_blocks,lava_blocks,health,last_damage_time,steel_blocks,aliens,projectiles,combat_time,alien_bursts,aliens_defeated,sharks,meteors,hazard_time,next_meteor
    pos,vel=pygame.Vector2(110,447),pygame.Vector2(0,0)
    camera=camera_y=elapsed=state_time=0.0
    rope,held,trail=None,False,[]
    grounded_start=True
    hook_ready_at=0.0
    bounce_combo=0
    last_bounce_time=-100.0
    last_reel_time=-1.0
    health=MAX_HEALTH
    last_damage_time=-100.0
    state='play' if play else 'menu'
    region,stage=divmod(course,5)
    gaps,heights,landings=LEVEL_ROUTES[course]
    if region==2:
        gaps=tuple(gap*.85 for gap in gaps)
        heights=tuple(245+(height-245)*.4 for height in heights)
        landings=tuple(470+(landing-470)*.35 for landing in landings)
    anchors=[]
    x=280
    for i in range(len(heights)):
        if i:
            x+=gaps[(i-1)%len(gaps)]
        anchors.append(pygame.Vector2(x,heights[i%len(heights)]))
    finish=anchors[-1].x+280
    pads=[(0,230,470),(finish-60,400,470)]
    boosts=[]
    for i,(a,b) in enumerate(zip(anchors,anchors[1:])):
        width=(170 if region==2 else 130 if region<2 else 120)
        boosts.append(((a.x+b.x)/2-width/2,width,landings[i%len(landings)]))
    boosts.append((anchors[-1].x+40,130,470))
    ultra_indices={1,len(boosts)-1}
    ultra_pads=[pad for i,pad in enumerate(boosts) if i in ultra_indices]
    boosts=[pad for i,pad in enumerate(boosts) if i not in ultra_indices]
    # Curved bumpers replace selected flat pads; more appear in later courses.
    number=min(len(boosts)-2,1+stage//3 if region==2 else (1,2,1,4,3)[stage])
    selected={round(i*(len(boosts)-2)/max(1,number-1)) for i in range(number)}
    curves=[]
    remaining=[]
    for i,(x,w,y) in enumerate(boosts):
        if i in selected:
            radius=42+(course%3)*3
            curves.append((pygame.Vector2(x+w/2,y+radius),radius))
        else:
            remaining.append((x,w,y))
    boosts=remaining
    # Replace a few flat pads with ice, retaining their safe spacing.
    ice_count=min(max(1,stage//2+1),max(1,len(boosts)-1)) if region<2 else 0
    ice_blocks=[(x,w,y,32) for x,w,y in boosts[:ice_count]]
    boosts=boosts[ice_count:]
    wall_count=0 if region==2 else (0,1,0,3,2)[stage]
    walls=[]
    for i in range(wall_count):
        anchor=anchors[round(2+i*(len(anchors)-4)/max(1,wall_count-1))]
        walls.append((anchor.x-10,20,355+(i%2)*20,110+(course%3)*10))
    # Every Magma Chamber course has the same continuous damaging lava floor.
    lava_zones=[(0,finish+500,600,400)] if region==3 else []
    lava_blocks=[]
    if region==3:
        lava_blocks=walls[::2]
        walls=walls[1::2]
        if boosts:
            x,w,y=boosts.pop(0)
            lava_blocks.append((x,w,y,32))
    steel_blocks=[]
    aliens=[]
    projectiles=[]
    alien_bursts=[]
    aliens_defeated=0
    combat_time=0.0
    if region==4:
        # Solid steel ledges complement the curved spring pads.
        steel_blocks=[(x,w,y,32) for x,w,y in boosts[::2]]
        boosts=boosts[1::2]
        for i,index in enumerate(range(2,len(anchors)-1,3)):
            anchor=anchors[index]
            aliens.append({'pos':pygame.Vector2(anchor.x+45,anchor.y-90),
                           'next_shot':ALIEN_FIRE_INTERVAL+i*1.2})
    sharks=[]
    meteors=[]
    hazard_time=0.0
    next_meteor=METEOR_INTERVAL
    if region==2:
        for i,index in enumerate(range(3,len(anchors)-1,6)):
            x=anchors[index].x
            y=560+(i%2)*20
            sharks.append({'pos':pygame.Vector2(x,y),'left':x-110,'right':x+130,
                           'base_y':y,'direction':1 if i%2==0 else -1,'speed':18+stage,'phase':i*1.7})
    space_bouncers()







def space_bouncers():
    """Leave a body-width-plus-margin corridor around every round bumper."""
    global curves
    rectangles=[(x,w,y,35) for x,w,y in pads]+[(x,w,y,32) for x,w,y in boosts]
    rectangles+=[(x,w,y,32) for x,w,y in ultra_pads]
    rectangles+=walls+ice_blocks+steel_blocks+lava_blocks+lava_zones
    placed=[]
    for original,radius in curves:
        candidates=[original.copy()]
        for dx in range(-112,113,16):
            for y in range(80,581,16):
                candidates.append(pygame.Vector2(original.x+dx,y))
        candidates.sort(key=lambda p:p.distance_squared_to(original))
        chosen=None
        for candidate in candidates:
            if candidate.x-radius<240 or candidate.x+radius>finish-100:
                continue
            blocked=False
            for x,w,y,h in rectangles:
                nearest=pygame.Vector2(max(x,min(x+w,candidate.x)),max(y,min(y+h,candidate.y)))
                if candidate.distance_to(nearest)-radius<BUMPER_CLEARANCE:
                    blocked=True;break
            if blocked:continue
            if any(candidate.distance_to(c)-radius-r<BUMPER_CLEARANCE for c,r in placed):
                continue
            if any(candidate.distance_to(a)<radius+55 for a in anchors):
                continue
            chosen=candidate
            break
        if chosen is None:
            raise ValueError(f'No safe bumper position in course {course+1}')
        placed.append((chosen,radius))
    curves=placed


def target():
    eligible=[a for a in anchors if .01 < a.distance_to(pos) <= HOOK_RANGE]
    return min(eligible,key=lambda a:a.distance_squared_to(pos),default=None)


def attach():
    global rope,grounded_start,hook_ready_at
    if state!='play' or elapsed<SWING_DELAY or rope is not None:
        return
    if grounded_start:
        grounded_start=False
        vel.update(220,-440)
        hook_ready_at=elapsed+.18
        return
    if elapsed<hook_ready_at:
        return
    anchor=target()
    if anchor is None:
        return
    delta=pos-anchor
    length=delta.length()
    normal=delta/length
    # Store the existing distance; attaching never moves the character.
    rope=(anchor,length)
    vel.update(vel-normal*vel.dot(normal))


def press_hook():
    global held
    if held or state!='play':
        return
    held=True
    if grounded_start:
        attach()
    else:
        reel_in()


def reel_in():
    global rope,last_reel_time
    if elapsed<SWING_DELAY or elapsed-last_reel_time<REEL_COOLDOWN:
        return
    attach()
    if rope is None:
        return
    anchor,length=rope
    delta=pos-anchor
    distance=delta.length()
    if distance<=MIN_ROPE_LENGTH:
        return
    normal=delta/distance
    length=max(MIN_ROPE_LENGTH,distance-REEL_DISTANCE)
    destination=anchor+normal*length
    if sweep(pos,destination):
        return
    if touched_lava(pos,destination):
        return
    swing_start=pos.copy()
    pos.update(destination)
    rope=(anchor,length)
    defeat_aliens(swing_start,pos)
    vel.update(vel-normal*vel.dot(normal))
    last_reel_time=elapsed


def bounce_strength():
    global bounce_combo,last_bounce_time
    age=elapsed-last_bounce_time
    if age<.12:
        return None
    bounce_combo=min(bounce_combo+1,MAX_COMBO) if age<=COMBO_WINDOW else 1
    last_bounce_time=elapsed
    return min(MAX_SPEED,(BASE_BOUNCE_POWER+COMBO_GAIN*(bounce_combo-1))*POWER_SCALE)


def release_hook():
    global held,rope
    held,rope=False,None


def limit_speed():
    speed=vel.length()
    if speed>MAX_SPEED:
        vel.update(vel*(MAX_SPEED/speed))


def sweep(start,end):
    """First contact of the moving body with an expanded platform rectangle."""
    movement=end-start
    best=None
    for x,w,y,h,bumper in [(x,w,y,35,'bounce') for x,w,y in pads]+[(x,w,y,32,'bounce') for x,w,y in boosts]+[(x,w,y,32,'ultra') for x,w,y in ultra_pads]+[(x,w,y,h,'wall') for x,w,y,h in walls+steel_blocks]+[(x,w,y,h,'ice') for x,w,y,h in ice_blocks]+[(x,w,y,h,'lava') for x,w,y,h in lava_blocks+lava_zones]:
        left,right,top,bottom=x-23,x+w+23,y-23,y+h+22
        if left<start.x<right and top<start.y<bottom:
            depth,nx,ny=min((start.x-left,-1,0),(right-start.x,1,0),(start.y-top,0,-1),(bottom-start.y,0,1))
            hit=(0.0,start+pygame.Vector2(nx,ny)*(depth+.05),pygame.Vector2(nx,ny),bumper,True)
        else:
            enter,leave,normal=-float('inf'),float('inf'),None
            for origin,step,lo,hi,axis in [(start.x,movement.x,left,right,0),(start.y,movement.y,top,bottom,1)]:
                if abs(step)<1e-10:
                    if origin<lo or origin>hi:
                        leave=-float('inf');break
                    continue
                near,far=(lo-origin)/step,(hi-origin)/step
                sign=-1 if step>0 else 1
                if near>far:near,far=far,near
                if near>enter:
                    enter=near;normal=pygame.Vector2(sign,0) if axis==0 else pygame.Vector2(0,sign)
                leave=min(leave,far)
            if normal is None or not (0<=enter<=1 and enter<=leave) or movement.dot(normal)>=0:
                continue
            hit=(enter,start+movement*enter+normal*.05,normal,bumper,False)
        if best is None or hit[0]<best[0]:best=hit
    for center,radius in curves:
        delta=start-center
        expanded=radius+23
        aa=movement.dot(movement)
        cc=delta.dot(delta)-expanded*expanded
        recovery=cc < -1e-6
        if recovery:
            normal=delta.normalize() if delta.length()>1e-8 else pygame.Vector2(0,-1)
            hit=(0.0,center+normal*(expanded+.05),normal,'bounce',True)
        elif aa>1e-12:
            bb=2*delta.dot(movement)
            discriminant=bb*bb-4*aa*cc
            if discriminant<0:continue
            fraction=(-bb-math.sqrt(discriminant))/(2*aa)
            if not 0<=fraction<=1:continue
            contact=start+movement*fraction
            normal=(contact-center).normalize()
            if movement.dot(normal)>=0:continue
            hit=(fraction,contact+normal*.05,normal,'bounce',False)
        else:
            continue
        if best is None or hit[0]<best[0]:best=hit
    return best


def touched_lava(start,end):
    """Sweep Oddish's body against the lava, including fast crossings."""
    movement=end-start
    for x,w,y,h in lava_zones+lava_blocks:
        enter,leave=0.0,1.0
        for origin,step,lo,hi in [(start.x,movement.x,x-23,x+w+23),(start.y,movement.y,y-23,y+h+23)]:
            if abs(step)<1e-10:
                if not lo<=origin<=hi:
                    leave=-1;break
            else:
                a,b=(lo-origin)/step,(hi-origin)/step
                enter=max(enter,min(a,b));leave=min(leave,max(a,b))
        if enter<=leave:return True
    return False


def damage_player(amount):
    global health,last_damage_time,state,rope,held,state_time
    if state!='play' or elapsed-last_damage_time<DAMAGE_COOLDOWN:
        return
    health=max(0,health-amount)
    last_damage_time=elapsed
    if health==0:
        state,rope,held,state_time='dead',None,False,0.0


def heal_over_time(dt):
    """Recover five health per second after three seconds without damage."""
    global health
    if state!='play' or health<=0 or health>=MAX_HEALTH:
        return
    healing_dt=max(0.0,min(dt,elapsed-last_damage_time-HEAL_DELAY))
    health=min(MAX_HEALTH,health+HEAL_RATE*healing_dt)


def damage_from_lava():
    damage_player(LAVA_DAMAGE)


def gravity():
    return GRAVITY*(GALAXY_GRAVITY_SCALE if course//5==4 else 1.0)


def point_segment_distance(point,a,b):
    delta=b-a
    d=delta.dot(delta)
    t=max(0,min(1,(point-a).dot(delta)/d)) if d>1e-10 else 0
    return point.distance_to(a+delta*t)


def rope_hits_alien(anchor,start,end,alien):
    # Current and previous rope edges plus their swept triangle.
    if min(point_segment_distance(alien,anchor,start),point_segment_distance(alien,anchor,end))<=24:
        return True
    def cross(a,b):return a.x*b.y-a.y*b.x
    area=cross(start-anchor,end-anchor)
    if abs(area)<1e-8:return False
    sides=(cross(start-anchor,alien-anchor),cross(end-start,alien-start),cross(anchor-end,alien-end))
    return all(v>=0 for v in sides) or all(v<=0 for v in sides)


def moving_contact(a0,a1,b0,b1,radius):
    return point_segment_distance(pygame.Vector2(0,0),a0-b0,a1-b1)<=radius


def update_hazards(dt,previous):
    global hazard_time,next_meteor,meteors
    if state!='play':return
    hazard_time+=dt
    if course//5==2:
        for shark in sharks:
            old=shark['pos'].copy()
            shark['pos'].x+=shark['direction']*shark['speed']*dt
            if shark['pos'].x>=shark['right']:
                shark['pos'].x=shark['right'];shark['direction']=-1
            elif shark['pos'].x<=shark['left']:
                shark['pos'].x=shark['left'];shark['direction']=1
            shark['pos'].y=shark['base_y']+math.sin(hazard_time*.7+shark['phase'])*12
            if moving_contact(previous,pos,old,shark['pos'],49):damage_player(SHARK_DAMAGE)
    elif course//5==4:
        if hazard_time>=next_meteor:
            sequence=int(hazard_time/METEOR_INTERVAL)
            next_meteor=hazard_time+METEOR_INTERVAL
            meteors.append({'pos':pygame.Vector2(camera+400+(sequence*173)%550,camera_y-70),
                            'vel':pygame.Vector2(-55-(sequence%3)*15,190),'life':9.0})
        survivors=[]
        for meteor in meteors:
            old=meteor['pos'].copy()
            new=old+meteor['vel']*dt
            meteor['life']-=dt
            if meteor['life']<=0:continue
            if moving_contact(previous,pos,old,new,42):
                damage_player(METEOR_DAMAGE)
                continue
            if sweep(old,new):continue
            meteor['pos']=new
            survivors.append(meteor)
        meteors=survivors


def defeat_aliens(start,end):
    """A rope swing hits along the whole movement segment, even at high speed."""
    global aliens,aliens_defeated
    if course//5!=4 or rope is None or state!='play':
        return 0
    movement=end-start
    length_squared=movement.dot(movement)
    survivors=[]
    defeated=0
    for alien in aliens:
        offset=alien['pos']-start
        fraction=max(0,min(1,offset.dot(movement)/length_squared)) if length_squared>1e-10 else 0
        closest=start+movement*fraction
        if closest.distance_to(alien['pos'])<=43 or rope_hits_alien(rope[0],start,end,alien['pos']):
            alien_bursts.append({'pos':alien['pos'].copy(),'age':0.0})
            defeated+=1
        else:
            survivors.append(alien)
    aliens=survivors
    aliens_defeated+=defeated
    return defeated


def update_aliens(dt,previous):
    global combat_time,projectiles
    if course//5!=4 or state!='play':return
    combat_time+=dt
    for alien in aliens:
        if combat_time+1e-9>=alien['next_shot']:
            alien['next_shot']=combat_time+ALIEN_FIRE_INTERVAL
            offset=pos-alien['pos']
            if .01<offset.length()<700:
                projectiles.append({'pos':alien['pos'].copy(),
                                    'vel':offset.normalize()*ALIEN_SHOT_SPEED,'life':10.0})
    remaining=[]
    for shot in projectiles:
        old=shot['pos'].copy()
        new=old+shot['vel']*dt
        shot['life']-=dt
        if shot['life']<=0 or sweep(old,new):continue
        # Relative-motion sweep catches a projectile even during a fast swing.
        relative=old-previous
        travel=(new-pos)-relative
        denom=travel.dot(travel)
        fraction=max(0,min(1,-relative.dot(travel)/denom)) if denom>1e-10 else 0
        if (relative+travel*fraction).length()<=29:
            damage_player(ALIEN_DAMAGE)
            continue
        shot['pos']=new
        remaining.append(shot)
    projectiles=remaining


def crossed_finish(start,end):
    if end.x<=start.x or not start.x<finish<=end.x:
        return False
    y=start.y+(end.y-start.y)*(finish-start.x)/(end.x-start.x)
    return FINISH_TOP<=y<=FINISH_BOTTOM


def finish_game():
    global state,rope,held,state_time
    state,rope,held,state_time='win',None,False,0.0
    key=str(course)
    bests[key]=min(elapsed,bests.get(key,float('inf')))
    try:
        save_path.parent.mkdir(parents=True,exist_ok=True)
        save_path.write_text(json.dumps(bests))
    except OSError:pass


def update(dt):
    global elapsed,camera,camera_y,state,rope,held,state_time
    state_time+=dt
    for burst in alien_bursts:
        burst['age']+=dt
    alien_bursts[:]=[burst for burst in alien_bursts if burst['age']<.55]
    if state!='play':return
    elapsed+=dt
    heal_over_time(dt)
    if held and rope is None:attach()
    if grounded_start:
        # Idle hops stay over the starting platform until the first click.
        vel.x=0
        vel.y+=gravity()*dt
        pos.x=110
        pos.y+=vel.y*dt
        floor=pads[0][2]-23
        if pos.y>=floor:
            pos.y=floor
            vel.y=-340
        return
    previous=pos.copy()
    if rope:
        anchor,length=rope
        radial=(pos-anchor).normalize()
        tangent=pygame.Vector2(-radial.y,radial.x)
        speed=vel.dot(tangent)+gravity()*tangent.y*dt
        speed=max(-MAX_SPEED,min(MAX_SPEED,speed))
        angle=math.atan2(radial.y,radial.x)+speed/length*dt
        next_radial=pygame.Vector2(math.cos(angle),math.sin(angle))
        proposed=anchor+next_radial*length
        hit=sweep(previous,proposed)
        if hit:
            # Reverse along the same rope arc, never stretch or teleport.
            # Contact does not multiply energy on successive simulation ticks.
            pos.update(previous)
            if hit[3]=='lava':
                damage_from_lava()
                rope,held=None,False
                pos.update(hit[1])
                vel.update(hit[2]*440)
            elif hit[3]=='ice' and not hit[4]:
                strength=bounce_strength()
                ice_speed=(BOUNCE_SPEED if strength is None else strength)*ICE_BOUNCE_FACTOR
                vel.update(tangent*(-math.copysign(ice_speed,speed)))
            elif hit[3]=='wall' or hit[4]:
                vel.update(0,0)
            else:
                strength=bounce_strength()
                if hit[3]=='ultra' and strength is not None:strength=MAX_SPEED
                magnitude=abs(speed)*.92 if strength is None else max(abs(speed)*.92,strength)
                vel.update(tangent*(-math.copysign(min(MAX_SPEED,magnitude),speed)))
        else:
            pos.update(proposed)
            vel.update(pygame.Vector2(-next_radial.y,next_radial.x)*speed)
    else:
        vel.y+=gravity()*dt
        limit_speed()
        proposed=pos+vel*dt
        hit=sweep(previous,proposed)
        if hit:
            _,where,normal,bumper,recovery=hit
            pos.update(where)
            inward=vel.dot(normal)
            if inward<0:
                if bumper=='lava':
                    damage_from_lava()
                    vel.update(vel-normal*inward+normal*440)
                    limit_speed()
                elif recovery or bumper=='wall':
                    vel.update(vel-normal*inward)
                elif bumper=='ice':
                    # A softer spring: retain tangential speed for an icy slide.
                    strength=bounce_strength()
                    ice_speed=(BOUNCE_SPEED if strength is None else strength)*ICE_BOUNCE_FACTOR
                    vel.update(vel-normal*inward+normal*ice_speed)
                    limit_speed()
                else:
                    # Fixed spring pads, with no persistent power accumulation.
                    strength=bounce_strength()
                    if bumper=='ultra' and strength is not None:strength=MAX_SPEED
                    reflected=-inward*.9 if strength is None else max(strength,-inward*.9)
                    vel.update(vel-normal*inward+normal*reflected)
                    limit_speed()
        else:pos.update(proposed)
    camera+=(max(0,pos.x-330)-camera)*min(1,dt*6)
    camera_y+=(min(0,pos.y-240)-camera_y)*min(1,dt*10)
    trail.append(tuple(pos));del trail[:-24]
    defeat_aliens(previous,pos)
    update_aliens(dt,previous)
    update_hazards(dt,previous)
    if touched_lava(previous,pos):
        damage_from_lava()
    if state=='dead':return
    if crossed_finish(previous,pos):finish_game()
    elif pos.y>800 or pos.x<-180:
        state,rope,held,state_time='dead',None,False,0.0


def text(label, xy, color=INK, face=font, center=False):
    image = face.render(label, True, color)
    world.blit(image, image.get_rect(center=xy) if center else xy)


def point(v):
    return round(v[0]-camera), round(v[1]-camera_y)


def oddish(center=None, scale=1.0):
    """Original blue Oddish design with five pointed leaves and a tiny smile."""
    sprite = pygame.Surface((110, 120), pygame.SRCALPHA)
    flutter = math.sin((pygame.time.get_ticks()/1000 if center is not None else elapsed) * 12) * 4
    for i, angle in enumerate([-65, -32, 0, 32, 65]):
        a = math.radians(angle + flutter)
        root = pygame.Vector2(55, 65)
        direction = pygame.Vector2(math.sin(a), -math.cos(a))
        side = pygame.Vector2(-direction.y, direction.x)
        tip = root + direction * 48
        mid = root + direction * 24
        pygame.draw.polygon(
            sprite,
            ['#448b39', '#61a644', '#79b94a', '#65aa40', '#4b9436'][i],
            [root, mid + side * 10, tip, mid - side * 10],
        )
        pygame.draw.line(sprite, '#387e38', root, tip, 1)
    for side in [-1, 1]:
        pygame.draw.ellipse(sprite, '#3d638e', (55 + side * 13 - 9, 95, 18, 10))
    pygame.draw.ellipse(sprite, '#476b96', (32, 61, 46, 42))
    pygame.draw.ellipse(sprite, '#729dbb', (34, 62, 42, 36))
    pygame.draw.ellipse(sprite, '#89b0c6', (39, 65, 23, 12))
    for side in [-1, 1]:
        pygame.draw.ellipse(sprite, '#372e45', (53 + side * 8, 77, 5, 7))
        pygame.draw.circle(sprite, 'white', (54 + side * 8, 78), 1)
        pygame.draw.ellipse(sprite, '#ba9db2', (52 + side * 14, 85, 6, 3))
    pygame.draw.arc(sprite, '#38425a', (51, 82, 8, 8), math.pi, 2 * math.pi, 2)
    # Keep the original body centered on the existing collision position.
    x,y=point(pos) if center is None else center
    if center is not None or elapsed-last_damage_time>=DAMAGE_COOLDOWN or int(elapsed*14)%2==0:
        if scale!=1.0:
            sprite=pygame.transform.smoothscale(sprite,(round(110*scale),round(120*scale)))
        world.blit(sprite,(round(x-55*scale),round(y-82*scale)))



def mountain_background():
    world.fill('#c7edf5')
    pygame.draw.circle(world, '#fff1a6', (930, 140), 48)
    first_cloud = math.floor(camera*.10/300)-1
    for i in range(first_cloud, first_cloud+7):
        cx = round(i*300-camera*.10)
        cy = 140+(i%3)*47
        for dx, dy, radius in [(0,0,23),(27,-12,32),(58,0,26)]:
            pygame.draw.circle(world, '#f7fcf5', (cx+dx,cy+dy),radius)
    for spacing, speed, base, color in [(410,.16,570,'#9ccbc4'),(340,.30,680,'#72b6a0')]:
        first_mountain = math.floor(camera*speed/spacing)-2
        for i in range(first_mountain, first_mountain+8):
            x = round(i*spacing-camera*speed)
            peak = 250+(i%3)*46 if spacing == 410 else 380+(i%2)*40
            pygame.draw.polygon(world,color,[(x-80,base),(x+spacing//2,peak),(x+spacing+80,base)])
            if spacing == 410:
                top=x+spacing//2
                pygame.draw.polygon(world,'#edf7e8',[(top,peak),(top-48,peak+62),(top-15,peak+50),(top+10,peak+67),(top+45,peak+59)])
    pygame.draw.rect(world,'#72b6a0',(0,680,1100,40))


def draw_background():
    region = course//5
    if region == 0:
        mountain_background()
    elif region == 1:
        world.fill('#d7f2ce')
        pygame.draw.circle(world,'#fff3a1',(940,150),52)
        for spacing,speed,y,color in [(430,.12,350,'#abd889'),(330,.25,465,'#79b969')]:
            first=math.floor(camera*speed/spacing)-2
            for i in range(first,first+9):
                x=round(i*spacing-camera*speed)
                pygame.draw.ellipse(world,color,(x,y+(i%3)*15,spacing+150,400))
        for i in range(math.floor(camera*.3/220)-1,math.floor(camera*.3/220)+7):
            x=round(i*220-camera*.3)
            pygame.draw.rect(world,'#8b7952',(x,425,13,105))
            for dx,dy,r in [(-22,0,35),(20,-6,37),(0,-30,40)]:
                pygame.draw.circle(world,'#4e9660',(x+dx,410+dy),r)
        pygame.draw.rect(world,'#79b969',(0,625,1100,95))
        for i in range(math.floor(camera*.4/65)-1,math.floor(camera*.4/65)+19):
            x=round(i*65-camera*.4);y=628+(i%4)*9
            pygame.draw.line(world,'#43885b',(x,y),(x,y+15),2)
            pygame.draw.circle(world,['#fff2a1','#f7c3d1','#f4f5dd'][i%3],(x,y),4)
    elif region==2:
        world.fill('#123e64')
        for y in range(0,720,60):
            pygame.draw.rect(world,(16,75-y//20,110-y//22),(0,y,1100,60))
        for i in range(6):
            x=round((i*250-camera*.12)%1500)-200
            pygame.draw.polygon(world,'#205374',[(x,0),(x+40,0),(x+220,720),(x+100,720)])
        for i in range(32):
            x=round((i*113-camera*.15)%1140)-20
            y=round(720-(elapsed*14+i*83)%740)
            pygame.draw.circle(world,'#6ac2ce',(x,y),3+i%4,1)
        pygame.draw.rect(world,'#537b75',(0,650,1100,70))
        for i in range(math.floor(camera*.3/110)-1,math.floor(camera*.3/110)+12):
            x=round(i*110-camera*.3)
            color='#4aaf9c' if i%2 else '#be7ca4'
            for stem in (-14,0,14):
                pygame.draw.lines(world,color,False,[(x+stem,680),(x+stem+math.sin(elapsed+i)*8,625),(x+stem-8,590+(i%3)*12)],6)
    elif region==4:
        world.fill('#11162f')
        for i in range(85):
            x=round((i*137-camera*(.06+(i%3)*.035))%1140)-20
            y=(i*79+i*i*7)%710
            pygame.draw.circle(world,['#f0edff','#a5d8ff','#d5aaff'][i%3],(x,y),1+i%2)
        first=math.floor(camera*.08/850)-1
        for i in range(first,first+4):
            x=round(i*850+600-camera*.08)
            pygame.draw.ellipse(world,'#64659d',(x-95,215,190,35),width=4)
            pygame.draw.circle(world,'#7467ad',(x,230),48)
            pygame.draw.circle(world,'#9383c4',(x-12,216),19)
        pygame.draw.circle(world,'#e8e5ff',(980,110),24)
    else:
        world.fill('#261f36')
        for spacing,speed,color in [(350,.10,'#3b2c45'),(260,.22,'#513346')]:
            first=math.floor(camera*speed/spacing)-2
            for i in range(first,first+9):
                x=round(i*spacing-camera*speed)
                pygame.draw.polygon(world,color,[(x,0),(x+spacing,0),(x+spacing//2,190+(i%3)*50)])
                pygame.draw.polygon(world,color,[(x-30,720),(x+spacing+40,720),(x+spacing//2,410+(i%3)*55)])
        for i in range(math.floor(camera*.15/540)-1,math.floor(camera*.15/540)+4):
            x=round(i*540-camera*.15)
            pygame.draw.rect(world,'#a8403f',(x,265,30,390),border_radius=12)
            pygame.draw.rect(world,'#f8793b',(x+9,275,10,380),border_radius=5)
        for i in range(20):
            x=round((i*89-camera*.12)%1140)-20
            y=620-((elapsed*30+i*47)%430)
            pygame.draw.circle(world,'#ffb85a',(x,round(y)),2)


def draw_rope():
    anchor,length=rope
    pygame.draw.line(world,'#4c8540',point(anchor),point(pos),3)
    direction=(pos-anchor).normalize()
    side=pygame.Vector2(-direction.y,direction.x)
    for i in range(1,min(80,int(length/25))):
        root=anchor+direction*(i*25)
        leaf_side=side*(1 if i%2 else -1)
        tip=root+leaf_side*13+direction*8
        middle=root+leaf_side*7+direction*4
        pygame.draw.polygon(world,'#8dca57' if i%2 else '#60a943',
                            [point(root),point(middle-direction*4),point(tip),point(middle+direction*4)])
        pygame.draw.line(world,'#397f39',point(root),point(tip),1)


def draw_obstacles():
    for shark in sharks:
        x,y=point(shark['pos']);d=shark['direction']
        pygame.draw.polygon(world,'#7092a6',[(x-d*23,y),(x-d*46,y-18),(x-d*46,y+18)])
        pygame.draw.ellipse(world,'#86aabb',(x-32,y-17,64,34))
        pygame.draw.ellipse(world,'#d1e5df',(x-25,y+2,49,12))
        pygame.draw.polygon(world,'#5d879c',[(x-11,y-11),(x+1,y-35),(x+13,y-10)])
        pygame.draw.circle(world,'#172d44',(x+d*21,y-5),3)
        pygame.draw.line(world,'#35566a',(x+d*20,y+7),(x+d*29,y+3),2)
    for meteor in meteors:
        x,y=point(meteor['pos'])
        backward=meteor['vel'].normalize()*-1
        tip=pygame.Vector2(x,y)+backward*55
        pygame.draw.polygon(world,'#f4793e',[(x-13,y-8),(tip.x,tip.y),(x+13,y+8)])
        pygame.draw.circle(world,'#ffca68',(x,y),20)
        pygame.draw.circle(world,'#79514a',(x,y),15)
        pygame.draw.circle(world,'#a97660',(x-5,y-4),5)

    for burst in alien_bursts:
        age=burst['age']
        x,y=point(burst['pos'])
        radius=round(12+age*70)
        pygame.draw.circle(world,'#d2f59b',(x,y),radius,2)
        for i in range(8):
            angle=i*math.pi/4
            px=x+math.cos(angle)*age*110
            py=y+math.sin(angle)*age*110+age*age*55
            pygame.draw.circle(world,'#b2ee8d' if i%2 else '#d9b7ff',(round(px),round(py)),max(1,round(5*(1-age/.55))))
    for x,w,y,h in steel_blocks:
        rx,ry=point((x,y))
        pygame.draw.rect(world,'#738297',(rx,ry,w,h),border_radius=5)
        pygame.draw.rect(world,'#dae4ed',(rx,ry,w,7),border_radius=3)
        pygame.draw.rect(world,'#465267',(rx,ry,w,h),width=2,border_radius=5)
        for offset in (8,w-8):
            pygame.draw.circle(world,'#d3dce5',(round(rx+offset),round(ry+h-8)),3)
    for alien in aliens:
        x,y=point(alien['pos'])
        pygame.draw.ellipse(world,'#6a7597',(x-24,y+9,48,13))
        pygame.draw.ellipse(world,'#9edf89',(x-17,y-19,34,34))
        for side in (-1,1):
            pygame.draw.ellipse(world,'#182840',(x+side*7-3,y-9,7,12))
        pygame.draw.line(world,'#d7ffb5',(x,y-18),(x+5,y-29),2)
        pygame.draw.circle(world,'#cd9fff',(x+5,y-30),4)
    for shot in projectiles:
        pygame.draw.circle(world,'#8c58c7',point(shot['pos']),9)
        pygame.draw.circle(world,'#eab0ff',point(shot['pos']),5)

    for x,w,y,h in lava_blocks:
        rx,ry=point((x,y))
        pygame.draw.rect(world,'#a92d23',(rx,ry,w,h),border_radius=5)
        pygame.draw.rect(world,'#ff9e33',(rx,ry,w,h),width=3,border_radius=5)
        for offset in range(12,int(h)-3,18):
            pygame.draw.lines(world,'#ffce66',False,[(rx+3,ry+offset),(rx+w*.6,ry+offset-5),(rx+w-3,ry+offset+3)],2)
    for x,w,y in ultra_pads:
        rx,ry=point((x,y))
        pygame.draw.rect(world,'#854fc2',(rx,ry,w,32),border_radius=8)
        pygame.draw.rect(world,'#f2b2ff',(rx,ry,w,7),border_radius=4)
        for dx in (18,w-18):
            pygame.draw.lines(world,'#ffffff',False,[(rx+dx-6,ry+22),(rx+dx,ry+14),(rx+dx+6,ry+22)],3)
        text('ULTRA',(rx+w/2-23,ry+11),'#ffffff',small)
    for x,w,y,h in ice_blocks:
        rx,ry=point((x,y))
        pygame.draw.rect(world,'#a6e3fa',(rx,ry,w,h),border_radius=7)
        pygame.draw.rect(world,'#dbf8ff',(rx,ry,w,8),border_radius=4)
        pygame.draw.rect(world,'#69bbdf',(rx,ry,w,h),width=2,border_radius=7)
        for dx in range(16,int(w)-14,32):
            pygame.draw.line(world,'#f0fcff',(rx+dx,ry+23),(rx+dx+12,ry+12),2)
    for center,radius in curves:
        p=point(center)
        pygame.draw.circle(world,'#b16836',p,radius)
        pygame.draw.circle(world,'#ffd074',p,radius,7)
        pygame.draw.circle(world,'#ffe7aa',(p[0]-radius//4,p[1]-radius//4),radius//5)
        pygame.draw.arc(world,'#fff4d0',(p[0]-18,p[1]-18,36,36),0,math.pi,3)
    for x,w,y,h in walls:
        rx,ry=point((x,y))
        pygame.draw.rect(world,'#465160',(rx,ry,w,h),border_radius=4)
        pygame.draw.rect(world,'#87929c',(rx,ry,w,6),border_radius=3)
        for offset in range(16,h-8,18):
            pygame.draw.line(world,'#697583',(rx+4,ry+offset),(rx+w-4,ry+offset),2)
    for x,w,y,h in lava_zones:
        rx,ry=point((x,y))
        pygame.draw.rect(world,'#e64e27',(rx,ry,w,h))
        pygame.draw.rect(world,'#ffc34e',(rx,ry,w,6))
        first=max(0,int((camera-x)/35)-1)
        last=min(int(w/35)+1,first+35)
        for i in range(first,last):
            px=x+i*35
            pygame.draw.circle(world,'#ff9e31',point((px,y+16+math.sin(elapsed*3+i)*3)),10)
        text('LAVA: -25 HEALTH',point((max(x+20,camera+25),y+32)),'#fff5c7',small)


HOME_PLAY=(95,558,330,58)


def level_button(index):
    return (510+(index%5)*99,207+(index//5)*86,83,48)


def contains(rect,point):
    x,y,w,h=rect
    return x<=point[0]<x+w and y<=point[1]<y+h


def window_to_world(window_pos):
    w,h=screen.get_size()
    factor=min(w/1100,h/720)
    return ((window_pos[0]-(w-1100*factor)/2)/factor,
            (window_pos[1]-(h-720*factor)/2)/factor)


def home_action(point):
    for i in range(TOTAL_LEVELS):
        if contains(level_button(i),point):return ('select',i)
    if contains(HOME_PLAY,point):return ('play',course)
    return None


def draw_home():
    world.fill('#d6efc9')
    t=pygame.time.get_ticks()/1000
    pygame.draw.circle(world,'#fff1aa',(1010,95),53)
    for x,y in [(65,133),(364,153),(880,135)]:
        for dx,dy,r in [(0,0,23),(25,-12,31),(57,0,23)]:
            pygame.draw.circle(world,'#f6fbee',(x+dx,y+dy),r)
    pygame.draw.ellipse(world,'#b1d590',(-240,365,1120,510))
    pygame.draw.ellipse(world,'#8abc76',(380,450,1050,430))
    pygame.draw.ellipse(world,'#76ab65',(-280,520,1050,410))
    for i in range(32):
        x=(i*97+31)%1100;y=628+(i%4)*20
        pygame.draw.line(world,'#50834a',(x,y),(x,y+12),2)
        pygame.draw.circle(world,['#fff0a2','#f4bfd3','#eef6d9'][i%3],(x,y),4)
    text('Oddish Adventures',(550,77),INK,big,True)
    text('A little leaf. A big adventure.',(550,125),'#5a7950',font,True)
    pygame.draw.ellipse(world,'#689c58',(170,442,165,24))
    hop=abs(math.sin(t*2.7))*24
    oddish((252,403-hop),2.8)
    text('Ready to swing?',(255,493),INK,font,True)
    text('25 courses. Five worlds. One leafy hero.',(255,524),'#345839',small,True)
    pygame.draw.rect(world,'#294c38',HOME_PLAY,border_radius=23)
    text(f'Play level {course+1}  >',(260,587),'#ffffff',font,True)
    text(LEVEL_NAMES[course],(260,642),'#234731',small,True)
    pygame.draw.rect(world,'#f8f7e9',(484,160,532,492),border_radius=24)
    labels=('MOUNTAINS  1–5','GRASSLAND  6–10','DEEP SEA  11–15','MAGMA CHAMBER  16–20','GALAXY  21–25')
    colors=('#709baa','#6aa158','#3b98a8','#c56a49','#8176b0')
    for region,label in enumerate(labels):
        text(label,(510,181+region*86),colors[region],small)
    for i in range(TOTAL_LEVELS):
        rect=level_button(i)
        selected=i==course
        pygame.draw.rect(world,colors[i//5] if selected else '#e5eadb',rect,border_radius=12)
        if selected:pygame.draw.rect(world,'#294c38',rect,width=2,border_radius=12)
        text(str(i+1),(rect[0]+rect[2]/2,rect[1]+26),'#ffffff' if selected else INK,font,True)
        if str(i) in bests:
            pygame.draw.circle(world,'#f1c95a',(rect[0]+rect[2]-11,rect[1]+11),4)
    text('Choose a level, then press Play.  |  Hold left-click to hook; release to fly.',(550,686),'#254c33',small,True)


def present():
    w,h=screen.get_size()
    factor=min(w/1100,h/720)
    image=pygame.transform.smoothscale(world,(max(1,int(1100*factor)),max(1,int(720*factor))))
    screen.fill(BG)
    screen.blit(image,image.get_rect(center=(w//2,h//2)))
    pygame.display.flip()


def draw():
    if state=='menu':
        draw_home()
        present()
        return
    draw_background()
    region=course//5
    magma = region == 3
    rock,edge,spring,cap = (
        ('#899ca5','#eff7ef','#718c9e','#e8f5fb'),
        ('#94704c','#69b54d','#75984a','#c9ec69'),
        ('#3c858a','#9fdcd3','#637b99','#b3dfcf'),
        ('#584357','#ee8549','#873e42','#ffb64d'),
        ('#718298','#dce9f5','#656b92','#b5befe'),
    )[region]
    draw_obstacles()
    for x, width, y in pads:
        pygame.draw.rect(world, rock, (x-camera, y-camera_y, width, 35), border_radius=10)
        pygame.draw.line(world, edge, point((x+12, y+2)), point((x+width-12, y+2)), 4)
    for x, width, y in boosts:
        pygame.draw.rect(world, spring, (x-camera,y-camera_y,width,32), border_radius=8)
        pygame.draw.rect(world, cap, (x-camera,y-camera_y,width,12), border_radius=5)
        for offset in (25,60,95):
            px,py=point((x+offset,y+24))
            pygame.draw.lines(world,'#fff1ba',False,[(px-6,py),(px,py-6),(px+6,py)],3)
    # Draw only the visible part of the tall gate, using the same bounds
    # as finish detection so high crossings count where the gate is shown.
    first=max(0,int((camera_y-FINISH_TOP)//20))
    last=min(math.ceil((FINISH_BOTTOM-FINISH_TOP)/20),int((camera_y+720-FINISH_TOP)//20)+1)
    for row in range(first,last):
        for col in range(2):
            y=FINISH_TOP+row*20
            height=min(20,FINISH_BOTTOM-y)
            pygame.draw.rect(world,'#ffffff' if (row+col)%2==0 else '#294738',
                             (finish-camera+col*10,y-camera_y,10,height))
    text('FINISH', point((finish-22, 500)), face=small)
    selected = target()
    for a in anchors:
        active = a == selected or (rope is not None and a == rope[0])
        pygame.draw.circle(world, '#f4d8b7' if active else '#e2e7d8', point(a), 27 if active else 19)
        pygame.draw.circle(world, ORANGE if active else GREEN, point(a), 12, 2)
        pygame.draw.circle(world, ORANGE if active else GREEN, point(a), 5)
    for i, p in enumerate(trail):
        pygame.draw.circle(world, '#b7cba2', point(p), max(1, i//8))
    if rope:
        draw_rope()
    oddish()
    if course>=20:
        text(f'HIT ALIENS WITH ODDISH OR THE LEAFY ROPE | REMAINING: {len(aliens)}', (550,180), '#d5f6b7', small, True)
    if course>=10:
        pygame.draw.rect(world,'#392c37',(390,115,220,20),border_radius=6)
        if health>0:
            pygame.draw.rect(world,'#80c965' if health>25 else '#f26a4b',(390,115,220*health/MAX_HEALTH,20),border_radius=6)
        hazard_label=(f'SHARK HIT -{SHARK_DAMAGE}' if course//5==2 else f'LAVA -{LAVA_DAMAGE}' if course//5==3 else f'GRAVITY 0.5x | METEOR -{METEOR_DAMAGE} | ALIEN -{ALIEN_DAMAGE}')
        text(f'HEALTH {math.ceil(health)}/{MAX_HEALTH} | '+hazard_label,(550,151),'#fff1d0',small,True)
    pygame.draw.rect(world, '#f5f2ea', (15,15,1070,90), border_radius=15)
    pygame.draw.rect(world, '#f5f2ea', (15,662,1070,40), border_radius=12)
    text('Oddish Adventures', (30, 25), face=font)
    text(f'{REGIONS[course//5]} — {LEVEL_NAMES[course]}', (33, 81), GREEN, small)
    text(f'COURSE  {course+1:02d} / 25', (700, 30))
    text(f'TIME  {elapsed:.1f}s', (910, 30))
    text(('SHORT HOPS','CLIMB & DESCEND','WIDE SWINGS','ZIGZAG BOUNCES','MIXED CHALLENGE')[course%5], (700,81), GREEN, small)
    combo=bounce_combo if elapsed-last_bounce_time<=COMBO_WINDOW else 0
    text(f'COMBO x{combo} | POWER {min(MAX_SPEED/POWER_SCALE,BASE_BOUNCE_POWER+max(0,combo-1)):g}', (630, 64), face=small)
    best = bests.get(str(course))
    text(f'BEST  {best:.1f}s' if best else 'BEST  --', (910, 63), face=small)
    text('Hold LEFT CLICK: hook | Release: fly | Click repeatedly: climb', (30, 677), face=small)
    text('R restart | M menu', (900, 677), face=small)
    if state == 'play' and elapsed < SWING_DELAY:
        text(f'Get ready! Hook unlocks in {SWING_DELAY-elapsed:.1f}s', (550, 130), center=True)
    if state == 'play' and grounded_start and elapsed >= SWING_DELAY:
        text('Left-click to leave the starting pad and swing!', (550, 130), center=True)
    if state != 'play':
        pygame.draw.rect(world, '#faf8f0', (300, 205, 500, 310), border_radius=24)
        title = {'menu': 'Meet your leafy pilot.', 'dead': 'Oops!', 'win': 'All 25 complete!' if course==24 else 'Beautiful flight!'}[state]
        text(title, (550, 270), face=big, center=True)
        message = f'Course complete in {elapsed:.1f} seconds.' if state == 'win' else 'Swing from hook to hook. Cross the checkered gate.'
        text(message, (550, 339), center=True)
        text('LEFT / RIGHT: course | 1: Mountains  2: Grassland  3: Deep Sea  4: Magma  5: Galaxy' if state=='menu' else ('Next: '+REGIONS[(course+1)//5] if state=='win' and course in (4,9,14,19) else 'Curves bounce. Dark walls stop. Ice slides + soft bounce. Combos: +1 power!'), (550, 375), face=small, center=True)
        pygame.draw.rect(world, INK, (395, 421, 310, 55), border_radius=25)
        text('Click or press ENTER to '+('replay' if state=='win' and course==24 else 'continue' if state=='win' else 'swing'), (550, 449), '#ffffff', small, True)
    present()


def menu_click(window_pos):
    return contains((395,421,310,55),window_to_world(window_pos))



def main():
    global course,held,rope
    reset(False)
    running=True
    accumulator=0.0
    while running:
        accumulator+=min(clock.tick(120)/1000,.05)
        for event in pygame.event.get():
            if event.type==pygame.QUIT:
                running=False
            elif event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_m):
                if state=='menu' and event.key==pygame.K_ESCAPE:
                    running=False
                else:
                    reset(False)
            elif event.type==pygame.KEYDOWN and event.key==pygame.K_r and state!='menu':
                reset()
            elif event.type==pygame.KEYDOWN and state=='menu' and event.key in (pygame.K_1,pygame.K_2,pygame.K_3,pygame.K_4,pygame.K_5):
                course={pygame.K_1:0,pygame.K_2:5,pygame.K_3:10,pygame.K_4:15,pygame.K_5:20}[event.key]
                reset(False)
            elif event.type==pygame.KEYDOWN and state=='menu' and event.key in (pygame.K_LEFT,pygame.K_RIGHT):
                course=(course+(1 if event.key==pygame.K_RIGHT else -1))%TOTAL_LEVELS
                reset(False)
            elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                if state=='menu':
                    action=home_action(window_to_world(event.pos))
                    if action:
                        if action[0]=='select':course=action[1]
                        else:reset()
                elif state=='play':press_hook()
                elif state_time>=.35 and menu_click(event.pos):
                    if state=='win':course=(course+1)%TOTAL_LEVELS
                    reset()
            elif event.type==pygame.KEYDOWN and event.key==pygame.K_RETURN and not getattr(event,'repeat',False):
                if state!='play' and state_time>=.35:
                    if state=='win':course=(course+1)%TOTAL_LEVELS
                    reset()
            elif event.type==pygame.MOUSEBUTTONUP and event.button==1:
                release_hook()
            elif event.type==pygame.WINDOWFOCUSLOST:
                release_hook()
        while accumulator>=FIXED_DT:
            update(FIXED_DT);accumulator-=FIXED_DT
        draw()
    pygame.quit()


if __name__=='__main__':
    main()
