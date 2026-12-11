# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Editable gynecoid reference frames, pelvic basin, ligaments and uterus."""
from math import atan2, cos, exp, hypot, pi, radians, sin, sqrt

TILT = radians(29)
N = (0,cos(TILT),sin(TILT))
AP = (0,-sin(TILT),cos(TILT))
BELT = (
    (-76,12.6,22,2),(-73,20,30,1),(-69,38,40,0),(-60,53,47,-2),
    (-47,60,51,-1),(-30,63,55,-1),(-13,66,57,0),(0,69,58,0),
    (7,71,60,1),(16,78,65,2),
)
UTERUS = (
    (-67,0,-3,7.8,6.4),(-63,0,-2,10.7,8.0),(-57,0,-1,11.6,8.7),
    (-51,0,2,12.2,9.4),(-46,0,5,12.0,10.0),(-40,0,9,14.0,12.1),
    (-34,.8,15,20.0,14.6),(-27,1.2,21,24.2,17.1),
    (-19,1.0,24.5,27.0,17.6),(-12,.8,26,24.1,15.7),
    (-8,.6,26.2,17.4,11.6),(-6,.3,26.0,8.3,5.7),
)
CANAL = (
    (-65.0,0,-3,1.2,1.3),(-62,0,-2.2,2.1,2.1),(-57,0,-1.1,2.5,2.31),
    (-52,0,1.6,2.8,2.48),(-47,0,4.4,2.7,2.3),(-42,0,8.4,4.1,2.2),
    (-36,.6,13,6.6,2.30),(-29,.9,19,12.1,2.36),(-21,.8,23.1,17.6,2.50),
    (-15,.5,25.8,19.1,2.32),(-11,.4,25.6,12.6,1.80),(-9,.36,25.7,5.6,1.0),
)


def world(x, s, v):
    return (x*.001, (s*N[1]+v*AP[1])*.001, (s*N[2]+v*AP[2])*.001)


def gauss(t, center, width):
    d=atan2(sin(t-center),cos(t-center))
    return exp(-(d/width)**2)


def basin_ring(station, outer=False, count=80):
    s,rx,rv,dv=station
    ratio=max(0,min(1,(s+74)/88))
    result=[]
    for i in range(count):
        t=-2*pi*i/count
        front=gauss(t,pi/2,.53)
        back=gauss(t,-pi/2,.35)
        crest=abs(cos(t))**6
        laterality=cos(t)
        wave=(1+.045*cos(2*t+.06)+.027*cos(4*t-.08))
        # Preserve the measured AP endpoint positions in the exact brim plane.
        if s==0:
            wave=1+.021*cos(t)**2-.015*sin(2*t)**2
        local_x=(rx+(13.5+6.5*crest if outer else 0))*cos(t)*wave
        membrane=(gauss(t,.56,.30)+gauss(t,pi-.56,.30))*exp(-((s+37)/17)**2)
        local_v=(rv+(10.5+5.5*front+7.0*back if outer else 0))*sin(t)*wave+dv
        # Paired iliac wings rise superiorly with the anterior symphysis and posterior sacrum lower.
        h=s+(35.0*crest+4.2*back)*max(s,0)**2/256
        if s>0:
            local_x+=13.0*laterality*crest*(s/16)**2
        # Below the inlet the medial ischial spine and posterior pelvic floor approach the axis.
        local_x-=3.8*laterality*crest*exp(-((s+45)/10)**2)
        if not outer:
            pecten=(gauss(t,.74,.24)+gauss(t,pi-.74,.24))*exp(-(s/6.5)**2)
            arcuate=(gauss(t,-.23,.22)+gauss(t,pi+.23,.22))*exp(-(s/7.7)**2)
            local_x-=cos(t)*(2.25*pecten+1.6*arcuate)
            local_v-=sin(t)*(2.7*pecten+1.1*arcuate)
        if s==0:
            if abs(cos(t))<1e-9: local_x=0
        elif s<0 and s>-55:
            local_v+=4.2*back*exp(-((s+24)/19)**2)
        if s<-60:
            h+=4.7*front*exp(-((s+76)/12)**2)
        if outer:
            h-=4.5*(1-ratio)
            # Recess the obturator membranes while retaining a soft-tissue wall.
            local_x-=8.6*cos(t)*membrane
            local_v-=9.8*sin(t)*membrane
            # The lower lateral buttress and superior iliac flare separate
            # visually from the shallow suprasymphyseal groove.
            tuberosity=exp(-((s+63)/12)**2)
            local_x+=9.0*laterality*crest*tuberosity
            sacral_wedge=gauss(t,-pi/2,.37)*exp(-((s+20)/31)**2)
            local_v-=10.8*sacral_wedge
            symphysis=gauss(t,pi/2,.115)*exp(-((s+15)/14)**2)
            local_v-=3.3*symphysis
        # A shared monotone deformation creates the pubic arch without folding
        # the inner basin wall across the outer rami or closing the outlet.
        u=max(0,min(1,(local_v-5)/24))
        anterior=u*u*(3-2*u)
        h+=16.5*anterior*max(0,(-h-38)/44)**1.3
        result.append(world(local_x,h,local_v))
    return result


def uterine_rings(stations, layer="wall", ga6=False, count=64):
    result=[]
    for k,(s,x,v,rx,rv) in enumerate(stations):
        body=max(0,min(1,(s+45)/34))
        if ga6:
            s+=body*2.25
            rx*=1+.14*body
            rv*=1+.20*body if layer=="wall" else 1+.53*body
            v+=1.8*body
        ring=[]
        for i in range(count):
            t=-2*pi*i/count
            radial=1+.055*body*cos(3*t-.4)+.033*cos(2*t+.1)
            if layer=="lumen" and s<-43:
                radial+=.10*cos(5*t+s*.8)*exp(-((s+53)/11)**2)
            if layer=="lining":
                radial=1+.037*body*cos(3*t-.4)
            extent=0
            if layer=="wall" and k>=8:
                extent=2.8*body*(abs(cos(t))**6)*(k-7)/4
            ring.append(world(x+rx*radial*cos(t),s+extent,v+rv*radial*sin(t)))
        result.append(ring)
    return result


def lining_rings():
    rows=[]
    for s,x,v,rx,rv in CANAL:
        widening=1.2 if s<-43 else 2.5
        rows.append((s,x,v,rx+widening,rv+widening))
    first=rows[0]
    last=rows[-1]
    rows.insert(0,(first[0]-1.0,*first[1:]))
    rows.append((last[0]+1.3,*last[1:]))
    return uterine_rings(rows,"lining")


def subtract(a,b):
    return tuple(x-y for x,y in zip(a,b))


def unit(v):
    length=hypot(*v)
    return tuple(x/length for x in v)


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def line(start,end,f):
    return tuple((1-f)*a+f*b for a,b in zip(start,end))


def ribbon(points, widths, count=32):
    rings=[]
    for i,point in enumerate(points):
        direction=unit(subtract(points[min(i+1,len(points)-1)],points[max(0,i-1)]))
        tangent=unit(cross(direction,(0,1,0)))
        up=cross(tangent,direction)
        radius,depth=widths[i]
        ring=[]
        for k in range(count):
            t=-2*pi*k/count
            radial=1+.055*cos(t)+.11*cos(3*t)
            ring.append(tuple(p+.001*radial*(radius*cos(t)*u+depth*sin(t)*v)
                              for p,u,v in zip(point,tangent,up)))
        rings.append(ring)
    return rings


def ligament_endpoints():
    inner48=basin_ring(BELT[4])
    inner30=basin_ring(BELT[5])
    uterus=uterine_rings(UTERUS)
    return {
        "left_cardinal": (inner48[78],uterus[3][59]),
        "right_cardinal": (inner48[42],uterus[3][37]),
        "left_uterosacral": (inner30[14],uterus[3][9]),
        "right_uterosacral": (inner30[26],uterus[3][23]),
    }


def ligaments():
    result={}
    for name,(wall,cervix) in ligament_endpoints().items():
        # Insertion centers are close-clearance terminal surfaces, kept separate
        # so independent ligament geometry does not interpenetrate the shell.
        end0=line(wall,cervix,.012)
        end1=line(cervix,wall,.015)
        sx=1 if name.startswith("left") else -1
        if name.endswith("cardinal"):
            coords=[end0,world(sx*52,-46,10),world(sx*40,-46,10),
                    world(sx*28,-47,11),world(sx*17,-49,8),end1]
            widths=[(.14,.14),(4.0,2.5),(5.0,2.74),(4.5,2.4),(2.0,1.44),(.14,.14)]
        else:
            coords=[end0,world(sx*26,-36,-41),world(sx*22,-43,-27),
                    world(sx*15,-47,-17),world(sx*9,-50,-8),end1]
            widths=[(.14,.14),(3.15,1.85),(4.0,2.0),(3.15,1.65),(1.7,1.02),(.14,.14)]
        result[name]=ribbon(coords,widths)
    return result


def sac_rings():
    return [tuple(world(4.2+rx*cos(-2*pi*j/48),s,34.2+rv*sin(-2*pi*j/48))
                  for j in range(48))
            for s,rx,rv in ((-27.8,1,1),(-26.5,3.2,3),(-24.6,4.7,4.5),(-22,5.8,5.3),
                            (-19.2,5.7,5.2),(-17,4.8,4.6),(-15.2,3,3),(-14,1,.9))]
