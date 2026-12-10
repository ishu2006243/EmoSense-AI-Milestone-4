const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

function clearUnauthorizedSession(token) {
  if (!token) return;
  localStorage.removeItem('emosense_token');
  localStorage.removeItem('emosense_user');
  window.dispatchEvent(new Event('auth:unauthorized'));
}

function extractErrorMessage(data, fallback) {
  if (typeof data.detail === 'string' && data.detail) return data.detail;

  if (Array.isArray(data.detail)) {
    const messages = data.detail
      .map((item) => item?.msg)
      .filter((message) => typeof message === 'string' && message);
    if (messages.length) return messages.join('; ');
  }

  if (Array.isArray(data) && typeof data[0]?.msg === 'string') {
    return data[0].msg;
  }

  return fallback;
}

async function responseErrorMessage(response, fallback) {
  const data = await response.json().catch(() => ({}));
  return extractErrorMessage(data, fallback);
}

/**
 * Universal API client for EmoSense AI
 */
async function request(endpoint, options = {}) {
  const token = localStorage.getItem('emosense_token');
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
    ...options.headers,
  };

  const url = `${API_BASE_URL}${endpoint}`;
  try {
    const response = await fetch(url, {
      ...options,
      headers,
    });

    if (response.status === 401) clearUnauthorizedSession(token);

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      const error = new Error(extractErrorMessage(data, 'An unexpected error occurred.'));
      error.status = response.status;
      throw error;
    }

    return data;
  } catch (error) {
    if (error.name === 'TypeError' && error.message.includes('fetch')) {
      throw new Error('Unable to connect to EmoSense backend. Please ensure the backend server is running.');
    }
    throw error;
  }
}

async function downloadFile(endpoint, filename) {
  const token = localStorage.getItem('emosense_token');
  if (!token) {
    throw new Error('Your session has expired. Please sign in again.');
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch (error) {
    if (error.name === 'TypeError' && error.message.includes('fetch')) {
      throw new Error('Unable to connect to EmoSense backend. Please ensure the backend server is running.');
    }
    throw error;
  }

  if (response.status === 401) {
    clearUnauthorizedSession(token);
    throw new Error(await responseErrorMessage(
      response,
      'Your session has expired. Please sign in again.'
    ));
  }

  if (!response.ok) {
    throw new Error(await responseErrorMessage(
      response,
      `Could not download ${filename}. Please try again.`
    ));
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const downloadLink = document.createElement('a');
  downloadLink.href = objectUrl;
  downloadLink.download = filename;
  downloadLink.style.display = 'none';
  document.body.appendChild(downloadLink);
  downloadLink.click();
  downloadLink.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
  return filename;
}

export const api = {
  // Auth
  register: (payload) => request('/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => request('/login', { method: 'POST', body: JSON.stringify(payload) }),
  getMe: () => request('/me', { method: 'GET' }),

  // Analysis
  analyze: (payload) => {
    if (!payload || payload.consent !== true) {
      return Promise.reject(new Error('Please provide your consent before analyzing your text.'));
    }
    return request('/analyze', { method: 'POST', body: JSON.stringify(payload) });
  },
  getHistory: (params = {}) => {
    const query = new URLSearchParams();
    if (params.sentiment) query.append('sentiment', params.sentiment);
    if (params.emotion) query.append('emotion', params.emotion);
    if (params.limit) query.append('limit', params.limit);
    if (params.offset) query.append('offset', params.offset);
    const queryString = query.toString();
    return request(`/analysis-history${queryString ? `?${queryString}` : ''}`, { method: 'GET' });
  },
  getRecord: (id) => request(`/analysis-history/${id}`, { method: 'GET' }),
  deleteRecord: (id) => request(`/analysis-history/${id}`, { method: 'DELETE' }),
  downloadCsv: () => downloadFile(
    '/analysis-history/export/csv',
    'analysis_history.csv'
  ),
  downloadPdf: () => downloadFile(
    '/analysis-history/export/pdf',
    'analysis_history.pdf'
  ),

  // Dashboard
  getDashboardStats: () => request('/dashboard/stats', { method: 'GET' }),

  // Admin
  getAdminOverview: () => request('/admin/overview', { method: 'GET' }),
  getAdminUsers: (params = {}) => {
    const query = new URLSearchParams({
      page: String(params.page || 1),
      page_size: String(params.pageSize || 20),
      sort: params.sort || 'desc',
    });
    if (params.search) query.set('search', params.search);
    return request(`/admin/users?${query.toString()}`, { method: 'GET' });
  },
  getAdminEmotionAnalytics: () => request('/admin/analytics/emotions', { method: 'GET' }),
  getAdminSentimentAnalytics: () => request('/admin/analytics/sentiment', { method: 'GET' }),
  getAdminAnalysisTrends: () => request('/admin/analytics/trends', { method: 'GET' }),
  getAdminFeedbackAnalytics: () => request('/admin/feedback/analytics', { method: 'GET' }),
  getAdminPilotSummary: () => request('/admin/pilot-evaluation/summary', { method: 'GET' }),
  downloadAdminReport: (kind) => {
    const reports = {
      users: ['users', 'user_statistics.csv'],
      emotions: ['emotions', 'emotion_analytics.csv'],
      feedback: ['feedback', 'feedback_analytics.csv'],
      pilot: ['pilot-evaluation', 'pilot_evaluation_aggregate.csv'],
    };
    const report = reports[kind];
    if (!report) return Promise.reject(new Error('Unknown admin report type.'));
    return downloadFile(`/admin/reports/${report[0]}`, report[1]);
  },

  // Recommendation Feedback
  submitFeedback: (payload) => request('/feedback', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),

  submitPilotEvaluation: (payload) => request('/pilot-evaluation', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),
  getPilotEvaluationStatus: () => request('/pilot-evaluation/status', { method: 'GET' }),
  getPilotEvaluationSummary: () => request('/pilot-evaluation/summary', { method: 'GET' }),

  // Health
  checkHealth: () => request('/health', { method: 'GET' }),
};

export default api;
