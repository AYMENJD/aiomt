#!/usr/bin/env bash
# Print the release notes for a tag: a link to the changes and the version of the engine.
# Usage: release-notes.sh TAG. Needs the full git history.
set -euo pipefail

tag="$1"
repository="https://github.com/${GITHUB_REPOSITORY:?}"
engine=aiomt/rust/vendor/tinytranslate

# A stable release is compared with the last stable one, not with its own betas.
skip=()
if [[ ! "${tag#v}" =~ [a-z] ]]; then
  skip=(--exclude 'v*[a-z]*')
fi
previous=$(git describe --tags --abbrev=0 --match 'v*' "${skip[@]}" "$tag^" 2>/dev/null || true)

if [[ -n "$previous" ]]; then
  printf '## Changes\n\n[%s...%s](%s/compare/%s...%s)\n\n' \
    "$previous" "$tag" "$repository" "$previous" "$tag"
fi

version=$(sed -n 's/^version = "\([^"]*\)"/\1/p' "$engine/Cargo.toml" | head -1)
{ read -r upstream; read -r commit; } < "$engine/UPSTREAM"
printf '## tinytranslate\n\n| Version | Commit |\n| --- | --- |\n'
printf '| %s | [%s](%s/commit/%s) |\n' "$version" "${commit:0:7}" "$upstream" "$commit"
