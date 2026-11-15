"""Read selected DW9 Empires LINKFILE entries; never writes to the game folder.

Verified against the user's 1.0.1.1 installation on 2026-11-06. Unlike WO4,
indices are sparse across numbered volumes and compressed entries use ZP1.
This is a container reader, not a model/animation converter or a full scanner.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import zlib




def align(value, size=0x80):
    return (value + size - 1) // size * size


def parts(data):
    if len(data) < 4:
        raise ValueError('Truncated DataTable')
    count = struct.unpack_from('<I', data)[0]
    end = 4 + count * 8
    if count > 10000 or end > len(data):
        raise ValueError('Invalid DataTable count')
    result = []
    for offset, size in struct.iter_unpack('<2I', data[4:end]):
        if offset + size > len(data):
            raise ValueError('DataTable part exceeds parent bounds')
        result.append(data[offset:offset + size])
    return result


def decompress_zp1(data, unpacked):
    if len(data) < 16 or data[:3] != b'zp1' or data[3] not in (0, 2):
        raise ValueError('Unsupported ZP1 variant (verified: 0 and 2)')
    _, size, block_size, count = struct.unpack_from('<4I', data)
    if size != unpacked or not block_size or count != (size + block_size - 1) // block_size:
        raise ValueError('Invalid ZP1 size/block count')
    table_end = 16 + count * 4
    if table_end > len(data):
        raise ValueError('Truncated ZP1 block table')
    lengths = struct.unpack_from(f'<{count}I', data, 16)
    if table_end > 0x800:
        raise ValueError('ZP1 block table exceeds the verified 2048-byte header')
    position = 0x800
    chunks = []
    for index, length in enumerate(lengths):
        expected = min(block_size, size - index * block_size)
        if position + length > len(data):
            raise ValueError('ZP1 block exceeds stored entry bounds')
        if data[3] == 2:
            if length != expected:
                raise ValueError('Unverified ZP1 variant-2 block layout')
            chunks.append(data[position:position + length])
            position = align(position + length)
            continue
        if length < 4:
            raise ValueError('Truncated ZP1 compressed block')
        payload_size = struct.unpack_from('<I', data, position)[0]
        if payload_size + 4 != length:
            raise ValueError('ZP1 block length prefix mismatch')
        payload = data[position + 4:position + length]
        decoder = zlib.decompressobj()
        chunk = decoder.decompress(payload, expected + 1)
        if len(chunk) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError('ZP1 decoded block length/stream mismatch')
        chunks.append(chunk)
        position = align(position + length)
    return b''.join(chunks)


class Archive:
    def __init__(self, game, volume='000'):
        if not (volume in ('CHS', 'CHT', 'ENG', 'FRA', 'GER', 'HAN', 'ITA', 'JPN', 'SPA')
                or len(volume) == 3 and volume.isascii() and volume.isdigit()):
            raise ValueError('Invalid volume label')
        self.game = Path(game).resolve()
        self.idx = self.game / f'LINKIDX_{volume}.BIN'
        self.bin = self.game / f'LINKFILE_{volume}.BIN'
        self.index = self.idx.read_bytes()
        if len(self.index) % 32:
            raise ValueError('IDX length is not a multiple of 32')
        self.entries = list(struct.iter_unpack('<4Q', self.index))
        self.bin_size = self.bin.stat().st_size

    def read_entry(self, index, max_bytes=256 * 1024 * 1024):
        if not 0 <= index < len(self.entries):
            raise IndexError('LINKFILE entry out of range')
        offset, unpacked, stored, flag = self.entries[index]
        if not unpacked:
            raise ValueError('Entry is absent from this volume')
        if max(unpacked, stored) > max_bytes:
            raise ValueError('Entry exceeds the requested read limit')
        if flag not in (0, 1) or offset + stored > self.bin_size:
            raise ValueError('Invalid entry flag/bounds')
        with self.bin.open('rb') as stream:
            stream.seek(offset)
            data = stream.read(stored)
        if len(data) != stored:
            raise ValueError('Truncated stored entry')
        result = decompress_zp1(data, unpacked) if flag else data
        if len(result) != unpacked:
            raise ValueError('Unpacked entry length mismatch')
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--volume', default='000')
    parser.add_argument('--entry', type=int)
    parser.add_argument('--parts', default='', help='Zero-based nested DataTable path')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    archive = Archive(args.game, args.volume)
    report = dict(game=str(archive.game), volume=args.volume, records=len(archive.entries),
                  active=sum(bool(row[1]) for row in archive.entries), bin_bytes=archive.bin_size,
                  idx_sha256=hashlib.sha256(archive.index).hexdigest())
    if args.entry is not None:
        if args.out is None:
            parser.error('--out is required with --entry')
        target = args.out.resolve()
        if target.is_relative_to(archive.game) or target.exists():
            parser.error('Output must be new and outside the game directory')
        before = [(p.stat().st_size, p.stat().st_mtime_ns) for p in (archive.idx, archive.bin)]
        data = archive.read_entry(args.entry)
        for component in args.parts.split('/') if args.parts else []:
            children = parts(data)
            index = int(component)
            if not 0 <= index < len(children):
                raise IndexError('DataTable part out of range')
            data = children[index]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
        if before != [(p.stat().st_size, p.stat().st_mtime_ns) for p in (archive.idx, archive.bin)]:
            raise RuntimeError('Source file metadata changed during extraction')
        report.update(entry=args.entry, parts=args.parts, out=str(target), bytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest(), source_unchanged=True)
    elif args.parts or args.out:
        parser.error('--parts and --out require --entry')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
