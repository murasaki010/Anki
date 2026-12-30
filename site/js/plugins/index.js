/**
 * 内置插件清单
 */
import { PluginHost, readPluginPref, writePluginPref } from './registry.js';
                                                               
import { createAutoPlayPlugin } from './autoPlay.js';
import { createBugMarkerPlugin } from './bugMarker.js';
import { createBookManagerPlugin } from './bookManager.js';

export { PluginHost, readPluginPref, writePluginPref };
                                          

export function createBuiltinPlugins()               {
  return [
    createBugMarkerPlugin(),
    createBookManagerPlugin(),
    createAutoPlayPlugin()
  ];
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/plugins/index.ts