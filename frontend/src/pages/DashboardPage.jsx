import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { 
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend, LineChart, Line,
} from 'recharts';
import { 
  Activity, Smile, TrendingUp, PenTool, History, 
  Sparkles, ArrowRight, Calendar, AlertCircle 
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import StatCard from '../components/StatCard';
import EmotionBadge from '../components/EmotionBadge';
import SentimentIndicator from '../components/SentimentIndicator';
import LoadingSpinner from '../components/LoadingSpinner';

const EMOTION_COLORS = {
  happiness: '#10B981',
  sadness: '#3B82F6',
  anger: '#EF4444',
  fear: '#8B5CF6',
  surprise: '#F59E0B',
  neutral: '#64748B',
};

const SENTIMENT_COLORS = {
  positive: '#10B981',
  negative: '#EF4444',
  neutral: '#64748B',
};

export const DashboardPage = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchStats = async () => {
      try {
        setLoading(true);
        const data = await api.getDashboardStats();
        setStats(data);
      } catch (err) {
        setError(err.message || 'Failed to load dashboard metrics.');
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  if (loading) {
    return <LoadingSpinner text="Loading your emotional well-being metrics..." />;
  }

  if (error) {
    return (
      <div className="glass-card" style={{ maxWidth: '600px', margin: '3rem auto', textAlign: 'center' }}>
        <AlertCircle size={40} style={{ color: '#EF4444', margin: '0 auto 1rem' }} />
        <h3 style={{ marginBottom: '0.5rem' }}>Unable to Load Dashboard</h3>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>{error}</p>
        <button onClick={() => window.location.reload()} className="btn-primary">
          Retry Connection
        </button>
      </div>
    );
  }

  const hasAnalyses = stats && stats.total_analyses > 0;

  // Prepare chart data
  const emotionChartData = stats?.emotion_distribution
    ? Object.entries(stats.emotion_distribution).map(([emotion, count]) => ({
        name: emotion.charAt(0).toUpperCase() + emotion.slice(1),
        emotionKey: emotion.toLowerCase(),
        count,
      }))
    : [];

  const sentimentChartData = stats?.sentiment_distribution
    ? Object.entries(stats.sentiment_distribution).map(([sentiment, count]) => ({
        name: sentiment.charAt(0).toUpperCase() + sentiment.slice(1),
        sentimentKey: sentiment.toLowerCase(),
        value: count,
      }))
    : [];

  const detectedEmotionChartData = stats?.detected_emotion_distribution
    ? Object.entries(stats.detected_emotion_distribution).map(([emotion, count]) => ({
        name: emotion.charAt(0).toUpperCase() + emotion.slice(1),
        emotionKey: emotion.toLowerCase(),
        count,
      }))
    : [];

  const sentimentTrendData = stats?.sentiment_trends
    ? stats.sentiment_trends.map((trend) => ({
        date: trend.created_at ? trend.created_at.slice(0, 10) : 'Unknown',
        compound_score: trend.compound_score,
        sentiment: trend.sentiment,
      }))
    : [];

  return (
    <div>
      {/* Welcome Banner */}
      <div className="dashboard-welcome" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '2.5rem' }}>
        <div>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', color: 'var(--primary)', fontWeight: 600, fontSize: '0.9rem', marginBottom: '0.35rem' }}>
            <Sparkles size={16} /> Welcome to your personal sanctuary
          </div>
          <h1 style={{ fontSize: '2.2rem', color: 'var(--deep-purple)' }}>
            Hello, {user?.name || 'Friend'}
          </h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: '1rem' }}>
            Track emotional patterns, reflect with mindfulness, and discover personalized well-being recommendations.
          </p>
        </div>

        <Link to="/analyze" className="btn-primary" style={{ padding: '0.85rem 1.8rem' }}>
          <PenTool size={18} />
          <span>New Analysis</span>
        </Link>
      </div>

      {/* Top Stat Cards */}
      <div className="stats-grid">
        <StatCard
          title="Total Analyses"
          value={stats?.total_analyses || 0}
          subtitle="Reflections recorded"
          icon={Activity}
          color="#4A3E72"
          bg="#EBE5F8"
        />

        <StatCard
          title="Most Frequent Emotion"
          value={
            stats?.most_frequent_emotion && stats.most_frequent_emotion !== 'None yet'
              ? stats.most_frequent_emotion.charAt(0).toUpperCase() + stats.most_frequent_emotion.slice(1)
              : 'None yet'
          }
          subtitle="Dominant tone across records"
          icon={Smile}
          color="#10B981"
          bg="#ECFDF5"
        />

        <StatCard
          title="Positive Sentiment"
          value={stats?.sentiment_distribution?.positive || 0}
          subtitle={`${
            hasAnalyses
              ? Math.round(((stats.sentiment_distribution.positive || 0) / stats.total_analyses) * 100)
              : 0
          }% of total records`}
          icon={TrendingUp}
          color="#059669"
          bg="#ECFDF5"
        />
      </div>

      {!hasAnalyses ? (
        /* Empty State for New Account */
        <div className="empty-state" style={{ marginTop: '2rem' }}>
          <div className="empty-icon">
            <PenTool size={28} />
          </div>
          <h3>No Emotional Reflections Yet</h3>
          <p>
            You haven't analyzed any text yet. Share your thoughts, a recent journal entry, or how your day is going to unlock personalized emotional insights.
          </p>
          <Link to="/analyze" className="btn-primary">
            Start Your First Analysis <ArrowRight size={16} />
          </Link>
        </div>
      ) : (
        <>
          {/* Charts Row */}
          <div className="charts-row">
            {/* Emotion Breakdown Bar Chart */}
            <div className="chart-card">
              <div className="chart-title">
                <span>Primary Emotion Frequency</span>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>All analyses</span>
              </div>
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={emotionChartData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#62587A' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#62587A' }} />
                    <Tooltip 
                      contentStyle={{ background: '#FFFFFF', border: '1px solid #D8CEF0', borderRadius: '8px' }}
                      cursor={{ fill: 'rgba(108, 95, 167, 0.08)' }} 
                    />
                    <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                      {emotionChartData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={EMOTION_COLORS[entry.emotionKey] || '#6C5FA7'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="chart-card">
              <div className="chart-title">
                <span>AI Emotion Frequency</span>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Transformer detections</span>
              </div>
              {detectedEmotionChartData.length ? (
                <div style={{ width: '100%', height: 260 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={detectedEmotionChartData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#62587A' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#62587A' }} />
                      <Tooltip contentStyle={{ background: '#FFFFFF', border: '1px solid #D8CEF0', borderRadius: '8px' }} />
                      <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                        {detectedEmotionChartData.map((entry, index) => (
                          <Cell key={`ai-emotion-cell-${index}`} fill={EMOTION_COLORS[entry.emotionKey] || '#0F766E'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
                  No thresholded transformer emotion detections have been recorded yet.
                </p>
              )}
            </div>

            {/* Sentiment Breakdown Pie Chart */}
            <div className="chart-card">
              <div className="chart-title">
                <span>Sentiment Polarity</span>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Distribution</span>
              </div>
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={sentimentChartData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={80}
                      innerRadius={45}
                      paddingAngle={3}
                    >
                      {sentimentChartData.map((entry, index) => (
                        <Cell key={`sent-cell-${index}`} fill={SENTIMENT_COLORS[entry.sentimentKey] || '#64748B'} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ background: '#FFFFFF', border: '1px solid #D8CEF0', borderRadius: '8px' }} />
                    <Legend verticalAlign="bottom" height={36} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="chart-card">
              <div className="chart-title">
                <span>VADER Sentiment Trend</span>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Recent compound scores</span>
              </div>
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={sentimentTrendData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#62587A' }} />
                    <YAxis domain={[-1, 1]} tick={{ fontSize: 12, fill: '#62587A' }} />
                    <Tooltip contentStyle={{ background: '#FFFFFF', border: '1px solid #D8CEF0', borderRadius: '8px' }} />
                    <Line type="monotone" dataKey="compound_score" stroke="#6C5FA7" strokeWidth={2} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Recent Analyses List */}
          <div className="glass-card" style={{ padding: '1.75rem', marginTop: '2rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
              <h3 style={{ fontSize: '1.25rem' }}>Recent Reflections</h3>
              <Link to="/history" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', color: 'var(--primary)', fontWeight: 600, fontSize: '0.9rem' }}>
                View all history <ArrowRight size={15} />
              </Link>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              {stats.recent_analyses.map((item) => (
                <Link
                  key={item.id}
                  to={`/results/${item.id}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '1rem 1.25rem',
                    background: 'var(--surface)',
                    border: '1px solid var(--lavender-border)',
                    borderRadius: 'var(--radius-md)',
                    transition: 'all var(--transition-fast)',
                    flexWrap: 'wrap',
                    gap: '0.75rem',
                  }}
                  className="history-row-link"
                >
                  <div style={{ flex: '1 1 300px' }}>
                    <p style={{ fontWeight: 600, color: 'var(--text-main)', fontSize: '0.95rem', marginBottom: '0.25rem' }}>
                      "{item.original_text}"
                    </p>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      <Calendar size={13} />
                      <span>{item.created_at ? new Date(item.created_at).toLocaleString() : 'Recently'}</span>
                    </div>
                    <div style={{ marginTop: '0.35rem', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      <span>Model: {item.model_used || 'Lexical baseline'}</span>
                      {item.detected_emotions?.length > 0 && (
                        <span>
                          {' · AI emotions: '}
                          {item.detected_emotions.map(({ emotion, confidence }) => `${emotion} ${(confidence * 100).toFixed(0)}%`).join(', ')}
                        </span>
                      )}
                      {item.model_used !== 'Lexical baseline' && !item.detected_emotions?.length && (
                        <span> · No transformer label passed threshold</span>
                      )}
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <EmotionBadge emotion={item.primary_emotion} size="sm" />
                    <SentimentIndicator sentiment={item.sentiment} compound={item.compound_score} size="sm" />
                    <span style={{ color: 'var(--primary)', fontWeight: 600, fontSize: '0.85rem' }}>Details →</span>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export default DashboardPage;
