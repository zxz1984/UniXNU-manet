# K70 Pro（manet）真机预演手册与分区规划

> 2026-12-21 · 阶段 2 前的排雷文档 · 本会话不碰手机
> 配套仓：unixnu-workspace/{UniXNU-manet, uefi-manet}（均派生自 zorn @1f9e46f / 434f827）

---

## 一、最急：分区共存规划（转给 Ubuntu 会话）

**K70 Pro 装 UniXNU 需要一块独立的 GPT 分区 `unixnu`**，这不是"剩余空间越多越好"的问题，是有硬性要求的：

| 要求 | 值 | 原因 |
|------|-----|------|
| 分区名 | **必须叫 `unixnu`** | UniXNU 内核存储代码按分区名严格绑定，拒绝回退 |
| 类型 GUID | `0fc63daf-8483-4772-8e79-3d69d8477de4`（Linux filesystem） | 同上 |
| 大小 | **按机型弹性定**（见下表） | 分区里装 OS 只读镜像（9~15GB）+ Data 用户数据卷（可大可小）+ 日志 |
| 位置 | 从 userdata 尾部划出 | zorn 已验证"在线缩容 userdata、不丢 Android 数据"可行 |

**分区大小（机型已确认：24GB+1TB 顶配版）**：

| 项 | 值 | 说明 |
|----|-----|------|
| unixnu 分区 | **200 GiB**（机主已拍板） | 最终形态 = Ubuntu + macOS 双系统，空间充裕（见下方"最终形态"） |
| Data 卷 | 首版点亮先用 8GB 快速验证 → 稳定后固定 UUID 重做 **150GiB** seed | sheng 默认 210GiB 在 200GiB 分区里放不下，已按 manet 重算（根镜像 ~20GB + Data 150GiB，留余量）；`--volume-uuid` 固定后换 seed 不用重编内核 |
| 内存 | **24GB LPDDR5X**（比 zorn 的 12GB 翻倍） | macOS 内核窗口后续可从 8GB 提到 16GB，体验上限显著高于 sheng 平板 |

要点：
- 分区变大 = Data 卷（用户数据/App/照片）变大，macOS 档位更实用；OS 镜像本身只占 9~15GB，其余都是 Data 的。
- 分区大小、Data 窗口、LBA 边界都在 `storage/unixnu64.json` 里配置（zorn 用 64GB/8GB Data 的组合，manet 建分区后按实际值重算回填），架构本身不锁 64GB。
- Data 卷越大，构建镜像时间越长；首版点亮建议先用小 Data（8GB）快速验证，点亮后再按分区实际大小放大。

**最终形态（2026-12-21 机主拍板）：Ubuntu + macOS 双系统，不保留安卓系统本体**：

- 硬盘账（1TB 机型）：原厂引导链+关键小分区 ~10-15GB（原样保留）+ Ubuntu 大头（机主自定，500GB+ 没问题）+ unixnu **200GiB**。
- 源码实锤：UniXNU 存储代码严格绑定专用 unixnu 分区（名称+typeGUID+uniqueGUID+边界），**拒绝回退 Android userdata**——安卓 userdata 留多大、甚至将来清掉，对 macOS 侧零影响，空间都可以让给 Ubuntu。
- "不保留安卓系统本体" ≠ 删引导链：xbl/abl/modem/dsp/boot 槽/persist/efs 一律原样保留——fastboot 就住在 xbl/abl 里，它是 Ubuntu 和 macOS 两个系统共同的启动入口 + 救砖线；persist/efs 存 WiFi/BT 地址、传感器校准、DRM，删了永久丢功能，且与装什么系统无关。
- **动分区前必做**：关键原厂小分区全量备份到电脑（xbl/xbl_config/abl/boot_a/boot_b/modem*/dsp*/persist/efs 族/misc，合计几 GB）——这是将来想回安卓的唯一船票。
- 双系统日常切换在 fastboot（bootloader）层选：`fastboot boot` 各自镜像，互不占对方分区；macOS 侧遵守"只 boot 不 flash"纪律。

**内存窗口路线（2026-12-21 机主拍板：24GB 不浪费）**：

- 机制核实：DarwinBoot 加载器从固件内存图挑"最大可用连续窗口"装内核，大小由 board.toml `owned_memory_size` 请求；16GiB 上限只是 UniXNU 构建脚本里的一道校验（`scripts/unixnu/devicetree.py` 一行 if，256MiB~16GiB），加载器 C 代码本身未见 16GiB 硬编码。
- 路线：①首版 **8GiB** 点亮（抄 zorn 已验证配置）→ ②**16GiB**（校验范围内合法值，改一行配置）→ ③**24GiB 全登记实验**（正式里程碑，条件 = 16GiB 稳定运行）：走上游 macos.yml 的 `pre_build` 参数注入一条 sed，把校验上限 0x400000000 → 0x600000000（无需 fork 仓库），board.toml 同步改 0x600000000。
- 失败面：>16GiB 无人试过，失败表现 = 启动早期报错/崩溃，watchdog 自动回收返回 Recovery，参数改回即回退，不伤机器。
- 实话：窗口要求**连续**，固件自己要占一点，实际登记到的可能略小于 24GiB（如 23.x GiB），以加载器报告的 usable 为准。

**给 Ubuntu 会话的三句话**：

1. 装 Ubuntu 时**别把 userdata 剩余空间分完**——给 UniXNU 留 **200GB** 连续空间（最终形态：引导链小分区 ~15GB + Ubuntu 自定 500GB+ + unixnu 200GB，非常充裕）。
2. 或者更省事：Ubuntu 装完后，在 Recovery（OrangeFox/TWRP）或 Ubuntu 里用 parted/gdisk 从 userdata 尾部缩出 200GB 建 `unixnu` 分区（空着即可，内容 UniXNU 自己写）。
3. **谁都别动**：xbl/abl/modem/dsp 等原厂分区、boot_a/boot_b 槽、**persist/efs 族**（WiFi/BT 地址、传感器校准、DRM——删了永久丢）。缩分区前先把关键原厂小分区备份到电脑。

## 二、构建路线修正（重要认知）

之前"先 iOS 26 点亮"的路线**要改**，原因：zorn 仓的 CI 分析实锤——

| 构建线 | 公开 CI 能否出完整镜像 | 说明 |
|--------|----------------------|------|
| **iPadOS 17.7.11**（board.toml 默认） | ✅ **能** | 公开 Apple CDN IPSW（URL 已在 board.toml），UniXNU 官方 `package` workflow（macos-26 runner）直接出 boot 镜像；sheng 同款构建路 |
| iOS 26.6.2（zorn 主线） | ❌ 不能 | 需要 kerrinz 的 self-hosted runner + `ZORN_V371_VERIFIED` 私有输入清单 + 私有 prepared source tree |
| macOS 27.3 | 待验证 | 组件 ABI 官方支持；arm64e profile 在 manet 无人跑过 |

**修正后的点亮顺序**：

1. **iPadOS 17.7.11**：公开 CI 出镜像 → 真机点亮（目标：UEFI 菜单 → 锁屏/桌面）。GPU 走旧线（AdrenoMetal/Turnip，zorn 已退役但代码还在），先看见桌面，不追求流畅。
2. **iOS 26.6.2 arm64e**：复刻 zorn 的私有 prepared inputs（或联系 kerrinz 要），上了这条线才有 100fps 的 NativeMetal。
3. **macOS 27.3**：平台站稳后切换 profile，冲 Apple ID 档位。

manet 仓的 `package.yml` 已按此修正：保留公开的 preflight（DTS 编译+配置校验）和 NativeMetal staging 两个 job，删掉了 manet 没法跑的私有 repack job。

## 三、真机安全纪律（照抄 zorn 实机操作规范）

- **唯一允许的刷写动作：无。** 全程只用 `fastboot boot xxx.img`（内存临时启动，断电重启就回原系统）。上游 `unixnu build userdata` 输出里会打印 `fastboot flash userdata`——那是旧命令模板，**禁止执行**。
- 看门狗：临时启动带独立 watchdog + 600 秒自动回收上限（zorn 两轮实测 334/396 秒自动返回 Recovery）。
- 救砖底线：只要 xbl/abl 没动过，fastboot 永远可用，手机刷不死。**绝对不碰 xbl/abl/modem/dsp/fsc 分区。** 最坏情况 EDL 9008 深刷兜底（小米授权制，尽量别走到这步）。
- 缩容 userdata 属于有风险操作（有先例但非零风险）：**操作前先完整备份**。

## 四、真机阶段操作预演（逐步）

| 步 | 动作 | 通过标准 | 失败动作 |
|----|------|----------|----------|
| 0 | Ubuntu 完工，手机回正常系统，确认 `fastboot devices` 可见 | 有序列号 | 检查驱动/线 |
| 1 | 备份 → 建 `unixnu` 64GB 分区 | `ls /dev/block/by-name/unixnu` 出现 | 检查 parted/gdisk 操作 |
| 2 | 回填 manet 的 `storage/unixnu64.json`（实际 LBA/serial/GUID） | 构建器校验通过 | — |
| 3 | CI 出 `boot-*.img`（iPadOS 17 线） | 下载到本机 | 看 Actions 日志 |
| 4 | `fastboot boot boot-*.img` | 屏幕出现 UEFI 菜单（5 秒倒计时） | 走 shennong 六版迭代法：反汇编 stub 崩溃模块 |
| 5 | 菜单选 Boot XNU | 串口/屏幕出现内核日志 → panic screen 有 stage 条 | 按最后 stage 条定位（shennong 文档是现成对照表） |
| 6 | 内核走到 vfs_mountroot 后 | 挂载 unixnu 分区上的 OS 镜像 | 检查 storage profile 环境变量 |
| 7 | 锁屏 → 桌面 | 触控能点 | 读触控 IC ID（下一步） |
| 8 | 探测触控 IC（manet 第一嫌疑差异点） | 从内核日志/IORegistry 读到真实 IC | FT3683 驱动在，但 manet IC 可能不同，需新驱动 |
| 9 | 生成 manet 专属设备身份 `unique_chip_id`（`openssl rand -hex 4`，**不抄 zorn**） | 写入构建配置 | — |
| 10 | 迭代驱动（WiFi WCN7851 → 充电 → 音频） | 逐项点亮 | 对照 zorn 同模块代码小改 |

## 五、manet vs zorn 差异速查（排错时先查这张表）

| 部件 | manet (K70 Pro) | zorn (K80) | 风险级 |
|------|-----------------|------------|--------|
| 触控 IC | 未知（2160Hz 瞬时采样） | FT3683（135Hz 验证过） | 🔴 高：驱动可能要新写 |
| 面板 | 华星 C8 2K 3200×1440 | 待查 | 🟡 中：显示时序/背光参数 |
| WiFi/BT | WCN7851（拆解实锤） | WCN7850（验证过） | 🟢 低：同族 ath12k |
| 充电 | 120W 双澎湃 P2 + 澎湃 G1 | 90W 方案 | 🟡 中：UEFI 电源链可能要摘（shennong 先例） |
| 功放 | IC 待查 | 双 CS35L43（验证过） | 🟡 中：AudioReach 图 |
| 内存 | 12/16/24GB | 12GB | 🟢 低：DTS reg 改一行 |
| SoC | SM8650 | SM8650-AB | 🟢 无：平台层直接继承 |

## 六、已完成的准备（本会话产出）

- `UniXNU-manet/`：设备仓骨架（标识全部 manet 化，构建器解析全通过，基线已提交）
- `uefi-manet/`：UEFI 板级包骨架（原样副本 + 声明，内部路径保留防断链）
- `package.yml`：CI 已 manet 化（公开 job 就绪，私有 job 已删）
- `K70Pro-macOS-移植资料地图.md`：生态现状与预期档位
- 本手册：分区规划 + 安全纪律 + 操作预演

## 七、等手机回来后的第一件事

1. `fastboot getvar product` 确认 `manet`（防呆）
2. 确认分区布局（Ubuntu 装在哪、unixnu 建了没）
3. 触发公开 CI 构建第一版镜像
4. `fastboot boot` 首次点亮，抓 UEFI 日志

## 八、macOS 27.3 主线骨架落地（2026-12-21，commit 43b5f37）

直接 macOS 路线的配置骨架已写完并本地验证（defconfig/status/tree 双档全绿）：

- **board.toml**：`os_profile` 翻转为 `macos-27.3-26C5035r`（上游 macos.yml 不带 `--os`，翻转后 CI 默认即 macOS）。实测 merge 语义后采用**最小反转**：顶层保留 iPadOS 17 平台值（kernel/components/payload 基座），仅把会被 macOS profile 值冲突的三个表（`[ipsw]`、`[kernel.prelink]`、`[userdata]` 窗口）挪进 `os_overrides."ipados-17.7.11-21H461"`——因为 board 层值会在合并时盖掉 profile 值，且 `remove` 无法恢复已被盖掉的 profile 值。macOS 用完整 override + remove（`payload.adt.ipad_identity`、`payload.trust_cache_sha256`）。
- **configs/manet_macos_defconfig**：manet 平台层 + sheng macOS 差异（16K 页、chained fixups、native adreno、crypto bootstrap=source、CS hash cache 关闭）；Data volume UUID 固定为 manet 专属 `EDAC8318-D21D-4AAA-B0F4-43FB52D14987`（之后 make-macos-data-seed.py 与内核一致，免重编）。
- **macOS override 关键值**：ADT `chip_id=6050`（T6050/Mac17,11）、`owned_memory_size` 沿用顶层 8GiB 起步 + excluded_ranges=64 + loader_inputs=true（24GiB 里程碑地基）；runtime `target=macos27`、`data_gib=150`（200GiB 分区重算）、`gpu_addon=true` + `gpu_backend=native`（NativeMetal 直连）；payload 256MiB + sheng 验证过的 macOS 27.3 内核参数（去掉 fingerprint=1，manet 触控/指纹 IC 待真机读）；ADT 补 `vmm-present=1`、`kernel-ctrr-to-be-enabled=0`、`kern.maxvnodes=32768`（高通平台通用，sheng 同款）。
- **组件链**：`component:Adreno740`（Adreno 家族内核驱动，macOS ABI 齐全）+ `build-adreno740-kits/accelerator.py` + `component:NativeMetal`；UFS/显示/电源继续走 zorn 配方（build-zorn-ufs/display/pmgr 等）。⚠️ SM8650 的 Adreno 750 kit 适配是真机阶段第一项内核工作。
- **.github/workflows/macos-lab.yml**：manet 自建完整构建 workflow（kernel / package 两档，secrets 需要 `UNIXNU_UNIQUE_CHIP_ID`）。**与 sheng 的差距明确标注**：sheng 的 `prepare-macos-install.py`、`scripts/package.sh`（RAM 变体 boot 镜像 + 安装种子）是设备私有脚本，manet 尚未移植——v1 只出通用镜像，boot 打包走 uefi-manet/scripts。
- **iOS 26 线**：随渐进路线废弃，`ios-26.6.2-23G90` defconfig 映射保留但标注 archived（仅 `--os 26` 显式可达）。

下一步（不碰手机）：fork/push 三个仓 → 云端跑 `manet macOS lab`（kernel 档烟测）→ 通过后再跑 package 档。真机阶段再补 Adreno 750 kit、触控 IC、ADSP 保留区三件套。

