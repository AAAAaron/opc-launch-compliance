#!/usr/bin/env python3
'''Render an OPC compliance report JSON as a self-contained HTML file.'''
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import sys
import webbrowser


def esc(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def items(values, empty="暂无"): 
    values = values or []
    if not values:
        return f'<p class="empty">{esc(empty)}</p>'
    return '<ol class="action-list">' + ''.join(f'<li>{esc(v)}</li>' for v in values) + '</ol>'


def pills(values):
    return ''.join(f'<span class="evidence-pill">{esc(v)}</span>' for v in (values or [])) or '<span class="muted">暂无项目证据</span>'


def level_class(level: str) -> str:
    return {"阻塞":"critical", "高":"high", "中":"medium", "低":"low", "提示":"note"}.get(level, "note")


def render(data: dict) -> str:
    meta = data.get("meta", {})
    verdict = data.get("verdict", {})
    procedures = data.get("procedures", {}) or {}
    actions = data.get("actions", {})
    highest = data.get("highest_risk", {}) or {}
    findings = data.get("findings", []) or []
    facts = data.get("facts", []) or []
    unknowns = data.get("unknowns", []) or []
    roadmap = data.get("roadmap", []) or []
    sources = data.get("sources", []) or []
    source_map = {str(s.get("id")): s for s in sources}

    tone = verdict.get("tone", "info")
    project_name = meta.get("project_name", "未命名项目")
    concise = "\n".join([
        f"总体结论：{verdict.get('status','待判断')}",
        verdict.get("summary", ""),
        f"主体判断：{verdict.get('subject_judgment','待确认')}",
        "上线手续：" + "；".join(f"{x.get('title','手续')}：{x.get('answer','待判断')}" for x in procedures.get('items', [])[:2]),
        "上线前必须完成：" + "；".join(actions.get("must", []) or ["暂无"]),
        "满足条件则必须：" + "；".join(actions.get("conditional", []) or ["暂无"]),
        "下一步：" + (roadmap[0].get("title", "补充关键信息") if roadmap else "补充关键信息"),
    ])

    snapshot_html = ''.join(
        f'''<article class="snapshot-card">
          <div class="snapshot-label">{esc(x.get('label'))}</div>
          <div class="snapshot-value">{esc(x.get('value'))}</div>
          <div class="snapshot-detail">{esc(x.get('detail',''))}</div>
        </article>'''
        for x in data.get("snapshot", [])
    )

    procedure_items_html = []
    for p in procedures.get('items', []) or []:
        tone_name = p.get('tone', 'info')
        fields_html = ''.join(
            f'<div><strong>{esc(row.get("label"))}</strong><span>{esc(row.get("value"))}</span></div>'
            for row in p.get('fields', []) or []
        )
        order_html = f'<div class="procedure-order">{esc(p.get("order"))}</div>' if p.get('order') else ''
        procedure_items_html.append(
            f'<article class="procedure-card {esc(tone_name)}">'
            f'<div class="procedure-label">{esc(p.get("tag"))}</div>'
            f'<h3>{esc(p.get("title"))}</h3>'
            f'<div class="procedure-answer">{esc(p.get("answer"))}</div>'
            f'<div class="procedure-meta">{fields_html}</div>{order_html}</article>'
        )
    procedures_html = ''
    if procedures:
        procedures_html = (
            '<section class="section" id="procedures">'
            '<div class="section-kicker">上线手续</div>'
            f'<h2>{esc(procedures.get("heading", "按当前计划，需要办理什么"))}</h2>'
            '<div class="launch-procedures">'
            '<div class="procedure-summary"><div>'
            f'<h3>{esc(procedures.get("summary_title"))}</h3><p>{esc(procedures.get("summary"))}</p>'
            '</div>'
            f'<span class="procedure-state">{esc(procedures.get("status_label"))}</span></div>'
            f'<div class="procedure-grid">{"".join(procedure_items_html)}</div>'
            f'<div class="procedure-note">{esc(procedures.get("note"))}</div>'
            '</div></section>'
        )
    highest_html = ''
    if highest:
        lc = level_class(highest.get("level", "高"))
        highest_html = f'''
        <section class="highest-risk risk-{lc}" id="highest-risk">
          <div class="section-kicker">最高优先级风险</div>
          <div class="risk-title-row"><h2>{esc(highest.get('title'))}</h2><span class="level level-{lc}">{esc(highest.get('level','高'))}</span></div>
          <p class="lead-small">{esc(highest.get('detail'))}</p>
          <div class="impact"><strong>可能影响</strong><span>{esc(highest.get('impact'))}</span></div>
          <div class="evidence-row"><strong>项目证据</strong><div>{pills(highest.get('evidence'))}</div></div>
        </section>'''

    finding_html = []
    for f in findings:
        lc = level_class(f.get("level", "提示"))
        src_links = []
        for sid in f.get("source_ids", []) or []:
            s = source_map.get(str(sid))
            if s:
                src_links.append(f'<a href="{esc(s.get("url"))}" target="_blank" rel="noreferrer">{esc(s.get("title"))}</a>')
        source_text = ' · '.join(src_links) or '本项主要依据项目技术事实或尚需确认'
        condition_rows = []
        if f.get("trigger_condition"):
            condition_rows.append(("触发条件", f.get("trigger_condition")))
        if f.get("obligation_if_triggered"):
            condition_rows.append(("触发后义务", f.get("obligation_if_triggered")))
        if f.get("subject_eligibility"):
            condition_rows.append(("主体限制", f.get("subject_eligibility")))
        if f.get("missing_information"):
            condition_rows.append(("仍需确认", "；".join(f.get("missing_information") or [])))
        if f.get("confirmation_path"):
            condition_rows.append(("确认路径", f.get("confirmation_path")))
        condition_html = ''
        if condition_rows:
            condition_html = '<div class="condition-chain">' + ''.join(
                f'<div class="condition-row"><strong>{esc(label)}</strong><span>{esc(value)}</span></div>'
                for label, value in condition_rows
            ) + '</div>'
        finding_html.append(f'''
        <details class="finding risk-{lc}">
          <summary>
            <span class="level level-{lc}">{esc(f.get('level','提示'))}</span>
            <span class="finding-main"><strong>{esc(f.get('title'))}</strong><small>{esc(f.get('category'))} · 置信度 {esc(f.get('confidence','中'))} · {esc(f.get('status','需要确认'))}</small></span>
            <span class="chevron">⌄</span>
          </summary>
          <div class="finding-body">
            <div class="finding-conclusion">{esc(f.get('conclusion'))}</div>
            {condition_html}
            <div class="detail-grid">
              <div><h4>判断原因</h4><p>{esc(f.get('reason'))}</p></div>
              <div><h4>建议动作</h4>{items(f.get('actions'), '暂无')}</div>
            </div>
            <div class="evidence-row"><strong>项目证据</strong><div>{pills(f.get('evidence'))}</div></div>
            <div class="source-line"><strong>依据：</strong>{source_text}</div>
          </div>
        </details>''')

    roadmap_html = ''.join(f'''
      <article class="roadmap-item">
        <div class="roadmap-order">{esc(x.get('order'))}</div>
        <div><h3>{esc(x.get('title'))}</h3><p>{esc(x.get('detail'))}</p><div class="roadmap-meta"><span>{esc(x.get('owner','待定'))}</span><span>{esc(x.get('timing','待定'))}</span></div></div>
      </article>''' for x in roadmap)

    sources_html = ''.join(f'''
      <li><a href="{esc(s.get('url'))}" target="_blank" rel="noreferrer">{esc(s.get('title'))}</a><span>{esc(s.get('authority'))} · 检查于 {esc(s.get('checked_at', meta.get('generated_at','')))}</span></li>
    ''' for s in sources)

    css = r'''
:root{--bg:#f3f0e9;--paper:#fffdf9;--ink:#19202a;--muted:#68717d;--line:#ded8ce;--navy:#14273a;--navy2:#203d55;--success:#247256;--warning:#a86218;--danger:#a83c3c;--info:#3d678c;--critical:#9d2f36;--high:#b45332;--medium:#b17820;--low:#36725d;--note:#5d6d7e;--shadow:0 24px 70px rgba(30,38,47,.10)}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",Arial,sans-serif;line-height:1.65;-webkit-font-smoothing:antialiased}.hero{background:radial-gradient(circle at 80% 0%,rgba(112,154,181,.35),transparent 34%),linear-gradient(135deg,var(--navy),var(--navy2));color:white;padding:52px 28px 94px}.hero-inner{max-width:1180px;margin:auto}.brand{display:flex;justify-content:space-between;align-items:center;gap:20px;margin-bottom:44px}.brand-name{font-weight:700;letter-spacing:.05em}.brand-meta{font-size:13px;color:rgba(255,255,255,.62)}.hero-grid{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(290px,.7fr);gap:44px;align-items:end}.eyebrow{font-size:13px;letter-spacing:.16em;text-transform:uppercase;color:rgba(255,255,255,.62);margin-bottom:12px}.status-chip{display:inline-flex;align-items:center;gap:9px;padding:8px 13px;border:1px solid rgba(255,255,255,.22);border-radius:999px;background:rgba(255,255,255,.08);font-size:14px;margin-bottom:20px}.status-chip:before{content:"";width:8px;height:8px;border-radius:50%;background:#e7b66f;box-shadow:0 0 0 5px rgba(231,182,111,.13)}.tone-success .status-chip:before{background:#69c59e}.tone-danger .status-chip:before{background:#ef8282}.tone-info .status-chip:before{background:#7eb4df}.hero h1{font-size:clamp(38px,6vw,72px);line-height:1.07;letter-spacing:-.04em;margin:0 0 22px;max-width:820px}.hero-summary{font-size:18px;color:rgba(255,255,255,.78);max-width:760px;margin:0}.subject-panel{border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.07);border-radius:18px;padding:22px;backdrop-filter:blur(10px)}.subject-panel small{display:block;color:rgba(255,255,255,.58);margin-bottom:8px}.subject-panel p{margin:0;font-size:16px}.subject-panel .confidence{margin-top:18px;padding-top:14px;border-top:1px solid rgba(255,255,255,.13);font-size:13px;color:rgba(255,255,255,.65)}.toolbar{max-width:1180px;margin:-36px auto 0;position:relative;z-index:3;padding:0 28px}.toolbar-inner{background:var(--paper);border:1px solid rgba(25,32,42,.08);border-radius:16px;padding:14px;box-shadow:var(--shadow);display:flex;gap:10px;justify-content:flex-end;flex-wrap:wrap}.btn{appearance:none;border:1px solid var(--line);background:white;color:var(--ink);border-radius:10px;padding:10px 14px;font:inherit;font-size:14px;cursor:pointer}.btn:hover{background:#f7f3ec}.btn-primary{background:var(--navy);color:white;border-color:var(--navy)}.btn-primary:hover{background:#203d55}.layout{max-width:1180px;margin:30px auto 80px;padding:0 28px;display:grid;grid-template-columns:210px minmax(0,1fr);gap:30px}.toc{position:sticky;top:24px;align-self:start;padding:12px}.toc-title{font-size:12px;color:var(--muted);letter-spacing:.13em;text-transform:uppercase;margin:4px 12px 12px}.toc a{display:block;color:var(--muted);text-decoration:none;padding:8px 12px;border-radius:8px;font-size:14px}.toc a:hover{background:rgba(255,255,255,.65);color:var(--ink)}main{min-width:0}.section{background:var(--paper);border:1px solid rgba(25,32,42,.08);border-radius:20px;padding:30px;margin-bottom:22px;box-shadow:0 10px 32px rgba(30,38,47,.05)}.section-kicker{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:8px}.section h2{font-size:27px;line-height:1.25;margin:0 0 20px;letter-spacing:-.02em}.snapshot-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.snapshot-card{border:1px solid var(--line);border-radius:14px;padding:17px;background:#fff}.snapshot-label{font-size:12px;color:var(--muted);margin-bottom:7px}.snapshot-value{font-size:18px;font-weight:700}.snapshot-detail{font-size:13px;color:var(--muted);margin-top:5px}.launch-procedures{display:grid;gap:16px}.procedure-summary{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:20px 22px;border-radius:15px;background:linear-gradient(135deg,#14273a,#24465f);color:white}.procedure-summary h3{margin:0 0 5px;font-size:20px}.procedure-summary p{margin:0;color:rgba(255,255,255,.76)}.procedure-state{white-space:nowrap;padding:7px 11px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.1);border-radius:999px;font-size:13px}.procedure-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.procedure-card{position:relative;border:1px solid var(--line);border-radius:15px;padding:20px;background:#fff;overflow:hidden}.procedure-card:before{content:"";position:absolute;inset:0 auto 0 0;width:5px;background:var(--note)}.procedure-card.must:before{background:var(--danger)}.procedure-card.conditional:before{background:var(--warning)}.procedure-card.future:before{background:var(--info)}.procedure-label{font-size:12px;color:var(--muted);letter-spacing:.04em;margin-bottom:5px}.procedure-card h3{margin:0 0 8px;font-size:20px}.procedure-answer{font-weight:700;line-height:1.45;margin-bottom:15px}.procedure-meta{display:grid;gap:1px;border:1px solid #e7e1d7;border-radius:11px;overflow:hidden;background:#e7e1d7}.procedure-meta>div{display:grid;grid-template-columns:110px minmax(0,1fr);gap:12px;padding:10px 12px;background:#fffdf9}.procedure-meta strong{font-size:13px;color:#5b6672}.procedure-meta span{font-size:14px;color:#39434e}.procedure-order{margin-top:13px;padding:11px 12px;border-radius:10px;background:#f5f1ea;font-size:13px;color:#4e5965}.procedure-note{padding:14px 16px;border-radius:12px;background:#fff7e9;border:1px solid #ead7b9;color:#75501d;font-size:14px}.action-columns{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.action-card{border:1px solid var(--line);border-radius:16px;padding:20px;background:#fff}.action-card.must{border-top:4px solid var(--danger)}.action-card.conditional{border-top:4px solid var(--medium)}.action-card.recommend{border-top:4px solid var(--info)}.action-card h3{font-size:16px;margin:0 0 12px}.action-list{padding-left:20px;margin:0}.action-list li{padding:4px 0}.empty,.muted{color:var(--muted)}.highest-risk{border-radius:20px;padding:30px;margin-bottom:22px;background:#fff;border:1px solid var(--line);box-shadow:0 10px 32px rgba(30,38,47,.05)}.highest-risk.risk-critical{border-left:6px solid var(--critical)}.highest-risk.risk-high{border-left:6px solid var(--high)}.risk-title-row{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}.risk-title-row h2{font-size:28px;margin:0}.lead-small{font-size:17px;color:#3f4853;max-width:820px}.impact{display:flex;gap:12px;margin-top:18px;padding:16px;background:#f8f3ec;border-radius:12px}.impact strong{min-width:76px}.evidence-row{margin-top:18px;display:grid;grid-template-columns:92px minmax(0,1fr);gap:12px;align-items:start;font-size:14px}.evidence-pill{display:inline-block;padding:5px 9px;margin:0 6px 6px 0;border-radius:7px;background:#eef0f2;color:#47515d;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px}.level{display:inline-flex;align-items:center;justify-content:center;min-width:42px;padding:4px 9px;border-radius:999px;color:white;font-size:12px;font-weight:700}.level-critical{background:var(--critical)}.level-high{background:var(--high)}.level-medium{background:var(--medium)}.level-low{background:var(--low)}.level-note{background:var(--note)}.finding{border:1px solid var(--line);border-radius:14px;background:white;margin:10px 0;overflow:hidden}.finding summary{list-style:none;cursor:pointer;padding:17px;display:flex;align-items:center;gap:13px}.finding summary::-webkit-details-marker{display:none}.finding-main{display:flex;flex-direction:column;min-width:0;flex:1}.finding-main strong{font-size:16px}.finding-main small{color:var(--muted);margin-top:2px}.chevron{font-size:22px;color:var(--muted);transition:transform .2s}.finding[open] .chevron{transform:rotate(180deg)}.finding-body{border-top:1px solid var(--line);padding:20px}.finding-conclusion{font-size:17px;font-weight:650;margin-bottom:16px}.condition-chain{display:grid;gap:1px;margin:0 0 18px;border:1px solid #ead7b9;border-radius:12px;overflow:hidden;background:#ead7b9}.condition-row{display:grid;grid-template-columns:110px minmax(0,1fr);gap:14px;padding:12px 14px;background:#fffaf1}.condition-row strong{font-size:13px;color:#8a5419}.condition-row span{font-size:14px;color:#39434e}.detail-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.detail-grid h4{font-size:13px;color:var(--muted);margin:0 0 7px}.detail-grid p{margin:0}.source-line{font-size:13px;color:var(--muted);margin-top:15px}.source-line a{color:var(--info)}.two-col{display:grid;grid-template-columns:1fr 1fr;gap:16px}.plain-card{border:1px solid var(--line);border-radius:14px;padding:20px;background:#fff}.plain-card h3{font-size:16px;margin:0 0 12px}.plain-card ul{padding-left:20px;margin:0}.plain-card li{padding:4px 0}.roadmap{display:grid;gap:12px}.roadmap-item{display:grid;grid-template-columns:44px minmax(0,1fr);gap:14px;padding:18px;border:1px solid var(--line);border-radius:14px;background:#fff}.roadmap-order{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;background:var(--navy);color:white;font-weight:700}.roadmap-item h3{margin:0 0 5px;font-size:17px}.roadmap-item p{margin:0;color:#4f5965}.roadmap-meta{display:flex;gap:8px;margin-top:10px}.roadmap-meta span{font-size:12px;padding:4px 8px;background:#edf0f2;border-radius:999px;color:#59636f}.sources{padding-left:20px;margin:0}.sources li{padding:8px 0}.sources a{color:var(--info);font-weight:600}.sources span{display:block;color:var(--muted);font-size:13px}.disclaimer{font-size:13px;color:var(--muted);border-top:1px solid var(--line);padding-top:18px;margin-top:20px}.footer{max-width:1180px;margin:0 auto 40px;padding:0 28px;color:var(--muted);font-size:12px;text-align:center}.toast{position:fixed;right:22px;bottom:22px;background:var(--navy);color:white;padding:12px 16px;border-radius:10px;box-shadow:var(--shadow);opacity:0;transform:translateY(10px);pointer-events:none;transition:.2s}.toast.show{opacity:1;transform:translateY(0)}
@media(max-width:900px){.hero-grid{grid-template-columns:1fr}.procedure-grid{grid-template-columns:1fr}.layout{grid-template-columns:1fr}.toc{display:none}.snapshot-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.action-columns{grid-template-columns:1fr}.detail-grid,.two-col{grid-template-columns:1fr}.hero{padding-bottom:78px}}
@media(max-width:560px){.condition-row,.procedure-meta>div{grid-template-columns:1fr;gap:4px}.procedure-summary{align-items:flex-start;flex-direction:column}.hero{padding:34px 18px 68px}.brand{align-items:flex-start;flex-direction:column;margin-bottom:32px}.hero h1{font-size:40px}.toolbar{padding:0 14px}.toolbar-inner{justify-content:stretch}.btn{flex:1}.layout{padding:0 14px;margin-top:22px}.section,.highest-risk{padding:21px;border-radius:16px}.snapshot-grid{grid-template-columns:1fr}.risk-title-row{flex-direction:column}.evidence-row{grid-template-columns:1fr}.finding summary{align-items:flex-start}.finding-main small{line-height:1.45}}
@media print{body{background:white}.hero{padding:28px;background:#1d3346!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}.toolbar,.toc,.btn,.toast{display:none!important}.layout{display:block;max-width:none;margin:20px 0;padding:0}.section,.highest-risk{box-shadow:none;break-inside:avoid;margin-bottom:14px}.finding{break-inside:avoid}.finding:not([open]) .finding-body{display:block!important}.footer{margin:20px 0}.hero h1{font-size:42px}}
'''

    js = f'''
const conciseSummary = {json.dumps(concise, ensure_ascii=False)};
function toast(message){{const el=document.getElementById('toast');el.textContent=message;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),1800)}}
async function copySummary(){{try{{await navigator.clipboard.writeText(conciseSummary);toast('结论已复制')}}catch(e){{toast('复制失败，请手动选择')}}}}
function toggleDetails(){{const ds=[...document.querySelectorAll('details.finding')];const shouldOpen=ds.some(d=>!d.open);ds.forEach(d=>d.open=shouldOpen);document.getElementById('toggleText').textContent=shouldOpen?'折叠全部':'展开全部'}}
'''

    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(project_name)}｜OPC 上线合规诊断</title><style>{css}</style></head>
<body class="tone-{esc(tone)}">
<header class="hero"><div class="hero-inner">
  <div class="brand"><div class="brand-name">OPC 上线合规诊断</div><div class="brand-meta">报告版本 {esc(meta.get('report_version','0.1'))} · {esc(meta.get('generated_at'))}</div></div>
  <div class="hero-grid"><div><div class="eyebrow">Launch readiness & compliance review</div><div class="status-chip">{esc(verdict.get('status','待判断'))}</div><h1>{esc(project_name)}</h1><p class="hero-summary">{esc(verdict.get('summary'))}</p></div>
  <aside class="subject-panel"><small>主体判断</small><p>{esc(verdict.get('subject_judgment'))}</p><div class="confidence">本项判断置信度：{esc(verdict.get('confidence','中'))}</div></aside></div>
</div></header>
<div class="toolbar"><div class="toolbar-inner"><button class="btn" onclick="toggleDetails()"><span id="toggleText">展开全部</span></button><button class="btn" onclick="copySummary()">复制结论</button><button class="btn btn-primary" onclick="window.print()">打印 / 保存 PDF</button></div></div>
<div class="layout">
<nav class="toc"><div class="toc-title">报告目录</div><a href="#snapshot">项目快照</a><a href="#procedures">上线手续</a><a href="#actions">行动结论</a><a href="#highest-risk">最高风险</a><a href="#findings">详细发现</a><a href="#evidence">事实与未知</a><a href="#roadmap">下一步</a><a href="#sources">依据来源</a></nav>
<main>
<section class="section" id="snapshot"><div class="section-kicker">项目快照</div><h2>先确认我们正在判断什么</h2><div class="snapshot-grid">{snapshot_html}</div></section>
{procedures_html}
<section class="section" id="actions"><div class="section-kicker">行动结论</div><h2>上线前先做这些</h2><div class="action-columns"><article class="action-card must"><h3>必须完成</h3>{items(actions.get('must'))}</article><article class="action-card conditional"><h3>满足条件则必须</h3>{items(actions.get('conditional'))}</article><article class="action-card recommend"><h3>建议优化</h3>{items(actions.get('recommend'))}</article></div></section>
{highest_html}
<section class="section" id="findings"><div class="section-kicker">详细发现</div><h2>风险、证据与处理方式</h2>{''.join(finding_html) or '<p class="empty">本次扫描未形成详细发现。</p>'}</section>
<section class="section" id="evidence"><div class="section-kicker">事实边界</div><h2>已确认与仍需确认</h2><div class="two-col"><article class="plain-card"><h3>项目已确认事实</h3>{items(facts)}</article><article class="plain-card"><h3>影响结论的未知事项</h3>{items(unknowns)}</article></div></section>
<section class="section" id="roadmap"><div class="section-kicker">执行路线</div><h2>建议按这个顺序继续</h2><div class="roadmap">{roadmap_html or '<p class="empty">暂无行动路线。</p>'}</div></section>
<section class="section" id="sources"><div class="section-kicker">依据来源</div><h2>规则与核实入口</h2><ul class="sources">{sources_html or '<li>本报告未附外部来源。</li>'}</ul><div class="disclaimer">{esc(data.get('disclaimer') or '本报告属于基于公开资料和项目证据的辅助诊断，不构成正式法律意见、行政许可结论或平台审核承诺。')}</div></section>
</main></div>
<footer class="footer">OPC 上线合规诊断 · 单文件报告，可直接归档与分享</footer><div class="toast" id="toast"></div><script>{js}</script></body></html>'''


def main() -> int:
    parser = argparse.ArgumentParser(description="Render OPC compliance report JSON to HTML")
    parser.add_argument("input", type=Path, help="Input report JSON")
    parser.add_argument("--output", type=Path, help="Output HTML path")
    parser.add_argument("--no-open", action="store_true", help="Do not open browser")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Failed to read report JSON: {exc}", file=sys.stderr)
        return 2
    output = args.output or args.input.with_suffix(".html")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(data), encoding="utf-8")
    print(str(output.resolve()))
    if not args.no_open:
        try:
            webbrowser.open(output.resolve().as_uri())
        except Exception as exc:
            print(f"HTML generated, but browser could not be opened: {exc}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
