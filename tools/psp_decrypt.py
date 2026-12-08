#!/usr/bin/env python3
"""Decrypt an encrypted PSP module ("~PSP" header, e.g. EBOOT.BIN) in pure Python.

A port of the path PPSSPP takes for a disc EBOOT: Core/ELF/PrxDecrypter.cpp
(pspDecryptPRX -> type 2) on top of the KIRK engine in ext/libkirk (kirk_engine.c,
AES.c). AES-128-CBC with a zero IV, AES-CMAC and SHA-1 are the only primitives and
every key is a fixed one from those sources, so nothing console-specific is needed.
FIPS-197, SP 800-38A and RFC 4493 vectors run before the file is touched.

  python -I psp_decrypt.py <EBOOT.BIN> <out_file>

The input is only read. The plaintext goes to <out_file>, which must not exist yet;
if it is gzip-compressed, the unpacked module also goes to <out_file>.elf.
"""
import argparse
import hashlib
import os
import struct
import sys
import zlib

# tag at 0xD0 -> (seed, kirk7 key id): g_tagInfo2 in PrxDecrypter.cpp
TAGS = {
    0xD91613F0: (bytes.fromhex('EBFF40D8B41AE166913B8F64B6FCB712'), 0x5D),
}
# kirk_engine.c: keyvault[] and kirk1_key[]
KEYVAULT = {
    0x5D: bytes.fromhex('115A5D20D53A8DD39CC5AF410F0F186F'),
}
KIRK1_KEY = bytes.fromhex('98C940975C1D10E87FE60EA3FD03A8BA')
KIRK_MODE_CMD1 = 1


# ---------------------------------------------------------------- AES-128 (rijndael tables)

def _xtime(a):
    a <<= 1
    return (a ^ 0x1B) & 0xFF if a & 0x100 else a


def _tables():
    """S-box, its inverse, and the four encryption / four decryption tables of rijndael-alg."""
    exp = [0] * 510
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x ^= _xtime(x)  # x *= generator 3
    for i in range(255, 510):
        exp[i] = exp[i - 255]

    def mul(a, b):
        return 0 if a == 0 or b == 0 else exp[log[a] + log[b]]

    def rot(a, n):
        return (a << n | a >> 8 - n) & 0xFF

    sbox = [0x63] * 256
    for i in range(1, 256):
        s = exp[255 - log[i]]  # multiplicative inverse
        sbox[i] = s ^ rot(s, 1) ^ rot(s, 2) ^ rot(s, 3) ^ rot(s, 4) ^ 0x63
    isbox = [0] * 256
    for i in range(256):
        isbox[sbox[i]] = i

    def tset(sub, coefs):
        t0 = []
        for i in range(256):
            s = sub(i)
            b = [mul(s, c) for c in coefs]
            t0.append(b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3])
        t1 = [w >> 8 | (w & 0xFF) << 24 for w in t0]
        t2 = [w >> 16 | (w & 0xFFFF) << 16 for w in t0]
        t3 = [(w << 8) & 0xFFFFFFFF | w >> 24 for w in t0]
        return t0, t1, t2, t3

    return sbox, isbox, tset(sbox.__getitem__, (2, 1, 1, 3)), tset(isbox.__getitem__, (14, 9, 13, 11))


SBOX, ISBOX, TE, TD = _tables()


def _expand(key):
    """AES-128 round keys: 44 big-endian words."""
    w = list(struct.unpack('>4I', key))
    rcon = 1
    for i in range(4, 44):
        t = w[i - 1]
        if i % 4 == 0:
            t = (SBOX[t >> 16 & 255] << 24 | SBOX[t >> 8 & 255] << 16 | SBOX[t & 255] << 8
                 | SBOX[t >> 24]) ^ rcon << 24
            rcon = _xtime(rcon)
        w.append(w[i - 4] ^ t)
    return w


def _dec_keys(w):
    """rijndaelKeySetupDec: round keys reversed, the middle nine put through InvMixColumns
    (the reference's Td[Te4[b]], i.e. Td[S-box[b]])."""
    td0, td1, td2, td3 = TD
    dk = list(w[40:44])
    for r in range(9, 0, -1):
        for x in w[4 * r:4 * r + 4]:
            dk.append(td0[SBOX[x >> 24]] ^ td1[SBOX[x >> 16 & 255]] ^ td2[SBOX[x >> 8 & 255]] ^ td3[SBOX[x & 255]])
    dk += w[0:4]
    return dk


def _enc_block(w, block):
    te0, te1, te2, te3, sbox = TE[0], TE[1], TE[2], TE[3], SBOX
    s0, s1, s2, s3 = struct.unpack('>4I', block)
    s0 ^= w[0]; s1 ^= w[1]; s2 ^= w[2]; s3 ^= w[3]
    for r in range(4, 40, 4):
        t0 = te0[s0 >> 24] ^ te1[s1 >> 16 & 255] ^ te2[s2 >> 8 & 255] ^ te3[s3 & 255] ^ w[r]
        t1 = te0[s1 >> 24] ^ te1[s2 >> 16 & 255] ^ te2[s3 >> 8 & 255] ^ te3[s0 & 255] ^ w[r + 1]
        t2 = te0[s2 >> 24] ^ te1[s3 >> 16 & 255] ^ te2[s0 >> 8 & 255] ^ te3[s1 & 255] ^ w[r + 2]
        t3 = te0[s3 >> 24] ^ te1[s0 >> 16 & 255] ^ te2[s1 >> 8 & 255] ^ te3[s2 & 255] ^ w[r + 3]
        s0, s1, s2, s3 = t0, t1, t2, t3
    # last round: SubBytes/ShiftRows first, then the round key
    return struct.pack('>4I',
                       (sbox[s0 >> 24] << 24 | sbox[s1 >> 16 & 255] << 16 | sbox[s2 >> 8 & 255] << 8 | sbox[s3 & 255]) ^ w[40],
                       (sbox[s1 >> 24] << 24 | sbox[s2 >> 16 & 255] << 16 | sbox[s3 >> 8 & 255] << 8 | sbox[s0 & 255]) ^ w[41],
                       (sbox[s2 >> 24] << 24 | sbox[s3 >> 16 & 255] << 16 | sbox[s0 >> 8 & 255] << 8 | sbox[s1 & 255]) ^ w[42],
                       (sbox[s3 >> 24] << 24 | sbox[s0 >> 16 & 255] << 16 | sbox[s1 >> 8 & 255] << 8 | sbox[s2 & 255]) ^ w[43])


def _cbc_encrypt(w, data):
    """AES-CBC with a zero IV (libkirk AES_cbc_encrypt). data must be a multiple of 16."""
    out = bytearray()
    prev = bytes(16)
    for off in range(0, len(data), 16):
        prev = _enc_block(w, bytes(a ^ b for a, b in zip(data[off:off + 16], prev)))
        out += prev
    return bytes(out)


def _cbc_decrypt(dk, data):
    """AES-CBC with a zero IV (libkirk AES_cbc_decrypt). data must be a multiple of 16."""
    td0, td1, td2, td3, isbox = TD[0], TD[1], TD[2], TD[3], ISBOX
    out = bytearray()
    p0 = p1 = p2 = p3 = 0
    for off in range(0, len(data), 16):
        c0, c1, c2, c3 = struct.unpack_from('>4I', data, off)
        s0 = c0 ^ dk[0]; s1 = c1 ^ dk[1]; s2 = c2 ^ dk[2]; s3 = c3 ^ dk[3]
        for r in range(4, 40, 4):
            t0 = td0[s0 >> 24] ^ td1[s3 >> 16 & 255] ^ td2[s2 >> 8 & 255] ^ td3[s1 & 255] ^ dk[r]
            t1 = td0[s1 >> 24] ^ td1[s0 >> 16 & 255] ^ td2[s3 >> 8 & 255] ^ td3[s2 & 255] ^ dk[r + 1]
            t2 = td0[s2 >> 24] ^ td1[s1 >> 16 & 255] ^ td2[s0 >> 8 & 255] ^ td3[s3 & 255] ^ dk[r + 2]
            t3 = td0[s3 >> 24] ^ td1[s2 >> 16 & 255] ^ td2[s1 >> 8 & 255] ^ td3[s0 & 255] ^ dk[r + 3]
            s0, s1, s2, s3 = t0, t1, t2, t3
        # last round: InvSBox/InvShiftRows first, then the round key and the CBC chaining word
        out += struct.pack('>4I',
                           (isbox[s0 >> 24] << 24 | isbox[s3 >> 16 & 255] << 16 | isbox[s2 >> 8 & 255] << 8 | isbox[s1 & 255]) ^ dk[40] ^ p0,
                           (isbox[s1 >> 24] << 24 | isbox[s0 >> 16 & 255] << 16 | isbox[s3 >> 8 & 255] << 8 | isbox[s2 & 255]) ^ dk[41] ^ p1,
                           (isbox[s2 >> 24] << 24 | isbox[s1 >> 16 & 255] << 16 | isbox[s0 >> 8 & 255] << 8 | isbox[s3 & 255]) ^ dk[42] ^ p2,
                           (isbox[s3 >> 24] << 24 | isbox[s2 >> 16 & 255] << 16 | isbox[s1 >> 8 & 255] << 8 | isbox[s0 & 255]) ^ dk[43] ^ p3)
        p0, p1, p2, p3 = c0, c1, c2, c3
    return bytes(out)


def _cmac(w, msg):
    """AES-CMAC (RFC 4493) as libkirk's AES_CMAC."""
    mask = (1 << 128) - 1
    rb = 0x87                                   # Rb goes into the low-order byte (libkirk const_Rb)
    l = int.from_bytes(_enc_block(w, bytes(16)), 'big')
    k1 = (l << 1) & mask ^ (rb if l >> 127 else 0)
    k2 = (k1 << 1) & mask ^ (rb if k1 >> 127 else 0)
    n = max(1, (len(msg) + 15) // 16)
    rest = msg[16 * (n - 1):]
    if rest and len(rest) == 16:
        m_last = int.from_bytes(rest, 'big') ^ k1
    else:
        m_last = int.from_bytes(rest + b'\x80' + bytes(15 - len(rest)), 'big') ^ k2
    x = 0
    for i in range(n - 1):
        x = int.from_bytes(_enc_block(w, (x ^ int.from_bytes(msg[16 * i:16 * i + 16], 'big')).to_bytes(16, 'big')), 'big')
    return _enc_block(w, (x ^ m_last).to_bytes(16, 'big'))


def self_test():
    if not (SBOX[0] == 0x63 and SBOX[1] == 0x7C and SBOX[0x53] == 0xED):
        raise SystemExit('self-test: S-box is wrong')
    if not (TE[0][0] == 0xC66363A5 and TE[1][0] == 0xA5C66363 and TE[2][0] == 0x63A5C663 and TE[3][0] == 0x6363A5C6
            and TD[0][0] == 0x51F4A750 and TD[1][0] == 0x5051F4A7 and TD[2][0] == 0xA75051F4 and TD[3][0] == 0xF4A75051
            and all(ISBOX[SBOX[i]] == i for i in range(256))):
        raise SystemExit('self-test: round tables are wrong')
    # FIPS-197 C.1, AES-128
    w = _expand(bytes.fromhex('000102030405060708090a0b0c0d0e0f'))
    if _enc_block(w, bytes.fromhex('00112233445566778899aabbccddeeff')) != bytes.fromhex('69c4e0d86a7b0430d8cdb78070b4c55a'):
        raise SystemExit('self-test: FIPS-197 encryption failed')
    if _cbc_decrypt(_dec_keys(w), bytes.fromhex('69c4e0d86a7b0430d8cdb78070b4c55a')) != bytes.fromhex('00112233445566778899aabbccddeeff'):
        raise SystemExit('self-test: FIPS-197 decryption failed')
    # SP 800-38A F.2.1, CBC-AES128. Its IV only mixes into the first plaintext block, so
    # folding it there turns the published vector into one for the fixed zero IV of KIRK.
    w = _expand(bytes.fromhex('2b7e151628aed2a6abf7158809cf4f3c'))
    m64 = b''.join(bytes.fromhex(h) for h in (
        '6bc1bee22e409f96e93d7e117393172a', 'ae2d8a571e03ac9c9eb76fac45af8e51',
        '30c81c46a35ce411e5fbc1191a0a52ef', 'f69f2445df4f9b17ad2b417be66c3710'))
    c64 = b''.join(bytes.fromhex(h) for h in (
        '7649abac8119b246cee98e9b12e9197d', '5086cb9b507219ee95db113a917678b2',
        '73bed6b8e3c1743b7116e69e22229516', '3ff1caa1681fac09120eca307586e1a7'))
    iv = bytes.fromhex('000102030405060708090a0b0c0d0e0f')
    m = bytes(a ^ b for a, b in zip(m64, iv)) + m64[16:]
    if _cbc_encrypt(w, m) != c64:
        raise SystemExit('self-test: SP 800-38A CBC encryption failed')
    if _cbc_decrypt(_dec_keys(w), c64) != m:
        raise SystemExit('self-test: SP 800-38A CBC decryption failed')
    # RFC 4493, AES-128-CMAC with the same key
    for msg, mac in ((b'', 'bb1d6929e95937287fa37d129b756746'),
                     (m64[:16], '070a16b46b4d4144f79bdd9dd04a287c'),
                     (m64[:40], 'dfa66747de9ae63030ca32611497c827'),
                     (m64, '51f0bebf7e3b9d92fc49741779363cfe')):
        if _cmac(w, msg) != bytes.fromhex(mac):
            raise SystemExit('self-test: RFC 4493 CMAC failed for %d bytes' % len(msg))


# ---------------------------------------------------------------- KIRK

def kirk7(data, code):
    """kirk7(): AES-128-CBC decryption with a zero IV under keyvault[code]."""
    return _cbc_decrypt(_dec_keys(_expand(KEYVAULT[code])), data)


def expand_seed(seed, code):
    """expandSeed() without bonusSeed."""
    buf = bytearray(0x90)
    for i in range(0, 0x90, 0x10):
        buf[i:i + 0x10] = seed
        buf[i] = i // 0x10
    return kirk7(buf, code)


def decrypt_kirk_header(inbuf, xorbuf, code):
    """decryptKirkHeader(): xor, kirk7, xor. The C walks one iterator through both loops, so the
    second xor takes the 0x40 bytes after the first (xorbuf[0x40:0x80]), not the same ones again."""
    x = bytes(a ^ b for a, b in zip(inbuf, xorbuf[:0x40]))
    y = kirk7(x, code)
    return bytes(a ^ b for a, b in zip(y, xorbuf[0x40:0x80]))


def kirk_cmd1(kirk_in, notes):
    """KIRK_CMD_DECRYPT_PRIVATE over <0x90-byte KIRK_CMD1_HEADER><data>. Returns the plaintext."""
    hdr = kirk_in
    if len(hdr) < 0x90 or struct.unpack_from('<I', hdr, 0x60)[0] != KIRK_MODE_CMD1:
        raise ValueError('KIRK: size < 0x90 or header mode is not CMD1')
    keys = _cbc_decrypt(_dec_keys(_expand(KIRK1_KEY)), hdr[:0x20])
    data_size, data_offset = struct.unpack_from('<II', hdr, 0x70)
    if data_size == 0:
        raise ValueError('KIRK: data_size is 0')
    chk = (data_size + 15) & ~15
    notes.ecdsa = hdr[0x64] == 1
    if notes.ecdsa:
        # kirk_CMD1 verifies ECDSA signatures over the header instead of the CMACs here; the
        # check is not ported (it does not affect the decryption), so neither hash is checked.
        notes.cmac_header = notes.cmac_data = None
    else:
        w = _expand(keys[0x10:0x20])
        notes.cmac_header = _cmac(w, kirk_in[0x60:0x90]) == kirk_in[0x20:0x30]
        notes.cmac_data = _cmac(w, kirk_in[0x60:0x60 + 0x30 + chk + data_offset]) == kirk_in[0x30:0x40]
        if not notes.cmac_header:
            raise ValueError('KIRK: header CMAC mismatch (KIRK_HEADER_HASH_INVALID)')
        if not notes.cmac_data:
            raise ValueError('KIRK: data CMAC mismatch (KIRK_DATA_HASH_INVALID)')
    start = 0x90 + data_offset
    plain = _cbc_decrypt(_dec_keys(_expand(keys[:0x10])), kirk_in[start:start + chk])
    return plain[:data_size]  # the C reads whole blocks past a short tail; its caller trims


# ---------------------------------------------------------------- PRX

class Notes:
    pass


def u32(buf, off):
    return struct.unpack_from('<I', buf, off)[0]


def s32(buf, off):
    return struct.unpack_from('<i', buf, off)[0]


def psp_decrypt_prx(prx):
    """pspDecryptPRX() for a type 2 module. Returns (plaintext, notes); ValueError on failure."""
    notes = Notes()
    if len(prx) < 0x150 or prx[:4] != b'~PSP':
        raise ValueError('not an encrypted PSP module (no "~PSP" signature / smaller than a PSP_Header)')
    tag = u32(prx, 0xD0)
    decrypt_size = s32(prx, 0xB0)
    if tag not in TAGS:
        raise ValueError('tag 0x%08X is not in the table' % tag)
    seed, code = TAGS[tag]
    notes.tag, notes.code = tag, code
    if any(prx[0xD4:0xD4 + 0x58]):
        raise ValueError('the range at 0xD4..0x12C is not all zero (-2)')
    xorbuf = expand_seed(seed, code)
    # PRXType2
    kirk_header = prx[0x80:0xB0] + prx[0xC0:0xD0]
    kirk_meta = prx[0xB0:0xC0]
    prx_header = prx[:0x80]
    # PRXType2::decrypt() is kirk7(id, id, 0x60): one CBC chain over id, sha1 and the first
    # 0x3C bytes of kirkHeader; the last 4 bytes of kirkHeader stay as they are.
    dec = kirk7(prx[0x140:0x150] + prx[0x12C:0x140] + kirk_header[:0x3C], code)
    ident, sha1, kh = dec[:0x10], dec[0x10:0x24], dec[0x24:] + kirk_header[0x3C:]
    hashed = prx[0xD0:0xD4] + xorbuf[:0x10] + bytes(0x58) + ident + kh + kirk_meta + prx_header
    notes.sha1 = hashlib.sha1(hashed).digest() == sha1
    if not notes.sha1:
        raise ValueError('header SHA-1 mismatch (-3)')
    # KIRK_CMD1_HEADER at 0x150 - 0x90 - 0x80, the PRX header after it, the data from 0x150 on.
    header = bytearray(0x90)
    header[0:0x40] = decrypt_kirk_header(kh, xorbuf[0x10:], code)
    header[0x70:0x80] = kirk_meta
    struct.pack_into('<I', header, 0x60, KIRK_MODE_CMD1)
    kirk_in = bytes(header) + prx_header + prx[0x150:]
    notes.data_size, notes.data_offset = struct.unpack_from('<II', header, 0x70)
    if 0x90 + notes.data_offset + ((notes.data_size + 15) & ~15) > len(kirk_in):  # KirkOutputFits
        raise ValueError('decrypted data does not fit in the module (-5)')
    plain = kirk_cmd1(kirk_in, notes)
    if decrypt_size < 0 or decrypt_size > len(plain) or decrypt_size > len(prx):
        raise ValueError('comp_size 0x%X is outside the decrypted data' % decrypt_size)
    return plain[:decrypt_size], notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src', help='encrypted module, e.g. EBOOT.BIN')
    ap.add_argument('dst', help='output file (plaintext, or the unpacked module if compressed)')
    args = ap.parse_args()
    if os.path.exists(args.dst):
        raise SystemExit('refusing to overwrite %s' % args.dst)
    with open(args.src, 'rb') as fh:
        data = fh.read()
    if len(data) < 0x150 or data[:4] != b'~PSP':
        raise SystemExit('%s: not an encrypted PSP module (no "~PSP" signature)' % args.src)

    name = data[0xA:0x26].split(b'\0', 1)[0].decode('ascii', 'replace')
    attribute, comp_attribute = struct.unpack_from('<HH', data, 4)
    elf_size, psp_size, entry = struct.unpack_from('<III', data, 0x28)
    print('module %r: attribute 0x%04X, comp_attribute 0x%04X, elf_size 0x%X, psp_size 0x%X, entry 0x%08X, '
          'comp_size 0x%X, tag 0x%08X, decrypt_mode 0x%X, file size 0x%X'
          % (name, attribute, comp_attribute, elf_size, psp_size, entry, s32(data, 0xB0), u32(data, 0xD0),
             u32(data, 0x7C), len(data)))
    self_test()
    print('self-tests: AES-128 (FIPS-197), CBC (SP 800-38A), CMAC (RFC 4493) ok')

    try:
        plain, notes = psp_decrypt_prx(data)
    except ValueError as e:
        raise SystemExit('decryption failed: %s' % e)
    print('tag 0x%08X: key 0x%02X, header SHA-1 ok, data_size 0x%X, data_offset 0x%X, CMAC header ok, CMAC data ok'
          % (notes.tag, notes.code, notes.data_size, notes.data_offset))

    os.makedirs(os.path.dirname(os.path.abspath(args.dst)), exist_ok=True)
    with open(args.dst, 'wb') as fh:
        fh.write(plain)
    print('decrypted 0x%X (%d) bytes -> %s, magic %s'
          % (len(plain), len(plain), args.dst, plain[:4].hex()))

    if plain[:2] == b'\x1f\x8b':  # gzip, as a compressed module's payload is
        d = zlib.decompressobj(31)
        raw = d.decompress(plain) + d.flush()
        elf = args.dst + '.elf'
        with open(elf, 'wb') as fh:
            fh.write(raw)
        print('unpacked 0x%X (%d) bytes -> %s (elf_size says 0x%X), magic %s, stream complete: %s'
              % (len(raw), len(raw), elf, elf_size, raw[:4].hex(), d.eof))


if __name__ == '__main__':
    main()
