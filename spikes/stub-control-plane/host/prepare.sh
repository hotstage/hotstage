#!/usr/bin/env bash
# Prepare everything the stub needs, before any run and without root:
#   - the actions/checkout tarball, fetched once from codeload.github.com
#     anonymously and checked against the SHA-256 P1-01 recorded;
#   - the local test repository (bare, one deterministic commit);
#   - the stub binary, built with the verified Go toolchain;
#   - the spike CA (name-constrained to hotstage.localhost).
# Everything goes under $HS_STUB_DIR (default ~/hotstage-spike/stub). It
# refuses to overwrite anything that already exists.
set -euo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
dir=${HS_STUB_DIR:-$HOME/hotstage-spike/stub}
go=${HS_GO:-$dir/toolchain/go/bin/go}
sha=3d3c42e5aac5ba805825da76410c181273ba90b1
# From spikes/protocol/fixtures/f01-checkout/014-codeload-tarball.json.
want=b59292069298c7be5ffd9c636431a229faff70ece00e0c24fd31baeb7b309fa3

tar=$dir/actions/actions/checkout/$sha.tar.gz
if [[ ! -e $tar ]]; then
  mkdir -p "$(dirname "$tar")"
  tmp=$(mktemp "$tar.XXXX")
  timeout 120 curl --fail --silent --show-error --location --proto '=https' \
    --output "$tmp" "https://codeload.github.com/actions/checkout/tar.gz/$sha"
  got=$(sha256sum "$tmp" | cut -d' ' -f1)
  if [[ $got != "$want" ]]; then
    rm -f "$tmp"
    echo "checkout tarball SHA-256 $got does not match $want" >&2
    exit 1
  fi
  mv "$tmp" "$tar"
  echo "checkout tarball: $sha, SHA-256 $got (matches P1-01)"
else
  echo "checkout tarball already present: $tar"
fi

repo=$dir/repos/hotstage/hello
if [[ ! -e $repo ]]; then
  work=$(mktemp -d)
  git -C "$work" init -q -b main
  printf '# hello\n\nThe P1-02 stub serves this repository to actions/checkout.\n' >"$work/README.md"
  printf 'hello from the stub'"'"'s git endpoint\n' >"$work/hello.txt"
  git -C "$work" add README.md hello.txt
  GIT_AUTHOR_DATE=2026-12-14T00:00:00Z GIT_COMMITTER_DATE=2026-12-14T00:00:00Z \
    git -C "$work" -c user.name=Hotstage -c user.email=spike@hotstage.invalid \
    -c commit.gpgsign=false commit -q -m "Test repository for the P1-02 stub"
  mkdir -p "$(dirname "$repo")"
  git clone -q --bare "$work" "$repo"
  rm -rf "$work"
  echo "test repository: $repo at $(git -C "$repo" rev-parse HEAD)"
fi

if [[ ! -e $dir/hsstub ]]; then
  (cd "$here/stub" && GOTOOLCHAIN=local GOPATH=$dir/gopath GOCACHE=$dir/gocache \
    "$go" build -trimpath -o "$dir/hsstub" .)
  echo "stub built: $dir/hsstub ($("$go" version))"
fi

mkdir -p "$dir/state"
chmod 0700 "$dir/state"
if [[ ! -e $dir/state/ca.pem ]]; then
  "$dir/hsstub" ca -dir "$dir/state"
  echo "spike CA: $dir/state/ca.pem (key alongside, 0600)"
fi
