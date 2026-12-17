#!/bin/sh
# Install the checked-out release without a registry account. No Compose state is changed.
set -eu
version=${1:-$(git describe --tags --exact-match HEAD)}
printf '%s\n' "$version" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$' || exit 2
commit=$(git rev-parse --verify "refs/tags/$version^{commit}")
[ "$commit" = "$(git rev-parse HEAD)" ] || {
    echo "Check out the matching release first." >&2
    exit 2
}
dir=$(mktemp -d)
image=around-our-table-linux-amd64.tar.gz
trap 'rm -f -- "$dir/SHA256SUMS" "$dir/$image" && rmdir "$dir"' EXIT
base="https://github.com/da-m4rTi/around-our-table/releases/download/$version"
for file in SHA256SUMS "$image"; do
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 -o "$dir/$file" "$base/$file"
done
(
    cd "$dir"
    grep -E '^([0-9a-f]{64})  around-our-table-linux-amd64\.tar\.gz$' SHA256SUMS | sha256sum --strict -c -
)
docker load -i "$dir/$image"
tag="around-our-table:$version"
revision=$(docker image inspect "$tag" --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}')
[ "$revision" = "$commit" ] || { echo "Unexpected image revision" >&2; exit 1; }
printf 'Verified %s at %s\n' "$tag" "$revision"
printf 'Start with AOT_IMAGE=%s docker compose up -d --wait --no-build\n' "$tag"
