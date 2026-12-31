# Browser Agent Task 调研（2026-12-30）

目标：把 PicoVMs §2.2 对 1,081 个 CLI task 的负载刻画，搬到 browser agent 上，并落到 ARIES-browser-bench。
§1–§7 只分析 task 定义、动作序列和公开轨迹，不含资源测量。之后做的全量重放见 §8。

## 1. 两篇论文怎么用 task

| | PicoVMs ([2612.16603](https://arxiv.org/abs/2612.16603)) | ARIES ([2607.29069](https://arxiv.org/abs/2607.29069)) |
| --- | --- | --- |
| 规模 | 6 个 suite，1,081 个 CLI task + 10 个桌面应用 | 3 个 benchmark 各 20 个 task，每个重复 5 次，另有生产 trace |
| 执行什么 | 官方解答；GUI 用脚本化交互 | 真实 agent 轨迹 |
| 回答什么 | 环境本身需要什么：syscall、RAM、文件读写、第二个核、非确定性 | 时间花在哪：模型、harness、工具、空闲 |
| 看不到什么 | agent 的探索和命令之间的空闲（论文自己说明） | 模型随机性和环境开销混在一起 |

PicoVMs 选官方解答的理由：第三方轨迹不是为重新执行设计的，也没有系统级测量。
它先在 Docker 上验证，剔除 24 个因依赖过期、网站变化或 checker 损坏而失败的 task。
浏览器只出现在 10 个 OSWorld Apps 里，Table 1 中这一行的 RAM、文件和网络列都是空的。

## 2. Task 普查

逐条统计了 7,799 个 task；Mind2Web 另取 1,009 条的汇总统计。Mind2Web-Live 源自 Mind2Web，两者有重叠。

| Benchmark | Task | 站点 | 主要构成 | 可执行的参考解 |
| --- | ---: | --- | --- | --- |
| [WebArena-Verified](https://github.com/ServiceNow/webarena-verified) | 812（191 个模板） | 自托管 | 修改 374 / 检索 325 / 导航 113 | 有，但多数走捷径，见 §3 |
| [VisualWebArena](https://github.com/web-arena-x/visualwebarena) | 910 | 自托管 | 321 个带图片输入 | 未找到 |
| [WebChoreArena](https://github.com/WebChoreArena/WebChoreArena) | 532 | 自托管 | 长程记忆 222、大量记忆 168、计算 100、其他 42 | 未找到 |
| [ST-WebAgentBench](https://github.com/segev-shlomov/ST-WebAgentBench) | 375 | 自托管 | 每个 task 中位 7 条安全策略 | 未找到 |
| [WebArena-Infinity](https://github.com/web-arena-x/webarena-infinity) | 1,124 个有成功轨迹 | 自包含应用 | easy 240 / medium 225 / hard 659 | 2,329 条成功 agent 轨迹 |
| [WebBench](https://huggingface.co/datasets/Halluminate/WebBench) | 2,647 | 449 个真实站点 | 读 1,637 / 建 594 / 改 206 / 删 166 / 文件 44 | 未找到 |
| [WebVoyager](https://github.com/MinorJerry/WebVoyager) | 643 | 15 个真实站点 | 约 29% 含时间相关表述（正则粗估） | 未找到 |
| [Mind2Web-Live](https://huggingface.co/datasets/iMeanAI/Mind2Web-Live) | 542 | 真实站点 | 参考步数中位 7–8 | 只有步数和检查点 |
| [AssistantBench](https://huggingface.co/datasets/AssistantBench/AssistantBench) | 214（33 个公开答案） | 真实站点 | 检索 | 只有答案和来源 URL |

只核对了规模，没有逐条分析：

- [WorkArena](https://github.com/ServiceNow/WorkArena)：33 个原子 task 加 682 个组合 task，自带用 Playwright 点 UI 的 `cheat()`；依赖托管的 ServiceNow 实例，数据集需申请。
- [WARC-Bench](https://github.com/sanjari-orb/warc-bench)：438 个 task，仓库带 43 个真实站点归档（共 447 MB）；没看到参考解。
- [REAL](https://github.com/agi-inc/agisdk)：v1 112 个，v2 121 个。
- OSWorld：Chrome 类 45 个，multi_apps 类 101 个。

### Task 的形状

1. **不只是读网页。** 会改状态的 task 在 WebArena-Verified 占 46%，在 WebBench 占 38%。只用 AssistantBench 会漏掉整类负载。
2. **参考动作很短，agent 更长。** 人工参考中位 6–8 步。Infinity 成功轨迹中位为 easy 5、medium 7、hard 12 步，最长 50 步，每步中位 9.6 秒。
3. **多数 task 只涉及一个站点。** 跨站点的在 WebArena 占 6%，在 WebChoreArena 占 12%。
4. **真实站点 task 会过期。** 不录制网络就无法重复，这正是 Picobox journal 的用武之地。

## 3. 陷阱：现成的“812 个固定动作”不能直接当官方解答

[LexBench-WebArena-Replay](https://huggingface.co/datasets/Lexmount/LexBench-WebArena-Replay) 给全部 812 个 WebArena task 配了固定动作，看起来正好可用。逐条检查后：

- **671 个（83%）没有任何点击、输入、选择或按键。**
- 约 511 个（63%）在页面里用 `fetch()` 直接调后端（按脚本文本匹配）。
- 374 个修改类 task 中，277 个（74%）不经过 UI。例如“给 MR 评论 lgtm”是直接 POST。
- 导航类常常一步跳到答案 URL。

它们能通过评测器，但跳过了渲染、布局和表单交互，测出来会**系统性低估浏览器负载**。
可用的是其中 **141 个有 UI 交互的 task**（中位 5 步；shopping 40、reddit 37、admin 35、gitlab 23、跨站点 6）。
官方的人类录制有 179 条，Webstone 只认定其中 30 条合格。

Infinity 自带的 `sanity_check` 也是直接写入最终状态，同样不能用。

## 4. 建议的 task 集

| 层 | 内容 | 规模 | 用途 | 已知问题 |
| --- | --- | ---: | --- | --- |
| A | Infinity 成功轨迹转成重放脚本 | 最多 1,124 | 大规模、离线、可重复 | 应用较轻，不能代表真实网页的重量 |
| B | WebArena 有 UI 交互的子集 | 141 | 真实后端应用 | 站点镜像大，每次要重置 |
| C | 真实站点：WARC-Bench 归档，加 AssistantBench / WebBench 抽样录制 | 先取 50–100 | 真实页面重量 | 要自己写脚本；反爬；录制需核对站点条款 |
| D | 从 A–C 抽 20 个/层，用真实 agent 跑 5 次 | 60 × 5 | 补上探索与空闲（ARIES 的做法） | 模型费用 |

A + B 最多 **1,265 个**，与 PicoVMs 的 1,081 个同量级。实际数量要等重放验证，跑不通的按论文做法剔除并公布原因。

A 层可行性的初步证据：抽 24 条轨迹，取到 22 条。Gemini 的 10 条里，87 个元素动作全部带 XPath；Qwen 和 Kimi 的 12 条用坐标点击。
Gemini 覆盖 978 个 task，优先用它；坐标型需要固定视口。

C 层不能省：ARIES 现有 5 个真实站点 task 的 sandbox 峰值内存是 835–2,057 MiB，只测 A 层会得出过于乐观的结论。

## 5. 要检验的问题

前四条依次对应 PicoVMs 的 Finding 1、2、4、5，都是待验证的假设，不是结论。

1. **ABI**：Chromium 的多进程、共享内存和自带沙箱，会让 syscall 并集比 CLI 的 217 个大多少？
2. **内存**：CLI 内存随命令退出释放；浏览器在步骤之间常驻。平均/峰值是否明显高于 CLI 的 44%？这直接影响空闲回收的收益。
3. **第二个核**：CLI 中位只快 2.2%。Chromium 有渲染、合成、网络多个进程，若收益明显更大，就触及 Picobox 单 vCPU 的设计前提。**这条最值得先测。**
4. **非确定性与 I/O**：journal 有多大？真实站点能否离线重放到同样的页面？
5. **动作类型**：导航、点击、输入、快照、截图各占多少 CPU 和内存？读类与改类是否不同？

测量时浏览器与网站后端必须分开计量，否则 B 层测到的是 GitLab 和 Magento。

## 6. 相关工作与空缺

- [AgentCgroup](https://arxiv.org/abs/2602.09345) 刻画了 coding agent 的 OS 资源，不含浏览器。
- [Webstone](https://github.com/lexmount/webstone) 已经在做固定轨迹重放，并比较浏览器的延迟和资源。它比的是浏览器产品，不是环境/内核需求，但**最接近，必须引用并区分**。
- 几次检索没有找到对 browser agent 做系统级负载刻画的论文。这只是初步检索，不能当作“首个”的依据。

## 7. 统计口径

- “UI 交互”指 `click`、`fill`、`press`、`select`；脚本里触发的 DOM 点击不算。
- 修改/检索/导航用 WebArena-Verified 自带的 `task_type`；WebBench 用自带的 `Category`。
- Infinity 的步数只来自成功轨迹，会低估失败和重试。
- “未找到”指在仓库和数据集说明中没看到，不代表不存在。

## 8. 重放结果（2026-12-31）

- **A 层可行。** 清单里 1,124 个 task，有轨迹文件的 1,086 个。2,195 条轨迹中 1,995 条（91%）重放后通过官方 verifier，覆盖 **1,026 个 task**，与 PicoVMs 的 1,081 个同量级。Qwen 和 Kimi 的坐标点击也能重放，前提是字体和日期与录制时一致。
- **第二个核（§5 第 3 条）：假设成立。** 984 个 task、每个 4 轮：单核时启动耗时是双核的 1.96 倍，动作是 1.26 倍（95% 区间 1.25–1.27）；CLI 的中位差距只有 2.2%。驱动每步固定等两帧，所以 1.26 偏低。绝对值不大：每步约多 17 ms，而原始 agent 每步中位 9.2 秒。
- **内存（§5 第 2 条）：假设成立。** 平均/峰值含启动为 0.81，只算动作为 0.96，CLI 是 0.44。峰值中位 300 MB，空闲 2 秒不回落。
- **没有测：** syscall、journal 大小，以及真实站点。

数据、口径和局限见 [replay/README.md](replay/README.md)。最初的 28 条试点见 [README.md](README.md)。
