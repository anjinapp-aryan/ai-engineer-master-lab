#!/usr/bin/env bash
set -euo pipefail

# Sync local tracking branch with upstream/main and run baseline sanity checks.
# Usage:
#   scripts/sync_upstream.sh [--dry-run] [--merge | --rebase] [--branch <name>] [--full-projects] [--skip-checks]

UPSTREAM_REMOTE="upstream"
TARGET_BRANCH="main"
MODE="merge"
DRY_RUN=0
SKIP_CHECKS=0
FULL_PROJECTS=0

usage() {
  cat <<'EOF'
Usage: scripts/sync_upstream.sh [options]

Options:
  --dry-run        Fetch upstream, preview incoming commits, and test merge cleanliness without modifying HEAD
  --merge          Merge upstream/<branch> into current branch (default)
  --rebase         Rebase current branch onto upstream/<branch>
  --branch <name>  Upstream branch to sync from (default: main)
  --full-projects  Run project_test.py across all ready projects (instead of smoke project)
  --skip-checks    Skip post-sync sanity checks
  -h, --help       Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --merge)
      MODE="merge"
      shift
      ;;
    --rebase)
      MODE="rebase"
      shift
      ;;
    --branch)
      if [[ $# -lt 2 ]]; then
        echo "error: --branch requires a branch name" >&2
        exit 2
      fi
      TARGET_BRANCH="$2"
      shift 2
      ;;
    --full-projects)
      FULL_PROJECTS=1
      shift
      ;;
    --skip-checks)
      SKIP_CHECKS=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$REPO_ROOT" ]]; then
  echo "error: not inside a git repository" >&2
  exit 1
fi
cd "$REPO_ROOT"

if ! git remote get-url "$UPSTREAM_REMOTE" >/dev/null 2>&1; then
  echo "error: remote '$UPSTREAM_REMOTE' is not configured" >&2
  echo "       run: git remote add upstream https://github.com/rohitg00/ai-engineering-from-scratch.git" >&2
  exit 1
fi

resolve_python() {
  if command -v python3 >/dev/null 2>&1 && python3 --version >/dev/null 2>&1; then
    echo "python3"
  elif command -v python >/dev/null 2>&1 && python --version >/dev/null 2>&1; then
    echo "python"
  else
    echo ""
  fi
}

run_sanity_checks() {
  local py_cmd
  py_cmd="$(resolve_python)"
  if [[ -z "$py_cmd" ]]; then
    echo "error: Python 3 is required for baseline sanity checks" >&2
    return 1
  fi

  echo "==> Running baseline sanity checks ($py_cmd)..."
  if [[ -f "scripts/audit_lessons.py" ]]; then
    "$py_cmd" scripts/audit_lessons.py
  fi
  if [[ -f "scripts/audit_certifications.py" ]]; then
    "$py_cmd" scripts/audit_certifications.py
  fi
  if [[ -f "scripts/check_readme_counts.py" ]]; then
    "$py_cmd" scripts/check_readme_counts.py
  fi
  if [[ -f "scripts/project_test.py" ]]; then
    if [[ "$FULL_PROJECTS" -eq 1 ]]; then
      "$py_cmd" scripts/project_test.py --all --solution
    else
      "$py_cmd" scripts/project_test.py agent-budget-planner --solution
    fi
  fi
}

echo "==> Fetching $UPSTREAM_REMOTE..."
git fetch "$UPSTREAM_REMOTE"

UPSTREAM_REF="$UPSTREAM_REMOTE/$TARGET_BRANCH"
if ! git rev-parse --verify "$UPSTREAM_REF" >/dev/null 2>&1; then
  echo "error: upstream ref '$UPSTREAM_REF' not found" >&2
  exit 1
fi

CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
INCOMING_COUNT="$(git rev-list --count "HEAD..$UPSTREAM_REF")"

echo "==> Current branch: $CURRENT_BRANCH"
echo "==> Incoming commits from $UPSTREAM_REF: $INCOMING_COUNT"

if [[ "$INCOMING_COUNT" -gt 0 ]]; then
  git log --oneline "HEAD..$UPSTREAM_REF"
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "==> Dry-run conflict check against $UPSTREAM_REF..."
  if git merge-tree --write-tree HEAD "$UPSTREAM_REF" >/dev/null 2>&1; then
    echo "==> Dry-run clean: no merge conflicts detected."
  else
    echo "error: dry-run detected potential merge conflicts with $UPSTREAM_REF" >&2
    exit 1
  fi

  if [[ "$SKIP_CHECKS" -eq 0 ]]; then
    run_sanity_checks
  fi
  echo "==> Dry-run complete."
  exit 0
fi

if [[ -n "$(git status --porcelain)" ]]; then
  echo "error: working tree has uncommitted changes; commit or stash before syncing" >&2
  git status --short >&2
  exit 1
fi

if [[ "$INCOMING_COUNT" -eq 0 ]]; then
  echo "==> Already up to date with $UPSTREAM_REF."
else
  if [[ "$MODE" == "rebase" ]]; then
    echo "==> Rebasing $CURRENT_BRANCH onto $UPSTREAM_REF..."
    git rebase "$UPSTREAM_REF"
  else
    echo "==> Merging $UPSTREAM_REF into $CURRENT_BRANCH..."
    git merge --no-edit "$UPSTREAM_REF"
  fi
fi

if [[ "$SKIP_CHECKS" -eq 0 ]]; then
  run_sanity_checks
fi

echo "==> Sync complete."
