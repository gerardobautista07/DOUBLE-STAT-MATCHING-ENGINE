#!/usr/bin/env bash
# Run in an isolated Actions checkout. Only merge provably disjoint changes.
set -euo pipefail
case "$1" in
  weekly)
    paths=(reports/weekly/{weekly.md,weekly.json,starts.json,start_errors.json})
    protected=(reports/weekly reports/operation reports/ledger)
    ;;
  daily)
    paths=(reports/ledger reports/operation)
    protected=(reports/ledger reports/operation recovery/latest.json)
    ;;
  checkpoint)
    paths=(recovery/latest.json)
    protected=(reports/ledger reports/operation recovery/latest.json)
    ;;
  *) exit 2 ;;
esac
git diff --cached --quiet || exit 3
git add -- "${paths[@]}"
if ! git diff --cached --quiet --diff-filter=a -- reports/ledger; then
  echo "::error::Ledger is append-only"
  exit 4
fi
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
base=$(git rev-parse HEAD)
if ! git diff --cached --quiet; then git commit -m "DD $1: $GITHUB_RUN_ID"; fi
for attempt in 1 2 3; do
  echo "publish $1 attempt=$attempt base=$base"
  if ! git fetch --no-tags --depth=32 origin refs/heads/main; then continue; fi
  tip=$(git rev-parse FETCH_HEAD)
  if git merge-base --is-ancestor HEAD "$tip" && [ "$base" != "$(git rev-parse HEAD)" ]; then exit 0; fi
  git merge-base --is-ancestor "$base" "$tip" || exit 5
  if ! git diff --quiet "$base" "$tip" -- "${protected[@]}" data engine sports_probability models .github/workflows; then
    echo "::error::Concurrent input change, regenerate from main"
    exit 6
  fi
  if [ "$base" = "$(git rev-parse HEAD)" ]; then exit 0; fi
  if [ "$base" != "$tip" ]; then
    git merge --no-edit --no-ff "$tip"
    base=$tip
  fi
  if git push origin HEAD:main; then exit 0; fi
done
exit 7
