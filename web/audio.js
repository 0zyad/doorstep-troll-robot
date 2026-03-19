/**
 * audio.js — Web Speech Synthesis controller for UNIT-7
 * Manages robot-voice TTS on the iPad via the Web Speech API.
 * Queues lines, selects the best robotic voice, coordinates face animations.
 */

'use strict';

const RobotAudio = (() => {

  // ── State ────────────────────────────────────────────────────────────────
  let selectedVoice = null;
  let isSpeaking = false;
  let speechQueue = [];          // { text, onStart, onEnd }[]
  let currentUtterance = null;
  const synth = window.speechSynthesis;

  // Preferred voice names (in priority order)
  const PREFERRED_VOICES = [
    'Google UK English Male',
    'Daniel',                    // macOS / iOS British male
    'Fred',                      // macOS robotic
    'Rishi',
    'Aaron',
    'Albert',
    'Google US English',
  ];

  // ── Voice selection ───────────────────────────────────────────────────────

  function loadVoices() {
    const voices = synth.getVoices();
    if (!voices || voices.length === 0) return;

    // Try preferred voices by name
    for (const pref of PREFERRED_VOICES) {
      const match = voices.find(v =>
        v.name.toLowerCase().includes(pref.toLowerCase())
      );
      if (match) {
        selectedVoice = match;
        console.log('[RobotAudio] Voice selected:', match.name);
        return;
      }
    }

    // Fall back to any male or English voice
    const maleFallback = voices.find(v =>
      v.name.toLowerCase().includes('male') ||
      v.lang.startsWith('en')
    );
    if (maleFallback) {
      selectedVoice = maleFallback;
      console.log('[RobotAudio] Voice fallback:', maleFallback.name);
      return;
    }

    // Last resort: first available voice
    if (voices.length > 0) {
      selectedVoice = voices[0];
      console.log('[RobotAudio] Voice last-resort:', voices[0].name);
    }
  }

  // Voices may not be available immediately — listen for the event
  if (synth) {
    if (synth.onvoiceschanged !== undefined) {
      synth.onvoiceschanged = loadVoices;
    }
    // Also try immediately (some browsers populate synchronously)
    loadVoices();
  }

  // ── Core speak function ───────────────────────────────────────────────────

  function speak(text, onStart, onEnd) {
    if (!synth) {
      console.warn('[RobotAudio] SpeechSynthesis not supported in this browser.');
      if (onEnd) onEnd();
      return;
    }

    if (!text || !text.trim()) {
      if (onEnd) onEnd();
      return;
    }

    // Queue the line
    speechQueue.push({ text: text.trim(), onStart: onStart || null, onEnd: onEnd || null });

    // If not currently speaking, start processing the queue
    if (!isSpeaking) {
      _processQueue();
    }
  }

  function _processQueue() {
    if (isSpeaking || speechQueue.length === 0) return;

    const item = speechQueue.shift();
    _speakNow(item.text, item.onStart, item.onEnd);
  }

  function _speakNow(text, onStart, onEnd) {
    // Safari workaround: cancel any stuck utterance
    synth.cancel();

    // Ensure voices are loaded
    if (!selectedVoice) {
      loadVoices();
    }

    const utter = new SpeechSynthesisUtterance(text);

    if (selectedVoice) utter.voice = selectedVoice;
    utter.rate   = 0.90;   // slightly slower than normal — robotic
    utter.pitch  = 0.60;   // lower pitch
    utter.volume = 1.0;
    utter.lang   = 'en-US';

    utter.onstart = () => {
      isSpeaking = true;
      if (onStart) onStart();
    };

    utter.onend = () => {
      isSpeaking = false;
      currentUtterance = null;
      if (onEnd) onEnd();
      // Process next item in queue
      setTimeout(_processQueue, 200);
    };

    utter.onerror = (evt) => {
      console.warn('[RobotAudio] Speech error:', evt.error);
      isSpeaking = false;
      currentUtterance = null;
      if (onEnd) onEnd();
      setTimeout(_processQueue, 300);
    };

    // iOS Safari workaround: speech must be triggered synchronously from user event
    // or it will silently fail. We start it regardless and handle the silent-fail case.
    currentUtterance = utter;
    synth.speak(utter);

    // Safari sometimes stalls; watchdog to detect silent failure
    const watchdog = setTimeout(() => {
      if (synth.speaking && !synth.paused) return;  // speaking fine
      if (isSpeaking) {
        // Stalled — force-end
        console.warn('[RobotAudio] Speech stalled — forcing onEnd');
        isSpeaking = false;
        currentUtterance = null;
        if (onEnd) onEnd();
        setTimeout(_processQueue, 200);
      }
    }, Math.max(text.split(' ').length * 800 + 3000, 6000));

    utter.onend = (orig => function(evt) {
      clearTimeout(watchdog);
      orig(evt);
    })(utter.onend);

    utter.onerror = (orig => function(evt) {
      clearTimeout(watchdog);
      orig(evt);
    })(utter.onerror);
  }

  // ── Control functions ─────────────────────────────────────────────────────

  function stop() {
    speechQueue = [];
    if (synth) synth.cancel();
    isSpeaking = false;
    currentUtterance = null;
  }

  function isSpeakingNow() {
    return isSpeaking;
  }

  function getVoiceName() {
    return selectedVoice ? selectedVoice.name : 'none';
  }

  // ── Public API ────────────────────────────────────────────────────────────

  return {
    speak,
    stop,
    isSpeaking: isSpeakingNow,
    loadVoices,
    getVoiceName,
  };

})();
