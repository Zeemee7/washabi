#!/usr/bin/env bash
set -euo pipefail

remote="${1:-origin}"
branch="${MAIN_BRANCH:-main}"

version="$(date -u +%Y%m%d.%H%M%S).0.0"

if git ls-remote --exit-code --tags "$remote" "refs/tags/$version" >/dev/null 2>&1; then
  echo "Tag $version already exists on $remote." >&2
  exit 1
fi

git push "$remote" "refs/heads/$branch:refs/heads/$branch"
commit="$(git rev-parse "refs/heads/$branch")"
git tag "$version" "$commit"
git push "$remote" "refs/tags/$version"
printf '%s\n' "$version"
