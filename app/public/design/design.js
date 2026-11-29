/* MySenpai — Lamp & Leaf prototype.
   Vanilla JS. Sound is synthesized with WebAudio; no audio files, no libraries. */

const QUESTIONS = [
  {
    prompt: 'What is photosynthesis?',
    topic: 'PHOTOSYNTHESIS',
    hint: 'Think of a leaf as a kitchen. What goes in, and what comes out?',
    chips: ['own food', 'sunlight', 'carbon dioxide', 'water', 'glucose', 'oxygen'],
    sample: 'Photosynthesis is how green plants use sunlight, water and carbon dioxide to make food, and they release oxygen.',
  },
  {
    prompt: 'What is chlorophyll and why is it important?',
    topic: 'CHLOROPHYLL',
    hint: 'It is the green colour inside the leaf. What does that green colour catch?',
    chips: ['green pigment', 'chloroplasts', 'traps sunlight', 'makes food'],
    sample: 'Chlorophyll is the green pigment inside chloroplasts. It traps sunlight so the leaf can make food.',
  },
  {
    prompt: 'What are stomata and why are they important?',
    topic: 'STOMATA',
    hint: 'Think of tiny mouths on the surface of a leaf. What passes through them?',
    chips: ['tiny pores', 'gas exchange', 'CO₂ in', 'O₂ out', 'water vapour'],
    sample: 'Stomata are tiny pores on a leaf. Carbon dioxide goes in, oxygen goes out, and water vapour is released.',
  },
  {
    prompt: 'Why are leaves called the food factory of a plant?',
    topic: 'FOOD FACTORY',
    hint: 'Where is the food made, and where does it go after that?',
    chips: ['leaves make food', 'sunlight + water', 'sends to stems', 'stores some'],
    sample: 'Leaves make food using sunlight, carbon dioxide and water. They send it to stems and roots, and store some of it.',
  },
  {
    prompt: 'How do insectivorous plants get nutrients?',
    topic: 'INSECTIVORES',
    hint: 'These plants still make food. The insects give them something else. What?',
    chips: ['trap insects', 'digest them', 'absorb nitrogen', 'still make food', 'pitcher plant'],
    sample: 'Insectivorous plants trap insects, digest them and absorb nitrogen. They still make food by photosynthesis. A pitcher plant is an example.',
  },
  {
    prompt: 'What is symbiosis? Give an example.',
    topic: 'SYMBIOSIS',
    hint: 'Two living things live together. Is only one helped, or both?',
    chips: ['two organisms', 'both benefit', 'lichen', 'Rhizobium'],
    sample: 'Symbiosis is when two organisms live together and both benefit. Lichen is algae and fungus living together, and Rhizobium lives in legume roots.',
  },
];

const WEEK_LABELS = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const SOUND_KEY = 'mysenpai:prototype:sound';
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const app = $('#app');
const currentCard = $('#currentCard');
const nextCard = $('#nextCard');
const deck = $('#deck');
const micBtn = $('#micBtn');
const nextBtn = $('#nextBtn');
const dockHint = $('#dockHint');
const celebrate = $('#celebrate');
const sheetWrap = $('#sheetWrap');
const sheet = $('#sheet');
const sheetBody = $('#sheetBody');
const toastEl = $('#toast');
const liveStatus = $('#liveStatus');

const state = {
  streak: 3,
  best: 12,
  doneToday: false,
  completed: false,
  idx: 0,
  phase: 'ask',
  landedCards: new Set(),
  sound: readSound(),
  runToken: 0,
  answerText: '',
  animating: false,
  sheetOpen: false,
  lastFocus: null,
  celebrateReturn: 'report',
};

let partialTimer = null;
let finishTimer = null;
let landTimer = null;
let toastTimer = null;
let audioCtx = null;
let hintUtterance = null;
let hintFallbackTimer = null;
let hintStarted = false;
let confettiFrame = null;
let dragging = false;
let dragStartY = 0;
let dragStartTime = 0;
let dragDy = 0;

/* ---------- sound ---------- */

function readSound() {
  try {
    return localStorage.getItem(SOUND_KEY) !== 'off';
  } catch {
    return true;
  }
}

function saveSound() {
  try {
    localStorage.setItem(SOUND_KEY, state.sound ? 'on' : 'off');
  } catch {
    // The prototype still works without storage.
  }
}

function ensureAudio() {
  if (!state.sound) return null;
  try {
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === 'suspended') void audioCtx.resume();
    return audioCtx;
  } catch {
    return null;
  }
}

function tone(freq, duration, { type = 'sine', gain = 0.06, delay = 0, slide = 0 } = {}) {
  const ctx = ensureAudio();
  if (!ctx) return;
  const now = ctx.currentTime + delay;
  const osc = ctx.createOscillator();
  const amp = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, now);
  if (slide) osc.frequency.exponentialRampToValueAtTime(Math.max(40, freq + slide), now + duration);
  amp.gain.setValueAtTime(0.0001, now);
  amp.gain.exponentialRampToValueAtTime(gain, now + 0.012);
  amp.gain.exponentialRampToValueAtTime(0.0001, now + duration);
  osc.connect(amp);
  amp.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + duration + 0.03);
}

function noise(duration = 0.08, gain = 0.03, frequency = 1200) {
  const ctx = ensureAudio();
  if (!ctx) return;
  const length = Math.max(1, Math.floor(ctx.sampleRate * duration));
  const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < length; i += 1) data[i] = Math.random() * 2 - 1;
  const source = ctx.createBufferSource();
  source.buffer = buffer;
  const filter = ctx.createBiquadFilter();
  filter.type = 'bandpass';
  filter.frequency.value = frequency;
  filter.Q.value = 0.8;
  const amp = ctx.createGain();
  amp.gain.setValueAtTime(gain, ctx.currentTime);
  amp.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + duration);
  source.connect(filter);
  filter.connect(amp);
  amp.connect(ctx.destination);
  source.start();
}

function play(name) {
  if (!state.sound) return;
  switch (name) {
    case 'tick':
      tone(520, 0.06, { type: 'triangle', gain: 0.035 });
      break;
    case 'land':
      tone(660, 0.24, { type: 'sine', gain: 0.055 });
      tone(990, 0.32, { type: 'sine', gain: 0.04, delay: 0.1 });
      break;
    case 'swipe':
      noise(0.13, 0.022, 900);
      tone(240, 0.16, { type: 'sine', gain: 0.024, slide: 180 });
      break;
    case 'shutter':
      noise(0.045, 0.05, 2200);
      tone(1900, 0.025, { type: 'square', gain: 0.012 });
      break;
    case 'chime':
      tone(523.25, 0.36, { type: 'sine', gain: 0.045 });
      tone(659.25, 0.42, { type: 'sine', gain: 0.04, delay: 0.11 });
      tone(783.99, 0.5, { type: 'sine', gain: 0.035, delay: 0.22 });
      break;
    case 'streak':
      tone(392, 0.55, { type: 'sine', gain: 0.03 });
      tone(523.25, 0.55, { type: 'sine', gain: 0.026, delay: 0.08 });
      tone(659.25, 0.6, { type: 'sine', gain: 0.022, delay: 0.16 });
      break;
    default:
      break;
  }
}

function vibrate(pattern) {
  try {
    if (typeof navigator.vibrate === 'function') navigator.vibrate(pattern);
  } catch {
    // iOS Safari has no vibration API; the visual is the confirmation.
  }
}

function syncSoundButtons() {
  $$('[data-sound-toggle]').forEach((btn) => {
    btn.setAttribute('aria-pressed', String(state.sound));
    btn.setAttribute('aria-label', state.sound ? 'Turn sound off' : 'Turn sound on');
  });
}

/* ---------- tiny helpers ---------- */

function pad(n) {
  return String(n).padStart(2, '0');
}

function todayIndexMondayFirst() {
  return (new Date().getDay() + 6) % 7;
}

function dateLabel() {
  const now = new Date();
  return now.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' });
}

function shortDateLabel() {
  return new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }).toUpperCase();
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function toast(message) {
  toastEl.textContent = message;
  toastEl.classList.add('is-on');
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toastEl.classList.remove('is-on'), 2200);
}

function syncViewportHeight() {
  const height = Math.round(window.visualViewport?.height || window.innerHeight);
  if (height > 0) {
    document.documentElement.style.setProperty('--app-height', `${height}px`);
  }
}

function showScreen(name) {
  $$('.screen').forEach((screen) => {
    screen.classList.toggle('is-active', screen.dataset.screen === name);
  });
  if (name === 'home') $('.home-scroll').scrollTop = 0;
  if (name === 'report') $('.report-scroll').scrollTop = 0;
}

function weekMarkup(doneToday, compact = false) {
  const today = todayIndexMondayFirst();
  const total = 7;
  return WEEK_LABELS.map((letter, index) => {
    const isToday = index === today;
    let filled = false;
    if (doneToday) {
      const daysBack = today - index;
      filled = daysBack >= 0 && daysBack < state.streak;
    } else {
      const daysBack = today - index;
      filled = daysBack > 0 && daysBack <= state.streak;
    }
    const classes = ['week-day'];
    if (filled) classes.push('is-done');
    if (isToday) classes.push('is-today');
    const icon = filled ? '<svg class="i"><use href="#i-flame"/></svg>' : isToday ? '<span style="font-size:8px">•</span>' : '';
    return `<span class="${classes.join(' ')}"><span>${letter}</span><span class="week-dot" ${compact ? 'aria-hidden="true"' : ''}>${icon}</span></span>`;
  }).join('');
}

/* ---------- home ---------- */

function updateHome() {
  const streakDay = state.streak;
  $('#topStreak').textContent = String(streakDay);
  $('#homeStreak').textContent = String(streakDay);
  $('#homeWeek').innerHTML = weekMarkup(state.doneToday);
  $('#streakStatus').textContent = state.doneToday
    ? 'Today is lit. Rest easy.'
    : 'One answer keeps it lit.';
  const stamp = $('#streakStamp');
  stamp.textContent = state.doneToday ? 'TODAY IS LIT' : 'TODAY COUNTS';
  stamp.classList.toggle('stamp-gold', state.doneToday);
  stamp.classList.toggle('stamp-quiet', !state.doneToday);
  $('.streak-best strong').textContent = String(Math.max(state.best, state.streak));
  $('#streakCard').setAttribute(
    'aria-label',
    `${streakDay} day streak. ${state.doneToday ? "Today's practice is done." : 'One answer keeps the lamp lit.'}`,
  );

  $('#homeDate').textContent = dateLabel();
  const hour = new Date().getHours();
  $('#homeGreeting').textContent = hour >= 5 && hour < 12
    ? 'Good morning'
    : hour >= 12 && hour < 17
      ? 'Good afternoon'
      : hour >= 17 && hour < 22
        ? 'Good evening'
        : 'Hello';

  const done = state.completed;
  const nodes = QUESTIONS.map((_, index) => {
    const classes = ['path-node'];
    if (done) classes.push('is-done');
    else if (index === 0) classes.push('is-current');
    const content = done ? '<svg class="i"><use href="#i-check"/></svg>' : String(index + 1);
    return `<span class="${classes.join(' ')}" ${index === 0 && !done ? 'aria-current="step"' : ''}>${content}</span>`;
  }).join('');
  $('#homePath').innerHTML = nodes;
  $('#homePath').setAttribute(
    'aria-label',
    done ? 'All six questions answered' : 'Question 1 of 6 is current',
  );
  $('#startLabel').textContent = done ? 'Practise again: Question 1 of 6' : 'Start: Question 1 of 6';

  $('#recentTitle').textContent = done ? 'Six questions answered.' : 'Four questions answered.';
  $('#recentScore').innerHTML = done ? '6<span>/6</span>' : '4<span>/6</span>';
  const recentIdeas = done ? QUESTIONS : QUESTIONS.slice(0, 4);
  $('#recentChips').innerHTML = recentIdeas
    .flatMap((idea) => idea.chips.slice(0, 1))
    .map((label) => `<span class="chip is-landed"><svg class="i"><use href="#i-check"/></svg> ${escapeHtml(label)}</span>`)
    .join('');
}

/* ---------- card rendering ---------- */

function cardMarkup(idea, index, preview = false) {
  return `
    <div class="card-top">
      <span class="card-label">QUESTION ${pad(index + 1)}</span>
      <span class="card-topic">${escapeHtml(idea.topic)}</span>
    </div>
    <h1 class="card-prompt">${escapeHtml(idea.prompt)}</h1>
    <p class="card-cue">Say it in your own words. A half answer is still a start.</p>
    <div class="answer-zone" data-zone>
      <div class="answer-idle" data-idle>
        <div class="waveform" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></div>
        <p>Take a breath.</p>
        <small>Tap the mic when you are ready.</small>
      </div>
      <div data-listen hidden>
        <div class="waveform" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></div>
        <p class="live-line is-partial" data-live></p>
      </div>
      <div class="is-thinking" data-thinking hidden>
        <div class="thinking-dots" aria-hidden="true"><span></span><span></span><span></span></div>
        <p>Let me think with you…</p>
      </div>
      <div data-result hidden>
        <span class="card-label">YOUR ANSWER</span>
        <p class="live-line" data-result-text></p>
        <div class="chip-row" data-chips></div>
      </div>
      <span class="landed-stamp" aria-hidden="true">SAID IT</span>
    </div>
    <p class="card-hint-line">
      <svg class="i"><use href="#i-bulb"/></svg>
      ${preview ? 'Next question' : 'Stuck? A nudge is allowed.'}
    </p>`;
}

function renderNextPreview() {
  const nextIndex = state.idx + 1;
  if (nextIndex < QUESTIONS.length) {
    nextCard.innerHTML = cardMarkup(QUESTIONS[nextIndex], nextIndex, true) + `<span class="peek-label">NEXT · QUESTION ${pad(nextIndex + 1)}</span>`;
    nextCard.className = 'question-card next-card';
    nextCard.setAttribute('aria-hidden', 'true');
  } else {
    nextCard.innerHTML = `
      <div class="card-top"><span class="card-label">LAST QUESTION</span><span class="card-topic">THE LAMP</span></div>
      <h1 class="card-prompt">One more question, and the whole chapter is yours.</h1>
      <div class="answer-zone">
        <div class="answer-idle">
          <svg class="i" style="width:44px;height:44px;color:var(--gold-deep)"><use href="#i-spark"/></svg>
          <p>Then the lamp.</p>
          <small>You are closer than you think.</small>
        </div>
      </div>
      <span class="peek-label">FINISH · THE LAMP</span>`;
    nextCard.className = 'question-card next-card';
    nextCard.setAttribute('aria-hidden', 'true');
  }
}

function renderCurrent() {
  state.answerText = '';
  state.phase = 'ask';
  currentCard.innerHTML = cardMarkup(QUESTIONS[state.idx], state.idx);
  currentCard.className = 'question-card';
  currentCard.style.transform = '';
  currentCard.style.opacity = '';
  currentCard.style.zIndex = '';
  currentCard.removeAttribute('aria-hidden');
  deck.classList.remove('is-landed', 'is-swiping');
  renderNextPreview();
  syncReciteChrome();
  setPhase('ask');
  if (liveStatus) liveStatus.textContent = `Question ${state.idx + 1} of ${QUESTIONS.length}. ${QUESTIONS[state.idx].prompt}`;
}

function syncReciteChrome() {
  $('#questionNum').textContent = String(state.idx + 1);
  $('#reciteLanded').textContent = `${state.landedCards.size} answered`;
  $('#reciteRail').innerHTML = QUESTIONS.map((_, index) => {
    const done = state.landedCards.has(index) || index < state.idx;
    const current = index === state.idx;
    return `<span class="${done ? 'is-done' : current ? 'is-current' : ''}"></span>`;
  }).join('');
  const isLast = state.idx === QUESTIONS.length - 1;
  nextBtn.classList.toggle('is-visible', state.phase === 'landed');
  nextBtn.disabled = state.phase !== 'landed';
  nextBtn.setAttribute('aria-hidden', String(state.phase !== 'landed'));
  nextBtn.querySelector('span').textContent = isLast ? 'Swipe up to finish' : 'Swipe up for the next question';
}

function setPhase(phase) {
  state.phase = phase;
  const zone = $('[data-zone]', currentCard);
  const idle = $('[data-idle]', currentCard);
  const listen = $('[data-listen]', currentCard);
  const thinking = $('[data-thinking]', currentCard);
  const result = $('[data-result]', currentCard);

  currentCard.classList.toggle('is-listening', phase === 'listening');
  zone.classList.toggle('is-thinking', phase === 'thinking');
  zone.classList.toggle('is-complete', phase === 'landed');
  idle.hidden = phase !== 'ask';
  listen.hidden = phase !== 'listening';
  thinking.hidden = phase !== 'thinking';
  result.hidden = phase !== 'landed';

  micBtn.classList.toggle('is-listening', phase === 'listening');
  micBtn.classList.toggle('is-disabled', phase === 'thinking' || phase === 'landed');
  micBtn.disabled = phase === 'thinking' || phase === 'landed';
  micBtn.setAttribute(
    'aria-label',
    phase === 'listening' ? 'Finish my answer' : phase === 'landed' ? 'Answer recorded' : 'Tap to answer',
  );
  deck.classList.toggle('is-landed', phase === 'landed');
  nextBtn.classList.toggle('is-visible', phase === 'landed');
  nextBtn.disabled = phase !== 'landed';
  nextBtn.setAttribute('aria-hidden', String(phase !== 'landed'));

  const isLast = state.idx === QUESTIONS.length - 1;
  if (phase === 'ask') dockHint.textContent = 'Tap the mic and say what you remember.';
  else if (phase === 'listening') dockHint.textContent = 'Listening — tap again when you are done.';
  else if (phase === 'thinking') dockHint.textContent = 'Let me think with you…';
  else dockHint.textContent = isLast ? 'Swipe up to finish the chapter.' : 'Swipe up, or tap Next, for a new card.';
  if (phase === 'landed') nextBtn.querySelector('span').textContent = isLast ? 'Swipe up to finish' : 'Swipe up for the next question';
}

/* ---------- answer simulation ---------- */

function clearReciteTimers() {
  window.clearInterval(partialTimer);
  window.clearTimeout(finishTimer);
  window.clearTimeout(landTimer);
  partialTimer = null;
  finishTimer = null;
  landTimer = null;
}

function startListening() {
  if (state.phase !== 'ask') return;
  ensureAudio();
  play('tick');
  state.answerText = QUESTIONS[state.idx].sample;
  setPhase('listening');
  const token = state.runToken;
  const words = QUESTIONS[state.idx].sample.split(' ');
  const live = $('[data-live]', currentCard);
  let index = 0;
  live.textContent = '';
  partialTimer = window.setInterval(() => {
    if (token !== state.runToken || state.phase !== 'listening') return;
    index += 1;
    live.textContent = words.slice(0, Math.min(index, words.length)).join(' ');
    if (index >= words.length) {
      window.clearInterval(partialTimer);
      partialTimer = null;
    }
  }, 55);
  finishTimer = window.setTimeout(() => finishListening(), 2500);
}

function finishListening() {
  if (state.phase !== 'listening') return;
  window.clearInterval(partialTimer);
  partialTimer = null;
  window.clearTimeout(finishTimer);
  finishTimer = null;
  const live = $('[data-live]', currentCard);
  if (live) live.textContent = state.answerText;
  setPhase('thinking');
  const token = state.runToken;
  landTimer = window.setTimeout(() => {
    if (token === state.runToken && state.phase === 'thinking') landCard();
  }, 720);
}

function landCard() {
  state.landedCards.add(state.idx);
  setPhase('landed');
  const resultText = $('[data-result-text]', currentCard);
  if (resultText) resultText.textContent = `“${state.answerText}”`;
  const chips = $('[data-chips]', currentCard);
  if (chips) {
    chips.innerHTML = QUESTIONS[state.idx].chips
      .map((label) => `<span class="chip is-landed"><svg class="i"><use href="#i-check"/></svg> ${escapeHtml(label)}</span>`)
      .join('');
  }
  syncReciteChrome();
  play('land');
  vibrate(10);
  if (liveStatus) liveStatus.textContent = `Answered. ${state.answerText}`;
}

function advanceCard() {
  if (state.animating) return;
  if (state.phase !== 'landed') {
    toast('Finish this answer first — one more sentence.');
    currentCard.classList.remove('is-nudging');
    void currentCard.offsetWidth;
    currentCard.classList.add('is-nudging');
    vibrate(8);
    return;
  }
  if (state.idx >= QUESTIONS.length - 1) {
    completeChapter();
    return;
  }

  state.animating = true;
  state.runToken += 1;
  clearReciteTimers();
  play('swipe');
  deck.classList.add('is-swiping');
  currentCard.style.transition = 'transform .42s cubic-bezier(.22,1,.36,1), opacity .3s';
  currentCard.style.transform = 'translateY(-118%) rotate(-2.4deg)';
  currentCard.style.opacity = '0';
  nextCard.style.transition = 'transform .42s cubic-bezier(.22,1,.36,1), opacity .2s';
  nextCard.style.transform = 'translateY(0) scale(1)';
  nextCard.style.opacity = '1';
  nextCard.style.zIndex = '3';

  window.setTimeout(() => {
    state.idx += 1;
    const oldNext = nextCard.innerHTML;
    currentCard.innerHTML = oldNext;
    currentCard.querySelector('.peek-label')?.remove();
    currentCard.className = 'question-card';
    currentCard.style.transition = '';
    currentCard.style.transform = '';
    currentCard.style.opacity = '';
    currentCard.style.zIndex = '';
    currentCard.removeAttribute('aria-hidden');
    currentCard.classList.remove('is-nudging');
    state.phase = 'ask';
    state.answerText = '';
    renderNextPreview();
    nextCard.style.transition = '';
    nextCard.style.transform = '';
    nextCard.style.opacity = '';
    nextCard.style.zIndex = '';
    syncReciteChrome();
    setPhase('ask');
    if (liveStatus) liveStatus.textContent = `Question ${state.idx + 1} of ${QUESTIONS.length}. ${QUESTIONS[state.idx].prompt}`;
    deck.classList.remove('is-swiping');
    state.animating = false;
  }, 430);
}

/* ---------- completion ---------- */

function completeChapter() {
  state.completed = true;
  if (!state.doneToday) {
    state.streak += 1;
    state.doneToday = true;
  }
  state.landedCards = new Set(QUESTIONS.map((_, index) => index));
  clearReciteTimers();
  updateHome();
  renderReport();
  showCelebration(false);
}

function showCelebration(replay) {
  stopHintSpeech();
  if (!replay) {
    const day = $('.celebrate-streak strong', celebrate);
    if (day) day.textContent = `Day ${state.streak}`;
    const copy = $('.celebrate-streak small', celebrate);
    if (copy) copy.textContent = 'You showed up. That is the streak.';
  }
  state.celebrateReturn = 'report';
  state.lastFocus = document.activeElement;
  toastEl.classList.remove('is-on');
  celebrate.hidden = false;
  celebrate.classList.remove('is-on');
  void celebrate.offsetWidth;
  celebrate.classList.add('is-on');
  app.setAttribute('inert', '');
  play('shutter');
  window.setTimeout(() => play('chime'), 240);
  window.setTimeout(() => play('streak'), 480);
  vibrate([12, 40, 18]);
  launchConfetti();
  window.setTimeout(() => $('#toReport').focus(), 420);
}

function hideCelebration() {
  celebrate.classList.remove('is-on');
  celebrate.hidden = true;
  app.removeAttribute('inert');
  stopConfetti();
  if (state.lastFocus && typeof state.lastFocus.focus === 'function') {
    try { state.lastFocus.focus({ preventScroll: true }); } catch { /* noop */ }
  }
}

/* ---------- confetti ---------- */

function launchConfetti() {
  if (reduceMotion) return;
  const canvas = $('#confetti');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const width = window.innerWidth;
  const height = window.innerHeight;
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const colors = ['#e0a63c', '#b64a35', '#1f5c4d', '#f3ebdc', '#fff3cf'];
  const particles = Array.from({ length: 64 }, (_, index) => {
    const fromLeft = index % 2 === 0;
    return {
      x: fromLeft ? width * 0.14 : width * 0.86,
      y: height * 0.82 + Math.random() * 40,
      vx: (fromLeft ? 1 : -1) * (2.2 + Math.random() * 4.6),
      vy: -(7 + Math.random() * 6),
      size: 4 + Math.random() * 5,
      color: colors[index % colors.length],
      rotation: Math.random() * Math.PI,
      spin: (Math.random() - 0.5) * 0.3,
      time: 0,
    };
  });

  const start = performance.now();
  function frame(now) {
    const elapsed = now - start;
    ctx.clearRect(0, 0, width, height);
    for (const particle of particles) {
      particle.time += 1;
      particle.vy += 0.22;
      particle.vx *= 0.995;
      particle.x += particle.vx;
      particle.y += particle.vy;
      particle.rotation += particle.spin;
      ctx.save();
      ctx.translate(particle.x, particle.y);
      ctx.rotate(particle.rotation);
      ctx.globalAlpha = Math.max(0, 1 - elapsed / 1600);
      ctx.fillStyle = particle.color;
      ctx.fillRect(-particle.size / 2, -particle.size / 4, particle.size, particle.size * 0.55);
      ctx.restore();
    }
    if (elapsed < 1650) {
      confettiFrame = requestAnimationFrame(frame);
    } else {
      stopConfetti();
    }
  }
  stopConfetti();
  confettiFrame = requestAnimationFrame(frame);
}

function stopConfetti() {
  if (confettiFrame) cancelAnimationFrame(confettiFrame);
  confettiFrame = null;
  const canvas = $('#confetti');
  if (canvas) {
    const ctx = canvas.getContext('2d');
    if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
  }
}

/* ---------- sheets ---------- */

function openSheet(html, afterOpen) {
  state.lastFocus = document.activeElement;
  state.sheetOpen = true;
  sheetBody.innerHTML = html;
  sheetWrap.hidden = false;
  app.setAttribute('inert', '');
  window.setTimeout(() => {
    const focusTarget = sheetBody.querySelector('textarea, input, button, [tabindex]');
    if (focusTarget) focusTarget.focus({ preventScroll: true });
    else sheet.focus({ preventScroll: true });
  }, 40);
  if (typeof afterOpen === 'function') afterOpen();
}

function closeSheet() {
  stopHintSpeech();
  if (!state.sheetOpen) return;
  state.sheetOpen = false;
  sheetWrap.hidden = true;
  sheetBody.innerHTML = '';
  app.removeAttribute('inert');
  if (state.lastFocus && typeof state.lastFocus.focus === 'function') {
    try { state.lastFocus.focus({ preventScroll: true }); } catch { /* noop */ }
  }
}

function canSpeakHints() {
  return state.sound && 'speechSynthesis' in window && typeof window.SpeechSynthesisUtterance === 'function';
}

function stopHintSpeech() {
  window.clearTimeout(hintFallbackTimer);
  hintFallbackTimer = null;
  try {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  } catch {
    // Speech is optional; the words are always available.
  }
  hintUtterance = null;
  hintStarted = false;
  $('.hint-wave')?.classList.remove('is-speaking');
}

function showHintWordsFallback() {
  const details = $('.hint-words');
  if (details) details.open = true;
  const strong = $('.hint-voice-copy strong');
  if (strong) strong.textContent = 'Voice unavailable';
  const small = $('.hint-voice-copy small');
  if (small) small.textContent = 'Here are the words instead.';
  const stamp = $('.sheet-kicker .stamp');
  if (stamp) stamp.textContent = 'WORDS';
  const note = $('.hint-audio-note');
  if (note) note.textContent = 'Read it once, then say the answer in your own words.';
  $('.hint-wave')?.classList.remove('is-speaking');
}

function speakHint() {
  if (!canSpeakHints()) return false;
  stopHintSpeech();
  const hint = QUESTIONS[state.idx].hint;
  const utterance = new SpeechSynthesisUtterance(hint);
  utterance.lang = 'en-IN';
  utterance.rate = 0.92;
  utterance.pitch = 1;
  const voices = window.speechSynthesis.getVoices();
  const preferred = voices.find((voice) => /^en-IN/i.test(voice.lang))
    || voices.find((voice) => /^en/i.test(voice.lang));
  if (preferred) utterance.voice = preferred;
  utterance.onstart = () => {
    hintStarted = true;
    window.clearTimeout(hintFallbackTimer);
    hintFallbackTimer = null;
    $('.hint-wave')?.classList.add('is-speaking');
  };
  utterance.onend = () => {
    $('.hint-wave')?.classList.remove('is-speaking');
    if (!hintStarted) showHintWordsFallback();
  };
  utterance.onerror = () => {
    $('.hint-wave')?.classList.remove('is-speaking');
    showHintWordsFallback();
  };
  hintUtterance = utterance;
  window.speechSynthesis.speak(utterance);
  hintFallbackTimer = window.setTimeout(() => {
    if (hintUtterance === utterance && !hintStarted) {
      showHintWordsFallback();
    }
  }, 850);
  return true;
}

function openHintSheet() {
  if (state.phase === 'listening' || state.phase === 'thinking') {
    toast('Finish this answer first, then open the nudge.');
    return;
  }
  const question = QUESTIONS[state.idx];
  const canSpeak = canSpeakHints();
  openSheet(`
    <div class="sheet-kicker"><span class="card-label">A SMALL NUDGE</span><span class="stamp">${canSpeak ? 'SPOKEN' : 'WORDS'}</span></div>
    <h2 class="sheet-title" id="sheetTitle">A nudge, out loud.</h2>
    <p class="sheet-copy">${canSpeak
      ? 'Senpai will say it once. You do not need to read anything.'
      : 'Sound is off, so here are the words. You can turn sound on in the header.'}</p>
    <div class="hint-voice">
      <div class="hint-voice-top">
        <button class="hint-play" id="playHint" type="button" aria-label="${canSpeak ? 'Play the hint' : 'Hint is text only'}">
          <svg class="i"><use href="${canSpeak ? '#i-play' : '#i-bulb'}"/></svg>
        </button>
        <div class="hint-voice-copy">
          <strong>${canSpeak ? 'Listen once' : 'Read it slowly'}</strong>
          <small>${canSpeak ? 'Play it again if you need.' : 'The words are open below.'}</small>
        </div>
      </div>
      <div class="hint-wave" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
      <details class="hint-words" ${canSpeak ? '' : 'open'}>
        <summary>Show the words</summary>
        <p>${escapeHtml(question.hint)}</p>
      </details>
      <p class="hint-audio-note">${canSpeak
        ? 'One sentence. Then say the answer in your own words.'
        : 'Turn sound on in the header to hear Senpai next time.'}</p>
    </div>
    <p class="sheet-copy">Using a hint does not lower your streak or your progress.</p>
    <div class="sheet-actions">
      <button class="btn btn-quiet" id="playHintAgain" type="button" ${canSpeak ? '' : 'disabled'}>Play again</button>
      <button class="btn btn-primary" data-close-sheet type="button">Got it</button>
    </div>
  `, () => {
    $('#playHint')?.addEventListener('click', speakHint);
    $('#playHintAgain')?.addEventListener('click', speakHint);
    if (canSpeak) speakHint();
  });
}

function openTypeSheet() {
  if (state.phase === 'listening' || state.phase === 'thinking') {
    toast('Finish this answer first.');
    return;
  }
  const idea = QUESTIONS[state.idx];
  openSheet(`
    <div class="sheet-kicker"><span class="card-label">TYPE IT INSTEAD</span><span class="stamp">SAME ANSWER</span></div>
    <h2 class="sheet-title" id="sheetTitle">Say it your way.</h2>
    <p class="sheet-copy">Spelling and accent do not matter. The answer does.</p>
    <label class="field">
      <span>Your answer</span>
      <textarea id="typedAnswer" spellcheck="false">${escapeHtml(idea.sample)}</textarea>
    </label>
    <button class="btn btn-primary btn-block" id="sendTyped" type="button">Send answer <svg class="i"><use href="#i-arrow"/></svg></button>
    <p class="fine-print" style="text-align:center;margin-top:8px">A sample is filled in so you can see the flow. Type over it.</p>
  `, () => {
    const textarea = $('#typedAnswer');
    const send = $('#sendTyped');
    if (send) {
      send.addEventListener('click', () => {
        const value = textarea?.value.trim();
        if (!value) {
          toast('Write one sentence first.');
          return;
        }
        closeSheet();
        state.answerText = value;
        setPhase('thinking');
        const token = state.runToken;
        window.setTimeout(() => {
          if (token === state.runToken && state.phase === 'thinking') landCard();
        }, 720);
      });
    }
  });
}

function openStreakSheet() {
  const remaining = Math.max(0, 7 - state.streak);
  const chip = state.doneToday
    ? `<span class="chip is-landed"><svg class="i"><use href="#i-check"/></svg> today is lit</span>`
    : `<span class="chip">today is waiting</span>`;
  openSheet(`
    <div class="sheet-kicker"><span class="card-label">YOUR LAMP</span><span class="stamp stamp-gold">${state.streak} DAY${state.streak === 1 ? '' : 'S'}</span></div>
    <h2 class="sheet-title" id="sheetTitle">The lamp, not the number.</h2>
    <p class="sheet-copy">A streak is a record of showing up, not a debt. One answer keeps the lamp lit — and rest days are built in.</p>
    <div class="week-grid" aria-label="This week's practice">${weekMarkup(state.doneToday, true)}</div>
    <div class="chip-row" style="margin-top:10px">${chip}<span class="chip"><svg class="i"><use href="#i-leaf"/></svg> rest days are free</span></div>
    <div class="streak-rules">
      <p><strong>${remaining === 0 ? 'Seven days. Take the win.' : `${remaining} more day${remaining === 1 ? '' : 's'} to seven.`}</strong></p>
      <p>There is no paid freeze, no countdown, and no “lost streak” message. A missed day starts a fresh page; your chapter progress stays exactly where you left it.</p>
    </div>
    <button class="btn btn-primary btn-block" data-close-sheet type="button">Close</button>
  `);
}

function openEndSheet() {
  openSheet(`
    <div class="sheet-kicker"><span class="card-label">LEAVE RECITATION</span><span class="stamp">NO PENALTY</span></div>
    <h2 class="sheet-title" id="sheetTitle">Leave this card?</h2>
    <p class="sheet-copy">The points you landed are saved. You can pick this chapter up later — there is no timer and nothing to lose.</p>
    <div class="sheet-actions">
      <button class="btn btn-quiet" data-close-sheet type="button">Keep going</button>
      <button class="btn btn-primary" id="leaveRecite" type="button">Leave</button>
    </div>
  `, () => {
    $('#leaveRecite')?.addEventListener('click', () => {
      closeSheet();
      state.runToken += 1;
      clearReciteTimers();
      updateHome();
      showScreen('home');
      toast('Saved. Pick it up whenever you like.');
    });
  });
}

function openAvatarSheet() {
  openSheet(`
    <div class="sheet-kicker"><span class="card-label">PROTOTYPE CONTROLS</span><span class="stamp">DEMO</span></div>
    <h2 class="sheet-title" id="sheetTitle">Aryan · Class 7</h2>
    <p class="sheet-copy">This is the Lamp &amp; Leaf design prototype, not the live app. Use it to feel the streak, the card deck, and the paparazzi.</p>
    <button class="btn btn-quiet btn-block" id="sheetSound" type="button">Sound: ${state.sound ? 'on' : 'off'}</button>
    <button class="btn btn-quiet btn-block" id="sheetReset" type="button" style="margin-top:8px">Reset the demo</button>
    <a class="btn btn-ghost btn-block" href="/" style="margin-top:8px">Open the live app</a>
    <button class="btn btn-ghost btn-block" data-close-sheet type="button">Close</button>
  `, () => {
    $('#sheetSound')?.addEventListener('click', () => {
      state.sound = !state.sound;
      saveSound();
      syncSoundButtons();
      if (!state.sound) stopHintSpeech();
      if (state.sound) play('tick');
      const button = $('#sheetSound');
      if (button) button.textContent = `Sound: ${state.sound ? 'on' : 'off'}`;
    });
    $('#sheetReset')?.addEventListener('click', () => {
      closeSheet();
      resetDemo();
    });
  });
}

/* ---------- report ---------- */

function renderReport() {
  const doneCount = state.completed ? 6 : 4;
  const headline = $('#reportHeadline');
  headline.innerHTML = doneCount === 6
    ? 'All six questions.<br /><em>Your own words.</em>'
    : 'Four questions.<br /><em>One more to grow.</em>';
  $('#reportStreakDay').textContent = `Day ${state.streak}`;
  $('#reportStreakCopy').textContent = state.doneToday
    ? 'Your lamp is lit. Come back tomorrow.'
    : 'One answer keeps the lamp lit.';
  $('#reportLandedCount').textContent = `${doneCount} OF 6`;
  const chips = QUESTIONS.slice(0, doneCount).flatMap((idea) => idea.chips).slice(0, 9);
  $('#reportLandedChips').innerHTML = chips
    .map((label) => `<span class="chip is-landed"><svg class="i"><use href="#i-check"/></svg> ${escapeHtml(label)}</span>`)
    .join('');
  $('#reportQuote').textContent = `“${QUESTIONS[0].sample}”`;
  $('#nextStepTitle').textContent = doneCount === 6 ? 'Keep the lamp warm.' : 'One more question: stomata.';
  $('#nextStepCopy').textContent = doneCount === 6
    ? 'Come back tomorrow for one question. Three minutes is enough — no catch-up needed.'
    : 'You answered four. Stomata is the next question — a tiny door on a leaf.';
  $('#practiseAgain').innerHTML = doneCount === 6
    ? 'Practise one question <svg class="i"><use href="#i-arrow"/></svg>'
    : 'Practise question 5 <svg class="i"><use href="#i-arrow"/></svg>';

  $('#reportAccordion').innerHTML = QUESTIONS.map((idea, index) => {
    const done = index < doneCount;
    return `
      <div class="accordion-item ${done ? 'is-done' : ''} ${index === doneCount ? 'is-open' : ''}">
        <button class="accordion-btn" type="button" aria-expanded="${index === doneCount}">
          <span class="accordion-num">${done ? '<svg class="i" style="width:12px;height:12px"><use href="#i-check"/></svg>' : index + 1}</span>
          <span class="accordion-title">${escapeHtml(idea.prompt)}</span>
          <span class="accordion-mark">+</span>
        </button>
        <div class="accordion-body">
          <p>${done ? `“${escapeHtml(idea.sample)}”` : `Still waiting: ${escapeHtml(idea.chips.slice(0, 3).join(', '))}.`}</p>
        </div>
      </div>`;
  }).join('');

  $('#reportDate').textContent = shortDateLabel();
  const replayButton = $('#replayCelebration');
  if (replayButton) replayButton.hidden = !state.completed;
}

/* ---------- reset ---------- */

function resetDemo() {
  state.streak = 3;
  state.doneToday = false;
  state.completed = false;
  state.idx = 0;
  state.phase = 'ask';
  state.landedCards = new Set();
  state.runToken += 1;
  clearReciteTimers();
  hideCelebration();
  updateHome();
  showScreen('login');
  toast('Demo reset. Try it again.');
}

/* ---------- interaction ---------- */

function startRecite() {
  stopHintSpeech();
  state.idx = 0;
  state.phase = 'ask';
  state.landedCards = new Set();
  state.runToken += 1;
  clearReciteTimers();
  updateHome();
  renderCurrent();
  showScreen('recite');
  ensureAudio();
}

function nudgeCard() {
  toast('Finish this answer first — one more sentence.');
  currentCard.classList.remove('is-nudging');
  void currentCard.offsetWidth;
  currentCard.classList.add('is-nudging');
  vibrate(8);
}

micBtn?.addEventListener('click', () => {
  if (state.phase === 'ask') startListening();
  else if (state.phase === 'listening') finishListening();
});

nextBtn?.addEventListener('click', advanceCard);
$('#hintBtn')?.addEventListener('click', openHintSheet);
$('#typeBtn')?.addEventListener('click', openTypeSheet);
$('#reciteClose')?.addEventListener('click', openEndSheet);
$('#startRecite')?.addEventListener('click', startRecite);

$('#loginForm')?.addEventListener('submit', (event) => {
  event.preventDefault();
  ensureAudio();
  updateHome();
  showScreen('home');
  toast('Welcome back, Aryan.');
});

$('#demoLogin')?.addEventListener('click', () => {
  ensureAudio();
  play('tick');
  updateHome();
  showScreen('home');
});

$('#streakChip')?.addEventListener('click', openStreakSheet);
$('#streakCard')?.addEventListener('click', openStreakSheet);
$('#avatarBtn')?.addEventListener('click', openAvatarSheet);
$('#openReport')?.addEventListener('click', () => { renderReport(); showScreen('report'); });
$('#resetDemo')?.addEventListener('click', resetDemo);

$('#reportBack')?.addEventListener('click', () => showScreen('home'));
$('#practiseAgain')?.addEventListener('click', startRecite);
$('#replayCelebration')?.addEventListener('click', () => showCelebration(true));

$('#toReport')?.addEventListener('click', () => {
  hideCelebration();
  renderReport();
  showScreen('report');
  $('#reportBack')?.focus({ preventScroll: true });
});
$('#celebrateHome')?.addEventListener('click', () => {
  hideCelebration();
  updateHome();
  showScreen('home');
  $('#startRecite')?.focus({ preventScroll: true });
});
$('#celebrateClose')?.addEventListener('click', () => {
  hideCelebration();
  renderReport();
  showScreen('report');
  $('#reportBack')?.focus({ preventScroll: true });
});

$$('[data-sound-toggle]').forEach((btn) => {
  btn.addEventListener('click', () => {
    state.sound = !state.sound;
    saveSound();
    syncSoundButtons();
    if (!state.sound) stopHintSpeech();
    if (state.sound) play('tick');
    toast(state.sound ? 'Sound on.' : 'Sound off. The visual celebration still plays.');
  });
});

$('#reportAccordion')?.addEventListener('click', (event) => {
  const button = event.target.closest('.accordion-btn');
  if (!button) return;
  const item = button.closest('.accordion-item');
  const open = item?.classList.toggle('is-open');
  button.setAttribute('aria-expanded', String(Boolean(open)));
});

document.addEventListener('click', (event) => {
  if (event.target.closest('[data-close-sheet]')) closeSheet();
});

sheetWrap?.addEventListener('click', (event) => {
  if (event.target === sheetWrap || event.target.classList.contains('sheet-backdrop')) closeSheet();
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    if (state.sheetOpen) { closeSheet(); return; }
    if (!celebrate.hidden) { hideCelebration(); renderReport(); showScreen('report'); return; }
  }
  if (event.key === 'ArrowUp' && $('.screen-recite').classList.contains('is-active') && !state.sheetOpen && celebrate.hidden) {
    event.preventDefault();
    advanceCard();
  }
});

/* swipe / drag */
deck?.addEventListener('pointerdown', (event) => {
  if (event.target.closest('button, a, textarea, input')) return;
  dragging = true;
  dragStartY = event.clientY;
  dragStartTime = performance.now();
  dragDy = 0;
  currentCard.style.transition = 'none';
  try { deck.setPointerCapture(event.pointerId); } catch { /* noop */ }
});

deck?.addEventListener('pointermove', (event) => {
  if (!dragging) return;
  let dy = event.clientY - dragStartY;
  dragDy = dy;
  if (dy > 0) dy *= 0.22;
  if (state.phase === 'landed') {
    currentCard.style.transform = `translateY(${dy}px) rotate(${dy / 45}deg)`;
    currentCard.style.opacity = String(Math.max(0.45, 1 + dy / 420));
  } else {
    currentCard.style.transform = `translateY(${dy * 0.16}px)`;
  }
});

function endDrag(event) {
  if (!dragging) return;
  dragging = false;
  try { deck.releasePointerCapture(event.pointerId); } catch { /* noop */ }
  const elapsed = Math.max(1, performance.now() - dragStartTime);
  const velocity = dragDy / elapsed;
  currentCard.style.transition = '';
  if (state.phase === 'landed' && (dragDy < -56 || velocity < -0.45)) {
    currentCard.style.transform = '';
    currentCard.style.opacity = '';
    advanceCard();
    return;
  }
  currentCard.style.transform = '';
  currentCard.style.opacity = '';
  if (state.phase !== 'landed' && dragDy < -44) nudgeCard();
}

deck?.addEventListener('pointerup', endDrag);
deck?.addEventListener('pointercancel', endDrag);

/* init */
function init() {
  syncViewportHeight();
  syncSoundButtons();
  updateHome();
  renderReport();
  state.runToken += 1;
  renderCurrent();
  showScreen('login');
  $('#homeDate').textContent = dateLabel();
}

syncViewportHeight();
window.addEventListener('resize', syncViewportHeight);
window.addEventListener('orientationchange', () => window.setTimeout(syncViewportHeight, 120));
if (window.visualViewport) {
  window.visualViewport.addEventListener('resize', syncViewportHeight);
  window.visualViewport.addEventListener('scroll', syncViewportHeight);
}

init();

// Prototype-only hook for QA and screenshots. Not used by the UI.
window.__lamp = { state, showCelebration, completeChapter, startRecite, renderReport, updateHome };
