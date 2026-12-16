# 引用与事实核验 Skill（citation-fact-verification v1.11.0）

## 好任务：解决什么真实问题，为什么值得做

学术审查里一个被反复证实的真实痛点：**引用格式正确 ≠ 引文支持句子中的结论**。同一项研究存在预印本、正式版与后续更正，数字和结论可能相互矛盾；审稿人与编辑需要把文中主张拆成可核实条目，对照来源的具体页、段、图表或数据字段，才能判断「完全支持 / 部分支持 / 缺证 / 冲突」。本 Skill 把这个过程固定成可被 Agent 调用、逐条可复核、失败可恢复的流程：输入科研材料，输出带定位串、原文摘录、判定与严重度的条目化问题清单，并诚实区分「事实错误 / 证据不足 / 规范问题 / 建议性意见 / 待复核」。

## 好作品：方案怎么用，关键流程、输入输出与适用条件

**名称/版本**：`citation-fact-verification` v1.11.0（`SKILL.md` 的 YAML frontmatter 含合法 name/description，即本题 Skill 身份）。

**输入**：`/input/case.json`（案例身份 + `output_contract`）与 `task.md`，以及案例实际引用的科研材料（PDF/文本/CSV/表格等）。运行时读真实文件字节，不按文件名或领域标签臆测内容。

**关键流程（确定性、离线、对输入只读，13 个脚本串成可重入流水线）**：

1. `preflight_inputs.py` 输入门（真实 case_id、契约、材料路径）；
2. `build_evidence_ledger.py` 构建「定位串 → 逐字摘录」证据账本；`build_claim_inventory.py` 生成中立主张清单；
3. 阅读判断后 `stabilize_findings.py`（内容哈希 finding_id、精确去重、规范序）+ `enforce_locator_integrity.py`（定位/摘录逐字校验，失配自动降级 `needs_review`）；
4. 七个闸门依次收口：claim 覆盖、引文图双向、七类覆盖、来源版本匹配、材料降级、结果校验、输出工件校验 + 恢复检查点。

**输出**：`/app/output/result.json`（含原始 `output_contract` 全部字段与真实 `case_id`），覆盖七类检查 `fact_verification / citation_support / source_reliability / evidence_location / methods_statistics / reasoning_chain / academic_norms`。每条 finding 带 `finding_id / category / severity / status / location / excerpt / citation_or_source / judgement / evidence / revision`；引用类另带四分类 `support_class`（fully_supported / partially_supported / unsupported / indeterminate）与六个 `support_dimensions`（population_sample / design / intervention_exposure / outcome / time_frame / certainty_quantification）。核心是区分「引用存在」与「引用支持结论」。

**异常分支（声明式降级，不臆造）**：原文取不到、PDF 无文本层/扫描件、仅摘要、引文严重歧义、来源撤稿/版本不一致、权限不足等，均输出 `needs_review` + 带原因码的不确定项与恢复动作，绝不凭空补引文、定位或结论。

**逐字取证字体伪影鲁棒性（v1.10.0 新增）**：账本与所有校验器统一使用「保字形归一化」——拉丁连字 `ﬁ ﬂ ﬀ ﬃ ﬄ` 展开为 `fi fl ff ffi ffl`、Unicode 连字符 `‐ ‑` 归一为 ASCII `-`、不断行空格（NBSP）归一为普通空格、不可见软连字符/零宽空格移除；并对「行尾硬连字符」把换行收成无空格（`veri-\nfied`→`veri-fied`、`state-of-the-\nart`→`state-of-the-art`），连字符**保留**——删掉它会把复合词拼成伪造词；空格在前的悬空破折号/区间保留空格、不拼接。刻意不用 NFKC（它会把 `10³` 折成 `103`，让两个数学上不同的量误判为逐字一致）。

**引文标记的 Unicode 上标歧义（v1.11.0 新增）**：主张清单此前把「Unicode 上标数字」整类当成引文标记，于是 `10³`（10 的立方）这种**数字指数**被误判成 `citation_marker="³"`、`claim_kind="cited_claim"`——审查 Agent 会去追一个根本不存在的「来源 ³」。本版把唯一无歧义的子类显式剔除：**紧跟在数字之后的 Unicode 上标串是指数、不是引文**（`10³`、`10⁶`）；跟在词或标点之后的上标仍按候选引文标记保留（`primates⁴`、`reduced³`、`shown¹²`）。跟在字母之后的单位幂（`cm³`）与「词后引文上标」无法在无线词典下区分，故**故意留给审查 Agent 判断、绝不自动删**——宁可少删、不臆造来源。

**适用条件**：Python ≥ 3.8，标准库即可正确运行；PDF 文本后端（pdftotext 或 pypdf）可选，缺失时显式降级并记录，绝不伪造页码。

## 好效果：有无对比，效果如何

- **本地离线评分器**（`citation-fact-verification/local-scorer@1`，同一冻结输入集、同一评分器）：本候选 **100/100**（contract / reproducibility / locator_integrity / material_degradation 四维均 100）；对照基线 v1.6.8 仅 **20**（只有 contract 过闸）。
- **可复现性（机制）**：finding_id 由内容哈希生成，同一输入 + 同一判断得到同一 ID 集合与 content_digest（三次重跑一致，精确重复被去重）；换一人按记录复核可得同一批结论。
- **相对基础 Agent 的差异（设计目标）**：基础 Agent 常给出总评式结论、无逐字定位；本 Skill 以确定性脚本强制「每条结论必须命中证据账本定位串且摘录逐字一致」，减少逐条回查、重复检索与人工返工。平台对 3 个固定案例做「基础 Agent vs 加载本 Skill 的 Agent」同输入对照，实测增益以平台正式评分为准。
- **诚实边界**：无法确认的条目一律 `needs_review` / `not_found` 并给出恢复动作；本提交不含预制答案、隐藏测试或白板，也不在提交材料中写任何凭证、API Key 或捏造的分数。

提交包只含文本文件（`SKILL.md`、`SUBMISSION.md`、`scripts/*.py`、`references/*.md`、`examples/*.md`、`GITHUB_URL.txt`）。