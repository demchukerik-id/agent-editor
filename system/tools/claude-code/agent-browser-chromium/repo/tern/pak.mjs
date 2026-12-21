// Read and write Chromium .pak files (version 5): header, entry table (id u16, offset u32), aliases (id u16, index u16), data.
import { readFileSync, writeFileSync } from 'node:fs';
import zlib from 'node:zlib';
export function read(path) {
  const b = readFileSync(path); const version = b.readUInt32LE(0);
  if (version !== 5) throw new Error('pak version ' + version);
  const encoding = b.readUInt8(4), count = b.readUInt16LE(8), aliasCount = b.readUInt16LE(10);
  let p = 12; const ent = [];
  for (let i = 0; i <= count; i++) { ent.push([b.readUInt16LE(p), b.readUInt32LE(p + 2)]); p += 6; }
  const aliases = []; for (let i = 0; i < aliasCount; i++) { aliases.push([b.readUInt16LE(p), b.readUInt16LE(p + 2)]); p += 4; }
  const res = []; for (let i = 0; i < count; i++) res.push({ id: ent[i][0], data: b.subarray(ent[i][1], ent[i + 1][1]) });
  return { encoding, res, aliases };
}
export function write(path, pak) {
  const n = pak.res.length, head = 12 + (n + 1) * 6 + pak.aliases.length * 4;
  const total = head + pak.res.reduce((a, r) => a + r.data.length, 0), b = Buffer.alloc(total);
  b.writeUInt32LE(5, 0); b.writeUInt8(pak.encoding, 4); b.writeUInt16LE(n, 8); b.writeUInt16LE(pak.aliases.length, 10);
  let p = 12, off = head;
  for (const r of pak.res) { b.writeUInt16LE(r.id, p); b.writeUInt32LE(off, p + 2); p += 6; off += r.data.length; }
  b.writeUInt16LE(0, p); b.writeUInt32LE(off, p + 2); p += 6;
  for (const [id, idx] of pak.aliases) { b.writeUInt16LE(id, p); b.writeUInt16LE(idx, p + 2); p += 4; }
  off = head; for (const r of pak.res) { r.data.copy(b, off); off += r.data.length; }
  writeFileSync(path, b);
}
// a resource's text: brotli (1e 9b + 6 byte length), gzip (1f 8b) or plain
export function text(d) {
  if (d.length > 8 && d[0] === 0x1e && d[1] === 0x9b) return { kind: 'br', s: zlib.brotliDecompressSync(d.subarray(8)).toString('utf8') };
  if (d.length > 2 && d[0] === 0x1f && d[1] === 0x8b) return { kind: 'gz', s: zlib.gunzipSync(d).toString('utf8') };
  return { kind: 'raw', s: d.toString('utf8') };
}
export function pack(kind, s) {
  const raw = Buffer.from(s, 'utf8');
  if (kind === 'br') { const h = Buffer.alloc(8); h[0] = 0x1e; h[1] = 0x9b; h.writeUIntLE(raw.length, 2, 6); return Buffer.concat([h, zlib.brotliCompressSync(raw)]); }
  if (kind === 'gz') return zlib.gzipSync(raw);
  return raw;
}
