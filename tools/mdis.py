#!/usr/bin/env python3
"""Disassembler for the PSP executable (MIPS + Allegrex VFPU), written because rizin 0.9.1 shows
every VFPU instruction as "invalid". Semantics follow the VFPU register model as implemented in
PPSSPP: a vector operand is a 7-bit register number (transpose bit 5, matrix bits 4..2, column
bits 1..0), singles use the hardware index 0XXMMMYY (column, matrix, row).

Usage: python -I mdis.py <elf> <hexaddr> <count> [--phys] [--names] [--ref <dir>]
  --phys   append the physical register numbers of every vector operand
  --names  append the system function name to jal lines that call an import stub
           (see imports.py; --ref points at another directory of import lists)
"""
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python -I leaves the script directory out of the path

import imports  # noqa: E402

# VFPU_H[1..20] of vcst
VCST = {1: 'MAXF', 2: 'SQRT2', 3: 'SQRT1_2', 4: '2/SQRTPI', 5: '2/PI', 6: '1/PI', 7: 'PI/4', 8: 'PI/2',
        9: '3PI/4', 10: 'PI', 11: 'E', 12: 'LOG2E', 13: 'LOG10E', 14: 'LN2', 15: 'LN10', 16: '2PI',
        17: 'PI/6', 18: 'LOG10_2', 19: 'LOG2_10', 20: 'SQRT3/2'}
SIZE_NAME = {1: 's', 2: 'p', 3: 't', 4: 'q'}
COND = ['f', 'un', 'eq', 'ueq', 'olt', 'ult', 'ole', 'ule', 'sf', 'ngle', 'seq', 'ngl', 'lt', 'nge', 'le', 'ngt']
GPR = ['zero', 'at', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7',
       's0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 't8', 't9', 'k0', 'k1', 'gp', 'sp', 'fp', 'ra']


def phys_single(n):
    """Hardware single register index -> physical register (PPSSPP voffset)."""
    return ((n >> 2) & 7) * 16 + (n & 3) * 4 + (n >> 5)


def vec_regs(reg, size):
    """Physical registers read/written by a vector operand."""
    if size == 1:
        return [phys_single(reg & 0x7F)]
    reg &= 0x7F
    length = {2: 2, 3: 3, 4: 4}[size]
    row = (reg >> 5) & 2 if size != 3 else (reg >> 6) & 1
    mtx, col, transpose = (reg << 2) & 0x70, reg & 3, (reg >> 5) & 1
    if transpose:
        return [mtx + col + ((row + i) & 3) * 4 for i in range(length)]
    return [mtx + col * 4 + ((row + i) & 3) for i in range(length)]


def vname(reg, size):
    """PPSSPP-style notation: S + matrix + column + row, C/R for pairs/quads."""
    reg &= 0x7F
    mtx, col, transpose = (reg >> 2) & 7, reg & 3, (reg >> 5) & 1
    if size == 1:
        return 'S%d%d%d' % (mtx, col, (reg >> 5) & 3)
    row = (reg >> 5) & 2 if size != 3 else (reg >> 6) & 1
    c = 'R' if transpose else 'C'
    return '%s%d%d%d' % (c, mtx, row, col) if transpose else '%s%d%d%d' % (c, mtx, col, row)


class Dis:
    def __init__(self, data, base):
        self.d, self.base, self.phys, self.imports = data, base, False, {}

    @staticmethod
    def size(op):
        return ((op >> 7) & 1) + ((op >> 14) & 2) + 1

    def v(self, reg, size):
        s = vname(reg, size)
        if self.phys:
            s += '{%s}' % ','.join(str(r) for r in vec_regs(reg, size))
        return s

    def word(self, va):
        off = va - self.base
        return struct.unpack_from('<I', self.d, off)[0] if 0 <= off <= len(self.d) - 4 else None

    def vfpu(self, op, va):
        """Returns the text for a VFPU instruction (low 6 bits == 0x12), or None when unknown."""
        sz = self.size(op)
        suf = '.' + SIZE_NAME[sz]
        vd, vs, vt = op & 0x7F, (op >> 8) & 0x7F, (op >> 16) & 0x7F
        imm16 = op & 0xFFFF
        simm16 = imm16 - 0x10000 if imm16 & 0x8000 else imm16
        opn = op >> 26
        sub = (op >> 23) & 7
        if opn == 0x32:  # lv.s
            return 'lv.s %s, %d(%s)' % (self.v(((op >> 16) & 0x1F) | ((op & 3) << 5), 1),
                                         struct.unpack('<h', struct.pack('<H', op & 0xFFFC))[0], GPR[(op >> 21) & 31])
        if opn == 0x3A:  # sv.s
            return 'sv.s %s, %d(%s)' % (self.v(((op >> 16) & 0x1F) | ((op & 3) << 5), 1),
                                         struct.unpack('<h', struct.pack('<H', op & 0xFFFC))[0], GPR[(op >> 21) & 31])
        if opn in (0x36, 0x3E):  # lv.q / sv.q
            reg = ((op >> 16) & 0x1F) | ((op & 1) << 5)
            return '%s %s, %d(%s)%s' % ('lv.q' if opn == 0x36 else 'sv.q', self.v(reg, 4),
                                        struct.unpack('<h', struct.pack('<H', op & 0xFFFC))[0], GPR[(op >> 21) & 31],
                                        ', wb' if op & 2 else '')
        if opn in (0x33, 0x3B):  # lvl/lvr/svl/svr
            reg = ((op >> 16) & 0x1F) | ((op & 1) << 5)
            return '%s%s.q %s, %d(%s)' % ('lv' if opn == 0x33 else 'sv', 'r' if op & 2 else 'l', self.v(reg, 4),
                                          struct.unpack('<h', struct.pack('<H', op & 0xFFFC))[0], GPR[(op >> 21) & 31])
        if opn == 0x3F:
            return 'vflush'
        if opn == 0x18:  # VFPU0
            return {'0': 'vadd', '1': 'vsub', '2': 'vsbn', '7': 'vdiv'}.get(str(sub), '?%d' % sub) + \
                ' %s%s, %s, %s' % (suf, self.v(vd, sz), self.v(vs, sz), self.v(vt, sz))
        if opn == 0x19:  # VFPU1
            name = ['vmul', 'vdot', 'vscl', None, 'vhdp', 'vcrs', 'vdet', None][sub]
            if name is None:
                return None
            dsize = sz if name in ('vmul', 'vcrs') else 1
            if name == 'vscl':
                return 'vscl %s%s, %s, %s' % (suf, self.v(vd, sz), self.v(vs, sz), self.v(vt, 1))
            if name == 'vcrs':
                return 'vcrs.t %s, %s, %s' % (self.v(vd, 3), self.v(vs, 3), self.v(vt, 3))
            return '%s%s %s, %s, %s' % (name, suf, self.v(vd, dsize), self.v(vs, sz), self.v(vt, sz))
        if opn == 0x1B:  # VFPU3
            if sub == 0:
                return 'vcmp%s.%s %s, %s, %s%s' % (
                    '' if op & 0x100000 else 'o?', COND[(op >> 16) & 15], SIZE_NAME[(op & 0x8000 and 2 or 0) + ((op >> 7) & 1) + 1],
                    self.v(vd, sz), self.v(vs, sz), self.v(vt, sz))
            name = {2: 'vmin', 3: 'vmax', 5: 'vscmp', 6: 'vsge', 7: 'vslt'}.get(sub)
            if name is None:
                return None
            return '%s%s %s, %s, %s' % (name, suf, self.v(vd, sz), self.v(vs, sz), self.v(vt, sz))
        if opn == 0x34:  # jump table
            j = (op >> 21) & 31
            i = (op >> 16) & 31
            if j == 0:
                name = ['vmov', 'vabs', 'vneg', 'vidt', 'vsat0', 'vsat1', 'vzero', 'vone', None, None, None, None,
                        None, None, None, None, 'vrcp', 'vrsq', 'vsin', 'vcos', 'vexp2', 'vlog2', 'vsqrt', 'vasin',
                        'vnrcp', None, 'vnsin', None, 'vrexp2', None, None, None][i]
                if name is None:
                    return None
                if name == 'vidt':  # the 1 goes to lane vd&3 (pair: vd&1)
                    return 'vidt%s %s (1 at lane %d)' % (suf, self.v(vd, sz), vd & (3 if sz >= 3 else 1))
                if name in ('vzero', 'vone'):
                    return '%s%s %s' % (name, suf, self.v(vd, sz))
                return '%s%s %s, %s' % (name, suf, self.v(vd, sz), self.v(vs, sz))
            if j == 1:
                name = ['vrnds', 'vrndi', 'vrndf1', 'vrndf2', None, None, None, None, None, None, None, None, None, None,
                        None, None, None, None, 'vf2h', 'vh2f', None, None, 'vsbz', 'vlgb', 'vuc2ifs', 'vc2i', 'vus2i',
                        'vs2i', 'vi2uc', 'vi2c', 'vi2us', 'vi2s'][i]
                if name is None:
                    return None
                if name.startswith('vrnd'):
                    return '%s%s %s' % (name, suf, self.v(vd, sz))
                return '%s%s %s, %s' % (name, suf, self.v(vd, sz), self.v(vs, sz))
            if j == 2:
                name = ['vsrt1', 'vsrt2', 'vbfy1', 'vbfy2', 'vocp', 'vsocp', 'vfad', 'vavg', 'vsrt3', 'vsrt4', 'vsgn',
                        None, None, None, None, None, 'vmfvc', 'vmtvc'][i] if i < 18 else None
                if name is None:
                    return None
                if name == 'vmfvc':
                    return 'vmfvc %s, VFPU_CC%d' % (self.v(vd, 1), (op >> 16) & 31)
                if name == 'vmtvc':
                    return 'vmtvc VFPU_CC%d, %s' % ((op >> 16) & 31, self.v(vs, 1))
                return '%s%s %s, %s' % (name, suf, self.v(vd, sz), self.v(vs, sz))
            if j == 3:
                k = (op >> 16) & 31
                return 'vcst%s %s, %s' % (suf, self.v(vd, sz), VCST.get(k, 'VFPU_H[%d]' % k))
            if 16 <= j <= 19:
                return 'vf2i%s%s %s, %s, %d' % ('nzud'[j - 16], suf, self.v(vd, sz), self.v(vs, sz), (op >> 16) & 31)
            if j == 20:
                return 'vi2f%s %s, %s, %d' % (suf, self.v(vd, sz), self.v(vs, sz), (op >> 16) & 31)
            if j == 21:
                return 'vcmov%s %s, %s, %s, tf=%d mm=%d' % (suf, self.v(vd, sz), self.v(vs, sz), self.v(vt, sz),
                                                            (op >> 19) & 1, (op >> 16) & 7)
            if j >= 24:
                return 'vwbn %s, %s, imm=%x' % (self.v(vd, sz), self.v(vs, sz), imm16)
            return None
        if opn == 0x37:  # prefixes and immediates
            if sub in (0, 1, 2, 3, 4, 5):
                return self.prefix('vpfx' + 'std'[sub // 2], op)
            if sub == 6:  # destination is the vt field, immediate is the low 16 bits (PPSSPP Int_Viim)
                return 'viim.s %s, %d' % (self.v(vt, 1), simm16)
            return 'vfim.s %s, %r (half %04x)' % (self.v(vt, 1), half(imm16), imm16)
        if opn == 0x3C:  # matrix group
            i = (op >> 16) & 31
            if i < 4:
                return 'vmmul%s %s, %s, %s' % ('.q' if sz == 4 else '.t' if sz == 3 else '.p', self.m(vd, sz), self.m(vs, sz), self.m(vt, sz))
            if i < 16:
                return 'vtfm%d%s %s, %s, %s' % (i // 4 + 1, suf, self.v(vd, sz), self.m(vs, sz), self.v(vt, sz))
            if i < 20:
                return 'vmscl%s %s, %s, %s' % ('.q' if sz == 4 else '.t' if sz == 3 else '.p', self.m(vd, sz), self.m(vs, sz), self.v(vt, 1))
            if i < 24:
                return 'vcrsp.t/vqmul.q %s, %s, %s' % (self.v(vd, sz), self.v(vs, sz), self.v(vt, sz))
            if i == 28:
                k = (op >> 16) & 15
                name = {0: 'vmmov', 3: 'vmidt', 6: 'vmzero', 7: 'vmone'}.get(k)
                return ('%s%s %s%s' % (name, SIZE_NAME[(sz + 1) // 2 + 1], self.m(vd, sz),
                                        '' if name in ('vmidt', 'vmzero', 'vmone') else ', ' + self.m(vs, sz))) if name else None
            if i == 29:
                k, lanes = (op >> 16) & 31, []
                for _ in range(sz):
                    lanes.append(['0', 'sin', 'cos', '1'][k & 3])
                    k >>= 2
                return 'vrot%s %s, %s, [%s]' % (suf, self.v(vd, sz), self.v(vs, 1), ','.join(lanes))
            return None
        return None

    def m(self, reg, sz):
        """Matrix operand: matrix number, size, transpose flag and the row/column start offset."""
        reg &= 0x7F
        mtx = (reg >> 2) & 7
        # transpose = bit 5; 4x4 row start = bit 6; column start = bits 0-1 (see ReadMatrix)
        tr = (reg >> 5) & 1
        row = (reg >> 5) & 2
        col = reg & 3
        s = 'M%d%s%s' % (mtx, {1: '(1x1)', 2: '(2x2)', 3: '(3x3)', 4: '(4x4)'}[sz], 'T' if tr else '')
        if row or col:
            s += '[r%d,c%d]' % (row, col)
        if self.phys:
            s += '{%d..%d}' % (mtx * 16, mtx * 16 + 15)
        return s

    def prefix(self, kind, op):
        data = op & 0xFFFFF
        lanes = []
        for i in range(4):
            swz, ab, const, neg = (data >> (2 * i)) & 3, (data >> (8 + i)) & 1, (data >> (12 + i)) & 1, (data >> (16 + i)) & 1
            if kind == 'vpfxd':
                lanes.append('%d%s' % (swz, ['', ' sat0', ' sat1', ' sat'][0]) if False else 'mask=%d sat=%d' % (ab, swz))
            else:
                lanes.append('%s%s%s%s' % ('-' if neg else '', 'C' if const else '', 'abs ' if ab else '', 'xyzw'[swz]))
        return '%s %s  [%s]' % (kind, ','.join(lanes), ' '.join(lanes))

    def cop2(self, op, va):
        rs, rt, rd = (op >> 21) & 31, (op >> 16) & 31, (op >> 11) & 31
        if rs in (0, 2, 3):
            return 'mfv %s, %s' % (GPR[rt], self.v(op & 0xFF, 1))
        if rs in (4, 6, 7):
            return 'mtv %s, %s' % (GPR[rt], self.v(op & 0xFF, 1))
        if rs == 8:
            name = 'bc2' + ('t' if rt & 1 else 'f') + ('l' if rt & 2 else '')
            off = (op & 0xFFFF) - 0x10000 if op & 0x8000 else op & 0xFFFF
            return '%s 0x%08x' % (name, va + 4 + off * 4)
        return None

    def mips(self, op, va):
        opn = op >> 26
        rs, rt, rd, sa = (op >> 21) & 31, (op >> 16) & 31, (op >> 11) & 31, (op >> 6) & 31
        imm = op & 0xFFFF
        simm = imm - 0x10000 if imm & 0x8000 else imm
        boff = va + 4 + simm * 4
        if opn == 0:
            f = op & 63
            table = {0: 'sll %s, %s, %d' % (GPR[rd], GPR[rt], sa), 2: 'srl %s, %s, %d' % (GPR[rd], GPR[rt], sa),
                     3: 'sra %s, %s, %d' % (GPR[rd], GPR[rt], sa), 4: 'sllv %s, %s, %s' % (GPR[rd], GPR[rt], GPR[rs]),
                     6: 'srlv %s, %s, %s' % (GPR[rd], GPR[rt], GPR[rs]), 7: 'srav %s, %s, %s' % (GPR[rd], GPR[rt], GPR[rs]),
                     8: 'jr %s' % GPR[rs], 9: 'jalr %s, %s' % (GPR[rd], GPR[rs]), 10: 'movz %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]),
                     11: 'movn %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 12: 'syscall 0x%x' % ((op >> 6) & 0xFFFFF),
                     13: 'break', 16: 'mfhi %s' % GPR[rd], 17: 'mthi %s' % GPR[rs], 18: 'mflo %s' % GPR[rd], 19: 'mtlo %s' % GPR[rs],
                     24: 'mult %s, %s' % (GPR[rs], GPR[rt]), 25: 'multu %s, %s' % (GPR[rs], GPR[rt]),
                     26: 'div %s, %s' % (GPR[rs], GPR[rt]), 27: 'divu %s, %s' % (GPR[rs], GPR[rt]),
                     32: 'add %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 33: 'addu %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]),
                     34: 'sub %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 35: 'subu %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]),
                     36: 'and %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 37: 'or %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]),
                     38: 'xor %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 39: 'nor %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]),
                     42: 'slt %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 43: 'sltu %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]),
                     44: 'max %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt]), 45: 'min %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt])}
            if f == 0 and op == 0:
                return 'nop'
            return table.get(f, 'special?%d' % f)
        if opn == 1:
            name = {0: 'bltz', 1: 'bgez', 16: 'bltzal', 17: 'bgezal'}.get(rt, 'regimm?%d' % rt)
            return '%s %s, 0x%08x' % (name, GPR[rs], boff)
        if opn == 2:
            return 'j 0x%08x' % (((op & 0x3FFFFFF) << 2) | (va & 0xF0000000))
        if opn == 3:
            return 'jal 0x%08x' % (((op & 0x3FFFFFF) << 2) | (va & 0xF0000000))
        if opn in (4, 5):
            return '%s %s, %s, 0x%08x' % ('beq' if opn == 4 else 'bne', GPR[rs], GPR[rt], boff)
        if opn in (6, 7):
            return '%s %s, 0x%08x' % ('blez' if opn == 6 else 'bgtz', GPR[rs], boff)
        if opn == 8:
            return 'addi %s, %s, %d' % (GPR[rt], GPR[rs], simm)
        if opn == 9:
            return 'addiu %s, %s, %d' % (GPR[rt], GPR[rs], simm)
        if opn == 10:
            return 'slti %s, %s, %d' % (GPR[rt], GPR[rs], simm)
        if opn == 11:
            return 'sltiu %s, %s, %d' % (GPR[rt], GPR[rs], simm)
        if opn in (12, 13, 14):
            return '%s %s, %s, 0x%x' % ({12: 'andi', 13: 'ori', 14: 'xori'}[opn], GPR[rt], GPR[rs], imm)
        if opn == 15:
            return 'lui %s, 0x%x' % (GPR[rt], imm)
        if opn == 17:  # FPU
            if rs == 0:
                return 'mfc1 %s, f%d' % (GPR[rt], rd)
            if rs == 2:
                return 'cfc1 %s, f%d' % (GPR[rt], rd)
            if rs == 4:
                return 'mtc1 %s, f%d' % (GPR[rt], rd)
            if rs == 6:
                return 'ctc1 %s, f%d' % (GPR[rt], rd)
            if rs == 8:
                name = 'bc1' + ('t' if rt & 1 else 'f') + ('l' if rt & 2 else '')
                return '%s 0x%08x' % (name, boff)
            fmt, f = rs, op & 63
            fd = (op >> 6) & 31
            if fmt in (16, 17):
                s = 's' if fmt == 16 else 'd'
                ops = {0: 'add', 1: 'sub', 2: 'mul', 3: 'div', 4: 'sqrt', 5: 'abs', 6: 'mov', 7: 'neg', 8: 'round.w',
                       12: 'trunc.w', 13: 'floor.w', 14: 'ceil.w', 32: 'cvt.s', 36: 'cvt.w'}
                if f in ops:
                    n = ops[f]
                    if n.startswith('cvt'):
                        return '%s.%s.%s f%d, f%d' % (n, 'w' if f == 32 else s, 'w' if f == 36 else s, fd, rd)
                    if n in ('add', 'sub', 'mul', 'div'):
                        return '%s.%s f%d, f%d, f%d' % (n, s, fd, rd, rt)
                    return '%s.%s f%d, f%d' % (n, s, fd, rd)
                if f >= 48:
                    return 'c.%s.s f%d, f%d' % (COND[(op >> 3) & 15], rd, rt)
            elif fmt == 20 and f == 32:
                return 'cvt.s.w f%d, f%d' % (fd, rd)
            return 'cop1? %08x' % op
        if opn == 28:  # special2
            f = op & 63
            if f == 2:
                return 'mul %s, %s, %s' % (GPR[rd], GPR[rs], GPR[rt])
            if f == 0x20:
                return 'clz %s, %s' % (GPR[rd], GPR[rs])
        if opn == 31:  # special3: Allegrex ext, ins and the byte/half sign extensions
            f, sa = op & 63, (op >> 6) & 31
            if f == 0x20 and sa in (16, 24):
                return '%s %s, %s' % ('seb' if sa == 16 else 'seh', GPR[rd], GPR[rt])
            pos = sa + 8 if op & 0x40 else sa   # bit 6 adds 8 to the field position
            if f == 0:
                return 'ext %s, %s, %d, %d' % (GPR[rt], GPR[rs], pos, rd + 1)
            if f == 4:
                return 'ins %s, %s, %d, %d' % (GPR[rt], GPR[rs], pos, rd + 1 - pos)
            return 'special3?%d %08x' % (f, op)
        if opn in (32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 46, 48, 49, 52, 56, 57, 60):
            name = {32: 'lb', 33: 'lh', 34: 'lwl', 35: 'lw', 36: 'lbu', 37: 'lhu', 38: 'lwr', 40: 'sb', 41: 'sh', 42: 'swl',
                    43: 'sw', 46: 'swr', 48: 'll', 49: 'lwc1', 52: 'ldc1', 56: 'sc', 57: 'swc1', 60: 'sdc1'}[opn]
            reg = 'f%d' % rt if opn in (49, 52, 57, 60) else GPR[rt]
            return '%s %s, %d(%s)' % (name, reg, simm, GPR[rs])
        if opn == 16:  # cop0
            if rs == 0:
                return 'mfc0 %s, cp0r%d' % (GPR[rt], rd)
            if rs == 4:
                return 'mtc0 %s, cp0r%d' % (GPR[rt], rd)
            if op & 0x3FFFFFF in (0x10, 0x18):   # eret / deret
                return 'eret' if (op & 63) == 24 else 'rfe'
            return 'cop0? %08x' % op
        if opn == 0x14:
            return '%s %s, %s, 0x%08x' % ('beqzl' if rt == 0 else 'beql', GPR[rs], GPR[rt], boff)
        return '.word %08x' % op

    def line(self, va):
        op = self.word(va)
        if op is None:
            return '%08x: ????????' % va
        opn = op >> 26
        text = None
        if opn == 0x12:
            text = self.cop2(op, va)
        elif opn in (0x18, 0x19, 0x1B, 0x34, 0x37, 0x3C, 0x32, 0x33, 0x36, 0x3A, 0x3B, 0x3E, 0x3F):
            text = self.vfpu(op, va)
        if text is None:
            text = self.mips(op, va)
        if opn == 3 and self.imports:   # the callee is a system function
            text += '  ; ' + self.imports.get(((op & 0x3FFFFFF) << 2) | (va & 0xF0000000), '?')
        return '%08x: %08x  %s' % (va, op, text)


def half(h):
    e, m = (h >> 10) & 31, h & 0x3FF
    val = (m / 1024.0 if e == 0 else (1 + m / 1024.0) * 2.0 ** (e - 15)) * (-1 if h & 0x8000 else 1)
    return round(val, 6)


def load_elf(path):
    """Returns (bytes, list of (vaddr, fileoff, size)) for every PT_LOAD segment."""
    d = open(path, 'rb').read()
    phoff, phentsize, phnum = struct.unpack_from('<I', d, 28)[0], struct.unpack_from('<H', d, 42)[0], struct.unpack_from('<H', d, 44)[0]
    segs = []
    for i in range(phnum):
        p_type, p_off, p_vaddr, _, p_filesz, _, _, _ = struct.unpack_from('<8I', d, phoff + i * phentsize)
        if p_type == 1:
            segs.append((p_vaddr, p_off, p_filesz))
    return d, segs


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    d, segs = load_elf(args[0])
    va, count = int(args[1], 16), int(args[2])
    seg = next(s for s in segs if s[0] <= va < s[0] + s[2])
    dis = Dis(d[seg[1]:seg[1] + seg[2]], seg[0])
    dis.phys = '--phys' in sys.argv
    ref = sys.argv[sys.argv.index('--ref') + 1] if '--ref' in sys.argv else None
    if '--names' in sys.argv or ref or (len(args) > 3 and args[3] == '--names'):
        try:
            dis.imports = imports.table(args[0], ref)
        except (ValueError, KeyError, struct.error):   # no import table in this file
            pass
    for i in range(count):
        print(dis.line(va + 4 * i))


if __name__ == '__main__':
    main()
