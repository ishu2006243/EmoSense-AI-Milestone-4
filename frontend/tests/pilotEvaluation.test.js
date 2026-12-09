import { describe, expect, it } from 'vitest';
import {
  createInitialPilotEvaluationValues,
  createPilotEvaluationPayload,
  getPilotEvaluationValidationError,
  PILOT_EVALUATION_QUESTIONS,
} from '../src/utils/pilotEvaluation.js';

describe('pilot evaluation form helpers', () => {
  it('requires all eight ratings and explicit consent', () => {
    const values = createInitialPilotEvaluationValues();
    expect(PILOT_EVALUATION_QUESTIONS).toHaveLength(8);
    expect(getPilotEvaluationValidationError(values)).toMatch(/every required question/);

    for (const { field } of PILOT_EVALUATION_QUESTIONS) values[field] = '4';
    expect(getPilotEvaluationValidationError(values)).toMatch(/privacy notice/);

    values.consent_given = true;
    expect(getPilotEvaluationValidationError(values)).toBe('');
  });

  it('normalizes rating and optional text values for submission', () => {
    const values = createInitialPilotEvaluationValues();
    for (const { field } of PILOT_EVALUATION_QUESTIONS) values[field] = '5';
    values.written_feedback = '  Clear and helpful.  ';
    values.suggestions = '   ';
    values.consent_given = true;

    const payload = createPilotEvaluationPayload(values);
    expect(payload.overall_satisfaction).toBe(5);
    expect(payload.written_feedback).toBe('Clear and helpful.');
    expect(payload.suggestions).toBeNull();
    expect(payload.consent_given).toBe(true);
  });
});
