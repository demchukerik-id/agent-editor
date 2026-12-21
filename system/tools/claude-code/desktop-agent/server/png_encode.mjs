// A tiny PNG encoder, no dependencies (8-bit RGBA or RGB). Row filters cycle through all 5 types by default so the
// decoder tests see each; filter = 0-4 uses one type for every row (4 = Paeth: smaller files for screen pictures).
import { deflateSync } from 'node:zlib';
const CRC = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc = b => { let c = -1; for (const v of b) c = CRC[(c ^ v) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t, 'latin1'), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
export function encodePNG(w, h, rgba, ch = 4, filter = -1) {
	const stride = w * ch, raw = Buffer.alloc(h * (stride + 1)), row = y => { const r = Buffer.alloc(stride); if (y >= 0) for (let x = 0; x < w; x++) for (let k = 0; k < ch; k++) r[x * ch + k] = rgba[(y * w + x) * 4 + k]; return r; };
	for (let y = 0; y < h; y++) {
		const f = filter >= 0 ? filter : y % 5, cur = row(y), prev = row(y - 1); raw[y * (stride + 1)] = f;
		for (let i = 0; i < stride; i++) {
			const a = i >= ch ? cur[i - ch] : 0, b = prev[i], c = i >= ch ? prev[i - ch] : 0;
			const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c), pr = pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
			raw[y * (stride + 1) + 1 + i] = (cur[i] - [0, a, b, (a + b) >> 1, pr][f]) & 255;
		}
	}
	const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = ch === 4 ? 6 : 2;
	return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}
