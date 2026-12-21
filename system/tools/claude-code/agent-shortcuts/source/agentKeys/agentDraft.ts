/*---------------------------------------------------------------------------------------------
 *  Copyright (c) Microsoft Corporation. All rights reserved.
 *  Licensed under the MIT License. See License.txt in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

// Agent Editor: reads the draft of an agent chat (Claude Code, Codex) off the terminal screen. Both apps draw it the same
// way: a rule, the prompt sign and the text from column 2 on, a rule; the terminal cursor stands in the text.

import type { IBuffer } from '@xterm/xterm';

export const enum AgentApp { Claude, Codex }

interface IDraftRow { readonly y: number; readonly start: number; readonly xs: number[] }

export interface IAgentDraft {
	readonly app: AgentApp;
	readonly text: string;
	/** Index in the text of the character under the cursor. */
	readonly cursor: number;
	/** The draft is longer than what the app shows. */
	readonly partial: boolean;
	/** One entry per screen row: its first index in the text and the column of each character. */
	readonly rows: readonly IDraftRow[];
}

const INDENT = 2;
const RULE = /^─{5}/;
// attachments are drawn as text but are one character for the app
const TOKEN = /\[(?:Image #\d+|Pasted (?:text #\d+|Content \d+)[^\]\n]*)\]/g;

/** How many times Left, Right, Backspace or Delete must be pressed to pass this text. */
export function keyCount(text: string): number {
	return Array.from(text.replace(TOKEN, ' ')).length;
}

/** The keys that empty the draft: everything before the cursor, then everything after it, row by row. No more than needed: Codex takes about a millisecond for each. */
export function clearKeys(draft: IAgentDraft): string {
	const before = draft.rows.filter(row => row.start <= draft.cursor).length;
	const hidden = draft.partial ? 300 : 1;
	return '\x15\x7f'.repeat(before + hidden) + '\x0b\x1b[3~'.repeat(draft.rows.length - before + hidden);
}

/** The draft the cursor stands in, or undefined when the screen shows anything else (a shell, a menu, a question). */
export function readDraft(buffer: IBuffer, cols: number, height: number): IAgentDraft | undefined {
	const line = (y: number) => buffer.getLine(buffer.baseY + y)?.translateToString(true) ?? '';
	const sign = (y: number) => /^([❯!›])(?:[ \u00a0]|$)/.exec(line(y))?.[1];
	let top = buffer.cursorY;
	while (top > 0 && !RULE.test(line(top))) {
		top--;
	}
	const prompt = sign(top + 1);
	if (!prompt || !RULE.test(line(top)) || top === buffer.cursorY || buffer.cursorX < INDENT) {
		return undefined;
	}
	let bottom = buffer.cursorY + 1;
	while (bottom < height && !RULE.test(line(bottom))) {
		bottom++;
	}
	if (bottom >= height) {
		return undefined;
	}

	const app = prompt === '›' ? AgentApp.Codex : AgentApp.Claude;
	const width = cols - (app === AgentApp.Codex ? 3 : 4);   // where the app wraps
	const rows: IDraftRow[] = [];
	let text = '', cursor = 0, partial = false, last = '';
	for (let y = top + 1; y < bottom; y++) {
		const cells = buffer.getLine(buffer.baseY + y);
		const chars: string[] = [], xs: number[] = [];
		let end = 0;   // hints and suggestions are dim: they are not part of the draft
		for (let x = INDENT; cells && x < cols; x++) {
			const cell = cells.getCell(x);
			if (!cell || !cell.getWidth()) {
				continue;
			}
			const char = cell.getChars() || ' ';
			if (x === cols - 1 && (char === '↑' || char === '↓')) {
				partial = true;
				break;
			}
			for (let i = 0; i < char.length; i++) {
				chars.push(char[i]);
				xs.push(x);
			}
			if ((char.trim() && !cell.isDim()) || (y === buffer.cursorY && x < buffer.cursorX)) {
				end = chars.length;
			}
		}
		const row = chars.slice(0, end).join('');
		if (rows.length) {
			text += joint(last, row, width);
		}
		if (y === buffer.cursorY) {
			const before = xs.findIndex(x => x >= buffer.cursorX);
			cursor = text.length + (before < 0 ? end : Math.min(before, end));
		}
		rows.push({ y, start: text.length, xs: xs.slice(0, end) });
		text += row;
		last = row;
	}
	return { app, text, cursor, partial, rows };
}

/** What stood between two screen rows: a line break, the space the app wrapped at, or nothing (a word cut in two). */
function joint(row: string, next: string, width: number): string {
	const word = /^\S*/.exec(next)![0].length;
	if (!word || row.length + 1 + word <= width) {
		return '\n';
	}
	return row.length >= width && /\S*$/.exec(row)![0].length + word > width ? '' : ' ';
}
