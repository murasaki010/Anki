/**
 * 内置插件清单
 */
import { PluginHost, readPluginPref, writePluginPref } from './registry.js';
import type { AnkiPlugin, PluginContext } from './registry.js';
import { createAutoPlayPlugin } from './autoPlay.js';
import { createBugMarkerPlugin } from './bugMarker.js';
import { createBookManagerPlugin } from './bookManager.js';

export { PluginHost, readPluginPref, writePluginPref };
export type { AnkiPlugin, PluginContext };

export function createBuiltinPlugins(): AnkiPlugin[] {
  return [
    createBugMarkerPlugin(),
    createBookManagerPlugin(),
    createAutoPlayPlugin()
  ];
}
