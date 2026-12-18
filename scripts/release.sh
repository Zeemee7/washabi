#!/usr/bin/env bash
set -euo pipefail

remote="${1:-origin}"
branch="${MAIN_BRANCH:-main}"

git fetch "$remote" "$branch"
commit="$(git rev-parse FETCH_HEAD)"
timestamp="$(date -u +%Y%m%d%H%M%S)"
version="${timestamp}.0.0"

if git ls-remote --exit-code --tags "$remote" "refs/tags/$version" >/dev/null 2>&1; then
  echo "Tag $version already exists on $remote." >&2
  exit 1
fi

git tag "$version" "$commit"
git push "$remote" "refs/tags/$version"
printf '%s\n' "$version"
