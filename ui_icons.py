"""Original Tk icons; no external assets or emoji fonts."""
import tkinter as tk
import math

def icon(master,name,size=32,color="#35d4ff"):
    img=tk.PhotoImage(master=master,width=size,height=size)
    def dot(x,y):
        x=round(x*(size-1)/24);y=round(y*(size-1)/24);r=max(1,size//32)
        img.put(color,to=(max(0,x-r),max(0,y-r),min(size,x+r+1),min(size,y+r+1)))
    def line(*points):
        for (x,y),(u,v) in zip(points,points[1:]):
            n=max(1,math.ceil(math.hypot(u-x,v-y)*size/12))
            for i in range(n+1):dot(x+(u-x)*i/n,y+(v-y)*i/n)
    def box(x,y,u,v):line((x,y),(u,y),(u,v),(x,v),(x,y))
    def circle(x,y,r):
        line(*[(x+r*math.cos(i*math.tau/40),y+r*math.sin(i*math.tau/40)) for i in range(41)])
    if name=="film":
        box(3,5,21,19);line((7,5),(7,19));line((17,5),(17,19))
        for y in (9,15):line((3,y),(7,y));line((17,y),(21,y))
        line((10,9),(14,12),(10,15),(10,9))
    elif name=="ai":
        box(6,6,18,18);box(9,9,15,15)
        for i in (8,12,16):
            line((i,3),(i,6));line((i,18),(i,21));line((3,i),(6,i));line((18,i),(21,i))
    elif name=="folder":
        line((3,19),(3,5),(10,5),(13,8),(21,8),(21,19),(3,19));line((3,11),(21,11))
    elif name=="plug":
        line((9,3),(9,8));line((15,3),(15,8));line((6,8),(18,8),(18,12),(15,15),(12,15),(12,21));line((6,8),(6,12),(9,15),(12,15))
    elif name=="logs":
        line((5,3),(15,3),(20,8),(20,21),(5,21),(5,3));line((15,3),(15,8),(20,8))
        for y in (11,15,18):line((8,y),(16,y))
    elif name=="color":
        circle(12,12,9)
        for x,y in ((9,8),(15,8),(8,15),(15,15)):circle(x,y,1.3)
    elif name=="key":line((12,3),(21,12),(12,21),(3,12),(12,3))
    elif name=="audio":
        for x,h in ((4,3),(8,7),(12,10),(16,6),(20,3)):line((x,12-h),(x,12+h))
    elif name=="puzzle":
        line((4,4),(10,4),(10,8),(14,8),(14,4),(20,4),(20,10),(16,10),(16,14),(20,14),(20,20),(14,20),(14,16),(10,16),(10,20),(4,20),(4,14),(8,14),(8,10),(4,10),(4,4))
    elif name=="save":box(4,3,20,21);box(8,3,16,9);box(8,14,16,21)
    elif name=="export":line((12,3),(12,15));line((7,10),(12,15),(17,10));line((4,15),(4,21),(20,21),(20,15))
    elif name=="new":box(5,3,19,21);line((8,12),(16,12));line((12,8),(12,16))
    elif name=="undo":line((9,5),(3,11),(9,17));line((3,11),(15,11),(20,15),(20,20))
    elif name=="play":line((7,3),(21,12),(7,21),(7,3))
    elif name=="cut":circle(6,6,3);circle(6,18,3);line((8,8),(21,20));line((8,16),(21,4))
    elif name=="copy":box(4,4,15,16);box(9,8,20,21)
    elif name=="delete":line((4,6),(20,6));line((9,3),(15,3));line((6,6),(7,21),(17,21),(18,6))
    elif name=="left":line((15,5),(8,12),(15,19))
    elif name=="right":line((9,5),(16,12),(9,19))
    else:circle(12,12,8)
    return img
