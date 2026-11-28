import { CheckCircle2, Layers, ListChecks, ShieldCheck } from 'lucide-react';
import type { ProgressResponse, TelemetryRunsResponse } from '../types';

interface ProgressDashboardProps {
  progress: ProgressResponse | null;
  telemetry: TelemetryRunsResponse | null;
}

export function ProgressDashboard({ progress, telemetry }: ProgressDashboardProps) {
  if (!progress) {
    return (
      <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-400">
        Loading progress &amp; mastery telemetry...
      </section>
    );
  }

  const roadmapTotal = progress.roadmap_summary.total || 0;
  const roadmapDone = progress.roadmap_summary.complete || 0;
  const roadmapPct = roadmapTotal ? Math.round((roadmapDone / roadmapTotal) * 100) : 0;

  const latestSummary = telemetry?.latest_run?.summary;
  const stagesPassed = latestSummary?.stages_passed ?? 0;
  const stagesTotal = latestSummary?.stages_total ?? 0;
  const stagesPct = stagesTotal ? Math.round((stagesPassed / stagesTotal) * 100) : 0;
  const testsTotal = latestSummary?.tests_total ?? 0;
  const projectsPassed = latestSummary?.projects_passed ?? 0;
  const projectsTotal = latestSummary?.projects_total ?? 0;

  const checklistTotal = progress.checklist_total;
  const checklistDone = progress.checklist_completed;
  const checklistPct = checklistTotal ? Math.round((checklistDone / checklistTotal) * 100) : 0;

  return (
    <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      {/* Roadmap & LEARNING.md checklist progress */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <ListChecks className="h-4 w-4 text-emerald-400" />
            <span>Curriculum Mastery (ROADMAP.md)</span>
          </div>
          <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-xs text-emerald-300">
            {roadmapPct}%
          </span>
        </div>

        <div className="mt-4">
          <div className="flex items-baseline justify-between text-xs text-slate-400">
            <span>
              <strong className="text-base font-semibold text-slate-100">{roadmapDone}</strong> / {roadmapTotal} lessons complete
            </span>
            <span>{progress.roadmap_phases.length} phases</span>
          </div>
          <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-teal-400 transition-all duration-500"
              style={{ width: `${roadmapPct}%` }}
            />
          </div>
        </div>

        <div className="mt-4 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-medium text-slate-300">LEARNING.md Personal Plan</span>
            <span
              className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                progress.learning_file_present
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-slate-800 text-slate-400'
              }`}
            >
              {progress.learning_file_present ? 'Active' : 'Not Initialized'}
            </span>
          </div>
          {progress.learning_file_present ? (
            <div className="mt-2">
              <div className="flex justify-between text-slate-400">
                <span>Checklist items</span>
                <span className="font-mono text-slate-200">
                  {checklistDone}/{checklistTotal} ({checklistPct}%)
                </span>
              </div>
              <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-indigo-400"
                  style={{ width: `${checklistPct}%` }}
                />
              </div>
            </div>
          ) : (
            <p className="mt-1.5 text-slate-500">
              Run the <code className="text-slate-300">start-learning</code> skill to track personal placement and checklists.
            </p>
          )}
        </div>
      </div>

      {/* Automated Lab Stage Breakdown */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <ShieldCheck className="h-4 w-4 text-indigo-400" />
            <span>Automated Lab Stages</span>
          </div>
          <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 font-mono text-xs text-indigo-300">
            {stagesPassed}/{stagesTotal} stages
          </span>
        </div>

        <div className="mt-4">
          <div className="flex items-baseline justify-between text-xs text-slate-400">
            <span>
              <strong className="text-base font-semibold text-slate-100">{projectsPassed}</strong>/{projectsTotal} projects verified
            </span>
            <span className="font-mono text-emerald-300">{testsTotal.toLocaleString()} tests</span>
          </div>
          <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-emerald-400 transition-all duration-500"
              style={{ width: `${stagesPct}%` }}
            />
          </div>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-2 text-center text-xs">
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-2">
            <div className="font-mono text-sm font-semibold text-emerald-400">{stagesPassed}</div>
            <div className="text-[11px] text-slate-400">Passed</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-2">
            <div className="font-mono text-sm font-semibold text-rose-400">
              {latestSummary?.stages_failed ?? 0}
            </div>
            <div className="text-[11px] text-slate-400">Failed</div>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-2">
            <div className="font-mono text-sm font-semibold text-amber-300">
              {latestSummary?.stages_skipped ?? 0}
            </div>
            <div className="text-[11px] text-slate-400">Remaining</div>
          </div>
        </div>
      </div>

      {/* Cross-referenced Project Stage Grid */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Layers className="h-4 w-4 text-emerald-400" />
            <span>Verified Project Cross-Ref</span>
          </div>
          {progress.latest_run_id && (
            <span className="font-mono text-[11px] text-slate-400">{progress.latest_run_id}</span>
          )}
        </div>

        <div className="mt-3 max-h-40 space-y-1.5 overflow-y-auto pr-1">
          {progress.project_stage_completions.length === 0 ? (
            <p className="text-xs text-slate-500">No telemetry runs recorded yet. Run Benchmark to populate.</p>
          ) : (
            progress.project_stage_completions.map((proj) => (
              <div
                key={proj.project_id}
                className="flex items-center justify-between rounded-lg border border-slate-800/70 bg-slate-950/60 px-2.5 py-1.5 text-xs"
              >
                <div className="flex items-center gap-2 truncate">
                  <CheckCircle2
                    className={`h-3.5 w-3.5 shrink-0 ${
                      proj.latest_status === 'pass' ? 'text-emerald-400' : 'text-rose-400'
                    }`}
                  />
                  <span className="truncate text-slate-200" title={proj.title}>
                    {proj.title}
                  </span>
                </div>
                <span className="ml-2 shrink-0 font-mono text-[11px] text-slate-400">
                  {proj.stages_passed}/{proj.stages_total}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}
