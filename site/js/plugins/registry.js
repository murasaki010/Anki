/**
 * Layer 2.5 · 插件宿主与扩展契约
 * 非核心能力（自动播放、勘误清单、词书与进度管理，及自定义进度表述）均以插件形式挂载。
 */
                                                                                  
                                                          
                                                                  
                                                                

const PLUGIN_PREF_PREFIX = 'yukar.anki.plugin.';

                                
                                     
                         
                                     
                                       
                               
                                           
                                
                       
                                      
                                                                                     
                                                                                             
                                            
                    
                                    
                    
                        
                                     
                          
                               
                          
                                          
                                          
 

                             
                      
                        
                                  
                                         
                                         
                                                                                               
                          
                                                
                                                                                    
 

export function readPluginPref   (key        , fallback   )    {
  try {
    const raw = localStorage.getItem(`${PLUGIN_PREF_PREFIX}${key}`);
    return raw === null ? fallback : (JSON.parse(raw)     );
  } catch {
    return fallback;
  }
}

export function writePluginPref   (key        , value   )       {
  try {
    localStorage.setItem(`${PLUGIN_PREF_PREFIX}${key}`, JSON.stringify(value));
  } catch {
    /* storage disabled */
  }
}

export class PluginHost {
                   plugins               = [];

  register(plugin            )       {
    if (this.plugins.some(p => p.id === plugin.id)) {
      throw Error(`Duplicate plugin id: ${plugin.id}`);
    }
    this.plugins.push(plugin);
  }

  setupAll(ctx               )       {
    for (const plugin of this.plugins) {
      plugin.setup(ctx);
    }
  }

  emitCardRender(card             )       {
    for (const plugin of this.plugins) {
      plugin.onCardRender?.(card);
    }
  }

  emitCardChange(card             )       {
    for (const plugin of this.plugins) {
      plugin.onCardChange?.(card);
    }
  }

  emitBookLoad(book             , meta                     , channel                    )       {
    for (const plugin of this.plugins) {
      plugin.onBookLoad?.(book, meta, channel);
    }
  }

  emitSettingsOpen()       {
    for (const plugin of this.plugins) {
      plugin.onSettingsOpen?.();
    }
  }

  renderProgressSummary(container             , stats                   )          {
    for (let i = this.plugins.length - 1; i >= 0; i--) {
      if (this.plugins[i].renderProgressSummary?.(container, stats) === true) {
        return true;
      }
    }
    return false;
  }
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/plugins/registry.ts