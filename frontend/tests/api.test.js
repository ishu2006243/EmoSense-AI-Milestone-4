import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../src/services/api.js';

describe('analysis API client', () => {
  let storage;

  beforeEach(() => {
    storage = new Map();
    vi.stubGlobal('localStorage', {
      getItem: vi.fn((key) => storage.get(key) ?? null),
      removeItem: vi.fn((key) => storage.delete(key)),
    });
    vi.stubGlobal('window', { dispatchEvent: vi.fn() });
    vi.stubGlobal('fetch', vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('sends authenticated analysis input and returns structured transformer results', async () => {
    const payload = {
      text: 'I feel joyful and grateful.',
      consent: true,
    };
    const responseData = {
      id: 17,
      sentiment: 'positive',
      compound_score: 0.81,
      analysis_metadata: {
        transformer: {
          available: true,
          predictions: [{ emotion: 'joy', confidence: 0.91 }],
        },
      },
    };
    storage.set('emosense_token', 'test-token');
    fetch.mockResolvedValue({
      status: 201,
      ok: true,
      json: vi.fn().mockResolvedValue(responseData),
    });

    const result = await api.analyze(payload);

    expect(fetch).toHaveBeenCalledTimes(1);
    const [url, options] = fetch.mock.calls[0];
    expect(url).toMatch(/\/analyze$/);
    expect(options.method).toBe('POST');
    expect(options.headers.Authorization).toBeTruthy();
    expect(JSON.parse(options.body)).toEqual(payload);
    expect(result).toEqual(responseData);
  });

  it('does not send analysis input without explicit consent', async () => {
    await expect(api.analyze({ text: 'A private reflection.', consent: false }))
      .rejects.toThrow('Please provide your consent before analyzing your text.');

    expect(fetch).not.toHaveBeenCalled();
  });

  it('clears saved auth and dispatches the unauthorized event after a 401', async () => {
    storage.set('emosense_token', 'expired-token');
    storage.set('emosense_user', '{"id":17}');
    fetch.mockResolvedValue({
      status: 401,
      ok: false,
      json: vi.fn().mockResolvedValue({ detail: 'Session token has expired.' }),
    });

    await expect(api.getMe()).rejects.toThrow('Session token has expired.');

    expect(localStorage.removeItem).toHaveBeenNthCalledWith(1, 'emosense_token');
    expect(localStorage.removeItem).toHaveBeenNthCalledWith(2, 'emosense_user');
    expect(window.dispatchEvent).toHaveBeenCalledTimes(1);
  });

  it('submits recommendation feedback to the existing authenticated endpoint', async () => {
    const payload = {
      analysis_id: 17,
      recommendation_id: 'REC-0123456789',
      is_helpful: true,
      rating: 5,
      comment: 'This was useful.',
    };
    const responseData = {
      message: 'Feedback submitted successfully.',
      analysis_id: 17,
      recommendation_id: payload.recommendation_id,
    };
    storage.set('emosense_token', 'test-token');
    fetch.mockResolvedValue({
      status: 201,
      ok: true,
      json: vi.fn().mockResolvedValue(responseData),
    });

    const result = await api.submitFeedback(payload);

    const [url, options] = fetch.mock.calls[0];
    expect(url).toMatch(/\/feedback$/);
    expect(options.method).toBe('POST');
    expect(options.headers.Authorization).toBe('Bearer test-token');
    expect(JSON.parse(options.body)).toEqual(payload);
    expect(result).toEqual(responseData);
  });

  it('uses the authenticated pilot evaluation endpoints', async () => {
    const submission = {
      emotion_analysis_relevance: 4,
      recommendation_relevance: 4,
      recommendation_understandability: 5,
      recommendation_practicality: 3,
      recommendation_would_use_again: 4,
      ease_of_use: 4,
      interface_experience: 5,
      overall_satisfaction: 4,
      written_feedback: 'The recommendations were clear.',
      suggestions: null,
      consent_given: true,
    };
    const responses = [
      { submitted: false },
      { message: 'Thank you.', submitted: true },
      { participant_count: 1, valid_response_count: 1 },
    ];
    storage.set('emosense_token', 'pilot-token');
    fetch.mockImplementation(() => Promise.resolve({
      status: 200,
      ok: true,
      json: vi.fn().mockResolvedValue(responses.shift()),
    }));

    await expect(api.getPilotEvaluationStatus()).resolves.toEqual({ submitted: false });
    await expect(api.submitPilotEvaluation(submission))
      .resolves.toEqual({ message: 'Thank you.', submitted: true });
    await expect(api.getPilotEvaluationSummary())
      .resolves.toEqual({ participant_count: 1, valid_response_count: 1 });

    expect(fetch).toHaveBeenCalledTimes(3);
    expect(fetch.mock.calls.map(([url]) => url.split('8000')[1])).toEqual([
      '/pilot-evaluation/status',
      '/pilot-evaluation',
      '/pilot-evaluation/summary',
    ]);
    expect(fetch.mock.calls.every(([, options]) =>
      options.headers.Authorization === 'Bearer pilot-token'
    )).toBe(true);
    expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual(submission);
  });

  it('uses admin endpoints with encoded search and pagination parameters', async () => {
    storage.set('emosense_token', 'admin-token');
    const responses = [
      { total_users: 3 },
      { items: [], total: 0, page: 2, page_size: 10, total_pages: 0 },
      { emotion_distribution: [] },
    ];
    fetch.mockImplementation(() => Promise.resolve({
      status: 200,
      ok: true,
      json: vi.fn().mockResolvedValue(responses.shift()),
    }));

    await expect(api.getAdminOverview()).resolves.toEqual({ total_users: 3 });
    await expect(api.getAdminUsers({
      page: 2,
      pageSize: 10,
      search: 'Ada Lovelace',
      sort: 'asc',
    })).resolves.toMatchObject({ page: 2, total: 0 });
    await expect(api.getAdminEmotionAnalytics()).resolves.toEqual({
      emotion_distribution: [],
    });

    expect(fetch.mock.calls.map(([url]) => url.split('8000')[1])).toEqual([
      '/admin/overview',
      '/admin/users?page=2&page_size=10&sort=asc&search=Ada+Lovelace',
      '/admin/analytics/emotions',
    ]);
    expect(fetch.mock.calls.every(([, options]) =>
      options.headers.Authorization === 'Bearer admin-token'
    )).toBe(true);
  });

  it('preserves HTTP status on admin authorization errors', async () => {
    storage.set('emosense_token', 'user-token');
    fetch.mockResolvedValue({
      status: 403,
      ok: false,
      json: vi.fn().mockResolvedValue({ detail: 'Administrator access is required.' }),
    });

    await expect(api.getAdminOverview()).rejects.toMatchObject({
      message: 'Administrator access is required.',
      status: 403,
    });
  });

  it('preserves backend duplicate-submission errors for the pilot form', async () => {
    storage.set('emosense_token', 'pilot-token');
    fetch.mockResolvedValue({
      status: 409,
      ok: false,
      json: vi.fn().mockResolvedValue({
        detail: 'A pilot evaluation has already been submitted for this account.',
      }),
    });

    await expect(api.submitPilotEvaluation({ consent_given: true }))
      .rejects.toThrow('A pilot evaluation has already been submitted for this account.');
  });

  it('renders FastAPI validation details as readable backend errors', async () => {
    fetch.mockResolvedValue({
      status: 422,
      ok: false,
      json: vi.fn().mockResolvedValue({
        detail: [
          {
            loc: ['body', 'overall_satisfaction'],
            msg: 'Field required',
            type: 'missing',
          },
        ],
      }),
    });

    await expect(api.submitPilotEvaluation({ consent_given: true }))
      .rejects.toThrow('Field required');
  });

  it.each([
    ['downloadCsv', '/analysis-history/export/csv', 'analysis_history.csv'],
    ['downloadPdf', '/analysis-history/export/pdf', 'analysis_history.pdf'],
  ])('downloads the server-generated %s file with authentication', async (
    method,
    endpoint,
    filename,
  ) => {
    const blob = { type: method === 'downloadCsv' ? 'text/csv' : 'application/pdf' };
    const downloadLink = {
      click: vi.fn(),
      remove: vi.fn(),
      style: {},
    };
    const createObjectURL = vi.fn(() => 'blob:test-export');
    const revokeObjectURL = vi.fn();

    storage.set('emosense_token', 'test-token');
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL });
    vi.stubGlobal('document', {
      createElement: vi.fn(() => downloadLink),
      body: { appendChild: vi.fn() },
    });

    vi.stubGlobal('setTimeout', vi.fn());
    fetch.mockResolvedValue({
      status: 200,
      ok: true,
      blob: vi.fn().mockResolvedValue(blob),
    });

    await api[method]();

    const [url, options] = fetch.mock.calls[0];
    expect(url.endsWith(endpoint)).toBe(true);
    expect(options.method).toBe('GET');
    expect(options.headers.Authorization).toBe('Bearer test-token');
    expect(downloadLink.download).toBe(filename);
    expect(downloadLink.click).toHaveBeenCalledOnce();
    expect(downloadLink.remove).toHaveBeenCalledOnce();
    expect(createObjectURL).toHaveBeenCalledWith(blob);
  });

  it('downloads the admin pilot aggregate report through its protected endpoint', async () => {
    const blob = { type: 'text/csv' };
    const downloadLink = {
      click: vi.fn(),
      remove: vi.fn(),
      style: {},
    };
    storage.set('emosense_token', 'admin-token');
    vi.stubGlobal('URL', {
      createObjectURL: vi.fn(() => 'blob:admin-report'),
      revokeObjectURL: vi.fn(),
    });
    vi.stubGlobal('document', {
      createElement: vi.fn(() => downloadLink),
      body: { appendChild: vi.fn() },
    });
    vi.stubGlobal('setTimeout', vi.fn());
    fetch.mockResolvedValue({
      status: 200,
      ok: true,
      blob: vi.fn().mockResolvedValue(blob),
    });

    await api.downloadAdminReport('pilot');

    expect(fetch.mock.calls[0][0]).toMatch(/\/admin\/reports\/pilot-evaluation$/);
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer admin-token');
    expect(downloadLink.download).toBe('pilot_evaluation_aggregate.csv');
    expect(downloadLink.click).toHaveBeenCalledOnce();
  });

  it('clears saved authentication when an export request returns 401', async () => {
    storage.set('emosense_token', 'expired-token');
    storage.set('emosense_user', '{"id":17}');
    fetch.mockResolvedValue({
      status: 401,
      ok: false,
      json: vi.fn().mockResolvedValue({ detail: 'Session token has expired.' }),
    });

    await expect(api.downloadPdf()).rejects.toThrow('Session token has expired.');

    expect(localStorage.removeItem).toHaveBeenNthCalledWith(1, 'emosense_token');
    expect(localStorage.removeItem).toHaveBeenNthCalledWith(2, 'emosense_user');
    expect(window.dispatchEvent).toHaveBeenCalledTimes(1);
  });

  it('does not request an export when no authenticated session is stored', async () => {
    await expect(api.downloadCsv()).rejects.toThrow(
      'Your session has expired. Please sign in again.'
    );
    expect(fetch).not.toHaveBeenCalled();
  });
});
