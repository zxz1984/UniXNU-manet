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

The macOS link also pulls libArmCpu.a, whose ArmCpu.cpp declares seven more
weak_import symbols that sheng's platform archives define (final-link audit,
local kernel build 2026-12-22): the three ml_arm_sleep / psci-idle platform
hooks (written by ArmCpu itself only when boot-args platform-sleep=1 or
armcpu-psci-idle are set, so NULL initializers keep them off), the panel /
external-display / system-sleeping uint32 flags read in psciIdleEnter, and
the sheng GPU-render scheduler query. manet has no such platform driver yet,
so the archive supplies safe inactive values: flags 0 = panel on / external
display off / system awake, and the query reports no active GPU render.

Objects are compiled with the kernel target from kernel_target (UNIXNU_XNU_
ARCH / UNIXNU_IOS_VERSION) and audited with check_object, so an arm64e kernel
never again receives an arm64 stub archive (final-link failure: "found
architecture 'arm64', required architecture 'arm64e.kernel'").
"""
import subprocess
from pathlib import Path

from kernel_target import ARCH, TRIPLE, check_object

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
armcpu_hooks = """/* ArmCpu weak_import platform hooks and state flags, deferred on manet (see docstring). */
typedef int boolean_t;
typedef void *cpu_id_t;
void (*arm64_platform_sleep_hook) (boolean_t boot_cpu) = 0;
boolean_t (*arm64_platform_idle_enter_hook) (cpu_id_t cpu_id, boolean_t no_local_timer,
                                             boolean_t (*migrate_local_timers) (void)) = 0;
void (*arm64_platform_idle_resume_hook) (cpu_id_t cpu_id) = 0;
volatile unsigned int native_legacy_panel_off = 0;
volatile unsigned int native_external_display_active = 0;
volatile unsigned int sheng_system_sleeping = 0;
int sheng_sched_has_active_gpu_render (void) { return 0; }
"""
display_stub = "/* Real display archive supplies its initialization hooks. */\n" if display_enabled \
    else "void native_legacy_display_probe(void) {}\n"
source.write_text(macos_hooks + armcpu_hooks + display_stub)
obj = OUT / "link-stubs.o"
sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
subprocess.run(
    ["xcrun", "--sdk", "iphoneos", "clang", "-target", TRIPLE, "-arch", ARCH,
     "-isysroot", sdk, "-mkernel", "-ffreestanding", "-fno-builtin", "-c",
     str(source), "-o", str(obj)],
    check=True,
)
check_object(obj.read_bytes(), 'link-stubs.o')
archive = OUT / "libZornLinkStubs.a"
archive.unlink(missing_ok=True)
subprocess.run(["xcrun", "ar", "rcs", str(archive), str(obj)], check=True)
print(f'zorn link stubs: {TRIPLE} object audit passed')
print(archive)
