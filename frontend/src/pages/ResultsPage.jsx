
import React, { useState, useEffect } from 'react';
import { useParams, useLocation, Link } from 'react-router-dom';
import {
  ArrowLeft, PenTool, Sparkles, Calendar, Info, ClipboardCheck,
  ThumbsUp, ThumbsDown, Star, Send
} from 'lucide-react';

import { api } from '../services/api';
import EmotionBadge from '../components/EmotionBadge';
import SentimentIndicator from '../components/SentimentIndicator';
import LoadingSpinner from '../components/LoadingSpinner';

const EMOTION_BAR_COLORS = {
  happiness: '#10B981',
  sadness: '#3B82F6',
  anger: '#EF4444',
  fear: '#8B5CF6',
  surprise: '#F59E0B',
  neutral: '#64748B',
};

export const ResultsPage = () => {
  const { id } = useParams();
  const location = useLocation();

  const [storedData, setData] = useState(location.state?.analysisData || null);
  const [loading, setLoading] = useState(!location.state?.analysisData);
  const [error, setError] = useState('');
  const data = String(storedData?.id) === String(id) ? storedData : null;

  // Recommendation feedback states
  const [feedbackForms, setFeedbackForms] = useState({});
  const [feedbackStatus, setFeedbackStatus] = useState({});

  useEffect(() => {
    let cancelled = false;
    const routedAnalysis = location.state?.analysisData;

    if (routedAnalysis && String(routedAnalysis.id) === String(id)) {
      setData(routedAnalysis);
      setError('');
      setLoading(false);
      return () => {
        cancelled = true;
      };
    }

    if (!id) {
      setData(null);
      setLoading(false);
      return () => {
        cancelled = true;
      };
    }

    setData(null);
    setError('');
    setLoading(true);
    api.getRecord(id)
      .then((result) => {
        if (!cancelled) {
          setData(result);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Could not retrieve analysis details.');
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [id, location.state]);

  // Update feedback form fields
  const updateFeedback = (key, field, value) => {
    setFeedbackForms((previous) => ({
      ...previous,
      [key]: {
        is_helpful: null,
        rating: 5,
        comment: '',
        ...previous[key],
        [field]: value,
      },
    }));

    setFeedbackStatus((previous) => ({
      ...previous,
      [key]: { success: '', error: '', loading: false },
    }));
  };

  // Submit recommendation feedback
  const handleFeedbackSubmit = async (rec, index) => {
    const key = String(rec.id || rec.recommendation_id || index);
    const form = feedbackForms[key] || {
      is_helpful: null,
      rating: 5,
      comment: '',
    };

    if (form.is_helpful === null) {
      setFeedbackStatus((previous) => ({
        ...previous,
        [key]: {
          error: 'Please select Helpful or Not Helpful.',
          success: '',
          loading: false,
        },
      }));
      return;
    }

    const recommendationId = rec.id || rec.recommendation_id;

    if (!recommendationId) {
      setFeedbackStatus((previous) => ({
        ...previous,
        [key]: {
          error: 'Recommendation ID is missing. Feedback cannot be submitted.',
          success: '',
          loading: false,
        },
      }));
      return;
    }

    setFeedbackStatus((previous) => ({
      ...previous,
      [key]: { loading: true, error: '', success: '' },
    }));

    try {
      const payload = {
        analysis_id: Number(data.id || id),
        recommendation_id: String(recommendationId),
        is_helpful: form.is_helpful,
        rating: Number(form.rating),
        comment: form.comment.trim() || null,
      };

      const result = await api.submitFeedback(payload);

      setFeedbackStatus((previous) => ({
        ...previous,
        [key]: {
          loading: false,
          error: '',
          success: result.message || 'Feedback submitted successfully!',
        },
      }));
    } catch (err) {
      setFeedbackStatus((previous) => ({
        ...previous,
        [key]: {
          loading: false,
          error: err.message || 'Unable to submit feedback.',
          success: '',
        },
      }));
    }
  };

  if (loading || (!data && !error)) {
    return <LoadingSpinner text="Fetching comprehensive emotional breakdown..." />;
  }

  if (error || !data) {
    return (
      <div
        className="glass-card"
        style={{
          maxWidth: '600px',
          margin: '3rem auto',
          textAlign: 'center',
        }}
      >
        <h3 style={{ color: '#EF4444', marginBottom: '0.75rem' }}>
          Record Not Found
        </h3>

        <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>
          {error || 'This analysis record does not exist or you do not have permission to view it.'}
        </p>

        <Link to="/history" className="btn-primary">
          Back to Analysis History
        </Link>
      </div>
    );
  }

  const emotionScores = data.emotion_scores || {};

  const sortedEmotions = Object.entries(emotionScores)
    .sort((a, b) => b[1] - a[1]);

  const analysisMetadata = data.analysis_metadata || {};
  const baseline = analysisMetadata.baseline || null;
  const transformer = analysisMetadata.transformer || null;

  const transformerPredictions = transformer?.predictions || [];

  const transformerTopCandidates = Object.entries(transformer?.scores || {})
    .sort(([, scoreA], [, scoreB]) => scoreB - scoreA)
    .slice(0, 3)
    .map(([emotion, confidence]) => ({ emotion, confidence }));

  const hasThresholdPredictions = transformerPredictions.length > 0;
  const urgentSafety = analysisMetadata.urgent_safety;

  return (
    <div className="results-page" style={{ maxWidth: '1000px', margin: '0 auto' }}>

      {/* Top Navigation */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '2rem',
          flexWrap: 'wrap',
          gap: '1rem',
        }}
      >
        <Link
          to="/history"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.4rem',
            color: 'var(--text-secondary)',
            fontWeight: 600,
            fontSize: '0.92rem',
          }}
        >
          <ArrowLeft size={16} /> Back to History
        </Link>

        <Link
          to="/analyze"
          className="btn-primary"
          style={{ padding: '0.6rem 1.4rem', fontSize: '0.9rem' }}
        >
          <PenTool size={16} /> Analyze Another Text
        </Link>
      </div>

      {/* Urgent Safety Message */}
      {urgentSafety?.triggered && (
        <section
          role="alert"
          aria-live="assertive"
          style={{
            marginBottom: '2rem',
            padding: '1.5rem',
            border: '2px solid #B91C1C',
            borderRadius: 'var(--radius-md)',
            background: '#FEF2F2',
            color: '#7F1D1D',
          }}
        >
          <h2 style={{ fontSize: '1.4rem', marginBottom: '0.65rem' }}>
            Immediate support is important
          </h2>

          <p style={{ fontSize: '1rem', fontWeight: 600, lineHeight: 1.6 }}>
            {urgentSafety.message}
          </p>

          <ul style={{ margin: '0.85rem 0 0 1.25rem', lineHeight: 1.7 }}>
            {urgentSafety.guidance?.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Hero Overview Card */}
      <div
        className="glass-card"
        style={{
          marginBottom: '2rem',
          background: 'linear-gradient(135deg, rgba(255, 255, 255, 0.95) 0%, rgba(247, 245, 252, 0.9) 100%)',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            flexWrap: 'wrap',
            gap: '1.25rem',
            marginBottom: '1.5rem',
          }}
        >
          <div>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                color: 'var(--text-muted)',
                fontSize: '0.82rem',
                marginBottom: '0.4rem',
              }}
            >
              <Calendar size={14} />
              <span>
                {data.created_at
                  ? new Date(data.created_at).toLocaleString()
                  : 'Just now'}
              </span>
              <span>•</span>
              <span>Analysis #{data.id}</span>
            </div>

            <h1 style={{ fontSize: '2rem', color: 'var(--deep-purple)' }}>
              Emotional Tone Synthesis
            </h1>
          </div>

          <div
            style={{
              display: 'flex',
              gap: '0.75rem',
              alignItems: 'center',
              flexWrap: 'wrap',
            }}
          >
            <EmotionBadge emotion={data.primary_emotion} size="lg" />

            <div
              aria-label="Overall sentiment from VADER"
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: '0.25rem',
                alignItems: 'flex-start',
              }}
            >
              <span
                style={{
                  fontSize: '0.72rem',
                  fontWeight: 700,
                  color: 'var(--text-muted)',
                  textTransform: 'uppercase',
                }}
              >
                Overall sentiment · VADER
              </span>

              <SentimentIndicator
                sentiment={data.sentiment}
                compound={data.compound_score}
                size="lg"
              />
            </div>
          </div>
        </div>

        {/* Original and Processed Text */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 320px), 1fr))',
            gap: '1.25rem',
          }}
        >
          <div
            style={{
              background: 'var(--surface)',
              padding: '1.25rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--lavender-border)',
            }}
          >
            <div
              style={{
                fontSize: '0.8rem',
                fontWeight: 700,
                color: 'var(--text-muted)',
                textTransform: 'uppercase',
                marginBottom: '0.5rem',
              }}
            >
              Original Input Text
            </div>

            <p
              style={{
                fontSize: '0.95rem',
                color: 'var(--text-main)',
                fontStyle: 'italic',
                lineHeight: '1.6',
              }}
            >
              "{data.original_text}"
            </p>
          </div>

          <div
            style={{
              background: 'var(--lavender-soft)',
              padding: '1.25rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--lavender-border)',
            }}
          >
            <div
              style={{
                fontSize: '0.8rem',
                fontWeight: 700,
                color: 'var(--primary)',
                textTransform: 'uppercase',
                marginBottom: '0.5rem',
              }}
            >
              NLP Processed & Normalized Representation
            </div>

            <p
              style={{
                fontSize: '0.9rem',
                color: 'var(--text-secondary)',
                lineHeight: '1.6',
              }}
            >
              {data.processed_text || data.original_text}
            </p>
          </div>
        </div>
      </div>

      {/* Emotion and Sentiment Metrics */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 360px), 1fr))',
          gap: '2rem',
          marginBottom: '2rem',
        }}
      >
        {/* Emotion Breakdown */}
        <div className="glass-card">
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginBottom: '1.25rem',
            }}
          >
            <h3 style={{ fontSize: '1.2rem' }}>Emotion Breakdown</h3>

            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              {transformer?.available
                ? 'Max mapped sigmoid score'
                : 'Normalized baseline likelihood'}
            </span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {sortedEmotions.map(([emotionKey, score]) => {
              const pct = Math.round(score * 100);
              const color = EMOTION_BAR_COLORS[emotionKey] || '#6C5FA7';

              return (
                <div key={emotionKey}>
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: '0.88rem',
                      fontWeight: 600,
                      marginBottom: '0.35rem',
                    }}
                  >
                    <span style={{ textTransform: 'capitalize', color: 'var(--text-main)' }}>
                      {emotionKey}
                    </span>

                    <span style={{ color }}>{pct}%</span>
                  </div>

                  <div
                    style={{
                      width: '100%',
                      height: '8px',
                      background: 'var(--lavender-light)',
                      borderRadius: '4px',
                      overflow: 'hidden',
                    }}
                  >
                    <div
                      style={{
                        width: `${pct}%`,
                        height: '100%',
                        background: color,
                        borderRadius: '4px',
                        transition: 'width 0.8s ease-in-out',
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Sentiment Metrics */}
        <div className="glass-card">
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginBottom: '1.25rem',
            }}
          >
            <h3 style={{ fontSize: '1.2rem' }}>Sentiment Polarities (VADER)</h3>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Valence Metrics
            </span>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(2, 1fr)',
              gap: '1rem',
              marginBottom: '1.5rem',
            }}
          >
            {[
              {
                label: 'POSITIVE RATIO',
                value: data.positive_score,
                color: '#047857',
                background: '#ECFDF5',
                border: '#A7F3D0',
              },
              {
                label: 'NEGATIVE RATIO',
                value: data.negative_score,
                color: '#B91C1C',
                background: '#FEF2F2',
                border: '#FECACA',
              },
              {
                label: 'NEUTRAL RATIO',
                value: data.neutral_score,
                color: '#475569',
                background: '#F8FAFC',
                border: '#E2E8F0',
              },
            ].map((metric) => (
              <div
                key={metric.label}
                style={{
                  background: metric.background,
                  padding: '1rem',
                  borderRadius: 'var(--radius-md)',
                  border: `1px solid ${metric.border}`,
                  textAlign: 'center',
                }}
              >
                <div
                  style={{
                    fontSize: '0.78rem',
                    fontWeight: 700,
                    color: metric.color,
                  }}
                >
                  {metric.label}
                </div>

                <div
                  style={{
                    fontSize: '1.5rem',
                    fontWeight: 800,
                    color: metric.color,
                  }}
                >
                  {((metric.value || 0) * 100).toFixed(1)}%
                </div>
              </div>
            ))}

            <div
              style={{
                background: 'var(--lavender-soft)',
                padding: '1rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--lavender-border)',
                textAlign: 'center',
              }}
            >
              <div
                style={{
                  fontSize: '0.78rem',
                  fontWeight: 700,
                  color: 'var(--primary)',
                }}
              >
                COMPOUND SCORE
              </div>

              <div
                style={{
                  fontSize: '1.5rem',
                  fontWeight: 800,
                  color: 'var(--primary)',
                }}
              >
                {(data.compound_score || 0) > 0
                  ? `+${data.compound_score.toFixed(2)}`
                  : (data.compound_score || 0).toFixed(2)}
              </div>
            </div>
          </div>

          {data.explanation?.emotion_explanation && (
            <div
              style={{
                background: 'var(--surface-alt)',
                borderLeft: '3px solid var(--primary-light)',
                padding: '0.85rem 1rem',
                borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
                fontSize: '0.85rem',
                color: 'var(--text-secondary)',
              }}
            >
              <strong>AI Model Insight:</strong>{' '}
              {data.explanation.emotion_explanation}
            </div>
          )}
        </div>
      </div>

      {/* Baseline and Transformer Comparison */}
      <section className="glass-card" style={{ marginBottom: '2rem' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            gap: '1rem',
            flexWrap: 'wrap',
            marginBottom: '1rem',
          }}
        >
          <div>
            <h3 style={{ fontSize: '1.2rem', marginBottom: '0.3rem' }}>
              Baseline and transformer comparison
            </h3>

            <p
              style={{
                color: 'var(--text-secondary)',
                fontSize: '0.88rem',
                margin: 0,
              }}
            >
              Sentiment remains the VADER baseline; emotion results use a fine-tuned model only when its checkpoint is available.
            </p>
          </div>

          <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
            Active:{' '}
            {transformer?.available
              ? transformer.model?.architecture || 'Transformer'
              : 'Lexical baseline'}
          </span>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))',
            gap: '1.25rem',
          }}
        >
          <div style={{ borderLeft: '3px solid var(--primary)', paddingLeft: '0.9rem' }}>
            <div
              style={{
                color: 'var(--text-muted)',
                fontSize: '0.78rem',
                fontWeight: 700,
                textTransform: 'uppercase',
              }}
            >
              Lexical baseline
            </div>

            <strong
              style={{
                display: 'block',
                marginTop: '0.35rem',
                textTransform: 'capitalize',
              }}
            >
              {baseline?.primary_emotion || 'Unavailable in this saved record'}
            </strong>
          </div>

          <div style={{ borderLeft: '3px solid #0F766E', paddingLeft: '0.9rem' }}>
            <div
              style={{
                color: 'var(--text-muted)',
                fontSize: '0.78rem',
                fontWeight: 700,
                textTransform: 'uppercase',
              }}
            >
              GoEmotions transformer
            </div>

            <strong
              style={{
                display: 'block',
                marginTop: '0.35rem',
                textTransform: 'capitalize',
              }}
            >
              {transformer?.available
                ? (hasThresholdPredictions ? data.primary_emotion : 'No label passed threshold')
                : 'Not active; baseline used'}
            </strong>

            {!hasThresholdPredictions &&
              transformer?.available &&
              transformerTopCandidates.length > 0 && (
                <span
                  style={{
                    display: 'block',
                    color: 'var(--text-muted)',
                    fontSize: '0.82rem',
                    marginTop: '0.25rem',
                  }}
                >
                  Top candidates are shown below and did not pass threshold.
                </span>
              )}

            {transformer?.available &&
              typeof transformer.threshold === 'number' && (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                  Decision threshold: {(transformer.threshold * 100).toFixed(0)}%
                </span>
              )}
          </div>
        </div>
      </section>

      {/* AI Emotion Analysis */}
      <section className="glass-card" style={{ marginBottom: '2rem' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
            gap: '1rem',
            flexWrap: 'wrap',
            marginBottom: '1.25rem',
          }}
        >
          <div>
            <h2 style={{ fontSize: '1.3rem', marginBottom: '0.25rem' }}>
              AI Emotion Analysis
            </h2>

            <span style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>
              {transformer?.available
                ? `Model: ${transformer.model?.name || transformer.model?.architecture || 'Transformer'}`
                : 'Transformer checkpoint unavailable'}
            </span>
          </div>

          {transformer?.available && (
            <span style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>
              Sigmoid scores; not calibrated confidence
            </span>
          )}
        </div>

        {transformer?.available ? (
          <>
            {transformerTopCandidates.length > 0 && (
              <>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem', marginTop: 0 }}>
                  Top three GoEmotions scores used to select recommendations:
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem', marginBottom: '1rem' }}>
                  {transformerTopCandidates.map(({ emotion, confidence }) => (
                    <span className="rec-category" key={emotion}>
                      {emotion} · {(confidence * 100).toFixed(1)}%
                    </span>
                  ))}
                </div>
              </>
            )}

            {hasThresholdPredictions ? (
              <>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem', marginTop: 0 }}>
                  Emotions meeting the {(transformer.threshold * 100).toFixed(0)}% decision threshold:
                </p>

                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 230px), 1fr))',
                    gap: '0.9rem 1.5rem',
                  }}
                >
                  {transformerPredictions.map(({ emotion, confidence }) => (
                    <div key={emotion}>
                      <div
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          gap: '0.75rem',
                          marginBottom: '0.3rem',
                          fontSize: '0.88rem',
                        }}
                      >
                        <strong style={{ textTransform: 'capitalize' }}>{emotion}</strong>
                        <span>{(confidence * 100).toFixed(1)}%</span>
                      </div>

                      <div
                        style={{
                          height: '7px',
                          background: 'var(--lavender-light)',
                          borderRadius: '4px',
                          overflow: 'hidden',
                        }}
                      >
                        <div
                          style={{
                            width: `${Math.min(100, confidence * 100)}%`,
                            height: '100%',
                            background: '#0F766E',
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : transformerTopCandidates.length ? (
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
                No emotion passed the decision threshold; recommendations use the top three scores shown above.
              </p>
            ) : (
              <p style={{ color: 'var(--text-secondary)' }}>
                No emotion labels met the configured threshold, and no emotion scores are available for candidate display.
              </p>
            )}
          </>
        ) : (
          <div
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.7rem',
              padding: '0.9rem 1rem',
              background: 'var(--surface)',
              border: '1px solid var(--lavender-border)',
              borderRadius: 'var(--radius-sm)',
              color: 'var(--text-secondary)',
              fontSize: '0.88rem',
            }}
          >
            <Info
              size={18}
              style={{ color: 'var(--primary)', flexShrink: 0, marginTop: '2px' }}
            />

            <span>
              {transformer?.message ||
                'The fine-tuned GoEmotions checkpoint was not active for this analysis. The displayed emotion scores come from the existing lexical baseline.'}
            </span>
          </div>
        )}
      </section>

      {/* Personalized Recommendations and Feedback */}
      {!urgentSafety?.triggered && (
        <div style={{ marginTop: '3rem' }}>
          <div style={{ marginBottom: '1.5rem' }}>
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.4rem',
                color: 'var(--primary)',
                fontWeight: 600,
                fontSize: '0.85rem',
                marginBottom: '0.35rem',
              }}
            >
              <Sparkles size={16} /> Personalized Supportive Activities
            </div>

            <h2 style={{ fontSize: '1.8rem' }}>
              Recommended Self-Care & Mindful Actions
            </h2>

            <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem' }}>
              Carefully curated practices tailored to support you based on the detected emotion of{' '}
              <strong>{data.primary_emotion}</strong>.
            </p>
          </div>

          <div className="recommendations-grid">
            {Array.isArray(data.recommendations) &&
              data.recommendations.map((rec, index) => {
                const key = String(rec.id || rec.recommendation_id || index);

                const form = feedbackForms[key] || {
                  is_helpful: null,
                  rating: 5,
                  comment: '',
                };

                const status = feedbackStatus[key] || {};

                return (
                  <div key={key} className="rec-card">
                    {rec.emotion && (
                      <span className="rec-emotion">
                        {rec.emotion}
                        {typeof rec.emotion_score === 'number'
                          ? ` · ${(rec.emotion_score * 100).toFixed(1)}%`
                          : ''}
                      </span>
                    )}
                    <span className="rec-category">{rec.category}</span>

                    <h3 className="rec-title">{rec.title}</h3>

                    <p className="rec-description">{rec.description}</p>

                    {Array.isArray(rec.action_steps) &&
                      rec.action_steps.length > 0 && (
                        <div style={{ marginTop: '0.5rem' }}>
                          <div
                            style={{
                              fontSize: '0.8rem',
                              fontWeight: 700,
                              color: 'var(--text-muted)',
                              textTransform: 'uppercase',
                              marginBottom: '0.4rem',
                            }}
                          >
                            Suggested Steps:
                          </div>

                          <ul className="rec-steps">
                            {rec.action_steps.map((step, stepIndex) => (
                              <li key={stepIndex}>{step}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                    {/* Feedback Form */}
                    <div
                      style={{
                        marginTop: '1.5rem',
                        paddingTop: '1.25rem',
                        borderTop: '1px solid var(--lavender-border)',
                      }}
                    >
                      <h4 style={{ marginBottom: '0.75rem', fontSize: '1rem' }}>
                        Was this recommendation helpful?
                      </h4>

                      {/* Helpful / Not Helpful */}
                      <div
                        style={{
                          display: 'flex',
                          gap: '0.75rem',
                          flexWrap: 'wrap',
                          marginBottom: '1rem',
                        }}
                      >
                        <button
                          type="button"
                          onClick={() => updateFeedback(key, 'is_helpful', true)}
                          aria-pressed={form.is_helpful === true}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '0.4rem',
                            padding: '0.6rem 1rem',
                            borderRadius: '8px',
                            border: form.is_helpful === true
                              ? '2px solid #059669'
                              : '1px solid var(--lavender-border)',
                            background: form.is_helpful === true
                              ? '#ECFDF5'
                              : 'var(--surface)',
                            color: '#047857',
                            cursor: 'pointer',
                            fontWeight: 600,
                          }}
                        >
                          <ThumbsUp size={16} /> Helpful
                        </button>

                        <button
                          type="button"
                          onClick={() => updateFeedback(key, 'is_helpful', false)}
                          aria-pressed={form.is_helpful === false}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '0.4rem',
                            padding: '0.6rem 1rem',
                            borderRadius: '8px',
                            border: form.is_helpful === false
                              ? '2px solid #DC2626'
                              : '1px solid var(--lavender-border)',
                            background: form.is_helpful === false
                              ? '#FEF2F2'
                              : 'var(--surface)',
                            color: '#B91C1C',
                            cursor: 'pointer',
                            fontWeight: 600,
                          }}
                        >
                          <ThumbsDown size={16} /> Not Helpful
                        </button>
                      </div>

                      {/* Rating */}
                      <label
                        style={{
                          display: 'block',
                          fontSize: '0.88rem',
                          fontWeight: 600,
                          marginBottom: '0.5rem',
                        }}
                      >
                        Rate this recommendation
                      </label>

                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.5rem',
                          marginBottom: '1rem',
                        }}
                      >
                        {[1, 2, 3, 4, 5].map((star) => (
                          <button
                            key={star}
                            type="button"
                            onClick={() => updateFeedback(key, 'rating', star)}
                            aria-label={`Rate ${star} out of 5`}
                            aria-pressed={form.rating === star}
                            style={{
                              border: 'none',
                              background: 'transparent',
                              padding: '0.15rem',
                              cursor: 'pointer',
                              color: star <= form.rating ? '#F59E0B' : '#CBD5E1',
                            }}
                          >
                            <Star
                              size={25}
                              fill={star <= form.rating ? '#F59E0B' : 'none'}
                            />
                          </button>
                        ))}

                        <span
                          style={{
                            color: 'var(--text-muted)',
                            fontSize: '0.85rem',
                          }}
                        >
                          {form.rating}/5
                        </span>
                      </div>

                      {/* Optional Comment */}
                      <label
                        htmlFor={`feedback-comment-${key}`}
                        style={{
                          display: 'block',
                          fontSize: '0.88rem',
                          fontWeight: 600,
                          marginBottom: '0.5rem',
                        }}
                      >
                        Additional comments (optional)
                      </label>

                      <textarea
                        id={`feedback-comment-${key}`}
                        rows={3}
                        maxLength={1000}
                        value={form.comment}
                        onChange={(event) =>
                          updateFeedback(key, 'comment', event.target.value)
                        }
                        placeholder="Share your thoughts about this recommendation..."
                        style={{
                          width: '100%',
                          boxSizing: 'border-box',
                          padding: '0.8rem',
                          borderRadius: '8px',
                          border: '1px solid var(--lavender-border)',
                          background: 'var(--surface)',
                          color: 'var(--text-main)',
                          resize: 'vertical',
                          font: 'inherit',
                          fontSize: '0.9rem',
                          marginBottom: '0.75rem',
                        }}
                      />

                      {/* Submit Button */}
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={status.loading || !!status.success}
                        onClick={() => handleFeedbackSubmit(rec, index)}
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          gap: '0.5rem',
                          opacity: status.loading || status.success ? 0.7 : 1,
                          cursor: status.loading || status.success ? 'not-allowed' : 'pointer',
                        }}
                      >
                        <Send size={15} />
                        {status.loading
                          ? 'Submitting...'
                          : status.success
                            ? 'Feedback Submitted'
                            : 'Submit Feedback'}
                      </button>

                      {status.error && (
                        <p
                          role="alert"
                          style={{
                            color: '#DC2626',
                            fontSize: '0.85rem',
                            marginTop: '0.75rem',
                          }}
                        >
                          {status.error}
                        </p>
                      )}

                      {status.success && (
                        <p
                          role="status"
                          style={{
                            color: '#047857',
                            fontSize: '0.85rem',
                            fontWeight: 600,
                            marginTop: '0.75rem',
                          }}
                        >
                          ✓ {status.success}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
          </div>
        </div>
      )}

      {!urgentSafety?.triggered && (
        <section className="pilot-results-invite">
          <div>
            <h2>Help us evaluate the pilot</h2>
            <p>
              After reviewing your analysis and recommendations, share a
              confidential rating of your experience.
            </p>
          </div>
          <Link to="/pilot-evaluation" className="btn-primary">
            <ClipboardCheck size={17} /> Give pilot feedback
          </Link>
        </section>
      )}

      {/* Disclaimer */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '0.75rem',
          background: 'var(--surface)',
          border: '1px solid var(--lavender-border)',
          borderRadius: 'var(--radius-md)',
          padding: '1rem 1.25rem',
          marginTop: '3rem',
          fontSize: '0.85rem',
          color: 'var(--text-muted)',
        }}
      >
        <Info
          size={20}
          style={{
            color: 'var(--primary)',
            flexShrink: 0,
            marginTop: '2px',
          }}
        />

        <div>
          <strong>AI Emotion Estimate Notice:</strong> Emotional tone detection is an automated computational estimate based on textual vocabulary and syntactic patterns. Real human emotions are complex, nuanced, and subjective. Use these reflections as a supportive prompt for personal mindfulness rather than clinical evaluation.
        </div>
      </div>
    </div>
  );
};

export default ResultsPage;
