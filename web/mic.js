/**
 * mic.js — Microphone / Speech Recognition controller for UNIT-7
 * Uses the Web Speech Recognition API (webkit prefix for Safari).
 * Listens for a set duration, then fires a callback with the transcript.
 *
 * Note: Safari requires user interaction before mic access is granted.
 * The first call to startListening() will trigger the permission prompt.
 */

'use strict';

const RobotMic = (() => {

  // ── Browser compatibility ─────────────────────────────────────────────────
  const SpeechRecognition =
    window.SpeechRecognition ||
    window.webkitSpeechRecognition ||
    null;

  let recognition = null;
  let listening = false;
  let stopTimer = null;
  let currentOnTranscript = null;
  let supported = Boolean(SpeechRecognition);

  if (!supported) {
    console.warn('[RobotMic] SpeechRecognition not supported in this browser.');
  }

  // ── Build recognition instance ────────────────────────────────────────────

  function _buildRecognition() {
    if (!supported) return null;

    const rec = new SpeechRecognition();
    rec.continuous      = false;   // stop after first result
    rec.interimResults  = false;   // only final transcripts
    rec.maxAlternatives = 1;
    rec.lang            = 'en-US';

    rec.onresult = (event) => {
      const result = event.results[0];
      if (result && result.isFinal) {
        const transcript = result[0].transcript.trim();
        const confidence = result[0].confidence || 1.0;
        console.log('[RobotMic] Transcript:', transcript, '(conf:', confidence.toFixed(2), ')');
        _finish(transcript, confidence);
      }
    };

    rec.onspeechend = () => {
      // Speech detected but ended before our timer — stop cleanly
      rec.stop();
    };

    rec.onend = () => {
      // Called when recognition session ends (with or without result)
      if (listening) {
        // No result was fired — session ended silently
        listening = false;
        _clearStopTimer();
        // Call transcript with empty string to signal "nothing heard"
        if (currentOnTranscript) {
          currentOnTranscript('', 0);
          currentOnTranscript = null;
        }
      }
    };

    rec.onerror = (event) => {
      const code = event.error;
      if (code === 'no-speech') {
        console.debug('[RobotMic] No speech detected.');
      } else if (code === 'not-allowed' || code === 'permission-denied') {
        console.warn('[RobotMic] Microphone permission denied.');
      } else {
        console.warn('[RobotMic] Recognition error:', code);
      }
      listening = false;
      _clearStopTimer();
      if (currentOnTranscript) {
        currentOnTranscript('', 0);
        currentOnTranscript = null;
      }
    };

    return rec;
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  function _clearStopTimer() {
    if (stopTimer) {
      clearTimeout(stopTimer);
      stopTimer = null;
    }
  }

  function _finish(transcript, confidence) {
    listening = false;
    _clearStopTimer();
    if (recognition) {
      try { recognition.stop(); } catch (e) { /* already stopped */ }
    }
    if (currentOnTranscript) {
      currentOnTranscript(transcript, confidence);
      currentOnTranscript = null;
    }
  }

  // ── Public API ────────────────────────────────────────────────────────────

  /**
   * Start listening for speech.
   *
   * @param {number} durationMs    - Max listening window in milliseconds
   * @param {function} onTranscript - Called with (transcript, confidence)
   *                                  transcript is '' if nothing heard
   */
  function startListening(durationMs, onTranscript) {
    if (!supported) {
      console.warn('[RobotMic] Not supported — skipping listen');
      if (onTranscript) onTranscript('', 0);
      return;
    }

    if (listening) {
      console.debug('[RobotMic] Already listening — ignoring start request');
      return;
    }

    // Rebuild each time to avoid iOS stale instance issues
    recognition = _buildRecognition();
    if (!recognition) {
      if (onTranscript) onTranscript('', 0);
      return;
    }

    currentOnTranscript = onTranscript;
    listening = true;

    try {
      recognition.start();
      console.log('[RobotMic] Listening for', durationMs, 'ms...');
    } catch (err) {
      console.warn('[RobotMic] Failed to start recognition:', err.message);
      listening = false;
      if (onTranscript) onTranscript('', 0);
      return;
    }

    // Auto-stop after durationMs
    stopTimer = setTimeout(() => {
      if (listening) {
        console.debug('[RobotMic] Listening timeout reached — stopping');
        stopListening();
      }
    }, durationMs);
  }

  function stopListening() {
    _clearStopTimer();
    if (listening && recognition) {
      try { recognition.stop(); } catch (e) { /* ignore */ }
    }
    listening = false;
  }

  function isListening() {
    return listening;
  }

  function isSupported() {
    return supported;
  }

  return {
    startListening,
    stopListening,
    isListening,
    isSupported,
  };

})();
