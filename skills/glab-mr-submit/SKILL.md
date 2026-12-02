---
name: glab-mr-submit
description: 用 glab 为本地 git 改动创建、审查、修复并更新合规的 GitLab 合并请求，包括结构化的 OpenHarmony 动作/芯片/XTS 标题、自动标签与非阻塞里程碑匹配、标准化的 XTS/DCTS/测试报告 Markdown 记录、自动测试结果截图上传、v6.1.0.31 发布稀疏 worktree 隔离（wt）、精确文件暂存、创建后六维 Subagent 审查、同 MR 修复更新、worktree 安全检查、推送与创建后 MR 验证。当 agent 被要求提交或准备 MR、对照目标分支审查既有 MR 或当前分支、推送修复分支、附加测试证据、修复审查发现或执行公司 MR 流程时使用。
---

# glab MR 提交

## 用途

用本 skill 把确认的本地修复转成合规的 GitLab MR。执行时优先使用随附脚本，因为它会校验 commit/MR 格式、分支命名、持久 GitLab 认证、worktree/index 完整性、精确文件暂存、截图上传、`glab` 参数与最终远端 MR 内容。每个真实 MR 创建并验证后，继续执行下方的创建后六维审查循环；`--dry-run` 永远不跑该循环。

执行真实 commit、push 或 MR 创建前，先列出要提交的文件与生成的 commit 标题/正文。绝不使用 `git add .`。提交后不要登出 GitLab。

## 标题与 Commit 格式

每个 MR 标题使用按此顺序的空格分隔方括号字段：

```text
[动作] [芯片] [XTS] <说明>
```

动作从 `修改`、`优化`、`升级`、`新增`、`修复`、`同步`、`回退`、`重构`、`适配`、`迁移`、`移除` 中选一个。芯片字段可选，只能是 `[RK3568]` 或 `[A333/A537]`，两者不可同时出现。公共改动省略芯片字段。XTS/HATS/ACTS/DCTS 或 `test/xts` 改动加 `[XTS]`。不要使用旧式紧凑形式 `[修改][XTS]`。

示例：

```text
[修改] [RK3568] 修改 RK3568 EDP 屏幕系统调光失效问题
[修改] [A333/A537] 同步全志开源鸿蒙v0.9版本GPU库与HWC
[修改] [XTS] 修改 validator PlayerVideo、CapiDrag 测试通过状态异常问题
[优化] [RK3568] 优化 DNAKE 侧启动时序
```

跨双芯片的公共改动保持标题无芯片字段，需要时用重复的 `--label` 选项附加芯片标签。

使用这个普通修复正文格式：

```text
[修改] 修改 <问题对象> <问题现象>问题

具体:
    修改<失败原因或报错现象> 的问题
```

推荐的非测试正文写法（标题短、正文 3 行；脚本最多允许 4 行 / 200 字）：

```text
[修复] [A333/A537] updater 600x1024 竖屏显示方向错误

具体:
    600x1024 面板仍按 1024x600 横屏排版，界面整体侧转 90 度。
    复用 1024x600 页面，600x1024 profile 增加 rotation:270，启用 UiRotation 帧缓冲逆时针旋转。
    已验证：updater 重编链接通过；上板显示待验证。
```

XTS/HATS/ACTS/DCTS/测试报告相关修复使用同样的标题语法：

```text
[修改] [XTS] 修改 <测试模块或用例名> <修改内容或失败现象>问题

具体:
    修改<测试失败原因、环境差异或报错现象> 的问题
```

规则：

- 使用上述动作/芯片/XTS 标题语法；随附脚本拒绝未知动作、重复芯片字段、紧凑方括号字段与缺失摘要。
- 路径、标题或上下文提到 XTS、HATS、ACTS、DCTS、测试报告分诊或 `test/xts` 下的测试模块时，一律加 `[XTS]`。
- 脚本从标题推导项目标签：芯片字段加对应芯片标签，`[XTS]` 加 `XTS`，无芯片标题加 `通用框架层修改`。附加标签（如跨芯片范围或项目特定标签）用重复的 `--label` 选项。
- 脚本在创建 MR 前对项目校验每个推导/显式标签。
- 第一行 commit 内容原样作为 MR 标题。
- commit 正文必须包含 `具体:`。`具体:` 后的文字要解释原因或观察到的失败，不能只说改了哪些文件。
- **正文精简（硬规则，脚本强制）**：非测试 MR 的 `具体:` 最多 **4 行 / 200 字**，推荐写 3 行，只写三段——现象或原因 1 行、改动 1 行、验证 1 行（没真跑过就不写）。超限由 `--max-body-lines`/`--max-body-chars` 直接报错。
- **禁止写进 commit/MR 的内容**：文件清单、源码调用链长段、风险罗列、未解问题、性能对比表。这些放对话、知识库或 MR 评论里。非测试 MR 出现 `## 问题分析:`/`## 测试环境:` 等标准记录小节会被脚本拒绝。
- **标题说明 ≤30 字**（`--max-title-chars`）：只写一个短现象或一个动作，不要把「现象+原因+影响」都塞进标题。
- 写正文前先跑 `/ponytail-review`，只取它「这次改动做了什么」的前 1–2 句压缩成正文；把该段存成文件用 `--from-review PATH` 传入，脚本会回显并校验提取结果。
- commit 正文原样作为 MR 描述。不要用 `glab mr create --fill`。
- 测试相关 MR 与任何使用 `--screenshot` 的 MR，使用 [references/mr-description-template.md](references/mr-description-template.md) 中要求的 Markdown 记录格式。每个必需小节都是以 `:` 结尾的二级标题。
- 测试命令放在围栏 `bash` 代码块中。命令或证据不要用四个空格缩进。
- 包含 `## 测试结果截图:` 小节，放一个或多个 Markdown 图片。优先 `--screenshot PATH`，脚本会上传本地证据并插入返回的 `/uploads/...` 链接。
- 把每个 HATS/ACTS/DCTS 可执行体或测试 MODULE 视为独立提交单元。其直接测试修正单独一个 commit 与 MR；不要把多个模块名、改动测试文件或它们的通过证据合并进一个 MR。
- 当一个不可避免的改动属于共享测试夹具而非单一 MODULE 时，单独提交一个以共享夹具为标题的 MR。不要与直接模块修复混在一起。在该 MR 中独立校验并记录每个受影响的 MODULE。

### 验证设备与构建产品（MR 纪要三行）

门禁要「构建的产品 = 冒烟/回归设备的产品」时，MR 描述末尾必须带这三行（缺省不写，保持向后兼容）：

```text
冒烟设备: 150100424a4e4234520765692807890d
CI 回归设备: 150100424a4e4234520765692807890d
构建产品: a537_medical_edp_1920x1080
```

- 由脚本生成，不手写：`--smoke-device <serial>`、`--regression-device <serial>`（缺省取冒烟设备）、
  `--build-product <cpu>_<variant>`（可重复，最多 2 个）；有闭环状态文件时用
  `--from-state ~/.dsh/pipeline-state.json` 从 `artifacts.smokeEvidence` 自动取值。
- **`构建产品:` 是门禁的输入**：GitLab 把它注入 `CI_MERGE_REQUEST_DESCRIPTION`，Runner 的
  `bridge.py` 解析后作为 `REQUESTED_DEVICES` 传给 `OpenHarmony-V6.1-MR-Gate`，决定构建哪个 `DEVICE`。
  值必须是 `<cpu>_<variant>` 且是 MR 源码树里真实存在的 configs 目录，写错门禁直接失败。
- 产品值用 `device_facts.py --serial <sn> --repo-dir <源码树>` 推出来，不要凭记忆写。
- 这三行**不占** `具体:` 的 4 行/200 字额度（脚本会先剥离再校验），所以正文仍按三段写。
- 非测试 MR 已有这三行时，脚本保留；显式参数覆盖描述里的旧值。

### 标签与里程碑

`create_glab_mr.py` 把解析后的标签传给 `glab mr create --label`。可选的 `--milestone` 接受生效中的里程碑标题、全局 ID 或 IID。未提供时，脚本先用生成的源分支、再用标题/正文，与生效中的里程碑版本（如 `V1.2.0`）匹配；`v1.2.x` 可能匹配唯一的 `V1.2.*` 里程碑。无匹配、有歧义或冲突时保持里程碑未设置，不阻塞提交。仅当项目明确要求缺失匹配即失败时，才设置 `MILESTONE_REQUIRED=true`。

### 单 commit 原则

一个 MR 原则上只包含一个 commit（一次提交即完整修复）。规则：

- 非必要不拆分 commit：不要为了"记录过程"提交多个 commit（例如"初始修复 → 审查修复 → 兜底加固"）。过程信息写进 commit 正文与 MR 描述即可。
- 创建 MR 时即交付完整的单 commit（`--files` 一次提交全部改动）。
- 创建后的审查修复：**优先 `git commit --amend`** 或对未合入的源分支执行 squash（`git reset --soft <base>` 后重新提交），再 `--force-with-lease` 推送；只有修复轮已完成且 MR 已评估为合入前状态时，才接受少量（≤2）补充 commit，但最终合并前应压平。
- 分支历史被改写（force push）只允许用于**无人合入/无其他协作者依赖的源分支**，且必须 `--force-with-lease`；收尾用 GitLab API 验证 `commits` 数量为 1 且变更路径与请求一致。
- 例外：真正语义独立的共享夹具 MR 不合并（见上文"共享测试夹具"节）——那是另一个 MR，不是同一 MR 的多个 commit。

## 分支与 MR 默认值

从 `assets/defaults.env` 加载默认值：

- Remote: `origin`
- Base 版本: `v6.1.0.31`
- 目标分支: `v6.1.0.31_release`
- 必需的 worktree 基准 ref: `origin/v6.1.0.31_release`
- 迭代版本: `auto`
- 迭代兜底: `v1.1.x`
- MR 指派人: `@cx`
- GitLab 主机: `192.168.11.238`
- GitLab API 协议: `http`
- Git 协议: `ssh`
- 里程碑匹配: `branch_then_message`，默认非阻塞

分支格式：

```text
<iteration-version>/v6.1.0.31_<problem-name>
```

迭代为 `auto` 时，从匹配 `v*/v6.1.0.31_*` 的远端分支推断最高语义版本并取下一个补丁版本，例如 `v1.1.3` -> `v1.1.4`。推断失败时使用 `defaults.env` 中的兜底值。

`<problem-name>` 由脚本从 commit 标题推导：移除所有结构化动作/芯片/XTS 字段、摘要中重复出现的开头动作词与结尾的 `问题`，再把剩余文本转成安全的分支后缀。

**分支名一律英文（硬性要求，用户规定）**：源分支名只允许 `[0-9A-Za-z._/-]`，**禁止中文/非 ASCII 字符**——中文分支名不进入 CI。
中文摘要（例如以 `...用例失败` 结尾）无法推导出英文后缀时，用 `--branch` 显式给出英文分支名，
例如 `v1.4.x/v6.1.0.35_ActsToolChainTest_libc_test_failed`；`create_glab_mr.py` 会在推导失败或用例
含非 ASCII 字符时直接报错，不会创建中文分支。
若历史 MR 的源分支已是中文名，纠正方式：在**同一 commit** 上新建英文分支并推送 → 用英文分支新建 MR
→ 关闭/删除旧 MR（删源分支会自动关闭旧 MR；若旧分支上仍有 CI 构建在跑，先等它结束再删分支，
或用 `PUT /merge_requests/<iid>` 的 `state_event=close` 显式关闭旧 MR）→ 如需 CI，用英文分支与同一 SHA 重新触发。

## 应用子仓更新：必须同步主仓预编译 HAP

当 MR 改的是**应用子仓指针**（如 `applications/standard/systemui`），而该应用在镜像里以**预编译 HAP** 交付时，
子仓指针与预编译 HAP 必须在**同一个主仓 commit/MR** 里更新；只改子仓指针会导致镜像仍装旧 HAP（源码修复不生效）。

判定（两条同时成立）：

- 主仓存在 `applications/standard/<app>` 子仓，且 diff 中该路径只有 gitlink 变化；
- `applications/standard/hap/BUILD.gn` 里有对应的 `ohos_prebuilt_etc("<x>_hap")`，其 `source` 指向
  `applications/standard/hap/*.hap`（例：`navigationBar_hap` → `SystemUI-NavigationBar.hap`）。

操作：

1. 用子仓 MR 的 **head commit** 构建 release 口味 HAP（与既有预编译包同口味：`buildMode=release`、`debug=false`、
   无 `sourceMaps`；不要提交 debug 包）。可用仓库内脚本：
   `python3 automation/hap_build.py build --project applications/standard/<app> --module <m>@<t> \
     --hvigor-arg=-p --hvigor-arg=debuggable=false --hvigor-arg=-p --hvigor-arg=hvigor-obfuscation=false`
2. `hap-sign-tool verify-app` 验签通过后，用产物覆盖主仓 `applications/standard/hap/<对应的>.hap`
   （文件名以 `BUILD.gn` 的 `source=` 为准），与子仓指针放同一 commit。
3. HAP 在 Git LFS 中：提交的是指针，push 前 LFS 对象必须上传成功。`git push` 会走 LFS pre-push；
   若 LFS HTTP 端点无凭据，可先用 GitLab LFS batch API（`POST .../info/lfs/objects/batch`，Basic 认证用
   GitLab 用户名 + token）上传对象，再 `GIT_LFS_SKIP_PUSH=1 git push --force-with-lease`；
   事后用 download batch 复核 oid/sha256 可拉取。
4. 收尾用 `GET /projects/<id>/merge_requests/<iid>/changes` 核对**两处变更都在**：
   `applications/standard/hap/<...>.hap` 的 LFS 指针（oid/size 变化）与 `applications/standard/<app>` 的 Subproject commit。
5. 目标 HAP 名以 `grep -n "<x>_hap" applications/standard/hap/BUILD.gn` 为准；MR 描述写明
   “同步子仓 <sha> + 更新预编译 HAP（release/已签名）”。参考示例：主仓 MR !239（systemui 导航栏触摸修复）。

## 发布 Worktree 规则（硬规则：先建稀疏 worktree）

从基于 `origin/v6.1.0.31_release` 的**新建稀疏 worktree** 提交。不要直接从长期存在的产品、modem、
功能或脏集成分支提交，也不要在主树 `/home/cx/os/6.1` 里直接改。

用 `wt` 建树（已安装 `/home/cx/.local/bin/wt`，源 `automation/wt-worktree.sh`）：

```bash
wt new <iid> <slug> --dirs <模块1,模块2>      # 或 --patch /tmp/fix.patch --depth 3
cd /home/cx/os/worktrees/mr-<iid>-<slug>
git apply /tmp/fix.patch                      # 需要时
wt ls                                         # 验收：index 应为个位数 MB
```

- 预估目录不确定时先用最可能的 2–3 个模块建树，后续 `wt add-dirs` 扩展；**不要**用
  `git sparse-checkout disable` 展开全树。
- 修复在另一个 worktree 开发时：先 `git diff -- path/one path/two > /tmp/fix.patch`，再
  `wt new <iid> <slug> --patch /tmp/fix.patch`（`wt` 自动把补丁涉及目录加进 cone）。
- 辅助脚本在创建最终源分支、commit、push 或 MR 前，仍验证 `origin/v6.1.0.31_release` 是当前
  `HEAD` 的祖先；校验失败时新建发布 worktree 并只在那里应用选中的补丁。
- `index-only worktree` 仅作 `wt` 不可用时的兜底（大仓库、完整检出不现实时）：

```bash
git worktree add --no-checkout /home/cx/os/worktrees/<slug> origin/v6.1.0.31_release
git -C /home/cx/os/worktrees/<slug> read-tree HEAD
git -C /home/cx/os/worktrees/<slug> ls-files -z | git -C /home/cx/os/worktrees/<slug> update-index --skip-worktree -z --stdin
git -C /home/cx/os/worktrees/<slug> update-index --no-skip-worktree -- path/one path/two
git -C /home/cx/os/worktrees/<slug> checkout HEAD -- path/one path/two
```

运行提交脚本前，`git status --porcelain` 必须只包含选中的文件。脚本拒绝空 index、意外删除或 `--files` 之外的已暂存路径。

## 推荐执行流程

标题推导的标签是自动的。下面的 `--label` 用于附加标签（可选），`--milestone` 是显式覆盖（可选）；省略它则使用非阻塞的分支-再-消息匹配器。

正文先跑 `/ponytail-review`，只取「这次改动做了什么」的 1–2 句作为 `具体:`；冗长的根因、证据、文件清单不要写进 commit（脚本默认限制非测试 MR 4 行/200 字、测试类 MR 25 行/2000 字，可用 `--max-body-lines`/`--max-body-chars`/`--max-test-body-lines`/`--max-test-body-chars` 覆盖）。

1. 检查 `git status --short`，只识别属于该 MR 的文件。
2. 用 `wt new <iid> <slug> --dirs <模块...>`（或 `--patch`）建稀疏发布 worktree，只在那里应用选中的补丁；`wt ls` 确认 index 为个位数 MB。
3. 把 commit 消息写入临时文件，例如 `/tmp/mr_message.txt`。
4. 先 dry-run 脚本：

```bash
python3 {{SKILLS_DIR}}/glab-mr-submit/scripts/create_glab_mr.py \
  --repo /home/cx/os/worktrees/<slug> \
  --message-file /tmp/mr_message.txt \
  --files path/one path/two \
  --screenshot /tmp/test-result.png \
  --base-ref origin/v6.1.0.31_release \
  --target-branch v6.1.0.31_release \
  --assignee cx \
  --label 应用修复 \
  --milestone '开源鸿蒙V6.1 DNAKE V1.2.0 release版本' \
  --hostname 192.168.11.238 \
  --dry-run
```

5. 审查生成的分支、MR 标题、标准化 MR 描述、截图上传计划、指派人与精确暂存文件清单。Dry-run 绝不上传、提交、推送或创建 MR。
6. 用户要求提交 MR（或已说「走闭环／走自动回归」——闭环授权覆盖创建 MR、推分支与后续 OTA）后真实执行：

```bash
python3 {{SKILLS_DIR}}/glab-mr-submit/scripts/create_glab_mr.py \
  --repo /home/cx/os/worktrees/<slug> \
  --message-file /tmp/mr_message.txt \
  --files path/one path/two \
  --screenshot /tmp/test-result.png \
  --base-ref origin/v6.1.0.31_release \
  --target-branch v6.1.0.31_release \
  --assignee cx \
  --label 应用修复 \
  --milestone '开源鸿蒙V6.1 DNAKE V1.2.0 release版本' \
  --hostname 192.168.11.238
```

脚本把每个截图上传到 `projects/<encoded-project-path>/uploads`，把返回的 Markdown 图片追加到截图小节，并用结果正文同时作为 commit 与 MR 的正文。创建后通过 GitLab API 验证标题语法、标签、里程碑、目标分支、描述、截图链接与精确变更路径。真实创建成功后，保留仓库路径与源分支，继续创建后审查循环。

## 创建后六维审查

开始该阶段前阅读 [references/mr-review.md](references/mr-review.md)。本 skill 创建的每个真实 MR 与显式请求审查的既有 MR 都会执行该阶段。dry-run 不执行，且它不发布评论也不修改 MR 描述。

### 解析审查上下文

1. 从已验证的脚本输出解析创建的 MR URL 与 IID。对既有 MR，使用提供的 URL 或 IID。
2. 通过 GitLab API 查询 MR，以其当前的 `diff_refs.base_sha`、`diff_refs.head_sha`/`sha`、`source_branch`、`target_branch` 为审查权威。不要假定当前检出或同名本地分支就是 MR 源。
3. 查询 `/changes` 捕获精确的原始变更路径。修复轮与复审轮开始时刷新 MR 元数据与变更路径。
4. 只审查 `base_sha...head_sha`，每个 Subagent prompt 都要包含仓库绝对路径、MR 身份、分支名与精确 diff 文件清单。保持所有 Subagent 只读：不编辑、不提交、不推送、不发 MR 评论、不改无关 worktree。

### 运行并聚合审查者

**优先方式（插件工具）**：调用 `mr_review_six` 工具执行六维并行审查，传参 `repoDir`、`baseSha`、`headSha`、`changedPaths`（可选）、`sourceBranch`/`targetBranch`、`mrIid`（可选）。工具内部自动完成：
- **子代理模型自动分级**：按审查类别分级（security/bug/race 等复杂类不降级，maintainability 简单类降一档；父代理已是档位表最低档时全部子代理同档；下限不低于档位表最低档，默认 = deepseek-v4-flash）。档位表可通过插件配置 `reviewLadder` 调整；
- 并行创建六个只读审查子代理（prompt 内联类别边界与发现契约）；
- 失败类别自动用上一档模型重试一次（质量护栏）；重试仍失败则标记该维度不完整。

**工具不可用时的回退方式**：并行生成六个独立的只读审查 Subagent，每个类别一个：安全、代码质量、缺陷、竞态、测试稳定性、可维护性。使用参考文档中的公共上下文与类别专属 prompt；子代理模型按上述分级规则选择（复杂类与父代理同模型，maintainability 可用低一档模型）。

统一聚合规则（两种方式共用）：
1. 等待六个终态结果全部返回。某 agent 报错、超时或触达模型容量时，用上一档模型重试该类别一次。重试仍失败则标记审查不完整，不要自动修复或声称审查干净。
2. 要求每个发现都包含类别、严重级、置信度、绝对文件路径、行号、触发条件、证据、影响与建议。干净的类别要求显式 `no findings` 结果。
3. 对同根因发现去重。保留最高合理严重级，保留跨类别标签，把推测性发现降级而非当作确认缺陷。
4. 报告顺序：先按严重级排列发现，然后干净类别、测试状态、不完整维度与残余风险。报告只留在对话中。

### 修复并更新既有 MR

1. 只自动修复已确认、可复现的 P0-P2 发现。不要自动实现 P3 发现或主观风格建议。
2. 主 Agent 在既有源码 worktree 与分支中做编辑；审查 Subagent 从不编辑。编辑前重新确认 worktree 干净，且每个拟改文件都在原始 MR 路径集内。
3. 修复需要新文件或原始 MR 之外的任何路径时，停下并报告范围扩大，而不是悄悄扩大 MR。
4. 修复后运行 `git diff --check` 与最窄的相关构建/测试命令。用 `git add -- <files>` 精确暂存路径，用结构化标题格式创建跟进 commit，并推送既有源分支。绝不创建第二个 MR 或使用 `git add .`。
5. 保留原始 MR 描述，不添加自动 MR 评论。跟进 commit 可以描述确认的审查发现与测试证据。

### 只复审一次

修复推送后，刷新 MR 元数据，对最新 MR diff 再跑全部六个审查者。这是一次完整复审，不是无界循环。复审不完整或仍报告确认的 P0-P2 发现时，在最新推送后保持 MR 不变，报告未解决项与需要的人工跟进。干净时，报告更新后的 MR SHA、修复 commit、测试与六个干净维度。

## 持久认证

在本机配置一次内部 GitLab 主机。优先系统 keyring；仅当 keyring 不可用时回退 glab 本地配置：

```bash
glab auth login \
  --hostname 192.168.11.238 \
  --api-host 192.168.11.238 \
  --api-protocol http \
  --git-protocol ssh \
  --use-keyring
```

token 必须通过 glab 的提示或标准输入输入，绝不写进本 skill、仓库、commit 消息、MR 描述或命令输出。脚本在提交前运行 `glab auth status --hostname 192.168.11.238`，认证缺失时以可操作的错误停止。它不会吊销或登出持久凭据。

## 标准记录

写测试相关消息或任何包含截图的 MR 前，阅读 [references/mr-description-template.md](references/mr-description-template.md)。标准顺序：

~~~markdown
## 具体:

## 问题分析:

## 修改内容:

## 测试环境:

## 测试命令:

```bash
command
```

## 测试结果:

## 测试结果截图:
~~~

标准记录**只用于测试相关 MR**（标题含 `[XTS]`、改动 `test/xts` 下模块）或显式使用 `--screenshot` 的 MR。无测试证据的普通改动只写 4 行以内（推荐 3 行）的 `具体:`；不要为了“看起来完整”堆 `## 问题分析:`/`## 修改内容:` 等小节——非测试 MR 出现这些小节会被 `create_glab_mr.py` 拒绝。测试类 MR 每节不超过 2 行、整篇不超过 25 行（脚本以 25 行/2000 字校验），命令放围栏 `bash` 代码块。

**截图链接规范**：消息正文的"测试结果截图"小节**不要手写任何本地路径图片行**（如 `![..](/tmp/x.png)`、`![..](D:\...)`）——`create_glab_mr.py --screenshot PATH` 成功上传后会把 `/uploads/...` 链接追加到该小节；手写的本地路径会被原样保留为 broken image。上传完成后用 GitLab API 校验描述中截图小节只含 `/uploads/` 链接（且 HTTP 200 可访问），并复查 `![...](/tmp/...)` 不残留。

## 安全检查

出现以下情况停下并询问用户：

- 当前目录不在 `worktrees/mr-*`，或 `wt ls` 显示该树 index 不是个位数 MB（稀疏未生效）。
- 本地或远端找不到目标分支。
- 当前 worktree 不是基于 `origin/v6.1.0.31_release`。
- `192.168.11.238` 的 GitLab 认证缺失或无效。
- Git index 为空、不完整或包含意外 worktree 改动。
- 任何请求的文件不存在或没有改动。
- 工作树包含无关改动而用户没有明确选择文件。
- commit 消息校验失败。
- 标题不是受支持的 `[动作] [芯片] [XTS] <说明>` 形式，或测试相关标题省略 `[XTS]`。
- 推导或显式标签在目标 GitLab 项目中缺失，或显式芯片/XTS 标签与标题字段冲突。
- 测试相关或含截图的消息缺少必需标题、有非围栏命令或没有截图链接/路径。
- 已暂存路径或创建后 MR 改动与请求文件不完全一致。
- 生成的远端分支已存在且无法生成唯一后缀。
- 任一类别重试一次后六维审查仍不完整。
- 自动修复会修改原始 MR 变更集之外的路径。
- 审查发现是推测性的、仅 P3 或无法从精确 MR diff 复现。
- 无法完成修复后测试或一次性复审；报告 MR 未解决而不是声称成功。

生成的本地或远端分支已存在时，脚本自动追加 `_2`、`_3` 等后缀。
