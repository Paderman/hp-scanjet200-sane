import ctypes as c
from pathlib import Path
import threading, time, unittest
lib=c.CDLL(str(Path('tests/backend-test.so').resolve()))
I=c.c_int; H=c.c_void_p
class Params(c.Structure):
 _fields_=[('format',I),('last',I),('bpl',I),('width',I),('lines',I),('depth',I)]
class Device(c.Structure):
 _fields_=[('name',c.c_char_p),('vendor',c.c_char_p),('model',c.c_char_p),('type',c.c_char_p)]
for name,args in {
 'init':[c.POINTER(I),H], 'get_devices':[c.POINTER(c.POINTER(c.POINTER(Device))),I],
 'open':[c.c_char_p,c.POINTER(H)],'close':[H],'cancel':[H],
 'control_option':[H,I,I,H,c.POINTER(I)],'get_parameters':[H,c.POINTER(Params)],
 'start':[H],'read':[H,H,I,c.POINTER(I)],'set_io_mode':[H,I]
}.items():
 fn=getattr(lib,'sane_hp200_'+name);fn.argtypes=args;fn.restype=None if name in ('close','cancel') else I

class BackendTests(unittest.TestCase):
 def setUp(self):
  self.h=H();self.assertEqual(lib.sane_hp200_init(None,None),0)
  self.assertEqual(lib.sane_hp200_open(b'usb',c.byref(self.h)),0)
 def tearDown(self):lib.sane_hp200_close(self.h)
 def setword(self,i,v):
  val=I(v);info=I();rc=lib.sane_hp200_control_option(self.h,i,1,c.byref(val),c.byref(info))
  self.assertEqual(rc,0);return val.value,info.value
 def test_color_stream_crop_and_repeat(self):
  self.setword(3,10*65536);self.setword(4,5*65536)
  self.setword(5,40*65536);self.setword(6,30*65536)
  p=Params();self.assertEqual(lib.sane_hp200_get_parameters(self.h,c.byref(p)),0)
  self.assertEqual((p.width,p.lines,p.depth),(356,295,8))
  for _ in range(2):
   self.assertEqual(lib.sane_hp200_start(self.h),0)
   data=bytearray();buf=c.create_string_buffer(4093);n=I()
   while True:
    rc=lib.sane_hp200_read(self.h,buf,len(buf),c.byref(n))
    if rc==5:break
    self.assertEqual(rc,0);data.extend(buf.raw[:n.value])
   row=bytes(i%251 for i in range(p.bpl))
   self.assertEqual(bytes(data),row*p.lines)
   lib.sane_hp200_cancel(self.h)
 def test_gray_and_resolution_constraint(self):
  value=c.create_string_buffer(b'Gray');info=I()
  self.assertEqual(lib.sane_hp200_control_option(self.h,1,1,value,c.byref(info)),0)
  self.assertEqual(self.setword(2,5000)[0],2400)  # snaps to the highest listed
  self.setword(2,300)
  self.setword(6,2*65536);p=Params()
  lib.sane_hp200_get_parameters(self.h,c.byref(p))
  self.assertEqual((p.format,p.bpl),(0,2486))
  self.assertEqual(lib.sane_hp200_start(self.h),0)
  lib.sane_hp200_cancel(self.h)
  n=I();buf=c.create_string_buffer(32)
  self.assertEqual(lib.sane_hp200_read(self.h,buf,32,c.byref(n)),2)
 def test_cancel_during_start(self):
  result=[];t=threading.Thread(target=lambda:result.append(lib.sane_hp200_start(self.h)))
  t.start();time.sleep(.3);lib.sane_hp200_cancel(self.h);t.join(2)
  self.assertFalse(t.is_alive());self.assertEqual(result,[2])
 def setmode(self,mode):
  value=c.create_string_buffer(mode.encode(),16);info=I()
  self.assertEqual(lib.sane_hp200_control_option(self.h,1,1,value,c.byref(info)),0);return info.value
 def params(self):
  p=Params();self.assertEqual(lib.sane_hp200_get_parameters(self.h,c.byref(p)),0);return p
 def read_all(self):
  self.assertEqual(lib.sane_hp200_start(self.h),0)
  data=bytearray();buf=c.create_string_buffer(4096);n=I()
  while lib.sane_hp200_read(self.h,buf,len(buf),c.byref(n))==0:data.extend(buf.raw[:n.value])
  return bytes(data)
 def test_depth_16(self):
  self.setword(5,40*65536);self.setword(6,30*65536)  # 474x354 px at 300 dpi
  self.assertEqual(self.setword(7,16),(16,4))
  p=self.params();self.assertEqual((p.format,p.depth,p.bpl,p.lines),(1,16,474*6,354))
  self.assertEqual(len(self.read_all()),474*6*354)
  self.setmode('Gray');p=self.params();self.assertEqual((p.format,p.depth,p.bpl),(0,16,474*2))
  self.assertEqual(len(self.read_all()),474*2*354)
  val=I(12);self.assertEqual(lib.sane_hp200_control_option(self.h,7,1,c.byref(val),None),4)
 def test_lineart(self):
  lib.sane_hp200_get_option_descriptor.restype=c.c_void_p
  inactive=lambda i:bool(c.cast(lib.sane_hp200_get_option_descriptor(self.h,i),c.POINTER(I))[9]&32)  # cap after 3 pointers + type, unit, size
  self.assertEqual((inactive(7),inactive(8)),(False,True))
  thr=I(60*65536);self.assertEqual(lib.sane_hp200_control_option(self.h,8,1,c.byref(thr),None),4)
  self.assertEqual(self.setmode('Lineart')&2,2)  # SANE_INFO_RELOAD_OPTIONS
  self.assertEqual((inactive(7),inactive(8)),(True,False))
  self.assertEqual(self.setword(8,60*65536)[0],60*65536)
  val=I();lib.sane_hp200_control_option(self.h,8,0,c.byref(val),None);self.assertEqual(val.value,60*65536)
  self.setword(5,40*65536);self.setword(6,30*65536)
  for dpi,(w,h) in {300:(474,354),75:(119,89),600:(948,708)}.items():
   self.setword(2,dpi);p=self.params()
   self.assertEqual((p.format,p.depth,p.width,p.bpl,p.lines),(0,1,w,(w+7)//8,h))
   self.assertEqual(len(self.read_all()),(w+7)//8*h)
  val=I(16);self.assertEqual(lib.sane_hp200_control_option(self.h,7,1,c.byref(val),None),4)
  thr=I(101*65536);self.assertEqual(lib.sane_hp200_control_option(self.h,8,1,c.byref(thr),None),4)
  self.assertEqual(self.setmode('Gray')&2,2);self.assertEqual(self.params().depth,8)
 def test_invalid_geometry_and_single_open(self):
  self.setword(3,200*65536);self.setword(5,100*65536)
  self.assertEqual(lib.sane_hp200_start(self.h),4)
  h=H();self.assertEqual(lib.sane_hp200_open(b'usb',c.byref(h)),3)
  self.assertEqual(lib.sane_hp200_set_io_mode(self.h,1),1)

 def test_software_resolutions(self):
  self.setword(5,40*65536);self.setword(6,30*65536)  # 474x354 px at 300 dpi
  for dpi,size in {75:(119,89),100:(158,118),150:(237,177),200:(316,236),300:(474,354),600:(948,708),1200:(1896,1416),2400:(3792,2832)}.items():
   self.assertEqual(self.setword(2,dpi),(dpi,4))  # exact, RELOAD_PARAMS only
   p=Params();lib.sane_hp200_get_parameters(self.h,c.byref(p))
   self.assertEqual((p.width,p.lines,p.bpl),size+(size[0]*3,))
   val=I();lib.sane_hp200_control_option(self.h,2,0,c.byref(val),None)
   self.assertEqual(val.value,dpi)
   self.assertEqual(lib.sane_hp200_start(self.h),0)
   data=bytearray();buf=c.create_string_buffer(4096);n=I()
   while lib.sane_hp200_read(self.h,buf,len(buf),c.byref(n))==0:data.extend(buf.raw[:n.value])
   self.assertEqual(len(data),p.bpl*p.lines)
  # Unlisted values snap to the nearest listed resolution, never above 2400.
  self.assertEqual(self.setword(2,120),(100,5))
  self.assertEqual(self.setword(2,1000),(1200,5))
  self.assertEqual(self.setword(2,2000),(2400,5))
  self.assertEqual(self.setword(2,9600),(2400,5))

class BridgeScalingTests(unittest.TestCase):
 def test_downscale_matches_backend_size(self):
  import sys;sys.path.insert(0,str(Path('driver').resolve()))
  import numpy as np, sane_bridge as b
  img=np.full((354,472,3),200,np.uint8);img[:,:236]=10
  for dpi in (75,100,150,200):
   w,h=b.out_size(472,dpi),b.out_size(354,dpi)
   out=b.downscale(img,w,h)
   self.assertEqual((out.shape,out.dtype),((h,w,3),np.uint8))
   self.assertEqual((int(out[0,0,0]),int(out[-1,-1,2])),(10,200))
   self.assertEqual(b.downscale(img[:,:,0],w,h).shape,(h,w))
  self.assertEqual(b.out_size(1,75),1)
  self.assertEqual([b.hardware_dpi(d) for d in (75,150,300,600,1200,2400)],[300,300,300,600,1200,2400])
  self.assertEqual(b.out_size(474,600),948)

class DriverTests(unittest.TestCase):
 """Python driver without a scanner: captured programs and strip decoder."""
 @classmethod
 def setUpClass(cls):
  import sys;sys.path.insert(0,str(Path('driver').resolve()))
  import scanjet200;cls.m=scanjet200
 def test_programs_load(self):
  m=self.m
  for dpi in m.HW_DPIS:
   rows=m.page_rows(dpi)
   ops,blob=m.load_program(rows,dpi=dpi)
   self.assertEqual(ops[-1][0],'CO')  # ends with the scan start write
   _,_,_,off,n=ops[-1][1];self.assertEqual(bytes(blob[off:off+n]),b'\x0f\xff')
  self.assertEqual((m.width(600),m.page_rows(600),m.visible(600)),(5160,7016,4972))
  self.assertEqual((m.width(2400),m.page_rows(2400),m.visible(2400)),(20640,28064,19888))
  for dpi in m.HW_DPIS:self.assertLessEqual(m.X_OFFSET[dpi]+m.visible(dpi),m.width(dpi))
  with self.assertRaises(ValueError):m.load_program(10,dpi=4800)
 def test_calibration_passes_kept(self):
  """1200/2400: only the last (image) pass is patched; calibration passes
  keep their own line counts and every DRAM read waits for data ready."""
  m=self.m
  for dpi in (1200,2400):
   ops,blob=m.load_program(500,dpi=dpi);lincnt=[];regs={}
   for i,(kind,nums) in enumerate(ops):
    if kind=='CO' and nums[:2]==[4,0x83]:
     off,n=nums[-2:]
     for j in range(off,off+n-1,2):regs[blob[j]]=blob[j+1]
     if bytes(blob[off:off+n])==b'\x0f\xff':lincnt.append((regs[0x25]<<16)|(regs[0x26]<<8)|regs[0x27])
    if kind=='CO' and nums[:3]==[4,0x82,0]:k,w=ops[i-1];self.assertEqual((k,w[:2]),('WAIT',[0x100,0x81]));self.assertTrue(w[2]&1)
   self.assertGreater(len(lincnt),5);self.assertEqual(lincnt[-1],1500)
   self.assertTrue(all(v<300 for v in lincnt[:-1]),lincnt)
   self.assertTrue(any(k=='BI' for k,_ in ops) and any(k=='SLEEP' for k,_ in ops))
 def test_replay_wait_and_read(self):
  m=self.m
  sc=m.Scanner.__new__(m.Scanner)
  vals=iter([0x80,0x82,0x01]);sc.reg=lambda a:next(vals)
  self.assertEqual(sc.wait_reg(0x100,0x81,0x01),0x01)
  vals2=iter([0x80]*1000);sc.reg=lambda a:next(vals2)
  with self.assertRaises(RuntimeError):sc.wait_reg(0x100,0x81,0x01,timeout=0)
  sizes=[];sc.bi=lambda n,t:(sizes.append(n),b'x'*min(n,384))[1]
  self.assertEqual(len(sc.read_block(512)),384);self.assertEqual(sizes,[512])
 def test_motor_stop_wait(self):
  """After each calibration pass (01=81) replay waits until the motor stopped."""
  m=self.m;calls=[]
  sc=m.Scanner.__new__(m.Scanner)
  sc.co=lambda r,v,i,d:calls.append(('CO',bytes(d)))
  sc.ci=lambda *a:b'\x00\x55';sc.bo=lambda d:None;sc.read_block=lambda n:b''
  sc.wait_reg=lambda a,mask,val,timeout=60:calls.append(('WAIT',a,mask,val))
  import time as t;sleep=t.sleep;m.time.sleep=lambda s:None
  try:sc.replay(500,dpi=2400)
  finally:m.time.sleep=sleep
  stops=[i for i,c in enumerate(calls) if c==('CO',m.SCAN_STOP)]
  self.assertEqual(len(stops),26)  # one per calibration pass
  for i in stops:self.assertEqual(calls[i+1],('WAIT',0x101,1,0))
 def test_lines_register_patched(self):
  m=self.m
  for dpi in m.HW_DPIS:
   ops,blob=m.load_program(1234,dpi=dpi);regs={}
   for kind,nums in ops:
    if kind=='CO' and nums[:2]==[4,0x83]:
     off,n=nums[-2:]
     for i in range(off,off+n-1,2):regs[blob[i]]=blob[i+1]
   self.assertEqual((regs[0x25]<<16)|(regs[0x26]<<8)|regs[0x27],1234*3)
   if m.FEED[dpi] is not None:self.assertEqual((regs[0x3d]<<16)|(regs[0x3e]<<8)|regs[0x3f],m.FEED[dpi])
 def test_decode_strips_and_crop(self):
  import numpy as np, tempfile, os
  m=self.m;rows=m.STRIP+40;w=m.width(600)
  rng=np.random.default_rng(0)
  with tempfile.TemporaryDirectory() as tmp:
   raw=os.path.join(tmp,'f.raw');rng.integers(2000,60000,(rows,3,w)).astype('>u2').tofile(raw)
   cal=os.path.join(tmp,'calibration-600.npz')
   np.savez_compressed(cal,white=np.full((w,3),61000,np.float32),dark=np.full((w,3),1500,np.float32),dpi=np.array(600))
   full=m.decode(raw,rows,cal,600)
   self.assertEqual(full.shape,(rows,m.visible(600),3))
   self.assertTrue(np.array_equal(m.decode(raw,rows,cal,600,crop=(7,rows,30,900)),full[7:,30:900]))
   # each sensor line arrives mirrored
   planes=np.fromfile(raw,'>u2').reshape(rows,3,w)
   o=m.X_OFFSET[600];self.assertLessEqual(o+m.visible(600),w)
   ref=np.clip((planes[:,:,::-1].transpose(0,2,1)[:, o:o+m.visible(600)].astype(np.float32)-1500)/59500,0,1)
   self.assertLessEqual(int(np.abs(full.astype(int)-np.rint(np.where(ref<=.0031308,ref*12.92,1.055*ref**(1/2.4)-.055)*255)).max()),1)
   with self.assertRaises(ValueError):m.decode(raw,rows,cal,300)

class BridgeEndToEndTests(unittest.TestCase):
 """sane_bridge.main with a fake scanner: hardware pass, crop and output size."""
 def run_bridge(self,args):
  import sys,io,types,tempfile,os,numpy as np
  sys.path.insert(0,str(Path('driver').resolve()))
  import sane_bridge as b, scanjet200 as m
  calls=[];tmp=tempfile.mkdtemp()
  class Fake:
   def open(self):pass
   def close(self):pass
   def capture(self,rows,path,lamp_off=False,dpi=300):
    calls.append((rows,dpi));np.full((rows,3,m.width(dpi)),30000,'>u2').tofile(str(path))
  def cal(directory,dpi):
   path=Path(tmp)/('calibration-%d.npz'%dpi);w=m.width(dpi)
   np.savez_compressed(str(path),white=np.full((w,3),60000,np.float32),dark=np.zeros((w,3),np.float32),dpi=np.array(dpi))
   return path
  out=io.BytesIO();old=(sys.argv,sys.stdout,b.Scanner,b.calibration_path)
  sys.argv=['sane_bridge.py']+[str(a) for a in args];sys.stdout=types.SimpleNamespace(buffer=out)
  b.Scanner,b.calibration_path=Fake,cal
  try:
   b.main()
  finally:sys.argv,sys.stdout,b.Scanner,b.calibration_path=old
  import struct;magic,w,h,ch,depth=struct.unpack('<4sIIII',out.getvalue()[:20])
  self.assertEqual(magic,b'SJ21')
  bpl=(w+7)//8 if depth==1 else w*ch*depth//8
  self.assertEqual(len(out.getvalue()),20+bpl*h)
  self.pixels=out.getvalue()[20:]
  return calls,(w,h,ch,depth)
 def test_600_is_hardware_pass(self):
  calls,size=self.run_bridge([10,20,100,50,'Color',600])
  self.assertEqual(calls,[(140,600)]);self.assertEqual(size,(200,100,3,8))
 def test_big_frames_go_to_disk(self):
  import sys;sys.path.insert(0,str(Path('driver').resolve()))
  import sane_bridge as b
  self.assertIsNone(b.temp_dir(100,2400))       # 12 MB: default /tmp
  self.assertEqual(b.temp_dir(28064,2400),'/var/tmp')  # A4 at 2400 dpi: 3.5 GB
  self.assertIsNone(b.temp_dir(3508,300))       # A4 at 300 dpi: 54 MB
 def test_150_downscales_300_pass(self):
  calls,size=self.run_bridge([10,20,100,50,'Gray',150])
  self.assertEqual(calls,[(70,300)]);self.assertEqual(size,(50,25,1,8))
 def test_16_bit(self):
  """Raw 30000 of white 60000: linear .5, sRGB .7354 -> 48192 (8 bit: 188)."""
  import numpy as np
  for args,size in (([10,20,100,50,'Color',600,16,128],(200,100,3,16)),
                    ([10,20,100,50,'Gray',150,16,128],(50,25,1,16)),
                    ([10,20,100,50,'Color',300,16,128],(100,50,3,16))):
   calls,got=self.run_bridge(args);self.assertEqual(got,size)
   values=np.frombuffer(self.pixels,np.uint16)  # native byte order
   self.assertTrue(np.all(np.abs(values.astype(int)-48192)<=1),(args,values.min(),values.max()))
  self.run_bridge([10,20,100,50,'Gray',600,8,128])
  self.assertEqual(set(self.pixels),{188})
 def test_lineart(self):
  """Gray 188 stays white up to threshold 188 and is black (bit 1) from 189 on."""
  for threshold,byte in ((128,0),(188,0),(189,255)):
   calls,size=self.run_bridge([10,20,21,50,'Lineart',300,1,threshold])
   self.assertEqual(size,(21,50,1,1))
   # 21 px = 3 bytes per row; padding bits of the last byte stay 0
   self.assertEqual(self.pixels,bytes([byte,byte,byte&0xf8])*50)
  calls,size=self.run_bridge([10,20,100,50,'Lineart',75,1,200])
  self.assertEqual((calls,size),([(70,300)],(25,13,1,1)))
  self.assertEqual(self.pixels,b'\xff\xff\xff\x80'*13)
 def test_bad_arguments(self):
  for args in ([0,0,10,10,'Halftone',300],[0,0,10,10,'Lineart',300,8,128],
               [0,0,10,10,'Color',300,1,128],[0,0,10,10,'Gray',300,8,300]):
   with self.assertRaises(ValueError):self.run_bridge(args)

class ReminderTests(unittest.TestCase):
 """Reminder for old calibration profiles (hp200.conf calibration-max-age)."""
 def setUp(self):
  import sys,os,tempfile
  sys.path.insert(0,str(Path('driver').resolve()))
  import sane_bridge as b;self.b=b
  self.tmp=Path(tempfile.mkdtemp());self.sent=[]
  self.env={k:os.environ.get(k) for k in ('HP200_CONFIG','XDG_CACHE_HOME','XDG_CONFIG_HOME','HP200_LANG','DISPLAY')}
  os.environ.update(HP200_CONFIG=str(self.tmp/'hp200.conf'),XDG_CACHE_HOME=str(self.tmp/'cache'),
                    XDG_CONFIG_HOME=str(self.tmp/'config'),HP200_LANG='de',DISPLAY=':0')
  self.popen=b.subprocess.Popen;self.which=b.shutil.which
  b.subprocess.Popen=lambda args,**kw:self.sent.append((args,kw));b.shutil.which=lambda n:'/usr/bin/'+n
 def tearDown(self):
  import os
  self.b.subprocess.Popen=self.popen;self.b.shutil.which=self.which
  for k,v in self.env.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
 def profile(self,days_old,stamp=True):
  import numpy as np,time
  path=self.tmp/('p%d.npz'%days_old);extra={'created':np.array(time.time()-days_old*86400)} if stamp else {}
  np.savez_compressed(str(path),white=np.zeros(1),dark=np.zeros(1),dpi=np.array(600),**extra)
  return path
 def test_config(self):
  b=self.b
  (self.tmp/'hp200.conf').write_text('# comment\ncalibration-max-age 90  # three months\nother\n')
  self.assertEqual(b.read_config(),{'calibration-max-age':'90'})
  self.assertEqual(b.max_age_days(b.read_config()),90)
  self.assertEqual(b.max_age_days({}),180)
  self.assertEqual(b.max_age_days({'calibration-max-age':'x'}),180)
  self.assertEqual(b.read_config(str(self.tmp/'missing')),{})
  # the user's file (menu dialog) wins over the system file
  (self.tmp/'config/hp200-sane').mkdir(parents=True)
  (self.tmp/'config/hp200-sane/hp200.conf').write_text('calibration-max-age 0\n')
  self.assertEqual(b.max_age_days(b.read_config()),0)
 def test_status_for_dialog(self):
  import os
  b=self.b;os.environ['HP200_CALIBRATION_DIR']=str(self.tmp);dirs=b.PROFILE_DIRS;b.PROFILE_DIRS=()
  try:
   p=self.profile(42);p.rename(self.tmp/'calibration-600.npz')
   self.assertEqual(b.reminder_status().splitlines(),['max-age 180','300 -','600 42','1200 -','2400 -'])
  finally:
   b.PROFILE_DIRS=dirs;os.environ.pop('HP200_CALIBRATION_DIR')
 def test_reminder_once_a_day(self):
  import time
  b=self.b;old=self.profile(200)
  self.assertFalse(b.remind_old_profile(self.profile(100),600))
  self.assertTrue(b.remind_old_profile(old,600))
  self.assertEqual(len(self.sent),1)
  args,kw=self.sent[0]
  self.assertEqual(args[:3],['notify-send','--app-name=HP Scanjet 200/300','--icon=scanner'])
  self.assertEqual(args[3],'HP Scanjet 200/300: Kalibrierung ist alt')
  self.assertIn('600 dpi ist 200 Tage alt',args[4]);self.assertIn('hp200-calibrate 600',args[4])
  self.assertIs(kw['stdout'],b.subprocess.DEVNULL)  # never into the pixel pipe
  self.assertTrue(b.remind_old_profile(old,600));self.assertEqual(len(self.sent),1)  # same day
  self.assertTrue(b.remind_old_profile(old,600,now=time.time()+86401));self.assertEqual(len(self.sent),2)
 def test_reminder_off_and_old_profiles(self):
  import os,time
  b=self.b
  (self.tmp/'hp200.conf').write_text('calibration-max-age 0\n')
  self.assertFalse(b.remind_old_profile(self.profile(1000),600))
  (self.tmp/'hp200.conf').write_text('calibration-max-age 30\n')
  legacy=self.profile(0,stamp=False);t=time.time()-40*86400;os.utime(str(legacy),(t,t))
  self.assertTrue(b.remind_old_profile(legacy,300))  # no timestamp: file time
  os.environ['HP200_LANG']='xx';self.assertTrue(b.msg('old_profile',1,2,3).startswith('The calibration'))

def qt_available():
 import sys;sys.path.insert(0,str(Path('driver').resolve()))
 import hp200_settings as h
 return h.load_qt() is not None

@unittest.skipUnless(qt_available(),'Qt for Python (PySide6/PyQt6) not installed')
class SettingsWindowTests(unittest.TestCase):
 """Window of the menu entry, built offscreen with fake profiles and pkexec."""
 @classmethod
 def setUpClass(cls):
  import os,sys
  os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
  sys.path.insert(0,str(Path('driver').resolve()))
  import hp200_settings as h, sane_bridge as b
  cls.h,cls.b=h,b;cls.qt=h.load_qt()
  cls.app=cls.qt[2].QApplication.instance() or cls.qt[2].QApplication([])
 def setUp(self):
  import os,tempfile,time,numpy as np
  self.tmp=Path(tempfile.mkdtemp())
  self.env={k:os.environ.get(k) for k in ('HP200_CONFIG','XDG_CONFIG_HOME','HP200_CALIBRATION_DIR','HP200_LANG','PATH')}
  os.environ.update(HP200_CONFIG=str(self.tmp/'none.conf'),XDG_CONFIG_HOME=str(self.tmp/'config'),
                    HP200_CALIBRATION_DIR=str(self.tmp),HP200_LANG='de')
  self.dirs=self.b.PROFILE_DIRS;self.b.PROFILE_DIRS=()
  for dpi,days in ((300,10),(600,400)):  # 1200/2400 missing, 600 too old
   np.savez_compressed(str(self.tmp/('calibration-%d.npz'%dpi)),white=np.zeros(1),dark=np.zeros(1),
                       dpi=np.array(dpi),created=np.array(time.time()-days*86400))
 def tearDown(self):
  import os
  self.b.PROFILE_DIRS=self.dirs
  for k,v in self.env.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
 def test_geometry_progress_and_result(self):
  import numpy as np
  w=self.h.build_window(self.qt,'/usr/bin')
  self.assertTrue(w.measure_button.isEnabled())
  self.assertIn('sobald beide Messungen vorliegen',w.geo_reports['result'][1].text())
  class Fake:
   def __init__(self):self.data=b''
   def readAllStandardOutput(self):
    d,self.data=self.data,b'';return d
  w.geo_process=Fake();w.geo_output=[];w.geo_mode='scan'
  busy=w.geo_busy
  w.geo_process.data=b'PROGRESS 37 100\n';w.read_geometry_output()
  self.assertEqual((busy.maximum(),busy.value(),busy.format()),(100,37,'Scannen \u2026 37 %'))
  w.geo_process.data=b'PROGRESS 100 100\nRESULT 13.613 16.620 -0.127\n';w.read_geometry_output()
  self.assertEqual((busy.maximum(),busy.format()),(0,'Auswertung \u2026'))
  self.assertEqual(w.geo_output,['RESULT 13.613 16.620 -0.127'])
  w.geo_process=None
  gray=np.full((532,2486),250,np.uint8)
  # either order: first the sheet in the corner
  w.measured_result(0,{'RESULT':[11.746,9.312,-0.2],'PLACE':'corner'},gray);w.update_geometry()
  self.assertIn('Blatt in der Anschlagecke erkannt',w.geo_reports['scan'][0].text())
  self.assertIn('ganz an den gegen\u00fcberliegenden Rand',w.geo_reports['scan'][1].text())
  self.assertIn('11,75 mm',w.geo_steps['corner']['value'].text())
  self.assertEqual(w.geo_steps['corner']['right'].currentIndex(),1)   # pictures instead of the sketch
  self.assertIsNone(w.geo_result)
  # then away from it
  w.measured_result(0,{'RESULT':[13.613,16.62,-0.127],'PLACE':'offset','EDGES':[1.884,6.578,11.726,10.043]},gray)
  w.update_geometry()
  self.assertIn('Linie A 11,73 mm unter dem oberen, Linie B 10,04 mm',w.geo_steps['offset']['value'].text())
  self.assertIn('Tipp',w.geo_reports['scan'][1].text())   # only the tip is left
  self.assertIn('\u2713',w.geo_groups['scan'][0].title())
  pics=w.geo_steps['offset']['pictures']
  self.assertFalse(pics[0].pixmap().isNull());self.assertFalse(pics[1].pixmap().isNull())
  self.assertLessEqual(pics[0].pixmap().height(),112)
  d=w.zoom_picture('offset',1,show=False)   # click: large view
  self.assertEqual(d.windowTitle(),'Linie B')
  big=d.findChildren(self.qt[2].QLabel)[0].pixmap()
  self.assertGreater(max(big.width(),big.height()),400)
  self.assertIn('Vorl\u00e4ufiges Ergebnis',w.geo_reports['result'][0].text())   # one scan in the corner
  self.assertIsNone(w.geo_result)
  w.measured_result(0,{'RESULT':[11.746,9.312,-0.2],'PLACE':'corner'},gray)   # second one
  text=w.geo_reports['result'][1].text()
  self.assertIn('Oben: Der Scan beginnt genau an der Papierkante.',text)
  self.assertIn('Links: Ein Streifen von 0,73 mm des Blattes fehlt.',text)
  self.assertNotIn('nicht n\u00f6tig',text)
  self.assertEqual(w.geo_result,(0.02,-0.73))
  w.update_geometry();self.assertFalse(w.apply_button.isHidden())
  # a failed scan keeps both results
  w.measured_result(5,{'SKEW':[3.3]},None);w.update_geometry()
  self.assertIn('schr\u00e4g (3,3\u00b0)',w.geo_reports['scan'][1].text())
  self.assertEqual(w.geo_result,(0.02,-0.73))
  # only one edge: neither placement
  w.measured_result(0,{'RESULT':[13.0,10.0,-0.2],'PLACE':'partial','CORNER':[1.25,None]},gray)
  self.assertIn('Blatt liegt nicht richtig',w.geo_reports['scan'][0].text())
  self.assertIn('Oben ist die Papierkante zu sehen (1,25 mm',w.geo_reports['scan'][1].text())
  self.assertEqual(w.geo_result,(0.02,-0.73))
  # a second corner scan, sheet not quite flush: the smaller values count
  w.measured_result(0,{'RESULT':[12.21,9.69,-0.1],'PLACE':'corner'},gray)
  self.assertEqual(w.geo_corner,(11.746,9.312))
  self.assertIn('Kleinster Wert aus 3 Messungen',w.geo_steps['corner']['value'].text())
  self.assertEqual(w.geo_result,(0.02,-0.73))
  self.assertEqual(w.geo_reports['scan'][1].text(),'')
  # a better corner scan for B
  w.measured_result(0,{'RESULT':[11.8,9.9,-0.2],'PLACE':'corner'},gray)
  self.assertEqual(w.geo_corner,(11.746,9.312))
  w.geo_corner=None;w.geo_corner_count=0
  w.measured_result(0,{'RESULT':[11.746,10.0,-0.2],'PLACE':'corner'},gray)
  self.assertIn('nicht n\u00f6tig',w.geo_reports['result'][1].text())
  self.assertIsNone(w.geo_result);w.update_geometry();self.assertFalse(w.apply_button.isVisibleTo(w))
  w.close()
 def rows(self,w):
  t=w.table;return [[t.topLevelItem(i).text(c) for c in (0,2,3)]+[t.topLevelItem(i).checkState(0).name]
                    for i in range(t.topLevelItemCount())]
 def test_table_and_preselection(self):
  w=self.h.build_window(self.qt,'/usr/bin')
  self.assertEqual([r[:3] for r in self.rows(w)],[
   ['300 dpi (gilt auch für 75-200 dpi)','10 Tage','In Ordnung'],['600 dpi','400 Tage','Neu kalibrieren'],
   ['1200 dpi','–','Nicht kalibriert'],['2400 dpi','–','Nicht kalibriert']])
  self.assertEqual(w.selected(),{600,1200,2400})  # old or missing
  self.assertEqual(self.h.build_window(self.qt,'/usr/bin','all').selected(),{300,600,1200})
  w2=self.h.build_window(self.qt,'/usr/bin','reminder');self.assertEqual(w2.tabs.currentIndex(),1)
 def test_reminder_tab_saves(self):
  w=self.h.build_window(self.qt,'/usr/bin')
  self.assertTrue(w.reminder_buttons[180].isChecked())
  w.reminder_buttons[0].setChecked(True)  # never
  self.assertIn('calibration-max-age 0\n',(self.tmp/'config/hp200-sane/hp200.conf').read_text())
  self.assertEqual(w.reminder_status.text(),'Erinnerung an Neukalibrierung: Nie.')
  self.assertEqual(self.rows(w)[1][2],'In Ordnung')  # no reminder: 600 dpi no longer "old"
 def test_calibration_runs_with_progress(self):
  import os,stat
  QtCore=self.qt[0]
  fake=self.tmp/'bin';fake.mkdir()
  (fake/'pkexec').write_text('#!/bin/bash\nexec "$@"\n')
  (fake/'hp200-calibrate').write_text('#!/bin/bash\necho "$*" > %s/args\necho "PROGRESS 0 2 600"\necho "PROGRESS 1 2 600"\necho "PROGRESS 2 2"\necho "Kalibrierung gespeichert (600 dpi)."\n'%self.tmp)
  for f in fake.iterdir():f.chmod(0o755)
  os.environ['PATH']=str(fake)+':'+os.environ['PATH']
  w=self.h.build_window(self.qt,str(fake))
  for i in range(w.table.topLevelItemCount()):
   item=w.table.topLevelItem(i);hw=item.data(0,QtCore.Qt.ItemDataRole.UserRole)
   item.setCheckState(0,QtCore.Qt.CheckState.Checked if hw==600 else QtCore.Qt.CheckState.Unchecked)
  w.calibrate();self.assertFalse(w.start.isEnabled())
  self.assertTrue(w.process.waitForFinished(5000))
  self.app.processEvents()
  self.assertIsNone(w.process)
  self.assertEqual((self.tmp/'args').read_text().strip(),'--yes --progress --lang=de 600')
  self.assertEqual(w.status.text(),'Kalibrierung gespeichert (600 dpi).')
 def test_helpers(self):
  h=self.h
  self.assertEqual(h.parse_progress('PROGRESS 1 4 600'),(25,'600'))
  self.assertEqual(h.parse_progress('PROGRESS 4 4'),(100,None));self.assertIsNone(h.parse_progress('Kalibrierung'))
  dev=self.tmp/'usb/1-2';dev.mkdir(parents=True)
  (dev/'idVendor').write_text('03f0\n');(dev/'idProduct').write_text('1c05\n')
  self.assertTrue(h.scanner_connected(str(self.tmp/'usb')));self.assertFalse(h.scanner_connected(str(self.tmp/'none')))
  self.assertEqual(h.reminder_label(200),'Nach 200 Tagen')
  b=self.b
  self.assertEqual([b.days_text(n) for n in (0,1,2,10)],['0 Tag','1 Tag','2 Tage','10 Tage'])
  self.assertEqual([b.plural(n,'cs') for n in (0,1,2,4,5)],['other','one','few','few','other'])
  self.assertEqual([b.plural(n,'en') for n in (0,1,2)],['other','one','other'])
  self.assertEqual(h.version(),(Path('VERSION').read_text().strip()))

class Scanjet300Tests(unittest.TestCase):
 """Second model (03f0:1d05): own programs in data/300, same line format."""
 def setUp(self):
  import sys;sys.path.insert(0,str(Path('driver').resolve()))
  import scanjet200
  self.d=scanjet200;self.d.select_model(self.d.SCANJET_300)
  self.addCleanup(self.d.select_model,0x1c05)
 def starts(self,ops,blob):
  return [i for i,(k,n) in enumerate(ops) if k=='CO' and n[:2]==[4,0x83] and blob[n[3]:n[3]+n[4]]==self.d.SCAN_START]
 def test_one_start_at_the_end(self):
  for dpi in self.d.HW_DPIS:
   ops,blob=self.d.load_program(1,dpi=dpi)
   self.assertEqual(self.starts(ops,blob),[len(ops)-1])
 def test_startup_does_not_move(self):
  ops,blob=self.d.read_program('hp_init')
  self.assertTrue(ops);self.assertEqual(self.starts(ops,blob),[])
 def test_both_line_counts_and_feed(self):
  for dpi in self.d.HW_DPIS:
   for rows in (1,self.d.page_rows(dpi)):
    ops,blob=self.d.load_program(rows,dpi=dpi);last={}
    for k,n in ops:
     if k=='CO' and n[:2]==[4,0x83]:
      for i in range(n[3],n[3]+n[4]-1,2):last[blob[i]]=blob[i+1]
    value=lambda a:last[a]<<16|last[a+1]<<8|last[a+2]
    self.assertEqual((value(0x25),value(0x45),value(0x3d)),(rows*3,rows*3,self.d.FEED[dpi]))
 def test_geometry_survives_model_change(self):
  self.d.set_geometry(1.0,0);self.addCleanup(self.d.set_geometry,0,0)
  self.assertEqual(self.d.FEED[300],547+47)
  self.d.select_model(0x1c05);self.assertEqual(self.d.FEED[300],464+47)
 def test_colors_are_aligned(self):
  import numpy as np
  y=np.arange(40.0)[:,None];f=lambda v:np.sin(v/3)
  rgb=np.stack([f(y-1/3),f(y),f(y+1/3)],axis=-1)
  out=self.d.align_colors(rgb,2,2)
  self.assertEqual(out.shape,(36,1,3))
  self.assertLess(abs(out-out[...,1:2]).max(),.002)
  self.assertGreater(abs(rgb-rgb[...,1:2]).max(),.1)
  flat=np.full((1,5,3),.7);np.testing.assert_allclose(self.d.align_colors(flat,0,0),flat)
 def test_strips_and_crop_match_full_decode(self):
  import tempfile;import numpy as np
  rows=self.d.STRIP+30
  raw=np.random.default_rng(1).integers(5000,45000,(rows,3,self.d.width()),dtype=np.uint16).astype('>u2')
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'f.raw';raw.tofile(str(path));cal=Path(tmp)/'c.npz';n=self.d.width()
   np.savez(str(cal),white=np.full((n,3),46000.),dark=np.full((n,3),4000.),dpi=np.array(300))
   full=self.d.decode(path,rows,cal,bits=16)
   part=self.d.decode(path,rows,cal,crop=(100,rows,10,50),bits=16)
  np.testing.assert_array_equal(part,full[100:,10:50])
 def test_start_refused_when_not_home(self):
  s=self.d.Scanner.__new__(self.d.Scanner)
  for status,ok in ((0xcc,True),(0xc8,True),(0x40,False),(0xcd,False)):
   s.reg=lambda a,v=status:v
   if ok:s.check_home()
   else:self.assertRaises(RuntimeError,s.check_home)

class GeometryTests(unittest.TestCase):
 """Correction of the image start, analysis of the geometry test chart."""
 @classmethod
 def setUpClass(cls):
  import sys
  sys.path.insert(0,str(Path('driver').resolve()))
  import scanjet200 as s, hp200_geometry as g, sane_bridge as b
  cls.s,cls.g,cls.b=s,g,b
 def tearDown(self):
  self.s.set_geometry(0,0)
 def test_set_geometry(self):
  s=self.s
  s.set_geometry(-0.3,0.25)
  self.assertEqual(s.FEED,{300:450,600:391,1200:458,2400:458})
  self.assertEqual(s.X_OFFSET,{300:23,600:48,1200:94,2400:188})
  s.set_geometry(0,0);self.assertEqual(s.FEED,s.BASE_FEED);self.assertEqual(s.X_OFFSET,s.BASE_X_OFFSET)
  low,high=s.geometry_range();self.assertAlmostEqual(low,-20*25.4/300);self.assertEqual(high,3.0)
  for bad in ((3.5,0),(0,-2),(float('nan'),0)):
   with self.assertRaises(ValueError):s.set_geometry(*bad)
 def test_save_read_apply(self):
  import os,tempfile
  with tempfile.TemporaryDirectory() as d:
   old=os.environ.get('HP200_CALIBRATION_DIR');os.environ['HP200_CALIBRATION_DIR']=d
   try:
    self.assertEqual(self.b.read_geometry(),(0.0,0.0))
    self.g.main(['save','--dir',d,'--','-0.5','1.25'])
    self.assertEqual(self.b.read_geometry(),(-0.5,1.25))
    self.b.apply_geometry();self.assertEqual(self.s.FEED[300],464-24)
    with self.assertRaises(ValueError):self.g.main(['save','--dir',d,'--','5','0'])
    self.assertEqual(self.b.read_geometry(),(-0.5,1.25))  # unchanged
    (Path(d)/'geometry.conf').write_text('top-mm 9\n')  # invalid: ignored with a warning
    with self.assertLogs(level='WARNING'):self.b.apply_geometry()
    self.assertEqual(self.s.FEED,self.s.BASE_FEED)
    self.g.main(['reset','--dir',d]);self.assertFalse((Path(d)/'geometry.conf').exists())
   finally:
    if old is None:os.environ.pop('HP200_CALIBRATION_DIR')
    else:os.environ['HP200_CALIBRATION_DIR']=old
 def test_deviation_and_correction(self):
  g=self.g
  dev=g.deviation(11.85,11.71,12.0,12.0)
  self.assertAlmostEqual(dev[0],0.15);self.assertAlmostEqual(dev[1],0.29)
  self.assertEqual(g.corrected((0,0),dev),(-0.15,-0.29))
  self.assertEqual(g.corrected((0.5,0),(-4,-4)),(3.0,3.0))   # limited
  self.assertEqual(g.corrected((0,0),(0,5))[1],round(self.s.geometry_range()[0],2))

@unittest.skipUnless(qt_available(),'Qt for Python (PySide6/PyQt6) not installed')
class ChartTests(unittest.TestCase):
 """The printed chart, rendered at 300 dpi and cut like a scan, is measured back."""
 @classmethod
 def setUpClass(cls):
  import os,sys
  os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
  sys.path.insert(0,str(Path('driver').resolve()))
  import hp200_settings as h, hp200_geometry as g
  cls.h,cls.g=h,g;cls.qt=h.load_qt()
  cls.app=cls.qt[2].QApplication.instance() or cls.qt[2].QApplication([])
  QtGui=cls.qt[1]
  img=QtGui.QImage(2480,3508,QtGui.QImage.Format.Format_Grayscale8)
  img.setDotsPerMeterX(round(300/0.0254));img.setDotsPerMeterY(round(300/0.0254));img.fill(255)
  for lang in ('de','cs','en'):  # every language: no text may disturb the lines
   os.environ['HP200_LANG']=lang
   h.draw_chart(cls.qt,img)
  os.environ.pop('HP200_LANG')
  import numpy as np
  ptr=img.constBits()
  if hasattr(ptr,'setsize'):  # PyQt6 returns a pointer without a size
   ptr.setsize(img.sizeInBytes())
  cls.page=np.frombuffer(ptr,np.uint8,img.sizeInBytes()).reshape(3508,img.bytesPerLine())[:,:2480].copy()
 def scan(self,top_mm,left_mm):
  """Like the scanner: the image starts top_mm/left_mm into the sheet (negative: beyond it)."""
  import numpy as np
  px=300/25.4;page=np.pad(self.page,((120,0),(120,0)),constant_values=230)  # glass/lid beyond the sheet
  y,x=120+round(top_mm*px),120+round(left_mm*px)
  return page[y:y+532,x:x+2486]
 def test_measured_back(self):
  for top,left in ((0,0),(0.85,-0.6),(-1.5,2.0)):
   a,b,skew=self.g.analyse(self.scan(top,left))
   dev=self.g.deviation(a,b,12.0,12.0)
   self.assertAlmostEqual(dev[0],round(top*300/25.4)*25.4/300,delta=0.05)
   self.assertAlmostEqual(dev[1],round(left*300/25.4)*25.4/300,delta=0.05)
   self.assertAlmostEqual(skew,0,delta=0.05)
 def test_print_ignores_dialog_margins(self):
  """The print dialog sets margins of 0.17 in and turns full page off: the lines stay at 12 mm."""
  import tempfile,subprocess,numpy as np
  QtCore,QtGui,QtW=self.qt;P=self.h.load_print_support()
  w=self.h.build_window(self.qt,'/usr/bin')
  with tempfile.TemporaryDirectory() as d:
   out=str(Path(d)/'chart.pdf')
   class Dialog:
    def __init__(self,printer,parent):self.printer=printer
    def exec(self):
     self.printer.setOutputFormat(P.QPrinter.OutputFormat.PdfFormat);self.printer.setOutputFileName(out)
     self.printer.setPageMargins(QtCore.QMarginsF(12.24,12.24,12.24,12.24),QtGui.QPageLayout.Unit.Point)
     self.printer.setFullPage(False)
     return QtW.QDialog.DialogCode.Accepted
   w.print_chart(Dialog)
   try:subprocess.run(['pdftoppm','-r','300','-gray','-singlefile',out,str(Path(d)/'p')],check=True)
   except FileNotFoundError:self.skipTest('pdftoppm not installed')
   try:from PIL import Image
   except ImportError:self.skipTest('Pillow not installed')
   page=np.asarray(Image.open(str(Path(d)/'p.pgm')))
  a,b,skew=self.g.analyse(page[:532,:2486])
  self.assertAlmostEqual(a,12.0,delta=0.1);self.assertAlmostEqual(b,12.0,delta=0.1)
  w.close()
 def test_chart_page_is_full_page(self):
  """A printer keeps its minimum margins unless the layout is in full page mode."""
  QtCore,QtGui,QtW=self.qt;P=self.h.load_print_support()
  w=self.h.build_window(self.qt,'/usr/bin')
  pr=P.QPrinter(P.QPrinter.PrinterMode.HighResolution)
  w.chart_device_page(pr)
  self.assertTrue(pr.fullPage())
  self.assertEqual(pr.pageLayout().mode(),QtGui.QPageLayout.Mode.FullPageMode)
  self.assertEqual(pr.pageLayout().paintRect(QtGui.QPageLayout.Unit.Millimeter).topLeft(),QtCore.QPointF(0,0))
  w.close()
 def linear(self,top_mm,left_mm):
  """Brightness without clipping like the scanner: lid 0.92, paper 1."""
  import numpy as np
  px=300/25.4;page=np.pad(self.page.astype(np.float32)/255,((120,0),(120,0)),constant_values=0.92)
  y,x=120+round(top_mm*px),120+round(left_mm*px)
  return page[y:y+532,x:x+2486]
 def test_paper_edges(self):
  import numpy as np
  for top,left in ((-1.9,-6.5),(-1.0,-3.0)):  # sheet away from the corner
   gray=self.scan(top,left);r=self.g.analyse_edges(gray,self.linear(top,left))
   step=25.4/300
   self.assertAlmostEqual(r['edge_top'],round(-top*300/25.4)*step,delta=0.05)
   self.assertAlmostEqual(r['edge_left'],round(-left*300/25.4)*step,delta=0.05)
   self.assertAlmostEqual(r['paper_a'],12.0,delta=0.05);self.assertAlmostEqual(r['paper_b'],12.0,delta=0.05)
  with self.assertRaises(self.g.EdgeError):   # in the corner: no edge in the image
   self.g.analyse_edges(self.scan(0.2,0.3),self.linear(0.2,0.3))
  self.assertEqual(self.g.corner_edges(self.scan(0.2,0.3),self.linear(0.2,0.3),12.0-0.2),(None,None))
  top,left=self.g.corner_edges(self.scan(-1.5,0.3),self.linear(-1.5,0.3),13.5)   # 1.5 mm away at the top
  self.assertAlmostEqual(top,round(1.5*300/25.4)*25.4/300,delta=0.05);self.assertIsNone(left)
 def test_skewed_sheet(self):
  """A sheet 3 degrees askew is reported as askew, not as "chart not found"."""
  import numpy as np
  from PIL import Image
  page=np.pad(self.page,((300,0),(300,0)),constant_values=230)
  turned=np.asarray(Image.fromarray(page).rotate(3,resample=Image.BILINEAR,fillcolor=230,center=(300,300)))
  with self.assertRaises(self.g.SkewError) as caught:self.g.analyse(turned[300-20:300-20+532,300-60:300-60+2486].copy())
  self.assertAlmostEqual(abs(caught.exception.angle),3.0,delta=0.2)
  a,b,skew=self.g.analyse(self.scan(0.2,0.3))   # straight: as before
  self.assertAlmostEqual(skew,0,delta=0.05)
 def test_wrong_way_round(self):
  import numpy as np
  with self.assertRaises(self.g.ChartError):self.g.analyse(np.full((532,2486),250,np.uint8))
  with self.assertRaises(self.g.ChartError):self.g.analyse(self.page[::-1,::-1][:532,:2486].copy())
 def test_result_texts(self):
  import os
  os.environ['HP200_LANG']='de'
  try:
   fmt=lambda v:('%.2f'%v).replace('.',',')
   self.assertEqual(self.h.geometry_texts((0.15,-0.3),fmt),
    ['Oben: Ein Streifen von 0,15 mm des Blattes fehlt.','Links: 0,30 mm über die Papierkante hinaus werden mitgescannt.'])
   self.assertEqual(self.h.geometry_texts((0.01,0),fmt)[0],'Oben: Der Scan beginnt genau an der Papierkante.')
  finally:
   os.environ.pop('HP200_LANG')

class InstallTests(unittest.TestCase):
 """make install into a DESTDIR; menu entry, polkit rule and calibration tools."""
 def test_install_tree(self):
  import subprocess,tempfile,os
  root=Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as d:
   subprocess.run(['make','-s','-C',str(root),'install','PREFIX=/usr','DESTDIR='+d,
     'UDEVDIR=/usr/lib/udev/rules.d','SANE_LIBDIR=/usr/lib/sane'],check=True,capture_output=True)
   try:
    t=Path(d)
    for f in ('usr/bin/hp200-calibrate','usr/bin/hp200-calibrate-gui','usr/bin/hp200-settings',
              'usr/share/hp200-sane/hp200_settings.py','usr/share/hp200-sane/hp200_geometry.py','usr/share/hp200-sane/VERSION',
              'usr/share/applications/hp200-calibrate.desktop',
              'usr/share/polkit-1/actions/io.github.hp200sane.calibrate.policy','usr/share/hp200-sane/sane_bridge.py',
              'usr/share/hp200-sane/lang.sh','usr/share/hp200-sane/data/hp_1200.txt','usr/lib/sane/libsane-hp200.so.1',
              'etc/sane.d/dll.d/hp200','etc/sane.d/hp200.conf','usr/lib/udev/rules.d/70-hp200-sane.rules'):
     self.assertTrue((t/f).exists(),f)
    self.assertTrue((t/'var/lib/hp200-sane').is_dir())
    # The RPM spec lists files one by one: every program, config file and
    # menu entry must be there, or rpmbuild stops with "unpackaged files".
    spec=(root/'packaging/rpm/hp200-sane.spec').read_text()
    macros={'usr/bin/':'%{_bindir}/','etc/':'%{_sysconfdir}/','usr/share/applications/':'%{_datadir}/applications/'}
    for prefix,macro in macros.items():
     for f in (t/prefix).rglob('*'):
      if f.is_file():
       self.assertIn(macro+str(f.relative_to(t/prefix)),spec,'missing in the RPM %files: '+str(f.relative_to(t)))
    for f in t.rglob('*'):
     if f.is_file() and f.suffix not in ('.bin','.1'):
      self.assertNotRegex(f.read_text(errors='replace'),r'@[A-Z]+@',str(f))
    for f in ('usr/bin/hp200-calibrate','usr/bin/hp200-calibrate-gui','usr/bin/hp200-settings'):
     subprocess.run(['bash','-n',str(t/f)],check=True)
     self.assertTrue(os.access(str(t/f),os.X_OK))
    self.assertIn('exec.path">/usr/bin/hp200-calibrate<',(t/'usr/share/polkit-1/actions/io.github.hp200sane.calibrate.policy').read_text())
    desktop=(t/'usr/share/applications/hp200-calibrate.desktop').read_text()
    self.assertIn('Exec=/usr/bin/hp200-settings\n',desktop);self.assertIn('Exec=/usr/bin/hp200-settings reminder',desktop)
    self.assertIn("--bindir '/usr/bin'",(t/'usr/bin/hp200-settings').read_text())
   finally:
    subprocess.run(['make','-s','-C',str(root),'clean'],check=True)
 def test_find_profile(self):
  import sys,os,tempfile
  sys.path.insert(0,str(Path('driver').resolve()))
  import sane_bridge as b
  with tempfile.TemporaryDirectory() as d:
   (Path(d)/'calibration-600.npz').write_bytes(b'x')
   old=os.environ.get('HP200_CALIBRATION_DIR');os.environ['HP200_CALIBRATION_DIR']=d
   dirs=b.PROFILE_DIRS;b.PROFILE_DIRS=()  # ignore profiles installed on this computer
   try:
    self.assertEqual(b.find_profile(600),Path(d)/'calibration-600.npz')
    with self.assertRaises(RuntimeError):b.find_profile(1200)
   finally:
    b.PROFILE_DIRS=dirs
    if old is None:os.environ.pop('HP200_CALIBRATION_DIR')
    else:os.environ['HP200_CALIBRATION_DIR']=old
 def test_versions_consistent(self):
  """VERSION, RPM spec and both PKGBUILDs name the same version."""
  import re
  root=Path(__file__).resolve().parents[1]
  v=(root/'VERSION').read_text().strip()
  self.assertRegex(v,r'^\d+\.\d+\.\d+$')
  self.assertIn('\nVersion:        %s\n'%v,(root/'packaging/rpm/hp200-sane.spec').read_text())
  for f in ('packaging/arch/PKGBUILD','packaging/aur/PKGBUILD'):
   self.assertIn('\npkgver=%s\n'%v,(root/f).read_text(),f)
  self.assertIn('pkgver = %s'%v,(root/'packaging/aur/.SRCINFO').read_text())
 def test_language_files(self):
  """Every key used by the scripts exists, all languages have the keys of en.sh."""
  import re
  root=Path(__file__).resolve().parents[1]
  keys=lambda f:set(re.findall(r'^T\[(\w+)\]=',f.read_text(),re.M))
  en=keys(root/'lang/en.sh')
  for f in (root/'lang').glob('*.sh'):
   self.assertEqual(keys(f),en,f.name)
  used=set(re.findall(r"\bmsg\('(\w+)'",(root/'driver/sane_bridge.py').read_text()))
  for f in ('driver/hp200_settings.py','driver/sane_bridge.py'):
   used|={k for k in re.findall(r"'(\w+)'",(root/f).read_text()) if k in en}
  for f in ['install.sh','uninstall.sh','calibrate.sh','scripts/hp200-calibrate.in','scripts/hp200-calibrate-gui.in']:
   text=(root/f).read_text()
   used|=set(re.findall(r'\bmsg (\w+)',text))
   for prefix in re.findall(r'\bmsg "(\w+_)\$',text):  # e.g. msg "choice_$i"
    used|={k for k in en if k.startswith(prefix)}
  self.assertEqual(used-en,set())
  self.assertEqual(en-used,set(),'unused texts')
 def run_gui(self,desktop,args,extra_env=None):
  """hp200-calibrate-gui with fake dialog tools, pkexec and hp200-calibrate."""
  import subprocess,tempfile,os
  root=Path(__file__).resolve().parents[1]
  d=Path(tempfile.mkdtemp());log=d/'log'
  fake={'pkexec':'exec "$@"',
   'hp200-calibrate':'echo "ARGS $*" >> %s; for i in 0 1; do echo "PROGRESS $i 2 600"; done; echo "PROGRESS 2 2"; echo Kalibrierung installiert'%log,
   'zenity':'echo "zenity $*" >> %s; case "$*" in *--extra-button*) if [ -n "$FAKE_REMINDER" ]; then echo "Erinnerung einstellen ..."; exit 1; fi;; *--forms*) echo "600 dpi";; *--radiolist*) echo "${FAKE_COMBO:-}";; *--progress*) cat >> %s;; esac'%(log,log),
   'kdialog':'for a; do case $a in --*) case $a in --title|--msgbox|--error|--combobox|--default|--yesno|--yesnocancel|--yes-label|--no-label|--cancel-label|--progressbar);; *) exit 254;; esac;; esac; done; echo "kdialog $*" >> %s; case "$*" in *--yesnocancel*) exit ${FAKE_START:-0};; *--combobox*) echo "${FAKE_COMBO:-1200 dpi}";; *--progressbar*) echo "org.kde.kdialog-1 /ProgressDialog";; esac'%log,
   'qdbus6':'echo "qdbus $*" >> %s'%log}
  for name,body in fake.items():
   (d/name).write_text('#!/bin/bash\n'+body+'\n');(d/name).chmod(0o755)
  import sys
  gui=(root/'scripts/hp200-calibrate-gui.in').read_text().replace("BRIDGE='@DATADIR@/sane_bridge.py'","BRIDGE='%s'"%(root/'driver/sane_bridge.py'))
  gui=gui.replace('@PYTHON@',sys.executable).replace('@DATADIR@',str(root)).replace('@BINDIR@',str(d))
  (d/'gui').write_text(gui)
  env=dict(os.environ,PATH=str(d)+':/usr/bin:/bin',XDG_CURRENT_DESKTOP=desktop,HP200_LANG='de',
           XDG_CONFIG_HOME=str(d/'config'),HP200_CONFIG=str(d/'none.conf'))
  env.update(extra_env or {});self.gui_dir=d
  r=subprocess.run(['bash',str(d/'gui')]+args,env=env,capture_output=True,text=True,timeout=30)
  return r.returncode,log.read_text()
 def test_gui_zenity(self):
  rc,log=self.run_gui('GNOME',[])
  self.assertEqual(rc,0,log)
  self.assertIn('--ok-label Kalibrieren ...',log)  # start page first
  self.assertIn('ARGS --yes --progress --lang=de 600',log)
  self.assertIn('zenity --info',log);self.assertIn('Kalibrierung installiert',log)
  self.assertIn('# Kalibrierung für 600 dpi läuft',log);self.assertIn('\n100\n',log)
 def test_gui_reminder(self):
  """Start page button (KDE: "no" button, GNOME: extra button) or argument."""
  for desktop,args,env,answer,days in (('KDE',[],{'FAKE_START':'1'},'Nach 12 Monaten',365),
                                       ('GNOME',[],{'FAKE_REMINDER':'1'},'Nie',0),
                                       ('KDE',['reminder'],{},'Nach 3 Monaten',90)):
   env['FAKE_COMBO']=answer
   rc,log=self.run_gui(desktop,args,env)
   self.assertEqual(rc,0,log)
   if not args:
    self.assertIn('Alter der Kalibrierprofile:',log)
    self.assertIn('Erinnerung an Neukalibrierung: Nach 6 Monaten (empfohlen)',log)
    self.assertIn('Erinnerung einstellen ...',log)
   self.assertIn('Nach 6 Monaten (empfohlen)',log)
   self.assertNotIn('ARGS',log)  # no calibration, no password
   conf=(self.gui_dir/'config/hp200-sane/hp200.conf').read_text()
   self.assertIn('calibration-max-age %d\n'%days,conf)
   self.assertIn('Erinnerung an Neukalibrierung: %s.'%answer,log)
 def test_gui_kdialog_preselected(self):
  rc,log=self.run_gui('KDE',['1200'])
  self.assertEqual(rc,0,log)
  self.assertIn('ARGS --yes --progress --lang=de 1200',log)
  self.assertNotIn('--combobox',log);self.assertIn('kdialog --title HP Scanjet 200/300 kalibrieren --msgbox',log)
  self.assertIn('qdbus org.kde.kdialog-1 /ProgressDialog close',log)

if __name__=='__main__':unittest.main()
