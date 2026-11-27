Build a working prototype of **Oral Buddy**, a voice-first AI oral examiner for Indian school students in Classes 3–10. The goal is to help students revise what they have studied by speaking aloud, getting tested, receiving immediate corrections and improving through repetition.

The primary users are school students who speak English, Hindi, Marathi, Kannada and other Indian languages, often mixing languages naturally. The secondary users are parents and private tuition teachers, who can upload study material, create classrooms, assign oral tests and track students' progress.

Build a simple, child-friendly interface where a student can select a subject or chapter, upload a PDF or take photographs of handwritten notes, and start an oral examination. The uploaded material should be converted into structured notes, questions and expected answers.

The voice flow should work as follows:

1. The AI greets the student, asks which chapter or topic they want to practise, and explains that they should answer aloud.
2. It asks one question at a time, speaking naturally and giving the student time to think.
3. The student answers in their own words. The AI should evaluate the answer against the uploaded material, identify correct points, missing information and factual errors, while accepting answers that have the same meaning even if worded differently.
4. If the student is wrong, the AI should explain the mistake simply, give the correct answer and ask them to repeat or try again. If partially correct, it should acknowledge what they got right and ask about the missing points.
5. The AI should ask follow-up questions when necessary, then continue to the next question.
6. At the end, show a report with marks, questions answered correctly, mistakes, topics that need revision and a recommendation for what to practise again.

Voice must be the primary interaction, not an afterthought. Support Indian accents, regional pronunciation, code-switching and mixed-language responses. Students should be able to answer in Hindi, English, Marathi, Kannada or a mixture, even when the question is asked in another language. Let the AI adapt its language to the student's preference.

Handle interruptions and errors gracefully. In noisy environments, ask the student to repeat only when the response cannot be understood. If speech is misheard, read back what was understood and allow the student to correct it. If the student is silent, offer a hint rather than immediately revealing the answer. Never mark an answer wrong merely because of an accent or imperfect pronunciation.

Create a functional, visually engaging prototype with a student interface, microphone interaction, uploaded notes, a live oral examination experience and a results screen. Also include a basic teacher classroom view where a teacher can create a class, upload material, assign an oral test and view student results. Prioritise a smooth, realistic voice examination experience over adding unnecessary features.
