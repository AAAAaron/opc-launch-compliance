# HTML 报告数据规范

Agent 先生成 JSON，再交给 `scripts/render_report.py`。

## 顶层结构

```json
{
  "meta": {},
  "verdict": {},
  "snapshot": [],
  "procedures": {},
  "actions": {},
  "highest_risk": {},
  "findings": [],
  "facts": [],
  "unknowns": [],
  "roadmap": [],
  "sources": [],
  "disclaimer": ""
}
```

## verdict

```json
{
  "status": "整改后上线",
  "tone": "warning",
  "summary": "当前可以保留免费个人版 MVP，但应先修复密钥、存储和 AI 标识。收费上线前必须完成经营许可条件核验。",
  "subject_judgment": "个人可办理非经营性网站备案；若业务构成经营性互联网信息服务，则须由公司申请相应经营许可，个人不能申请。",
  "confidence": "中"
}
```

## snapshot

每项包含 `label`、`value` 和可选 `detail`。建议 4—6 项：当前状态、产品形态、目标用户、主体、部署地区、收费方式。

## procedures：上线手续

备案、许可和平台准入必须形成独立的首屏后区域，不得只藏在 `findings` 或行动清单中。

```json
{
  "heading": "按当前计划，需要办理什么",
  "summary_title": "当前最明确的手续：网站备案",
  "summary": "项目计划使用境内服务器并通过域名向公众开放，因此正式开放前应先办理网站备案。",
  "status_label": "上线前完成",
  "items": [
    {
      "id": "P-001",
      "tag": "当前计划已触发",
      "title": "网站 ICP 备案",
      "answer": "境内服务器公开提供网站服务，应先备案",
      "tone": "must",
      "fields": [
        {"label": "触发条件", "value": "……"},
        {"label": "办理事项", "value": "……"},
        {"label": "个人能否办理", "value": "……"},
        {"label": "当前还差", "value": "……"}
      ],
      "order": "顺序：……"
    }
  ],
  "note": "备案不替代经营许可、平台审核和专项行业准入。"
}
```

至少覆盖当前载体，以及用户明确计划中的下一种载体。每张手续卡片应直接回答：触发条件、办理事项、个人能否办理、当前还差什么、办理或确认顺序。

## actions

```json
{
  "must": ["当前项目事实已经触发、上线前必须完成的事项"],
  "conditional": ["若满足某条件，则必须完成的事项"],
  "recommend": ["不属于强制许可结论，但建议优化的事项"]
}
```

许可、备案和专项资质不得放入“暂时不需要”。无法确定是否触发时，写入 `conditional`，格式优先为：

```text
若……，则应……；个人能/不能办理；当前需确认……。
```

## highest_risk

```json
{
  "title": "前端暴露 AI API 密钥",
  "level": "阻塞",
  "detail": "公开部署后，任何访问者都可能提取密钥并产生费用。",
  "impact": "密钥被盗用、费用失控、服务被停用。",
  "evidence": ["src/lib/ai.ts:12 使用 VITE_OPENAI_API_KEY"]
}
```

## findings

通用字段：

```json
{
  "id": "F-001",
  "category": "收费与许可",
  "title": "付费 AI 服务触发经营许可核验",
  "level": "高",
  "confidence": "中",
  "status": "条件性要求",
  "conclusion": "若业务构成经营性互联网信息服务，则须由公司申请相应许可证，个人不能申请。",
  "reason": "项目存在付费次数包，但是否生产启用及具体交付方式尚待确认。",
  "evidence": ["server/payment/create-order.ts"],
  "actions": ["整理真实业务说明", "向所在地通信管理局核验"],
  "source_ids": ["MIIT-IIS-REGULATION", "MIIT-LICENSE-MEASURES"]
}
```

许可类发现必须增加：

```json
{
  "trigger_condition": "若生产环境向用户有偿提供在线信息或生成服务，且构成经营性互联网信息服务",
  "obligation_if_triggered": "应申请互联网信息服务增值电信业务经营许可证",
  "subject_eligibility": "经营者须为依法设立的公司，个人不能申请",
  "missing_information": ["收费是否生产启用", "用户付费获得的具体服务", "业务覆盖地区"],
  "confirmation_path": "携带真实业务流程向公司拟注册地或运营地通信管理局核验"
}
```

风险等级：`阻塞`、`高`、`中`、`低`、`提示`。

## facts 与 unknowns

事实必须带项目证据；未知事项只列对结论有实质影响的内容。未发现某功能只能写在 facts，不得推导为无需许可。

## roadmap

每项包含 `order`、`title`、`detail`、`owner` 和 `timing`。

## sources

来源只使用官方或必要的平台官方页面，并标注检查日期。

## 内容写作要求

- 首屏结论使用非技术人员能看懂的语言；
- 法规名称放到证据和来源区，不要挤满首屏；
- 不使用“目前没有充分依据认定需要”“暂时不需要某项许可证”；
- 每条许可判断都说明触发条件、办理事项、主体限制和确认路径；
- 每条建议必须说明具体动作；
- 不输出秘密值、个人数据或无关代码。
