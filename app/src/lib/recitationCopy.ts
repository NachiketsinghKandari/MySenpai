/**
 * Learner-facing chrome for the recitation (practice) and reading screens.
 *
 * The question and answer text never live here: those come from the chapter
 * API already written in the chapter's language. Explanatory sentences in
 * this frame are translated, but visible control labels (Start practice,
 * Listening, End session, Next question…) stay in English in every
 * language — the same buttons read identically whatever was picked.
 * Unknown languages fall back to English.
 *
 * Senpai is the tutor and reads as female: Hindi uses feminine verb forms and
 * Marathi uses the natural feminine forms (बोलते आहे, ऐकते आहे).
 */

export interface RecitationCopy {
  // Setup screen
  teacherName: string;
  assignedBy: (teacher: string) => string;
  practiceChapter: string;
  letsPractiseBefore: string;
  letsPractiseAfter: string;
  questionsCount: (count: number) => string;
  voiceFirst: string;
  noTimer: string;
  startCardTitle: (count: number) => string;
  startCardBody: (tutor: string) => string;
  startPractice: string;
  continuingSession: string;
  micPermission: string;

  // Live chrome
  questionOf: (current: number, total: number) => string;
  endSession: string;
  statusSpeaking: string;
  statusListening: string;
  statusThinking: string;
  statusReady: string;
  startSpeakingAria: string;
  interruptAndSpeakAria: string;
  speakingHint: string;
  openingMic: string;
  listeningSpeakNaturally: string;
  speakingTalkOver: string;
  tapToAnswer: string;
  pauseWhenDone: string;
  pauseSession: string;
  resumeSession: string;
  sessionPausedTitle: string;
  sessionPausedBody: string;
  typeBelowHint: string;
  thinkingWithYou: string;
  typeInsteadLabel: string;
  answerPlaceholder: string;
  answerMattersNote: string;
  sendAnswer: string;
  typeInstead: string;
  hideTyping: string;
  micUnsupportedNote: string;
  autoListenNote: (tutor: string) => string;
  conversationLabel: string;
  conversationSoFar: string;
  savedToSession: string;
  firstQuestionWaiting: string;
  conversationEmpty: (tutor: string) => string;

  // Side cards
  yourTutor: string;
  tutorBlurb: string;
  providerDeepgram: string;
  providerSarvamBoth: string;
  providerSarvamVoice: string;
  providerBrowser: string;
  noExamVoice: string;
  noExamVoiceBody: string;

  // Answer reveal
  revealAria: string;
  keyPoints: string;
  pointsSaid: (landed: number, total: number) => string;
  pointStateCorrect: string;
  pointStateNear: string;
  pointStateWrong: string;

  // Readback
  readbackAria: string;
  readbackHeading: string;
  readbackLead: string;
  readbackMicUnsupported: string;
  readbackStart: string;
  readbackEveryWord: string;
  readbackMissed: (count: number) => string;
  readbackMatched: (matched: number, total: number) => string;
  readbackTypedLabel: string;
  readbackTypedPlaceholder: string;
  readbackSayAgain: string;
  readbackStartOver: string;
  readbackUseVoice: string;
  readbackTypeInstead: string;
  saving: string;
  finish: string;
  nextQuestion: string;
  muteSound: string;
  unmuteSound: string;

  // Held completion card (D13/D22)
  completeKicker: string;
  completeAllLine: string;
  completePartialLine: (complete: number, total: number) => string;
  completeStatComplete: string;
  completeStatRemaining: string;
  completeSeeSummary: string;
  completeBackHome: string;
  completePartialKicker: string;
  statusChecking: string;
  hearAgain: string;
  startQuestion: (count: number) => string;

  // Reading (Learn) page
  learnQuestionNumber: (number: number) => string;
  hearAnswer: string;
  preparing: string;
  stopReading: string;
  hearAnswerAria: (number: number) => string;
  stopReadingAria: (number: number) => string;
  preparingAria: (number: number) => string;
  learnNoAnswer: string;
  learnReadyTitle: string;
  learnReadyBody: string;
  learnPracticeCta: string;
  learnEmptyTitle: string;
  learnEmptyBody: string;
  learnAsideTitle: string;
  learnAsideBody: (tutor: string) => string;
  learnAsideLanguage: (language: string) => string;
  learnAssigned: (title: string) => string;
  listenChapter: string;
  stopListening: string;
  noTextbookText: string;
  learnVoiceCannotPlay: string;
  learnVoiceCouldNotPlay: string;
  learnVoiceStopped: string;
  answerHindi: string;
  answerMarathi: string;
  answerEnglish: string;
  answerHinglish: string;

  // Navigation, errors and the end-of-practice modal
  notices: {
    chapterNotFound: string;
    chapterNotReady: string;
    backHome: string;
    topbarTagline: string;
    trySoundAgain: string;
    dismissVoice: string;
    voiceHolding: string;
    voiceCouldNotOpen: string;
    voiceDidNotStart: string;
    voiceCouldNotPlay: string;
    voiceBlocked: string;
    browserCannotPlay: string;
    voiceUnavailable: (tutor: string) => string;
    micSecure: string;
    micPaused: string;
    micDenied: string;
    micNoPrompt: string;
    sttUnsupported: string;
    micBlocked: string;
    sttStopped: string;
    micCouldNotStart: string;
    fixOneAnswer: string;
    speechProviderTrouble: string;
    somethingWentWrong: string;
    voiceConnectionFailed: string;
    voiceConnectionTrouble: string;
    voiceConnectionClosed: string;
    sessionCouldNotStart: string;
    endPracticeTitle: string;
    endPracticeBody: string;
    keepGoing: string;
    endAndSummary: string;
    summarySaved: string;
  };
}

const en: RecitationCopy = {
  teacherName: "Meera ma'am",
  assignedBy: (teacher) => `Assigned by ${teacher}`,
  practiceChapter: 'Practice chapter',
  letsPractiseBefore: "Let's practise ",
  letsPractiseAfter: '.',
  questionsCount: (count) => `${count} questions`,
  voiceFirst: 'Voice-first',
  noTimer: 'No timer',
  startCardTitle: (count) => `${count} questions, one conversation.`,
  startCardBody: (tutor) =>
    `${tutor} will ask one question at a time, listen, and help you finish the answer. You can talk over her at any point, or type instead.`,
  startPractice: 'Start practice',
  continuingSession: 'Continuing your open session.',
  micPermission: 'Your browser may ask for microphone permission.',

  questionOf: (current, total) => `Question ${current} of ${total}`,
  endSession: 'End session',
  statusSpeaking: 'Speaking',
  statusListening: 'Listening',
  statusThinking: 'Thinking',
  statusReady: 'Ready',
  startSpeakingAria: 'Start speaking',
  interruptAndSpeakAria: 'Interrupt and speak',
  speakingHint: 'Start speaking any time and I will stop.',
  openingMic: 'Opening the mic…',
  listeningSpeakNaturally: 'Listening — speak naturally',
  speakingTalkOver: 'Speaking — talk over me any time',
  tapToAnswer: 'Tap to answer',
  pauseWhenDone: 'Pause when you finish. The question stays open until you do.',
  pauseSession: 'Pause session',
  resumeSession: 'Resume session',
  sessionPausedTitle: 'Paused',
  sessionPausedBody: 'The session is held. Nothing is graded while you are away.',
  typeBelowHint: 'You can also type below if the mic is not available.',
  thinkingWithYou: 'Let me think with you…',
  typeInsteadLabel: 'Type your answer instead',
  answerPlaceholder: 'Say what you remember, in your own words…',
  answerMattersNote: 'The answer matters, not spelling or accent.',
  sendAnswer: 'Send answer',
  typeInstead: 'Type instead',
  hideTyping: 'Hide typing',
  micUnsupportedNote:
    'This browser does not support live speech recognition. Typing is always available.',
  autoListenNote: (tutor) =>
    `${tutor} never talks over you. Start speaking at any time and she will stop.`,
  conversationLabel: 'Conversation',
  conversationSoFar: 'Conversation so far',
  savedToSession: 'Saved to this session',
  firstQuestionWaiting: 'Your first question is waiting',
  conversationEmpty: (tutor) =>
    `${tutor}'s greeting and your answers will appear here.`,

  yourTutor: 'Your tutor',
  tutorBlurb: 'Patient, curious, and on your side.',
  providerDeepgram: 'Deepgram is listening. Sarvam is speaking.',
  providerSarvamBoth: 'Sarvam is listening and speaking.',
  providerSarvamVoice: 'Sarvam voice is connected.',
  providerBrowser: 'Browser voice is active for this session.',
  noExamVoice: 'No exam voice here',
  noExamVoiceBody:
    'You can stop, pause, or say “I don’t know” without losing the session.',

  revealAria: 'The answer Senpai read',
  keyPoints: 'Key points',
  pointsSaid: (landed, total) => `${landed} of ${total} points said exactly`,
  pointStateCorrect: 'exact',
  pointStateNear: 'needs exact words',
  pointStateWrong: 'wrong',

  readbackAria: 'Now you say it',
  readbackHeading: 'Now you say it.',
  readbackLead:
    'Read the answer back to me, out loud, at your own pace. Each word you say turns ink; a word you skip gets a mark.',
  readbackMicUnsupported:
    'Your browser cannot hear you here. Type the answer instead.',
  readbackStart: 'Start reading when you are ready.',
  readbackEveryWord: 'Every word matched.',
  readbackMissed: (count) => `${count} ${count === 1 ? 'word' : 'words'} missed.`,
  readbackMatched: (matched, total) => `${matched} of ${total} words matched.`,
  readbackTypedLabel: 'Type what you said instead',
  readbackTypedPlaceholder: 'Type the answer as you said it…',
  readbackSayAgain: 'Say it again',
  readbackStartOver: 'Start over',
  readbackUseVoice: 'Use my voice',
  readbackTypeInstead: 'Type instead',
  saving: 'Saving…',
  finish: 'Finish',
  nextQuestion: 'Next question',
  muteSound: 'Mute the chime',
  unmuteSound: 'Turn the chime back on',
  completeKicker: 'Chapter complete',
  completeAllLine: 'Every answer came out in order.',
  completePartialLine: (complete, total) =>
    `${complete} of ${total} answers came out in order.`,
  completeStatComplete: 'Complete',
  completeStatRemaining: 'Need another pass',
  completeSeeSummary: 'See my summary',
  completeBackHome: 'Back to home',
  completePartialKicker: 'Your summary',
  statusChecking: 'Checking your answer',
  hearAgain: 'Hear it again',
  startQuestion: (count) => `Start: Question 1 of ${count}`,

  learnQuestionNumber: (number) => `Question ${number}`,
  hearAnswer: 'Hear the answer',
  preparing: 'Preparing…',
  stopReading: 'Stop',
  hearAnswerAria: (number) => `Hear the answer to question ${number}`,
  stopReadingAria: (number) => `Stop reading the answer to question ${number}`,
  preparingAria: (number) => `Cancel preparing the answer to question ${number}`,
  learnNoAnswer: 'No model answer is saved for this question yet.',
  learnReadyTitle: 'Ready to say them?',
  learnReadyBody: 'Practice asks the same questions, one at a time.',
  learnPracticeCta: 'Practice these questions',
  learnEmptyTitle: 'No questions in this chapter yet',
  learnEmptyBody: 'When the chapter has questions, their answers will appear here.',
  learnAsideTitle: 'Read it, then say it',
  learnAsideBody: (tutor) =>
    `Read one answer. Cover it and say it in your own words. ${tutor} does not mark anything on this page.`,
  learnAsideLanguage: (language) =>
    `Answers are in ${language}. Practice asks the same questions in ${language}.`,
  learnAssigned: (title) => `Assigned: ${title}`,
  listenChapter: 'Listen to the chapter',
  stopListening: 'Stop listening',
  noTextbookText: 'This chapter has no textbook text to listen to yet.',
  learnVoiceCannotPlay: 'This browser cannot play audio.',
  learnVoiceCouldNotPlay: 'Could not play the answer. Try again.',
  learnVoiceStopped: 'The answer stopped playing. Try again.',
  answerHindi: 'Hindi',
  answerMarathi: 'Marathi',
  answerEnglish: 'English',
  answerHinglish: 'Hinglish',

  notices: {
    chapterNotFound: 'Chapter not found.',
    chapterNotReady: 'That chapter is not ready',
    backHome: 'Back home',
    topbarTagline: 'practice with you',
    trySoundAgain: 'Try sound again',
    dismissVoice: 'Dismiss voice message',
    voiceHolding:
      'The browser is still holding the audio. Check the site sound settings, or type your answer.',
    voiceCouldNotOpen:
      'Your browser could not open the audio player. Reload the page, or type your answer.',
    voiceDidNotStart:
      "Senpai's voice did not start. Her words are on screen — you can type your answer, or tap the mic to speak.",
    voiceCouldNotPlay:
      "Senpai's voice could not play. You can still read the question and type your answer.",
    voiceBlocked:
      "Your browser blocked Senpai's voice. Tap the page to allow sound, or type your answer.",
    browserCannotPlay:
      "This browser cannot play Senpai's voice. You can still read the question and type every answer.",
    voiceUnavailable: (tutor) =>
      `${tutor}'s voice is unavailable, so your browser voice is reading the question.`,
    micSecure:
      'Voice needs a secure connection. Open this page over https:// (or on localhost), or type your answer.',
    micPaused: 'The mic paused while the device switched. It resumes on its own.',
    micDenied: 'Mic access was not granted. You can still type your answer.',
    micNoPrompt: 'No microphone permission was shown. Tap the mic to try again.',
    sttUnsupported:
      'This browser does not support live speech recognition. Type your answer instead.',
    micBlocked: 'The mic was blocked. Type your answer instead.',
    sttStopped:
      'Live speech recognition stopped in this browser. Type your answer, or reload to retry voice.',
    micCouldNotStart: 'The mic could not start. Type your answer instead.',
    fixOneAnswer: 'Let’s fix one answer. Read the correction and try again.',
    speechProviderTrouble:
      'The speech provider had trouble. You can type your answer, or use the browser mic.',
    somethingWentWrong: 'Something went wrong. Type your answer or try again.',
    voiceConnectionFailed:
      'The voice connection failed. Type your answer or reload.',
    voiceConnectionTrouble:
      'The voice connection had trouble. You can still type your answers.',
    voiceConnectionClosed:
      'The voice connection closed. Try sound again to reconnect.',
    sessionCouldNotStart: 'Could not start the session.',
    endPracticeTitle: 'End this practice?',
    endPracticeBody:
      'We will save the answers you gave and show you a short summary. You can continue the chapter another time.',
    keepGoing: 'Keep going',
    endAndSummary: 'End and see my summary',
    summarySaved: 'Saved. Opening your summary…',
  },
};

const hi: RecitationCopy = {
  teacherName: 'मीरा मैम',
  assignedBy: (teacher) => `${teacher} ने दिया`,
  practiceChapter: 'अभ्यास अध्याय',
  letsPractiseBefore: 'आओ, अभ्यास करें — ',
  letsPractiseAfter: '।',
  questionsCount: (count) => `${count} सवाल`,
  voiceFirst: 'पहले बोलो',
  noTimer: 'कोई टाइमर नहीं',
  startCardTitle: (count) => `${count} सवाल, एक बातचीत।`,
  startCardBody: (tutor) =>
    `${tutor} एक-एक सवाल पूछेगी, सुनेगी और जवाब पूरा करने में मदद करेगी। तुम कभी भी उसकी बात के बीच बोल सकते हो, या टाइप कर सकते हो।`,
  startPractice: 'अभ्यास शुरू करो',
  continuingSession: 'तुम्हारा चालू सत्र जारी है।',
  micPermission: 'ब्राउज़र माइक की अनुमति माँग सकता है।',

  questionOf: (current, total) => `सवाल ${current} / ${total}`,
  endSession: 'सत्र खत्म करो',
  statusSpeaking: 'बोल रही है',
  statusListening: 'सुन रही है',
  statusThinking: 'सोच रही है',
  statusReady: 'तैयार',
  startSpeakingAria: 'बोलना शुरू करो',
  interruptAndSpeakAria: 'रोको और बोलो',
  speakingHint: 'जब चाहो बोलना शुरू करो, मैं रुक जाऊँगी।',
  openingMic: 'माइक खुल रहा है…',
  listeningSpeakNaturally: 'सुन रही हूँ — आराम से बोलो',
  speakingTalkOver: 'बोल रही हूँ — बीच में बोल सकते हो',
  tapToAnswer: 'जवाब देने के लिए दबाओ',
  pauseWhenDone: 'पूरा होने पर रुक जाओ। जब तक तुम नहीं रुकते, सवाल खुला रहता है।',
  pauseSession: 'सत्र रोकें',
  resumeSession: 'सत्र फिर शुरू करें',
  sessionPausedTitle: 'रुका हुआ',
  sessionPausedBody: 'सत्र रुका है। आपके दूर रहने पर कुछ भी जाँचा नहीं जाएगा।',
  typeBelowHint: 'अगर माइक नहीं चल रहा, तो नीचे टाइप भी कर सकते हो।',
  thinkingWithYou: 'ज़रा साथ में सोचूँ…',
  typeInsteadLabel: 'अपना जवाब टाइप करो',
  answerPlaceholder: 'तुम्हें जो याद है, अपने शब्दों में लिखो…',
  answerMattersNote: 'जवाब मायने रखता है, स्पेलिंग या लहजा नहीं।',
  sendAnswer: 'जवाब भेजो',
  typeInstead: 'टाइप करो',
  hideTyping: 'टाइपिंग छिपाओ',
  micUnsupportedNote:
    'इस ब्राउज़र में आवाज़ से पहचान नहीं है। टाइप हमेशा उपलब्ध है।',
  autoListenNote: (tutor) =>
    `${tutor} तुम्हारी बात कभी नहीं काटती। जब चाहो बोलना शुरू करो, वह रुक जाएगी।`,
  conversationLabel: 'बातचीत',
  conversationSoFar: 'अब तक की बातचीत',
  savedToSession: 'इस सत्र में सेव है',
  firstQuestionWaiting: 'तुम्हारा पहला सवाल तैयार है',
  conversationEmpty: (tutor) =>
    `${tutor} का अभिवादन और तुम्हारे जवाब यहाँ दिखेंगे।`,

  yourTutor: 'तुम्हारी शिक्षिका',
  tutorBlurb: 'धैर्यवान, जिज्ञासु, और तुम्हारे साथ।',
  providerDeepgram: 'Deepgram सुन रहा है। Sarvam बोल रहा है।',
  providerSarvamBoth: 'Sarvam सुन और बोल रहा है।',
  providerSarvamVoice: 'Sarvam की आवाज़ जुड़ी है।',
  providerBrowser: 'इस सत्र में ब्राउज़र की आवाज़ चल रही है।',
  noExamVoice: 'यहाँ परीक्षक की आवाज़ नहीं',
  noExamVoiceBody:
    'तुम रुक सकते हो, ठहर सकते हो, या “मुझे नहीं पता” कह सकते हो — सत्र चलता रहेगा।',

  revealAria: 'वह जवाब जो तारा ने पढ़ा',
  keyPoints: 'मुख्य बातें',
  pointsSaid: (landed, total) => `${total} में से ${landed} बातें पक्की`,
  pointStateCorrect: 'सही',
  pointStateNear: 'ठीक शब्द चाहिए',
  pointStateWrong: 'गलत',

  readbackAria: 'अब तुम बोलो',
  readbackHeading: 'अब तुम बोलो।',
  readbackLead:
    'जवाब मुझे ज़ोर से पढ़कर सुनाओ, अपनी गति से। जो शब्द बोलोगे वे काला हो जाएँगे; जो छूटेगा उस पर निशान लगेगा।',
  readbackMicUnsupported:
    'यह ब्राउज़र तुम्हारी आवाज़ नहीं सुन सकता। जवाब टाइप करो।',
  readbackStart: 'तैयार हो तो पढ़ना शुरू करो।',
  readbackEveryWord: 'हर शब्द मिल गया।',
  readbackMissed: (count) =>
    count === 1 ? `${count} शब्द छूटा।` : `${count} शब्द छूटे।`,
  readbackMatched: (matched, total) => `${total} में से ${matched} शब्द मिले।`,
  readbackTypedLabel: 'तुमने जो बोला, वह टाइप करो',
  readbackTypedPlaceholder: 'जवाब वैसे ही लिखो जैसे बोला…',
  readbackSayAgain: 'फिर बोलो',
  readbackStartOver: 'फिर से करो',
  readbackUseVoice: 'आवाज़ से बोलो',
  readbackTypeInstead: 'टाइप करो',
  saving: 'सेव हो रहा है…',
  finish: 'खत्म करो',
  nextQuestion: 'अगला सवाल',
  muteSound: 'ध्वनि बंद करें',
  unmuteSound: 'ध्वनि चालू करें',
  completeKicker: 'अध्याय पूरा',
  completeAllLine: 'हर जवाब सही क्रम में आया।',
  completePartialLine: (complete, total) =>
    `${total} में से ${complete} जवाब सही क्रम में आए।`,
  completeStatComplete: 'पूरे',
  completeStatRemaining: 'एक और बार',
  completeSeeSummary: 'मेरा सारांश देखें',
  completeBackHome: 'घर वापस',
  completePartialKicker: 'आपका सारांश',
  statusChecking: 'आपके जवाब की जाँच हो रही है',
  hearAgain: 'फिर से सुनो',
  startQuestion: (count) => `शुरू करो: सवाल 1 / ${count}`,

  learnQuestionNumber: (number) => `सवाल ${number}`,
  hearAnswer: 'जवाब सुनो',
  preparing: 'तैयार हो रहा है…',
  stopReading: 'रोको',
  hearAnswerAria: (number) => `सवाल ${number} का जवाब सुनो`,
  stopReadingAria: (number) => `सवाल ${number} का जवाब पढ़ना रोको`,
  preparingAria: (number) => `सवाल ${number} का जवाब तैयार होना रोको`,
  learnNoAnswer: 'इस सवाल का आदर्श जवाब अभी सेव नहीं है।',
  learnReadyTitle: 'इन्हें बोलने के लिए तैयार हो?',
  learnReadyBody: 'अभ्यास में यही सवाल एक-एक करके पूछे जाएँगे।',
  learnPracticeCta: 'इन सवालों का अभ्यास करो',
  learnEmptyTitle: 'इस अध्याय में अभी सवाल नहीं हैं',
  learnEmptyBody: 'जब अध्याय में सवाल होंगे, उनके जवाब यहाँ दिखेंगे।',
  learnAsideTitle: 'पढ़ो, फिर बोलो',
  learnAsideBody: (tutor) =>
    `एक जवाब पढ़ो। उसे ढक कर अपने शब्दों में बोलो। ${tutor} इस पेज पर कुछ नहीं जाँचती।`,
  learnAsideLanguage: (language) =>
    `जवाब ${language} में हैं। अभ्यास में वही सवाल ${language} में पूछे जाएँगे।`,
  learnAssigned: (title) => `दिया गया: ${title}`,
  listenChapter: 'पूरा अध्याय सुनें',
  stopListening: 'सुनना बंद करें',
  noTextbookText: 'इस अध्याय में सुनने के लिए अभी पाठ का पाठ्य नहीं है।',
  learnVoiceCannotPlay: 'यह ब्राउज़र आवाज़ नहीं चला सकता।',
  learnVoiceCouldNotPlay: 'जवाब नहीं चला। फिर कोशिश करो।',
  learnVoiceStopped: 'जवाब चलना रुक गया। फिर कोशिश करो।',
  answerHindi: 'हिन्दी',
  answerMarathi: 'मराठी',
  answerEnglish: 'अंग्रेज़ी',
  answerHinglish: 'हिंग्लिश',

  notices: {
    chapterNotFound: 'अध्याय नहीं मिला।',
    chapterNotReady: 'यह अध्याय तैयार नहीं है',
    backHome: 'घर वापस',
    topbarTagline: 'तुम्हारे साथ अभ्यास',
    trySoundAgain: 'आवाज़ फिर आज़माओ',
    dismissVoice: 'आवाज़ संदेश हटाओ',
    voiceHolding:
      'ब्राउज़र अभी आवाज़ रोक रहा है। साइट की आवाज़ सेटिंग देखो, या जवाब टाइप करो।',
    voiceCouldNotOpen:
      'ब्राउज़र आवाज़ का प्लेयर नहीं खोल सका। पेज रीलोड करो, या जवाब टाइप करो।',
    voiceDidNotStart:
      'तारा की आवाज़ शुरू नहीं हुई। उसके शब्द स्क्रीन पर हैं — तुम जवाब टाइप कर सकते हो, या माइक दबाकर बोल सकते हो।',
    voiceCouldNotPlay:
      'तारा की आवाज़ नहीं चली। तुम सवाल पढ़कर जवाब टाइप कर सकते हो।',
    voiceBlocked:
      'ब्राउज़र ने तारा की आवाज़ रोक दी। पेज दबाकर आवाज़ की अनुमति दो, या जवाब टाइप करो।',
    browserCannotPlay:
      'यह ब्राउज़र तारा की आवाज़ नहीं चला सकता। तुम सवाल पढ़कर हर जवाब टाइप कर सकते हो।',
    voiceUnavailable: (tutor) =>
      `${tutor} की आवाज़ उपलब्ध नहीं है, इसलिए ब्राउज़र की आवाज़ सवाल पढ़ रही है।`,
    micSecure:
      'आवाज़ के लिए सुरक्षित कनेक्शन चाहिए। यह पेज https:// पर खोलो (या localhost पर), या जवाब टाइप करो।',
    micPaused: 'डिवाइस बदलते समय माइक रुका; वह खुद फिर चालू हो जाएगा।',
    micDenied: 'माइक की अनुमति नहीं मिली। तुम अभी भी जवाब टाइप कर सकते हो।',
    micNoPrompt: 'माइक की अनुमति का संदेश नहीं दिखा। माइक दबाकर फिर कोशिश करो।',
    sttUnsupported: 'इस ब्राउज़र में आवाज़ से पहचान नहीं है। जवाब टाइप करो।',
    micBlocked: 'माइक रुक गया। जवाब टाइप करो।',
    sttStopped:
      'आवाज़ से पहचान रुक गई। जवाब टाइप करो, या रीलोड करके फिर कोशिश करो।',
    micCouldNotStart: 'माइक शुरू नहीं हुआ। जवाब टाइप करो।',
    fixOneAnswer: 'एक जवाब सुधारते हैं। सुधार पढ़ो और फिर कोशिश करो।',
    speechProviderTrouble:
      'आवाज़ सेवा में दिक्कत आई। तुम जवाब टाइप कर सकते हो, या ब्राउज़र माइक इस्तेमाल कर सकते हो।',
    somethingWentWrong: 'कुछ गड़बड़ हुई। जवाब टाइप करो या फिर कोशिश करो।',
    voiceConnectionFailed: 'आवाज़ का कनेक्शन नहीं बना। जवाब टाइप करो या रीलोड करो।',
    voiceConnectionTrouble:
      'आवाज़ के कनेक्शन में दिक्कत आई। तुम अभी भी जवाब टाइप कर सकते हो।',
    voiceConnectionClosed:
      'आवाज़ का कनेक्शन बंद हो गया। फिर से जोड़ने के लिए आवाज़ फिर से चलाओ।',
    sessionCouldNotStart: 'सत्र शुरू नहीं हो सका।',
    endPracticeTitle: 'यह अभ्यास खत्म करें?',
    endPracticeBody:
      'तुम्हारे दिए जवाब सेव होंगे और छोटा सारांश दिखेगा। अध्याय तुम बाद में फिर कर सकते हो।',
    keepGoing: 'चलते रहो',
    endAndSummary: 'खत्म करो और सारांश देखो',
    summarySaved: 'सेव हो गया। सारांश खुल रहा है…',
  },
};

const mr: RecitationCopy = {
  teacherName: 'मीरा मॅडम',
  assignedBy: (teacher) => `${teacher} यांनी दिले`,
  practiceChapter: 'सरावाचा धडा',
  letsPractiseBefore: 'चला, सराव करू — ',
  letsPractiseAfter: '.',
  questionsCount: (count) => `${count} प्रश्न`,
  voiceFirst: 'आधी बोला',
  noTimer: 'वेळेची मर्यादा नाही',
  startCardTitle: (count) => `${count} प्रश्न, एक संवाद.`,
  startCardBody: (tutor) =>
    `${tutor} एका वेळी एक प्रश्न विचारेल, ऐकेल आणि उत्तर पूर्ण करायला मदत करेल. तुम्ही कधीही तिच्या बोलण्यात बोलू शकता, किंवा टाइप करू शकता.`,
  startPractice: 'सराव सुरू करा',
  continuingSession: 'तुमचे चालू सत्र सुरू आहे.',
  micPermission: 'ब्राउझर माइकची परवानगी विचारेल.',

  questionOf: (current, total) => `प्रश्न ${current} / ${total}`,
  endSession: 'सत्र संपवा',
  statusSpeaking: 'बोलते आहे',
  statusListening: 'ऐकते आहे',
  statusThinking: 'विचार करते आहे',
  statusReady: 'तयार',
  startSpeakingAria: 'बोलायला सुरुवात करा',
  interruptAndSpeakAria: 'थांबवा आणि बोला',
  speakingHint: 'कधीही बोलायला सुरुवात करा, मी थांबते.',
  openingMic: 'माइक उघडत आहे…',
  listeningSpeakNaturally: 'ऐकते आहे — मोकळेपणे बोला',
  speakingTalkOver: 'बोलते आहे — मधे बोलू शकता',
  tapToAnswer: 'उत्तर द्यायला टॅप करा',
  pauseWhenDone: 'झाले की थांबा. तुम्ही थांबेपर्यंत प्रश्न खुला राहतो.',
  pauseSession: 'सत्र थांबवा',
  resumeSession: 'सत्र पुन्हा सुरू करा',
  sessionPausedTitle: 'थांबवले',
  sessionPausedBody: 'सत्र थांबवले आहे. तुम्ही दूर असताना काहीही तपासले जाणार नाही.',
  typeBelowHint: 'माइक नसेल तर खाली टाइपही करू शकता.',
  thinkingWithYou: 'थोडं सोबत विचार करते…',
  typeInsteadLabel: 'तुमचं उत्तर टाइप करा',
  answerPlaceholder: 'तुम्हाला जे आठवतं ते तुमच्या शब्दांत लिहा…',
  answerMattersNote: 'उत्तर महत्त्वाचं, स्पेलिंग किंवा उच्चार नाही.',
  sendAnswer: 'उत्तर पाठवा',
  typeInstead: 'टाइप करा',
  hideTyping: 'टाइपिंग लपवा',
  micUnsupportedNote:
    'या ब्राउझरमध्ये आवाज ओळख नाही. टाइप करणं नेहमी उपलब्ध आहे.',
  autoListenNote: (tutor) =>
    `${tutor} तुमचं बोलणं कधीच खंडत नाही. कधीही बोलायला सुरुवात करा, ती थांबेल.`,
  conversationLabel: 'संवाद',
  conversationSoFar: 'आतापर्यंतचा संवाद',
  savedToSession: 'या सत्रात सेव्ह आहे',
  firstQuestionWaiting: 'तुमचा पहिला प्रश्न तयार आहे',
  conversationEmpty: (tutor) =>
    `${tutor}चं अभिवादन आणि तुमची उत्तरं इथे दिसतील.`,

  yourTutor: 'तुमच्या शिक्षिका',
  tutorBlurb: 'संयमी, जिज्ञासू आणि तुमच्या पाठीशी.',
  providerDeepgram: 'Deepgram ऐकत आहे. Sarvam बोलत आहे.',
  providerSarvamBoth: 'Sarvam ऐकत आणि बोलत आहे.',
  providerSarvamVoice: 'Sarvam चा आवाज जोडला आहे.',
  providerBrowser: 'या सत्रात ब्राउझरचा आवाज सुरू आहे.',
  noExamVoice: 'इथे परीक्षकाचा आवाज नाही',
  noExamVoiceBody:
    'तुम्ही थांबू शकता, विश्रांती घेऊ शकता, किंवा “मला माहीत नाही” म्हणू शकता — सत्र वाया जात नाही.',

  revealAria: 'ताराने वाचलेलं उत्तर',
  keyPoints: 'महत्त्वाचे मुद्दे',
  pointsSaid: (landed, total) => `${total} पैकी ${landed} मुद्दे पक्के`,
  pointStateCorrect: 'बरोबर',
  pointStateNear: 'नेमके शब्द हवेत',
  pointStateWrong: 'चूक',

  readbackAria: 'आता तुम्ही बोला',
  readbackHeading: 'आता तुम्ही बोला.',
  readbackLead:
    'उत्तर मला मोठ्याने वाचून दाखवा, तुमच्या वेगाने. तुम्ही बोललेला शब्द काळा होईल; सुटलेल्या शब्दाला खूण बसेल.',
  readbackMicUnsupported:
    'हा ब्राउझर तुमचा आवाज ऐकू शकत नाही. उत्तर टाइप करा.',
  readbackStart: 'तयार असाल तर वाचायला सुरुवात करा.',
  readbackEveryWord: 'प्रत्येक शब्द जुळला.',
  readbackMissed: (count) =>
    count === 1 ? `${count} शब्द सुटला.` : `${count} शब्द सुटले.`,
  readbackMatched: (matched, total) => `${total} पैकी ${matched} शब्द जुळले.`,
  readbackTypedLabel: 'तुम्ही जे बोललात ते टाइप करा',
  readbackTypedPlaceholder: 'उत्तर जसं बोललात तसं लिहा…',
  readbackSayAgain: 'पुन्हा बोला',
  readbackStartOver: 'पुन्हा सुरू करा',
  readbackUseVoice: 'आवाज वापरा',
  readbackTypeInstead: 'टाइप करा',
  saving: 'सेव्ह होत आहे…',
  finish: 'संपवा',
  nextQuestion: 'पुढचा प्रश्न',
  muteSound: 'आवाज बंद करा',
  unmuteSound: 'आवाज सुरू करा',
  completeKicker: 'प्रकरण पूर्ण',
  completeAllLine: 'प्रत्येक उत्तर क्रमाने आले.',
  completePartialLine: (complete, total) =>
    `${total} पैकी ${complete} उत्तरे क्रमाने आली.`,
  completeStatComplete: 'पूर्ण',
  completeStatRemaining: 'अजून एक फेरी',
  completeSeeSummary: 'माझा सारांश पहा',
  completeBackHome: 'मुख्यपृष्ठ',
  completePartialKicker: 'तुमचा सारांश',
  statusChecking: 'तुमच्या उत्तराची तपासणी होत आहे',
  hearAgain: 'पुन्हा ऐका',
  startQuestion: (count) => `सुरू करा: प्रश्न 1 / ${count}`,

  learnQuestionNumber: (number) => `प्रश्न ${number}`,
  hearAnswer: 'उत्तर ऐका',
  preparing: 'तयार होत आहे…',
  stopReading: 'थांबा',
  hearAnswerAria: (number) => `प्रश्न ${number} चं उत्तर ऐका`,
  stopReadingAria: (number) => `प्रश्न ${number} चं उत्तर वाचणं थांबवा`,
  preparingAria: (number) => `प्रश्न ${number} चं उत्तर तयार होणं थांबवा`,
  learnNoAnswer: 'या प्रश्नाचं आदर्श उत्तर अजून सेव्ह नाही.',
  learnReadyTitle: 'हे बोलायला तयार आहात?',
  learnReadyBody: 'सरावात हेच प्रश्न एका वेळी एक विचारले जातील.',
  learnPracticeCta: 'या प्रश्नांचा सराव करा',
  learnEmptyTitle: 'या धड्यात अजून प्रश्न नाहीत',
  learnEmptyBody: 'धड्यात प्रश्न आले की त्यांची उत्तरं इथे दिसतील.',
  learnAsideTitle: 'वाचा, मग बोला',
  learnAsideBody: (tutor) =>
    `एक उत्तर वाचा. ते झाकून तुमच्या शब्दांत बोला. ${tutor} या पानावर काहीही तपासत नाही.`,
  learnAsideLanguage: (language) =>
    `उत्तरे ${language} मध्ये आहेत. सरावात तेच प्रश्न ${language} मध्ये विचारले जातील.`,
  learnAssigned: (title) => `दिलेले: ${title}`,
  listenChapter: 'संपूर्ण धडा ऐका',
  stopListening: 'ऐकणे थांबवा',
  noTextbookText: 'या धड्यात ऐकण्यासाठी अद्याप पाठ्यपुस्तकाचा मजकूर नाही.',
  learnVoiceCannotPlay: 'हा ब्राउझर आवाज चालवू शकत नाही.',
  learnVoiceCouldNotPlay: 'उत्तर चालले नाही. पुन्हा प्रयत्न करा.',
  learnVoiceStopped: 'उत्तर चालणे थांबले. पुन्हा प्रयत्न करा.',
  answerHindi: 'हिंदी',
  answerMarathi: 'मराठी',
  answerEnglish: 'इंग्रजी',
  answerHinglish: 'हिंग्लिश',

  notices: {
    chapterNotFound: 'धडा सापडला नाही.',
    chapterNotReady: 'हा धडा तयार नाही',
    backHome: 'मुख्यपृष्ठावर',
    topbarTagline: 'तुमच्यासोबत सराव',
    trySoundAgain: 'आवाज पुन्हा वापरून पहा',
    dismissVoice: 'आवाज संदेश बंद करा',
    voiceHolding:
      'ब्राउझर अजून आवाज रोखत आहे. साइटची आवाज सेटिंग पहा, किंवा उत्तर टाइप करा.',
    voiceCouldNotOpen:
      'ब्राउझरला आवाजाचा प्लेअर उघडता आला नाही. पान रीलोड करा, किंवा उत्तर टाइप करा.',
    voiceDidNotStart:
      'ताराचा आवाज सुरू झाला नाही. तिचे शब्द स्क्रीनवर आहेत — तुम्ही उत्तर टाइप करू शकता, किंवा माइक दाबून बोलू शकता.',
    voiceCouldNotPlay:
      'ताराचा आवाज चालला नाही. तुम्ही प्रश्न वाचून उत्तर टाइप करू शकता.',
    voiceBlocked:
      'ब्राउझरने ताराचा आवाज रोखला. पान दाबून आवाजाला परवानगी द्या, किंवा उत्तर टाइप करा.',
    browserCannotPlay:
      'हा ब्राउझर ताराचा आवाज चालवू शकत नाही. तुम्ही प्रश्न वाचून प्रत्येक उत्तर टाइप करू शकता.',
    voiceUnavailable: (tutor) =>
      `${tutor}चा आवाज उपलब्ध नाही, म्हणून ब्राउझरचा आवाज प्रश्न वाचत आहे.`,
    micSecure:
      'आवाजासाठी सुरक्षित कनेक्शन लागते. हे पान https:// वर उघडा (किंवा localhost वर), किंवा उत्तर टाइप करा.',
    micPaused: 'डिव्हाइस बदलताना माइक थांबला; तो आपोआप पुन्हा सुरू होईल.',
    micDenied: 'माइकची परवानगी मिळाली नाही. तुम्ही तरीही उत्तर टाइप करू शकता.',
    micNoPrompt: 'माइकच्या परवानगीचा संदेश दिसला नाही. माइक दाबून पुन्हा प्रयत्न करा.',
    sttUnsupported: 'या ब्राउझरमध्ये आवाज ओळख नाही. उत्तर टाइप करा.',
    micBlocked: 'माइक थांबला. उत्तर टाइप करा.',
    sttStopped:
      'आवाज ओळख थांबली. उत्तर टाइप करा, किंवा रीलोड करून पुन्हा प्रयत्न करा.',
    micCouldNotStart: 'माइक सुरू झाला नाही. उत्तर टाइप करा.',
    fixOneAnswer: 'एक उत्तर दुरुस्त करूया. दुरुस्ती वाचा आणि पुन्हा प्रयत्न करा.',
    speechProviderTrouble:
      'आवाज सेवेत अडचण आली. तुम्ही उत्तर टाइप करू शकता, किंवा ब्राउझर माइक वापरू शकता.',
    somethingWentWrong: 'काहीतरी चुकले. उत्तर टाइप करा किंवा पुन्हा प्रयत्न करा.',
    voiceConnectionFailed: 'आवाजाचे कनेक्शन झाले नाही. उत्तर टाइप करा किंवा रीलोड करा.',
    voiceConnectionTrouble:
      'आवाजाच्या कनेक्शनमध्ये अडचण आली. तुम्ही तरीही उत्तरे टाइप करू शकता.',
    voiceConnectionClosed:
      'आवाजाचे कनेक्शन बंद झाले. पुन्हा जोडण्यासाठी आवाज पुन्हा चालू करा.',
    sessionCouldNotStart: 'सत्र सुरू झाले नाही.',
    endPracticeTitle: 'हा सराव संपवायचा?',
    endPracticeBody:
      'तुम्ही दिलेली उत्तरे सेव्ह होतील आणि छोटा सारांश दिसेल. धडा तुम्ही नंतर पुन्हा करू शकता.',
    keepGoing: 'चालू ठेवा',
    endAndSummary: 'संपवा आणि सारांश पहा',
    summarySaved: 'सेव्ह झाले. सारांश उघडत आहे…',
  },
};

const copies: Record<'en' | 'hi' | 'mr', RecitationCopy> = { en, hi, mr };

/**
 * Copy for one chapter's answer language. Anything unmapped reads in
 * English. Visible control labels are pinned to the English wording in
 * every language (see header): switching language changes the sentences,
 * never the buttons.
 */
export function recitationCopy(language: string): RecitationCopy {
  const base = language === 'hi' ? copies.hi : language === 'mr' ? copies.mr : copies.en;
  if (base === copies.en) return base;
  const en = copies.en;
  return {
    ...base,
    startPractice: en.startPractice,
    endSession: en.endSession,
    statusSpeaking: en.statusSpeaking,
    statusListening: en.statusListening,
    statusThinking: en.statusThinking,
    statusReady: en.statusReady,
    statusChecking: en.statusChecking,
    openingMic: en.openingMic,
    thinkingWithYou: en.thinkingWithYou,
    tapToAnswer: en.tapToAnswer,
    pauseSession: en.pauseSession,
    resumeSession: en.resumeSession,
    sessionPausedTitle: en.sessionPausedTitle,
    sendAnswer: en.sendAnswer,
    typeInsteadLabel: en.typeInsteadLabel,
    typeInstead: en.typeInstead,
    hideTyping: en.hideTyping,
    saving: en.saving,
    finish: en.finish,
    nextQuestion: en.nextQuestion,
    readbackSayAgain: en.readbackSayAgain,
    readbackStartOver: en.readbackStartOver,
    readbackUseVoice: en.readbackUseVoice,
    readbackTypeInstead: en.readbackTypeInstead,
    hearAgain: en.hearAgain,
    startQuestion: en.startQuestion,
    completeStatComplete: en.completeStatComplete,
    completeStatRemaining: en.completeStatRemaining,
    completeSeeSummary: en.completeSeeSummary,
    completeBackHome: en.completeBackHome,
    hearAnswer: en.hearAnswer,
    preparing: en.preparing,
    stopReading: en.stopReading,
    listenChapter: en.listenChapter,
    stopListening: en.stopListening,
    learnPracticeCta: en.learnPracticeCta,
    notices: {
      ...base.notices,
      backHome: en.notices.backHome,
      trySoundAgain: en.notices.trySoundAgain,
      keepGoing: en.notices.keepGoing,
      endAndSummary: en.notices.endAndSummary,
    },
  };
}
