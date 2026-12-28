import sys, importlib.util, pathlib, hashlib, json, struct
E=pathlib.Path('/srv/claude/ops/echo'); T=E/'installer-v1.0.4/tools'; sys.path.insert(0,str(T))
import doebrite_bootchain as d
s=importlib.util.spec_from_file_location('c',E/'techo5-dot/tools/linux/build-crumpet-image.py'); c=importlib.util.module_from_spec(s); s.loader.exec_module(c)
src=next((E/'installer-v1.0.4/private-backups').glob('root-adb-*/root-adb-boot.img')).read_bytes()
hdr,kern=c.parse_boot(src,'root-adb boot'); print('stub in kernel:',c.stub_of(kern[c.MTK_HDR:]))
rd=(E/'build/perm/ramdisk.cpio.gz').read_bytes(); assert len(rd)<=c.RAMDISK_MAX,len(rd)
img=c.boot_image(hdr,kern,rd); c.parse_boot(img,'ours'); (E/'build/perm/boot.img').write_bytes(img)
lk=(E/'nand-backups/stock-20261228/mtd2-lk_a.bin').read_bytes()
w,m=d.wrap_boot_image(img,lk,'a'); (E/'build/perm/boot_a-wrapped.bin').write_bytes(w); (E/'build/perm/boot_a.json').write_text(json.dumps(m,indent=1))
# the wrapper reproduces the image that boots today in slot B, byte for byte
wb,_=d.wrap_boot_image(src,lk,'b'); plan=json.loads(next((E/'installer-v1.0.4/private-backups').glob('root-adb-*/root-adb-plan.json')).read_text())
print('wrapper reproduces the working slot B image:',hashlib.sha256(wb).hexdigest()==plan['padded_boot_sha256'])
print('kernel same as slot B:',m['kernel_sha256']==plan['build']['doebrite_chainb']['kernel_sha256'],'ramdisk ok:',m['ramdisk_sha256']==hashlib.sha256(rd).hexdigest())
print('size',len(w),'sha256',m['image_sha256']); print(m['cmdline'])
