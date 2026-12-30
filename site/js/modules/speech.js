/**
 * Layer 2 · 语种无关的语音模块
 * 根据词书 LanguageSpec（locale 与 phonetic.speakSource / stripChars）调用 Web Speech API。
 */
                                                             

                               
                                       
                                      
 

export function stopSpeech()       {
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

function resolveSpeechText(card      , language              )         {
  const rule = language.phonetic;
  if (rule?.speakSource === 'phonetic' && card.phonetic) {
    let reading = card.phonetic.split(' / ')[0].trim();
    if (rule.stripChars) {
      for (const ch of rule.stripChars) {
        reading = reading.replaceAll(ch, '');
      }
    }
    if (reading) return reading;
  }
  return card.word;
}

export function speakCard(
  card             ,
  language                     ,
  options               = {}
)          {
  if (!card || !language) return false;
  const onStatus = options.onStatus ?? (() => {});
  const isCurrent = options.isCurrent ?? (() => true);

  if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
    onStatus('此浏览器不支持发音。');
    return false;
  }

  onStatus('');
  const utterance = new SpeechSynthesisUtterance(resolveSpeechText(card, language));
  utterance.lang = language.locale ?? language.code;
  utterance.onerror = event => {
    if (isCurrent(card) && !['canceled', 'interrupted'].includes(event.error)) {
      onStatus(`发音不可用，请检查系统${language.name}语音。`);
    }
  };
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
  return true;
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/modules/speech.ts