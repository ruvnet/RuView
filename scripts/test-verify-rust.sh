#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export PATH="$tmp:$PATH" output="$tmp/output"
cat > "$tmp/cargo" <<'FAKE'
#!/usr/bin/env bash
echo 'Compiling fixture' >&2
# Require visible progress before Cargo can finish.
for ((i=0; i<50; i++)); do
    if grep -q 'Compiling fixture' "$output"; then
        echo 'test result: ok. 2 passed; 0 failed'
        echo 'test result: ok. 3 passed; 0 failed'
        exit "${fixture_status:-0}"
    fi
    sleep 0.02
done
echo 'Cargo progress was buffered' >&2
exit 1
FAKE
chmod +x "$tmp/cargo"

bash "$root/verify" --rust-only > "$output" 2>&1
grep -q '5 Rust tests passed' "$output"
if fixture_status=101 bash "$root/verify" --rust-only > "$output" 2>&1; then
    echo 'Expected a failed Cargo exit to fail verification' >&2
    exit 1
fi
grep -q 'OVERALL: FAIL' "$output"
