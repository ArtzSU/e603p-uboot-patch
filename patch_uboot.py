#!/usr/bin/env python3
"""Снимает 32-МиБ лимит чтения rockusb в вендорском U-Boot Topjoy E603 (RK3326, Android 11).

Формат uboot.img: Rockchip "LOADER  " (second_loader_hdr), две одинаковые половины по 0x200000.
  0x10 load_addr, 0x14 load_size, 0x18 crc32 (RK, poly 0x04c10db7, MSB-first, init 0),
  0x1c hash_len, 0x20 sha256(data + load_addr + load_size + hash_len); данные с 0x800.

Патч: в rkusb_read_sector  `cmp x4, #0x10, lsl #12; b.ls <blk_dread>`  ->  `b <blk_dread>`,
то есть чтение всегда идёт в реальный blk_dread вместо заливки 0xCC за сектором 65536 (32 МиБ).

Использование: python3 patch_uboot.py uboot_orig.img uboot_patched.img
"""
import hashlib
import struct
import sys

SZ = 0x200000


def rkcrc(buf):
    t = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C10DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
        t.append(c)
    c = 0
    for b in buf:
        c = ((c << 8) & 0xFFFFFFFF) ^ t[((c >> 24) ^ b) & 0xFF]
    return c


def digest(h, data):
    return hashlib.sha256(data + h[0x10:0x14] + h[0x14:0x18] + h[0x1C:0x20]).digest()


def main(src, dst):
    d = open(src, "rb").read()
    assert len(d) == 2 * SZ and d[:SZ] == d[SZ:], "ожидаю 4 МиБ из двух одинаковых половин"
    h = bytearray(d[:SZ])
    assert h[:8] == b"LOADER  ", "не RK LOADER-образ"
    addr, size = struct.unpack("<II", h[0x10:0x18])
    data = bytes(h[0x800:0x800 + size])
    assert rkcrc(data) == struct.unpack("<I", h[0x18:0x1C])[0], "CRC оригинала не сходится"
    assert digest(h, data) == bytes(h[0x20:0x40]), "SHA256 оригинала не сходится"

    # ищем: cmp x4, #0x10, lsl #12 (0xf140409f) ; b.ls +N ; ... mov w1, #0xcc
    cmp = struct.pack("<I", 0xF140409F)
    pos = h.find(cmp, 0x800)
    hits = []
    while pos != -1:
        ins = struct.unpack("<I", h[pos + 4:pos + 8])[0]
        if (ins & 0xFF00001F) == 0x54000009 and struct.pack("<I", 0x52801981) in h[pos:pos + 0x20]:
            hits.append(pos)
        pos = h.find(cmp, pos + 4)
    assert len(hits) == 1, f"нашёл {len(hits)} мест вместо одного — прошивка другая, патчить вручную"
    p = hits[0] + 4
    imm19 = (struct.unpack("<I", h[p:p + 4])[0] >> 5) & 0x7FFFF
    h[p:p + 4] = struct.pack("<I", 0x14000000 | imm19)  # b.ls -> b на ту же цель
    print(f"патч по адресу 0x{addr + p - 0x800:x}: b.ls -> b (+{imm19 * 4:#x})")

    data = bytes(h[0x800:0x800 + size])
    h[0x18:0x1C] = struct.pack("<I", rkcrc(data))
    h[0x20:0x40] = digest(h, data)
    out = bytes(h) * 2
    open(dst, "wb").write(out)
    print("готово:", dst, hashlib.sha256(out).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
