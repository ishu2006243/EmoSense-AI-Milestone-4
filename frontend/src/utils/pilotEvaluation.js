export const PILOT_RATING_SCALE = [
  { value: 1, label: 'Very Poor' },
  { value: 2, label: 'Poor' },
  { value: 3, label: 'Average' },
  { value: 4, label: 'Good' },
  { value: 5, label: 'Excellent' },
];

export const PILOT_EVALUATION_QUESTIONS = [
  {
    field: 'emotion_analysis_relevance',
    prompt: 'How relevant was the emotion analysis to what you shared?',
  },
  {
    field: 'recommendation_relevance',
    prompt: 'How relevant were the recommendations to your emotional analysis?',
  },
  {
    field: 'recommendation_understandability',
    prompt: 'How understandable were the recommendations?',
  },
  {
    field: 'recommendation_practicality',
    prompt: 'How practical were the recommendations for your situation?',
  },
  {
    field: 'recommendation_would_use_again',
    prompt: 'How would you rate your willingness to use similar recommendations again?',
  },
  {
    field: 'ease_of_use',
    prompt: 'How easy was the application to use?',
  },
  {
    field: 'interface_experience',
    prompt: 'How would you rate the interface experience?',
  },
  {
    field: 'overall_satisfaction',
    prompt: 'How satisfied are you with the application overall?',
  },
];

export const createInitialPilotEvaluationValues = () => ({
  ...Object.fromEntries(
    PILOT_EVALUATION_QUESTIONS.map(({ field }) => [field, ''])
  ),
  written_feedback: '',
  suggestions: '',
  consent_given: false,
});

export function getPilotEvaluationValidationError(values) {
  const missingRating = PILOT_EVALUATION_QUESTIONS.some(({ field }) => {
    const rating = Number(values[field]);
    return !Number.isInteger(rating) || rating < 1 || rating > 5;
  });

  if (missingRating) {
    return 'Please select a rating for every required question.';
  }
  if (!values.consent_given) {
    return 'Please agree to the pilot feedback privacy notice before submitting.';
  }
  return '';
}

export function createPilotEvaluationPayload(values) {
  return {
    ...Object.fromEntries(
      PILOT_EVALUATION_QUESTIONS.map(({ field }) => [
        field,
        Number(values[field]),
      ])
    ),
    written_feedback: values.written_feedback.trim() || null,
    suggestions: values.suggestions.trim() || null,
    consent_given: values.consent_given === true,
  };
}
