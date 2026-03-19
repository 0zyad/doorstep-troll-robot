/**
 * face.js — Robot face animation controller for UNIT-7
 * Controls all SVG expressions, transitions, and idle animations.
 * Uses vanilla JS + requestAnimationFrame. No dependencies.
 */

'use strict';

const RobotFace = (() => {

  // ── State ────────────────────────────────────────────────────────────────
  let currentExpression = 'idle';
  let talkingInterval = null;
  let talkingState = false;  // true = mouth open, false = mouth closed
  let idleLoopId = null;
  let idleBlink = null;
  let pulseAnimId = null;
  let lastBlinkTime = 0;
  let nextBlinkDelay = 3500;
  let isInitialized = false;

  // ── Element cache ─────────────────────────────────────────────────────────
  let el = {};

  function cacheElements() {
    el = {
      face:          document.getElementById('robot-face'),
      headShell:     document.getElementById('head-shell'),
      antennaTip:    document.getElementById('antenna-tip'),
      // Eyes
      irisLeft:      document.getElementById('iris-left'),
      irisRight:     document.getElementById('iris-right'),
      pupilLeft:     document.getElementById('pupil-left'),
      pupilRight:    document.getElementById('pupil-right'),
      eyelidLeft:    document.getElementById('eyelid-left'),
      eyelidRight:   document.getElementById('eyelid-right'),
      eyeSocketLeft: document.getElementById('eye-socket-left'),
      eyeSocketRight:document.getElementById('eye-socket-right'),
      // Eyebrows
      ebLeft:        document.getElementById('eyebrow-left'),
      ebRight:       document.getElementById('eyebrow-right'),
      ebLeft1:       document.getElementById('eb-left-1'),
      ebLeft4:       document.getElementById('eb-left-4'),
      ebRight1:      document.getElementById('eb-right-1'),
      ebRight4:      document.getElementById('eb-right-4'),
      // Mouth parts
      mouthIdle:     document.getElementById('mouth-idle'),
      mouthSmile:    document.getElementById('mouth-smile'),
      mouthTalkOpen: document.getElementById('mouth-talk-open'),
      mouthTalkClosed:document.getElementById('mouth-talk-closed'),
      mouthFrown:    document.getElementById('mouth-frown'),
      mouthLaugh:    document.getElementById('mouth-laugh'),
      mouthListen:   document.getElementById('mouth-listen'),
      // LEDs
      ledLeft1:      document.getElementById('led-left-1'),
      ledLeft2:      document.getElementById('led-left-2'),
      ledLeft3:      document.getElementById('led-left-3'),
      ledRight1:     document.getElementById('led-right-1'),
      ledRight2:     document.getElementById('led-right-2'),
      ledRight3:     document.getElementById('led-right-3'),
      // Containers
      faceContainer: document.getElementById('face-container'),
    };
  }

  // ── SVG attribute helpers ────────────────────────────────────────────────

  function setAttr(elem, attrs) {
    if (!elem) return;
    for (const [k, v] of Object.entries(attrs)) {
      elem.setAttribute(k, v);
    }
  }

  function setStyle(elem, styles) {
    if (!elem) return;
    for (const [k, v] of Object.entries(styles)) {
      elem.style[k] = v;
    }
  }

  // Smooth transition helper using CSS transition on SVG transform
  function moveTo(elem, tx, ty, duration = 300) {
    if (!elem) return;
    elem.style.transition = `transform ${duration}ms cubic-bezier(0.4, 0, 0.2, 1)`;
    elem.style.transform = `translate(${tx}px, ${ty}px)`;
  }

  // ── Mouth display manager ─────────────────────────────────────────────────

  const MOUTH_PARTS = [
    'mouthIdle','mouthSmile','mouthTalkOpen','mouthTalkClosed',
    'mouthFrown','mouthLaugh','mouthListen'
  ];

  function showMouth(name) {
    MOUTH_PARTS.forEach(k => {
      if (el[k]) el[k].setAttribute('opacity', k === name ? '1' : '0');
    });
  }

  // ── Eye glow colors ───────────────────────────────────────────────────────

  function setEyeColor(color) {
    [el.irisLeft, el.irisRight, el.pupilLeft, el.pupilRight].forEach(e => {
      if (e) e.setAttribute('stroke', color);
    });
    [el.pupilLeft, el.pupilRight].forEach(e => {
      if (e) e.setAttribute('fill', color);
    });
    // Update iris fill ring
    [el.irisLeft, el.irisRight].forEach(e => {
      if (e) e.setAttribute('stroke', color);
    });
  }

  // ── Pupil positioning ─────────────────────────────────────────────────────

  function setPupilOffset(lx, ly, rx, ry) {
    if (el.pupilLeft) {
      el.pupilLeft.setAttribute('cx', 132 + lx);
      el.pupilLeft.setAttribute('cy', 162 + ly);
    }
    if (el.pupilRight) {
      el.pupilRight.setAttribute('cx', 268 + rx);
      el.pupilRight.setAttribute('cy', 162 + ry);
    }
  }

  // ── Pupil size ────────────────────────────────────────────────────────────

  function setPupilSize(rx, ry) {
    [el.pupilLeft, el.pupilRight].forEach(e => {
      if (e) { e.setAttribute('rx', rx); e.setAttribute('ry', ry); }
    });
  }

  // ── Eyebrow helpers ───────────────────────────────────────────────────────

  // Translate the entire eyebrow group
  function moveEyebrow(side, tx, ty) {
    const g = side === 'left' ? el.ebLeft : el.ebRight;
    if (!g) return;
    g.style.transition = 'transform 250ms ease';
    g.style.transform = `translate(${tx}px, ${ty}px)`;
  }

  // Rotate individual eyebrow to create V-angry or raised-smug shapes
  function rotateEyebrowLines(preset) {
    // preset: 'neutral' | 'angry' | 'smug' | 'worried'
    const transforms = {
      neutral: { left: 'rotate(0)', right: 'rotate(0)' },
      angry:   { left: 'rotate(12deg)', right: 'rotate(-12deg)' },
      smug:    { left: 'rotate(-5deg)', right: 'rotate(8deg)' },
      worried: { left: 'rotate(-8deg)', right: 'rotate(8deg)' },
    };
    const t = transforms[preset] || transforms.neutral;
    if (el.ebLeft) {
      el.ebLeft.style.transition = 'transform 300ms ease';
      el.ebLeft.style.transformOrigin = '130px 110px';
      el.ebLeft.style.transform = t.left;
    }
    if (el.ebRight) {
      el.ebRight.style.transition = 'transform 300ms ease';
      el.ebRight.style.transformOrigin = '268px 110px';
      el.ebRight.style.transform = t.right;
    }
  }

  // ── Eyelid blink ─────────────────────────────────────────────────────────

  function blinkOnce() {
    // Lower eyelids over eyes, then raise them
    [el.eyelidLeft, el.eyelidRight].forEach(lid => {
      if (!lid) return;
      lid.setAttribute('opacity', '1');
      lid.style.transition = 'transform 80ms ease-in';
      lid.style.transform = 'translate(0, 0)';
    });
    setTimeout(() => {
      [el.eyelidLeft, el.eyelidRight].forEach(lid => {
        if (!lid) return;
        lid.style.transition = 'transform 100ms ease-out';
        lid.style.transform = 'translate(0, -100px)';
        setTimeout(() => lid.setAttribute('opacity', '0'), 100);
      });
    }, 120);
  }

  // ── LED pulse ─────────────────────────────────────────────────────────────

  const ALL_LEDS = ['ledLeft1','ledLeft2','ledLeft3','ledRight1','ledRight2','ledRight3'];

  function setLEDColor(color) {
    ALL_LEDS.forEach(k => { if (el[k]) el[k].setAttribute('fill', color); });
  }

  function startLEDPulse(fast = false) {
    const interval = fast ? 150 : 600;
    let on = true;
    return setInterval(() => {
      ALL_LEDS.forEach((k, i) => {
        if (!el[k]) return;
        const delay = i * (fast ? 40 : 80);
        setTimeout(() => {
          el[k].style.opacity = on ? '0.9' : '0.2';
        }, delay);
      });
      on = !on;
    }, interval);
  }

  let ledPulseTimer = null;
  function stopLEDPulse() {
    if (ledPulseTimer) { clearInterval(ledPulseTimer); ledPulseTimer = null; }
    ALL_LEDS.forEach(k => { if (el[k]) el[k].style.opacity = '0.6'; });
  }

  // ── Face scale / transform ────────────────────────────────────────────────

  function setFaceTransform(scaleX, scaleY, translateY = 0) {
    if (!el.face) return;
    el.face.style.transition = 'transform 300ms cubic-bezier(0.34, 1.56, 0.64, 1)';
    el.face.style.transform = `scale(${scaleX}, ${scaleY}) translateY(${translateY}px)`;
    el.face.style.transformOrigin = 'center center';
  }

  // ── Full glow pulse ───────────────────────────────────────────────────────

  function pulseGlow(color = '#00f5ff', duration = 400) {
    if (!el.headShell) return;
    const original = el.headShell.getAttribute('stroke');
    el.headShell.setAttribute('stroke', color);
    el.headShell.style.filter = `drop-shadow(0 0 20px ${color})`;
    setTimeout(() => {
      el.headShell.setAttribute('stroke', original || '#00f5ff');
      el.headShell.style.filter = '';
    }, duration);
  }

  // ── Expression definitions ────────────────────────────────────────────────
  /*
    Each expression is a function that sets all relevant SVG attributes
    to achieve the desired look.
  */

  const expressions = {

    idle() {
      setEyeColor('#00f5ff');
      setPupilSize(10, 10);
      setPupilOffset(0, 0, 0, 0);
      rotateEyebrowLines('neutral');
      moveEyebrow('left', 0, 0);
      moveEyebrow('right', 0, 0);
      showMouth('mouthSmile');
      setFaceTransform(1, 1, 0);
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(false);
      el.faceContainer && el.faceContainer.classList.remove('expression-angry','expression-laugh','expression-suspicious','expression-wake');
    },

    wake() {
      setEyeColor('#00f5ff');
      setPupilSize(14, 14);   // pupils dilate on wake
      setPupilOffset(0, -2, 0, -2);
      rotateEyebrowLines('worried');
      moveEyebrow('left', 0, -8);
      moveEyebrow('right', 0, -8);
      showMouth('mouthIdle');
      // Brief scale pop
      setFaceTransform(1.05, 1.05, 0);
      setTimeout(() => setFaceTransform(1, 1, 0), 300);
      pulseGlow('#00f5ff', 500);
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(false);
      el.faceContainer && el.faceContainer.classList.add('expression-wake');
      setTimeout(() => el.faceContainer && el.faceContainer.classList.remove('expression-wake'), 600);
    },

    suspicious() {
      setEyeColor('#00ccee');
      setPupilSize(6, 6);    // pupils narrow to dots
      setPupilOffset(2, 3, -2, 3);  // look down slightly
      rotateEyebrowLines('angry');
      moveEyebrow('left', 0, 10);
      moveEyebrow('right', 0, 10);
      showMouth('mouthFrown');
      setFaceTransform(1, 0.97, 3);   // subtle lean forward
      el.headShell && el.headShell.setAttribute('stroke', '#00ccee');
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(false);
      el.faceContainer && el.faceContainer.classList.add('expression-suspicious');
      el.faceContainer && el.faceContainer.classList.remove('expression-angry','expression-laugh');
    },

    smug() {
      setEyeColor('#00f5ff');
      setPupilSize(9, 9);
      setPupilOffset(5, 2, 5, 2);    // pupils look to side (smug sideways glance)
      rotateEyebrowLines('smug');
      moveEyebrow('left', 0, -4);
      moveEyebrow('right', 0, -8);   // asymmetric — one eyebrow raised higher
      showMouth('mouthSmile');
      setFaceTransform(1, 1, 0);
      el.headShell && el.headShell.setAttribute('stroke', '#00f5ff');
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(false);
      el.faceContainer && el.faceContainer.classList.remove('expression-angry','expression-suspicious','expression-laugh');
    },

    angry() {
      setEyeColor('#ff3333');
      setPupilSize(12, 10);
      setPupilOffset(0, 2, 0, 2);
      rotateEyebrowLines('angry');
      moveEyebrow('left', -5, 12);
      moveEyebrow('right', 5, 12);
      showMouth('mouthFrown');
      setFaceTransform(1.02, 1.02, -3);
      el.headShell && el.headShell.setAttribute('stroke', '#ff3333');
      pulseGlow('#ff3333', 300);
      stopLEDPulse();
      setLEDColor('#ff3333');
      ledPulseTimer = startLEDPulse(true);
      el.faceContainer && el.faceContainer.classList.add('expression-angry');
      el.faceContainer && el.faceContainer.classList.remove('expression-suspicious','expression-laugh');
    },

    laugh() {
      setEyeColor('#00f5ff');
      setPupilSize(4, 4);   // eyes crinkle — small pupils
      // Eyes "crinkle" by squinting (move pupils up behind eyelids)
      setPupilOffset(0, -8, 0, -8);
      rotateEyebrowLines('neutral');
      moveEyebrow('left', 0, -10);
      moveEyebrow('right', 0, -10);
      showMouth('mouthLaugh');
      el.headShell && el.headShell.setAttribute('stroke', '#00f5ff');
      pulseGlow('#00f5ff', 200);
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(true);
      // Bounce animation
      el.faceContainer && el.faceContainer.classList.add('expression-laugh');
      el.faceContainer && el.faceContainer.classList.remove('expression-angry','expression-suspicious');
    },

    talking() {
      setEyeColor('#00f5ff');
      setPupilSize(10, 10);
      setPupilOffset(0, 0, 0, 0);
      rotateEyebrowLines('neutral');
      moveEyebrow('left', 0, 0);
      moveEyebrow('right', 0, 0);
      showMouth('mouthTalkOpen');
      setFaceTransform(1, 1, 0);
      el.headShell && el.headShell.setAttribute('stroke', '#00f5ff');
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(false);
      el.faceContainer && el.faceContainer.classList.remove('expression-angry','expression-suspicious','expression-laugh');
    },

    listening() {
      setEyeColor('#00f5ff');
      setPupilSize(13, 13);  // dilated pupils — attentive
      setPupilOffset(0, -3, 0, -3);
      rotateEyebrowLines('worried');
      moveEyebrow('left', 3, -5);
      moveEyebrow('right', -3, -5);
      showMouth('mouthListen');
      setFaceTransform(1, 1, 0);
      el.headShell && el.headShell.setAttribute('stroke', '#00e8ff');
      stopLEDPulse();
      ledPulseTimer = startLEDPulse(false);
      el.faceContainer && el.faceContainer.classList.remove('expression-angry','expression-suspicious','expression-laugh');
    },
  };

  // ── Set expression (public) ───────────────────────────────────────────────

  function setExpression(name) {
    const fn = expressions[name] || expressions.idle;
    currentExpression = name;
    fn();
  }

  // ── Talking animation ─────────────────────────────────────────────────────

  function startTalkingAnimation() {
    stopTalkingAnimation();
    talkingState = false;
    talkingInterval = setInterval(() => {
      talkingState = !talkingState;
      showMouth(talkingState ? 'mouthTalkOpen' : 'mouthTalkClosed');
    }, 120);
  }

  function stopTalkingAnimation() {
    if (talkingInterval) {
      clearInterval(talkingInterval);
      talkingInterval = null;
    }
    // Return to expression-appropriate mouth state
    const restoreMouth = {
      idle:      'mouthSmile',
      wake:      'mouthIdle',
      suspicious:'mouthFrown',
      smug:      'mouthSmile',
      angry:     'mouthFrown',
      laugh:     'mouthLaugh',
      talking:   'mouthIdle',
      listening: 'mouthListen',
    };
    showMouth(restoreMouth[currentExpression] || 'mouthIdle');
  }

  // ── Idle loop ─────────────────────────────────────────────────────────────
  // Randomly blinks and makes micro-expressions

  const MICRO_EXPRESSIONS = ['idle', 'smug'];
  let microExpTimer = null;

  function startIdleLoop() {
    if (idleLoopId) return;

    let lastTime = performance.now();

    function loop(now) {
      const dt = now - lastTime;
      lastTime = now;

      // Random blink
      if (now - lastBlinkTime > nextBlinkDelay) {
        blinkOnce();
        lastBlinkTime = now;
        nextBlinkDelay = 2500 + Math.random() * 4000;
      }

      // Subtle antenna tip pulse
      if (el.antennaTip) {
        const p = 0.5 + 0.5 * Math.sin(now * 0.0015);
        el.antennaTip.setAttribute('opacity', 0.6 + 0.4 * p);
      }

      if (currentExpression === 'idle' || currentExpression === 'smug') {
        idleLoopId = requestAnimationFrame(loop);
      } else {
        idleLoopId = null;
      }
    }

    idleLoopId = requestAnimationFrame(loop);

    // Occasional micro-expression change (only in idle/smug states)
    microExpTimer = setInterval(() => {
      if (currentExpression === 'idle' || currentExpression === 'smug') {
        const r = Math.random();
        if (r < 0.3) {
          // Brief pupil dart to the side
          const dir = Math.random() > 0.5 ? 1 : -1;
          setPupilOffset(dir * 6, 0, dir * 6, 0);
          setTimeout(() => setPupilOffset(0, 0, 0, 0), 600);
        }
      }
    }, 5000);
  }

  function stopIdleLoop() {
    if (idleLoopId) { cancelAnimationFrame(idleLoopId); idleLoopId = null; }
    if (microExpTimer) { clearInterval(microExpTimer); microExpTimer = null; }
  }

  // ── Public API ────────────────────────────────────────────────────────────

  function init() {
    if (isInitialized) return;
    cacheElements();
    isInitialized = true;

    // Start in idle state
    setExpression('idle');
    startIdleLoop();

    console.log('[RobotFace] UNIT-7 face initialised.');
  }

  return {
    init,
    setExpression(name) {
      stopIdleLoop();
      setExpression(name);
      // Restart idle loop if entering idle/smug
      if (name === 'idle' || name === 'smug') {
        startIdleLoop();
      }
    },
    startTalkingAnimation,
    stopTalkingAnimation,
    blinkOnce,
    pulseGlow,
    get currentExpression() { return currentExpression; },
  };

})();

// Auto-init when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => RobotFace.init());
} else {
  RobotFace.init();
}
