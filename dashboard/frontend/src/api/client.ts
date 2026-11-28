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

async function fetchLiveJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  const contentType = resp.headers.get('content-type') ?? '';
  if (!resp.ok || !contentType.includes('application/json')) {
    const text = await resp.text();
    throw new Error(`${resp.status} ${resp.statusText}: ${text.slice(0, 200)}`);
  }
  return (await resp.json()) as T;
}

async function fetchWithSnapshotFallback<T>(liveUrl: string, snapshotUrl: string): Promise<T> {
  try {
    return await fetchLiveJson<T>(liveUrl);
  } catch {
    return await fetchLiveJson<T>(snapshotUrl);
  }
}

export function getHealth(): Promise<HealthResponse> {
  return fetchWithSnapshotFallback<HealthResponse>('/health', '/snapshot/health.json');
}

export function getCurriculum(source: 'all' | 'phases' | 'custom-tracks' = 'all'): Promise<CurriculumResponse> {
  return fetchWithSnapshotFallback<CurriculumResponse>(
    `/api/v1/curriculum?source=${source}`,
    '/snapshot/curriculum.json',
  );
}

export function getTelemetryRuns(limit = 20): Promise<TelemetryRunsResponse> {
  return fetchWithSnapshotFallback<TelemetryRunsResponse>(
    `/api/v1/telemetry/runs?limit=${limit}&include_latest_detail=true`,
    '/snapshot/telemetry.json',
  );
}

export function getRunComparison(base?: string, target?: string): Promise<RunCompareResponse> {
  const params = new URLSearchParams();
  if (base) params.set('base', base);
  if (target) params.set('target', target);
  const qs = params.toString();
  return fetchWithSnapshotFallback<RunCompareResponse>(
    `/api/v1/telemetry/runs/compare${qs ? `?${qs}` : ''}`,
    '/snapshot/compare.json',
  );
}

export function getProgress(): Promise<ProgressResponse> {
  return fetchWithSnapshotFallback<ProgressResponse>('/api/v1/progress', '/snapshot/progress.json');
}

export function executeRunner(payload: RunnerExecuteRequest): Promise<RunnerExecuteResponse> {
  return fetchLiveJson<RunnerExecuteResponse>('/api/v1/runner/execute', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function getRunnerJob(jobId: string): Promise<RunnerJobStatus> {
  return fetchLiveJson<RunnerJobStatus>(`/api/v1/runner/jobs/${jobId}`);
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
