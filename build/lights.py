"""lights.py TEXT  -> show TEXT (e.g. 12:34) on the clock and a 4-colour compass on the ring, via root adb."""
import sys, subprocess
SEG={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','-':'g',' ':''}
BASE=[2,9,18,25]           # techo5 Dot 4 map; being tested on doebrite
t=sys.argv[1]; f=[0]*36
if ':' in t: f[16]=f[17]=0x9b
for b,c in zip(BASE,t.replace(':','')):
    for s in SEG[c]: f[b+'abcdefg'.index(s)]=0x9b
ring=[(0,0,0)]*12
ring[0]=(120,0,0); ring[3]=(0,120,0); ring[6]=(0,0,120); ring[9]=(80,80,80)
clock=bytes(f).hex(); r=bytes(v for c in ring for v in c).hex()
C='/sys/bus/i2c/devices/0-0030'; R='/sys/bus/i2c/devices/0-003f'
cmd=(f"stop ledcontroller; stop displayd; sleep 1; echo 0 > {R}/boot_animation; echo {'80'*12} > {C}/brightness; "
     f"echo {clock} > {C}/frame; echo {r} > {R}/frame; sleep 1; cat {C}/frame {C}/brightness {R}/frame; "
     "getprop init.svc.ledcontroller; getprop init.svc.displayd")
print('want',clock,r,sep='\n'); print(subprocess.run(['adb','shell',cmd],capture_output=True,text=True))
