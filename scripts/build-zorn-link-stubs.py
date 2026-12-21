#!/usr/bin/env python3
"""Define symbols the development kernel references before manet has those drivers.

Without the display profile, native_legacy_display_probe has an empty
development-only definition. With GopFramebuffer selected, this archive has
no display symbol: the qualified real archive supplies both lifecycle hooks.

The macOS 27.3 os series additionally references board hooks that sheng
provides via its sheng-source-storage archive and BootUiTraceProbe (run
50812169269 link audit): native_owner_root_accepted / native_owner_root_
mount_device (macos-owner-root-authenticated-open.patch), native_gpu_addon_
stage (macos-gpu-bundles-sandbox-map.patch) and native_exit_trace
(macos-droidvm-k27-parity.patch exit-trace). manet defers the features they
gate, so the archive supplies inert defaults: accepted=0 makes the
authenticated-open helper return EAUTH, stage=0 keeps the GPU bundle paths
inactive, and exit-trace becomes a no-op.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/zorn-stubs"
OUT.mkdir(parents=True, exist_ok=True)
source = OUT / "link-stubs.c"
display_enabled = "CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y" in (ROOT.parent / ".config").read_text().splitlines()
macos_hooks = """/* macOS os-series board hooks, deferred on manet (see docstring). */
volatile int native_owner_root_accepted = 0;
volatile unsigned int native_owner_root_mount_device = 0;
volatile int native_gpu_addon_stage = 0;
void native_exit_trace(int pid, const char *name, int status) { (void)pid; (void)name; (void)status; }
"""
display_stub = "/* Real display archive supplies its initialization hooks. */\n" if display_enabled \
    else "void native_legacy_display_probe(void) {}\n"
source.write_text(macos_hooks + display_stub)
obj = OUT / "link-stubs.o"
sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
subprocess.run(
    ["xcrun", "--sdk", "iphoneos", "clang", "-target", "arm64-apple-ios17.0",
     "-isysroot", sdk, "-mkernel", "-ffreestanding", "-fno-builtin", "-c",
     str(source), "-o", str(obj)],
    check=True,
)
archive = OUT / "libZornLinkStubs.a"
archive.unlink(missing_ok=True)
subprocess.run(["xcrun", "ar", "rcs", str(archive), str(obj)], check=True)
print(archive)
