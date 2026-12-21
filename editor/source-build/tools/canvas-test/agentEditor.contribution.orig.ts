/*---------------------------------------------------------------------------------------------
 *  Copyright (c) Microsoft Corporation. All rights reserved.
 *  Licensed under the MIT License. See License.txt in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

// Agent Editor: default settings, gear-menu items of built-in extensions, and the services kept
// code still injects after the Search, Run/Debug and Testing contributions were removed (null
// services as in src/vs/sessions).

import { localize } from '../../../../nls.js';
import { MenuId, MenuRegistry } from '../../../../platform/actions/common/actions.js';
import { Extensions as ConfigurationExtensions, IConfigurationRegistry } from '../../../../platform/configuration/common/configurationRegistry.js';
import { InstantiationType, registerSingleton } from '../../../../platform/instantiation/common/extensions.js';
import { Registry } from '../../../../platform/registry/common/platform.js';
import { IDebugService } from '../../debug/common/debug.js';
import { IDebugVisualizerService } from '../../debug/common/debugVisualizers.js';
import { NullDebugService, NullDebugVisualizerService } from '../../debug/common/nullDebugService.js';
import { SearchViewModelWorkbenchService } from '../../search/browser/searchTreeModel/searchModel.js';
import { ISearchViewModelWorkbenchService } from '../../search/browser/searchTreeModel/searchViewModelWorkbenchService.js';
import { NullTestProfileService, NullTestResultService, NullTestService } from '../../testing/common/nullTestingService.js';
import { ITestProfileService } from '../../testing/common/testProfileService.js';
import { ITestResultService } from '../../testing/common/testResultService.js';
import { ITestService } from '../../testing/common/testService.js';
import './evenColumns.js';
import './maximizePages.js';
import './agentBrowser.js';

Registry.as<IConfigurationRegistry>(ConfigurationExtensions.Configuration).registerDefaultConfigurations([{
	overrides: {
		'window.menuBarVisibility': 'hidden',
		'window.commandCenter': false,
		'window.title': ' ',
		'workbench.layoutControl.enabled': false,
		'workbench.secondarySideBar.defaultVisibility': 'hidden',
		'workbench.editor.editorActionsLocation': 'hidden',
		'editor.minimap.enabled': false,
		'breadcrumbs.enabled': false,
		'extensions.autoUpdate': false,
		'extensions.autoCheckUpdates': false,
		'update.mode': 'none',
	}
}]);

// Commands come from built-in extensions, which cannot contribute to the gear menu themselves.
MenuRegistry.appendMenuItem(MenuId.GlobalActivity, {
	command: { id: 'voiceLibrary.open', title: localize('voiceLibrary', "Voice Library") },
	group: '2_configuration',
	order: 8
});

registerSingleton(ISearchViewModelWorkbenchService, SearchViewModelWorkbenchService, InstantiationType.Delayed);
registerSingleton(IDebugService, NullDebugService, InstantiationType.Delayed);
registerSingleton(IDebugVisualizerService, NullDebugVisualizerService, InstantiationType.Delayed);
registerSingleton(ITestService, NullTestService, InstantiationType.Delayed);
registerSingleton(ITestProfileService, NullTestProfileService, InstantiationType.Delayed);
registerSingleton(ITestResultService, NullTestResultService, InstantiationType.Delayed);
