import array, math, subprocess, time, cmath
R=96000
a=array.array('h')
for i in range(R*3):
    e=min(1,i/4800,(R*3-i)/4800); v=int(3000*e*math.sin(2*math.pi*1000*i/R)); a.append(v); a.append(v)
open('/tmp/t.raw','wb').write(a.tobytes())
rec=subprocess.Popen('arecord -q -D hw:0,1 -f S32_LE -r 16000 -c 4 -d 5 -t raw --period-size=160 --buffer-size=1280 /tmp/m.raw'.split())
ref=subprocess.Popen('arecord -q -D hw:0,7 -f S16_LE -r 16000 -c 2 -d 5 -t raw --period-size=160 --buffer-size=1280 /tmp/r.raw'.split())
time.sleep(1)
p=subprocess.run('aplay -q -D hw:0,6 -f S16_LE -r 96000 -c 2 -t raw --period-size=2048 --buffer-size=12288 /tmp/t.raw'.split()); print('aplay rc',p.returncode)
print('mic rc',rec.wait(),'ref rc',ref.wait())
def show(f,t,c,full):
    d=array.array(t); d.frombytes(open(f,'rb').read())
    for ch in range(c):
        x=d[ch::c]
        def st(s):
            m=sum(s)/len(s); rms=math.sqrt(sum((v-m)**2 for v in s)/len(s))
            tone=abs(sum((v-m)*cmath.exp(-2j*math.pi*1000*i/16000) for i,v in enumerate(s)))/len(s)*math.sqrt(2)
            db=lambda q:round(20*math.log10(max(q,1e-9)/full),1)
            return db(rms),db(tone)
        print(f,'ch',ch,'quiet rms/1k',st(x[4000:12000]),'tone rms/1k',st(x[32000:40000]))
show('/tmp/m.raw','i',4,2**31); show('/tmp/r.raw','h',2,2**15)
