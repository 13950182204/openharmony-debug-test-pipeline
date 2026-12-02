import type { Context } from '@deepseek-ai/cordis'
import type { SkillRegistration } from '@deepseek-ai/dsh-skill'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Config } from './config.ts'
import { resolveModelPaths } from './wsl-paths.ts'

/**
 * 闭环编排 skill：把五个模块 skill 串成「修改-调试-测试」九阶段状态机（含可选冒烟）。
 * 任意阶段可单独进入（模块化）；阶段产物通过流水线状态文件传递。
 */
export const LOOP_SKILL_NAME = 'openharmony-debug-loop'

function packageRoot(): string {
  return resolve(dirname(fileURLToPath(import.meta.url)), '..')
}

export function buildLoopSkill(config: Config, root: string = packageRoot()): SkillRegistration {
  // 正文里的脚本/状态路径由模型在会话 bash（宿主为 Windows 时即 WSL）里执行，
  // 因此按「模型口径」解析，而不是直接用宿主路径。见 wsl-paths.ts。
  const modelPaths = resolveModelPaths(root, config)
  // skill 正文里的状态文件路径是**模型**要交给 python3 的路径（宿主为 Windows 时即 WSL 路径）。
  const stateFile = modelPaths.stateFileModel
  const scriptPath = modelPaths.pipelineScript

  const content = `# OpenHarmony 调测闭环流水线

当用户要求「跑一遍完整闭环 / 修改-调试-测试闭环 / 从测试报告到回归验证」时使用本 skill。
目标：把一份测试报告或一个问题，走完 分诊 → 修复 → MR → CI → OTA → 回归 的完整闭环，并留下可审计的流水线记录。

## 模块化原则

- 每个阶段独立加载对应模块 skill（用 skill 工具按名加载），阶段之间只通过流水线状态文件传递产物；
- 用户只要求其中一步时，只执行对应阶段，不要展开整个闭环（例如「提交这个 MR」只走 mr 阶段）；
- **闭环授权语义**：用户说「走闭环 / 跑完整闭环 / 走自动回归 / 按闭环插件处理」即视为对
  fix → MR → CI → OTA → 回归**整条链路的一次性授权**，包含推分支、创建 MR、门禁构建、刷机（write_updater + reboot updater）
  与设备回归。同一目标下**不要再逐阶段反问「要不要提交 MR」「人工刷还是自动 OTA」**——这些问题的答案就是「按闭环做」。
  只有以下情况才停下确认：改动范围扩大（要动原 MR 之外的路径）、换产品/换芯片/换设备、不可逆破坏性操作
  （擦机、格式化用户数据、动生产设备）、或缺**硬件事实**（无设备、无 profile 且无法从仓库/接口推导）。
  缺 phase-3 profile 属于可自行推导项：按 openharmony-ci-orchestrator skill 的「首次接入某芯片」小节补齐后继续；
- 只要求观察/评估（例如「先看看报告」「先分诊」）时，只做只读检查，不推分支、不建 MR；
- **CI 阶段没有"触发"动作**：门禁构建由平台（GitLab → Jenkins）自动完成，本流水线只做只读观察与认领。

## 流水线状态

- 状态文件: ${stateFile}（可用 /pipeline status 命令查询）
- 状态脚本: ${scriptPath}
- 运行日志: ~/.dsh/pipeline-runs/<日期>-<报告名>.md（每个阶段结束后把该阶段细节追加写入：报告路径、失败表、证据文件与关键日志行、根因分析、修复决策；供后续优化插件复盘）
- 开始闭环前重置: python3 ${scriptPath} reset --file ${stateFile}
- 每阶段结束写状态: python3 ${scriptPath} set <stage> '{json 产物}' --file ${stateFile}
- 每阶段结束记 token 用量: python3 ${scriptPath} tokens <stage> --file ${stateFile}
- 阶段内关键事件: python3 ${scriptPath} note <stage> '<说明>' --file ${stateFile}

## 规则（硬性，优先级高于各阶段默认做法）

1. **测试用例/测试包侧的问题，不得靠修改测试用例来通过，必须撰写豁免证据**。
   - 适用判定：分诊结论为「非产品、非框架缺陷」，即失败由用例逻辑/断言强度、
     测试夹具与资源、测试包（HAP/字节码 abc 版本/SDK 与分支工具链/签名）或测试环境
     （设备能力、显示、权限、镜像版本不匹配）导致时，均属本规则范围。
   - 禁止动作：修改用例源码或辅助代码、删除/放宽断言、跳过或禁用用例、
     改测试包常量来迁就环境——这些一律不得作为「让测试变绿」的手段。
   - 必须动作：转「豁免」路径产出豁免证据：失败 case 清单（模块#用例）、失败原因
     （含可复核的日志/崩溃/版本证据）、申请豁免理由、证据附件路径；草稿用 skill
     \`openharmony-waiver-draft\` 产出（缺测评编号或账号密码时按该 skill 停止并说明，
     不得自行填写）。同时把结论写入运行日志与流水线状态（stage=waiver）。
   - 例外：仅当用户明确要求「修改测试用例」并接受该改动为本地 XTS workaround 时，
     才可动用例源码，且必须在运行日志里标注为 workaround 而非产品修复。

2. 只有根因确实落在产品/框架/服务/驱动侧时，才进入 fix 阶段改代码，并继续走 MR/CI/OTA/回归闭环。

## 九阶段状态机（smoke 为可选阶段）

阶段顺序: report → triage → 之后分两条腿（按规则 1 二选一）：

- **fix 腿**（根因在产品/框架侧）: fix → **smoke（可选）** → mr → ci → ota → regression → done
- **waiver 腿**（根因在测试侧）: waiver → done（豁免资料齐备即收口；平台提交归 skill
  \`openharmony-waiver-draft\` / \`ohos-xts-auto-reporter\`）

smoke 是**可选**阶段：没有冒烟设备（例如纯 RK3568 改动只有 CI 设备）时可跳过，它也不替代
regression。一旦登记，就必须带 \`smokeEvidence\`，并成为 MR 描述 \`构建产品:\` 行与 ci 阶段
\`--expected-device\` 的来源——这是「CI 构建的产品与冒烟设备同产品」的唯一数据通路。

阶段契约（顺序、分支、每阶段必需产物、允许的回退、done 判据）由
\`python3 scripts/pipeline_state.py describe\` 输出。**本正文与操作手册都从它派生**：
改契约只改脚本，不要只改文档。

1. **report（测试报告输入）**: 确认测试报告目录 / 问题描述，必要时询问缺失信息。
   记录产物 reportDir。

2. **triage（测试分诊）**: 加载 skill \`openharmony-test-report-triage\`，按其流程建立失败表、
   定位测试源码、提取 hilog 证据、分类根因（产品能力/HDF 配置/框架行为/断言容差/环境/挂起/崩溃）、
   核查上游（gitcode.com/openharmony）是否已有修复，给出修复优先级建议。
   分诊结论必须明确「产品侧 or 测试侧」：测试侧按规则 1 转 waiver 路径，不进入 fix。
   记录产物（**字段名固定，回归阶段按此消费**）：
   - \`failedModules\`：失败测试项清单，取 **xdevice 模块名**（报告 \`result/<X>.xml\` 的 \`<X>\`，
     等价于运行器 \`testcases/<X>.json\`；**不是** \`<testsuite name>\` 里的测试类名）；
   - \`failedCases\`：\`["<模块名>#<用例名>", ...]\` 清单（**不是数量**）；
   - \`modules\`：\`{模块名: {tests, failed, cases}}\` 供报告与复跑使用。
   OTA 成功后回归阶段用这三项在设备上重跑（见 skill \`openharmony-ci-orchestrator\` 的
   \`xts-rerun\`）。\`pipeline_state.py set triage\` 会校验形状，写错当场报错。

3. **fix（按 Karpathy 规范修复，仅限产品/框架侧根因）**: 进入本阶段前先执行规则 1 的判定：
   根因在测试用例/测试包/测试环境侧时，改走 waiver 阶段，不得修改用例源码。
   产品/框架侧修复加载 skill \`karpathy-guidelines\`，遵守：
   思考先行（先说假设与方案再动手）、简单优先（最小代码）、外科手术式改动（只改必须改的）、
   目标驱动（每处修复都有可验证的判据）。修复后先跑最小验证（编译 / 单测 / 对应测试模块）。
   记录产物 fixSummary 与涉及文件列表。

3b. **waiver（豁免材料，规则 1 的落点）**: 对判定为测试侧的问题逐项产出豁免资料
   （失败 case 清单 + 失败原因 + 证据链 + 申请理由），布局按操作手册第六节「豁免资料规范」
   （R1–R8：一个模块的一个 Testsuite = 一份 txt + 一份 zip + 一条平台申请），
   用 \`python3 scripts/verify_waiver_layout.py --exemption-dir <目录>\` 自检到 0 问题；
   并**强制**产出模块级 \`<模块>-豁免说明.docx\`（逐条日志、根因、代码截图、定性、豁免理由、
   举证对应关系；见操作手册 §6.7，用 ohos-xts-auto-reporter/scripts/waiver_docx.py 生成）。草稿用 skill
   \`openharmony-waiver-draft\`。完成后写状态：\`set waiver '{"waiverRecords": [...]}'\`，
   每项形如 \`{"txt": "<套件>.txt", "zip": "<套件>-豁免材料.zip", "records": "<申请记录>", "cases": <覆盖用例数>}\`。
   waiver 腿到此即可 \`set done\`，不必再走 mr/ci/ota/regression。

3c. **smoke（可选，提交前冒烟 + 产品登记）**: 在**冒烟设备**上验证本次改动，并把「设备 → 产品」
   结论落成状态。步骤：
   - 取设备事实与产品：\`python3 skills/openharmony-ci-orchestrator/scripts/device_facts.py
     --serial <sn> --repo-dir <源码树>\`，输出里 \`product\` 就是门禁要构建的 \`DEVICE\`
     （例：\`a537_medical_edp_1920x1080\`）；多候选时用 \`--product\` 显式指定，脚本不猜。
   - 冒烟本身按 \`openharmony-ota-upgrade\`（自编包）或门禁包的既有流程做：关键功能/复现路径
     通过即为 PASS；失败就回 fix，不要带着失败结论去建 MR。
   - 登记：\`python3 scripts/pipeline_state.py set smoke '{"smokeEvidence": {"serial": "<sn>",
     "product": "<cpu>_<variant>", "verdict": "PASS", "evidence": ["<关键证据>"]}}'\`。
   - 后续 mr 阶段用 \`--from-state ~/.dsh/pipeline-state.json\` 自动写出三行纪要；ci 阶段用同一
     \`product\` 做 \`--expected-device\`。**产品口径不一致时会 blocked，不会拿别的产品顶上。**

4. **mr（MR 提交与六维审查）**: 加载 skill \`glab-mr-submit\`，用其
   \`create_glab_mr.py\` 生成合规标题（[动作] [芯片] [XTS] 说明）、标签与标准记录，
   先 --dry-run 审查再执行；创建后按六维（安全/质量/缺陷/竞态/测试稳定性/可维护性）
   并行 subagent 审查，确认的 P0-P2 自动修复并在原 MR 上追加提交，再复审一次。
   记录产物 mrIid、mrUrl、sourceBranch。

5. **ci（平台 CI 观察与认领，不触发构建）**: 加载 skill \`openharmony-ci-orchestrator\`。
   MR 提交后 GitLab 平台**自带 CI** 会自动跑门禁（\`openharmony-mr-gate\` → Jenkins
   \`OpenHarmony-V6.1-MR-Gate\` → \`OpenHarmony-V6.1-MR-<芯片>\`），所以这一步**只读观察**：
   先用 \`ci_orchestrator.py observe --mr-iid --source-sha --target-branch --repo-dir
   --phase3-profile <受信任 profile> --expected-device <smoke 登记的产品>
   --agent-sandbox danger-full-access\` 登记（profile 决定认领哪个芯片作业，\`--expected-device\`
   决定**这轮只接受哪个产品**：门禁若构建了别的产品，认领直接 blocked，不下载、不 OTA），
   再用 \`reconcile\` 推进；流水线成功后按
   \`MR_IID/SOURCE_SHA/TARGET_BRANCH\` 逐项核对并认领那次芯片构建——**绝不重新构建、
   绝不自己触发 Jenkins**。认领成功后由 phase-3 systemd 单元交接（受信任 profile 执行
   包下载/预检/OTA/回归）。
   记录产物 pipelineId、pipelineStatus、gateBuildUrl、jenkinsBuildNumber、otaPackage。

6. **ota（OTA 升级到设备）**: 构建产物可用后加载 skill \`openharmony-ota-upgrade\`，
   执行 ota_preflight.sh 包预检 → hdc list targets 确认唯一设备 → 设备预检
   （版本 / /data 容量 / write_updater）→ 传输并比对大小 → write_updater updater →
   reboot updater → 等待回连 → 验证 bootevent.boot.completed 与目标版本。
   记录产物 otaPackage、otaSerial、otaResult。

7. **regression（回归验证）**: 在升级后的设备上重新执行 triage 阶段失败对应的测试集
   （或由 CI 编排的 phase-3 回归 profile 驱动），把结果与失败表逐条对比。
   记录产物 regressionResult（通过数 / 失败数 / 残留项）。

8. **done / 回到 fix**: 满足 done 判据之一才能 \`set done\`——
   回归结论判为通过（\`status: PASS\`，或 \`failed: 0 且 total > 0\`，或只能跑 smoke 时
   \`{"status": "INCONCLUSIVE", "smokeOnly": true}\` 明示降级），**或** waiver 腿的
   waiverRecords 齐备。走过 MR 的轮次必须有通过的回归——回归没通过不能宣布闭环。
   回归通过 → 汇总闭环记录（MR 链接、构建号、OTA 摘要、回归结论）向用户报告；
   回归失败 → 回到 fix 阶段，按 Karpathy 规范继续修复，走 glab-mr-submit 的 same-MR
   修复流程在原 MR 上追加提交，重新触发 ci → ota → regression。

## 纪律

- 状态文件是唯一事实来源：每个阶段结束必须写状态（set）+ 记 token（tokens），否则视为该阶段未完成；
- 每个阶段结束把流程细节追加进运行日志（~/.dsh/pipeline-runs/<日期>-<报告名>.md），包括证据文件路径与关键日志行；
- 每完成一个阶段用一句话汇报进度与下一步；**在闭环授权范围内直接继续下一阶段，不等确认**；
- 设备操作前必须 hdc list targets 确认唯一目标，禁止对未确认设备操作；
- 一次回复内不要连着跨多个阶段（先落地、报告、再进入下一阶段），但**不必停下来等人点头**；
- 被卡住时先自己取证（日志/接口/源码/设备参数）再下结论，不要把自己的误判（例如目标版本号写错）当成「等用户确认」。
`

  return {
    name: LOOP_SKILL_NAME,
    description: 'OpenHarmony 修改-调试-测试闭环：分诊→修复→可选冒烟→MR→CI→OTA→回归 九阶段状态机，任意阶段可单独进入',
    whenToUse: '用户要求跑完整闭环、修改-调试-测试流程、或从测试报告一路走到回归验证',
    content,
    source: 'bundled',
  }
}

export function registerLoopSkill(ctx: Context, config: Config): void {
  ctx.skills.register(buildLoopSkill(config))
  ctx.logger.info(`openharmony-debug-test-pipeline: 已注册编排 skill ${LOOP_SKILL_NAME}`)
}
