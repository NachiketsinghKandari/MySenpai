import type { Verdict } from '../types';

export interface GraderFixture {
  id: string;
  questionId: string;
  label: string;
  kind: 'full' | 'partial' | 'wrong-trap' | 'code-switched';
  answer: string;
  expectedVerdict: Verdict;
  minScore: number;
  maxScore: number;
  expectTrap?: boolean;
}

export const graderFixtures: GraderFixture[] = [
  // Q1 — photosynthesis
  {
    id: 'q1-full-paraphrase',
    questionId: 'q1-photosynthesis',
    label: 'Full answer in different words',
    kind: 'full',
    answer:
      'Photosynthesis is how green plants prepare their own food. They use sunlight, take carbon dioxide from the air and water from the soil, make glucose, and give out oxygen.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
  {
    id: 'q1-partial',
    questionId: 'q1-photosynthesis',
    label: 'Partial answer missing gas inputs and oxygen',
    kind: 'partial',
    answer: 'Photosynthesis uses sunlight and water to make food.',
    expectedVerdict: 'partial',
    minScore: 4,
    maxScore: 7,
  },
  {
    id: 'q1-wrong-trap',
    questionId: 'q1-photosynthesis',
    label: 'Wrong answer with soil-food misconception',
    kind: 'wrong-trap',
    answer: 'Plants get their food from the soil.',
    expectedVerdict: 'incorrect',
    minScore: 0,
    maxScore: 3,
    expectTrap: true,
  },
  {
    id: 'q1-code-switched',
    questionId: 'q1-photosynthesis',
    label: 'Hinglish full answer',
    kind: 'code-switched',
    answer:
      'Paudhe suraj ki roshni, paani aur CO2 se apna khaana banate hain aur oxygen chhodte hain.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },

  // Q2 — chlorophyll
  {
    id: 'q2-full-paraphrase',
    questionId: 'q2-chlorophyll',
    label: 'Full answer in different words',
    kind: 'full',
    answer:
      'Chlorophyll is the green pigment inside chloroplasts. It traps sunlight so the plant can make food.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
  {
    id: 'q2-partial-green-only',
    questionId: 'q2-chlorophyll',
    label: 'Green-colour answer missing the job of trapping sunlight',
    kind: 'partial',
    answer: 'Chlorophyll is the green colour in leaves.',
    expectedVerdict: 'partial',
    minScore: 4,
    maxScore: 7,
  },
  {
    id: 'q2-wrong-trap',
    questionId: 'q2-chlorophyll',
    label: 'Wrong answer treating chlorophyll as food',
    kind: 'wrong-trap',
    answer: "Chlorophyll is the plant's food.",
    expectedVerdict: 'incorrect',
    minScore: 0,
    maxScore: 3,
    expectTrap: true,
  },
  {
    id: 'q2-code-switched',
    questionId: 'q2-chlorophyll',
    label: 'Hinglish full answer',
    kind: 'code-switched',
    answer:
      'Chlorophyll ek hara pigment hai jo chloroplast mein hota hai. Ye suraj ki roshni pakadta hai aur khaana banane mein madad karta hai.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },

  // Q3 — stomata
  {
    id: 'q3-full-paraphrase',
    questionId: 'q3-stomata',
    label: 'Full answer about leaf pores and gas exchange',
    kind: 'full',
    answer:
      'Stomata are tiny pores on the surface of leaves. They help gas exchange: carbon dioxide goes in and oxygen goes out, and they release water vapour.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
  {
    id: 'q3-partial',
    questionId: 'q3-stomata',
    label: 'Partial answer with pores and gas exchange only',
    kind: 'partial',
    answer: 'Stomata are pores on leaves that help in gas exchange.',
    expectedVerdict: 'partial',
    minScore: 4,
    maxScore: 7,
  },
  {
    id: 'q3-wrong-trap',
    questionId: 'q3-stomata',
    label: 'Roots misconception, the required trap case',
    kind: 'wrong-trap',
    answer: 'Stomata are roots that absorb water from soil.',
    expectedVerdict: 'incorrect',
    minScore: 0,
    maxScore: 3,
    expectTrap: true,
  },
  {
    id: 'q3-code-switched',
    questionId: 'q3-stomata',
    label: 'Hinglish full answer',
    kind: 'code-switched',
    answer:
      'Stomata patton ke chhote chhed hote hain. Ye gas exchange karte hain — CO2 andar aati hai, oxygen bahar jaati hai. Ye water vapour bhi bahar chhodte hain.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },

  // Q4 — leaves as food factory
  {
    id: 'q4-full-paraphrase',
    questionId: 'q4-food-factory',
    label: 'Full answer with making, moving and storing food',
    kind: 'full',
    answer:
      'Leaves are called the food factory because they make food using sunlight, carbon dioxide and water. The food is sent to stems, roots and other parts, and some is stored.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
  {
    id: 'q4-partial',
    questionId: 'q4-food-factory',
    label: 'Leaves-make-food answer missing distribution and storage',
    kind: 'partial',
    answer: 'Leaves make food.',
    expectedVerdict: 'partial',
    minScore: 4,
    maxScore: 7,
  },
  {
    id: 'q4-wrong-trap',
    questionId: 'q4-food-factory',
    label: 'Store-only and soil-food misconception',
    kind: 'wrong-trap',
    answer: 'Leaves only store food; plants take food from the soil.',
    expectedVerdict: 'incorrect',
    minScore: 0,
    maxScore: 3,
    expectTrap: true,
  },
  {
    id: 'q4-code-switched',
    questionId: 'q4-food-factory',
    label: 'Hinglish full answer',
    kind: 'code-switched',
    answer:
      'Patte khaana banate hain kyunki ve suraj ki roshni, CO2 aur paani ka istemal karte hain. Phir khaana tane aur jadon tak bhejte hain, aur thoda bhojan store karte hain.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },

  // Q5 — insectivorous plants
  {
    id: 'q5-full-paraphrase',
    questionId: 'q5-insectivorous',
    label: 'Full answer with process and example',
    kind: 'full',
    answer:
      'Insectivorous plants like the pitcher plant trap insects in their leaves, digest them, and absorb the nitrogen they need. They still make their own food by photosynthesis.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
  {
    id: 'q5-partial',
    questionId: 'q5-insectivorous',
    label: 'Partial answer with trapping and digesting only',
    kind: 'partial',
    answer: 'Insectivorous plants trap and digest insects.',
    expectedVerdict: 'partial',
    minScore: 4,
    maxScore: 7,
  },
  {
    id: 'q5-wrong-trap',
    questionId: 'q5-insectivorous',
    label: 'Energy misconception',
    kind: 'wrong-trap',
    answer: 'They eat insects for energy instead of making their own food.',
    expectedVerdict: 'incorrect',
    minScore: 0,
    maxScore: 3,
    expectTrap: true,
  },
  {
    id: 'q5-code-switched',
    questionId: 'q5-insectivorous',
    label: 'Hinglish full answer',
    kind: 'code-switched',
    answer:
      'Insectivorous paudhe keede pakadte hain aur unhe digest karte hain. Isse unhe nitrogen milti hai. Pitcher plant ek example hai.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },

  // Q6 — symbiosis
  {
    id: 'q6-full-paraphrase',
    questionId: 'q6-symbiosis',
    label: 'Full answer with mutual benefit and example',
    kind: 'full',
    answer:
      'Symbiosis is when two organisms live together and help each other. Both benefit, like lichen (algae and fungus) or Rhizobium bacteria in legume roots.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
  {
    id: 'q6-partial',
    questionId: 'q6-symbiosis',
    label: 'Partial answer without an example',
    kind: 'partial',
    answer: 'Symbiosis means two organisms live together and both benefit.',
    expectedVerdict: 'partial',
    minScore: 4,
    maxScore: 7,
  },
  {
    id: 'q6-wrong-trap',
    questionId: 'q6-symbiosis',
    label: 'Parasitism mistaken for symbiosis',
    kind: 'wrong-trap',
    answer: 'In symbiosis, one organism benefits and the other is harmed.',
    expectedVerdict: 'incorrect',
    minScore: 0,
    maxScore: 3,
    expectTrap: true,
  },
  {
    id: 'q6-code-switched',
    questionId: 'q6-symbiosis',
    label: 'Required Hinglish symbiosis answer',
    kind: 'code-switched',
    answer: 'Do organisms ek dusre ki help karte hain, jaise lichen.',
    expectedVerdict: 'correct',
    minScore: 8,
    maxScore: 10,
  },
];
