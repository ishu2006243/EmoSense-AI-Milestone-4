import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Download,
  HeartHandshake,
  LayoutDashboard,
  MessageSquareText,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Users,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import './AdminDashboard.css';

const CHART_COLORS = ['#6553bd', '#2f9d8f', '#efa844', '#e16b79', '#5388d8', '#9c6ade'];
const SENTIMENT_COLORS = { positive: '#2f9d8f', negative: '#e16b79', neutral: '#efa844' };
const PILOT_QUESTIONS = {
  emotion_analysis_relevance: 'Emotion analysis relevance',
  recommendation_relevance: 'Recommendation relevance',
  recommendation_understandability: 'Recommendation clarity',
  recommendation_practicality: 'Recommendation practicality',
  recommendation_would_use_again: 'Would use again',
  ease_of_use: 'Ease of use',
  interface_experience: 'Interface experience',
  overall_satisfaction: 'Overall satisfaction',
};

function EmptyState({ children = 'No records are available yet.' }) {
  return <div className="admin-empty">{children}</div>;
}

function Panel({ title, subtitle, children, className = '' }) {
  return (
    <section className={`admin-panel ${className}`}>
      <div className="admin-panel-heading">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      {children}
    </section>
  );
}

function MetricCard({ label, value, detail, Icon, tone = 'violet' }) {
  return (
    <article className="admin-metric-card">
      <div className={`admin-metric-icon ${tone}`}><Icon size={20} /></div>
      <div>
        <p>{label}</p>
        <strong>{value}</strong>
        {detail && <span>{detail}</span>}
      </div>
    </article>
  );
}

function ChartEmpty({ children }) {
  return <EmptyState>{children || 'No data to chart yet.'}</EmptyState>;
}

export default function AdminDashboard() {
  const [overview, setOverview] = useState(null);
  const [emotions, setEmotions] = useState(null);
  const [sentiments, setSentiments] = useState(null);
  const [analysisTrends, setAnalysisTrends] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [pilot, setPilot] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [userRows, setUserRows] = useState(null);
  const [userLoading, setUserLoading] = useState(true);
  const [userError, setUserError] = useState('');
  const [userPage, setUserPage] = useState(1);
  const [userSearch, setUserSearch] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [userSort, setUserSort] = useState('desc');
  const [reportLoading, setReportLoading] = useState('');
  const [reportError, setReportError] = useState('');

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [
        overviewData,
        emotionData,
        sentimentData,
        trendData,
        feedbackData,
        pilotData,
      ] = await Promise.all([
        api.getAdminOverview(),
        api.getAdminEmotionAnalytics(),
        api.getAdminSentimentAnalytics(),
        api.getAdminAnalysisTrends(),
        api.getAdminFeedbackAnalytics(),
        api.getAdminPilotSummary(),
      ]);
      setOverview(overviewData);
      setEmotions(emotionData);
      setSentiments(sentimentData);
      setAnalysisTrends(trendData);
      setFeedback(feedbackData);
      setPilot(pilotData);
    } catch (requestError) {
      setError(requestError.message || 'Unable to load administrator analytics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    let active = true;
    setUserLoading(true);
    setUserError('');
    api.getAdminUsers({
      page: userPage,
      pageSize: 10,
      search: userSearch,
      sort: userSort,
    }).then((result) => {
      if (active) setUserRows(result);
    }).catch((requestError) => {
      if (active) setUserError(requestError.message || 'Unable to load users.');
    }).finally(() => {
      if (active) setUserLoading(false);
    });
    return () => { active = false; };
  }, [userPage, userSearch, userSort]);

  const emotionData = emotions?.emotion_distribution || [];
  const sentimentData = sentiments?.sentiment_distribution || [];
  const analysisData = analysisTrends?.analysis_trends || [];
  const ratingData = useMemo(
    () => Object.entries(feedback?.rating_distribution || {})
      .map(([rating, count]) => ({ rating: `${rating} star`, count })),
    [feedback]
  );
  const pilotAverageData = useMemo(
    () => Object.entries(pilot?.rating_averages || {})
      .filter(([, value]) => value !== null)
      .map(([key, value]) => ({ question: PILOT_QUESTIONS[key] || key, score: value })),
    [pilot]
  );

  const handleSearch = (event) => {
    event.preventDefault();
    setUserPage(1);
    setUserSearch(searchInput.trim());
  };

  const downloadReport = async (kind) => {
    setReportLoading(kind);
    setReportError('');
    try {
      await api.downloadAdminReport(kind);
    } catch (requestError) {
      setReportError(requestError.message || 'Unable to download this report.');
    } finally {
      setReportLoading('');
    }
  };

  const reportButtons = [
    ['users', 'User statistics'],
    ['emotions', 'Emotion analytics'],
    ['feedback', 'Feedback analytics'],
    ['pilot', 'Pilot evaluation'],
  ];

  if (loading) {
    return <div className="admin-loading"><span className="admin-spinner" /> Loading administrator dashboard…</div>;
  }

  if (error && !overview) {
    return (
      <div className="admin-load-error">
        <ShieldCheck size={28} />
        <h1>Unable to load the admin dashboard</h1>
        <p>{error}</p>
        <button className="admin-button primary" onClick={loadDashboard}>Try again</button>
      </div>
    );
  }

  return (
    <div className="admin-page">
      <aside className="admin-sidebar">
        <div className="admin-sidebar-brand"><span><ShieldCheck size={19} /></span> Admin workspace</div>
        <p className="admin-sidebar-label">WORKSPACE</p>
        <a href="#overview" className="admin-side-link active"><LayoutDashboard size={17} /> Overview</a>
        <a href="#users" className="admin-side-link"><Users size={17} /> User management</a>
        <a href="#emotions" className="admin-side-link"><BarChart3 size={17} /> Emotion analytics</a>
        <a href="#feedback" className="admin-side-link"><MessageSquareText size={17} /> Feedback analytics</a>
        <a href="#pilot" className="admin-side-link"><HeartHandshake size={17} /> Pilot evaluation</a>
        <a href="#reports" className="admin-side-link"><Download size={17} /> Reports</a>
        <div className="admin-sidebar-note">
          <ShieldCheck size={17} />
          <span>Restricted admin workspace. Sensitive analysis text is not shown.</span>
        </div>
      </aside>

      <main className="admin-content">
        <header className="admin-topbar">
          <div className="admin-breadcrumb">Workspace <span>/</span> Admin</div>
          <div className="admin-status"><span /> Live database data</div>
        </header>

        <div className="admin-heading-row" id="overview">
          <div>
            <p className="admin-eyebrow">OVERVIEW</p>
            <h1>EmoSense-AI Admin Dashboard</h1>
            <p className="admin-page-description">A clear view of product activity, user feedback, and pilot outcomes.</p>
          </div>
          <button className="admin-button" onClick={loadDashboard}><Activity size={16} /> Refresh data</button>
        </div>
        {error && <div className="admin-inline-error" role="alert">{error}</div>}

        <div className="admin-metrics">
          <MetricCard label="Registered users" value={overview?.total_users ?? 0} Icon={Users} tone="violet" />
          <MetricCard label="Emotion analyses" value={overview?.total_analyses ?? 0} Icon={Activity} tone="blue" />
          <MetricCard label="Recommendation feedback" value={overview?.total_feedback ?? 0} Icon={MessageSquareText} tone="amber" />
          <MetricCard label="Pilot submissions" value={overview?.total_pilot_submissions ?? 0} Icon={HeartHandshake} tone="green" />
          <MetricCard
            label="Average feedback rating"
            value={overview?.average_feedback_rating == null ? '—' : `${overview.average_feedback_rating} / 5`}
            Icon={SlidersHorizontal}
            tone="blue"
          />
          <MetricCard
            label="Pilot satisfaction"
            value={overview?.pilot_satisfaction_percentage == null ? 'Not evaluated' : `${overview.pilot_satisfaction_percentage}%`}
            detail={overview?.pilot_satisfaction_target_met === null ? '80% target not yet evaluated' : `80% target ${overview?.pilot_satisfaction_target_met ? 'met' : 'in progress'}`}
            Icon={HeartHandshake}
            tone="green"
          />
        </div>

        <Panel title="Emotion analytics" subtitle="Aggregated analysis outcomes; submitted text is never included." className="admin-section" >
          <div className="admin-chart-grid">
            <div className="admin-chart-card" id="emotions">
              <h3>Emotion distribution</h3>
              {emotionData.length ? (
                <>
                  <div className="admin-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie data={emotionData} dataKey="count" nameKey="emotion" innerRadius={58} outerRadius={88} paddingAngle={3}>
                          {emotionData.map((item, index) => <Cell key={item.emotion} fill={CHART_COLORS[index % CHART_COLORS.length]} />)}
                        </Pie>
                        <Tooltip />
                        <Legend />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="admin-chart-caption">
                    Most frequent: <strong>{emotions?.most_frequent_emotion || '—'}</strong>
                  </p>
                </>
              ) : <ChartEmpty />}
            </div>
            <div className="admin-chart-card">
              <h3>Sentiment distribution</h3>
              {sentimentData.length ? (
                <div className="admin-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={sentimentData} margin={{ top: 8, right: 12, left: -18, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="sentiment" tickLine={false} axisLine={false} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar dataKey="count" name="Analyses" radius={[6, 6, 0, 0]}>
                        {sentimentData.map((item) => <Cell key={item.sentiment} fill={SENTIMENT_COLORS[item.sentiment] || '#6553bd'} />)}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : <ChartEmpty />}
            </div>
            <div className="admin-chart-card wide">
              <h3>Analysis activity trends</h3>
              {analysisData.length ? (
                <div className="admin-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={analysisData} margin={{ top: 8, right: 16, left: -18, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="date" tickLine={false} axisLine={false} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Line type="monotone" dataKey="count" name="Analyses" stroke="#6553bd" strokeWidth={3} dot={{ r: 3 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : <ChartEmpty />}
            </div>
          </div>
        </Panel>

        <Panel title="User management" subtitle={`${userRows?.total ?? 0} registered accounts`} className="admin-section" >
          <div className="admin-user-toolbar" id="users">
            <form className="admin-search" onSubmit={handleSearch}>
              <Search size={17} />
              <input
                type="search"
                placeholder="Search name or email"
                aria-label="Search users by name or email"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <button type="submit">Search</button>
            </form>
            <label className="admin-sort">
              Registration date
              <select value={userSort} onChange={(event) => { setUserPage(1); setUserSort(event.target.value); }}>
                <option value="desc">Newest first</option>
                <option value="asc">Oldest first</option>
              </select>
            </label>
          </div>
          {userError && <div className="admin-inline-error" role="alert">{userError}</div>}
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr><th>User</th><th>Email</th><th>Registered</th><th>Analyses</th></tr>
              </thead>
              <tbody>
                {userLoading ? (
                  <tr><td colSpan="4" className="admin-table-message">Loading users…</td></tr>
                ) : userRows?.items?.length ? userRows.items.map((user) => (
                  <tr key={user.id}>
                    <td><span className="admin-user-name"><span>{user.name?.slice(0, 1)?.toUpperCase() || 'U'}</span>{user.name}</span></td>
                    <td>{user.email}</td>
                    <td>{user.created_at ? new Date(user.created_at).toLocaleDateString() : '—'}</td>
                    <td><span className="admin-count-pill">{user.analysis_count}</span></td>
                  </tr>
                )) : (
                  <tr><td colSpan="4" className="admin-table-message">No users match this search.</td></tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="admin-pagination">
            <span>
              {userRows?.total ? `Page ${userRows.page} of ${userRows.total_pages} · ${userRows.total} users` : 'No users to display'}
            </span>
            <div>
              <button aria-label="Previous page" disabled={userPage <= 1 || userLoading} onClick={() => setUserPage((page) => page - 1)}><ChevronLeft size={17} /></button>
              <button aria-label="Next page" disabled={userPage >= (userRows?.total_pages || 1) || userLoading} onClick={() => setUserPage((page) => page + 1)}><ChevronRight size={17} /></button>
            </div>
          </div>
        </Panel>

        <Panel title="Recommendation feedback" subtitle="Aggregated helpfulness and rating trends." className="admin-section" >
          <div className="admin-feedback-summary" id="feedback">
            <div><span>Total submissions</span><strong>{feedback?.total_feedback ?? 0}</strong></div>
            <div><span>Average rating</span><strong>{feedback?.average_rating == null ? '—' : `${feedback.average_rating} / 5`}</strong></div>
            <div><span>Helpful responses</span><strong>{feedback?.helpful_count ?? 0}</strong></div>
          </div>
          {feedback?.total_feedback ? (
            <div className="admin-chart-grid">
              <div className="admin-chart-card">
                <h3>Helpful vs. not helpful</h3>
                <div className="admin-chart compact">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={feedback.helpful_distribution} dataKey="count" nameKey="label" innerRadius={50} outerRadius={78}>
                        <Cell fill="#2f9d8f" /><Cell fill="#e16b79" />
                      </Pie>
                      <Tooltip /><Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="admin-chart-card">
                <h3>Rating distribution</h3>
                <div className="admin-chart compact">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={ratingData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="rating" tickLine={false} axisLine={false} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar dataKey="count" name="Responses" fill="#6553bd" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="admin-chart-card wide">
                <h3>Feedback submissions over time</h3>
                {feedback.feedback_trends?.length ? (
                  <div className="admin-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={feedback.feedback_trends} margin={{ top: 8, right: 16, left: -18, bottom: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="date" tickLine={false} axisLine={false} />
                        <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                        <Tooltip />
                        <Line type="monotone" dataKey="count" name="Feedback" stroke="#2f9d8f" strokeWidth={3} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : <ChartEmpty />}
              </div>
            </div>
          ) : <ChartEmpty>Feedback analytics will appear after the first submission.</ChartEmpty>}
        </Panel>

        <Panel title="Pilot evaluation" subtitle="De-identified, consented aggregate results only." className="admin-section" >
          {!pilot?.total_responses ? (
            <div id="pilot">
              <EmptyState>No consented pilot responses yet. The 80% satisfaction target has not yet been evaluated.</EmptyState>
              <div className="admin-target-track"><span style={{ width: '0%' }} /></div>
              <p className="admin-target-caption">80% satisfaction target · Not evaluated</p>
            </div>
          ) : (
            <>
              <div className="admin-pilot-topline" id="pilot">
                <div>
                  <span>{pilot.participant_count} participants · {pilot.total_responses} responses</span>
                  <strong>{pilot.satisfaction_percentage}% <small>giving 4 or 5</small></strong>
                </div>
                <span className={`admin-target-badge ${pilot.satisfaction_target_met ? 'met' : ''}`}>
                  {pilot.satisfaction_target_met ? '80% target reached' : 'Target: 80% satisfaction'}
                </span>
              </div>
              <div className="admin-target-track"><span style={{ width: `${pilot.target_progress_percentage}%` }} /></div>
              <p className="admin-target-caption">{pilot.target_progress_percentage}% progress toward the 80% satisfaction target</p>
              <div className="admin-pilot-averages">
                {pilotAverageData.map((entry) => (
                  <div key={entry.question}>
                    <span>{entry.question}</span>
                    <strong>{entry.score.toFixed(2)}<small> / 5</small></strong>
                  </div>
                ))}
              </div>
              {pilot.response_trends?.length > 0 && (
                <div className="admin-chart-card admin-pilot-trend">
                  <h3>Evaluation response trends</h3>
                  <div className="admin-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={pilot.response_trends} margin={{ top: 8, right: 16, left: -18, bottom: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="date" tickLine={false} axisLine={false} />
                        <YAxis yAxisId="left" allowDecimals={false} tickLine={false} axisLine={false} />
                        <YAxis yAxisId="right" orientation="right" domain={[0, 5]} tickLine={false} axisLine={false} />
                        <Tooltip />
                        <Legend />
                        <Line yAxisId="left" type="monotone" dataKey="count" name="Responses" stroke="#6553bd" strokeWidth={3} />
                        <Line yAxisId="right" type="monotone" dataKey="average_satisfaction" name="Average satisfaction" stroke="#efa844" strokeWidth={3} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </>
          )}
        </Panel>

        <Panel title="Reports" subtitle="Download admin-only aggregate reports. Analysis text and confidential written responses are excluded." className="admin-section">
          <div className="admin-report-grid" id="reports">
            {reportButtons.map(([kind, label]) => (
              <button key={kind} className="admin-report-button" disabled={!!reportLoading} onClick={() => downloadReport(kind)}>
                <span><Download size={17} /></span>
                <span>{reportLoading === kind ? 'Preparing…' : label}</span>
                <ChevronRight size={16} />
              </button>
            ))}
          </div>
          {reportError && <div className="admin-inline-error" role="alert">{reportError}</div>}
        </Panel>
        <footer className="admin-page-footer">EmoSense-AI · Authorized administrator access only</footer>
      </main>
    </div>
  );
}
