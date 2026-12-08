#!/usr/bin/env bash
# Thin wrapper around the workspace-local REA install: portable Node plus the Rizin 0.9.1 that ships
# with Cutter 2.5.0 (the only official Windows build with the Ghidra decompiler plugin). Nothing here
# is installed system-wide.
#
#   tools/rea.sh rz <file> "<rizin commands>" [base] [extra rea options...]
#       Run one Rizin command through REA (`rea execute-rizin-command`) as a MIPS32 little-endian raw
#       image mapped at <base> (default 0x0896B200, the load address every .ovl shares). The command
#       may decompile with `pdg`; functions the analysis does not reach need `af` first, e.g.
#       "aaa; af @ 0x0898ef00; pdg @ 0x0898ef00". Prints an evidence line plus Rizin's stdout.
#   tools/rea.sh rzel <elf> "<rizin commands>"
#       The same for an ELF module (the decrypted EBOOT.BIN): Rizin's ELF loader maps the segments at
#       their virtual addresses, so code addresses are the ELF ones. Never give a raw base for these:
#       REA would map file offset 0 at that address instead and every function shifts by 0x1D4.
#   tools/rea.sh pdg <ovl> <addr> [<addr> ...]
#       Decompile functions of an overlay module (.ovl), one REA run per address. `af` analyses the
#       original code; then the function's tail jumps into the main module are rewritten as calls in
#       Rizin's io cache (the file is never written), so they decompile as sub_<target>(args)
#       instead of halt_baddata() or a bare return. When such a jump is the function's last
#       instruction, the code at the function's end becomes `jr ra; nop` for that run, so if
#       that is the entry of the next function, decompile that one in its own run.
#   REA_JSON=1 tools/rea.sh rz ...   print the raw REA JSON envelope instead
#   tools/rea.sh <other rea command> [args]
#       e.g. `doctor` or `setup --client zcode --dry-run`.
#
# Every Rizin command is prefixed with the settings REA cannot pass itself:
#   - little-endian decoding (Rizin's MIPS decoder defaults to big-endian);
#   - the SLEIGH spec directory: .tools/sleigh-psp-eabi is a copy of Cutter's specs in which the
#     MIPS32 compiler specs are the EABI ones (integer args in a0-a3 then t0-t3), matching the game's
#     code; the stock "default" spec only knows a0-a3, so it drops the 5th-8th arguments;
#   - a retry with analysis.vars=false when Rizin models a byte-written stack buffer as overlapping
#     4-byte variables and the decompiler refuses ("extends beyond the end of the address space").
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
T=$ROOT/.tools
CUTTER=$T/cutter/Cutter-v2.5.0-Windows-x86_64
export REA_RIZIN_COMMAND=$(cygpath -w "$CUTTER/rizin.exe")
PREFIX="e cfg.bigendian=false; e ghidra.sleighhome=$(cygpath -m "$T/sleigh-psp-eabi");"
rea() { "$T/node-v24.23.0-win-x64/node.exe" "$T/rea/node_modules/rea-agents/scripts/rea.mjs" "$@"; }

run_rz() { # run_rz <file> "<rizin commands>" [base|elf] [extra rea options...]
  local f=$1 c=$2
  shift 2
  local b=0x0896B200
  if [ $# -gt 0 ] && [[ $1 != -* ]]; then b=$1; shift; fi
  local map=(--asm-arch mips --asm-bits 32 --base-address "$b")
  [ "$b" = elf ] && map=()  # ELF loader: segments are mapped at their virtual addresses
  local out
  out=$(rea execute-rizin-command "$f" "$PREFIX $c" "${map[@]}" --json "$@") || {
    printf '%s\n' "$out" >&2; exit 1; }
  if printf '%s' "$out" | grep -q 'extends beyond the end of the address space'; then
    echo 'note: retrying with analysis.vars=false (Rizin mis-modelled a stack buffer)' >&2
    out=$(rea execute-rizin-command "$f" "$PREFIX e analysis.vars=false; $c" \
          "${map[@]}" --json "$@") || { printf '%s\n' "$out" >&2; exit 1; }
  fi
  if [ "${REA_JSON:-0}" = 1 ]; then
    printf '%s\n' "$out"
  else
    rm -f "${TMP_OUT:-}"
    TMP_OUT=$(mktemp) && printf '%s\n' "$out" > "$TMP_OUT"
    python -I "$ROOT/tools/rea_out.py" "$(cygpath -w "$TMP_OUT")"
  fi
}

trap '[ -z "${TMP_OUT:-}" ] || rm -f "$TMP_OUT"' EXIT

cmd=$1; shift
case "$cmd" in
  rz)
    run_rz "$@"
    ;;
  rzel)
    run_rz "$1" "$2" elf
    ;;
  pdg)
    f=$1; shift
    for a in "$@"; do
      a=$(printf '0x%x' $((16#${a#0x})))  # accepts what ovl_tool.py prints: with or without 0x
      # Rizin's own function end: a tail jump stops its flow, so the padding or the pointer-only
      # function that follows is not dragged in, unlike with the call-target census of ovl_tool.py.
      end=''
      size=$(REA_JSON=1 run_rz "$f" "af @ $a; afij @ $a" | python -I "$ROOT/tools/rea_out.py" - --fn-size || true)
      [ -n "$size" ] && end=$(printf '0x%x' $((a + size)))
      patch=$(python -I "$ROOT/tools/ovl_tool.py" tailpatch "$(cygpath -w "$f")" "$a" ${end:+--end "$end"})
      c="af @ $a;"
      [ -n "$patch" ] && c="$c e io.cache=true; $patch;"
      run_rz "$f" "$c pdg @ $a"
    done
    ;;
  *)
    rea "$cmd" "$@"
    ;;
esac
