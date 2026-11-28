import { Activity, GitBranch, GitCommit, RefreshCw, Terminal } from 'lucide-react';
import type { HealthResponse } from '../types';

interface HeaderBarProps {
  health: HealthResponse | null;
  healthError: string | null;
  isBusy: boolean;
  onSyncUpstream: () => void;
  onRefreshAll: () => void;
}

export function HeaderBar({
  health,
  healthError,
  isBusy,
  onSyncUpstream,
  onRefreshAll,
}: HeaderBarProps) {
  const isSnapshot = health?.status === 'snapshot';
  const connected = Boolean(health && (health.status === 'ok' || isSnapshot) && !healthError);
  const canExecute = Boolean(health && health.status === 'ok' && !healthError);

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            <Terminal className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-100 sm:text-lg">
              AI Engineer Master Lab
            </h1>
            <p className="text-xs text-slate-400">
              {isSnapshot
                ? 'Static Snapshot Deployment · Curriculum, Progress & Telemetry'
                : 'Local-First Control Plane · Curriculum, Progress & Telemetry'}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Live backend / snapshot connection indicator */}
          <div
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${
              isSnapshot
                ? 'border-indigo-500/30 bg-indigo-500/10 text-indigo-300'
                : connected
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
            }`}
            title={
              isSnapshot
                ? `Snapshot exported ${health?.generated_at ?? ''}`
                : health
                  ? health.repo_root
                  : healthError ?? 'Checking backend'
            }
          >
            <span
              className={`h-2 w-2 rounded-full ${
                isSnapshot
                  ? 'bg-indigo-400'
                  : connected
                    ? 'animate-pulse bg-emerald-400'
                    : 'bg-rose-400'
              }`}
            />
            <Activity className="h-3.5 w-3.5" />
            <span>
              {isSnapshot ? 'Snapshot Mode (Read-Only)' : connected ? 'API Online (:8000)' : 'API Offline'}
            </span>
          </div>

          {/* Git branch & commit badge */}
          {health?.git_commit && (
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 font-mono text-xs text-indigo-300">
              <GitBranch className="h-3.5 w-3.5" />
              <span>{health.git_branch ?? 'HEAD'}</span>
              <span className="text-indigo-500/60">·</span>
              <GitCommit className="h-3.5 w-3.5" />
              <span>{health.git_commit}</span>
              {health.git_dirty && (
                <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-sans font-semibold text-amber-300">
                  dirty
                </span>
              )}
            </div>
          )}

          <button
            type="button"
            onClick={onRefreshAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Refresh</span>
          </button>

          <button
            type="button"
            disabled={isBusy || !canExecute}
            onClick={onSyncUpstream}
            title={isSnapshot ? "Local Runner Only — run 'make dashboard' locally" : 'Sync fork with upstream/main'}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-600/20 px-3 py-1.5 text-xs font-semibold text-indigo-200 transition hover:bg-indigo-600/30 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isBusy ? 'animate-spin' : ''}`} />
            <span>Sync Upstream</span>
          </button>
        </div>
      </div>
    </header>
  );
}
