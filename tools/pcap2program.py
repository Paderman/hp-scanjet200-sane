#!/usr/bin/env python3
"""Convert a Linux usbmon capture (pcap/pcapng, LINKTYPE_USB_LINUX[_MMAPPED])
of the Windows HP driver into the replay format of driver/data/hp_<dpi>.txt/.bin.

Output lines (same as hp_300.txt, read by scanjet200.load_program):
  CO req value index blob_offset length   control OUT (payload in .bin)
  CI req value index length               control IN
  BO blob_offset length                   bulk OUT to EP 0x02 (payload in .bin)
  BI length                               bulk IN from EP 0x81 (only with --bulk-in)

Only submissions ('S' events) are used: they carry the setup packet and the
OUT payload. Interrupt endpoint polling is dropped. Pure Python, no tshark.
"""
import argparse
import struct
import sys
from pathlib import Path

VID_PID = (0x03f0, 0x1c05)


def blocks_pcapng(data):
    """Yield (linktype, packet_bytes) from a pcapng file."""
    pos, links, endian = 0, [], '<'
    while pos + 12 <= len(data):
        btype, blen = struct.unpack_from(endian + 'II', data, pos)
        if btype == 0x0A0D0D0A:  # section header: detect byte order
            magic = data[pos+8:pos+12]
            endian = '<' if magic == b'\x4d\x3c\x2b\x1a' else '>'
            btype, blen = struct.unpack_from(endian + 'II', data, pos)
            links = []
        if blen < 12 or pos + blen > len(data):
            raise ValueError('Corrupt pcapng block at %d' % pos)
        body = data[pos+8:pos+blen-4]
        if btype == 1:  # interface description
            links.append(struct.unpack_from(endian + 'H', body, 0)[0])
        elif btype == 6:  # enhanced packet
            iface, _, _, caplen, _ = struct.unpack_from(endian + 'IIIII', body, 0)
            yield links[iface], body[20:20+caplen]
        elif btype == 3:  # simple packet
            yield links[0], body[4:]
        pos += blen


def blocks_pcap(data):
    magic = data[:4]
    endian = '<' if magic in (b'\xd4\xc3\xb2\xa1', b'\x4d\x3c\xb2\xa1') else '>'
    link = struct.unpack_from(endian + 'I', data, 20)[0]
    pos = 24
    while pos + 16 <= len(data):
        caplen = struct.unpack_from(endian + 'I', data, pos + 8)[0]
        yield link, data[pos+16:pos+16+caplen]
        pos += 16 + caplen


def urbs(path):
    """Yield usbmon events as dicts (Linux usbmon binary header, little endian)."""
    data = Path(path).read_bytes()
    reader = blocks_pcapng if data[:4] == b'\x0a\x0d\x0d\x0a' else blocks_pcap
    for link, pkt in reader(data):
        if link not in (189, 220):
            raise ValueError('Not a Linux usbmon capture (linktype %d)' % link)
        hlen = 64 if link == 220 else 48
        (urb_id, ev, xfer, ep, dev, bus, flag_setup, flag_data, sec, usec,
         status, length, len_cap) = struct.unpack_from('<QcBBBHccqiiII', pkt, 0)
        yield {
            'id': urb_id, 'event': ev.decode(), 'xfer': xfer, 'ep': ep, 'dev': dev,
            'bus': bus, 'setup': pkt[40:48] if flag_setup == b'\x00' else None,
            'length': length, 'data': pkt[hlen:hlen+len_cap], 'len_cap': len_cap,
            'time': sec + usec / 1e6, 'status': status,
        }


def find_device(events):
    """Device number of the scanner: from a captured device descriptor, else the
    only device doing bulk transfers on EP 0x02."""
    for e in events:
        d = e['data']
        if e['event'] == 'C' and e['xfer'] == 2 and len(d) >= 12 and d[1] == 1:
            if struct.unpack_from('<HH', d, 8) == VID_PID:
                return e['dev']
    devs = {e['dev'] for e in events if e['xfer'] == 3 and e['ep'] == 0x02}
    if len(devs) != 1:
        raise ValueError('Cannot identify scanner device, candidates: %s' % sorted(devs))
    return devs.pop()


def is_start(e):
    """Scan start: register write 0x0f=0xff (motor/scan go), as in load_program."""
    if e['xfer'] != 2 or e['setup'] is None:
        return False
    rtype, req, value = struct.unpack_from('<BBH', e['setup'])
    return rtype == 0x40 and req == 4 and value == 0x83 and e['data'] == b'\x0f\xff'


def convert(path, bulk_in=False, first_pass=False):
    events = list(urbs(path))
    dev = find_device(events)
    lines, blob, stats = [], bytearray(), {'CO': 0, 'CI': 0, 'BO': 0, 'BI': 0, 'BI_bytes': 0}
    for e in events:
        if e['dev'] != dev or e['event'] != 'S':
            continue
        if e['xfer'] == 2:  # control
            if e['setup'] is None:
                raise ValueError('Control submission without setup packet')
            rtype, req, value, index, wlen = struct.unpack('<BBHHH', e['setup'])
            if rtype & 0x80:
                lines.append('CI %d %d %d %d' % (req, value, index, wlen))
                stats['CI'] += 1
            else:
                payload = e['data']
                if len(payload) != wlen:
                    raise ValueError('Truncated control OUT payload (%d of %d)' % (len(payload), wlen))
                lines.append('CO %d %d %d %d %d' % (req, value, index, len(blob), wlen))
                blob += payload
                stats['CO'] += 1
                if first_pass and is_start(e):
                    break
        elif e['xfer'] == 3 and e['ep'] == 0x02:
            payload = e['data']
            if len(payload) != e['length']:
                raise ValueError('Truncated bulk OUT payload (%d of %d)' % (len(payload), e['length']))
            lines.append('BO %d %d' % (len(blob), len(payload)))
            blob += payload
            stats['BO'] += 1
        elif e['xfer'] == 3 and e['ep'] == 0x81:
            stats['BI'] += 1
            stats['BI_bytes'] += e['length']
            if bulk_in:
                lines.append('BI %d' % e['length'])
    return lines, bytes(blob), stats, dev


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('capture')
    p.add_argument('output', help='output prefix, writes <prefix>.txt and <prefix>.bin')
    p.add_argument('--bulk-in', action='store_true', help='also emit BI lines for image reads')
    p.add_argument('--first-pass', action='store_true',
                   help='stop after the first scan start (0x0f=0xff), like hp_300.txt')
    p.add_argument('--force', action='store_true', help='overwrite existing output')
    a = p.parse_args()
    lines, blob, stats, dev = convert(a.capture, a.bulk_in, a.first_pass)
    txt, binf = Path(a.output + '.txt'), Path(a.output + '.bin')
    if not a.force and (txt.exists() or binf.exists()):
        p.error('output exists, use --force')
    txt.write_text('\n'.join(lines) + '\n')
    binf.write_bytes(blob)
    print('%s: device %d, %d CO, %d CI, %d BO (%d payload bytes), %d bulk-IN reads (%d bytes)'
          % (a.capture, dev, stats['CO'], stats['CI'], stats['BO'], len(blob), stats['BI'], stats['BI_bytes']))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as err:
        sys.exit('error: %s' % err)
