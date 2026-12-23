import struct

OUT = r"C:\Temp\botrun\entry_dump.bin"
d = open(OUT, "rb").read()
print("kayit sayisi:", len(d) // 12)
for i in range(0, len(d) - 11, 12):
    pid = struct.unpack_from("<I", d, i)[0]
    chars = d[i + 4:i + 12]
    nm = chars.decode("utf-16-le", "replace").rstrip("\x00")
    print(f"  pid={pid:>6}  ilk_karakterler={nm!r}")
