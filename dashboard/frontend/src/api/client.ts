import type {
  CurriculumResponse,
  HealthResponse,
  ProgressResponse,
  RunCompareResponse,
  RunnerExecuteRequest,
  RunnerExecuteResponse,
  RunnerJobStatus,
  TelemetryRunsResponse,
} from '../types';

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`${resp.status} ${resp.statusText}: ${text}`);
  }
  return (await resp.json()) as T;
}

export function getHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>('/health');
}

export function getCurriculum(source: 'all' | 'phases' | 'custom-tracks' = 'all'): Promise<CurriculumResponse> {
  return fetchJson<CurriculumResponse>(`/api/v1/curriculum?source=${source}`);
}

export function getTelemetryRuns(limit = 20): Promise<TelemetryRunsResponse> {
  return fetchJson<TelemetryRunsResponse>(`/api/v1/telemetry/runs?limit=${limit}&include_latest_detail=true`);
}

export function getRunComparison(base?: string, target?: string): Promise<RunCompareResponse> {
  const params = new URLSearchParams();
  if (base) params.set('base', base);
  if (target) params.set('target', target);
  const qs = params.toString();
  return fetchJson<RunCompareResponse>(`/api/v1/telemetry/runs/compare${qs ? `?${qs}` : ''}`);
}

export function getProgress(): Promise<ProgressResponse> {
  return fetchJson<ProgressResponse>('/api/v1/progress');
}

export function executeRunner(payload: RunnerExecuteRequest): Promise<RunnerExecuteResponse> {
  return fetchJson<RunnerExecuteResponse>('/api/v1/runner/execute', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function getRunnerJob(jobId: string): Promise<RunnerJobStatus> {
  return fetchJson<RunnerJobStatus>(`/api/v1/runner/jobs/${jobId}`);
}

export function subscribeJobStream(
  jobId: string,
  handlers: {
    onLine: (line: string) => void;
    onDone: (summary: string) => void;
    onError: (err: string) => void;
  },
): () => void {
  const es = new EventSource(`/api/v1/runner/jobs/${jobId}/stream`);
  let closed = false;

  es.onmessage = (event) => {
    handlers.onLine(event.data);
  };

  es.addEventListener('done', (event) => {
    closed = true;
    handlers.onDone((event as MessageEvent).data ?? 'completed');
    es.close();
  });

  es.addEventListener('error', () => {
    if (!closed) {
      closed = true;
      es.close();
      handlers.onError('Stream closed');
    }
  });

  return () => {
    closed = true;
    es.close();
  };
}
