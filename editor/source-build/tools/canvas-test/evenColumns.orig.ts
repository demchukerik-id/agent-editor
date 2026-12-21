/*---------------------------------------------------------------------------------------------
 *  Copyright (c) Microsoft Corporation. All rights reserved.
 *  Licensed under the MIT License. See License.txt in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

// Agent Editor: title-bar button that glides every editor column, and the groups split inside it, to the same size.

import { getActiveWindow } from '../../../../base/browser/dom.js';
import { ThemeIcon } from '../../../../base/common/themables.js';
import { localize2 } from '../../../../nls.js';
import { Action2, MenuId, registerAction2 } from '../../../../platform/actions/common/actions.js';
import { ServicesAccessor } from '../../../../platform/instantiation/common/instantiation.js';
import { GroupOrientation, GroupsArrangement, GroupsOrder, IEditorGroup, IEditorGroupsService } from '../../../services/editor/common/editorGroupsService.js';
import './media/evenColumns.css';

const DURATION = 200;
let frame = 0;

registerAction2(class EvenColumnsAction extends Action2 {
	constructor() {
		super({
			id: 'agentEditor.evenColumns',
			title: localize2('evenColumns', "Even Columns"),
			icon: ThemeIcon.fromId('agent-even-columns'),
			f1: true,
			menu: { id: MenuId.TitleBar, group: 'navigation', order: 0 }
		});
	}

	run(accessor: ServicesAccessor): void {
		const groupsService = accessor.get(IEditorGroupsService);
		const groups = groupsService.getGroups(GroupsOrder.GRID_APPEARANCE);
		if (groups.length < 2) {
			return;
		}

		// The grid is a row (or column) of lines, each line one group or a split of groups. Lines glide
		// to the same width, then the groups inside each line to the same height. Deeper grids snap.
		const layout = groupsService.getLayout();
		if (layout.groups.some(line => line.groups?.some(group => group.groups))) {
			groupsService.arrangeGroups(GroupsArrangement.EVEN);
			return;
		}
		let next = 0;
		const lines = layout.groups.map(line => groups.slice(next, next += line.groups?.length ?? 1));
		const outer = layout.orientation === GroupOrientation.HORIZONTAL ? 'width' : 'height';
		const inner = outer === 'width' ? 'height' : 'width';

		// A resized group gives its difference to the last one in its split first, so tween every
		// line or group but the last one: the last one gets exactly what is left.
		const tweens: { group: IEditorGroup; axis: 'width' | 'height'; from: number; to: number }[] = [];
		const even = (members: IEditorGroup[], axis: 'width' | 'height') => {
			const from = members.map(group => groupsService.getSize(group)[axis]);
			const to = from.reduce((total, size) => total + size, 0) / members.length;
			members.slice(0, -1).forEach((group, i) => tweens.push({ group, axis, from: from[i], to }));
		};
		even(lines.map(line => line[0]), outer);
		lines.forEach(line => even(line, inner));

		const apply = (eased: number) => {
			for (const { group, axis, from, to } of tweens) {
				groupsService.setSize(group, { ...groupsService.getSize(group), [axis]: from + (to - from) * eased });
			}
		};

		// The clock starts at the first frame: a frame's timestamp can precede a performance.now() taken
		// in the click, and a negative t eases the wrong way.
		const win = getActiveWindow();
		win.cancelAnimationFrame(frame);
		let start: number | undefined;
		const step = (now: number) => {
			start ??= now;
			const t = Math.min(1, (now - start) / DURATION);
			apply(1 - Math.pow(1 - t, 3));
			if (t < 1) {
				frame = win.requestAnimationFrame(step);
			}
		};
		frame = win.requestAnimationFrame(step);
	}
});
