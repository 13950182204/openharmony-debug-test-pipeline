# Changelog

本仓库（openharmony-debug-test-pipeline）的 OpenHarmony 兼容性闭环插件。版本号遵循语义化版本（SemVer）。

## [Unreleased]

## [1.11.3] - 2026-12-02

**退避机制的真机验证修复（1.11.2 的配套）。**

### 修复

- `_hardware_mismatch()`：显示模式比较改为去重后比较。实测 A537 的 `card0-eDP-1/modes`
  返回两行相同的 `1920x1080`，精确列表比较会把**正确的**目标板判成不匹配，退避永远不命中。
- `_hardware_evidence()`：接口不存在时 `status` 归一为 `absent`、`modes` 只保留 `NxM` 行。
  hdc 会把 shell 的报错文本带回来（`/bin/sh: cat: ... No such file`），旧实现把它当状态与模式。
- `panel_identity()`：`compatible` 读不到时按空处理，不再把报错文本当面板指纹。

### 验证

- 真机（`150100424a4e4234520765692807890d`）：白名单里放一台不存在的 serial，退避按指纹选中该板
  （`role=fallback, fallback=True`）；同连的另一台板被正确拒绝，理由为
  `display='absent', modes=[], dram_mb='2048', panel_compatible='', touch_name`。
- `openharmony-ci-orchestrator/tests` 117 项通过。

## [1.11.2] - 2026-12-02

**OTA 设备选择加退避：白名单没有可用设备时按硬件指纹在在线设备里定位。**

### 新增

- `phase3_runner.hardware_candidates()`：`profile.devices` 白名单全部离线或不匹配时，扫描
  `hdc list targets` 的在线设备，用同一套硬件指纹（soc / 显示接口与模式 / dram / 面板指纹 / touch）
  定位未登记的目标板；命中带 `fallback: true` 与 `role=fallback`，`attempts[].selected_by=fallback`，
  stderr 打印 `WARN: ... selected by hardware fingerprint`。
- `fallback_to_online_devices`（profile 字段，默认 `true`）：设为 `false` 可关闭退避；
  `hardware_candidates(..., fallback=True/False)` 可用于显式覆盖。
- 失败语义细分：**仍有在线设备但指纹都不匹配** → `Phase3Error`（插错板子，错误里逐台列出差异字段）；
  **一台都不在线** → 返回空，调用方 `waiting_for_device` 等下一 tick（不烧重试预算）。

### 验证

- `openharmony-ci-orchestrator/tests` 124 项通过（新增：未登记板退避命中、退避设备进入
  `selected_by`、错板拒用、`fallback_to_online_devices=false` 生效、无设备时等待）。

## [1.11.1] - 2026-12-02

**a537 板级 profile 不再锁死单个产品。**

### 修复

- `profiles/a537-medical-edp-1920x1080-primary.json` 的 `jenkins.devices` 从只有
  `a537_medical_edp_1920x1080` 扩为该 CPU 前缀下全部构建变体
  （`a537_medical_edp_1920x1080` / `a537_dsi_1024x600` / `a537_medical_dsi_800x1280`），
  `evidence_parameters.Openharmony_Devices` 同步。理由：白名单是**板级**许可，不是产品锁定；
  门禁按 MR 描述或 diff 构出任一 a537 变体时，认领不该被 profile 挡下。
- `hardware_compatibility` 仍只登记已实测的设备指纹（eDP 1920x1080），其余产品在补指纹前会被
  硬件校验阻断——这是「没有可信映射就不自动刷机」的既有边界，与 a333 profile 一致。

### 验证

- `python3 -m unittest discover -s skills/openharmony-ci-orchestrator/tests`：119 项通过。

## [1.11.0] - 2026-12-02

**门禁产品选择：CI 构建的包必须与冒烟设备同产品（A333/A537 同源但 DEVICE 不同）。**

### 新增

- `skills/openharmony-ci-orchestrator/scripts/device_facts.py`：只读推导「在线设备 → 门禁产品」
  （`compatible` 取 CPU、`/sys/class/drm` 取接口与分辨率、`/proc/cmdline` 取内存、
  `device-tree` 取面板指纹，再对 `bootloader/<cpu>/configs/` 枚举候选）。多候选时要求
  `--product`，不猜。实测 A537 eDP 板输出 `a537_medical_edp_1920x1080`。
- `smoke` 阶段（可选）：在冒烟设备上验证后 `set smoke '{"smokeEvidence": {...}}'`，
  登记 serial + product + verdict；它是 MR 纪要 `构建产品:` 与 CI 认领 `--expected-device`
  的共同来源。`SOFT_STAGES` 保证没有冒烟设备的 MR 不被阻塞。
- profiles：`a537-medical-edp-1920x1080-primary`（作业 `OpenHarmony-V6.1-MR-a333`，
  `jenkins.device_prefixes=["a333","a537"]`）、`a537-ota-smoke-v1`、`xts-rerun-a333-a537`。
- `ci_orchestrator.py observe --expected-device`：钉住本轮唯一接受的产品；门禁构建了别的产品
  即 `blocked(product_mismatch)`，不下载、不 OTA。
- `glab-mr-submit`：`--smoke-device` / `--regression-device` / `--build-product` / `--from-state`
  生成 MR 纪要三行（`冒烟设备:` / `CI 回归设备:` / `构建产品:`）；三行不占 `具体:` 的 4 行/200 字额度，
  且 `构建产品:` 是门禁 `bridge.py` 的输入。

### 修复

- `phase3_runner.py` 的 `hardware_candidates()`：面板指纹从「必需 `panel_init_hex`」改为
  「`panel_init_hex`（DSI）或 `panel_compatible`（eDP，读 `/proc/device-tree/edp_panel/compatible`）
  二选一」，`touch_name` 改为可选。eDP 面板没有 `panel-init-sequence`，旧实现会把正确的 A537
  设备判成不匹配并阻断 OTA。
- `profile_devices()` 与 `verify_claimed_device()`：设备前缀校验改为按
  `jenkins.device_prefixes`（缺省仍是本芯片），否则 a333 作业产出的 `a537_*` 会被自己拦下。

### 验证

- Python：`scripts/tests` 72 项、`openharmony-ci-orchestrator/tests` 119 项、
  `glab-mr-submit/tests` 21 项全通过；`pnpm test`（vitest）46 项通过。
- 实机：`device_facts.py --serial 150100424a4e4234520765692807890d --repo-dir v6.1`
  输出 `product=a537_medical_edp_1920x1080`、`panel_compatible=edp-general-panel`。
- 门禁侧配套改动在 `jenkins-auto-build` 仓库（MR !5），部署后生效。

## [1.10.1] - 2026-11-10

**发布后自审的修补：脚本错误码统一、文档口径与参数修正。**

### 修复

- `attach_regression_evidence.py`：`glab` 超时/进程错误也走 `exit 2` 与中文报错（原先只捕获
  `Phase3Error`/`OSError`，`subprocess.SubprocessError` 会抛栈）。
- 操作手册安装示例去掉 `--keep-artifacts`（那是 `ci_orchestrator.py reconcile` 的参数，
  `install_systemd_units.py` 不认识）。
- `references/phase2-operations.md` 残留的「`reconcile` 每 5 分钟检查一次」改为 DSH 定时任务口径。

### 验证

- 用假 `glab` 做 CLI 端到端：上传 → 写 `phase3.evidence_images` → 建/更新评论；
  重复执行不产生重复条目；缺图与上传失败均 `exit 2`。

## [1.10.0] - 2026-11-10

**回归闭环补两块：构建等待节奏交给 DSH 定时任务（不再写 systemd 定时器），回归报告截图可回写 MR 评论。**

### 新增

- `skills/openharmony-ci-orchestrator/scripts/attach_regression_evidence.py`：把回归证据截图上传到
  GitLab（`projects/<project>/uploads`）并更新 phase-3 的同一条 MR 评论——同一张图重复执行不会重复，
  链接落在 run 状态的 `phase3.evidence_images`。
- `mr_note_body()` 渲染回归报告目录（`- Report: <report_dir>`）与「### 回归结果截图」段。

### 变更

- **构建等待节奏归 DSH 定时任务**：MR 提交后首次 `+2.5 小时` 查一次，没好每 `30 分钟` 查一次，
  run 进终态后删除该任务；插件与 systemd 都不再承担轮询。
- `install_systemd_units.py` 默认**不再安装** `openharmony-ci-reconcile.timer`（`--reconcile-timer`
  改为显式 opt-in，仅供历史环境回滚）；SKILL/操作手册/README/ci_route 同步改口径。

### 测试

- `test_phase3_runner.py` 新增 `RegressionEvidenceTests`（note 渲染报告目录与截图、无截图不渲染、
  去重保序、上传命令落到 `projects/<encoded>/uploads`、返回缺 `markdown` 时报错）。
## [1.9.0] - 2026-11-10

**状态机补漏：waiver 成为合法阶段、阶段闸门与 done 判据、轮次隔离；README 重写为「怎么用 + 回归怎么跑」。**

### 修复（不闭环的四条硬伤）

- **waiver 不是合法阶段**：闭环 skill 正文写着 3b waiver 并要求 `stage=waiver`，脚本的
  `VALID_STAGES` 却没有它——模型按正文执行必被拒。现在 `waiver` 是正式阶段，写入时校验
  `waiverRecords`（非空清单；每项 `txt` / `zip` / `records` / `cases`，`cases` 必须是整数）。
- **阶段可越级、done 无判据**：`set` 原先任何阶段都接受。现在 `check_advance()` 拦三类问题——
  空转（阶段必需产物全缺，如 `mr` 没 `mrIid`）、越级（`mr` 及之后要求前序主线阶段已登记，
  force 可越过）、`done` 判据（回归判为通过 **或** waiver 资料齐备；走过 MR 的轮次必须有通过的回归）。
- **回归 INCONCLUSIVE 也能宣布闭环**：`regression_conclusion()` 统一口径——`status: PASS`
  或 `failed: 0 且 total > 0` 算通过；`INCONCLUSIVE` 只有显式 `smokeOnly: true` 才算，
  否则视为没通过。
- **两轮产物串在一起**：换 `reportDir` 时 `archive_previous_round()` 把上一轮归档进
  `state["runs"][<旧目录名>]`（保留最近 5 轮）再清空当前轮，第二轮不会继承第一轮的
  `mrIid` / `otaSerial`。
- **报告路径失效仍能推进**：`report` 阶段校验 POSIX 形态的 `reportDir` 是否存在（`--force` 可越过；
  Windows 盘符 / UNC 不校验，交给调用方）。

### 新增

- `pipeline_state.py describe`：输出阶段契约（`order` / `branches` / `required` / `backtracks` /
  `doneRequires`）。skill 正文、README 与本手册都从这一份派生，避免"正文写了、脚本不认"再现。
- `pipeline_state.py set --force`：越过空转/回退检查；`done` 判据不可越过。
- 契约常量：`STAGE_ORDER`、`BRANCH_STAGES`、`BACKTRACKS`、`STAGE_REQUIRED`。

### 文档

- `README.md` 重写：只讲**怎么装、怎么用、回归怎么跑**。新增「回归流程」整节
  （前置条件、判据表、失败后回 fix、两个高频坑）、`done` 判据与两条腿的收口差异；
  删掉大段宿主 SDK 解析与逐版本比对细节（保留结论，过程留在手册与 CHANGELOG 旧段）。
- `src/loop-skill.ts`：阶段顺序改为两条腿；3b waiver 写明 `set waiver` 的产物结构与
  「允许简单 txt」；`done` 写明判据；正文声明契约以 `describe` 为准。
- `docs/操作手册.md`：阶段总表补契约说明与两条腿收口差异；第六节补 `6.0 与状态机的关系`；
  能力边界表订正 `-MR-a537` 那条——**A333/A537 同源，共用 `-MR-a333`**，芯片由 job 后缀派生。

### 测试

- `scripts/tests/test_pipeline_state.py` 新增 `StageGateTests`（13 项）：waiver 形状、越级拦截、
  force 边界、done 判据、`regression_conclusion` 矩阵、轮次归档与保留上限、`describe` 输出、
  CLI 接受 `waiver`。Python 单测 57 → 70。

### 验证（1.9.0）

- `tsc --noEmit` 0 错误；`vitest` 46 通过（6 个文件）。
- `pytest scripts/tests` 70 通过；`skills/openharmony-ci-orchestrator/tests` 84；
  `skills/glab-mr-submit/tests` 15；`test/tools/undefined_names.py` = NAMES OK。

## [1.8.0] - 2026-11-08

**新增「豁免资料目录与提交模型」规范（R1–R8）与只读校验器。**

### 新增

- `docs/操作手册.md` 新增第六节「豁免资料规范（waiver）」：目录 `exemption/<测试大项>/<模块>/`、
  一 Testsuite 一份 txt + 一份 zip + 一条申请（禁止模块级合并）、txt 三节式、evidence 命名与
  相对引用、zip 内容、平台字段、查重键与"只保存草稿"、report.zip 口径、解析器强制拆分；
  原六～十节顺延为七～十一节。
- `scripts/verify_waiver_layout.py`：Python 3.10 标准库实现的只读校验器，`--exemption-dir`（必填，
  Windows 盘符 / `/mnt/<盘符>` / 普通路径互转）、`--records`（可选，校验套件一一对应、用例数与
  附件路径）、`--allow-legacy`（历史命名只警告）；输出模块数/套件数/用例数/问题数，退出码 0/1/2。
  真实验收基线（DH-76AM-HS26A，2026-11-06）：**34 套件 / 44 用例 / 0 问题**；原计划 E 组
  （searchTest_003）仅重跑不豁免，后因整模块两轮均失败、单套件四轮通过，仍按测试侧
  （顺序/焦点竞态）并入豁免，故不是最初估算的 33 套件 / 43 用例。
- `README.md` 增加「豁免资料规范与校验（3b waiver）」小节与校验命令。

### 测试

- `scripts/tests/test_verify_waiver_layout.py`：覆盖合规目录、三节缺失、模块/套件混用（R8）、
  缺 zip 的严格与 legacy 口径、records 不一致、退出码与 Windows↔`/mnt` 路径等价。

### DSH `0.2.2-rc.1` 兼容

- `package.json` 的 `dsh.compatibility.dshReleases` 补 `"0.2.2-rc.1": "compatible"`；`engines.dsh`
  维持 `>=0.2.1-rc.1 <0.3.0`（`includePrerelease` 下 `0.2.2-rc.1` 满足，门禁判定口径不变）。
- 依据：本机宿主 2026-11-08 升到 DSH `0.2.2-rc.1` 并重启后，本插件（当时装机为 1.7.1 tarball）
  正常加载，`mr_review_six` 等工具可用，未观察到破坏性变更。
- 构建/类型检查基线仍是 `0.2.1-rc.5`（`devDependencies` 未随本次发布升级），故本条只声明
  **运行时兼容**，不等同于类型基线升级。
- `README.md`「DSH 版本兼容」同步登记 `0.2.2-rc.1` 与本条证据。

### 版本与标签

- 补打 `v1.7.1`（指向 `a4760f4`）：该版本 2026-11-07 已出 tarball 并装进桌面 profile，此前漏打 tag。
- 本次发布打 `v1.8.0`，提交与两个 tag 一并推送到 `origin`。

### 验证（1.8.0）

- `tsc --noEmit` 0 错误；`vitest` 46 通过（6 个测试文件）。
- Python 三套通过：`scripts/tests` 56、`skills/openharmony-ci-orchestrator/tests` 84、
  `skills/glab-mr-submit/tests` 15。
- 本次未改 `src/` / `scripts/`，`lib/` 无需重建；提交后工作区干净。

## [1.7.1] — 2026-11-07

**设置页「GitLab 凭据」说明改为一句话。**

### 变更

- `packages/gitlab-credentials/src/client/panel.tsx`：原来三句（校验顺序、GET /api/v4/user、WSL 调 glab、
  路径与权限、不落日志）压成一句「令牌存本机 `~/.dsh/gitlab-credentials.json`（0600）；保存时校验并同步 glab，不落日志。」
  细节留在 badge 的 title 与文档里，设置页不再出现大段说明。版本 1.7.0 → 1.7.1，子包 0.1.7 → 0.1.8。

## [1.7.0] - 2026-11-04

**兼容 DSH `0.2.1-rc.5`：基线升到 rc.5（无代码改动）；同批发布门禁认领的设备变体校验。**

### DSH 0.2.1-rc.5 兼容

- **结论：rc.4 / rc.5 没有破坏性变更，插件无需改代码。** 从 npm 取 `0.2.1-rc.3` /
  `rc.4` / `rc.5` 三份宿主包逐树比对：`dsh`、`dsh-tools`、`dsh-agent`、`dsh-agent-loop`、
  `dsh-subagent`、`dsh-llm`、`dsh-skill`、`dsh-commands`、`dsh-settings`、
  `dsh-system-prompt`、`dsh-host-webserver`、`dsh-client-ui-settings`、
  `dsh-client-connection` **逐字节一致**（仅 `package.json` 版本字段不同）；
  `dsh-app-boot`、`dsh-web-app`、`dsh-base`、`dsh-hmr`、`dsh-client-ui-primitives`、
  `dsh-client-ui-tool`、`dsh-client-ui-cordis`、`dsh-client-store`、
  `dsh-api-session-controller`、`dsh-plugin-manager` 也只有 `package.json` 变化。
- 唯一代码变化在 `@deepseek-ai/dsh-cordis-client-runner` 的 `lib/client.js`：全部是 slot
  契约注释/元数据（`conversation.chat.reasoning.body` 的 owner props 增加 `rawText`），
  与本插件的设置页 slot 注册无关。官方 release notes 印证：rc.4 只修「ACP 模式诊断输出
  混入 stdout」，rc.5 只有「优化对话中思考内容的展示效果」。
- 兼容门禁口径未变（rc.5 `dsh-app-boot`）：manifest 有 `engines.dsh` 时**只按它判定**，
  peer 不参与；`semver.satisfies(..., {includePrerelease: true})` 下 `0.2.1-rc.5` 满足
  本包的 `>=0.2.1-rc.1 <0.3.0`，不会被 `skippedBundles` 跳过。`compatibility.dshReleases`
  仍只是展示/市场元数据。
- 变更：`devDependencies` 六个 `@deepseek-ai/dsh-*` 由 `0.2.1-rc.3` 升到 `0.2.1-rc.5`
  （根包与内嵌子包同步）；`dsh.compatibility.dshReleases` 补 `0.2.1-rc.4` / `0.2.1-rc.5`；
  `engines.dsh` 维持原范围（未收窄，rc.1–rc.5 都在内）。
- 内嵌子包 `@superjunier/dsh-gitlab-credentials` 随之升到 `0.1.7`（同基线、同兼容矩阵）。
- README「DSH 版本兼容」与子包 README 同步写入上述证据。

### 门禁认领按 MR 设备变体校验 DEVICE 白名单

门禁现在按 MR 实际改动的设备变体选择 `DEVICE` 构建：A333 默认 `medical_dsi_800x1280`，
MR 改了哪个 `device/board/seed/a333_newpines/bootloader/a333/configs/<变体>/` 就构建哪个。
此前的认领只核对 MR 身份四元组，存在「把别的设备变体的包当成这次要验证的包」的风险。

- `skills/openharmony-ci-orchestrator/profiles/a333-2g-primary-standby.json`：新增
  `jenkins.devices` 白名单（`a333_medical_dsi_800x1280` / `a333_dsi_800x1280`）。
- `skills/openharmony-ci-orchestrator/scripts/ci_orchestrator.py`：新增 `DEVICE_PATTERN`、
  `profile_devices()`、`plan_devices()`、`verify_claimed_device()`；`adopt_gate_build()`
  认领时交叉核对 **gate plan 选择的设备 / 芯片构建参数 `DEVICE` / profile 白名单**，
  任一不一致即 `blocked` 并给出可读原因；认领成功把实际设备写入 `build.device`。
- `skills/openharmony-ci-orchestrator/scripts/phase3_runner.py`：`assert_profile_matches()`
  同步校验——profile 声明白名单时，`DEVICE` 必须存在、在白名单内、且与 phase-2 记录的
  `trigger.device` 一致。
- 文档：`SKILL.md` 补「设备变体不符」处置行与 profile 约束；`references/phase3-a333.md`、
  `references/rk3568-job.md` 更新门禁 `DEVICE` 选择规则；`docs/操作手册.md` 补
  `build.device` 字段与该 blocked 的速查处置。
- `skills/openharmony-ci-orchestrator/tests/test_phase3_runner.py`：新增设备白名单与
  plan 一致性用例（96 行）。

### 验证（0.2.1-rc.5）

- `tsc --noEmit` 0 错误（rc.5 类型基线）；`vitest` 46 通过；Python 三套 40 + 84 + 15 通过。
- `pnpm build` 重建 `lib/` 后工作区无产物差异（产物仍入库，GitHub URL 安装直接可用）。
- `pnpm pack` 产出的 1.7.0 tarball 装进 desktop profile，
  `dsh plugin --profile desktop list` 显示 `openharmony-debug-test-pipeline@1.7.0`。

## [1.6.2] - 2026-10-29

**GitLab 凭据：真正把令牌同步进 glab 并回读验证；设置页状态不漏字、不只靠颜色。**

- `packages/gitlab-credentials/src/which.ts`：改用 `node:path.delimiter` 拆 PATH，Windows 下补
  `.exe/.cmd/.bat/.com` 后缀——原先按 `:` 拆分 + 拼 `/`，在宿主（Windows）上永远找不到 glab，
  于是「保存并校验」只更新了凭据文件，glab 从未同步。
- `packages/gitlab-credentials/src/glab.ts`：新增 Windows→WSL 桥接（`wsl.exe -e bash -lc`，
  令牌仍走 stdin，不落到命令行）；`glabProbe()` 报告 glab 可用性与执行方式，`glabVerify()` 用
  `glab api user` 回读当前登录用户并与令牌用户比对；新增可选配置 `glabCommand` 覆盖执行方式
  （单个词=二进制路径，多个词=wsl/sudo 之类前缀）。
- `save` 响应改为 `glabSynced` / `glabVerified` / `glabUser` / `glabError`；删除凭据时同步执行
  `glab auth logout`；`status` 增加 `glab` 探测结果。
- 设置页：状态表格固定列宽 + 单元格 `nowrap`（修「用 户」「令 牌」「已 存」竖排/折行），
  「校验」「glab」拆成两个带圆点文字徽标（不只靠颜色表达状态），时间改 `YYYY-MM-DD HH:mm`，
  表单控件补 `htmlFor/id` 与删除按钮可访问名，保存结果按同步/验证结果给出明确文案。

## [1.6.1] - 2026-10-29

**彩排修正：把第一次真跑踩到的三处坑写进脚本与文档。**

- `scripts/demo/regression_fast.py`：`--session-root` 落在 WSL 私有路径（`~/.dsh/demo/...`）时
  自动改到 `<runner_dir>/reports/demo` 并打印注意项；证据 JSON 仍写回演示 run 目录。
  原先的硬失败会打断演示（Windows 侧 xdevice 读 UNC 路径枚举到 0 台设备）。
- `scripts/desktop-reinstall.mjs`：宿主核心包审计区分「本插件装的」与「别的插件带入的」——
  后者只告警，不再在装完后 exit 1，从而保证 bundles/配置校验与 `--dump-config` 仍会执行。
- 文档补第一次彩排实测：report 1s、ci 19s、ota 17s、regression PASS 16/16 · 60s、全程 1:32
  （fix 为 dry-run）；`docs/演示模式.md` 同时记录两个踩坑与 `--session-root` 行为。

## [1.6.0] - 2026-10-29

**演示模式：10 分钟从一份失败报告走到回归验证，真跑的地方真跑、预置的地方明说。**

### 新增

- `scripts/demo/democtl.py`：演示状态机（与真实闭环同八阶段），`~/.dsh/demo/state.json`
  独立状态，**绝不写** `~/.dsh/pipeline-state.json` 与 ci-orchestrator 状态目录；
  子命令 `preflight / start / stage / next / status / checklist / snapshot / reset`，
  每个产物带来源标记 `live` / `local-staged` / `recorded`，整体可标 `degraded`。
  预检 8 项（报告、修复件、门禁包、门禁脚本、设备、回归运行器、GitLab、磁盘）约 2 秒。
- `scripts/demo/gate_stage.py`：演示门禁——本地出包 + 门禁产物契约（`build.json` /
  `mr-metrics.tsv` / `artifacts/update.zip`），用真实门禁预检脚本校验 sha256 交叉一致，
  末行固定声明「本地出包契约替代」，不伪造 Jenkins 构建号。
- `scripts/demo/regression_fast.py`：快速回归——复用 `phase3_runner.run_xts_rerun` 与
  `test_harness.verdict`，自动按设备覆盖 `config/user_config.xml` 的 `<sn>`，
  实测单模块 PASS 16/16 · 62s。
- `scripts/demo/deploy_fix.py`：修复件校验与部署（push → 备份 → 覆盖 → reboot → 回连
  → sha256 比对 → 版本确认），`--dry-run` 只校验不动作。
- `scripts/demo/cases/mr260.json`：演示用例（真实报告、两簇根因、修复件哈希、MR260、
  预置 OTA 包、回归模块与实测耗时），含 8 阶段口播与预算。
- `skills/openharmony-demo-loop`：演示模式 skill（runbook、硬边界、降级矩阵）。
- `/demo status|reset` 命令与 `demoStateFile` / `demoStateFileModel` 配置：在会话里
  直接看演示进度与产物来源。

### 修复

- `scripts/demo/regression_fast.py`：`<sn>` 覆盖后没写回 `profile["config"]`，xdevice
  仍读共享配置导致 `0 devices were found`；现在把补丁配置写回 profile，并强制
  `runner_host=windows` 时 `--session-root` 必须在 `/mnt/<盘符>/` 下（UNC 路径下
  xdevice 枚举不到设备，实测 `[Environment-0101021]`）。
- `skills/openharmony-ci-orchestrator/profiles/xts-rerun-lts-f.json`：XTS 运行器目录
  已改名为 `office/acts`，profile 仍指 `acts-LTS-f`；同步修 `runner_dir` / `session_root`
  并补三条踩坑说明。
- `packages/gitlab-credentials`：`gitlab_cred_status` 的 output schema 漏声明
  `apiProtocol` / `apiHost` / `gitProtocol`，任何调用都会被
  `additionalProperties: false` 拒绝；补齐三个字段。

## [1.5.1] - 2026-10-27

**MR 记录瘦身：标题与正文改成"一眼读完"的量级，禁止用验证清单/命令堆字数。**

### 变更

- `create_glab_mr.py` 新增篇幅校验：标题 ≤30 字；非测试 MR 正文 ≤4 行 / 200 字；测试 MR 的「测试记录」≤25 行 / 2000 字。超限直接拒绝创建并打印修改建议。
- 非测试 MR 正文不再允许出现「验证 / 测试 / 构建 / 命令 / 日志 / 清单」一类小节——这些内容留在会话或复盘里，不进 MR 描述。
- 新增 `--from-review <ponytail-review 输出文件>`：自动从「这次改动做了什么」小节提取 ≤3 行摘要作为正文，减少手写。
- `skills/glab-mr-submit/SKILL.md` 同步规则与示例：推荐 3 行、上限 4 行 / 200 字；标题只说结论（动作 + 影响面 + 对象），不堆栈。

## [1.5.0] - 2026-10-27

**GitLab 凭据组件并入本插件：插件页填一次 GitHub 地址就能装全，零额外配置。**

### 变更

- `@superjunier/dsh-gitlab-credentials` 从「独立插件」改为**内嵌子组件**：源码仍在
  `packages/gitlab-credentials/`（独立发布的包继续用同一份源码），构建产物
  `packages/gitlab-credentials/lib` 随本包 `files` 分发。
- 根 `apply()` 改为 async：按相对本模块的 URL 动态 import
  `../packages/gitlab-credentials/lib/index.js`，再用 `ctx.plugin()` 把凭据的宿主半侧
  （凭据存储、`/api/dsh-gitlab-credentials` 路由、`gitlab_cred_status` 工具、可选系统提示段）
  挂到同一棵插件树里，随本插件启停。凭据组件自带进程级单实例守卫
  （`mountOnce`，`globalThis` + `Symbol.for`），重复加载是 no-op。
- 本包新增浏览器半侧：`dsh.client` 声明 + `exports["./client"]` →
  `lib/client.js`，由 `scripts/embed-client.mjs` 在 `pnpm build` 末尾从凭据包的
  client bundle 复制并改写 ModuleLoader 注册 id（`@superjunier/dsh-gitlab-credentials` →
  `openharmony-debug-test-pipeline`）。设置页「GitLab 凭据」分节、令牌校验/glab 同步、
  MR 偏好编辑全部保留。
- `cordis.patch.yml` 只保留一行 `oh-debug-pipeline`（不再插 `gitlab-credentials` 行）。
- 根 `Config` 新增 `credentials: { enabled, announceToAgent, storeFile }`；旧的
  `- id: gitlab-credentials` 配置覆盖行在新版本里没有对应行、会被忽略，迁移时把
  `storeFile` / `announceToAgent` 挪到 `oh-debug-pipeline.config.credentials` 下即可。
- `scripts/desktop-reinstall.mjs` 同步：只安装本插件，清掉 profile 里遗留的独立凭据依赖与
  bundles 选中项，并校验内嵌子组件与 client bundle 都已就位。
- 为何不用「根 package.json 依赖本仓库 git 子目录（`#path:/packages/gitlab-credentials`）」：
  pnpm 11 默认 `blockExoticSubdeps: true`，传递依赖不允许走 git/tarball，安装会被
  `ERR_PNPM_EXOTIC_SUBDEP` 拒绝。内嵌方案不依赖 npm 发布，也不需要用户改 pnpm 配置。

### 安装方式

- **推荐（DSH 0.2.1-rc.3 插件页）**：添加插件 → 填
  `https://github.com/13950182204/openharmony-debug-test-pipeline`。
- 命令行等价：`dsh plugin --profile <profile> add github:13950182204/openharmony-debug-test-pipeline`。

## [1.4.0] - 2026-10-26

**适配 DSH `0.2.1-rc.3`，并修掉“装插件把宿主 `dsh-tools` 覆盖、`tools` 服务起不来”的根因。**

### 根因

`@deepseek-ai/dsh-tools` 原来是 `dependencies` 里的精确钉版（`0.2.1-rc.1`）。桌面 profile 用
hoisted linker，安装后 `~/.dsh/profiles/desktop/node_modules/@deepseek-ai/dsh-tools` 出现
一份 rc.1。DSH 0.2.1+ 的 profile 解析拦截层对 profile 内 importer 优先走本地副本，于是连
`dsh-base` 的 `tools` 插件行本身都加载了这份副本；两份模块实例的调度器 `Symbol` 不同，
`tools` 服务无法激活，启动中止：

```
dsh: startup failed: 1 required plugin did not activate
Plugins waiting for services (17): ... Missing services: tools
```

旧方案（`postinstall` + `link-runtime-dsh-tools.mjs` 链到活动运行时）在 Windows 宿主上
直接跳过，且在 rc.3 上仍然会制造第二份模块实例，不能解决问题。

### 修复

- `@deepseek-ai/dsh-tools` 从 `dependencies` 移到 `peerDependencies`（`^0.2.1-rc.1`），
  运行时由宿主提供；`devDependencies` 升到 `0.2.1-rc.3`（仅类型检查/构建）。
- 删除 `scripts/link-runtime-dsh-tools.mjs`、`postinstall` / `link-runtime-deps` 脚本，
  以及 `test/link-runtime-guard.test.ts`（守护对象已不存在）。
- `engines.dsh` / `dsh.engines.dsh` 改为 `>=0.2.1-rc.1 <0.3.0`；兼容矩阵补
  `0.2.1-rc.2` / `0.2.1-rc.3`。
- 子包 `@superjunier/dsh-gitlab-credentials` 同样把 dsh-tools 移到 peer、devDeps 升 rc.3；
  删掉它的 `scripts/link-runtime-deps.mjs` 与 tsconfig 里指向作者机器的绝对 `paths`。
- `scripts/desktop-reinstall.mjs` 重写为 rc.3 口径：不再安装任何宿主 SDK，改用
  `pnpm install --config.auto-install-peers=false`，安装后审计 profile 内
  `@deepseek-ai/{dsh-tools,dsh-agent,dsh-llm,dsh-session,dsh-skill,dsh-commands,dsh-subagent}`，
  出现即失败；最后用 `dsh --profile <p> --dump-config` 做组合校验。
- `build` 脚本改为跨平台（`node -e fs.rmSync`），Windows 上不再因 `rm` 不存在而失败。
- 修 `test/vendor.test.ts` 的 POSIX 假设（`/abs/x.json` 在 Windows 上应等于 `resolve(...)`）。

### 验证

- `pnpm install` / `pnpm typecheck` / `pnpm build` 全绿；vitest 40/40。
- 官方安装流程（`dsh plugin --profile desktop add <tarball|dir>`）安装后：profile 内不再
  出现 `@deepseek-ai/dsh-tools`，`dsh --profile desktop --dump-config` 通过，插件行
  `oh-debug-pipeline` 正常激活，`tools` 服务不再缺失。
- rc.1→rc.3 的 SDK 公开 API 逐字节一致（仅 package.json 版本/peer 不同），因此
  `mr_review_six` 等调用代码无需改动。

## [1.3.0] - 2026-10-17

**适配 DSH `0.2.1-rc.1`（桌面版内嵌运行时）**。子代理 API 为破坏性变更，必须改代码而非只升版本号。

### 破坏性变更与修复

- **`ctx.subagents.start(name, request)` 已移除** → 改为 `ctx.subagents.startActivation(spec)`：
  顶层 `provider` / `label` / `request` / `signal` / `delivery` 五个字段，
  `request` 的类型是 `Omit<SubagentStartRequest, 'label' | 'signal'>`（这两项塞进去会被类型拒绝）。
  `mr_review_six` 的六维审查调用已按新形状改写：
  ```ts
  const activation = await ctx.subagents.startActivation({
    provider: providerName,
    label: `mr-review:${category}`,
    request: { prompt, parent, agentOptions },
    signal,
    delivery: 'caller',   // 只把结果返回给调用方，不额外通知模型
  })
  const result = await activation.result
  ```
- **类型增强陷阱**：`ctx.subagents` 的属性类型来自 `@deepseek-ai/dsh-subagent` 里的
  `declare module '@deepseek-ai/cordis'` 增强。迁移时若顺手删掉对该包的 import，
  tsc 会报 `Property 'subagents' does not exist on type 'Context'`；
  现保留显式 `import type { SubagentActivation }` 既能表达依赖也能恢复增强。
- `extractText()` 入参放宽为 `readonly ContentBlock[]`（`SubagentResult.output` 在 0.2.x 均为 readonly）。

### 依赖与声明

- 6 个 `devDependencies` 的 `@deepseek-ai/dsh-*` 与 `dependencies` 的 `@deepseek-ai/dsh-tools`
  全部升到 `0.2.1-rc.1`；`dsh.engines.dsh` 改为 `>=0.2.1-rc.1`，兼容矩阵登记 `0.2.1-rc.1`。
- 子包 `@superjunier/dsh-gitlab-credentials` 的 `@deepseek-ai/dsh-tools` 同步升到 `0.2.1-rc.1`。

### 测试

- `mr-review-tool.test.ts` 的 harness 从 `subagents.start` 改为 `startActivation`，
  并新增断言：`request` 内**不得**出现 `label`/`signal`（0.2.1 的 Omit 约束）、
  `label` 与 `signal` 在 spec 顶层、`delivery === 'caller'`。
- 主包 typecheck / build / vitest 44 全绿；python 单测 10+77+15 全绿。

## [1.2.6] - 2026-10-16

**给设备访问层加 WSL interop 抖动重试**——这是当前唯一会"偶发打断整轮 OTA"的因素。

### 背景

实测（2026-10-16）：在 **systemd 单元上下文**里 `hdc` 报

```
<3>WSL (3907270 - ) ERROR: UtilAcceptVsock:281: accept4 failed 110
```

而**同一时刻**交互 shell 下同样的 `hdc` 连打 8 次全正常。也就是说这是 interop 的瞬时故障，
不是命令本身的问题——但它会让那一轮 OTA 直接失败（整轮 OTA 被一次握手抖动打断）。

### 新增

- `run_command` 内置 interop 抖动重试：**只在**输出含抖动特征（`accept4 failed` /
  `UtilAcceptVsock` / `vsock` / `interop`）时重试，默认 **2 次**（共 3 次尝试），间隔 3s，
  可用 `CI_INTEROP_RETRIES` 调整（`0` 关闭）。
- 覆盖两类形态：进程非零退出且输出含特征、或直接抛 `SubprocessError/TimeoutExpired` 且含特征。
- **非 interop 失败一律不重试**（避免把真实缺陷掩盖成"偶发"）：测试里用真实错误文本
  （`[Fail]Device not founded or connected`）断言只尝试一次、且不 sleep。
- 重试只作用于可安全重放的调用：设备查询/安装/OTA 命令与 xdevice（xdevice 每次生成新的报告目录，
  重试不会与上一次混淆）。

### 验证

- 单测 5 项：抖动后成功（含重试次数与 sleep 断言）、抖动耗尽后仍失败、真实错误不重试、
  特征匹配（含真实错误行）、`CI_INTEROP_RETRIES=0` 关闭。
- 真机：走重试包装的 `hdc` 查询正常返回；离线设备查询（真实错误文本）**未被重试**即原样抛出。

## [1.2.5] - 2026-10-16

**真闭环暴露并修掉两个缺陷**（契约从"写下来"到"真的接通"）。

### 修复

- **交接只接了一半（致命）**：`failedModules` 写在 `pipeline-state.json`，而 phase-3 runner
  读的是 **run 状态文件**——两者不同文件。实测：分诊按契约写好了清单，回归仍以"无模块"结束。
  现在 `ci_orchestrator.py observe` 会把分诊清单搬进 run 状态（`phase3.failed_modules`），
  runner 优先读它，其次才退回 `artifacts.*`。
- **结论聚合谎报通过**：显式登记的回归项返回 `INCONCLUSIVE`（没跑成）时，整轮回归仍报 `PASS`。
  实测于 dcts 重跑（0/0 unavailable）时复现。现已改为：**显式回归项 INCONCLUSIVE ⇒ 整轮 INCONCLUSIVE**。

### 真机验证（acts-LTS-f / A333）

| 环节 | 结果 |
| --- | --- |
| 分诊按契约写入 | `pipeline_state.py set triage` 无错无警 |
| 观察搬移 | run 状态 `phase3.failed_modules = ['ActsAACommandPrintSyncTest']` |
| 重跑执行 | xdevice(Windows 侧) → 报告落 `D:\ohos\XTS6.1\office\acts-LTS-f\reports\ci\<时间戳>` |
| 判定 | `total=16 passed=16 failed=0` → **PASS** |

### 未定位（如实记录，待查）

- **`dcts-LTS-f` 重跑在本机始终 `unavailable`（0 台设备）**，而同一设备、同一宿主下
  `acts-LTS-f` 稳定通过（8/8）。xdevice 日志显示 hdc 已列出两台 USB 设备，但在设备分配处
  `applied 0 / required 1`。怀疑与 **WSL interop 抖动**同源（见下条），待单独排查。
- **WSL interop 抖动**：在 systemd 单元上下文里 `hdc` 曾报
  `WSL ERROR: UtilAcceptVsock:281: accept4 failed 110`，同一时刻交互 shell 下 hdc 8/8 正常。
  抖动期内任何设备访问（含门禁包认领后的 OTA）都会直接失败——这是当前**最可能的自动化中断源**。

## [1.2.4] - 2026-10-16

**补齐「分诊 → 回归」的交接契约**（自动化闭环此前断在产物交接层）。

### 背景（真实数据）

`~/.dsh/pipeline-state.json` 是分诊与回归之间唯一的交接物，但它的字段从来没有定义：

| 交接物 | 写入方（triage）实际写的 | 读取方（回归）实际需要的 |
| --- | --- | --- |
| `failedCases` | `3`（**数量**） | `["模块#用例", …]`（**清单**） |
| `failedModules` | 没有这个概念 | `["DctsDmsFaTest", …]`（xdevice 模块名） |
| `triageSummary`（skill 正文承诺的字段） | — | **代码里零消费者**（与真实字段名不一致） |

且两端"模块"属于不同命名空间：报告 `result/<X>.xml` 的 `<X>` 是 xdevice `-l` 认的**模块名**，
而 `<testsuite name>` 是**测试类名**（如 `DmsFwkFaTest`）——长得像，写混了只能等运行期暴露。

### 新增

- **triage SKILL 增「产出（硬约定）」**：固定 `failedModules` / `failedCases` / `modules` 三个
  字段的名字、形状与命名空间来源，含"先 `ls <运行器>/testcases/*.json` 自检模块名"的步骤。
- **`pipeline_state.py` 形状校验**：`set triage` 时校验——
  `failedCases` 必须是 `["模块#用例"]` 清单（数量会被拒绝并提示写 `modules.<模块>.failed`）；
  `failedModules`/`modules` 的键必须是合法模块名；小写驼峰名（如 `dmsJsUnitTest`）判为"疑似测试类名"
  给警告；两者都没写时警告"回归将没有可重跑目标"。错误阻塞写入，警告放行。
- **`{{PIPELINE_STATE_FILE}}` 占位符**：`buildSkillContent` 新增该替换，vendored skill 正文里
  的状态文件路径按**模型口径**渲染（此前只有 `{{PIPELINE_SCRIPT}}`，新占位符会残留字面量）。
- **编排 skill 的 triage 描述与真实字段对齐**：`triageSummary` 退役，改为写
  `failedModules / failedCases / modules`，并注明回归阶段按此消费。

### 测试

- 新增 `scripts/tests/test_pipeline_state.py`（10 项）并接入 `pnpm run test:python`：覆盖数量误写、
  用例缺少 `#`、非法模块名、`modules` 形状、类名告警、缺字段告警，以及两条端到端保证——
  **写入方产出的形状能被 `modules_to_rerun` 完整消费**、**坏形状必须拒绝且不落盘**。
- vitest 新增 `{{PIPELINE_STATE_FILE}}` 替换断言（43 → 44 项）。

## [1.2.3] - 2026-10-15

**回归阶段：OTA 成功后重跑测试用例（用户口径）已打通并真机验证。**

### 新增

- `scripts/test_harness.py`：解析 xdevice 报告并判定 —— 请求的测试项**全部用例通过才 PASS**；
  任一失败 → FAIL；模块没跑起来（`unavailable='1'`，如设备条件不满足）或没有任何用例记录 →
  `INCONCLUSIVE`。数据源优先 `result/<模块>.xml`（按模块权威），退回 `summary_report.xml`
  （那里 `<testsuite name>` 是**测试类名**，模块名在 `modulename` 属性——实测踩到）。
- `phase3_runner` 新增受信任回归动作 `kind=xts-rerun`：模块清单取 profile `modules`，否则取
  流水线状态 `artifacts.failedModules` / `artifacts.modules` 的键（即"分诊出错的整块测试项"）。
- `profiles/xts-rerun-lts-f.json`：指向本地 LTS 运行器 `/mnt/d/ohos/XTS6.1/office/acts-LTS-f`。

### 关键实现细节（都由真实故障换来）

- **判定绝不能看退出码**：xdevice 对"模块根本没跑起来"同样 exit 0（报告里只有 `unavailable='1'`
  与 `message=[Environment-...]`）。已用真实报告验证会记 `INCONCLUSIVE` 而非误判通过。
- **xdevice 必须在 Windows 侧执行**：WSL 的 xdevice 连不到 hdc 服务（Windows hdc 只监听自身
  127.0.0.1:8710，WSL 为 NAT 不可达；WSL 原生 hdc 又看不到设备），且 WSL 内核无 `vhci-hcd`
  使 usbipd 路线也不通。故 profile 用 `runner_host: "windows"` + `windows_python`，
  由 WSL runner 经 interop 调用，路径用 `wslpath` 自动换算。
- **cwd 必须是运行器目录**：否则报 `[Environment-0101015] Task file does not exist`（`-c` 不替代）。
- **interop 输出容错解码**：cmd.exe 按控制台代码页输出 GBK，严格 utf-8 会让整步抛
  `UnicodeDecodeError`（已改为 `errors="replace"`）。

### 真机验证

同一台 A333（MR 226 门禁固件）上：`ActsAACommandPrintSyncTest` → `total=16 passed=16 failed=0`
→ **PASS**，报告落在 `D:\ohos\XTS6.1\office\acts-LTS-f\reports\ci\<时间戳>\`，
WSL 侧解析同一份报告得出结论。python 单测 55 → 68 项。

## [1.2.2] - 2026-10-15

端到端流程审计后的 6 项加固（全部带单测），并新增 [docs/操作手册.md](docs/操作手册.md)。
审计依据：12 个真实 run、29 次归档失败尝试、artifact 占用 8.43 GB 的实测数据。

### 修复

- **artifact 只增不删（已占 8.43 GB）**：新增 `prune_artifacts()`，按"最新 N 个 + 超过 N 天"回收
  OTA 包（`--prune-days` / `--keep-artifacts`），**进行中的 run 绝不触碰**；run 的 JSON 审计保留。
  实测一次回收释放 2.26 GB。
- **`blocked` 是死状态**：新增 `ci_orchestrator.py rearm --run-id`，把因环境问题终结的 run 拉回
  可推进状态（清 `stale_source` / `adopt_error` / 门禁查找错误），并写 `rearmed` 审计事件。
- **`stale_source` 永久污染 run**：判据从"MR 当前 head"改为"**流水线实际构建的提交**"
  （`pipeline.sha`），平台对登记提交重跑后自动解除并记 `stale_source_cleared`。
  实测旧逻辑会让"MR 改一版"永久卡死该 run。
- **离线设备消耗重试预算**：新增 `DeviceOfflineError` 与 `offline` 尝试状态；离线设备**不写入
  `attempts`**（不再污染 `no_device_write`/`retry_reason`）。池内全离线时落
  `phase3.status=waiting_for_device`（非失败），按 300s 冷却自动重试且**不消耗** `unit_restarts`。
  直接起因：真实 run 因池内 3 台离线用掉 4/5 次重试预算。
- **MR 证据评论缺关键信息**：`mr_note_body` 现输出身份差异（`identity_notes`）、
  "已在本构建上未重复刷机"（`skipped_write`）、升级后设备版本/commitid/boot 状态、离线设备清单。
- **手工 drop-in 不可复现**：`install_systemd_units.py` 现生成
  `openharmony-ci-phase3@.service.d/retry-preflight.conf`（`CI_PHASE3_RETRY_PREFLIGHT=1`），
  换机重装不再丢失 phase-3 的合法重试开关。

### 新增文档

- [docs/操作手册.md](docs/操作手册.md)：八阶段流程、平台 CI 契约、状态机与字段表、日常/恢复/
  巡检操作、异常速查表、双宿主环境规则、身份口径、能力边界与自检清单。

## [1.2.1] - 2026-10-15

真机 OTA 演练（MR 226 / A333 门禁构建 #31）暴露并修掉的问题。**两台 A333 现均运行
`OpenHarmony-6.1.0.35`，其 `const.product.firmware.commitid` 精确等于 MR head
`b0ca72ac95eeb38578e31150dc853ec92c6d358f`**；MR 226 上的 CI 证据评论已按新格式更新。

### 修复（全部由真机演练暴露）

- **双宿主 hdc 传包必然失败（致命）**：本机 `hdc` 是 Windows `hdc.exe` 的 WSL 包装器，
  会把本地路径当 Windows 路径拼成 `\\wsl.localhost\Ubuntu-22.04\home\cx\/home/cx/...`，
  传输以 `[Fail]Error opening file` 结束，整条 OTA 在投递阶段失败。现在所有本地文件参数
  （`hdc file send` / `file recv`）先经 `wslpath -w` 转换；原生 Linux hdc（无 `wslpath`）保持原路径。
  已用 1 MiB 探针双向验证（旧写法失败、新写法成功）。
- **`hdc.exe` 卡死会拖住整个单元**：经 WSL interop 调用的 Windows 进程偶发不理会 Python 侧超时
  （子进程被杀但 `/init` 仍持有 stdout 管道），单元因此无限阻塞（实测卡 13 分钟）。
  所有外部命令现包一层 `timeout -s KILL N`，由内核计时兜底。
- **重试门禁自相矛盾**：`no_device_write` 把"失败的 transfer"也算作写过设备，导致
  "修好传输路径后重跑"永远不可能；而允许重试的原因里又包含传输失败。判据改为只看
  `write_updater` / `reboot_updater`；并补充"取 console 瞬时网络失败（Connection reset）"为可重试原因。
- **身份硬门禁会误杀成功升级**：门禁包内置通用产品身份，升级后 `const.product.name` 由
  `DHong-A333-Development-Board` 变为 `OpenHarmony 3.2`。按用户口径（identity 不做硬限制，
  只要能升级且升级正确），产品名/型号/品牌/厂商降级为**证据**（记入 `attempt.identity_notes`），
  硬门禁只剩"有 `write_updater` + 正常启动完成"，"升对了没有"由
  `firmware.commitid == 源 SHA` + `updater_result=pass` + boot completed 共同证明。

### 新增

- **幂等"已在本构建上"**：设备固件 commitid 已等于本次源 SHA 时，`perform_ota` 直接返回
  `already_on_target`——不再重复刷机（避免无意义重启），仍照常完成回归与证据链。设备池里另一台
  A333 正是这种情况，本轮即以此路径通过。
- `test/tools/undefined_names.py` + `pnpm run check:names`：静态"用了但没绑定"的检查，并入
  `pnpm run test:python`。直接起因是本次重构中一次替换误删赋值行，直到设备执行才以
  `NameError` 暴露（单测覆盖不到该分支）。

### 实测证据（MR 226）

| 项 | 值 |
| --- | --- |
| 平台流水线 | `410` success → 汇总门禁 `#50` SUCCESS（`gate-plan.json` chips `[rk3568, a333]`） |
| 认领构建 | `OpenHarmony-V6.1-MR-a333 #31`（四参数逐项相符） |
| 包 | `openharmony_V6.1/out/ota/update.zip`，794,042,102 字节，SHA-256 `fb99a437…ac9a7` |
| 刷机 | `updater_result = /data/updater/updater_full.zip\|pass\|\|install_time=77.83\|` |
| 升级正确性 | 两台设备的 `const.product.firmware.commitid` = MR head SHA；`bootevent.boot.completed=true` |
| 回归 | `a333-ota-smoke-v1` PASS；无功能回归 profile ⇒ `INCONCLUSIVE` |
| MR 证据评论 | `<comments>`（带 run 标记，重复执行按 run id 幂等更新） |

## [1.2.0] - 2026-10-15

**移除自触发 Jenkins，改为依托平台自带 CI**：MR 提交后 GitLab 平台已自动跑固件门禁，
插件不再自己 POST `buildWithParameters`；Jenkins 端点从 `192.168.13.121:8080` 切到
平台门禁主机 `192.168.97.54:8080`，后续自动 OTA 与回归使用门禁构建产出的包。

### 背景（实测取证）

- 项目 `harmony/system/v9611/openharmony_V6.1` 已配外部 CI
  `config/mr-gate/gitlab-entrypoint.yml@harmony/system/v9611/jenkins-auto-build`：
  MR 事件 → job `openharmony-mr-gate`（专用 Runner `OpenHarmony MR gate bridge`，IP
  192.168.97.54）→ `bridge.py` POST `OpenHarmony-V6.1-MR-Gate`
  （`MR_IID/SOURCE_SHA/TARGET_BRANCH/GITLAB_PIPELINE_ID`）→ 门禁按 diff 路由顺序
  `build job:` `OpenHarmony-V6.1-MR-{rk3568,a333}`，归档
  `gate-plan.json` + `openharmony_V6.1/out/ota/*.zip`（`update.zip` 或 `updater_full.zip`）。
- 项目设置已是"流水线成功才允许合并""禁止跳过流水线"；目标分支白名单
  `v6.1.0.31_release`/`v6.1.0.35_lts`，其他分支只有明确标记的轻量任务。
- 编译参数（`BUILD_MODE/FIRMWARE_TYPE/FIRMWARE_BRANCH/Openharmony_Devices`）由门禁任务
  **服务端固定**，调用方只给 MR 身份四元组；因此旧插件按 `FIRMWARE_BRANCH/BUILD_MODE/
  FIRMWARE_TYPE` 触发与核对的做法整体失效。
- 旧主机仍在服务旧作业，但旧账号 token 打到新主机是 403；门禁服务账号权限限定在门禁作业。

### 移除（Breaking）

- `trigger_jenkins_build.py` → 重命名并瘦身为 **`jenkins_api.py`**（只读）：删除
  `buildWithParameters` 入队、queue 解析、crumb 获取、`--dry-run/--verify-job/--wait-seconds/
  --allow-anonymous/--parameter` 触发 CLI。代码中已无任何构建触发端点。
- `ci_orchestrator.py`：删除 `register`（只接受 phase-1 触发结果）与全部 queue/触发分支
  （含每 tick 产生噪音的 `queue_unresolved`），删除 LLM 交接会话 `launch_agent`/`agent_prompt`。
- `reconcile` 不再把"自己触发的构建"当状态源。

### 新增

- **`gitlab_pipeline.py`**：只读平台观察层（`glab api`）。读 MR 的 `head_pipeline{id,status,sha}`、
  流水线详情、job trace；从 trace 提取 `Jenkins gate: <build url>`；把平台状态映射为
  `gate_pending/gate_succeeded/gate_failed/gate_aborted/gate_not_in_scope`。
- **`orchestrator_config.py`**：`jenkins.env`（0600）读取统一入口（进程环境 > 配置文件），
  供 orchestrator / runner 共用；另提供 `GLAB_BIN` 等外部命令解析（PATH → `~/bin`/`~/.local/bin`）。
- `ci_orchestrator.py observe`：登记 run（`--mr-iid/--source-sha/--source-branch/--target-branch/
  --phase3-profile`），只读读一次平台流水线；`--phase3-profile` 的 `jenkins.job` 决定认领哪个芯片。
- `adopt_gate_build()`：按 `MR_IID/SOURCE_SHA/TARGET_BRANCH` 在
  `OpenHarmony-V6.1-MR-<chip>` 最近构建里认领 `result=SUCCESS` 的那一个，并用门禁
  `gate-plan.json`（console 打印 + 归档）交叉核对本次确实构建了该芯片；认领前**重新读 MR
  head SHA**，不同即 `blocked/stale_source`。
- `ci_orchestrator.py note`：补上文档里一直引用但缺失的审计事件入口（记录 DUT 选择等决策）。
- `reconcile --include-terminal/--prune-days N`：默认跳过终结 run，按天归档旧 run 到
  `runs/archive/`（保留审计），消除旧版每分钟重复处理十几个死 run 的 journal 噪音。
- `phase3_runner.py`：新增 `resolved_artifact_patterns()` 与 `select_artifact_name()`：
  按 profile 的 `artifact.preferred` **有序候选**逐个尝试，每个候选必须恰好命中一个文件
  （0 命中退下一个候选，>1 命中立刻报错并列出实际归档）；profile 校验新增
  `required_parameters` 与 `evidence_parameters` 语义；MR 证据评论新增平台流水线与门禁构建行；
  "产物候选解析失败"纳入可重试原因（未写设备，修正候选后可重试）。
- `observe` / `adopt --dry-run`：把整条链路登记为**包演练**，由 `phase3_unit_entry.py` 读
  `phase3.dry_run` 转发给 runner 的 `--dry-run`（下载并校验真包，绝不访问设备）。
- `install_systemd_units.py`：`jenkins.env` 模板改为新口径（`JENKINS_BASE_URL=http://192.168.97.54:8080`、
  `GITLAB_HOST/GITLAB_PROJECT/GLAB_BIN`）；单元显式 `Environment=PATH=~/bin:...`（systemd 最小
  PATH 找不到 glab）；reconcile 单元带 `--prune-days`；`--with-webhook` 才启用 legacy webhook。

### 修复（其中两条由本轮真实演练暴露）

- **手动 CLI 读不到凭据**：`jenkins.env` 原先只由 systemd 的 `EnvironmentFile=` 注入，
  人在会话里直接跑 `ci_orchestrator.py` 时 `credentials()` 只读进程环境 → 一律 403。
  现在凭据按"进程环境 > `jenkins.env`"解析（`configured_value`）。
- **产物名歧义**：门禁芯片作业同时归档 `update.zip` 与 `updater_full.zip`（实测 a333 #31），
  原先"通配命中恰好一个"的规则在执行真实取包时必然失败；改为有序候选（`update.zip` 优先，
  `updater_full.zip` 兜底），任一候选命中多个仍拒绝。
- 认领/下载遇到 401/403 时，错误文本改为可操作提示（指出要改 `jenkins.env` 的哪几项），
  不再只是一段登录页 HTML 截断。
- `assert_profile_matches` 把产品参数从"硬门禁"改为"期望证据"（门禁不再下发它们），
  同时新增门禁身份对账：构建参数的 `SOURCE_SHA`/`MR_IID` 必须等于注册值。
- 产物模式解析修正：旧代码按精确路径取包，门禁归档名可能是 `update.zip` 或
  `updater_full.zip`，旧实现会直接判失败。

### Profile

- `a333-2g-primary-standby`：`jenkins.job` → `OpenHarmony-V6.1-MR-a333`；
  `required_parameters=[MR_IID,SOURCE_SHA]`；`Openharmony_Devices`/`XTS_PRODUCT_*` 移入
  `evidence_parameters`（出现即核对，缺失由设备身份校验兜底）；
  `artifact.relative_path` → `openharmony_V6.1/out/ota/*.zip`。

### 测试与验证

- python 单测 15 → 38 项：新增平台观察、认领、`stale_source`、芯片不匹配、多包拒绝、
  gate 构建被清理时的芯片构建兜底、旧自触发 run 的退役收敛、prune/terminal 跳过、以及
  "代码里不存在构建触发端点"的契约断言；测试用真实 HTTP 假 Jenkins + 假 `glab`
  （`GLAB_BIN` 指向临时 shim），不联网、不碰设备。
- **真实取包演练通过**（97.54 只读服务账号已配入 `jenkins.env`）：MR 226 →
  GitLab pipeline `410`（success）→ 认领汇总门禁 `#50`（SUCCESS，`gate-plan.json` chips
  `[rk3568, a333]`）→ 认领芯片构建 `OpenHarmony-V6.1-MR-a333 #31`（四参数逐项相符）→
  下载真实 `openharmony_V6.1/out/ota/update.zip`：**794,042,102 字节**，
  SHA-256 `fb99a437…ac9a7`，包内目标版本 `OpenHarmony 6.1.0.32`，
  源版本白名单 `['OpenHarmony 6.1.0.31', '1.3.0']`（**含设备当前 `1.3.0`**，即这台 DUT 现在可升级），
  console 检出证据 `HEAD is now at a1b2c3d4e5f` ⇒ `source_sha.verified=b0ca72ac95e`；
  全程无 HDC 动作。

## [1.1.14] - 2026-10-14

把 `scripts/desktop-reinstall.mjs` 升级为**可反复一键恢复**：desktop profile 在本机被重置过
多次（每次都会丢掉 `dsh.profile.bundles`、依赖，以及 `cordis.patch.yml` 里的插件配置行），
旧版助手有两处在重置面前会失效。

### 修复 / 增强

- **版本不再写死**（关键）：旧版把 tarball 文件名钉在 `1.1.10` / `0.1.1`，仓库升到 1.1.13 /
  0.1.2 后助手会去找一个不存在的文件并直接 `exit 1`。现在从各包自己的 `package.json`
  现读版本，并派生 tarball 名（scope 按 pnpm 规则用 `-` 连接）。
- **tarball 缺失就地重打包**：`~/.dsh/plugins` 会被 profile 重置连带删除（本机已发生多次），
  旧版只报"缺少 tarball"让人手工打。现在缺失即用 DSH 自带 pnpm 现场 `pack`，
  一条命令从零恢复。
- **补回插件配置行**：profile 重置会连 `cordis.patch.yml` 里 `oh-debug-pipeline` 与
  `gitlab-credentials` 的 config 一起丢掉，而这两行是"skill 正文路径可用"的前提
  （宿主 Windows / 执行 WSL：`wslPackageRoot`、`stateFile`、`stateFileModel`、`storeFile`、
  `announceToAgent`）。现在缺失即按默认值补回、写前先备份，已存在则不改动（尊重用户改过的值）。
- 安装后自检改为**比对仓库版本与实际安装版本**，不一致即非零退出（旧版只打印实际版本）。

### 验证（本轮实测）

- 干跑零写盘（无备份产生、不创建 plugins 目录、不改 patch）。
- 正式跑：重打包两个 tarball → 登记 2 插件 + 4 宿主 SDK 包 → 补 2 条配置行 →
  `RESOLVE_OK`（插件所需 9 个依赖全部可解析）→ 副本矩阵 26 包 / 0 嵌套副本 / 仅 4 种版本
  （`0.2.0-rc.2` 统一）。
- 两插件版本与仓库一致：`openharmony-debug-test-pipeline@1.1.13`、
  `@superjunier/dsh-gitlab-credentials@0.1.2`；6 个 OpenHarmony skill 与
  `mr_review_six`、`gitlab_cred_status` 工具已在新注册代际中生效。

## [1.1.13] - 2026-10-14

修复「用 GitHub 仓库地址安装插件」不可用的问题（实测发现两个独立原因）。

### 诊断

用 GUI 的「添加插件」填 `https://github.com/13950182204/openharmony-debug-test-pipeline`
安装后，profile 里出现 `openharmony-debug-test-pipeline = github:13950182204/...`，但：

1. **主包装了不工作**：安装目录里**没有 `lib/`**，而 `main` 指向 `lib/index.js`。
   原因是 `lib/` 是 `tsc` 产物且被 `.gitignore` 忽略，**git 安装不会构建**——
   拿到的是一份「入口指向不存在文件」的包，加载不出任何代码，且失败是静默的。
2. **子包不会跟着装**：`packages/gitlab-credentials` 在 pnpm workspace 里，根
   `package.json` **没有把它声明为依赖**，所以任何包管理器都不会顺带安装它；
   且它**未发布到 npm**（`npm view` 404），因此只能单独用 tarball 或 git 子目录安装。

### 为什么不能靠 `prepare` 解决（实测三重不可行）

在临时 git 仓库上原样复现：

- 仓库里 `.gitignore` 掉 `lib/` + `prepare: node build.mjs` → 安装被 pnpm 拦下：
  `ERR_PNPM_GIT_DEP_PREPARE_NOT_ALLOWED`（git 宿主的包必须显式进 `allowBuilds`）；
- 按提示把该包写进 `allowBuilds` 后仍失败：pnpm 接着跑 **`npm install`** 去装构建依赖，
  而安装环境里通常没有 npm → `ERR_PNPM_PREPARE_PACKAGE: npm-install`；
- 且 `allowBuilds` 的键**带 commit 哈希**，每次提交都要改。

### 修复

- **把两个分发入口的构建产物入库**：`lib/`（主包，18 文件 ~100K）与
  `packages/gitlab-credentials/lib/`（子包，4 文件 ~56K），并在 `.gitignore` 里只为
  这两个路径开例外（`packages/openharmony-issue-pipeline` 用包级 `.gitignore` 继续排除）。
  这样 GitHub URL 安装拿到的包**直接可用**，无需构建、无需 allowBuilds。
- 代价与约束（已写进 `.gitignore` 注释）：改 `src` 后必须重建并连同产物一起提交，
  否则仓库里是旧代码；主包 `pnpm run build`，子包
  `pnpm --dir packages/gitlab-credentials run build`。

### 验证

- 入口齐备：`lib/index.js`、`lib/types/index.d.ts`、子包 `lib/index.js` + `lib/client.js`；
  重建后 `git status lib/` 无 diff（产物与 src 同步）。
- vitest 40、python 15+15 全过。

### 补充安装指引

`openharmony-debug-test-pipeline` 与 `@superjunier/dsh-gitlab-credentials` 必须**各装一次**：
子包不会被主包带装。推荐用 `scripts/desktop-reinstall.mjs`（tarball 方式，含 PATH 与副本自检），
或用 GUI 分别填两个 tarball 路径。

## [1.1.12] - 2026-10-14

**定位并本地修复** `Unknown agent preset: wsl-standard` 的根因（DSH Desktop 上 WSL 变体预设
生成失败），并把该修复固化进重装助手。

### 诊断

- 该错误与 persona 冲突属同一族，均由 `dsh-wsl-workspace` 的**变体生成**失败引发；两条错误文案
  分别来自 `dsh-agent-preset-registry`（`Unknown agent preset`）与
  `dsh-system-prompt`/`dsh-subagent`（`deployment:persona-prefix`），与本仓库两个插件无关
  （两者产物中 `persona`/`agentPresets`/`wsl-standard` 零匹配）。
- **根因（实测）**：`dsh-wsl-workspace` 启动期直接 import 的宿主 SDK 包
  `@deepseek-ai/{dsh-fs,dsh-fs-local,dsh-shell,dsh-tool-fs-search}` 在 desktop profile 下
  **无法解析**（`Cannot find module`）——DSH Desktop 把宿主打在 `app.asar` 里，Node 沿文件系统
  向上找裸包名走不进归档。插件 CHANGELOG 中"Desktop 把宿主打在归档包里…这条路永远走不到宿主
  里面"即指此；失败被 `catch` 吞掉，界面上只表现为 `Unknown agent preset: wsl-standard`。

### 修复

- 将上述 4 个包以**与 runtime asar 相同的版本（0.2.0-rc.2）**装进 desktop profile：不引入第二个
  版本，仅把归档里的那一份在 profile 侧变得可解析。修复后插件所需的 9 个依赖（含
  `@deepseek-ai/schemastery` 与 `js-yaml`）全部可解析。
- `scripts/desktop-reinstall.mjs`：新增 `HOST_SDK` 段随插件一起安装，并新增**依赖可解析性自检**
  （用 `createRequire(插件入口)` 逐个 resolve，失败即报 `RESOLVE_FAIL`）；同时修掉干跑仍会写
  `package.json.bak-desktop-reinstall` 的缺陷（dry-run 现在零写盘）。

### 验证

- 副本矩阵自检：`@deepseek-ai` **26 个包、0 个嵌套副本**，除 `cordis@4.0.4`/`cosmokit@1.8.5`/
  `schemastery@3.18.4` 外**全部 0.2.0-rc.2**（与 runtime 的 asar 副本同版本）。
- 插件侧：`mr_review_six`、`gitlab_cred_status` 工具与 6 个 OpenHarmony skill 已在重启后的桌面
  会话中注册（新注册代际生效）。
- 生效边界：WSL 变体预设由插件在启动期生成，**需重启 DSH Desktop 后确认**模式选择器里是否出现
  `WSL · …` 条目。

## [1.1.11] - 2026-10-13

新增 Windows 侧重装助手（`scripts/desktop-reinstall.mjs`），并补齐本版本条目（发版时漏记）。

### 新增 / 增强

- **`scripts/desktop-reinstall.mjs`**：在 Windows 上一键把插件与宿主 SDK 依赖装回 desktop profile，
  内置三项手工易错点的防护——显式补 PATH（**只补 node 的 bin 目录**，绝不加 Node 根目录，否则
  `bash.exe`/`wsl.exe` 会顶掉 WSL 的 bash 而打断会话）、安装后强制副本矩阵自检（每个核心包
  只允许一个版本、禁止嵌套副本）、校验 `dsh.profile.bundles` 含两个插件。
- README 增加「Windows 侧重装」段落，含上述 PATH 陷阱说明。

### 背景

DSH Desktop 自带 pnpm 派生子进程时**不会把 node 放进子环境 PATH**，两包 `postinstall` 里的
`node …` 一律报 `'node' 不是内部或外部命令`（实测）；这是环境前提，脚本自身无法自愈，
故由宿主侧助手显式提供。

## [1.1.10] - 2026-10-13

重装两个插件（desktop profile）时暴露的两个真异常——都属于「先修复再安装」的范畴。

### 修复

- **`link-runtime-dsh-tools.mjs` 的版本守卫在 1.1.9 后整体失效**（`scripts/`）
  1.1.9 把 `@deepseek-ai/dsh-tools` 从 devDependencies 挪到 dependencies，而脚本仍只读
  devDependencies → 读到 `undefined` → 守卫失效、**无条件**把依赖树链到活动运行时。
  实测后果：仓库里 0.1.2-rc.1 的 `dsh-tools` 与 0.2.0-rc.2 的 `dsh-session`/`dsh-agent`
  混用，`pnpm run typecheck` 崩在 `Property '[BRAND]' is missing`。
  现在同时读 `dependencies` 与 `devDependencies`。
- **陈旧运行时链接不再被"跳过"而是被清理**（同上）
  原清理判据要求 `realpath(target) === realpath(source)`；声明版本与运行时不一致时旧链接
  指向**另一个** runtime 位置，判据恒 false，于是"跳过重链"把错误世代留在原地，`pnpm install`
  也不会修它。改为识别**任何** realpath 落在 `~/.dsh/` 下的链接并移除，交回 pnpm。
- **两包 postinstall 在 Windows 上必然失败**（`package.json` ×2）
  pnpm 执行生命周期脚本时派生的环境 PATH 里既没有 `node` 也没有 `pnpm`（实测 `'node' 不是
  内部或外部命令`），因此 `node scripts/...` 这类外层按名字调用必然失败。改为
  `node -e "...execFileSync(process.execPath,...)"`，内层不再依赖 PATH。
  注意：本次安装**插件本身是装好的**（27 个包全部落盘），仅这两个钩子失败，属非致命。

### 验证（按知识库《DSH-rc1工具调度器与Web profile重复模块故障》的验收口径）

- desktop profile 的 hoisted 树里每个 `@deepseek-ai` 核心包**只有一个版本**、全部 `0.2.0-rc.2`，
  与 runtime 的 asar 副本同版本；无嵌套副本。
- 两个插件都解析到**同一份** `@deepseek-ai/dsh-tools`（profile 顶层），且二者只用其纯函数
  `defineTool`——`defineTool` 经查不引用 `TOOL_RUNTIME_SCHEDULER`、无模块级状态，因此
  "同版本但不同模块 URL"不会造成 scheduler Symbol 身份冲突（该故障需模块自己把 Symbol
  交给另一个副本的 registry，本插件不做此事）。
- vitest 36 → 40（新增 `test/link-runtime-guard.test.ts` 4 项锁住上述守卫）；
  python 15+15；子包 smoke 全过。

## [1.1.9] - 2026-10-10

**修复一个发布阻断缺陷**：子包发布后会 `npm install` 直接失败。

### 修复

- 子包 `postinstall` 指向 `scripts/link-runtime-deps.mjs`，但 `files` 白名单不含 `scripts/`
  （该脚本是仓库内的开发期 vendoring，不应发布）——消费者安装时 postinstall 找不到文件，
  `npm error command sh -c node scripts/link-runtime-deps.mjs` 致 **npm install 以 1 退出**。
  改为内联判断：文件存在才执行，缺失即静默跳过（仓库内开发行为不变，实测仍完成 vendoring）。
- 子包版本 0.1.0 → 0.1.1。

### 验证（真实消费者场景）

以打包产物为输入，在**干净目录**用 npm 安装（不继承仓库依赖）：

```
npm install ./pipeline.tgz ./superjunier-dsh-gitlab-credentials-0.1.1.tgz
→ added 28 packages, EXIT=0
```

两个插件均可加载（`apply = function`），依赖 `@deepseek-ai/dsh-tools` / `schemastery` /
`js-yaml` 由声明自动带入，客户端半身 `id` 与包名一致。

## [1.1.8] - 2026-10-10

为发布到 npm 做的前置修正（含改名）。

### 变更

- **子包改名为 `@superjunier/dsh-gitlab-credentials`**：原名 `@linxin666/dsh-gitlab-credentials`
  的 scope 属他人所有，`npm publish` 必然 403。同步更新 `cordis.patch.yml`、README、以及
  WSL/桌面两套 profile 的依赖名与 bundles。**`insert` 行的 `id: gitlab-credentials` 保持不变**，
  现有 `cordis.patch.yml` 配置覆盖无需改动。
- **`tsdown.config.ts` 不再硬编码包名**：改从 `package.json` 读取。`lib/client.js` 的
  `ModuleLoader.load({ id })` 必须与包名一致，否则浏览器半身静默不注册（服务端正常、
  设置页不出现）——双写必然在改名时漏改。
- **运行期依赖从 devDependencies 移入 dependencies**（两个包都改）：
  `lib/*.js` 有裸 `import '@deepseek-ai/dsh-tools'`（主包 `mr-review-tool.js`、子包 `index.js`）
  与 `schemastery`，但此前只在 devDependencies —— 消费者装完会 `MODULE_NOT_FOUND`。
  本机未暴露是因为本地 `node_modules` 已就位。
- **两个包都加 `prepublishOnly`**：`lib/` 被 `.gitignore` 忽略，没有该钩子时一次全新克隆的
  `npm publish` 会发出**不含 lib 的空包**（而 `dsh.bundle` 指向的正是 `lib/index.js`）。
- 复核：`pnpm pack` **不剥离**生命周期脚本（早先 tarball 缺字段是因为它们打包于本次改动之前）。

### 验证

- 主包：vitest 36 通过、python 15+15 通过、tsc 0 错误；打包项 57（无 `.bak`/`.pyc`）。
- 子包：tsc 0 错误、store smoke 12 项通过；产物 `id` 与包名一致。
- WSL profile 与桌面 profile 均已切到新名，组合树与加载测试通过
  （`name = gitlab-credentials`、`apply = function`）。

## [1.1.7] - 2026-10-08

发布前敏感数据复查发现：**本机备份文件被打进了发布产物**。

### 修复

- `files` 白名单补否定模式 `!**/*.bak-*` 与 `!**/*.log`。
  `skills/openharmony-ci-orchestrator/profiles/a333-2g-primary-standby.json.bak-20260912-172525`
  虽已被 `.gitignore` 忽略（`git check-ignore` 命中），但 `files` 以 `skills` 整目录放行，
  而否定模式此前只覆盖了 `__pycache__/*.pyc`——于是该备份被包含进 1.1.4 与 1.1.6 的 tarball
  （实测 `tar tzf` 可见）。内容为**过期设备池配置（4 台 DUT 串号）**，无 token/密钥。
  修复后打包项 58 → 57，`tar tzf` 不再出现 `.bak-*`。
- 未排除 `skills/glab-mr-submit/assets/defaults.env`：它是**刻意入库的配置模板**
  （`create_glab_mr.py:16` 读取、`SKILL.md:84` 文档化），排除会让 skill 开箱即坏；
  其中仅内网地址与用户名，无凭据。

### 复查结论（当前 1.1.7 基线）

- 工作树、全 git 历史、发布产物三处均**无** GitLab token（`glpat-*`/`v_*`）、私钥块、
  `_authToken`、密码字面量。凭据一律由环境变量注入（CI 单元文件用 `# GITLAB_HOST=` 注释模板）。

## [1.1.6] - 2026-10-08

`mr_review_six` 在真实环境完全不可用（本次 MR 实测发现）。

### 修复

- **`ctx.subagents.start()` 的第一个参数传错**（`src/mr-review-tool.ts`）：该参数是
  **provider 名**（`SubagentRuntime.expectProvider()` 按它查表），原先传的是运行标签
  `mr-review-<类别>`，真实环境一律报
  `no subagent provider registered for "mr-review-security"`。
  改为传 provider 名（缺省 `fork`，可用新增配置 `subagentProvider` 覆盖为 `spawn` 等）。
- 新增 `Config.subagentProvider`（schemastery 已声明，否则被剥离）。

### 验证

- 新增 `test/mr-review-tool.test.ts` 4 项：provider 名是 `fork` 而非 `mr-review-*`、
  可被配置覆盖、每类别各起一个子代理且共用同一 provider、请求带父代理/取消信号。
  此前该调用**无任何测试覆盖**，故编译通过与其余单测全绿都发现不了此缺陷。
- vitest 32 → 36 通过。

## [1.1.4] - 2026-10-08

打包刷新（无功能改动）：桌面 profile 原先引用的是 `1.1.2` tarball，而该包**早于**
「状态文件宿主/模型两口径」修复——若按 README 重装会静默回退到含假状态缺陷的版本。
本次重新打到 `1.1.4` 并更新 profile 引用，使"装到的"与"仓库里的"一致。

### 验证

- `tsc --noEmit` 0 错误；vitest 32 通过；python 套件 15+14 通过。
- 桌面 profile 的 spec 指向 `openharmony-debug-test-pipeline-1.1.4.tgz`，
  安装副本含 `stateFileModel` 与 `wslPackageRoot` 接线。

## [1.1.3] - 2026-10-08

让 `@superjunier/dsh-gitlab-credentials`（仓库内 `packages/gitlab-credentials`）也能在
**DSH Desktop（:19387）** 里编辑——用户要求后续在 desktop 维护该插件。

### 新增 / 增强

- **`Config.storeFile`**：凭据文件路径可覆盖（缺省仍为 `~/.dsh/gitlab-credentials.json`）。
  `CredentialStore` 本就支持 `filePath` 注入（原先仅测试用），本次接线到配置并在
  schemastery 中声明（否则会被剥离）。
- 桌面形态配置指向 WSL 那份文件，避免"桌面写 C:\Users\...\.dsh、WSL 读 /home/cx/.dsh"
  两份凭据分叉；同时 `announceToAgent: false`，权威实例仍是 WSL 侧，避免双实例向模型自我宣告。
- 子包 README 增加「DSH Desktop 形态」段（配置样板、打包/安装命令、Windows 侧行为差异）。

### 验证

- 子包 smoke test 12 项全过（新增 3 项：缺省路径、嵌套 `filePath` 落盘与 0600）。
- 桌面侧实测：`//wsl.localhost/.../gitlab-credentials.json` 可读，`hosts = 192.168.11.238`、
  `user = cx`；插件工具 `gitlab_cred_status` 已在桌面会话注册，设置页出现「GitLab 凭据」。
- 三份构建产物（仓库源 / WSL 侧 link / 桌面侧安装副本）sha 一致（`c7b086492ef6`），
  WSL 侧未配 `storeFile` 时回落缺省路径，行为不变。

### 已知行为差异（Windows 侧）

- 保存可用（校验走 HTTP）；`glab` 同步报 `glab binary not found`，但为 best-effort，
  令牌照常入库，仅界面提示同步失败；glab CLI 会话仍由 WSL 侧维护。

## [1.1.2] - 2026-10-08

支持「插件在 Windows 侧加载、命令在 WSL 侧执行」的 DSH Desktop 形态（与 `dsh-wsl-workspace`
同一模型），并修正一处会挡住该形态的护栏与一处打包缺陷。

### 新增 / 增强

- **新增 `src/wsl-paths.ts`：模型可见路径与宿主路径分离解析**
  - 背景：DSH Desktop 直驱 agent loop 时插件在 **Windows 侧 Node** 加载，而会话 `bash` 把命令
    转发进 **WSL**。插件用 `import.meta.url`/`homedir()` 推导出的宿主路径（`\\wsl.localhost\...`、
    `C:\Users\...`）模型跑不动。
  - 新增配置 `wslPackageRoot`（把 `{{SKILLS_DIR}}`/脚本路径渲染成 WSL 路径），并把状态文件
    拆成两个口径：`stateFile`（宿主 Node 读，Windows 上写 `//wsl.localhost/...`）与
    `stateFileModel`（模型交给 `python3`，必须是 WSL 视角的 `/home/cx/...`）。
    两者指向同一文件（实测 `stat`/`sha256` 一致），但形态必须分开——实测 UNC 形态在 WSL 里
    既不存在，`python3 --file //wsl.localhost/...` 还会**静默输出空状态**（「（未开始）」）
    而不报错，写进 skill 正文会让模型看到假状态。
  - `joinModelPath` 统一输出正斜杠：Windows 侧 `node:path.join` 会产出 `/home/cx/os\skills`
    这种混合路径，正是要避免的。
  - Windows 宿主且未配置 `wslPackageRoot` 时打 warn 提示，不静默降级。
- **`scripts/link-runtime-dsh-tools.mjs` 在 Windows 宿主直接跳过**：`~/.dsh/runtime` 那套只在
  Linux/WSL 侧存在，而链接的目的（与活动运行时的 `TOOL_RUNTIME_SCHEDULER` 共用同一 Symbol）
  对 Windows 宿主不适用——命令执行不经过这里的 Node。
- 移除 `package.json` 的 `os: ["linux"]`：该护栏会阻止装进 desktop profile，与本版本支持的
  形态冲突。
- README 重写「安装」段：给出 A（WSL 原生）/B（Desktop）两种形态的对照与配置样板，并记录
  实测结论——`link:`/`file:` 指向 WSL 路径会被 pnpm 改写成不存在的 `/wsl.localhost/...`，
  junction/symlink 指向 `\\wsl.localhost\...` 也**不可穿越**（`Test-Path` 真、Node `existsSync` 假），
  因此 Desktop 侧必须用 tarball 或 Windows 侧目录安装。

### 修复

- `files` 白名单改用否定模式排除 `__pycache__/*.pyc`：`skills/` 整目录被列入白名单时会把
  Python 运行期产物一起打进 tarball（实测 8 个 `.pyc`），而 `.npmignore` 在此不生效
  （pnpm 以 `files` 为准）。

### 验证

- `tsc --noEmit`（0.2.0-rc.2 基线）0 错误；vitest 29 通过（新增 9 个路径口径用例）；
  skill 自带 python 套件 15+14 通过。
- Windows 侧实测：以 stub ctx 调用插件 `apply`，6 个 skill + `/pipeline` + `mr_review_six`
  全部注册，`宿主=win32`，正文为 WSL 路径；与 WSL 侧共用同一 `pipeline-state.json`。

## [1.1.0] - 2026-10-07

### 新增 / 增强

- **对齐 DSH `0.2.0-rc.2`**（构建与类型检查基线）
  - `devDependencies` 的 6 个 `@deepseek-ai/dsh-*` 全部升到 `0.2.0-rc.2`；`package.json` 新增
    `dsh.engines.dsh: ">=0.2.0-rc.2"` 与 `dsh.compatibility.dshReleases`（插件管理器的兼容性
    门禁只认 `>=X.Y.Z[-prerelease]` 这一种写法，已按 `MINIMUM_RANGE_PATTERN` 核对）。
  - 新增 `os: ["linux"]` 护栏：阻止本插件被误装进 Windows 桌面 profile（其 skill 全部依赖
    WSL 工具链，装在 Windows 侧无法工作）。
  - `src/mr-review-tool.ts`：DSH 0.2.0 起 `SubagentResult.output` 为 `readonly`，
    `extractText` 入参由 `ContentBlock[]` 改为浅拷贝传入（同一份代码在 0.1.2-rc.1 与
    0.2.0-rc.2 上类型检查均通过，不保留版本分支）。
- **`dsh-tools` 链接改为跟随活动运行时**（`scripts/link-runtime-dsh-tools.mjs`）
  - 不再拿 `devDependencies` 的版本号当期望值（升级 DSH 后会直接把 `pnpm install` 打断），
    改为解析活动运行时：`~/.dsh/profiles/node_modules` → `~/.local/bin/dsh` wrapper 推导的
    `~/.dsh/runtime/<id>` → `~/.dsh/runtime/*` 中最新且携带 `dsh-tools` 的一个。
  - 声明版本与活动运行时版本**一致**才重链（保证 `TOOL_RUNTIME_SCHEDULER` Symbol 同一份实例）；
    **不一致**时跳过重链并保持 pnpm 解析结果（避免另一世代的 `dsh-llm`/`dsh-agent` peer 类型
    污染类型检查基线，实测会报 `[BRAND] is missing`）；解析失败降级为警告且 `exit 0`，不再阻断安装。
- **README 补充双运行时说明**：桌面 App（`:19387`，插件页「添加插件」属于它）与 WSL 侧 dsh
  （`:3080`，真正加载插件）的分工，以及「本插件只能装在 WSL profile」的原因与版本链接排障步骤。
- `package.json` 的 `version` 由 `0.1.0` 校正为 `1.1.0`（`v1.0.0` tag 时漏改，与 CHANGELOG 不一致）。

### 修复

- **测试断言与既有实现对齐**（两处陈旧断言在 `pnpm test:python` 下失败）
  - `openharmony-ci-orchestrator/tests/test_phase3_runner.py`：设备池已扩容（新增两台 standby），
    原断言写死「恰好两台设备」；改为「前两台的 role/串号固定，追加设备只允许 standby」。
  - `glab-mr-submit/tests/test_create_glab_mr.py`：分支名 ASCII 硬性规则落地后，纯中文摘要应报
    `MrError` 而不再返回中文后缀；改为断言报错（并保留一条英文摘要的正向用例）。
- **OTA 预检失败的两类原因纳入可重试范围**（`openharmony-ci-orchestrator/scripts/phase3_runner.py`）
  - `claim_run` 的 `--retry-preflight` 允许原因新增：`is not online in hdc list targets`（设备换机/重新插拔后
    串号变化）与 `source version is not allowed by package`（源版本不在包的 `version_list` 域内）。
    两者都是**未写设备**的纯预检失败，仍受"no device write + 重试上限 5 次"约束。
  - `references/phase3-a333.md` 新增"可升级如何判定"：包内 `version_list` 来自板级
    `VERSION.mbn`，选 DUT 前必须核对该机版本是否在其中（实测：包为 `OpenHarmony 6.1.0.31` 域，
    在线 DUT 为 `OpenHarmony 6.1.0.35` → 不可升级）。

- **交接会话被 systemd 连带杀死**（`openharmony-ci-orchestrator`）
  - `install_systemd_units.py` 生成的 `openharmony-ci-reconcile.service` 是 `Type=oneshot`，
    默认 `KillMode=control-group`：单元结束时会杀掉 cgroup 内所有进程，包括编排器以
    `start_new_session=True` 派生的交接 agent → 现象为 **agent 秒退、stdout/stderr 均 0 字节、
    构建成功也没有下一步动作**（历史 `build_succeeded` 后无进展的第二个根因）。
  - 单元改为 `KillMode=process`；已开机器的旧单元用 drop-in 补齐（`*.service.d/killmode.conf`）。
  - `SKILL.md` 的 Phase 2 安全段补充该要求与自查方式。

- **交接 dsh 版本/凭据 schema 不匹配导致 headless 静默退出**（环境修复，写入文档）
  - `DSH_BIN` 原先指向旧安装 `~/.dsh/dsh-browser`（0.1.0-rc.6），其 `credentials-local` 要求
    `.credentials.yaml` 为扁平 key→string；而该文件是当前 runtime（0.1.2-rc.1）写的
    `version: 1` + `refs`/`records` 结构 → headless profile 加载失败、进程直接退出。
  - 交接改为指向当前 runtime 的 dsh（`~/.dsh/runtime/dsh-012rc1/node_modules/.bin/dsh`），
    `DSH_BIN` 同步；`~/.local/bin/dsh` 用 wrapper 转发（**软链无效**：node shim 按 `$0` 解析基底目录）。
  - `SKILL.md` 增补版本/凭据 schema 的排查步骤。

### 规则（用户规定）

- **源分支名一律英文（禁止中文）** —— 中文分支名不进入 CI。
  - `glab-mr-submit/SKILL.md`：分支格式段新增硬性要求与"历史中文分支如何纠正"的步骤
    （同一 commit 建英文分支 → 用英文分支新建 MR → 关闭/删除旧 MR → 如需 CI 用英文分支+同 SHA 重触发；
    旧分支上仍有构建在跑时先等它结束再删分支，或用 `state_event=close` 显式关旧 MR）。
  - `glab-mr-submit/scripts/create_glab_mr.py`：`normalize_branch_suffix()` 改为只保留 ASCII 字符
    （此前正则显式允许 `\u4e00-\u9fff`，会产出中文分支），并在最终分支名上增加
    `[0-9A-Za-z._/-]+` 校验；纯中文摘要无法推导时明确报错并要求 `--branch` 显式给英文名。

- **OTA 目标只取"当前在线且可升级的 DUT"** —— 不因 profile 固定串号缺席而阻塞。
  - `openharmony-ci-orchestrator/SKILL.md` 的 Phase 3 安全段与
    `references/phase3-a333.md`：新增目标设备选择规则（先 `hdc list targets`；优先池内在线设备，
    primary 优于 standby；池内无在线设备时任选一台在线且通过产品身份与包预检的同型号 DUT；
    选中的 serial 与理由写入 CI run 状态与运行日志；离线设备不等待；OTA 后在同一台设备回归）。
    放宽的只是"选哪台"，runner 的源 SHA/产物/身份/版本校验强度不变。

## [1.0.0] - 2026-09-09

首个发布版本。基于 OpenHarmony A/F/E XTS 闭环实测（报告 acts-LTS-f / 2026-09-08-17-42-39）的迭代成果。

### 新增 / 增强

- **OTA 预检设备版本交叉校验**（`openharmony-ota-upgrade/scripts/ota_preflight.sh`）
  - 新增 `--device-serial <serial> [--hdc <path>]`：读取设备 `const.product.software.version` 并与包 `version_list` 逐行**精确**比对。
  - 背景：updater 的 `CheckVersion`（`base/update/updater/services/updater_preprocess.cpp`）用软件版本做精确匹配；`VERSION.mbn` 若只含 OS 版本（如 `OpenHarmony 6.1.0.31`）会导致 OTA `Version Check Fail`。此校验在投递前拦截并给出修复提示（把产品版本如 `1.3.0` 加入 `VERSION.mbn` 后重新打包）。
  - 向后兼容：不带 `--device-serial` 时行为不变。

- **MR 截图黑图拦截**（`glab-mr-submit/scripts/create_glab_mr.py`）
  - `ensure_screenshot_files` 增加 `_is_blank_or_dark_image` 亮度校验（近黑/近空白即拒绝），避免提交无效黑图。
  - 仅在本地装有 Pillow 时启用；未安装则跳过，不阻断上传。

- **文档补充**
  - `openharmony-ota-upgrade/references/a333-newpines.md` 与 `SKILL.md`：补 OTA 版本域规则（产品版本 vs OS 版本）、updater 精确比较语义、`hdc.exe` 本地路径须为 Windows 路径（`D:\\...`）的说明。
  - `openharmony-ci-orchestrator/SKILL.md`：补同一 Jenkins 作业单工作区/执行器、多 MR 触发**排队串行**构建的说明。

- **并入既有功能**：`openharmony-issue-pipeline` 插件包、CI 编排对 `JENKINS_TRUSTED_ORIGINS` 的支持、A333 横屏控制中心（`a333-ui-landscape-control-center.json`）profile、`phase3_runner` 增强、`glab-mr-submit/SKILL.md` 等。

### 修复

- `ci_orchestrator.py`：允许通过 `JENKINS_TRUSTED_ORIGINS` 环境变量显式放行 Jenkins 自引用 origin（自引用地址与访问地址不一致时的 origin 校验失配）。

### 已知/注意事项

- `ota_preflight.sh` 的版本交叉校验需要 `--device-serial` 显式传入；默认仅做 ZIP 完整性/清单/版本打印。
- 截图校验依赖 Pillow；缺失时校验跳过（不影响正常上传）。
