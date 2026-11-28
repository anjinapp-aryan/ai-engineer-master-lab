import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeftRight,
  BarChart3,
  Cpu,
  Play,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  TerminalSquare,
  Trash2,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import type {
  RunCompareResponse,
  RunnerJobStatus,
  RunnerSuite,
  RunnerTarget,
  TelemetryRunsResponse,
} from '../types';

interface TelemetryHubProps {
  telemetry: TelemetryRunsResponse | null;
  comparison: RunCompareResponse | null;
  baseRunId: string;
  targetRunId: string;
  onCompareChange: (baseId: string, targetId: string) => void;
  suite: RunnerSuite;
  onSuiteChange: (suite: RunnerSuite) => void;
  activeJob: RunnerJobStatus | null;
  logs: string[];
  isRunning: boolean;
  isReadOnly: boolean;
  onExecute: (target: RunnerTarget) => void;
  onClearLogs: () => void;
}

function formatSigned(value: number, suffix = '', lowerIsBetter = false): { text: string; tone: string } {
  if (value === 0) return { text: `0${suffix}`, tone: 'text-slate-400' };
  const sign = value > 0 ? '+' : '';
  const good = lowerIsBetter ? value < 0 : value > 0;
  return {
    text: `${sign}${value}${suffix}`,
    tone: good ? 'text-emerald-300' : 'text-amber-300',
  };
}

function formatCostDelta(value: number): { text: string; tone: string } {
  if (Math.abs(value) < 1e-7) return { text: '$0.00000', tone: 'text-slate-400' };
  const sign = value > 0 ? '+' : '-';
  return {
    text: `${sign}$${Math.abs(value).toFixed(5)}`,
    tone: value <= 0 ? 'text-emerald-300' : 'text-amber-300',
  };
}

export function TelemetryHub({
  telemetry,
  comparison,
  baseRunId,
  targetRunId,
  onCompareChange,
  suite,
  onSuiteChange,
  activeJob,
  logs,
  isRunning,
  isReadOnly,
  onExecute,
  onClearLogs,
}: TelemetryHubProps) {
  const terminalEndRef = useRef<HTMLDivElement | null>(null);
  const [deltaFilter, setDeltaFilter] = useState<'changed' | 'all'>('changed');

  useEffect(() => {
    terminalEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  const runs = telemetry?.runs ?? [];
  const maxDuration = Math.max(...runs.map((r) => r.total_duration_ms), 1);
  const latest = telemetry?.latest_run;
  const llm = latest?.llm_telemetry;

  const projectDeltas = useMemo(() => {
    const items = comparison?.project_deltas ?? [];
    if (deltaFilter === 'all') return items;
    const changed = items.filter(
      (p) => p.duration_delta_ms !== 0 || p.stages_passed_delta !== 0 || p.base_status !== p.target_status,
    );
    return changed.length > 0 ? changed : items.slice(0, 8);
  }, [comparison, deltaFilter]);

  const durDelta = comparison ? formatSigned(comparison.duration_delta_ms, 'ms', true) : null;
  const passDelta = comparison ? formatSigned(comparison.pass_rate_delta, '%') : null;
  const testsDelta = comparison ? formatSigned(comparison.tests_delta) : null;
  const stagesDelta = comparison ? formatSigned(comparison.stages_passed_delta) : null;
  const tokenDelta = comparison ? formatSigned(comparison.token_delta, '', true) : null;
  const costDelta = comparison ? formatCostDelta(comparison.cost_delta_usd) : null;
  const p95Delta = comparison ? formatSigned(comparison.latency_p95_delta_ms, 'ms', true) : null;
  const evalPassDelta = comparison ? formatSigned(comparison.eval_pass_rate_delta, '%') : null;

  return (
    <section className="grid grid-cols-1 gap-4 xl:grid-cols-12">
      {/* Interactive Runner & Live Terminal (7 cols) */}
      <div className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/70 p-5 xl:col-span-7">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 pb-4">
          <div className="flex items-center gap-2">
            <TerminalSquare className="h-5 w-5 text-emerald-400" />
            <div>
              <h2 className="text-base font-semibold text-slate-100">Interactive Test &amp; Runner Hub</h2>
              <p className="text-xs text-slate-400">Execute Makefile suites and stream live SSE output</p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950 p-1 text-xs">
            <span className="px-2 text-[11px] text-slate-400">Suite:</span>
            {(['baseline', 'smoke'] as RunnerSuite[]).map((option) => (
              <button
                key={option}
                type="button"
                disabled={isRunning}
                onClick={() => onSuiteChange(option)}
                className={`rounded-md px-2.5 py-1 font-mono text-xs transition ${
                  suite === option
                    ? 'bg-indigo-500/20 text-indigo-300 ring-1 ring-indigo-500/40'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {option}
              </button>
            ))}
          </div>
        </div>

        {/* Action buttons */}
        <div className="mt-4 flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={isRunning || isReadOnly}
            onClick={() => onExecute('test')}
            className="inline-flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-3.5 py-2 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/25 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            <span>Run Baseline (make test)</span>
          </button>

          <button
            type="button"
            disabled={isRunning || isReadOnly}
            onClick={() => onExecute('test-strict')}
            className="inline-flex items-center gap-2 rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-3.5 py-2 text-xs font-semibold text-indigo-200 transition hover:bg-indigo-500/25 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            <span>Run Strict (make test-strict)</span>
          </button>

          <button
            type="button"
            disabled={isRunning || isReadOnly}
            onClick={() => onExecute('benchmark')}
            className="inline-flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/15 px-3.5 py-2 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/25 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Run Telemetry (make benchmark)</span>
          </button>

          {isReadOnly && (
            <span className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-[11px] text-indigo-200">
              Local Runner Only — run <code className="font-mono">make dashboard</code> locally for live SSE execution
            </span>
          )}
        </div>

        {/* Terminal Window */}
        <div className="mt-4 flex flex-1 flex-col overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
          <div className="flex items-center justify-between border-b border-slate-800/90 bg-slate-900/90 px-3 py-2 text-xs">
            <div className="flex items-center gap-2 font-mono text-[11px] text-slate-300">
              <span
                className={`h-2 w-2 rounded-full ${
                  isRunning
                    ? 'animate-pulse bg-amber-400'
                    : activeJob?.status === 'completed'
                      ? 'bg-emerald-400'
                      : activeJob?.status === 'failed'
                        ? 'bg-rose-400'
                        : 'bg-slate-600'
                }`}
              />
              <span>
                {activeJob
                  ? `job:${activeJob.job_id} · make ${activeJob.target} (${activeJob.status}${
                      activeJob.duration_ms != null ? ` in ${activeJob.duration_ms}ms` : ''
                    })`
                  : 'Ready — select an action to stream SSE logs'}
              </span>
            </div>
            <button
              type="button"
              onClick={onClearLogs}
              className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            >
              <Trash2 className="h-3 w-3" />
              <span>Clear</span>
            </button>
          </div>

          <div
            data-testid="sse-terminal"
            className="h-64 overflow-y-auto p-3 font-mono text-xs leading-relaxed text-slate-300"
          >
            {logs.length === 0 ? (
              <div className="text-slate-500">$ waiting for execution...</div>
            ) : (
              logs.map((line, idx) => (
                <div
                  key={`${idx}-${line.slice(0, 12)}`}
                  className={
                    line.includes('FAIL') || line.includes('error:')
                      ? 'text-rose-400'
                      : line.includes('PASS') || line.includes('100%') || line.includes('completed')
                        ? 'text-emerald-300'
                        : line.startsWith('[TELEMETRY]') ||
                            line.startsWith('[LLM_EVAL]') ||
                            line.startsWith('==>')
                          ? 'text-indigo-300'
                          : 'text-slate-300'
                  }
                >
                  {line}
                </div>
              ))
            )}
            <div ref={terminalEndRef} />
          </div>
        </div>

        {/* LLM Eval Telemetry Breakdown */}
        <div className="mt-4 rounded-xl border border-slate-800/90 bg-slate-950/70 p-3.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold text-slate-200">
              <Cpu className="h-4 w-4 text-indigo-400" />
              <span>LLM Eval Telemetry</span>
            </div>
            {llm?.enabled ? (
              <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
                {llm.provider} · {llm.eval_pass_rate ?? 100}% pass
              </span>
            ) : (
              <span className="rounded-full border border-slate-700 bg-slate-900 px-2 py-0.5 text-[10px] text-slate-400">
                Run Benchmark to populate custom-track evals
              </span>
            )}
          </div>

          {llm?.enabled && (
            <>
              <div className="mt-2.5 grid grid-cols-2 gap-2 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2">
                  <div className="text-[10px] text-slate-400">Total Tokens</div>
                  <div className="font-mono text-xs font-semibold text-slate-100">
                    {llm.total_tokens.toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2">
                  <div className="text-[10px] text-slate-400">Est. Cost</div>
                  <div className="font-mono text-xs font-semibold text-emerald-300">
                    ${llm.estimated_cost_usd.toFixed(5)}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2">
                  <div className="text-[10px] text-slate-400">p50 Latency</div>
                  <div className="font-mono text-xs font-semibold text-slate-100">
                    {llm.latency_p50_ms ?? 0}ms
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-2">
                  <div className="text-[10px] text-slate-400">p95 Latency</div>
                  <div className="font-mono text-xs font-semibold text-indigo-300">
                    {llm.latency_p95_ms ?? 0}ms
                  </div>
                </div>
              </div>

              {llm.eval_suites && llm.eval_suites.length > 0 && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {llm.eval_suites.map((s) => (
                    <span
                      key={s.suite}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-2 py-1 font-mono text-[10px] text-slate-300"
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          s.status === 'pass' ? 'bg-emerald-400' : 'bg-rose-400'
                        }`}
                      />
                      <span>{s.suite}</span>
                      <span className="text-slate-500">
                        ({s.cases_passed}/{s.cases_total} · {s.total_tokens} tok)
                      </span>
                    </span>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* Benchmark History, Visual Run Comparison & Latency Trends (5 cols) */}
      <div className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/70 p-5 xl:col-span-5">
        <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-indigo-400" />
            <div>
              <h2 className="text-base font-semibold text-slate-100">Benchmark History &amp; Run Diff</h2>
              <p className="text-xs text-slate-400">
                {telemetry?.runs_dir ?? 'learning-artifacts/runs'} · {telemetry?.total_runs ?? 0} run(s)
              </p>
            </div>
          </div>

          {latest?.summary?.pass_rate != null && (
            <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-xs font-semibold text-emerald-300">
              {latest.summary.pass_rate}% pass
            </span>
          )}
        </div>

        {/* Latest Run Breakdown */}
        {latest && (
          <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Latest Latency</div>
              <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
                {((latest.summary.total_duration_ms ?? 0) / 1000).toFixed(2)}s
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Total Tests</div>
              <div className="mt-1 font-mono text-sm font-semibold text-emerald-300">
                {(latest.summary.tests_total ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Eval Suites</div>
              <div className="mt-1 font-mono text-sm font-semibold text-indigo-300">
                {latest.summary.eval_suites_passed ?? 0}/{latest.summary.eval_suites_total ?? 0}
              </div>
            </div>
          </div>
        )}

        {/* Interactive Visual Run Comparison View */}
        {runs.length >= 2 && comparison && (
          <div
            data-testid="run-comparison-view"
            className="mt-3 rounded-xl border border-slate-800/90 bg-slate-950/70 p-3.5 text-xs"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 font-semibold text-slate-200">
                <ArrowLeftRight className="h-3.5 w-3.5 text-emerald-400" />
                <span>Run Comparison View</span>
              </div>
              {!isReadOnly && (
                <button
                  type="button"
                  onClick={() => onCompareChange('', '')}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[10px] text-slate-300 hover:border-slate-600"
                >
                  <RotateCcw className="h-2.5 w-2.5" />
                  <span>Latest vs Prev</span>
                </button>
              )}
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10px]">
              <select
                aria-label="Base run"
                disabled={isReadOnly}
                value={baseRunId || comparison.base_run?.run_id || ''}
                onChange={(e) =>
                  onCompareChange(e.target.value, targetRunId || comparison.target_run?.run_id || '')
                }
                className="flex-1 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-slate-200 disabled:opacity-60"
              >
                {runs.map((r) => (
                  <option key={`base-${r.run_id}`} value={r.run_id}>
                    Base: {r.run_id}
                  </option>
                ))}
              </select>
              <span className="text-slate-500">→</span>
              <select
                aria-label="Target run"
                disabled={isReadOnly}
                value={targetRunId || comparison.target_run?.run_id || ''}
                onChange={(e) =>
                  onCompareChange(baseRunId || comparison.base_run?.run_id || '', e.target.value)
                }
                className="flex-1 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-slate-200 disabled:opacity-60"
              >
                {runs.map((r) => (
                  <option key={`target-${r.run_id}`} value={r.run_id}>
                    Target: {r.run_id}
                  </option>
                ))}
              </select>
            </div>

            {/* 8-metric visual delta grid */}
            <div className="mt-2.5 grid grid-cols-2 gap-1.5 font-mono text-[11px] sm:grid-cols-4">
              <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">Duration Δ</div>
                <div className={`mt-0.5 flex items-center justify-center gap-0.5 ${durDelta?.tone}`}>
                  {comparison.duration_delta_ms <= 0 ? (
                    <TrendingDown className="h-3 w-3" />
                  ) : (
                    <TrendingUp className="h-3 w-3" />
                  )}
                  <span>{durDelta?.text}</span>
                </div>
              </div>
              <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">Pass Rate Δ</div>
                <div className={`mt-0.5 ${passDelta?.tone}`}>{passDelta?.text}</div>
              </div>
              <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">Tests / Stages</div>
                <div className={`mt-0.5 ${testsDelta?.tone}`}>
                  {testsDelta?.text} / {stagesDelta?.text}
                </div>
              </div>
              <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">Eval Pass Δ</div>
                <div className={`mt-0.5 ${evalPassDelta?.tone}`}>{evalPassDelta?.text}</div>
              </div>
              <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">Tokens Δ</div>
                <div className={`mt-0.5 ${tokenDelta?.tone}`}>{tokenDelta?.text}</div>
              </div>
              <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">Cost Δ</div>
                <div className={`mt-0.5 ${costDelta?.tone}`}>{costDelta?.text}</div>
              </div>
              <div className="col-span-2 rounded-lg border border-slate-800/80 bg-slate-900/80 p-1.5 text-center">
                <div className="text-[9px] font-sans text-slate-400">LLM p95 Latency Δ</div>
                <div className={`mt-0.5 ${p95Delta?.tone}`}>{p95Delta?.text}</div>
              </div>
            </div>

            {/* Per-project latency & status diff list */}
            {projectDeltas.length > 0 && (
              <div className="mt-2.5 border-t border-slate-800/80 pt-2">
                <div className="mb-1.5 flex items-center justify-between text-[10px]">
                  <span className="font-semibold text-slate-400">
                    Per-Project Deltas ({projectDeltas.length})
                  </span>
                  <div className="flex gap-1">
                    {(['changed', 'all'] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        onClick={() => setDeltaFilter(mode)}
                        className={`rounded px-1.5 py-0.5 capitalize ${
                          deltaFilter === mode
                            ? 'bg-indigo-500/20 text-indigo-300'
                            : 'text-slate-500 hover:text-slate-300'
                        }`}
                      >
                        {mode}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="max-h-28 space-y-1 overflow-y-auto pr-1">
                  {projectDeltas.map((pd) => {
                    const pDelta = formatSigned(pd.duration_delta_ms, 'ms', true);
                    return (
                      <div
                        key={pd.project_id}
                        className="flex items-center justify-between rounded bg-slate-900/70 px-2 py-1 text-[10px]"
                      >
                        <span className="truncate text-slate-300" title={pd.title}>
                          {pd.title}
                        </span>
                        <span className="ml-2 shrink-0 font-mono text-slate-500">
                          {pd.base_duration_ms}→{pd.target_duration_ms}ms{' '}
                          <span className={pDelta.tone}>({pDelta.text})</span>
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Latency Trend Bars */}
        <div className="mt-3 flex-1 space-y-2 overflow-y-auto">
          {runs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-800 p-6 text-center text-xs text-slate-500">
              No benchmark runs indexed yet. Click <strong>Run Telemetry</strong> to generate your first run.
            </div>
          ) : (
            runs.slice(0, 6).map((run) => {
              const barWidth = Math.max(8, Math.round((run.total_duration_ms / maxDuration) * 100));
              return (
                <div
                  key={run.run_id}
                  className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold text-slate-200">{run.run_id}</span>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
                        {run.suite}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                          run.overall_status === 'pass'
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : 'bg-rose-500/15 text-rose-300'
                        }`}
                      >
                        {run.pass_rate}%
                      </span>
                    </div>
                  </div>

                  <div className="mt-2 flex items-center gap-2">
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-emerald-400"
                        style={{ width: `${barWidth}%` }}
                      />
                    </div>
                    <span className="w-16 text-right font-mono text-[11px] text-slate-400">
                      {run.total_duration_ms}ms
                    </span>
                  </div>

                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
                    <span>
                      stages {run.stages_passed}/{run.stages_total}
                      {(run.total_tokens ?? 0) > 0 ? ` · ${run.total_tokens} tok` : ''}
                    </span>
                    <span className="font-mono">{run.git_commit ?? 'head'}</span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </section>
  );
}
