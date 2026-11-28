import { useCallback, useEffect, useRef, useState } from 'react';
import {
  executeRunner,
  getCurriculum,
  getHealth,
  getProgress,
  getRunComparison,
  getRunnerJob,
  getTelemetryRuns,
  subscribeJobStream,
} from './api/client';
import { CurriculumExplorer } from './components/CurriculumExplorer';
import { HeaderBar } from './components/HeaderBar';
import { ProgressDashboard } from './components/ProgressDashboard';
import { TelemetryHub } from './components/TelemetryHub';
import type {
  CurriculumResponse,
  HealthResponse,
  ProgressResponse,
  RunCompareResponse,
  RunnerJobStatus,
  RunnerSuite,
  RunnerTarget,
  TelemetryRunsResponse,
} from './types';

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [curriculum, setCurriculum] = useState<CurriculumResponse | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetryRunsResponse | null>(null);
  const [comparison, setComparison] = useState<RunCompareResponse | null>(null);
  const [baseRunId, setBaseRunId] = useState('');
  const [targetRunId, setTargetRunId] = useState('');
  const [progress, setProgress] = useState<ProgressResponse | null>(null);

  const [suite, setSuite] = useState<RunnerSuite>('baseline');
  const [activeJob, setActiveJob] = useState<RunnerJobStatus | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [isRunning, setIsRunning] = useState(false);

  const cleanupStreamRef = useRef<(() => void) | null>(null);

  const loadComparison = useCallback(async (base?: string, target?: string) => {
    try {
      const cmp = await getRunComparison(base || undefined, target || undefined);
      setComparison(cmp);
    } catch {
      // Ignore comparison errors if selected run IDs do not exist yet.
    }
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const h = await getHealth();
      setHealth(h);
      setHealthError(null);
    } catch (err) {
      setHealthError(err instanceof Error ? err.message : 'Health check failed');
    }

    const [currRes, telRes, progRes, cmpRes] = await Promise.allSettled([
      getCurriculum('all'),
      getTelemetryRuns(20),
      getProgress(),
      getRunComparison(baseRunId || undefined, targetRunId || undefined),
    ]);
    if (currRes.status === 'fulfilled') setCurriculum(currRes.value);
    if (telRes.status === 'fulfilled') setTelemetry(telRes.value);
    if (progRes.status === 'fulfilled') setProgress(progRes.value);
    if (cmpRes.status === 'fulfilled') setComparison(cmpRes.value);
  }, [baseRunId, targetRunId]);

  useEffect(() => {
    void loadAll();
    const timer = window.setInterval(() => {
      void getHealth()
        .then((h) => {
          setHealth(h);
          setHealthError(null);
        })
        .catch((err) => {
          setHealthError(err instanceof Error ? err.message : 'Offline');
        });
    }, 15000);
    return () => {
      window.clearInterval(timer);
      cleanupStreamRef.current?.();
    };
  }, [loadAll]);

  const handleCompareChange = useCallback(
    (nextBase: string, nextTarget: string) => {
      setBaseRunId(nextBase);
      setTargetRunId(nextTarget);
      void loadComparison(nextBase, nextTarget);
    },
    [loadComparison],
  );

  const handleExecute = useCallback(
    async (target: RunnerTarget) => {
      cleanupStreamRef.current?.();
      setIsRunning(true);
      setLogs([`$ dispatching make ${target} SUITE=${suite}...`]);

      try {
        const res = await executeRunner({ target, suite, dry_run: false });
        const initialJob = await getRunnerJob(res.job_id);
        setActiveJob(initialJob);

        cleanupStreamRef.current = subscribeJobStream(res.job_id, {
          onLine: (line) => {
            setLogs((prev) => [...prev, line]);
          },
          onDone: async (summary) => {
            setLogs((prev) => [...prev, `[runner] ${summary}`]);
            const finalJob = await getRunnerJob(res.job_id);
            setActiveJob(finalJob);
            setIsRunning(false);
            await loadAll();
          },
          onError: async (msg) => {
            setLogs((prev) => [...prev, `[stream] ${msg}`]);
            const finalJob = await getRunnerJob(res.job_id).catch(() => null);
            if (finalJob) setActiveJob(finalJob);
            setIsRunning(false);
          },
        });
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        setLogs((prev) => [...prev, `error: ${msg}`]);
        setIsRunning(false);
      }
    },
    [suite, loadAll],
  );

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <HeaderBar
        health={health}
        healthError={healthError}
        isBusy={isRunning}
        onSyncUpstream={() => void handleExecute('sync')}
        onRefreshAll={() => void loadAll()}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
        <ProgressDashboard progress={progress} telemetry={telemetry} />

        <TelemetryHub
          telemetry={telemetry}
          comparison={comparison}
          baseRunId={baseRunId}
          targetRunId={targetRunId}
          onCompareChange={handleCompareChange}
          suite={suite}
          onSuiteChange={setSuite}
          activeJob={activeJob}
          logs={logs}
          isRunning={isRunning}
          isReadOnly={health?.status === 'snapshot'}
          onExecute={(t) => void handleExecute(t)}
          onClearLogs={() => setLogs([])}
        />

        <CurriculumExplorer
          curriculum={curriculum}
          roadmapPhases={progress?.roadmap_phases ?? []}
          repoRoot={health?.repo_root ?? null}
          isSnapshot={health?.status === 'snapshot'}
        />
      </main>
    </div>
  );
}

export default App;
