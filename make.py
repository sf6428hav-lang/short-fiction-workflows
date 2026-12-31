"""Rainwalk character for the supplied project. Requires Python and NumPy."""
import math, numpy as np, struct, json, collections
from pathlib import Path
pi=math.pi
sin,cos=np.sin,np.cos
def norm(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-14)
def arr(v):return np.asarray(v,dtype=float)
def mix(a,b,t):return a+(b-a)*t
def ease(t):
 t=np.clip(t,0,1);return t*t*(3-2*t)
def rgb(c):return np.array(list(bytes.fromhex(c)),float)/255 if isinstance(c,str) else arr(c)
def blend(a,b,t):return mix(rgb(a),rgb(b),np.asarray(t)[...,None])
def spline(points,t):
 p=arr(points);q=np.clip(arr(t),0,1)*(len(p)-1);i=np.minimum(q.astype(int),len(p)-2);u=(q-i)[...,None]
 a,b,c,d=p[np.maximum(0,i-1)],p[i],p[i+1],p[np.minimum(len(p)-1,i+2)]
 return b+u*.5*((c-a)+u*((2*a-5*b+4*c-d)+u*(-a+3*b-3*c+d)))
def xyz(a,b,c):return np.stack(np.broadcast_arrays(a,b,c),-1)
def grid(n,r,loop=True):return np.meshgrid(np.linspace(0,1,n,endpoint=not loop),np.linspace(0,1,r))
bones={}
def bone(key,pos,parent=None):bones[key]=(arr(pos),parent)
bone('Root',[0,0,0]);bone('Pelvis',[0,.81,0],'Root');bone('Chest',[0,1.01,0],'Pelvis')
bone('Head',[0,1.342,.012],'Chest');bone('Blink',[0,1.613,.267],'Head');bone('Bag',[-.18,.965,-.145],'Chest')
for side in [-1,1]:
 S=str(side)
 bone('Thigh'+S,[.096*side,.81,0],'Pelvis');bone('Shin'+S,[side*.103,.467,.018],'Thigh'+S)
 bone('Boot'+S,[.105*side,.115,0],'Shin'+S)
 bone('Arm'+S,[.187*side,1.242,0],'Chest');bone('Elbow'+S,[.248*side,1.008,.012],'Arm'+S)
 bone('Wrist'+S,[.292*side,.786,.06],'Elbow'+S)
boneIx={k:i for i,k in enumerate(bones)}
mesh=collections.defaultdict(list)
def surface(P,C,B,mat='cloth',loop=True,reverse=False):
 P=arr(P);r,n,_=P.shape
 V=P.reshape(-1,3)
 I=np.arange(r*n).reshape(r,n)
 a=I[:-1,:];b=np.roll(a,-1,axis=1)
 if not loop:a=a[:,:-1];b=b[:,:-1]
 F=np.stack([a,b,a+n,b,b+n,a+n],-1).reshape(-1,3)
 if reverse:F=F[:,::-1]
 vv=V[F];fn=np.cross(vv[:,1]-vv[:,0],vv[:,2]-vv[:,0])
 N=V*0
 for j in range(3):np.add.at(N,F[:,j],fn)
 N=norm(N)
 C=np.broadcast_to(rgb(C),P.shape).reshape(-1,3)
 J=np.zeros((len(V),4),dtype='uint8');W=np.zeros_like(J,dtype=float)
 if callable(B):B=B(P)
 if isinstance(B,str):B={B:1}
 for k,(joint,wt) in enumerate(B.items()):
  J[:,k]=boneIx[joint];W[:,k]=np.broadcast_to(wt,(r,n)).flatten()
 W/=W.sum(axis=1,keepdims=True)
 mesh[mat].append((V,N,C,J,W,F))
def ball(p,r,c,b='Head',m='cloth',n=16,h=10,rot=0):
 u,v=grid(n,h);a=u*2*pi;t=(v-.5)*(pi-.008);x=sin(a)*cos(t)*r[0];y=sin(t)*r[1]
 surface(xyz(x*cos(rot)-y*sin(rot),x*sin(rot)+y*cos(rot),cos(a)*cos(t)*r[2])+p,c,b,m)
def cord(ctrl,r,col,b='Chest',m='cloth',n=18,w=7):
 p=spline(ctrl,np.linspace(0,1,n));t=norm(np.gradient(p,axis=0))
 v=norm(np.cross(t[0],np.eye(3)[abs(t[0]).argmin()]));right=[]
 for ti in t:
  v=norm(v-ti*np.dot(ti,v));right.append(v)
 right=arr(right);up=np.cross(t,right)
 a=np.arange(w)[None,:,None]*2*pi/w
 if type(r) in [list,tuple]:r=np.interp(np.linspace(0,1,n),np.linspace(0,1,len(r)),r)[:,None,None]
 P=p[:,None,:]+r*(right[:,None,:]*cos(a)+up[:,None,:]*sin(a))
 surface(P,col,b,m)
def loft(ctrl,c,b='Chest',m='cloth',n=28,samples=None,extra=None,power=1):
 u,v=grid(n,samples or len(ctrl));a=u*2*pi
 values=arr(ctrl)[:,None,:] if samples is None else spline(ctrl,v)
 y,w,d,x,z=np.moveaxis(values,-1,0)
 def q(t):return np.sign(t)*np.abs(t)**power
 P=xyz(x+w*q(sin(a)),y,z+d*q(cos(a)))
 if extra:P,c=extra(P,a,v,c)
 surface(P,c,b,m)
def cross(p,lo,hi,j1,j2):
 t=ease((p[...,1]-lo)/(hi-lo));return {j1:1-t,j2:t}
def coatRig(p):return cross(p,.84,1.08,'Pelvis','Chest')
def skinRig(p):return cross(p,1.28,1.40,'Chest','Head')
# single continuous face surface
base=1.327;top=1.954
profile=arr([[.003,.005,.035],[.131,.138,.061],[.193,.182,.039],[.243,.219,.018],[.289,.245,.003],[.308,.255,0],[.311,.262,-.004],[.308,.262,-.008],[.286,.244,-.015],[.241,.209,-.022],[.159,.144,-.032],[.005,.005,-.045]])
def dims(y):return np.moveaxis(spline(profile,(y-base)/(top-base)),-1,0)
def gauss(x,y,x0,y0,w,h):return np.exp(-((x-x0)/w)**2-((y-y0)/h)**2)
def shape(x,y):
 ax=np.abs(x)
 return (.065*gauss(x,y,0,1.535,.039,.033)+.044*gauss(x,y,0,1.57,.035,.081)
   -.028*gauss(ax,y,.13,1.616,.088,.077)+.017*gauss(ax,y,.179,1.518,.078,.057)
   +.016*gauss(ax,y,.135,1.71,.105,.038)+.010*gauss(x,y,.0,1.447,.097,.028)
   +.008*gauss(x,y,0,1.381,.055,.029))
def facez(x,y):
 w,d,z=dims(y);q=np.sqrt(np.maximum(0,1-(x/w)**2))
 return z+q*d+shape(x,y)*ease(q*2.4)
u,v=grid(96,65);ang=2*pi*u;y=base+(top-base)*v;w,d,z=dims(y);x=w*sin(ang)
f=cos(ang)
P=xyz(x,y,z+d*f+shape(x,y)*ease(f*2.4))
color=blend('d49076','ffd7b2',(.48+.52*f)*(.45+.55*ease((y-1.32)/.13)))
color=blend(color,'eb725b',(.57*gauss(abs(x),y,.19,1.511,.074,.055)+.48*gauss(x,y,0,1.536,.041,.03))*ease(f*2.4))
color=blend(color,'974951',.39*gauss(abs(x),y,.13,1.634,.11,.094)*ease(f*3))
color=blend(color,'b9504b',.48*gauss(x,y,0,1.447,.078,.016)*ease(f*2))
color=blend(color,'b87d64',.48*ease((y-1.728)/.08))
surface(P,color,'Head','skin')
loft([[1.204,.065,.067,0,0],[1.333,.056,.053,0,0],[1.42,.068,.065,0,0]],'df9776',skinRig,'skin')
for s in [-1,1]:
 ball([s*.297,1.556,.005],[.044,.061,.035],'ec9e78','Head','skin',18,14,rot=-s*.24)
 ball([s*.312,1.559,.029],[.019,.039,.011],'b56451','Head','skin')
 def eye(a,t):
  xx=s*(.131+.093*cos(a)*t)
  yy=1.614+(.079+.003*sin(a))*sin(a)*t+.004*cos(a)*t
  return xyz(xx,yy,facez(xx,yy)+.007+.054*(1-t*t))
 u,v=grid(48,12);a=u*2*pi
 P=eye(a,v*.997+.003)
 surface(P,blend('fff8e8','c49786',.32*v**3+.29*v*np.maximum(0,sin(a))),'Blink','skin',reverse=s>0)
 for upper in [True,False]:
  a=np.linspace(0,pi,14)*(1 if upper else -1)
  p=eye(a,.985)+[0,0,.003]
  cord(p,[.003,.008,.0065,.003] if upper else [.003,.0026,.002,.001],'311923' if upper else '8f4541','Blink','skin',26)
  if upper:
   for j in range(3):
    p=eye(.29+.19*j,.966);cord([p,p+[s*.014,.011,.005],p+[s*(.03-j*.005),.023+j*.002,.001]],[.004,.003,.0005],'311923','Blink','cloth',7,5)
 u,v=grid(44,18);a=u*2*pi;rad=.055*v+.0001
 x=.119*s+rad*cos(a);y=1.614+rad*sin(a)
 xx=(x*s-.131)/.093;yy=(y-1.614-.004*xx)/.079;yy=yy/(1+.04*yy)
 z=facez(x,y)+.010+.054*(1-xx**2-yy**2)
 pigment=blend('542616','c7782f',.47-.46*sin(a)+.07*sin(a*19))
 pigment=blend(pigment,'1c111a',ease((v-.84)*10));pigment=blend(pigment,'120c18',1-ease((v-.60)*19))
 surface(xyz(x,y,z),pigment,'Blink','eye',reverse=True)
 for dx,dy,rad in [(-.017,.022,.010),(.014,-.022,.004)]:
  x=.119*s+dx;y=1.614+dy;xx=(x*s-.131)/.093;yy=(y-1.614-.004*xx)/.079
  ball([x,y,facez(x,y)+.013+.054*(1-xx**2-yy**2)],[rad,rad,rad*.6],'fffdfa','Blink','glint',10,6)
 x=arr([.048,.082,.137,.19,.23])*s;y=arr([1.723,1.746,1.763,1.759,1.733])+(0.014 if s==1 else -.01)
 cord(xyz(x,y,facez(x,y)+.005),[.002,.008,.009,.006,.001],'392235','Head','cloth',22,8)
 for j,(xx,yy,r) in enumerate([(.105,1.5,.004),(.135,1.514,.005),(.157,1.487,.004),(.201,1.504,.004),(.215,1.529,.005),(.178,1.520,.004),(.069,1.515,.004)]):
  x=xx*s;y=yy+.004*sin(j*2+s);ball([x,y,facez(x,y)+.001],[r,r*.95,r*.44],'a5553d','Head','skin',8,5)
 x=s*.021;y=1.514;ball([x,y,facez(x,y)],[.005,.002,.003],'a05040','Head','skin',9,6)
x=np.linspace(-.081,.082,22);y=1.444+.012*(x/.082)**2+.008*x/.082
cord(xyz(x,y,facez(x,y)+.002),[.001,.004,.003,.005,.001],'713035','Head','skin',27)
x=x[5:17];y=y[5:17]-.006
cord(xyz(x,y,facez(x,y)+.002),[.0005,.005,.004,.001],'de8471','Head','skin',19)
# asymmetrically parted bob, independently combed ridges and taper at the tips
def hair(a,t):
 # a runs around the head, t runs crown to cut edge
 side=ease((abs(a)-.76)/.43)
 cutoff=1.855-.123*np.sin((a+.46)*2.25)*.59
 cutoff=mix(cutoff,1.367+.033*cos(a*2.0)+.01*cos(a*7)+.009*sin(a*16)+.006*sin(a*27),side)
 y=2.007-(2.007-cutoff)*t
 theta=a-.49*(1-t)**1.8+.05*np.sin(5*t+a*3)*t
 q=(y-1.63)/.377
 radius=np.sqrt(np.maximum(.0001,1-np.maximum(q,0)**2))
 radius=radius*(1-.148*ease((1.54-y)/.19)-.036*t**18)
 ridge=.011*cos(17*a+t*4+.42*sin(a*13))+.006*sin(37*a+t*7)+.003*cos(a*73)
 radius=radius*(1+ridge)
 x=.365*radius*sin(theta)-.046*(1-t)**3
 z=-.026+.347*radius*cos(theta)-.025*ease((1.54-y)/.22)
 c=blend('101834','274982',.22+.62*radius+.15*np.sin(13*a+3*t))
 c=blend(c,'5d80af',np.clip(.26+.12*cos(a*61+t*8)+ridge*9,.04,.52)*np.exp(-((y-1.83-.032*cos(a*4))/.09)**2))
 c=blend(c,'0b1535',.61*t**6)
 return xyz(x,y,z),c
u,v=grid(160,33)
# coordinate progression from bottom edge to top
P,C=hair((u-.5)*2*pi, .0001+.9999*(1-v**1.65))
surface(P,C,'Head','hair')
B=P[0];P=np.stack([B*[.84,1,.84]+[0,.022,0],B*[.96,1,.96]+[0,-.006,0],B],0)
surface(P,'111932','Head','hair')
# flowing locks of different length emerging from the part
def lock(ctrl,width,depth,cc='2c4c88',tip='14244b',side=0):
 u,v=grid(14,24);a=2*pi*u
 p=spline(ctrl,v)
 tangent=norm(np.gradient(p,axis=0));out=norm(p-[0,1.642,-.057])
 w=norm(np.cross(tangent,out));h=np.cross(tangent,w)
 amp=(np.sin(pi*(v*.996+.002))**.78)*(1+.16*sin(v*2*pi))
 P=p+amp[...,None]*(w*(width*cos(a))[...,None]+h*(depth*sin(a))[...,None])
 c=blend(cc,tip,.27+.30*v-.19*sin(pi*v)+.14*sin(a*6+.6*v))
 c=blend(c,'547bb5',np.exp(-((p[...,1]-1.85)/.063)**2)*(.31+.22*cos(a*4)))
 surface(P,c,'Head','hair')
lock([[-.165,1.933,.117],[-.099,1.885,.232],[.066,1.816,.279],[.235,1.773,.211],[.322,1.635,.122]],.052,.021)
lock([[-.137,1.951,.120],[-.005,1.91,.218],[.159,1.837,.22],[.263,1.789,.175],[.334,1.658,.095]],.057,.022,'305591')
lock([[-.15,1.935,.135],[-.205,1.862,.187],[-.29,1.754,.16],[-.313,1.616,.147],[-.284,1.501,.122]],.044,.020)
for s in [-1,1]:
 lock([[.17*s,1.929,.107],[.294*s,1.801,.136],[.338*s,1.625,.129],[.316*s,1.49,.110],[.265*s,1.388,.053]],.051,.018)
 lock([[.18*s,1.927,.062],[.304*s,1.823,.05],[.357*s,1.652,.047],[.341*s,1.471,.019],[.275*s,1.366,-.016]],.054,.017,'284477')
# enamel winged hairpin
ctr=arr([-.288,1.789,.206])
def pin(t,h,z=0):return ctr+np.array([.67,.04,.73])*t+np.array([.19,.94,-.30])*h+np.array([-.69,.38,.63])*z
cord([pin(.016,-.065),pin(0,.022),pin(-.013,.043)],[.004,.008,.005],'e8a344','Head','brass',10,8)
for s in [-1,1]:
 for j in [-1,1]:
  path=[pin(0,.014),pin(s*.044,.015+j*.015,.005),pin(s*(.086+.009*j),.019+j*.039,.0)]
  cord(path,[.004,.015,.016,.009,.001],'5bc9c2' if j==1 else '328799','Head','silk',12,9)
ball(pin(-.01,.043,.003),[.012]*3,'a3ece4','Head','silk',12,8)
# raincoat silhouette, gathered folds bulging towards bottom edge
coat=[[.623,.270,.207,0,.008],[.62,.286,.223,0,.008],[.636,.288,.223,0,.008],
 [.72,.274,.203,0,.005],[.825,.246,.177,0,0],[.936,.208,.15,0,0],[1.011,.191,.137,0,.0],[1.112,.19,.142,0,.0],[1.21,.211,.145,0,.0],[1.258,.198,.125,0,0],[1.295,.15,.096,0,0],[1.306,.069,.065,0,0]]
def coatShape(P,a,v,c):
 theta=1+.028*cos(9*a+v*3)*(.6+.4*cos(a*3+1))+.017*cos(a*17-2*v)
 P[:,:,[0,2]]*=theta[...,None];P[:,:,1]+=(.009*sin(a*4)+.01*cos(3*a+1))*(1-v)**3
 C=blend('c27010','ffbf20',.78+.11*cos(a*2)+.13*sin(5*a+3*v)+.06*sin(11*a)+.04*cos(17*a))
 C=blend(C,'ad5010',.33*ease((v-.56)/.42)*(1-cos(a)**2))
 return P,C
loft(coat,'ffbc16',coatRig,'cloth',60,28,coatShape)
for yy,r,c in [(.637,.0045,'d57d11'),(.648,.002,'ffe182')]:
 ang=np.linspace(0,2*pi,90);tr=1+.024*cos(9*ang+.3)*(.6+.4*cos(ang*3+1))+.015*cos(ang*17)
 cord(xyz(.287*tr*sin(ang),yy+.007*sin(ang*4)+.008*cos(3*ang+1),.007+.222*tr*cos(ang)),r,c,coatRig,'cloth',104,5)
# collar knit & gathered hood
loft([[1.255,.096,.092,0,.0],[1.305,.093,.088,0,.003],[1.37,.081,.078,0,.007]],'873f38','Chest')
for y in [1.287,1.316,1.343]:
 x=.095-(y-1.285)*.17
 loft([[y,x,x-.004,0,.005],[y+.013,x-.001,x-.005,0,.005]],'ffe4ae','Chest')
loft([[1.039,.01,.02,0,-.165],[1.076,.129,.056,0,-.163],[1.21,.216,.103,0,-.153],[1.295,.194,.106,0,-.088],[1.316,.098,.077,0,-.017]],'e99014','Chest','cloth',38,16)
cord([[-.177,1.253,-.081],[-.168,1.198,-.201],[-.08,1.14,-.24],[0,1.13,-.25],[.135,1.166,-.217],[.215,1.256,-.11]],[.008,.019,.027,.019,.008],'ffb51b','Chest','cloth',34,10)
for s in [-1,1]:
 cord([[0,1.205,.156],[s*.057,1.232,.149],[s*.151,1.268,.105],[s*.19,1.269,.019],[s*.188,1.24,-.121],[s*.16,1.199,-.197]],[.007,.038,.042,.046,.038,.019],'ffc528','Chest','cloth',26,12)
cord([[.002,y,d+z+.003] for y,w,d,x,z in coat[2:9]],.012,'d98c16',coatRig,'cloth',24)
for y,d in [(.702,.223),(.819,.19),(.939,.161),(1.061,.15),(1.18,.158)]:
 b='Pelvis' if y<1 else 'Chest'
 ball([.0,y,d],[.019,.019,.012],'8e4e1c',b,'brass',14,8)
 ball([.0,y,d+.007],[.013,.013,.008],'f7c064',b,'brass',12,7)
for s in (-1,1):
 ctrl=[[s*.108,.834,.167],[s*.156,.811,.158],[s*.218,.786,.109]]
 cord(ctrl,.014,'e89312',coatRig,'cloth',13,9)
 cord(arr(ctrl)+[0,.007,.005],.005,'ffce54',coatRig,'cloth',12,6)
 cord([ctrl[0],[s*.096,.716,.211],[s*.158,.701,.188],[s*.224,.728,.126],ctrl[-1]],.0028,'e58e1b',coatRig,'cloth',20,5)
# crossbody band and satchel, set close against the hip
strap=[[.164,1.25,-.166],[.175,1.304,-.067],[.171,1.311,.029],[.14,1.28,.141],[.065,1.167,.175],[-.039,1.046,.165],[-.136,.934,.127],[-.213,.864,.084],[-.262,.811,-.029],[-.238,.814,-.141]]
back=[[.17,1.284,-.102],[.16,1.251,-.204],[.097,1.168,-.255],[.01,1.086,-.237],[-.083,1.012,-.174],[-.155,.927,-.168],[-.232,.851,-.167]]
for path in [strap,back]:
 cord(path,.020,'673337',coatRig,'leather',42,10)
 cord(arr(path)+([0,.007,.013] if path is strap else [0,.008,-.013]),.008,'a55439',coatRig,'leather',40,7)
loft([[.641,.085,.040,-.217,-.189],[.658,.128,.065,-.222,-.191],[.679,.138,.068,-.222,-.191],[.856,.129,.064,-.214,-.183],[.889,.111,.039,-.212,-.179],[.89,.004,.01,-.21,-.18]],'793033','Bag','leather',26,16,power=.4)
loft([[.751,.097,.019,-.225,-.246],[.768,.132,.024,-.22,-.245],[.864,.133,.025,-.217,-.241],[.898,.124,.054,-.215,-.21],[.90,.027,.015,-.21,-.21]],'a74333','Bag','leather',24,12,power=.45)
cord([[-.348,.853,-.258],[-.334,.775,-.262],[-.25,.765,-.268],[-.119,.77,-.266],[-.092,.855,-.254]],.003,'df9655','Bag','leather',25,6)
ball([-.22,.777,-.27],[.023,.024,.009],'dd9340','Bag','brass',16,9)
# sleeves, cuffs, hands, leggings and rain boots
for s in [-1,1]:
 S=str(s)
 arm='Arm'+S;elbow='Elbow'+S;wrist='Wrist'+S;thigh='Thigh'+S;shin='Shin'+S;boot='Boot'+S
 arig=lambda p:cross(p,.967,1.066,elbow,arm)
 lrig=lambda p:cross(p,.421,.512,shin,thigh)
 frig=lambda p:cross(p,.115,.219,boot,shin)
 def mirror(rows):return [[y,w,d,x*s,z] for y,w,d,x,z in rows]
 def wrinkle(P,a,v,c):
  return P,blend('de8513',c,.72+.18*cos(a*3+.8)+.13*sin(9*v+3*a))
 loft(mirror([[.787,.034,.04,.291,.06],[.786,.068,.065,.29,.057],[.823,.07,.071,.285,.051],[.935,.062,.065,.26,.022],[.991,.069,.065,.25,.016],[1.026,.066,.061,.243,.012],[1.116,.073,.076,.225,.004],[1.21,.08,.087,.202,0],[1.244,.071,.07,.192,.002],[1.271,.046,.044,.18,0],[1.276,.003,.004,.17,0]]),'ffbd1f',arig,'cloth',24,24,wrinkle)
 loft(mirror([[.789,.066,.068,.291,.06],[.805,.074,.074,.289,.057],[.825,.072,.073,.287,.052],[.829,.067,.068,.285,.051]]),'ee9818',elbow)
 ball([s*.337,.809,.105],[.01,.011,.011],'9d5322',elbow,'brass',10,6)
 loft(mirror([[.686,.016,.021,.302,.085],[.713,.033,.035,.304,.075],[.751,.035,.037,.298,.073],[.791,.027,.028,.29,.06],[.81,.028,.027,.289,.061]]),'f3b48b',wrist,'skin',18,10)
 for k in range(4):
  z=.055+k*.0145;end=.666-([0,.016,.019,.011][k])
  cord([[s*.302,.727,z],[s*.305,.697,z+.005],[s*.299,end+.005,z+.018],[s*.293,end,z+.022]],[.011,.011,.008,.003],'f5b68e',wrist,'skin',10,7)
  ball([s*.303,end+.008,z+.022],[.003,.007,.005],'347d9a',wrist,'silk',8,5)
 cord([[s*.298,.751,.089],[s*.281,.729,.119],[s*.275,.704,.125]],[.018,.016,.007],'ffbd91',wrist,'skin',10,7)
 loft(mirror([[.17,.044,.043,.105,0],[.295,.054,.049,.105,0],[.404,.051,.055,.105,.01],[.467,.052,.055,.103,.018],[.554,.061,.066,.102,.014],[.72,.077,.076,.097,0],[.819,.077,.08,.096,0]]),'242037',lrig,'cloth',18,21)
 for k in range(5):
  y=.324+k*.034
  loft(mirror([[y,.057,.059,.105,.002+(y-.32)*.1],[y+.015,.057,.060,.105,.002+(y-.32)*.1]]),'983836',lrig,'cloth',18)
 loft(mirror([[.042,.059,.112,.105,.041],[.057,.073,.125,.105,.05],[.099,.076,.122,.105,.049],[.136,.068,.10,.105,.029],[.181,.061,.062,.105,.001],[.206,.064,.059,.105,0],[.248,.063,.067,.105,.002],[.322,.076,.071,.105,.004],[.336,.073,.072,.105,.004],[.328,.058,.056,.105,.004]]),'ed9d12',frig,'rubber',24,23,power=.86)
 loft(mirror([[.004,.071,.122,.105,.05],[.012,.078,.133,.105,.05],[.037,.079,.133,.105,.05],[.052,.076,.132,.105,.05],[.052,.007,.01,.105,.05]]),'422d29',boot,'rubber',26,power=.78)
 loft(mirror([[.046,.08,.135,.105,.05],[.058,.08,.135,.105,.05]]),'d67f0d',boot,'rubber',26,power=.78)
 loft(mirror([[.31,.076,.072,.105,.005],[.318,.081,.078,.105,.005],[.34,.08,.077,.105,.006],[.34,.058,.056,.105,.005]]),'ffbf28',shin,'rubber',22)
# glTF 2.0 export, one skinned mesh with material batches
doc=dict(asset={'version':'2.0','generator':'Rainwalk puppet | project adaptation'},scene=0,scenes=[{'nodes':[0,len(bones)]}],nodes=[],skins=[],meshes=[],materials=[],bufferViews=[],accessors=[],animations=[])
blob=bytearray()
def put(a,dtype,kind,normalized=False):
 v=np.asarray(a,dtype=dtype)
 blob.extend(bytes((-len(blob))%4))
 dv={'buffer':0,'byteOffset':len(blob),'byteLength':v.nbytes};blob.extend(v.tobytes())
 doc['bufferViews'].append(dv)
 ac=dict(bufferView=len(doc['bufferViews'])-1,componentType={'f':5126,'B':5121,'H':5123,'I':5125}[dtype],count=len(v),type=kind)
 if kind in ['SCALAR','VEC3'] and dtype=='f':
  q=v.reshape(len(v),-1);ac.update(min=q.min(0).tolist(),max=q.max(0).tolist())
 if normalized:ac['normalized']=True
 doc['accessors'].append(ac)
 return len(doc['accessors'])-1
bind=[]
for key,(p,parent) in bones.items():
 node=dict(name=key,translation=(p-bones[parent][0] if parent else p).tolist())
 ch=[boneIx[k] for k,(_,pa) in bones.items() if pa==key]
 if ch:node['children']=ch
 doc['nodes'].append(node)
 inv=np.eye(4);inv[3,:3]=-p;bind.append(inv.ravel())
doc['skins'].append(dict(skeleton=0,joints=list(range(len(bones))),inverseBindMatrices=put(bind,'f','MAT4')))
doc['nodes'].append(dict(name='Rainwalk',mesh=0,skin=0))
pr=[]
rough={'skin':.72,'eye':.33,'glint':.6,'cloth':.68,'brass':.42,'hair':.56,'silk':.36,'rubber':.47,'leather':.62}
for k,L in mesh.items():
 V,N,C,J,W,F=zip(*L)
 F=np.concatenate([f+off for f,off in zip(F,np.cumsum([0]+list(map(len,V))))])
 V,N,C,J,W=map(np.concatenate,[V,N,C,J,W])
 assert len(V)<65535 and np.isfinite(N).all()
 C=np.clip(C,0,1)
 C=np.where(C<.04045,C/12.92,((C+.055)/1.055)**2.4)
 C=np.column_stack((np.round(C*255),np.full(len(C),255)))
 wt=np.round(W*255).astype('int32');wt[:,0]+=255-wt.sum(1);J[wt==0]=0
 attr={'POSITION':put(V,'f','VEC3'),'NORMAL':put(N,'f','VEC3'),'COLOR_0':put(C,'B','VEC4',True),'JOINTS_0':put(J,'B','VEC4'),'WEIGHTS_0':put(wt,'B','VEC4',True)}
 mat=dict(name=k,doubleSided=True,pbrMetallicRoughness=dict(metallicFactor=.48 if k=='brass' else .0,roughnessFactor=rough[k]))
 if k=='glint':mat.update(emissiveFactor=[.74,.68,.54])
 doc['materials'].append(mat);pr.append(dict(attributes=attr,indices=put(F.ravel(),'H','SCALAR'),material=len(pr)))
 print(k,len(V),len(F))
doc['meshes'].append(dict(name='Rainwalk',primitives=pr))
def quat(rx=0,ry=0,rz=0):
 a,b,c=np.array([rx,ry,rz])*.5
 return [sin(a)*cos(b)*cos(c)+cos(a)*sin(b)*sin(c),cos(a)*sin(b)*cos(c)-sin(a)*cos(b)*sin(c),cos(a)*cos(b)*sin(c)+sin(a)*sin(b)*cos(c),cos(a)*cos(b)*cos(c)-sin(a)*sin(b)*sin(c)]
for name,dur,frames,amt in [('Idle',4,96,0),('Walking',.86,32,1),('Running',.62,32,1.45)]:
 A=dict(name=name,samplers=[],channels=[]);values=collections.defaultdict(list)
 for i in range(frames+1):
  t=2*pi*i/frames;run=amt>1;walk=amt>0
  def rot(j,*angles):values[j,'rotation'].append(quat(*angles))
  def mov(j,x,y,z):values[j,'translation'].append((arr(doc['nodes'][boneIx[j]]['translation'])+[x,y,z]).tolist())
  if walk:
   mov('Pelvis',.013*sin(t),(-.025 if run else -.017)-(.04 if run else .021)*cos(t*2),.0)
   rot('Pelvis',.0,-.093*amt*cos(t),-.036*sin(t))
   rot('Chest',.153 if run else .037,.19*amt*cos(t),.025*sin(t))
   rot('Head',(-.095 if run else -.022)+.021*sin(t*2),-.075*amt*cos(t),.024*sin(t))
   rot('Bag',.12*sin(2*t-.6),-.095*amt*cos(t),-.08*amt*sin(t))
  else:
   mov('Pelvis',.012*cos(t),.008*sin(t*2),0)
   rot('Pelvis',.012*sin(t),.032*sin(t),-.013*cos(t))
   rot('Chest',.018*sin(2*t),.051*cos(t),.014*cos(t))
   rot('Head',.03*sin(2*t+.8),.148*sin(t-.45),.044*sin(t+.4))
   rot('Bag',.017*sin(2*t),.013*sin(t),-.02)
   k=1-.96*max(0,1-abs(i-31)/2,1-abs(i-79)/2)
   values['Blink','scale'].append([1,k,1])
  for s in [-1,1]:
   S=str(s)
   if not walk:
    rot('Thigh'+S,0,0,.015*cos(t));rot('Shin'+S,0);rot('Boot'+S,0,.09*s)
    rot('Arm'+S,.03*sin(2*t+s),0,s*(.041+.012*sin(2*t)))
    rot('Elbow'+S,-.071+.039*cos(t+s),0,0);rot('Wrist'+S,.05,0,0)
   else:
    a=t+(pi if s<0 else 0)
    thigh=-.47*amt*cos(a)-(.22 if run else .103)
    knee=(.26 if run else .14)+(.95 if run else .62)*max(0,-sin(a))**1.55+.16*max(0,sin(a))
    ankle=-(thigh+knee)*(.68+.26*sin(a))+.26*max(0,-sin(a))
    rot('Thigh'+S,thigh,0,.026*s);rot('Shin'+S,knee);rot('Boot'+S,ankle,.082*s)
    rot('Arm'+S,.48*amt*cos(a)+(.22 if run else .094),-.1*s,.085*s)
    rot('Elbow'+S,(-.79 if run else -.235)+.16*cos(a-.3),0,-.079*s);rot('Wrist'+S,.12,0,.03*s)
 # Place the actual skinned sole at ground level during stance and add run flight.
 def rotmat(q):
  x,y,z,w=q
  return arr([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],[2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],[2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])
 for frame in range(frames):
  world={'Root':(np.eye(3),np.zeros(3))}
  for joint,(pivot,parent) in list(bones.items())[1:]:
   M,O=world[parent]
   loc=values[joint,'translation'][frame] if (joint,'translation') in values else pivot-bones[parent][0]
   Q=rotmat(values[joint,'rotation'][frame]) if (joint,'rotation') in values else np.eye(3)
   world[joint]=(M@Q,O+M@loc)
  height=1
  for points,_,_,joints,_,_ in mesh['rubber']:
   mask=points[:,1]<.065
   if mask.any():
    joint=list(bones)[joints[0,0]];M,O=world[joint]
    height=min(height,((points[mask]-bones[joint][0])@M[1]+O[1]).min())
  lift=.063*max(0,cos(4*pi*frame/frames+.37))**2 if run else 0
  values['Pelvis','translation'][frame][1]+=lift-height+.002
 if walk:values['Blink','scale']=[[1,1,1]]*(frames+1)
 clock=put(np.linspace(0,dur,frames+1),'f','SCALAR')
 for (joint,path),seq in values.items():
  seq[-1]=seq[0];ac=put(seq,'f','VEC4' if path=='rotation' else 'VEC3')
  A['channels'].append(dict(sampler=len(A['samplers']),target=dict(node=boneIx[joint],path=path)))
  A['samplers'].append(dict(input=clock,output=ac))
 doc['animations'].append(A)
blob.extend(bytes((-len(blob))%4));doc['buffers']=[{'byteLength':len(blob)}]
h=json.dumps(doc,separators=(',',':')).encode();h+=b' '*((-len(h))%4)
Path('Rainwalk.glb').write_bytes(struct.pack('<4s4I',b'glTF',2,28+len(h)+len(blob),len(h),0x4e4f534a)+h+struct.pack('<II',len(blob),0x004e4942)+blob)

