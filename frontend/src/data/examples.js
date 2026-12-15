
export const showcase = [
  {
    id: 'romanized',
    title: 'Romanized Nepali',
    ne: 'रोमन लिपि',
    why: 'Most Nepali online is typed in Latin letters. Models trained on Devanagari can’t read it.',
    text: 'khana dherai mitho thiyo, ma khusi chu',
    task: 'sentiment',
  },
  {
    id: 'codemixed',
    title: 'Code-mixed',
    ne: 'मिश्रित भाषा',
    why: 'Nepali and English in one sentence: Nepali words are transliterated, English ones kept.',
    text: 'service ekdam dhilo ra naramro thiyo',
    task: 'sentiment',
  },
  {
    id: 'preeti',
    title: 'Legacy Preeti font',
    ne: 'प्रीति फन्ट',
    why: 'Old documents store नेपाल as “g]kfn”. NepNLP detects the font and converts it to Unicode.',
    text: 'of] rnlrq ;fx|} /fd|f] nfUof] .',
    task: 'sentiment',
  },
  {
    id: 'spelling',
    title: 'Akshara-aware spelling',
    ne: 'हिज्जे',
    why: 'Fixes the confusions Nepali writers really make (श/ष/स, इ/ई, ँ/ं) — and only when it’s sure.',
    text: 'मेरो देस सुन्दर छ',
    task: 'sentiment',
  },
  {
    id: 'honest',
    title: 'Honest confidence',
    ne: 'इमानदार नतिजा',
    why: 'When the model isn’t confident it says “not sure” instead of guessing.',
    text: 'bholi meeting cha',
    task: 'sentiment',
  },
]


export const examples = {
  news: [
    'नेपाली क्रिकेट टोलीले भारतलाई हराउँदै फाइनलमा प्रवेश गर्‍यो।',
    'सरकारले आगामी आर्थिक वर्षको बजेट संसदमा प्रस्तुत गर्‍यो।',
    'नयाँ स्मार्टफोनमा कृत्रिम बुद्धिमत्तायुक्त क्यामेरा राखिएको छ।',
    'शेयर बजारमा आज सुनको मूल्य उच्च बिन्दुमा पुग्यो।',
  ],
  sentiment: [
    'यो चलचित्र साह्रै राम्रो र मनोरञ्जक लाग्यो।',
    'सेवा एकदमै ढिलो र नराम्रो थियो, म निराश भएँ।',
    'बैठक बिहान दश बजे सुरु हुनेछ।',
  ],
  spell: [
    'मेरो देस साह्रै सुन्दर छ र म यहाँ खुसी छु।',
    'विद्यालयमा विद्यार्थीहरु किताब पढ्दै छन्।',
  ],
  translate: [
    'नेपाल एक सुन्दर हिमाली देश हो।',
    'तपाईंलाई कस्तो छ?',
  ],
}
