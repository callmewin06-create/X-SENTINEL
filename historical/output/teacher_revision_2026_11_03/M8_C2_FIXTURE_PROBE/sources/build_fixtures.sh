#!/usr/bin/env bash
# Build benign fixture copies and record provenance. Never executes a PE.
set -Eeuo pipefail
export LC_ALL=C
umask 077

if (( $# > 1 )); then
    printf 'Usage: bash %s [output-parent-directory]\n' "$0" >&2
    exit 64
fi

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
native_source="$script_dir/native_benign_fixture.c"
managed_source="$script_dir/ReviewedBenignFixture.cs"
output_parent="${1:-$script_dir/builds}"
mkdir -p -- "$output_parent"
output_parent="$(cd -- "$output_parent" && pwd -P)"
build_dir="$(mktemp -d "$output_parent/fixtures-build-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")"
build_log="$build_dir/build.log"
status_file="$build_dir/BUILD_STATUS.txt"
printf 'STARTED\n' > "$status_file"

# Keep a console descriptor while compiler output goes to an auditable log.
exec 3>&1
printf 'Fresh build directory: %s\nBuild log: %s\n' "$build_dir" "$build_log" >&3
exec > "$build_log" 2>&1

on_error() {
    local code=$?
    trap - ERR
    printf 'FAILED exit_code=%s\n' "$code" > "$status_file"
    printf 'Build failed (exit %s). Inspect %s\n' "$code" "$build_log" >&3
    exit "$code"
}
trap on_error ERR

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    return 1
}

resolve_tool() {
    local requested="$1"
    local resolved
    resolved="$(command -v "$requested")" || {
        printf 'ERROR: required tool not found: %s\n' "$requested" >&2
        return 1
    }
    [[ -f "$resolved" ]] || {
        printf 'ERROR: expected an executable file, got: %s\n' "$resolved" >&2
        return 1
    }
    printf '%s\n' "$resolved"
}

record_command() {
    printf '%q ' "$@" >> "$build_dir/commands.sh"
    printf '\n' >> "$build_dir/commands.sh"
    printf 'COMMAND: '
    printf '%q ' "$@"
    printf '\n'
    "$@"
}

printf 'Build started UTC: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf 'Script directory: %s\nOutput directory: %s\n' "$script_dir" "$build_dir"
printf 'No PE execution or claim of matching historical binary hashes.\n'
uname -a > "$build_dir/host.txt"
[[ -s "$native_source" ]] || fail "missing or empty source: $native_source"
[[ -s "$managed_source" ]] || fail "missing or empty source: $managed_source"

# Resolve BOTH compilers before invoking either build. An absent C# compiler fails.
sha256_tool="$(resolve_tool sha256sum)"
native_cc="$(resolve_tool "${XS_FIXTURE_NATIVE_CC:-x86_64-w64-mingw32-gcc}")"
if [[ -n "${XS_FIXTURE_MANAGED_CC:-}" ]]; then
    managed_cc="$(resolve_tool "$XS_FIXTURE_MANAGED_CC")"
elif command -v csc > /dev/null 2>&1; then
    managed_cc="$(resolve_tool csc)"
elif command -v mcs > /dev/null 2>&1; then
    managed_cc="$(resolve_tool mcs)"
else
    fail 'neither csc nor mcs was found; no build is marked complete'
fi

printf 'Native compiler: %s\nManaged compiler: %s\n' "$native_cc" "$managed_cc" \
    > "$build_dir/compiler_paths.txt"
"$sha256_tool" "$native_source" "$managed_source" > "$build_dir/sources.sha256"
"$sha256_tool" "$native_cc" "$managed_cc" > "$build_dir/compiler_files.sha256"
"$sha256_tool" "${BASH_SOURCE[0]}" > "$build_dir/builder.sha256"
"$native_cc" --version > "$build_dir/native_compiler_version.txt"
"$native_cc" -dumpmachine > "$build_dir/native_target.txt"
case "${managed_cc##*/}" in
    mcs|mcs.exe) "$managed_cc" --version > "$build_dir/managed_compiler_version.txt" ;;
    csc|csc.exe) "$managed_cc" -version > "$build_dir/managed_compiler_version.txt" ;;
    *) fail 'managed compiler must be named csc or mcs so its version command is explicit' ;;
esac
[[ -s "$build_dir/native_compiler_version.txt" ]] || fail 'empty native compiler version'
[[ -s "$build_dir/managed_compiler_version.txt" ]] || fail 'empty managed compiler version'

# This directory was created by mktemp, so no stale fixture can satisfy checks.
cd -- "$build_dir"
printf '# Commands executed in %q\n' "$build_dir" > "$build_dir/commands.sh"
record_command "$native_cc" -O2 -s -Wl,--build-id=none \
    "$native_source" -o "$build_dir/native_original.exe"
[[ -s "$build_dir/native_original.exe" ]] || fail 'native compiler produced no nonempty output'

record_command "$managed_cc" -target:exe -platform:x86 -optimize+ \
    "-out:$build_dir/ReviewedBenignFixture.exe" "$managed_source"
[[ -s "$build_dir/ReviewedBenignFixture.exe" ]] || fail 'managed compiler produced no nonempty output'

"$sha256_tool" "$build_dir/native_original.exe" "$build_dir/ReviewedBenignFixture.exe" \
    > "$build_dir/outputs.sha256"
printf 'Build finished UTC: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf 'COMPLETE_BUILD_ONLY\n' > "$status_file"
printf 'Build completed. Outputs and hashes: %s\nNo PE was executed or functionally validated.\n' \
    "$build_dir" >&3
