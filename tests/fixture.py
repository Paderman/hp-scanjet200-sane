import signal, struct, sys, time
signal.signal(signal.SIGINT, lambda *a: sys.exit(130))
x,y,w,h=map(int,sys.argv[1:5]); channels=3 if sys.argv[5]=='Color' else 1
dpi=int(sys.argv[6]) if len(sys.argv)>6 else 300
depth=int(sys.argv[7]) if len(sys.argv)>7 else 8
# Same rounding as hp200.c scaled() / sane_bridge.out_size().
w,h=(max(1,(n*dpi+150)//300) for n in (w,h))
# Tall selections permit cancellation testing without a USB scanner.
if h>3000: time.sleep(5)
sys.stdout.buffer.write(struct.pack('<4sIIII', b'SJ21',w,h,channels,depth))
row=bytes((i%251 for i in range(w*channels*depth//8 if depth>1 else (w+7)//8)))
for _ in range(h): sys.stdout.buffer.write(row)
