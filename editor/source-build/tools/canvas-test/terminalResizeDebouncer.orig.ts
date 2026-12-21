/*---------------------------------------------------------------------------------------------
 *  Copyright (c) Microsoft Corporation. All rights reserved.
 *  Licensed under the MIT License. See License.txt in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

import { getWindow, runWhenWindowIdle } from '../../../../base/browser/dom.js';
import { RunOnceScheduler } from '../../../../base/common/async.js';
import { Disposable, MutableDisposable } from '../../../../base/common/lifecycle.js';
import type { XtermTerminal } from './xterm/xtermTerminal.js';

const enum Constants {
	/**
	 * Minimum time between two applied resizes while the terminal is being resized (drag).
	 * Applies regardless of buffer length; the first and last sizes of a drag always apply.
	 */
	ResizeThrottleDelay = 100,
}

export class TerminalResizeDebouncer extends Disposable {
	private _latestX: number = 0;
	private _latestY: number = 0;

	private readonly _resizeXJob = this._register(new MutableDisposable());
	private readonly _resizeYJob = this._register(new MutableDisposable());

	private _lastResizeTime: number = 0;

	// Owned by the disposable store so the pending timer is cancelled on dispose,
	// avoiding callbacks that fire against a torn-down xterm renderer.
	private readonly _throttleScheduler = this._register(new RunOnceScheduler(
		() => this._applyLatest(),
		Constants.ResizeThrottleDelay,
	));

	constructor(
		private readonly _isVisible: () => boolean,
		private readonly _getXterm: () => XtermTerminal | undefined,
		private readonly _resizeBothCallback: (cols: number, rows: number) => void,
		private readonly _resizeXCallback: (cols: number) => void,
		private readonly _resizeYCallback: (rows: number) => void,
	) {
		super();
	}

	async resize(cols: number, rows: number, immediate: boolean): Promise<void> {
		if (this._store.isDisposed) {
			return;
		}
		this._latestX = cols;
		this._latestY = rows;

		// Agent Editor: the terminal already has this size (a page switch lays every terminal out again at the same
		// size): nothing to resize, so no pty resize and no redraw of the program inside, for every terminal.
		const raw = this._getXterm()?.raw;
		if (raw && raw.cols === cols && raw.rows === rows) {
			this._resizeXJob.clear();
			this._resizeYJob.clear();
			this._throttleScheduler.cancel();
			return;
		}

		// Resize immediately only if requested explicitly
		if (immediate) {
			this._resizeXJob.clear();
			this._resizeYJob.clear();
			this._throttleScheduler.cancel();
			this._lastResizeTime = Date.now();
			this._resizeBothCallback(cols, rows);
			return;
		}

		// Resize in an idle callback if the terminal is not visible
		const win = getWindow(this._getXterm()!.raw.element);
		if (win && !this._isVisible()) {
			if (!this._resizeXJob.value) {
				this._resizeXJob.value = runWhenWindowIdle(win, async () => {
					if (this._store.isDisposed) {
						return;
					}
					this._resizeXCallback(this._latestX);
					this._resizeXJob.clear();
				});
			}
			if (!this._resizeYJob.value) {
				this._resizeYJob.value = runWhenWindowIdle(win, async () => {
					if (this._store.isDisposed) {
						return;
					}
					this._resizeYCallback(this._latestY);
					this._resizeYJob.clear();
				});
			}
			return;
		}

		// Throttle: apply the latest size at most once per ResizeThrottleDelay. The first event
		// of a drag applies at once, later ones apply every ResizeThrottleDelay during the drag,
		// and the scheduled trailing call applies the final size.
		if (!this._throttleScheduler.isScheduled()) {
			const wait = Constants.ResizeThrottleDelay - (Date.now() - this._lastResizeTime);
			if (wait <= 0) {
				this._applyLatest();
			} else {
				this._throttleScheduler.schedule(wait);
			}
		}
	}

	private _applyLatest(): void {
		if (this._store.isDisposed) {
			return;
		}
		this._lastResizeTime = Date.now();
		this._resizeBothCallback(this._latestX, this._latestY);
	}

	flush(): void {
		if (this._store.isDisposed) {
			return;
		}
		if (this._resizeXJob.value || this._resizeYJob.value || this._throttleScheduler.isScheduled()) {
			this._resizeXJob.clear();
			this._resizeYJob.clear();
			this._throttleScheduler.cancel();
			this._resizeBothCallback(this._latestX, this._latestY);
		}
	}
}
