import { useMemo, useState } from 'react';
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Clock,
  Code2,
  Copy,
  ExternalLink,
  FileCheck2,
  FolderGit2,
  Search,
  Sparkles,
  Terminal,
} from 'lucide-react';
import type { CurriculumResponse, LessonSummary, PhaseSummary, RoadmapPhaseProgress } from '../types';

interface CurriculumExplorerProps {
  curriculum: CurriculumResponse | null;
  roadmapPhases: RoadmapPhaseProgress[];
  repoRoot: string | null;
  isSnapshot: boolean;
}

const LANGUAGE_FILTERS = ['All', 'Python', 'TypeScript', 'Rust', 'Julia'] as const;
const TOPIC_FILTERS = ['All', 'Build', 'Learn', 'Capstone', 'custom-tracks'] as const;

function matchesLanguage(lesson: LessonSummary, selected: string): boolean {
  if (selected === 'All') return true;
  const joined = lesson.languages.join(' ').toLowerCase();
  if (selected === 'TypeScript') {
    return joined.includes('typescript') || joined.includes('node.js');
  }
  if (selected === 'Python') {
    return joined.includes('python') || joined.includes('pytorch');
  }
  return joined.includes(selected.toLowerCase());
}

function matchesTopic(lesson: LessonSummary, selected: string): boolean {
  if (selected === 'All') return true;
  if (selected === 'custom-tracks') return lesson.source === 'custom-tracks';
  const typeText = (lesson.lesson_type ?? '').toLowerCase();
  return typeText.includes(selected.toLowerCase());
}

function buildLessonRunCommand(lesson: LessonSummary): string {
  const dir = lesson.doc_path.replace(/\/docs\/en\.md$/, '').replace(/\/README\.md$/, '');
  if (lesson.source === 'custom-tracks') {
    return `python ${dir}/code/main.py && python -m unittest discover -s ${dir}/code/tests -v`;
  }
  return `cd ${dir}/code`;
}

function buildVsCodeUri(repoRoot: string | null, docPath: string, isSnapshot: boolean): string | null {
  if (isSnapshot || !repoRoot || repoRoot === 'vercel-snapshot') {
    return null;
  }
  const normalizedRoot = repoRoot.replace(/\\/g, '/').replace(/\/+$/, '');
  const cleanDoc = docPath.replace(/^\/+/, '');
  return normalizedRoot.startsWith('/')
    ? `vscode://file${normalizedRoot}/${cleanDoc}`
    : `vscode://file/${normalizedRoot}/${cleanDoc}`;
}

export function CurriculumExplorer({
  curriculum,
  roadmapPhases,
  repoRoot,
  isSnapshot,
}: CurriculumExplorerProps) {
  const [query, setQuery] = useState('');
  const [language, setLanguage] = useState<(typeof LANGUAGE_FILTERS)[number]>('All');
  const [topic, setTopic] = useState<(typeof TOPIC_FILTERS)[number]>('All');
  const [onlyCodeAndQuiz, setOnlyCodeAndQuiz] = useState(false);
  const [expandedSlug, setExpandedSlug] = useState<string | null>('agent-eval-reliability');
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const handleCopy = (key: string, value: string) => {
    void navigator.clipboard?.writeText(value);
    setCopiedKey(key);
    window.setTimeout(() => setCopiedKey((prev) => (prev === key ? null : prev)), 1500);
  };

  const customLessonCount = useMemo(() => {
    if (!curriculum) return 0;
    return curriculum.phases
      .filter((p) => p.source === 'custom-tracks')
      .reduce((acc, p) => acc + p.lesson_count, 0);
  }, [curriculum]);

  const roadmapByPhaseNum = useMemo(() => {
    const map = new Map<string, RoadmapPhaseProgress>();
    for (const rp of roadmapPhases) {
      map.set(rp.phase.toLowerCase(), rp);
    }
    return map;
  }, [roadmapPhases]);

  const filteredPhases = useMemo<PhaseSummary[]>(() => {
    if (!curriculum) return [];
    const q = query.trim().toLowerCase();

    return curriculum.phases
      .map((phase) => {
        const phaseMatches =
          !q ||
          phase.title.toLowerCase().includes(q) ||
          phase.slug.toLowerCase().includes(q);

        const lessons = phase.lessons.filter((lesson) => {
          if (!matchesLanguage(lesson, language)) return false;
          if (!matchesTopic(lesson, topic)) return false;
          if (onlyCodeAndQuiz && (!lesson.has_code || !lesson.has_quiz)) return false;
          if (!q || phaseMatches) return true;
          return (
            lesson.title.toLowerCase().includes(q) ||
            lesson.slug.toLowerCase().includes(q) ||
            (lesson.hook ?? '').toLowerCase().includes(q) ||
            lesson.prerequisites.some((p) => p.toLowerCase().includes(q))
          );
        });

        return {
          ...phase,
          lessons,
          lesson_count: lessons.length,
          total_estimated_minutes: lessons.reduce((acc, l) => acc + (l.estimated_minutes ?? 0), 0),
        };
      })
      .filter((phase) => phase.lessons.length > 0);
  }, [curriculum, query, language, topic, onlyCodeAndQuiz]);

  const visibleLessonsCount = filteredPhases.reduce((sum, p) => sum + p.lesson_count, 0);

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex flex-col gap-4 border-b border-slate-800/80 pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-emerald-400" />
            <h2 className="text-base font-semibold text-slate-100">
              Curriculum &amp; Phase Explorer
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Showing <span className="font-mono text-slate-200">{visibleLessonsCount}</span> lessons across{' '}
            <span className="font-mono text-slate-200">{filteredPhases.length}</span> phases &amp; custom tracks
          </p>
        </div>

        <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center">
          {/* Search box */}
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search lessons, hooks, prerequisites..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none sm:w-60"
            />
          </div>

          {/* Language filters + Custom Track quick badge */}
          <div className="flex flex-wrap gap-1 rounded-lg border border-slate-800 bg-slate-950 p-1">
            {LANGUAGE_FILTERS.map((lang) => (
              <button
                key={lang}
                type="button"
                onClick={() => setLanguage(lang)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  language === lang
                    ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {lang}
              </button>
            ))}
            <button
              type="button"
              onClick={() => {
                setTopic((prev) => (prev === 'custom-tracks' ? 'All' : 'custom-tracks'));
                setExpandedSlug('agent-eval-reliability');
              }}
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                topic === 'custom-tracks'
                  ? 'bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/40'
                  : 'text-amber-300/80 hover:bg-amber-500/10 hover:text-amber-200'
              }`}
            >
              <Sparkles className="h-3 w-3" />
              <span>Custom ({customLessonCount})</span>
            </button>
          </div>

          {/* Topic / type filters */}
          <div className="flex flex-wrap gap-1 rounded-lg border border-slate-800 bg-slate-950 p-1">
            {TOPIC_FILTERS.map((tag) => (
              <button
                key={tag}
                type="button"
                onClick={() => setTopic(tag)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  topic === tag
                    ? 'bg-indigo-500/20 text-indigo-300 ring-1 ring-indigo-500/40'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {tag === 'custom-tracks' ? 'Custom Tracks' : tag}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setOnlyCodeAndQuiz((prev) => !prev)}
            className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
              onlyCodeAndQuiz
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                : 'border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200'
            }`}
          >
            Code + Quiz
          </button>
        </div>
      </div>

      {/* Phase grid + accordion */}
      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
        {filteredPhases.length === 0 ? (
          <div className="col-span-full rounded-xl border border-dashed border-slate-800 p-8 text-center text-xs text-slate-500">
            No lessons match the current search and filter criteria.
          </div>
        ) : (
          filteredPhases.map((phase) => {
            const isOpen = expandedSlug === phase.slug;
            const roadmapMeta =
              phase.phase_number !== null
                ? roadmapByPhaseNum.get(`phase ${phase.phase_number}`)
                : undefined;
            const phasePct = roadmapMeta?.lessons_total
              ? Math.round((roadmapMeta.lessons_complete / roadmapMeta.lessons_total) * 100)
              : 100;
            const hours = (phase.total_estimated_minutes / 60).toFixed(1);

            return (
              <div
                key={`${phase.source}-${phase.slug}`}
                className={`rounded-xl border transition ${
                  isOpen
                    ? 'border-emerald-500/40 bg-slate-950/90 md:col-span-2'
                    : 'border-slate-800/90 bg-slate-950/60 hover:border-slate-700'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setExpandedSlug(isOpen ? null : phase.slug)}
                  className="flex w-full items-center justify-between gap-3 p-4 text-left"
                >
                  <div className="flex items-start gap-3">
                    <span className="mt-0.5 text-slate-400">
                      {isOpen ? (
                        <ChevronDown className="h-4 w-4 text-emerald-400" />
                      ) : (
                        <ChevronRight className="h-4 w-4" />
                      )}
                    </span>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        {phase.phase_number !== null ? (
                          <span className="rounded bg-indigo-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-300">
                            Phase {String(phase.phase_number).padStart(2, '0')}
                          </span>
                        ) : (
                          <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-300">
                            Custom Track
                          </span>
                        )}
                        <h3 className="text-sm font-semibold text-slate-100">{phase.title}</h3>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-400">
                        <span>{phase.lesson_count} lessons</span>
                        <span>·</span>
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" /> ~{hours}h
                        </span>
                        {roadmapMeta && (
                          <>
                            <span>·</span>
                            <span className="text-emerald-400">
                              {roadmapMeta.lessons_complete}/{roadmapMeta.lessons_total} complete ({phasePct}%)
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </button>

                {isOpen && (
                  <div className="border-t border-slate-800/80 px-4 pb-4 pt-3">
                    <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-2">
                      {phase.lessons.map((lesson) => {
                        const pathKey = `path:${lesson.doc_path}`;
                        const runKey = `run:${lesson.doc_path}`;
                        const runCmd = buildLessonRunCommand(lesson);
                        const vscodeUri = buildVsCodeUri(repoRoot, lesson.doc_path, isSnapshot);

                        return (
                          <div
                            key={lesson.doc_path}
                            className="rounded-lg border border-slate-800/80 bg-slate-900/70 p-3 text-xs"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <div className="font-semibold text-slate-100">{lesson.title}</div>
                                {lesson.hook && (
                                  <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{lesson.hook}</p>
                                )}
                              </div>
                              {lesson.lesson_type && (
                                <span className="shrink-0 rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-medium text-indigo-300">
                                  {lesson.lesson_type}
                                </span>
                              )}
                            </div>

                            <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                              {lesson.languages.slice(0, 4).map((lang) => (
                                <span
                                  key={lang}
                                  className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300"
                                >
                                  {lang}
                                </span>
                              ))}
                              {lesson.time_label && (
                                <span className="inline-flex items-center gap-1 rounded bg-slate-800/80 px-1.5 py-0.5 text-[10px] text-slate-300">
                                  <Clock className="h-2.5 w-2.5" />
                                  {lesson.time_label}
                                </span>
                              )}
                            </div>

                            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/70 pt-2 text-[11px] text-slate-400">
                              <span className="truncate font-mono text-[10px] text-slate-500" title={lesson.doc_path}>
                                {lesson.doc_path}
                              </span>
                              <div className="flex shrink-0 items-center gap-2">
                                {lesson.has_code && (
                                  <span className="inline-flex items-center gap-0.5 text-emerald-400" title="Code implementation present">
                                    <Code2 className="h-3 w-3" /> code
                                  </span>
                                )}
                                {lesson.has_quiz && (
                                  <span className="inline-flex items-center gap-0.5 text-indigo-300" title="Quiz present">
                                    <FileCheck2 className="h-3 w-3" /> quiz
                                  </span>
                                )}
                                {lesson.has_outputs && (
                                  <span className="inline-flex items-center gap-0.5 text-slate-300" title="Reusable artifact outputs">
                                    <FolderGit2 className="h-3 w-3" /> outputs
                                  </span>
                                )}
                              </div>
                            </div>

                            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                              {lesson.prerequisites.length > 0 ? (
                                <div className="text-[10px] text-slate-500">
                                  <span className="font-semibold text-slate-400">Prerequisites:</span>{' '}
                                  {lesson.prerequisites.join(', ')}
                                </div>
                              ) : (
                                <span className="text-[10px] text-slate-500">Prerequisites: None</span>
                              )}

                              <div className="flex flex-wrap items-center gap-1.5">
                                {vscodeUri ? (
                                  <a
                                    href={vscodeUri}
                                    title={vscodeUri}
                                    className="inline-flex items-center gap-1 rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300 transition hover:bg-emerald-500/20"
                                  >
                                    <ExternalLink className="h-2.5 w-2.5" />
                                    <span>Open in VS Code</span>
                                  </a>
                                ) : (
                                  <span
                                    title="Available when running locally via make dashboard"
                                    className="inline-flex cursor-not-allowed items-center gap-1 rounded border border-slate-800 bg-slate-950 px-2 py-0.5 text-[10px] text-slate-500 opacity-60"
                                  >
                                    <ExternalLink className="h-2.5 w-2.5" />
                                    <span>Open in VS Code</span>
                                  </span>
                                )}

                                <button
                                  type="button"
                                  onClick={() => handleCopy(pathKey, lesson.doc_path)}
                                  className="inline-flex items-center gap-1 rounded border border-slate-800 bg-slate-950 px-2 py-0.5 text-[10px] text-slate-300 transition hover:border-slate-700 hover:text-emerald-300"
                                >
                                  {copiedKey === pathKey ? (
                                    <Check className="h-2.5 w-2.5 text-emerald-400" />
                                  ) : (
                                    <Copy className="h-2.5 w-2.5" />
                                  )}
                                  <span>Path</span>
                                </button>
                                {lesson.has_code && (
                                  <button
                                    type="button"
                                    onClick={() => handleCopy(runKey, runCmd)}
                                    title={runCmd}
                                    className="inline-flex items-center gap-1 rounded border border-slate-800 bg-slate-950 px-2 py-0.5 text-[10px] text-indigo-300 transition hover:border-indigo-500/40"
                                  >
                                    {copiedKey === runKey ? (
                                      <Check className="h-2.5 w-2.5 text-emerald-400" />
                                    ) : (
                                      <Terminal className="h-2.5 w-2.5" />
                                    )}
                                    <span>Run Cmd</span>
                                  </button>
                                )}
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
