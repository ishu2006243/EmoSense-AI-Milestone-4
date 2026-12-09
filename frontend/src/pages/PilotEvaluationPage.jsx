import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, ClipboardCheck, Send } from 'lucide-react';
import { api } from '../services/api';
import {
  createInitialPilotEvaluationValues,
  createPilotEvaluationPayload,
  getPilotEvaluationValidationError,
  PILOT_EVALUATION_QUESTIONS,
  PILOT_RATING_SCALE,
} from '../utils/pilotEvaluation';

export const PilotEvaluationPage = () => {
  const [values, setValues] = useState(createInitialPilotEvaluationValues);
  const [statusLoading, setStatusLoading] = useState(true);
  const [statusError, setStatusError] = useState('');
  const [alreadySubmitted, setAlreadySubmitted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [submitted, setSubmitted] = useState(false);
  const submitLock = useRef(false);

  const loadSubmissionStatus = async () => {
    setStatusLoading(true);
    setStatusError('');
    try {
      const result = await api.getPilotEvaluationStatus();
      setAlreadySubmitted(result.submitted);
    } catch (requestError) {
      setStatusError(
        requestError.message || 'Could not check your pilot feedback status.'
      );
    } finally {
      setStatusLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    api.getPilotEvaluationStatus()
      .then((result) => {
        if (active) setAlreadySubmitted(result.submitted);
      })
      .catch((requestError) => {
        if (active) {
          setStatusError(
            requestError.message || 'Could not check your pilot feedback status.'
          );
        }
      })
      .finally(() => {
        if (active) setStatusLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const handleChange = (event) => {
    const { name, type, checked, value } = event.target;
    setValues((previous) => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value,
    }));
    setError('');
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitLock.current) return;

    const validationError = getPilotEvaluationValidationError(values);
    if (validationError) {
      setError(validationError);
      return;
    }

    submitLock.current = true;
    setIsSubmitting(true);
    setError('');
    try {
      await api.submitPilotEvaluation(createPilotEvaluationPayload(values));
      setSubmitted(true);
      setAlreadySubmitted(true);
    } catch (requestError) {
      setError(
        requestError.message || 'Your feedback could not be submitted. Please try again.'
      );
    } finally {
      submitLock.current = false;
      setIsSubmitting(false);
    }
  };

  if (statusLoading) {
    return (
      <section className="pilot-evaluation-page">
        <div className="glass-card pilot-state-card" role="status">
          Checking your pilot feedback status…
        </div>
      </section>
    );
  }

  if (statusError) {
    return (
      <section className="pilot-evaluation-page">
        <div className="glass-card pilot-state-card">
          <div className="alert-error" role="alert">
            <AlertCircle size={18} />
            <span>{statusError}</span>
          </div>
          <button type="button" className="btn-outline" onClick={loadSubmissionStatus}>
            Try again
          </button>
        </div>
      </section>
    );
  }

  if (alreadySubmitted) {
    return (
      <section className="pilot-evaluation-page">
        <div className="glass-card pilot-state-card" role="status">
          <div className="pilot-success-icon">
            <CheckCircle2 size={26} />
          </div>
          <h1>{submitted ? 'Thank you for your feedback' : 'Feedback already received'}</h1>
          <p>
            One evaluation is accepted per account. Your individual response is not
            displayed; only de-identified aggregate statistics are available to
            authorized evaluators.
          </p>
        </div>
      </section>
    );
  }

  return (
    <section className="pilot-evaluation-page">
      <header className="pilot-evaluation-header">
        <span className="history-eyebrow">
          <ClipboardCheck size={16} /> Pilot evaluation
        </span>
        <h1>How was your EmoSense experience?</h1>
        <p>
          After reviewing your emotion analysis and recommendations, please rate
          your experience. Your candid feedback helps evaluate the pilot; it is
          not a clinical assessment.
        </p>
      </header>

      <form className="glass-card pilot-evaluation-form" onSubmit={handleSubmit} noValidate>
        <div className="pilot-rating-scale" aria-label="Rating scale">
          <strong>Rating scale</strong>
          <span>1 – Very Poor</span>
          <span>2 – Poor</span>
          <span>3 – Average</span>
          <span>4 – Good</span>
          <span>5 – Excellent</span>
        </div>

        {PILOT_EVALUATION_QUESTIONS.map(({ field, prompt }, index) => (
          <fieldset className="pilot-question" key={field}>
            <legend>
              <span className="pilot-question-number">{index + 1}</span>
              <span>{prompt}</span>
              <span className="pilot-required">Required</span>
            </legend>
            <div className="pilot-rating-options">
              {PILOT_RATING_SCALE.map(({ value, label }) => (
                <label className="pilot-rating-option" key={value}>
                  <input
                    type="radio"
                    name={field}
                    value={value}
                    checked={String(values[field]) === String(value)}
                    onChange={handleChange}
                    disabled={isSubmitting}
                    required
                    aria-label={`${value} - ${label}`}
                  />
                  <span className="pilot-rating-value">{value}</span>
                  <span className="pilot-rating-label">{label}</span>
                </label>
              ))}
            </div>
          </fieldset>
        ))}

        <div className="pilot-text-feedback">
          <label htmlFor="pilot-written-feedback">
            What worked well? (Optional)
          </label>
          <textarea
            id="pilot-written-feedback"
            name="written_feedback"
            value={values.written_feedback}
            onChange={handleChange}
            rows={3}
            maxLength={2000}
            disabled={isSubmitting}
            placeholder="Share what you found helpful about the experience."
          />
          <span>{values.written_feedback.length}/2000 characters</span>

          <label htmlFor="pilot-suggestions">
            What could be improved? (Optional)
          </label>
          <textarea
            id="pilot-suggestions"
            name="suggestions"
            value={values.suggestions}
            onChange={handleChange}
            rows={3}
            maxLength={2000}
            disabled={isSubmitting}
            placeholder="Share a suggestion for improving the application."
          />
          <span>{values.suggestions.length}/2000 characters</span>
          <p className="pilot-privacy-reminder">
            Please do not include names, account details, or sensitive personal
            information in written comments.
          </p>
        </div>

        <label className="pilot-consent">
          <input
            type="checkbox"
            name="consent_given"
            checked={values.consent_given}
            onChange={handleChange}
            disabled={isSubmitting}
            required
          />
          <span>
            I agree that my ratings and optional comments may be stored with my
            account to prevent duplicate submissions and used in confidential,
            de-identified pilot evaluation. Individual responses will not be
            shown to other participants or published.
          </span>
        </label>

        {error && (
          <div className="alert-error pilot-form-error" role="alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        <div className="pilot-submit-row">
          <span>All eight ratings and the privacy agreement are required.</span>
          <button
            type="submit"
            className="btn-primary"
            disabled={isSubmitting}
          >
            <Send size={16} />
            {isSubmitting ? 'Submitting…' : 'Submit pilot feedback'}
          </button>
        </div>
      </form>
    </section>
  );
};

export default PilotEvaluationPage;
