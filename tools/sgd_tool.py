#!/usr/bin/env python3
"""Reads Sony SGXD sound banks (.sgd, .sgh + .sgb) and decodes them to OGG Vorbis.

A bank is 'SGXD', u32 bank name offset, u32 header size (= data offset of a .sgd) and u32 data
size (bit 31 set in a .sgd; a .sgh keeps its data in a same-named .sgb). Chunks follow from 0x10:
{ char tag[4]; u32 size; u32 0; u32 count }, next chunk = tag + 8 + size.
  WAVE  count records of 0x38 bytes: u32 flags, u32 name offset, u8 codec, u8 channels, u32 rate,
        u32 samples (0x20), i32 loop start, i32 loop end (0xffffffff = none), u32 size (0x2c),
        u32 data offset (0x30), u32 padded size. Codec 3 = PSX ADPCM (mono, 16 bytes = 28 samples,
        one silent block first that the sample count of a wave without a loop leaves out);
        codec 4 = an ATRAC3plus RIFF WAVE ('fmt ' 0x34 bytes, 'fact' { valid samples; skip samples },
        optional 'smpl' loop, 'data' frames of 376 bytes = 2048 samples).
  RGND  count programs { u32 tone count; u32 tone offset }; a tone is 14 u32: +0x00 flags (9 in
        every bank here), +0x0c four bytes handed to the voice setup, +0x18 key low, +0x19 key high
        (equal here: one key per tone), +0x1c root note, +0x1d fine (1/128 semitone), +0x1e
        multiplier (i16, always 0x1000 here), +0x20 volume (0x1000 = 1), +0x22 pan (always 0 here),
        +0x34 wave index.
  SEQD  u32 offsets[count] (0 = empty) to sequences { u32 0; u32 track count; u32 track offsets };
        a track is u32 type (0 = sound effect, 1 = music), u32 name offset, i16 category,
        i16 resolution (ticks per quarter note), u16 volume L, u16 volume R, u32 length, events.
  NAME  count entries { u32 id; u32 name offset }: 0 = bank, 0x30000000 = the one stream of a
        stream bank, 0x20000000 | sequence << 16 | track = a track.
Events are a status byte >= 0xa0 with typed operands:
  0x0n n packed BCD bytes = decimal number   0x1n its negative   0x2n random: min, max, step
  0x3n system value   0x4n indirect value   0x5n weighted list   a status = not given (default)
  b0 request, sequence, track, -: start another track of the bank (random track = variations)
  c0 note, type, value, ticks, relative, all: set a parameter of the sounding note: a jump
       when ticks = 0, otherwise a straight ramp from the value the parameter has at that
       moment; relative adds to it; all = 1 also reaches the other players of the track
       (0x0886d9bc, 0x0886ff00, 0x08871a2c). type 0 = volume (0x1000 = 1, never below 0),
       1 = pan (+-0x1000), 2 / 3 = left / right level, 7 = pitch in 1/128 semitone (never
       below -0x1800), 16-21 ... = target, rate and depth of the low frequency oscillators,
       which are not played here (type table 0x08903610, defaults 0x089036d0)
  d0 note, program, key, velocity: note on        d1 / d2 note, -: note off      d3 note, mode:
       wait for the end of a note       e0-e8 register byte, a, b: register = a <op> b   f1 ticks: wait
  f2 / f3 count, f4: loop (count <= 0: endless)         f5-f8 a, b, label: conditional jump
  f9 label        ff end
The note-on handler (0x08870c1c) takes the first tone of program `program` whose key range holds
`key` and plays its wave with volume x velocity / 0x1000 at a pitch in 1/4096 of the wave's own
rate: a new voice starts at ((rate << 12) * RATE_FACTOR) >> 45 (0x08870b60; 4096 for 44100 Hz),
x the tone's multiplier >> 12, x the ratio of (key - root) * 128 + fine >> 12 unless bit 1 of the
tone's flags is set (0x08870e5c, 0x08870ea0). pitch_ratio() is that ratio as 0x08863024 computes
it: never below -48 semitones, SEMITONES and FRACTIONS looked up apart and multiplied, >> 12; a
c0 type 7 pitch moves a sounding voice the same way (0x08872084). The same note id again releases
the voice still sounding. The mix (0x08871d50, 0x088784ac) is
level x volume, left and right each x pan gain: a sine table of 4096 steps read 135 and 45
degrees past the pan position (0x0887a074; `ext s0, s0, 1, 12` there takes (pan >> 1) & 0xFFF,
so a pan unit is 1/8192 turn: 0 is the middle at 0.707 on both sides, -1024 is full left and
+1024 full right, which is the range the sequences use). A tick is 1000000 /
resolution us for type 0 and 500000 / resolution us for type 1 (0x088ebf8c).
All of this was read from the SGX library of the game's own EBOOT: command interpreter
0x0886dee4, operands 0x0886d0e8, loops 0x0886c9ac / 0x0886ca3c, child track 0x0886ddc4.

usage: sgd_tool.py info <sgd | sgh>... [--events]
       sgd_tool.py scan <assets_root> --iso-audio <dir>
       sgd_tool.py export <assets_root> --iso-audio <dir> --out-dir audio/
                        [--ffmpeg <exe>] [--filter <text>]
"""
import argparse
import collections
import concurrent.futures as futures
import hashlib
import json
import os
import random
import re
import struct
import subprocess
import sys
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_FFMPEG = os.path.join(ROOT, '.tools', 'ffmpeg', 'ffmpeg-9.1-essentials_build', 'bin', 'ffmpeg.exe')
LANGUAGES = {'9': 'ko', '10': 'zh-TW', '12': 'en'}
ARCHIVE = re.compile(r'\.xb(9|10|12)?/')
OPERANDS = {0xb0: 4, 0xb1: 1, 0xb2: 1, 0xb3: 2, 0xc0: 6, 0xc1: 3, 0xc2: 4, 0xc3: 11, 0xd0: 4,
            0xd1: 2, 0xd2: 2, 0xd3: 2, 0xd4: 7, 0xd5: 7, 0xf0: 0, 0xf1: 1, 0xf2: 1, 0xf3: 1,
            0xf4: 0, 0xf5: 3, 0xf6: 3, 0xf7: 3, 0xf8: 3, 0xf9: 1, 0xfa: 2, 0xfb: 3, 0xfe: 1, 0xff: 0}
DEFAULTS = {0xc2: (0, 12, 12, 0), 0xd0: (0, 0, 0, 0x1000), 0xd4: (0, 0, 0x1000, 0x80, 0, 0, 0),
            0xd5: (0, 0, 0x1000, 0x80, 0, 0, 0)}
NOTE_ON = (0xd0, 0xd4, 0xd5)
# c0 types the bake plays: volume, pan, left / right level, pitch; the other types steer the
# oscillators of a voice
VOLUME, PAN, LEFT, RIGHT, PITCH = 0, 1, 2, 3, 7
PLAYED = frozenset((VOLUME, PAN, LEFT, RIGHT, PITCH))
COEFF = ((0, 0), (60, 0), (115, -52), (98, -55))
# microseconds per quarter note (0x088ebf8c) by track type
TICK_BASE = {0: 1000000, 1: 500000}
# an endless loop or a wait without end is cut here (the SGX interpreter has no such limit)
MAX_SECONDS, MAX_STEPS = 30.0, 20000
QUALITY = {'stream': 4, 'bank': 4}   # libvorbis quality
# A new voice starts at the pitch of its wave's rate: ((rate << 12) * RATE_FACTOR) >> 45
# (0x08870b60); the constant is 2 ** 45 / 44100 rounded, so 0x1000 is 44100 Hz
RATE_FACTOR = 0x2F8DF18F
# The pitch tables of the SGX library (EBOOT 0x08903764 and 0x089038e8): SEMITONES[i] is the ratio
# in 1/4096 of i - 48 whole semitones, FRACTIONS[i] of (i - 128) / 128 semitone; (product >> 12)
# is the ratio of any pitch in 1/128 semitone, as much as 3.6 cents off equal temperament
SEMITONES = (256, 271, 287, 304, 322, 341, 362, 383, 406, 430, 456, 483, 512, 542, 574, 608, 645, 683, 724, 767, 812, 861, 912, 966, 1024, 1084, 1149, 1217, 1290, 1366, 1448, 1534, 1625, 1722, 1824, 1933, 2048, 2169, 2298, 2435, 2580, 2733, 2896, 3068, 3250, 3444, 3649, 3866, 4096, 4339, 4597, 4870, 5160, 5467, 5792, 6137, 6501, 6888, 7298, 7732, 8192, 8679, 9195, 9741, 10321, 10935, 11585, 12274, 13003, 13777, 14596, 15464, 16384, 17358, 18390, 19483, 20642, 21870, 23170, 24548, 26007, 27554, 29192, 30928, 32768, 34716, 36780, 38967, 41285, 43740, 46340, 49096, 52015, 55108, 58385, 61857, 65536)
FRACTIONS = (3866, 3867, 3869, 3871, 3873, 3874, 3876, 3878, 3880, 3881, 3883, 3885, 3887, 3888, 3890, 3892, 3894, 3895, 3897, 3899, 3901, 3902, 3904, 3906, 3908, 3909, 3911, 3913, 3915, 3917, 3918, 3920, 3922, 3924, 3925, 3927, 3929, 3931, 3932, 3934, 3936, 3938, 3940, 3941, 3943, 3945, 3947, 3948, 3950, 3952, 3954, 3956, 3957, 3959, 3961, 3963, 3965, 3966, 3968, 3970, 3972, 3974, 3975, 3977, 3979, 3981, 3982, 3984, 3986, 3988, 3990, 3991, 3993, 3995, 3997, 3999, 4001, 4002, 4004, 4006, 4008, 4010, 4011, 4013, 4015, 4017, 4019, 4020, 4022, 4024, 4026, 4028, 4029, 4031, 4033, 4035, 4037, 4039, 4040, 4042, 4044, 4046, 4048, 4050, 4051, 4053, 4055, 4057, 4059, 4061, 4062, 4064, 4066, 4068, 4070, 4072, 4073, 4075, 4077, 4079, 4081, 4083, 4084, 4086, 4088, 4090, 4092, 4094, 4096, 4097, 4099, 4101, 4103, 4105, 4107, 4108, 4110, 4112, 4114, 4116, 4118, 4120, 4121, 4123, 4125, 4127, 4129, 4131, 4133, 4135, 4136, 4138, 4140, 4142, 4144, 4146, 4148, 4149, 4151, 4153, 4155, 4157, 4159, 4161, 4163, 4164, 4166, 4168, 4170, 4172, 4174, 4176, 4178, 4180, 4181, 4183, 4185, 4187, 4189, 4191, 4193, 4195, 4197, 4198, 4200, 4202, 4204, 4206, 4208, 4210, 4212, 4214, 4216, 4217, 4219, 4221, 4223, 4225, 4227, 4229, 4231, 4233, 4235, 4237, 4238, 4240, 4242, 4244, 4246, 4248, 4250, 4252, 4254, 4256, 4258, 4260, 4261, 4263, 4265, 4267, 4269, 4271, 4273, 4275, 4277, 4279, 4281, 4283, 4285, 4287, 4288, 4290, 4292, 4294, 4296, 4298, 4300, 4302, 4304, 4306, 4308, 4310, 4312, 4314, 4316, 4318, 4320, 4321, 4323, 4325, 4327, 4329, 4331, 4333, 4335, 4337)
SEMITONE_TABLE, FRACTION_TABLE = np.array(SEMITONES, np.int64), np.array(FRACTIONS, np.int64)

EXE = None   # ffmpeg, set by export
CLASSES = collections.Counter()   # operand lead bytes met by Reader


def cstr(d, off):
    return d[off:d.index(b'\0', off)].decode('ascii', 'replace') if 0 < off < len(d) else ''


class Reader:
    """The typed operands of an event list, as the interpreter reads them."""

    def __init__(self, d, problems):
        self.d, self.pos, self.problems = d, 0, problems

    def number(self, n):
        """n bytes of packed BCD, two decimal digits each."""
        value = 0
        for _ in range(n):
            b = self.d[self.pos]
            self.pos += 1
            if b >> 4 > 9 or b & 0xf > 9:
                self.problems.append('BCD digit > 9')
            value = value * 100 + (b >> 4) * 10 + (b & 0xf)
        return value

    def value(self, default=0):
        """A typed operand; a status byte means 'not given' and gives the default."""
        b = self.d[self.pos]
        if b & 0xf0 >= 0xa0:
            return default
        self.pos += 1
        cls, n = b & 0xf0, b & 0xf
        CLASSES[b] += 1
        if cls == 0x00:
            return self.number(n)
        if cls == 0x10:
            return -self.number(n)
        if cls == 0x20:
            low, high, step = self.value(), self.value(), self.value()
            return ('rand', low, high, step)
        if cls in (0x30, 0x40):
            return ('system' if cls == 0x30 else 'indirect', self.number(n))
        if cls == 0x50:
            return ('list', [[self.value(), self.value()] for _ in range(self.number(n))])
        raise ValueError('unknown operand class %#x' % b)


def parse_events(d):
    """(status, values) tuples of a track and the problems met."""
    events, problems = [], []
    r = Reader(d, problems)
    while r.pos < len(d):
        at, status = r.pos, d[r.pos]
        if status < 0xa0:            # the interpreter skips such bytes at the status position
            problems.append('skipped byte %#x' % status)
            r.pos += 1
            continue
        r.pos += 1
        try:
            if status == 0xff:
                values = []
                if r.pos != len(d):
                    problems.append('bytes after the end (%d)' % (len(d) - r.pos))
            elif status in OPERANDS:
                defaults = DEFAULTS.get(status, ())
                values = [r.value(defaults[i] if i < len(defaults) else 0) for i in range(OPERANDS[status])]
            elif 0xe0 <= status <= 0xe8:
                register = d[r.pos]
                r.pos += 1
                values = [register >> 4, r.number(register & 0xf), r.value(), r.value()]
            else:
                problems.append('unknown status %#x' % status)
                break
        except IndexError:
            problems.append('data ends inside status %#x' % status)
            break
        except ValueError as e:
            problems.append(str(e))
            break
        events.append((status, values))
        if status == 0xff:
            break
    if not events or events[-1][0] != 0xff:
        problems.append('no end status')
    return events, problems


def first(v):
    """The number an operand surely is (random takes its first value), else None."""
    if isinstance(v, int):
        return v
    if v[0] == 'rand':
        return first(v[1])
    if v[0] == 'list':
        return first(v[1][0][0])
    return None


def roll(v, dice):
    """The number an operand surely is, random operands drawing afresh every time (the interpreter
    rolls at each event, so two notes with the same random pitch part rarely agree), else None."""
    if isinstance(v, int):
        return v
    if v[0] == 'rand':
        low, high, step = (roll(x, dice) for x in v[1:4])
        if None in (low, high, step):
            return None
        return low if step <= 0 or high <= low else low + step * dice.randrange((high - low) // step + 1)
    if v[0] == 'list':
        return roll(v[1][0][0], dice) if v[1] else None
    return None


def parse_bank(header, body, label):
    """The chunks of a bank: waves, programs (grounds), sequences with their parsed tracks."""
    if header[:4] != b'SGXD':
        raise ValueError('%s: not an SGXD bank' % label)
    name_off, header_size, data_size = struct.unpack_from('<3I', header, 4)
    inline = len(header) != header_size or data_size >> 31
    chunks = {}
    p = 0x10
    while p + 16 <= header_size <= len(header):
        size, _, count = struct.unpack_from('<3I', header, p + 4)
        chunks[header[p:p + 4].decode('ascii', 'replace')] = (p + 16, count)
        p += 8 + size
    names = {}
    base, count = chunks.get('NAME', (0, 0))
    for k in range(count):
        i, off = struct.unpack_from('<II', header, base + 8 * k)
        names[i] = cstr(header, off)
    waves = []
    base, count = chunks.get('WAVE', (0, 0))
    for k in range(count):
        o = base + 0x38 * k
        codec, channels, rate = struct.unpack_from('<BBxxI', header, o + 8)
        samples, loop_start, loop_end, size, offset, padded = struct.unpack_from('<iiiIII', header, o + 0x20)
        waves.append(dict(index=k, name=cstr(header, struct.unpack_from('<I', header, o + 4)[0]), codec=codec,
                          channels=channels, rate=rate, samples=samples,
                          loop=None if loop_start < 0 or loop_end < 0 else [loop_start, loop_end],
                          size=size or padded, offset=offset))
    grounds = []
    base, count = chunks.get('RGND', (0, 0))
    for k in range(count):
        tones, tone_off = struct.unpack_from('<II', header, base + 8 * k)
        ground = []
        for t in range(tones):
            o = tone_off + 56 * t
            lo, hi, root, fine, mult = struct.unpack_from('<bbxxbbh', header, o + 0x18)
            volume, pan = struct.unpack_from('<HH', header, o + 0x20)
            ground.append(dict(key=[lo, hi], root=root, fine=fine, mult=mult, volume=volume, pan=pan,
                               wave=struct.unpack_from('<I', header, o + 0x34)[0], flags=struct.unpack_from('<I', header, o)[0]))
        grounds.append(ground)
    sequences = []
    base, count = chunks.get('SEQD', (0, 0))
    for s in range(count):
        off = struct.unpack_from('<I', header, base + 4 * s)[0]
        tracks = []
        if off:
            n = struct.unpack_from('<I', header, off + 4)[0]
            for t, to in enumerate(struct.unpack_from('<%dI' % n, header, off + 8)):
                if not to:
                    tracks.append(None)
                    continue
                type_, _, category, resolution, vol_l, vol_r, length = struct.unpack_from('<IIhhHHI', header, to)
                events, problems = parse_events(header[to + 20:to + 20 + length])
                tracks.append(dict(index=t, name=names.get(0x20000000 | (s << 16) | t, ''), type=type_,
                                   category=category, resolution=resolution, volume=[vol_l, vol_r], length=length,
                                   events=events, problems=problems))
        sequences.append(tracks)
    return dict(label=label, name=cstr(header, name_off), inline=inline, header_size=header_size,
                data_offset=header_size if inline else 0, data=header if inline else body or b'',
                chunks=chunks, waves=waves, grounds=grounds, sequences=sequences, names=names)


def riff_info(d, label):
    """The chunks of an ATRAC3plus RIFF WAVE."""
    if d[:4] != b'RIFF' or d[8:12] != b'WAVE':
        raise ValueError('%s: not a RIFF WAVE%s' % (label, ' (a stream header without its .sgb body)' if not d[:4] else ''))
    info = dict(channels=0, rate=0, align=0, valid=None, skip=None, loop=None, frames=0)
    p = 12
    while p + 8 <= len(d):
        tag, size = d[p:p + 4], struct.unpack_from('<I', d, p + 4)[0]
        body = p + 8
        if tag == b'fmt ':
            _, channels, rate, _, align = struct.unpack_from('<HHIIH', d, body)
            info.update(channels=channels, rate=rate, align=align)
        elif tag == b'fact':
            info['valid'], info['skip'] = struct.unpack_from('<II', d, body)
        elif tag == b'smpl':
            loops = struct.unpack_from('<I', d, body + 0x1c)[0]
            if loops:
                info['loop'] = list(struct.unpack_from('<II', d, body + 0x24 + 24 * (loops - 1) + 8))
        elif tag == b'data':
            info['frames'] = size // info['align'] if info['align'] else 0
        p = body + size + (size & 1)
    if not info['frames'] or info['valid'] is None:
        raise ValueError('%s: no data or fact chunk' % label)
    return info


def ffmpeg(args, data=None):
    """Runs ffmpeg quietly; data goes to stdin, stdout comes back."""
    p = subprocess.run([EXE, '-nostdin', '-loglevel', 'error', '-y'] + args, input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        raise RuntimeError(p.stderr.decode('utf-8', 'replace').strip()[-400:] or 'exit %d' % p.returncode)
    return p.stdout


def decode_psx(d):
    """PSX ADPCM: 16-byte blocks of 28 samples (a header byte, low nibbles, high nibbles)."""
    a = np.frombuffer(d[:len(d) // 16 * 16], np.uint8).reshape(-1, 16).astype(np.int64)
    n = np.empty((len(a), 28), np.int64)
    n[:, 0::2], n[:, 1::2] = a[:, 1:15] & 0xf, a[:, 1:15] >> 4
    n = np.where(n < 8, n, n - 16) << 12 >> (a[:, 0] & 0xf)[:, None]
    c = np.array(COEFF, np.int64)[(a[:, 0] >> 4) & 0x3]
    h1 = np.zeros(len(a), np.int64)
    h2 = h1.copy()
    out = np.empty((len(a), 28), np.int16)
    for i in range(28):
        s = np.clip(n[:, i] + ((h1 * c[:, 0] + h2 * c[:, 1]) >> 6), -32768, 32767)
        out[:, i] = s
        h2, h1 = h1, s
    return out.reshape(-1)


def wave_data(bank, k):
    """The bytes of wave k."""
    w = bank['waves'][k]
    o = bank['data_offset'] + w['offset']
    return bank['data'][o:o + w['size']]


def wave_pcm(bank, k):
    """Wave k as float32 (channels, samples) at its own rate, decoded once."""
    cache = bank.setdefault('_pcm', {})
    if k not in cache:
        w = bank['waves'][k]
        d = wave_data(bank, k)
        if w['codec'] == 3:
            pcm = decode_psx(d).astype(np.float32) / 32768
            # every stream starts with one silent block that the sample counts leave out
            bank.setdefault('_trim', {})[k] = 28 if len(pcm) >= 28 and not pcm[:28].any() else 0
            pcm = pcm[bank['_trim'][k]:]
        elif w['codec'] == 4:
            info = riff_info(d, '%s wave %d' % (bank['label'], k))
            pcm = ffmpeg(['-f', 'wav', '-i', 'pipe:0', '-f', 's16le', '-c:a', 'pcm_s16le', 'pipe:1'], d)
            pcm = np.frombuffer(pcm, np.int16).reshape(-1, info['channels']).astype(np.float32) / 32768
            pcm = pcm[info['skip']:info['skip'] + info['valid']]
        else:
            raise ValueError('%s: wave %d has codec %d' % (bank['label'], k, w['codec']))
        cache[k] = pcm.reshape(-1, w['channels']).T.copy()
    return cache[k]


def stream_pcm(bank):
    """A one-stream bank as int16 (samples, channels), the encoder silence cut off."""
    info = riff_info(wave_data(bank, 0), bank['label'])
    pcm = ffmpeg(['-f', 'wav', '-i', 'pipe:0', '-f', 's16le', '-c:a', 'pcm_s16le', 'pipe:1'], wave_data(bank, 0))
    pcm = np.frombuffer(pcm, np.int16).reshape(-1, info['channels'])
    n = bank['waves'][0]['samples']
    return pcm[info['skip']:info['skip'] + (n if 0 < n <= info['valid'] else info['valid'])], info


def pitch_ratio(pitch):
    """The playback ratio in 1/4096 of a pitch in 1/128 semitone, as 0x08863024 computes it: never
    below -48 semitones; the whole semitones and the 1/128 part come from the tables apart."""
    pitch = max(pitch, -6144)
    sign = -1 if pitch < 0 else 1
    return SEMITONES[48 + sign * (abs(pitch) >> 7)] * FRACTIONS[128 + sign * (abs(pitch) & 127)] >> 12


def ratios(pitch):
    """pitch_ratio per output sample of an array of pitches (0x08872084 sets a voice for each
    update); above +48 semitones the game reads past its tables, this stays at their end."""
    pitch = np.floor(np.maximum(np.asarray(pitch, np.float64), -6144)).astype(np.int64)
    sign = np.where(pitch < 0, -1, 1)
    pitch = np.minimum(np.abs(pitch), 6144 + 127)
    return (SEMITONE_TABLE[48 + sign * (pitch >> 7)] * FRACTION_TABLE[128 + sign * (pitch & 127)] >> 12) / 4096


def note_pitch(rate, tone, key):
    """The pitch in 1/4096 a note starts with: its wave's rate as a pitch, x the tone's multiplier,
    x the ratio of the key against the tone's root unless bit 1 of the flags keeps the pitch."""
    p = ((rate << 12) * RATE_FACTOR) >> 45
    p = p * tone['mult'] >> 12
    if not tone['flags'] & 2:
        p = p * pitch_ratio((key - tone['root']) * 128 + tone['fine']) >> 12
    return p


def render(bank, sequence, index, control=None):
    """Start times of the notes of a track, playing it like the interpreter does (waits, loops,
    jumps, child tracks); random operands are drawn from a dice seeded per track, so a render
    repeats, endless loops stop at MAX_SECONDS.
    `control` is a track of the same sequence that steers notes without playing any: it is started
    here once the parameter events of the notes are over (the game starts it when a state changes)."""
    result = dict(notes=[], children=[], problems=[], looping=False,
                  dice=random.Random(zlib.crc32(repr((bank['name'], sequence, index)).encode())))
    clock = [0.0, 0]   # latest time reached, events run
    voices = {}
    _play(bank, sequence, index, 0.0, 0, result, clock, voices)
    if control is not None:
        settled = max([at + ramp for n in result['notes'] for at, _, _, ramp, _ in n.get('params', [])] + [0.0])
        _play(bank, sequence, control, settled, 1, result, clock, voices)
    for note in result['notes']:
        wave = bank['waves'][note['wave']]
        end = float('inf') if wave['loop'] else note['t'] + wave['samples'] / wave['rate'] / note['ratio']
        if 'hold' in note:
            end = min(end, note['hold'])
        if end == float('inf'):       # a looping wave that is never switched off: one turn of its loop
            end = max(clock[0], note['t'] + (wave['loop'][1] - wave['loop'][0]) / wave['rate'] / note['ratio'])
            note['cut'] = True
            result['looping'] = True
        note['until'] = min(end, MAX_SECONDS)
    result['seconds'] = max([n['until'] for n in result['notes']] + [0.0])
    return result


def _play(bank, sequence, index, t, depth, result, clock, voices=None):
    if depth > 8 or not isinstance(sequence, int) or not isinstance(index, int) \
            or not (0 <= sequence < len(bank['sequences'])) or index >= len(bank['sequences'][sequence]):
        result['problems'].append('missing track (%s/%s)' % (sequence, index))
        return
    if bank['sequences'][sequence][index] is None:
        result['problems'].append('empty track (%s/%s)' % (sequence, index))
        return
    track = bank['sequences'][sequence][index]
    result['children'].append([sequence, index])
    events = track['events']
    labels = {v[0]: i for i, (status, v) in enumerate(events) if status == 0xf9 and isinstance(v[0], int)}
    tick = TICK_BASE.get(track['type'], 1000000) * 1e-6 / (track['resolution'] or 1000)
    loops, pc, dice = [], 0, result['dice']

    def note_on(values):
        note_id, program, key, velocity = (roll(x, dice) for x in values[:4])
        if None in (note_id, program, key, velocity):
            result['problems'].append('unresolved note (%r)' % (values,))
            return
        ground = bank['grounds'][program] if 0 <= program < len(bank['grounds']) else []
        tone = next((g for g in ground if g['key'][0] <= key <= g['key'][1]), None)
        if tone is None or tone['wave'] >= len(bank['waves']):
            result['problems'].append('no tone for a note (program %s key %s)' % (program, key))
            return
        if note_id in voices and 'hold' not in voices[note_id]:
            voices[note_id]['hold'] = t
        pitch = note_pitch(bank['waves'][tone['wave']]['rate'], tone, key)
        voices[note_id] = dict(t=t, until=None, id=note_id, program=program, key=key, velocity=velocity,
                               wave=tone['wave'], pitch=pitch, ratio=pitch / 4096,
                               gain=tone['volume'] / 4096 * velocity / 4096, volume=track['volume'],
                               flags=tone['flags'])
        result['notes'].append(voices[note_id])

    voices, loops, pc = ({} if voices is None else voices), [], 0

    while pc < len(events):
        status, v = events[pc]
        pc += 1
        if status == 0xff:
            break
        if status in NOTE_ON:
            if status != 0xd0:
                message = 'note on %#x (read like d0)' % status
                if message not in result['problems']:
                    result['problems'].append(message)
            note_on(v)
        elif status == 0xc0:
            note = voices.get(roll(v[0], dice))
            kind, value, ticks, relative = (roll(x, dice) for x in v[1:5])
            if note is None:
                result['problems'].append('parameter for a note this track does not play (%r)' % (v[0],))
            elif None in (kind, value, ticks, relative):
                result['problems'].append('unresolved parameter (%r)' % (v[1:5],))
            else:
                note.setdefault('params', []).append([t - note['t'], kind, value, max(ticks, 0) * tick, bool(relative)])
                if kind not in PLAYED and 'oscillator events (types 16 and up) are not played' not in result['problems']:
                    result['problems'].append('oscillator events (types 16 and up) are not played')
        elif status in (0xd1, 0xd2):
            note = voices.get(roll(v[0], dice))
            if note is not None and 'hold' not in note:
                note['hold'] = t
        elif status == 0xb0:
            _play(bank, roll(v[1], dice), roll(v[2], dice), t, depth + 1, result, clock)
        elif status == 0xf1:
            ticks = roll(v[0], dice)
            if ticks is None:
                break
            t += max(ticks, 0) * tick
        elif status in (0xf2, 0xf3):
            count = roll(v[0], dice)
            loops.append([pc, count if count is not None and 0 < count < 128 else -1])
        elif status == 0xf4:
            if not loops:
                result['problems'].append('loop end without a loop start')
            elif loops[-1][1] == 1:
                loops.pop()
            else:
                if loops[-1][1] > 0:
                    loops[-1][1] -= 1
                pc = loops[-1][0]
        elif 0xf5 <= status <= 0xf8:
            a, b, label = (roll(x, dice) for x in v)
            if None in (a, b, label):
                result['problems'].append('unresolved jump (%r)' % (v,))
                break
            if (a == b, a != b, a > b, a <= b)[status - 0xf5]:
                if label not in labels:
                    result['problems'].append('unknown label %s' % label)
                    break
                pc = labels[label] + 1
        elif status == 0xd3:
            note = voices.get(roll(v[0], dice))
            if note is not None:
                wave = bank['waves'][note['wave']]
                if 'hold' in note:
                    t = max(t, note['hold'])
                elif not wave['loop']:
                    t = max(t, note['t'] + wave['samples'] / wave['rate'] / note['ratio'])
                else:
                    result['problems'].append('waits for an endless note')
                    break
        clock[1] += 1
        if clock[1] > MAX_STEPS or t > MAX_SECONDS:
            result['problems'].append('cut at the time limit')
            result['looping'] = True
            break
        clock[0] = max(clock[0], t)


def sinc_at(x, where, cutoff, taps=32, block=16384):
    """x read at the input positions `where` (one per output sample), silence past its end: a
    windowed-sinc interpolation, DC-exact."""
    k = np.arange(taps)
    past = max(int(np.ceil(where.max())) + 1 - len(x), 0)
    padded = np.concatenate([np.zeros(taps // 2), x, np.zeros(taps + past + 1)])
    out = np.empty(len(where))
    for s in range(0, len(where), block):
        p = where[s:s + block]
        base = np.floor(p).astype(np.int64)
        frac = (p - base)[:, None]
        w = (k + 1 - frac) / taps
        h = np.sinc((k - taps // 2 + 1 - frac) * cutoff) * (0.42 - 0.5 * np.cos(2 * np.pi * w) + 0.08 * np.cos(4 * np.pi * w))
        h /= h.sum(1)[:, None]
        out[s:s + len(p)] = (padded[base[:, None] + k] * h).sum(1)
    return out


def pan_gains(pan):
    """Left and right gain for pan positions (0x088784ac): pan is in 1/8192 turn, (pan >> 1) & 0xFFF
    into a sine table of one turn per 4096, read 1536 steps on for the left and 512 for the right
    (135 and 45 degrees); 0 is the middle, -1024 full left, +1024 full right. Beyond those the
    other side comes back inverted: the library keeps the sign through its gain blocks (signed
    multiplies, a clamp to +/- 4096) and hands the result to sceSasSetVolume unchanged."""
    angle = np.radians(np.asarray(pan, np.float64) * 360 / 8192)
    return np.sin(angle + np.radians(135)), np.sin(angle + np.radians(45))


def line(note, want, default, clamp, rate, count):
    """Value of c0 parameter `want` of a note per output sample: its events as corners of a line,
    a jump when the time is 0, otherwise a straight ramp from the value the line has at that
    moment; a relative event adds its value to that."""
    times, values = [0.0], [default]
    for at, kind, value, ramp, relative in sorted(note.get('params', [])):
        if kind != want:
            continue
        at = max(at, 0.0)
        now = np.interp(at, times, values)
        target = clamp(value + (now if relative else 0))
        if at > times[-1]:
            times.append(at)
            values.append(now)
        times.append(max(at + ramp, times[-1] + 1e-9))
        values.append(target)
    return np.interp(np.arange(count) / rate, times, values)


def centred(value):
    """Levels that 1 wraps around: 0x1000 = 1, never further than 0x1000 from it."""
    return min(max(value, 0), 0x2000)


def bake(bank, result, rate=44100):
    """The notes of a rendered track mixed into stereo int16 (samples, 2). A wave that does not
    loop is read through at the pitch it has, so a note sounds longer when its pitch goes down."""
    notes, spans, limit = result['notes'], [], int(MAX_SECONDS * rate)
    for n in notes:
        wave = bank['waves'][n['wave']]
        pcm = wave_pcm(bank, n['wave'])                    # (channels, samples)
        start, base = int(n['t'] * rate), n['ratio'] * wave['rate'] / rate   # input samples per output sample
        pitch_of = lambda count: line(n, PITCH, 0.0, lambda v: max(v, -0x1800), rate, count)
        if wave['loop'] or 'hold' in n:                   # the track releases or cuts it
            count, cut = min(max(int((n['until'] - n['t']) * rate), 1), limit), n.get('cut', False)
            pitch = pitch_of(count)
            if np.ptp(pitch) < 1e-9:                      # the pitch stays where it is
                ratio, where, straight = base, None, base == 1
            else:                                         # the pitch moves: follow it sample by sample
                step = base * ratios(pitch)
                ratio, where, straight = step.max(), np.concatenate([[0.0], np.cumsum(step)[:-1]]), bool(np.all(step == 1))
        else:                                             # read through: it ends where the input position
            count, cut = min(int(pcm.shape[1] / base * 2) + 64, limit), False   # passes the end of the wave
            while True:
                pitch = pitch_of(count)
                if np.ptp(pitch) < 1e-9:
                    ratio = base
                    count, where, straight = min(int(pcm.shape[1] / ratio) + 1, limit), None, base == 1
                    break
                step = base * ratios(pitch)
                reached = int(np.searchsorted(np.cumsum(step), pcm.shape[1]))
                if reached < count or count >= limit:
                    count, ratio, where = reached + 1, step.max(), np.concatenate([[0.0], np.cumsum(step[:reached])])
                    straight = bool(np.all(step[:reached] == 1))
                    break
                count = min(count * 2, limit)
        spans.append((n, pcm, start, min(count, limit), ratio, where, cut or count >= limit, straight))
    mix = np.zeros((max(start + count for _, _, start, count, _, _, _, _ in spans) + 1, 2), np.float64)
    for n, pcm, start, count, ratio, where, cut, straight in spans:
        wave, trim = bank['waves'][n['wave']], bank.get('_trim', {}).get(n['wave'], 0)
        loop_at = (max(wave['loop'][0] - trim, 0), wave['loop'][1] - trim) if wave['loop'] else None
        if where is None:
            where = np.arange(count) * ratio
        need = int(where[-1]) + 4 * int(ratio) + 40
        if loop_at and need > pcm.shape[1]:
            loop = pcm[:, loop_at[0]:loop_at[1]]
            reps = (need - loop_at[0]) // len(loop.T) + 1
            pcm = np.concatenate([pcm[:, :loop_at[0]], np.tile(loop, (1, reps))], axis=1)
        src = pcm[:, :need]
        fade_out = int((0.25 if cut else 0.03) * rate)
        volume = line(n, VOLUME, 0x1000, lambda v: max(v, 0), rate, count)
        gains = pan_gains(line(n, PAN, 0, lambda v: ((v + 0x1000) & 0x1fff) - 0x1000, rate, count))
        sides = [line(n, LEFT + c, 0x1000, centred, rate, count) if any(p[1] == LEFT + c for p in n.get('params', []))
                 else 0x1000 for c in range(2)]
        for c in range(2):
            source = src[c % len(pcm)].astype(np.float64)
            if straight and count <= len(source):   # at its own pitch: the wave itself
                y = source[:count]
            else:
                y = sinc_at(source, where, min(1.0, 1.0 / ratio))
            y *= n['gain'] * volume / 4096 * n['volume'][c] / 4096 * gains[c] * (sides[c] / 4096)
            f_in, f_out = min(int(0.003 * rate), len(y) // 2), min(fade_out, len(y) // 2)
            if f_in:
                y[:f_in] *= np.linspace(0, 1, f_in)
            if f_out:
                y[-f_out:] *= np.linspace(1, 0, f_out)
            mix[start:start + len(y), c] += y
    peak = abs(mix).max()
    if peak > 1:
        mix /= peak
    return (np.clip(mix, -1, 1) * 32767).astype(np.int16), peak > 1


def neutral(note):
    """A note whose parameter events leave volume, pan and pitch as they started."""
    return all(kind in (VOLUME, LEFT, RIGHT) and value == 0x1000 and not relative and ramp == 0
               or kind in (PAN, PITCH) and value == 0 and not relative and ramp == 0
               for at, kind, value, ramp, relative in note.get('params', []))


def trivial(bank, result):
    """The wave file itself is the track: one untouched note played to the end of its wave."""
    if len(result['notes']) != 1:
        return False
    n = result['notes'][0]
    wave = bank['waves'][n['wave']]
    return (abs(n['ratio'] - 1) < 1e-9 and n['gain'] == 1 and n['volume'] == [0x1000, 0x1000] and neutral(n)
            and not wave['loop'] and n['until'] == n['t'] + wave['samples'] / wave['rate'])


def write_ogg(pcm, rate, path, quality):
    """PCM int16 (samples, channels) to OGG Vorbis; returns the samples read back and the peak."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = np.ascontiguousarray(pcm)
    channels = pcm.shape[1] if pcm.ndim == 2 else 1
    ffmpeg(['-f', 's16le', '-ar', str(rate), '-ac', str(channels), '-i', 'pipe:0',
            '-c:a', 'libvorbis', '-q:a', str(quality), path], pcm.tobytes())
    back = np.frombuffer(ffmpeg(['-i', path, '-f', 's16le', '-c:a', 'pcm_s16le', 'pipe:1']), np.int16)
    return len(back) // channels, int(abs(back.astype(np.int32)).max())


def body_of(path, iso_audio):
    """The .sgb body of a .sgh: next to it, or under the game's data directory."""
    stem = path[:-4]
    candidates = [stem + '.sgb', stem.lower() + '.sgb']
    rel = path.replace(os.sep, '/')
    if iso_audio and '/data/' in rel.lower():
        candidates.append(os.path.join(iso_audio, rel[rel.lower().index('/data/') + 6:-4] + '.sgb'))
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate


def collect(assets_root, iso_audio):
    """Every bank under assets_root, its body when it is a .sgh: { name: { sha1: [sources] } }."""
    files, missing, bodies = {}, [], set()
    for dp, _, fns in os.walk(assets_root):
        for fn in sorted(fns):
            if not fn.lower().endswith(('.sgd', '.sgh')):
                continue
            src = os.path.join(dp, fn)
            rel = os.path.relpath(src, assets_root).replace(os.sep, '/')
            m = ARCHIVE.search(rel)
            if not m or not rel[m.end():].lower().startswith('data/'):
                print('warning: %s is not in a .xb archive' % rel)
                continue
            header = open(src, 'rb').read()
            name = rel[m.end() + 5:]
            body = None
            if fn.lower().endswith('.sgh'):
                body = body_of(src, iso_audio)
                if body is None:
                    missing.append(rel)
            digest = hashlib.sha1(header + (open(body, 'rb').read() if body else b'')).hexdigest()
            language = LANGUAGES.get(m.group(1), m.group(1) or 'default')
            files.setdefault(name, {}).setdefault(digest, []).append(dict(
                archive=rel[:m.start() + 3], language=language, path=rel, body=body))
            if body and body.startswith(iso_audio):
                bodies.add(os.path.normcase(os.path.abspath(body)))
    unused = []
    if os.path.isdir(iso_audio):
        for dp, _, fns in os.walk(iso_audio):
            for fn in fns:
                full = os.path.normcase(os.path.abspath(os.path.join(dp, fn)))
                if fn.lower().endswith('.sgb') and full not in bodies:
                    unused.append(os.path.relpath(full, os.path.normcase(os.path.abspath(iso_audio))))
    return files, missing, unused


def load(assets_root, iso_audio):
    """The distinct contents (copies in several languages are one entry) with their banks parsed."""
    files, missing, unused = collect(assets_root, iso_audio)
    groups = []
    for name, by_hash in sorted(files.items()):
        entries = []
        for digest, sources in by_hash.items():
            languages = sorted({s['language'] for s in sources}, key=lambda l: (l != 'ko', l != 'zh-TW', l != 'en'))
            entries.append(dict(name=name, digest=digest, sources=sources, languages=languages,
                                suffix='' if 'default' in languages else '.' + languages[0]))
        if len({e['name'] + e['suffix'] for e in entries}) != len(entries):   # one name, several archives
            for e in entries:
                e['name'] = e['sources'][0]['archive'] + '/' + name
        for e in entries:
            src = e['sources'][0]
            e['bank'] = parse_bank(open(os.path.join(assets_root, src['path']), 'rb').read(),
                                   open(src['body'], 'rb').read() if src['body'] else None, e['name'])
        groups += entries
    return groups, missing, unused


def fmt(v):
    """An operand for text: a number, or the expression in brackets."""
    return str(v) if isinstance(v, int) else '(%s %s)' % (v[0], ' '.join(fmt(x) for x in v[1:])) if v[0] != 'list' \
        else '(list %s)' % ' '.join('[%s %s]' % (fmt(a), fmt(b)) for a, b in v[1])


def plain(v):
    return v if isinstance(v, int) else [v[0]] + [plain(x) for x in v[1:]]


def cmd_info(args):
    for path in args.file:
        header = open(path, 'rb').read()
        body = None
        if path.lower().endswith('.sgh'):
            body = body_of(path, args.iso_audio)
            if not body:
                print('%s: body not found' % path)
        bank = parse_bank(header, open(body, 'rb').read() if body else None, path)
        print('%s: bank %r, %s, chunks %s' % (path, bank['name'], 'data inside' if bank['inline'] else 'body ' + str(body),
              ' '.join('%s %d' % (k, v[1]) for k, v in bank['chunks'].items())))
        for w in bank['waves']:
            print('  wave %d %r: codec %d, %d Hz, %d ch, %d samples, loop %s, %d bytes at %#x' % (
                w['index'], w['name'], w['codec'], w['rate'], w['channels'], w['samples'], w['loop'], w['size'], w['offset']))
        for p, ground in enumerate(bank['grounds']):
            print('  program %d: %s' % (p, ', '.join('[%d-%d root %d fine %d mult %d vol %d pan %d wave %d%s]' % (
                t['key'][0], t['key'][1], t['root'], t['fine'], t['mult'], t['volume'], t['pan'], t['wave'],
                '' if not t['flags'] & 4 else ' flags %#x' % t['flags']) for t in ground)))
        for s, tracks in enumerate(bank['sequences']):
            for t in tracks:
                if t is None:
                    continue
                print('  track %d/%d %r: type %d, category %d, resolution %d, volume %s, %d bytes, %d events%s' % (
                    s, t['index'], t['name'], t['type'], t['category'], t['resolution'], t['volume'], t['length'],
                    len(t['events']), '' if not t['problems'] else ', problems: ' + '; '.join(t['problems'])))
                if args.events:
                    for status, v in t['events']:
                        print('    %02x %s' % (status, ' '.join(fmt(x) for x in v)))


def cmd_scan(args):
    global EXE
    EXE = args.ffmpeg
    groups, missing, unused = load(args.assets_root, args.iso_audio)
    kinds, codecs, rates, sizes = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    statuses, classes, problems = collections.Counter(), collections.Counter(), collections.Counter()
    examples, notes, offs, tracks = [], collections.Counter(), collections.Counter(), []
    seconds, volumes = collections.Counter(), collections.Counter()
    for g in groups:
        bank = g['bank']
        codecs.update(w['codec'] for w in bank['waves'])
        rates.update((w['rate'], w['channels']) for w in bank['waves'])
        if len(bank['waves']) == 1:
            kinds['one stream' if bank['waves'][0]['codec'] == 4 else 'one wave'] += 1
            if bank['waves'][0]['codec'] == 4:
                info = riff_info(wave_data(bank, 0), g['name'])
                n = bank['waves'][0]['samples']
                sizes['samples == fact' if n == info['valid'] else 'samples != fact (%d vs %d)' % (n, info['valid'])] += 1
                if bank['waves'][0]['loop'] and info['loop']:
                    sizes['loop end == fact' if bank['waves'][0]['loop'][1] == info['loop'][1] else 'loop end != fact'] += 1
                seconds['stream'] += n / bank['waves'][0]['rate']
        else:
            kinds['bank of %d waves' % len(bank['waves'])] += 1
            for k, w in enumerate(bank['waves']):
                pcm = wave_pcm(bank, k)
                expected = w['size'] // 16 * 28 - (0 if w['loop'] else bank.get('_trim', {}).get(k, 0))
                sizes['codec 3: samples %s size / 16 * 28%s' % ('==' if w['samples'] == expected else '!=', ' (loop)' if w['loop'] else '')] += 1
                sizes['codec 3: silent first block %s' % ('yes' if bank.get('_trim', {}).get(k) else 'no')] += 1
        for s, seq in enumerate(bank['sequences']):
            for t in seq:
                if t is None:
                    continue
                tracks.append(t)
                tracks[-1]['where'] = '%s %d/%d %s' % (g['name'], s, t['index'], t['name'])
                volumes[tuple(t['volume'])] += 1
                for status, v in t['events']:
                    statuses[status] += 1
                for p in t['problems']:
                    problems[p] += 1
                    if len(examples) < 12:
                        examples.append('%s: %s' % (tracks[-1]['where'], p))
                r = render(bank, s, t['index'])
                notes['resolved'] += len(r['notes'])
                notes['cut'] += sum('cut' in n for n in r['notes'])
                notes['with parameter changes'] += sum(not neutral(n) for n in r['notes'])
                seconds['track notes'] += r['seconds']
                if r['looping']:
                    notes['looping track'] += 1
                for p in r['problems']:
                    problems[p] += 1
                    if len(examples) < 12:
                        examples.append('%s: %s' % (tracks[-1]['where'], p))
                for status, v in t['events']:
                    if status == 0xc0:
                        offs[fmt(v[1])] += 1
    print('%d distinct contents, %d source files; %d .sgh without a body%s; %d .sgb bodies unused%s' % (
        len(groups), sum(len(g['sources']) for g in groups), len(missing), ' e.g. ' + missing[0] if missing else '',
        len(unused), ' e.g. ' + unused[0] if unused else ''))
    print('kinds: ' + ', '.join('%s: %d' % kv for kv in sorted(kinds.items())))
    print('codecs: %s; rates (Hz, channels): %s' % (dict(codecs), dict(rates)))
    print('sizes: ' + ', '.join('%s: %d' % kv for kv in sorted(sizes.items())))
    print('tracks: %d, types %s, categories %s, resolutions %s, volumes %s, seconds %.0f of notes' % (
        len(tracks), dict(collections.Counter(t['type'] for t in tracks)),
        dict(collections.Counter(t['category'] for t in tracks)),
        dict(collections.Counter(t['resolution'] for t in tracks)), dict(volumes.most_common(8)), seconds['track notes']))
    print('stream seconds: %.0f' % seconds['stream'])
    print('statuses: ' + ' '.join('%02x:%d' % kv for kv in sorted(statuses.items())))
    print('operands: ' + ' '.join('%02x:%d' % kv for kv in sorted(CLASSES.items())))
    print('parameter types (c0): ' + ' '.join('%s:%d' % kv for kv in sorted(offs.items(), key=lambda kv: -kv[1])))
    print('notes: ' + ', '.join('%s: %d' % kv for kv in sorted(notes.items())))
    print('problems: ' + ('none' if not problems else ', '.join('%s: %d' % kv for kv in sorted(problems.items(), key=lambda kv: -kv[1]))))
    for e in examples:
        print('  e.g. ' + e)


def export_one(g, out):
    """One bank written under `out`: (manifest entry, [(. relative path, its numbers, kind)], counters)."""
    bank, stem = g['bank'], os.path.splitext(g['name'])[0]
    sources = dict((s['language'], s['path'] + ('' if not s['body'] else ' + ' + s['body'])) for s in g['sources'])
    entry = dict(name=g['name'], languages=g['languages'], sources=sources, sha1=g['digest'])
    written, used, done = [], set(), collections.Counter()
    try:
        if len(bank['waves']) == 1 and bank['waves'][0]['codec'] == 4:
            pcm, info = stream_pcm(bank)
            file = stem + g['suffix'] + '.ogg'
            back, peak = write_ogg(pcm, info['rate'], os.path.join(out, file), QUALITY['stream'])
            w = bank['waves'][0]
            entry.update(kind='stream', file=file, stream=w['name'] or bank['names'].get(0x30000000, ''),
                         samples=len(pcm), written=back, peak=peak, rate=info['rate'], channels=info['channels'],
                         loop=w['loop'], riff=dict(valid=info['valid'], skip=info['skip'], loop=info['loop'], frames=info['frames']))
            written.append((file, entry, 'streams'))
            done['streams'] += 1
        else:
            waves = []
            for k, w in enumerate(bank['waves']):
                pcm = (wave_pcm(bank, k).T * 32767).astype(np.int16)
                trim = bank.get('_trim', {}).get(k, 0)
                file = '_waves/w%03d.ogg' % k
                path = os.path.join(out, stem + g['suffix'], file)
                back, peak = write_ogg(pcm, w['rate'], path, QUALITY['bank'])
                waves.append(dict(index=k, name=w['name'], file=file, codec=w['codec'], samples=len(pcm), rate=w['rate'],
                                  channels=w['channels'], loop=[max(w['loop'][0] - trim, 0), w['loop'][1] - trim]
                                  if w['loop'] else None, loop_in_file=w['loop'], written=back, peak=peak))
                written.append((os.path.relpath(path, out).replace(os.sep, '/'), waves[-1], 'waves'))
            tracks, names = [], set()
            for s, seq in enumerate(bank['sequences']):
                for t in seq:
                    if t is None:
                        continue
                    r, steers = render(bank, s, t['index']), None
                    if not r['notes'] and any(status == 0xc0 for status, _ in t['events']):
                        # a track that only steers the notes of another track (the game starts it when
                        # a state changes): that track is its file, with this one started as render() says
                        ids = {first(v[0]) for status, v in t['events'] if status == 0xc0}
                        owners = {u['index'] for u in seq if u is not None and u is not t and any(
                            status in NOTE_ON and first(v[0]) in ids for status, v in u['events'])}
                        if len(owners) == 1:
                            steers = [s, owners.pop()]
                            r = render(bank, s, steers[1], control=t['index'])
                    file, peak, back, samples = None, None, None, None
                    if r['notes']:
                        used.update(n['wave'] for n in r['notes'])
                        if trivial(bank, r):
                            file = '_waves/w%03d.ogg' % r['notes'][0]['wave']   # the track is its wave file
                        else:
                            name = re.sub(r'[^\w.-]+', '_', t['name']) or 't%03d' % t['index']
                            while name.lower() in names:
                                name += '_'
                            names.add(name.lower())
                            pcm, clipped = bake(bank, r)
                            samples = len(pcm)
                            file = name + '.ogg'
                            path = os.path.join(out, stem + g['suffix'], file)
                            back, peak = write_ogg(pcm, 44100, path, QUALITY['bank'])
                            numbers = dict(samples=samples, written=back, peak=peak)
                            written.append((os.path.relpath(path, out).replace(os.sep, '/'), numbers, 'tracks'))
                    item = dict(sequence=s, index=t['index'], name=t['name'], type=t['type'], category=t['category'],
                                resolution=t['resolution'], volume=t['volume'], file=file, seconds=r['seconds'],
                                looping=r['looping'], samples=samples, written=back, peak=peak, children=r['children'],
                                notes=[dict(t=round(n['t'], 6), until=round(n['until'], 6), wave=n['wave'],
                                            program=n['program'], key=n['key'], velocity=n['velocity'],
                                            pitch=n['pitch'], ratio=n['ratio'], gain=n['gain'],
                                            cut=n.get('cut', False), flags=n['flags'],
                                            params=[[round(a, 6), k, val, round(ramp, 6), rel]
                                                    for a, k, val, ramp, rel in n.get('params', [])])
                                       for n in r['notes']],
                                events=[['%02x' % status] + [plain(x) for x in v] for status, v in t['events']],
                                problems=t['problems'] + r['problems'])
                    if steers is not None:
                        item['steers'] = steers
                    tracks.append(item)
                    done['tracks'] += bool(file)
            entry.update(kind='bank', directory=stem + g['suffix'], bank=bank['name'], waves=waves,
                         grounds=bank['grounds'], tracks=tracks)
            done['banks'] += 1
            done['waves'] += len(waves)
            done['unused waves'] += len(bank['waves']) - len(used)
    finally:
        bank.pop('_pcm', None)   # the decoded waves are not needed again
    return entry, written, done


def cmd_export(args):
    global EXE
    EXE = os.path.abspath(args.ffmpeg)
    if not os.path.isfile(EXE):
        sys.exit('ffmpeg not found: %s' % EXE)
    inner = os.path.join(args.iso_audio, 'PSP_GAME', 'USRDIR', 'DATA')   # the disc layout keeps the game folders here
    if os.path.isdir(inner):
        args.iso_audio = inner
    groups, missing, unused = load(args.assets_root, args.iso_audio)
    if missing:
        print('warning: %d .sgh without a body, e.g. %s' % (len(missing), missing[0]))
    if unused:
        print('warning: %d .sgb bodies no header uses, e.g. %s' % (len(unused), unused[0]))
    bodiless = [g for g in groups if len(g['bank']['waves']) == 1 and g['bank']['waves'][0]['codec'] == 4
                and not g['bank']['inline'] and not any(s['body'] for s in g['sources'])]
    if bodiless:
        sys.exit('%d stream headers without their .sgb body, e.g. %s (--iso-audio is the directory holding '
                 'the game folders)' % (len(bodiless), bodiless[0]['name']))
    if args.filter:
        groups = [g for g in groups if args.filter in g['name']]
    out = os.path.abspath(args.out_dir)
    if os.path.exists(out) and os.listdir(out):
        sys.exit('not overwriting %s' % out)
    with futures.ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda g: export_one(g, out), groups))
    manifest = dict(
        source='assets_raw (.sgd, .sgh) with the .sgb bodies of iso_audio; identical language copies written once',
        format='see tools/sgd_tool.py: OGG Vorbis, 44100 Hz; streams cut to the WAVE sample count (encoder silence removed)',
        languages=dict(LANGUAGES, **{'': 'default (the plain .xb copy)'}),
        tracks='a track file is the first pass of its sequence mixed to stereo: random operands are '
               'drawn from a dice seeded per track (the game rolls at every event, so each pass differs), child '
               'tracks (b0) are included, endless loops are cut at %.0f s with a '
               'fade, a looping wave that is never switched off plays one turn of its loop, a released note '
               'fades in 30 ms, peaks above full scale are scaled down; a track whose file starts with _waves/ '
               'is that wave file; a note is silent when its events set the volume to 0 or its tone has '
               'volume 0, as in the game; notes lists what is played (pitch in 1/4096 of the wave rate: the '
               'rate as a pitch (4096 for 44100 Hz), x the tone multiplier, x the pitch table of the key against '
               'the root and the fine tuning, each >> 12; ratio = pitch / 4096; gain = tone '
               'volume x velocity / 0x1000 squared, params = time, type, value, ramp seconds, relative of c0 '
               'events: type 0 volume, 1 pan, 7 pitch in 1/128 semitone on the same table); pan is '
               'L = sin(pan + 135 deg), R = sin(pan + 45 deg) with 8192 per turn: 0 is the middle, -1024 '
               'full left and +1024 full right; beyond those the other side comes back inverted, which the '
               'library hands to the mixer as it is; a track with steers '
               'plays no notes itself in the game: its file is '
               'the steered track with it started once the parameter events of the notes are over; oscillator '
               'events (c0 types 16 and up) are not played' % MAX_SECONDS,
        streams=[entry for entry, _, _ in results if entry['kind'] == 'stream'],
        banks=[entry for entry, _, _ in results if entry['kind'] == 'bank'])
    if not args.filter:
        with open(os.path.join(out, 'manifest.json'), 'w', encoding='utf-8', newline='\n') as fh:
            json.dump(manifest, fh, indent=1, ensure_ascii=False)
            fh.write('\n')
    done = sum((c for _, _, c in results), collections.Counter())
    written = [w for _, ws, _ in results for w in ws]
    print('%d streams, %d banks, %d waves, %d tracks with a file, %d unused waves; %d files written to %s%s' % (
        done['streams'], done['banks'], done['waves'], done['tracks'], done['unused waves'], len(written), out,
        '' if args.filter else ', manifest.json'))
    for kind in ('streams', 'waves', 'tracks'):
        diffs = [w['written'] - w['samples'] for _, w, k in written if k == kind]
        silent = [path for path, w, k in written if k == kind and not w['peak']]
        print('  %-7s %4d files%s' % (kind, len(diffs), ', samples read back minus written: min %d, max %d; silent: %d%s' % (
            min(diffs), max(diffs), len(silent), ' e.g. ' + silent[0] if silent else '') if diffs else ''))
    clipped = sum(bool(t['problems']) for e in manifest['banks'] for t in e['tracks'])
    print('  %d tracks with notes in the manifest (empty child tracks, cut loops, parameters for notes of other tracks)'
          % clipped)


def main():
    ap = __import__('argparse').ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('info')
    p.add_argument('file', nargs='+')
    p.add_argument('--events', action='store_true', help='also list the events of every track')
    p.add_argument('--iso-audio', help='where the .sgb bodies of .sgh files are')
    p.set_defaults(fn=cmd_info)
    for name, fn in (('scan', cmd_scan), ('export', cmd_export)):
        p = sub.add_parser(name)
        p.add_argument('assets_root')
        p.add_argument('--iso-audio', required=True, help='the data directory holding the .sgb bodies')
        p.add_argument('--ffmpeg', default=DEFAULT_FFMPEG)
        if name == 'export':
            p.add_argument('--out-dir', required=True)
            p.add_argument('--filter', help='only the banks whose name contains this text (no manifest)')
            p.add_argument('--jobs', type=int, default=6, help='banks written at the same time')
        p.set_defaults(fn=fn)
    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()

