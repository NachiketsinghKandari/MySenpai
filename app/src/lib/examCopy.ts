import type { ExamLanguage, Verdict } from '../types';

export interface ExamCopy {
  answerNow: string;
  listening: string;
  doneTalking: string;
  hearAgain: string;
  typeInstead: string;
  hideTyping: string;
  typePlaceholder: string;
  checkAnswer: string;
  fixWords: string;
  useWords: string;
  sendFollowUp: string;
  hint: string;
  hideHint: string;
  skip: string;
  next: string;
  finish: string;
  retry: string;
  pause: string;
  resume: string;
  endEarly: string;
  taraNotes: string;
  showNotes: string;
  hideNotes: string;
  questionOf: (current: number, total: number) => string;
  readback: string;
  heard: string;
  notSure: string;
  lowConfidence: string;
  hintTitle: string;
  silenceNudge: string;
  silenceHintOffer: string;
  micUnsupported: string;
  micDenied: string;
  autoListen: string;
  alsoInEnglish: string;
  bonusTitle: string;
  bonusTag: string;
  tryBonus: string;
  bonusPlaceholder: string;
  bonusDone: string;
  skipBonus: string;
  pauseOverlayTitle: string;
  pauseOverlayBody: string;
  endConfirmTitle: string;
  endConfirmBody: string;
  endConfirmStay: string;
  endConfirmLeave: string;
  skipConfirm: string;
  skipConfirmStay: string;
  skipConfirmGo: string;
  pointsLanded: string;
  pointsMissed: string;
  correction: string;
  answerLanguageNote: (label: string) => string;
  retryNote: string;
  tapToStop: string;
  speaking: string;
  emptyAnswer: string;
  answerLanguageLabel: string;
  followUpAnswered: string;
}

const en: ExamCopy = {
  answerNow: 'Answer now',
  listening: 'Listening…',
  doneTalking: "I'm done talking",
  hearAgain: 'Hear Tara again',
  typeInstead: 'Type instead',
  hideTyping: 'Hide my typing',
  typePlaceholder: 'Write your answer here…',
  checkAnswer: 'Check my answer',
  fixWords: 'Fix my words',
  useWords: 'Use these words',
  sendFollowUp: 'Send my follow-up',
  hint: 'Give me a hint',
  hideHint: 'Hide the hint',
  skip: 'Skip question',
  next: 'Next question',
  finish: 'Finish test',
  retry: 'Try this question again',
  pause: 'Pause',
  resume: 'Resume',
  endEarly: 'End test early',
  taraNotes: "Tara's notes",
  showNotes: 'Show notes',
  hideNotes: 'Hide notes',
  questionOf: (current, total) => `Question ${current} of ${total}`,
  readback: 'Here is what I heard',
  heard: 'I heard',
  notSure: 'Not quite right?',
  lowConfidence: 'I am not fully sure I heard that. Please check the words before we grade.',
  hintTitle: 'A little nudge',
  silenceNudge: 'Take your time. Tap the mic when you are ready — or type if that is easier.',
  silenceHintOffer: 'Would a tiny hint help? It will not give the whole answer away.',
  micUnsupported: 'Voice is not available in this browser, but the typing path works fully.',
  micDenied: 'The mic is blocked. You can type every answer — nothing is blocked.',
  autoListen: 'Open the mic automatically for the next question',
  alsoInEnglish: 'Also in English',
  bonusTitle: 'A quick follow-up from Tara',
  bonusTag: 'Bonus · not scored',
  tryBonus: "Try Tara's follow-up",
  bonusPlaceholder: 'Say or type your follow-up answer…',
  bonusDone: 'Lovely extra thinking. This follow-up was just for practice.',
  skipBonus: 'Skip follow-up',
  pauseOverlayTitle: 'Taking a pause',
  pauseOverlayBody: 'The test is safe right here. Your answers are saved.',
  endConfirmTitle: 'End the test early?',
  endConfirmBody: 'The questions you answered will be marked. The rest will show as not answered.',
  endConfirmStay: 'Keep going',
  endConfirmLeave: 'End and see my report',
  skipConfirm: 'Skip this question?',
  skipConfirmStay: 'Stay here',
  skipConfirmGo: 'Skip it',
  pointsLanded: 'You got this right',
  pointsMissed: 'Next time, add',
  correction: 'One idea to fix',
  answerLanguageNote: (label) =>
    `You chose ${label} as your answer language. The question stays in English, and answers in ${label}, Hindi or English are all okay.`,
  retryNote: 'Trying again helps more than it hurts. Take your time.',
  tapToStop: 'Tap the mic to stop me and answer',
  speaking: 'Tara is speaking…',
  emptyAnswer: 'There is nothing to check yet. Tap the mic or write a few words first.',
  answerLanguageLabel: 'Answer language',
  followUpAnswered: 'You tried the follow-up. Bonus, not scored.',
};

const hi: ExamCopy = {
  answerNow: 'अब जवाब दो',
  listening: 'सुन रही हूँ…',
  doneTalking: 'मेरी बात पूरी हुई',
  hearAgain: 'तारा से फिर सुनो',
  typeInstead: 'टाइप करो',
  hideTyping: 'टाइपिंग छिपाओ',
  typePlaceholder: 'अपना जवाब यहाँ लिखो…',
  checkAnswer: 'मेरा जवाब देखो',
  fixWords: 'मेरे शब्द ठीक करो',
  useWords: 'इन शब्दों से जवाब दो',
  sendFollowUp: 'मेरा अतिरिक्त जवाब भेजो',
  hint: 'थोड़ी मदद दो',
  hideHint: 'मदद छिपाओ',
  skip: 'सवाल छोड़ो',
  next: 'अगला सवाल',
  finish: 'परीक्षा खत्म करो',
  retry: 'इस सवाल को फिर करो',
  pause: 'रुको',
  resume: 'फिर शुरू करो',
  endEarly: 'परीक्षा जल्दी खत्म करो',
  taraNotes: 'तारा के नोट्स',
  showNotes: 'नोट्स दिखाओ',
  hideNotes: 'नोट्स छिपाओ',
  questionOf: (current, total) => `सवाल ${current} / ${total}`,
  readback: 'मैंने यह सुना',
  heard: 'मैंने सुना',
  notSure: 'कुछ ठीक नहीं लगा?',
  lowConfidence: 'मुझे ठीक से सुनाई नहीं दिया। जाँचने से पहले शब्द ठीक कर लो।',
  hintTitle: 'एक छोटी मदद',
  silenceNudge: 'आराम से सोचो। तैयार हो तो माइक दबाओ — या टाइप करो।',
  silenceHintOffer: 'छोटी-सी मदद चाहिए? इससे पूरा जवाब नहीं मिलेगा।',
  micUnsupported: 'इस ब्राउज़र में आवाज़ उपलब्ध नहीं है, पर टाइप से पूरा जवाब दे सकते हो।',
  micDenied: 'माइक बंद है। हर जवाब टाइप किया जा सकता है।',
  autoListen: 'अगले सवाल के लिए माइक खुद खोलो',
  alsoInEnglish: 'अंग्रेज़ी में भी',
  bonusTitle: 'तारा का एक छोटा अतिरिक्त सवाल',
  bonusTag: 'बोनस · अंक नहीं',
  tryBonus: 'तारा का अतिरिक्त सवाल करो',
  bonusPlaceholder: 'अपना अतिरिक्त जवाब बोलो या लिखो…',
  bonusDone: 'अच्छी सोच! यह जवाब अंकों के लिए नहीं था।',
  skipBonus: 'अतिरिक्त सवाल छोड़ो',
  pauseOverlayTitle: 'थोड़ा विराम',
  pauseOverlayBody: 'परीक्षा यहीं सुरक्षित है। तुम्हारे जवाब सेव हैं।',
  endConfirmTitle: 'परीक्षा अभी खत्म करें?',
  endConfirmBody: 'जिन सवालों का जवाब दिया है उनके अंक मिलेंगे। बाकी बिना जवाब दिखेंगे।',
  endConfirmStay: 'जारी रखो',
  endConfirmLeave: 'खत्म करो और रिपोर्ट देखो',
  skipConfirm: 'यह सवाल छोड़ें?',
  skipConfirmStay: 'यहीं रुको',
  skipConfirmGo: 'छोड़ दो',
  pointsLanded: 'यह तुमने सही पाया',
  pointsMissed: 'अगली बार इसे जोड़ना',
  correction: 'एक बात ठीक करनी है',
  answerLanguageNote: (label) =>
    `तुमने जवाब की भाषा ${label} चुनी है। सवाल अंग्रेज़ी में रहेगा, और ${label}, हिन्दी या अंग्रेज़ी में जवाब ठीक माने जाएँगे।`,
  retryNote: 'फिर कोशिश करने से ही सीख मिलती है। आराम से करो।',
  tapToStop: 'मुझे रोकने और जवाब देने के लिए माइक दबाओ',
  speaking: 'तारा बोल रही है…',
  emptyAnswer: 'अभी जाँचने के लिए कुछ नहीं है। पहले माइक दबाओ या कुछ शब्द लिखो।',
  answerLanguageLabel: 'जवाब की भाषा',
  followUpAnswered: 'तुमने अतिरिक्त सवाल भी किया। बोनस, अंक नहीं।',
};

const hinglish: ExamCopy = {
  answerNow: 'Ab bolo',
  listening: 'Sun rahi hoon…',
  doneTalking: 'Main bol chuka',
  hearAgain: 'Tara se dobara suno',
  typeInstead: 'Type karo',
  hideTyping: 'Typing chhupao',
  typePlaceholder: 'Apna jawab yahan likho…',
  checkAnswer: 'Mera jawab check karo',
  fixWords: 'Mere shabd theek karo',
  useWords: 'In shabdon se jawab do',
  sendFollowUp: 'Mera follow-up bhejo',
  hint: 'Thodi hint do',
  hideHint: 'Hint chhupao',
  skip: 'Sawal skip karo',
  next: 'Agla sawal',
  finish: 'Test khatam karo',
  retry: 'Is sawal ko phir karo',
  pause: 'Ruko',
  resume: 'Phir shuru karo',
  endEarly: 'Test jaldi khatam karo',
  taraNotes: 'Tara ke notes',
  showNotes: 'Notes dikhao',
  hideNotes: 'Notes chhupao',
  questionOf: (current, total) => `Sawal ${current} / ${total}`,
  readback: 'Maine ye suna',
  heard: 'Maine suna',
  notSure: 'Kuch theek nahi laga?',
  lowConfidence: 'Mujhe theek se sunai nahi diya. Grade se pehle shabd check karo.',
  hintTitle: 'Ek chhoti madad',
  silenceNudge: 'Aaram se socho. Ready ho to mic dabao — ya type karo.',
  silenceHintOffer: 'Chhoti si hint chahiye? Isse pura jawab nahi milega.',
  micUnsupported: 'Is browser mein awaaz available nahi hai, par typing se pura jawab de sakte ho.',
  micDenied: 'Mic blocked hai. Har jawab type kiya ja sakta hai.',
  autoListen: 'Agle sawal ke liye mic khud kholo',
  alsoInEnglish: 'English mein bhi',
  bonusTitle: 'Tara ka ek chhota bonus sawal',
  bonusTag: 'Bonus · marks nahi',
  tryBonus: 'Tara ka bonus sawal karo',
  bonusPlaceholder: 'Apna bonus jawab bolo ya likho…',
  bonusDone: 'Bahut achhi soch! Ye jawab marks ke liye nahi tha.',
  skipBonus: 'Bonus skip karo',
  pauseOverlayTitle: 'Chhota break',
  pauseOverlayBody: 'Test yahin safe hai. Tumhare jawab save hain.',
  endConfirmTitle: 'Test abhi khatam karein?',
  endConfirmBody: 'Jo sawal kiye unke marks milenge. Baaki bina jawab dikhenge.',
  endConfirmStay: 'Aage badho',
  endConfirmLeave: 'Khatam karo aur report dekho',
  skipConfirm: 'Ye sawal skip karein?',
  skipConfirmStay: 'Yahin ruko',
  skipConfirmGo: 'Skip karo',
  pointsLanded: 'Ye tumne sahi kaha',
  pointsMissed: 'Agli baar ise jodo',
  correction: 'Ek baat theek karni hai',
  answerLanguageNote: (label) =>
    `Tumne jawab ki bhasha ${label} chuni hai. Sawal English mein rahega; ${label}, Hindi ya English mein jawab bilkul theek hai.`,
  retryNote: 'Phir try karne se hi seekh milti hai. Aaram se karo.',
  tapToStop: 'Mujhe rok kar jawab dene ke liye mic dabao',
  speaking: 'Tara bol rahi hai…',
  emptyAnswer: 'Abhi check karne ke liye kuch nahi hai. Pehle mic dabao ya kuch shabd likho.',
  answerLanguageLabel: 'Jawab ki bhasha',
  followUpAnswered: 'Tumne bonus sawal bhi kiya. Bonus, marks nahi.',
};

export const examCopy: Record<ExamLanguage, ExamCopy> = { en, hi, hinglish };

export function feedbackHeadline(verdict: Verdict, language: ExamLanguage): string {
  if (language === 'hi') {
    if (verdict === 'correct') return 'बहुत बढ़िया — सही जवाब!';
    if (verdict === 'partial') return 'लगभग सही — बस एक चीज़ और जोड़ो।';
    return 'चलो इसे साथ में ठीक करें।';
  }
  if (language === 'hinglish') {
    if (verdict === 'correct') return 'Shabaash — bilkul sahi!';
    if (verdict === 'partial') return 'Achha try! Bas thoda sa aur.';
    return 'Chalo isse saath mein theek karein.';
  }
  if (verdict === 'correct') return "That's it — you got it!";
  if (verdict === 'partial') return 'Almost there — one piece more.';
  return "Let's fix this one together.";
}
