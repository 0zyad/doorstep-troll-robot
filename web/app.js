/**
 * app.js — Main frontend application controller for UNIT-7
 * Manages the WebSocket connection, routes server messages, and
 * coordinates the face, audio, and mic modules.
 */

'use strict';

(function App() {

  // ── Config ────────────────────────────────────────────────────────────────
  const WS_PORT = 8000;
  const RECONNECT_BASE_MS  = 1000;
  const RECONNECT_MAX_MS   = 8000;
  const KEEPALIVE_INTERVAL = 30000;

  // ── State ─────────────────────────────────────────────────────────────────
  let ws = null;
  let wsConnected = false;
  let reconnectAttempt = 0;
  let reconnectTimer = null;
  let keepaliveTimer = null;
  let currentState = 'IDLE';
  let suspicionScore = 0;
  let afterSpeakPending = null;   // callback once TTS completes

  // Triple-tap detector for sim panel
  let tapCount = 0;
  let tapTimer = null;

  // ── DOM references ────────────────────────────────────────────────────────
  let statusState, statusSuspicion, statusTime, connIndicator;
  let subtitleText;
  let simPanel, simButtons;
  let camPreview, camPreviewStatus;

  // ── Init ──────────────────────────────────────────────────────────────────

  function init() {
    // Cache DOM elements
    statusState      = document.getElementById('status-state');
    statusSuspicion  = document.getElementById('status-suspicion');
    statusTime       = document.getElementById('status-time');
    connIndicator    = document.getElementById('conn-indicator');
    subtitleText     = document.getElementById('subtitle-text');
    simPanel         = document.getElementById('sim-panel');
    camPreview       = document.getElementById('cam-preview');
    camPreviewStatus = document.getElementById('cam-preview-status');

    // Bind simulation buttons
    document.querySelectorAll('.sim-btn[data-action]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const action = e.currentTarget.dataset.action;
        sendMessage('sim_trigger', { action });
        showSubtitle(`SIM: ${action}`, 2000);
      });
    });

    document.getElementById('btn-full-scenario')?.addEventListener('click', () => {
      sendREST('/sim/scenario');
      showSubtitle('Running scenario...', 3000);
      hideSimPanel();
    });

    document.getElementById('btn-close-sim')?.addEventListener('click', hideSimPanel);

    // Triple-tap to toggle simulation panel
    document.addEventListener('click', handleTripleTap);

    // Prevent context menu on long press (iOS)
    document.addEventListener('contextmenu', e => e.preventDefault());

    // Connect WebSocket
    connect();

    // Start keepalive timer
    keepaliveTimer = setInterval(sendKeepAlive, KEEPALIVE_INTERVAL);

    console.log('[App] UNIT-7 frontend initialised.');
  }

  // ── WebSocket ──────────────────────────────────────────────────────────────

  function connect() {
    const host = window.location.hostname || 'localhost';
    const url  = `ws://${host}:${WS_PORT}/ws`;

    console.log('[App] Connecting to', url);
    setConnStatus('connecting');

    try {
      ws = new WebSocket(url);
    } catch (err) {
      console.error('[App] WebSocket constructor failed:', err);
      scheduleReconnect();
      return;
    }

    ws.onopen = () => {
      wsConnected = true;
      reconnectAttempt = 0;
      setConnStatus('connected');
      console.log('[App] WebSocket connected');
    };

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        routeMessage(msg);
      } catch (err) {
        console.warn('[App] Bad JSON from server:', evt.data.slice(0, 80));
      }
    };

    ws.onerror = (evt) => {
      console.warn('[App] WebSocket error');
    };

    ws.onclose = (evt) => {
      wsConnected = false;
      setConnStatus('disconnected');
      console.log('[App] WebSocket closed (code', evt.code, ')');
      scheduleReconnect();
    };
  }

  function scheduleReconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer);
    const delay = Math.min(
      RECONNECT_BASE_MS * Math.pow(2, reconnectAttempt),
      RECONNECT_MAX_MS
    );
    reconnectAttempt++;
    console.log('[App] Reconnecting in', delay, 'ms (attempt', reconnectAttempt, ')');
    reconnectTimer = setTimeout(connect, delay);
  }

  function sendMessage(type, data) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      console.warn('[App] WebSocket not open — cannot send', type);
      return;
    }
    ws.send(JSON.stringify({ type, data: data || {} }));
  }

  function sendKeepAlive() {
    sendMessage('ping', {});
  }

  // ── REST helper (for /sim/scenario) ──────────────────────────────────────

  function sendREST(path, method = 'POST', body = null) {
    const url = `http://${window.location.hostname}:${WS_PORT}${path}`;
    fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : null,
    }).catch(err => console.warn('[App] REST error:', err));
  }

  // ── Message router ────────────────────────────────────────────────────────

  function routeMessage(msg) {
    const { type, data } = msg;

    switch (type) {

      case 'state_change':
        handleStateChange(data);
        break;

      case 'state_snapshot':
        // Initial state on connect
        updateStatusOverlay(data.state, data.suspicion_score, data.time_at_door);
        currentState = data.state;
        if (data.state) {
          const expr = stateToExpression(data.state);
          RobotFace.setExpression(expr);
        }
        break;

      case 'speak':
        handleSpeak(data);
        break;

      case 'expression':
        handleExpression(data);
        break;

      case 'suspicion_update':
        handleSuspicionUpdate(data);
        break;

      case 'person_event':
        handlePersonEvent(data);
        break;

      case 'ping':
        // keep-alive — no action needed
        break;

      default:
        console.debug('[App] Unhandled message type:', type);
    }
  }

  // ── Message handlers ──────────────────────────────────────────────────────

  function handleStateChange(data) {
    const newState = data.new_state;
    currentState = newState;
    updateStatusOverlay(newState, suspicionScore, null);

    // Set face expression based on new state
    const expr = stateToExpression(newState);
    RobotFace.setExpression(expr);

    console.log('[App] State:', data.old_state, '→', newState, '| Face:', expr);

    // If entering LISTENING state — trigger mic
    if (newState === 'LISTENING') {
      startListeningWindow();
    }
  }

  function handleSpeak(data) {
    const text       = data.text || '';
    const expression = data.expression || 'talking';
    const duration   = data.duration_hint || 3.0;

    if (!text) return;

    // Show subtitle
    showSubtitle(text, duration * 1000 + 1500);

    // Set expression (already done via expression message, but ensure)
    RobotFace.setExpression(expression);

    // Start talking animation
    RobotFace.startTalkingAnimation();

    // Speak via TTS
    RobotAudio.speak(
      text,
      // onStart
      () => {
        RobotFace.startTalkingAnimation();
      },
      // onEnd
      () => {
        RobotFace.stopTalkingAnimation();
        // Return to expression after speaking
        RobotFace.setExpression(expression === 'talking' ? 'smug' : expression);
        hideSubtitle();
      }
    );
  }

  function handleExpression(data) {
    const expr = data.expression || 'idle';
    // Don't override talking animation with idle during active speech
    if (RobotAudio.isSpeaking() && expr === 'idle') return;
    RobotFace.setExpression(expr);
  }

  function handleSuspicionUpdate(data) {
    suspicionScore = data.score || 0;
    updateStatusOverlay(currentState, suspicionScore, null);
  }

  function handlePersonEvent(data) {
    const present = data.present;
    const time    = data.time_at_door || 0;
    updateStatusOverlay(currentState, data.suspicion_score || suspicionScore, time);
    updateCamStatus(present, time);
  }

  function updateCamStatus(present, timeAtDoor) {
    if (!camPreview || !camPreviewStatus) return;
    if (present) {
      camPreview.classList.add('person-detected');
      const secs = timeAtDoor != null ? Math.round(timeAtDoor) : 0;
      camPreviewStatus.textContent = `PERSON ${secs}s`;
    } else {
      camPreview.classList.remove('person-detected');
      camPreviewStatus.textContent = 'SCANNING...';
    }
  }

  // ── Microphone integration ────────────────────────────────────────────────

  function startListeningWindow() {
    if (!RobotMic.isSupported()) return;

    console.log('[App] Opening listening window...');
    RobotFace.setExpression('listening');

    RobotMic.startListening(5000, (transcript, confidence) => {
      if (transcript && transcript.trim()) {
        console.log('[App] Sending transcript:', transcript);
        handleTranscript(transcript, confidence);
      } else {
        console.log('[App] No speech detected during window');
      }
    });
  }

  function handleTranscript(text, confidence) {
    sendMessage('transcript', { text, confidence: confidence || 1.0 });
  }

  // ── UI helpers ────────────────────────────────────────────────────────────

  function setConnStatus(status) {
    if (!connIndicator) return;
    connIndicator.className = 'conn-dot ' + status;
  }

  function updateStatusOverlay(state, score, timeAtDoor) {
    if (statusState)     statusState.textContent = state || 'IDLE';
    if (statusSuspicion) statusSuspicion.textContent = `SUS: ${score || 0}`;
    if (statusTime && timeAtDoor !== null && timeAtDoor !== undefined) {
      statusTime.textContent = `${timeAtDoor.toFixed(0)}s`;
    }
  }

  let subtitleHideTimer = null;

  function showSubtitle(text, durationMs = 4000) {
    if (!subtitleText) return;
    subtitleText.textContent = text;
    subtitleText.classList.add('visible');
    if (subtitleHideTimer) clearTimeout(subtitleHideTimer);
    subtitleHideTimer = setTimeout(hideSubtitle, durationMs);
  }

  function hideSubtitle() {
    if (!subtitleText) return;
    subtitleText.classList.remove('visible');
  }

  // ── State → expression mapping ────────────────────────────────────────────

  function stateToExpression(state) {
    const map = {
      IDLE:              'idle',
      OBSERVE:           'wake',
      SUSPICIOUS:        'suspicious',
      TROLL_ACTIVE:      'smug',
      LISTENING:         'listening',
      REACTIVE_COMEBACK: 'laugh',
      EXIT_TAUNT:        'laugh',
      COOLDOWN:          'smug',
    };
    return map[state] || 'idle';
  }

  // ── Simulation panel ──────────────────────────────────────────────────────

  function showSimPanel() {
    if (!simPanel) return;
    simPanel.classList.remove('hidden');
  }

  function hideSimPanel() {
    if (!simPanel) return;
    simPanel.classList.add('hidden');
  }

  function handleTripleTap() {
    tapCount++;
    if (tapTimer) clearTimeout(tapTimer);
    tapTimer = setTimeout(() => {
      tapCount = 0;
    }, 600);

    if (tapCount >= 3) {
      tapCount = 0;
      if (simPanel && simPanel.classList.contains('hidden')) {
        showSimPanel();
        showSubtitle('Simulation panel opened', 2000);
      } else {
        hideSimPanel();
      }
    }
  }

  // ── Boot ──────────────────────────────────────────────────────────────────

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
