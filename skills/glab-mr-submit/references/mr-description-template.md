# MR 描述模板

本模板用于 XTS、HATS、ACTS、DCTS、测试报告相关 MR，以及任何带人工测试证据或截图的 MR。第一行仍是 commit/MR 标题；下面的正文原样同时用于 commit 与 MR 描述。

~~~markdown
## 具体:

说明本次修改解决的具体失败现象、错误信息或行为问题。

## 问题分析:

说明复现条件、根因、时序/环境差异，以及为什么原实现会失败。

## 修改内容:

- 修改点 1
- 修改点 2

## 测试环境:

- DUT: `设备 ID` (`IP:port`)
- 对端或 DCTS 盒子: `设备 ID` (`IP:port`)
- 测试 HAP: `/path/to/test.hap`
- HAP SHA256: `sha256`

## 测试命令:

```bash
python3 -m xdevice run ...
```

## 测试结果:

- `TestModule`: `N/N` 通过，失败 `0`，错误 `0`，unavailable `0`
- 报告: `/path/to/summary_report.html`

## 测试结果截图:

<!-- 使用 --screenshot PATH 自动上传；不要把本机路径直接当作图片链接。 -->
~~~

## 普通非测试 MR 的验证块（可选）

没有测试截图、但要在 MR 纪要里说明验证环境时，在 `具体:` 之后空一行写这三行（脚本用
`--smoke-device` / `--regression-device` / `--build-product` / `--from-state` 生成）：

~~~markdown
[修复] [A333/A537] 修正 AIC8800 vendor 唤醒开关

具体:
    现象、改动、验证各一行。

冒烟设备: 150100424a4e4234520765692807890d
CI 回归设备: 150100424a4e4234520765692807890d
构建产品: a537_medical_edp_1920x1080
~~~

- `构建产品` 是门禁输入（决定构建哪个 `DEVICE`），必须与冒烟设备同产品。
- 三行不占「具体:」的行数/字数额度。
- 设备写 hdc serial，产品写 `<cpu>_<variant>`，两者都由 `device_facts.py` 实测推导。

## 格式规则

- 严格使用上面展示的二级标题与顺序。保留结尾的 `:`，让 GitLab 一致渲染标题。
- 命令放在围栏 `bash` 块内。ID、路径、包名与错误符号用行内反引号。
- 环境与结果记录用 Markdown 列表，不要用四个空格缩进。
- 上传的图片 Markdown 直接放在 `## 测试结果截图:` 下面。上传路径必须是 GitLab `/uploads/...` 链接，不能是本地 `/tmp` 或 Windows 路径。
- 分析保持事实性：包含观察到的失败、根因、改变的行为与测试证据。

没有人工证据的普通非测试 MR，使用结构化标题格式 `[动作] [芯片] [XTS] <说明>`（芯片与 XTS 字段按 `SKILL.md` 中的规则可选），并保留 `具体:` 正文要求。一旦记录了命令、结果或截图，就使用这个完整 Markdown 格式。
