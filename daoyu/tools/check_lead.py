#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
导语迭代硬核机器裁判 (check_lead.py) —— 绝不允许 AI 自己给自己放水通过！
用法:
  python check_lead.py --source <原导语文件> --output <新生成的5版导语文件>

执行 R 级硬指标检查:
  R3: 原导语 vs 新导语 连续4字实词重合度检查 (4-gram overlap)
  R4: 书名号公文病《XXX》、永久通用禁用 AI 词与正文禁用标点（—— / ！）拦截
  R5: 单版正文最多 500 字（含标点，去空白）、每段含标点 <=50 字、禁止四逗号长句子、段落长短波浪交错检查
  R6: 通用跨版互查硬闸（零预设正常句式，仅针对当轮五版自动生效）：
      - R6a: 五版两两 4-gram 互查重（防止五版写成一个模子）
      - R6b: 跨版高频复用独行短句/过渡壳自动拦截（任意非常用独行短句在 >=3 版复现，或高频过渡短语在 >=4 版复现即驳回）
      - R6c: 五版末句首二字去重拦截（去句首引号/空格/标点后取前两个汉字，不得重复）
  R7: 五版防结构同构硬闸（检查文本投影，不搞永久正常词封杀）：
      - R7a: 信息到达路线粗筛 + 对话结构同构硬闸（--allow-same-entry 可在用户指定同一揭秘场景时豁免路线项）
      - R7b: 旧事回溯配额（单版 >2 告警，>=3 版超标判失败）
      - R7c: 判断句起头壳跨版重复拦截（同类起头在 >=2 版复现，或常见起头壳累计命中 >=3 版判失败）
      - R7d: 专属物穿戴挪用桥段与开篇“临走办局”由头同构检测（任一项命中 >=3 版判失败）

边界说明:
  纯脚本无法做语义级的“原文中观逐拍顺序对位”或“卡点与题材/梗语义匹配”判定，分别由 SKILL.md 第一步【本轮禁沿用中观连招】、第二步【揭秘/转折与打散路径】与【结尾卡点绑定】流程门禁兜底；脚本仅对“结尾停在纯生理痛点而缺定性/动作状态词”给出软警告。
"""
import argparse
from collections import Counter
import re
import sys
from pathlib import Path

BANNED_AI_WORDS = [
    "核心算法", "科研专利", "靶向药", "国家级课题", "学术封杀", "学术不端",
    "招股书", "股权穿透", "敲钟上市", "纳斯达克", "像一把刀", "像潮水般",
    "像针扎", "像冰窖", "寸寸成冰", "寸寸发凉", "殊不知", "命运的齿轮",
    "嘴角勾起", "扇形统计图", "眼神复杂", "神色莫名", "心猛地一沉",
    "我终于明白", "不卑不亢", "轰然炸响", "翻江倒海"
]

COMMON_IGNORE_4GRAMS = {
    "我不知道", "了一口气", "没有说话", "看着手里的", "到了医院",
    "打不通电话", "接电话的", "了一会儿", "他的声音", "我的声音"
}

PASSIVE_PAIN_MARKERS = (
    "喘不上气", "喘不进", "僵在原地", "发凉", "发冷", "发抖", "干呕", "疼得", "痛得", "失语", "哽咽"
)

ENDING_ACTION_OR_STATE_MARKERS = (
    "签", "删", "卸载", "拉黑", "撕", "扔", "丢", "塞", "投进", "摘", "换号", "退群", "退出",
    "离城", "离开", "离场", "搬走", "远走", "辞职", "消失", "买", "订", "转身", "落了笔",
    "离婚", "断亲", "两清", "不攒", "不贴", "不要", "结束", "反击", "报案", "举报", "收回",
    "拨通", "打给", "发消息", "娶", "接我", "明天", "日出", "死期", "倒计时", "没有以后"
)

R7_ROUTE_FAMILIES = {
    "听见族": ["听见", "传来", "免提", "门缝", "录音", "语音", "飘出来", "飘过", "起哄", "大声调侃"],
    "看见族": ["看见", "撞见", "绕过屏风", "推开", "隔着", "透过玻璃", "玻璃幕墙", "试衣间"],
    "转述族": ["告诉我", "发来", "转发", "截图", "群视频", "跑腿"],
    "自查族": ["翻出", "查了", "银行流水", "回执单", "聊天记录", "通话记录"],
    "空场族": ["没人", "人散了", "早散了", "空无一人", "空桌", "只剩空"],
    "缺席族": ["没去", "没进门", "没推门", "停在门外"],
}

R7_FLASHBACK_PATTERNS = [
    re.compile(r"[一二三四五六七八九十两\d]+岁(?:那年)?"),
    re.compile(r"[一二三四五六七八九十两\d]+年前"),
    re.compile(r"(?:恋爱|结婚|相恋|守了|住了|熬了|陪了|这|整整)[一二三四五六七八九十两\d]+(?:年半|年|多个日夜)"),
    re.compile(r"[一二三四五六七八九十两\d]+年里"),
    re.compile(r"那年|那晚|那时候|小时候"),
]

R7_JUDGMENT_SHELLS = {
    "看清壳": re.compile(r"(?:忽然|才|终于)看清"),
    "算清壳": re.compile(r"(?:才|终于)算清"),
    "原来判断壳": re.compile(r"原来[^，。\n]{0,18}(?:不过|只是|一直|从没|都不是|才是)"),
    "直到才壳": re.compile(r"直到[^，。\n]{0,14}才"),
}

R7_BELONGING_RE = re.compile(
    r"身上穿|穿在身上|套在腕上|戴在头上|头上戴|换上我的|换下来的|改小了我|按[^，。\n]{1,4}指围"
)

R7_DEPARTURE_OPENER_RE = re.compile(
    r"出国前|进修前|调职前|交换前|办妥签证|去[^，。\n]{1,6}定居|出国交换"
)

def sanitize_for_route_check(prose: str) -> str:
    cleaned = re.sub(r"只剩[^，。\n]{0,6}(?:小时|天|月|周|分钟)", "", prose)
    cleaned = re.sub(r"(?:垫付|结清|消费)账单", "", cleaned)
    cleaned = re.sub(r"点开[^，。\n]{0,6}群", "", cleaned)
    cleaned = re.sub(r"在楼下问", "", cleaned)
    return cleaned

def count_flashback_markers(prose: str):
    hits = []
    taken = []
    for pat in R7_FLASHBACK_PATTERNS:
        for m in pat.finditer(prose):
            span = m.span()
            if any(not (span[1] <= s or span[0] >= e) for s, e in taken):
                continue
            taken.append(span)
            hits.append(m.group(0))
    return hits

def count_quote_lines(prose: str) -> int:
    paras = [p.strip() for p in prose.splitlines() if p.strip()]
    return sum(1 for p in paras if "“" in p and "”" in p)

def extract_last_sentence_prefix2(prose: str) -> str:
    paras = [p.strip() for p in prose.splitlines() if p.strip()]
    if not paras:
        return ""
    last_para = paras[-1]
    sentences = [s.strip() for s in re.split(r"[。？！]+", last_para) if s.strip()]
    last_sent = sentences[-1] if sentences else last_para
    hanzi_only = "".join(re.findall(r"[\u4e00-\u9fff]", last_sent))
    return hanzi_only[:2]

def count_hanzi(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]", text))

def count_word_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))

def extract_4grams(text: str) -> set:
    clean = re.sub(r"[^\u4e00-\u9fff]", "", text)
    grams = set()
    for i in range(len(clean) - 3):
        g = clean[i : i + 4]
        if g not in COMMON_IGNORE_4GRAMS:
            grams.add(g)
    return grams

def split_versions(text: str):
    pattern = re.compile(r"###?\s*【版本[一二三四五1-5][^】]*】")
    parts = pattern.split(text)
    headers = pattern.findall(text)
    versions = []
    for h, body in zip(headers, parts[1:]):
        # 提取“导语正文”之后的部分
        m = re.search(r"\*\*导语正文\*\*[：:]\s*\n(.+)", body, re.S)
        prose = m.group(1).strip() if m else body.strip()
        # 截断到下一个分隔符或 R 检区
        prose = re.split(r"\n(?:---|###|【R\d)", prose)[0].strip()
        versions.append((h.strip(), prose))
    return versions

def audit(source_text: str, output_text: str, allow_same_entry: bool = False) -> int:
    src_4grams = extract_4grams(source_text)
    versions = split_versions(output_text)
    if len(versions) < 5:
        print(f"[❌ R0_FAIL] 未检测到完整的 5 版导语（当前仅解析到 {len(versions)} 版）！")
        return 1

    total_errors = []
    total_warnings = []

    for title, prose in versions:
        v_errors = []
        hz = count_hanzi(prose)
        wchars = count_word_chars(prose)
        if not wchars:
            v_errors.append("[R5_正文缺失] 未检测到正文")
        elif wchars > 500:
            v_errors.append(f"[R5_字数越界] 当前 {wchars} 字（含标点，最多 500 字）")

        # R3: 与原导语 4-gram 查重
        v_4grams = extract_4grams(prose)
        overlap = sorted(src_4grams & v_4grams)
        if len(overlap) > 3:
            v_errors.append(f"[R3_原文查重超标] 与原导语存在 {len(overlap)} 处连续4字重合: {overlap[:10]}")

        # R4: 书名号公文与 AI 悬浮词/套话
        doc_matches = re.findall(r"《[^》]+》", prose)
        if doc_matches:
            v_errors.append(f"[R4_书名号公文病] 严禁在导语中出现书名号文件/经书名称: {doc_matches}")

        for w in BANNED_AI_WORDS:
            if w in prose:
                v_errors.append(f"[R4_AI禁用词] 命中禁用表达「{w}」")

        if "——" in prose:
            v_errors.append("[R4_正文禁用标点] 正文内严禁使用破折号「——」")
        if "！" in prose:
            v_errors.append("[R4_正文禁用标点] 正文内严禁使用感叹号「！」")

        # R5: 每段含标点 <= 50 字、禁四逗号长句子、长短段交错
        paras = [p.strip() for p in prose.splitlines() if p.strip()]
        for p_idx, p in enumerate(paras, 1):
            p_chars = count_word_chars(p)
            if p_chars > 50:
                v_errors.append(f"[R5_超50字长段] 第{p_idx}段含标点 {p_chars} 字 (>50): {p[:30]}...")
            for s in re.split(r"[。？！]+|……", p):
                if s.count("，") >= 4:
                    v_errors.append(f"[R5_四逗号长句] 第{p_idx}段单句含 {s.count('，')} 个逗号: {s[:30]}...")

        para_lens = [count_hanzi(p) for p in paras]
        uniform_streak = 0
        for i in range(len(para_lens) - 2):
            a, b, c = para_lens[i], para_lens[i + 1], para_lens[i + 2]
            if abs(a - b) <= 3 and abs(b - c) <= 3 and abs(a - c) <= 3 and a > 12:
                uniform_streak += 1
        if uniform_streak >= 2:
            total_warnings.append(f"{title} 存在连续字数相近段落，请加强长短句波浪交错")

        # 结尾卡点粗兜底软警告：末两行仅含被动生理痛点、缺乏定性/抽身/反击/生命状态/联系动作词
        tail_text = "\n".join(paras[-2:]) if len(paras) >= 2 else (paras[-1] if paras else "")
        if any(m in tail_text for m in PASSIVE_PAIN_MARKERS) and not any(
            m in tail_text for m in ENDING_ACTION_OR_STATE_MARKERS
        ):
            total_warnings.append(
                f"{title} 结尾疑似只停留在被动生理痛点，请核对是否兑现了第二步指认的【结尾卡点绑定】动作/状态"
            )

        print(f"--- {title} (总字数含标点: {wchars} | 汉字数: {hz} | 4字重合数: {len(overlap)}) ---")
        if v_errors:
            for e in v_errors:
                print("  ❌", e)
            total_errors.extend([f"{title} {e}" for e in v_errors])
        else:
            print("  ✅ R3/R4/R5 硬指标全部通过")

    # R6: 通用跨版互查（五版两两互查 + 跨版高频复用短句/过渡壳拦截，不写死任何正常句式）
    print("\n--- [R6 跨版互查硬闸] ---")
    v_grams_list = []
    short_line_versions = Counter()
    phrase_versions = Counter()
    for idx, (title, prose) in enumerate(versions):
        grams = extract_4grams(prose)
        v_grams_list.append((idx + 1, title, grams))
        paras = [p.strip() for p in prose.splitlines() if p.strip()]
        seen_short = set()
        for p in paras:
            clean_p = re.sub(r"[^\u4e00-\u9fff]", "", p)
            if 3 <= len(clean_p) <= 10:
                seen_short.add(clean_p)
        for s in seen_short:
            short_line_versions[s] += 1
        for g in grams:
            phrase_versions[g] += 1

    # R6a: 五版两两 4-gram 重合上限（容忍用户补充设定的少量主题词，拦住模板复制）
    r6_errors = []
    for i in range(len(v_grams_list)):
        for j in range(i + 1, len(v_grams_list)):
            id_a, _, ga = v_grams_list[i]
            id_b, _, gb = v_grams_list[j]
            shared = sorted(ga & gb)
            if len(shared) > 12:
                r6_errors.append(
                    f"[R6a_跨版互查超标] 版本{id_a} 与 版本{id_b} 存在 {len(shared)} 处 4字重合 (>12): {shared[:8]}"
                )

    # R6b: 任意独行短句在 >=3 个版本中完全复现（精准抓出“静了两秒”“我停在门外”类套壳）
    repeated_shorts = [(s, c) for s, c in short_line_versions.items() if c >= 3]
    if repeated_shorts:
        detail = ", ".join(f"「{s}」({c}版)" for s, c in repeated_shorts[:8])
        r6_errors.append(f"[R6b_独行短句套壳复用] 同一独行短句在 3 版以上重复出现: {detail}")

    # 连续4字在 4~5 版高频复现做预警或拦截（超过 3 个高频词在 >=4 版同时出现则判定模板化）
    hot_4grams = [g for g, c in phrase_versions.items() if c >= 4]
    if len(hot_4grams) > 4:
        r6_errors.append(
            f"[R6b_跨版套壳词过多] 有 {len(hot_4grams)} 组 4字短语同时出现在 4 版以上: {hot_4grams[:10]}"
        )
    elif hot_4grams:
        total_warnings.append(f"[R6_提示] 以下 4字短语在 4 版以上出现（请确认是否属于用户指定必含词而非套壳）: {hot_4grams}")

    # R6c: 五版末句首二字去重拦截
    prefix2_map = {}
    for idx, (_, prose) in enumerate(versions, 1):
        p2 = extract_last_sentence_prefix2(prose)
        if p2:
            prefix2_map.setdefault(p2, []).append(idx)
    dup_prefix2 = [(p2, vs) for p2, vs in prefix2_map.items() if len(vs) >= 2]
    if dup_prefix2:
        detail = ", ".join(f"「{p2}」(版本{'/'.join(map(str, vs))})" for p2, vs in dup_prefix2)
        r6_errors.append(f"[R6c_末句首二字重复] 五版末句首二字不得重复: {detail}")

    if r6_errors:
        for e in r6_errors:
            print("  ❌", e)
        total_errors.extend(r6_errors)
    else:
        print("  ✅ R6 五版互查重、独行套壳与末句首二字拦截通过")

    # R7: 五版防结构同构硬闸
    print("\n--- [R7 五版结构同构硬闸 (R7a~R7d)] ---")
    r7_errors = []
    r7_warnings = []

    route_primary_counts = Counter()
    route_reports = []
    quote_line_counts = []
    flashback_over2_versions = []
    zero_flashback_versions = []
    judgment_shell_hits = Counter()
    judgment_any_versions = []
    belonging_versions = []
    departure_opener_versions = []

    for idx, (title, prose) in enumerate(versions, 1):
        cleaned = sanitize_for_route_check(prose)
        family_hits = {}
        for fname, kws in R7_ROUTE_FAMILIES.items():
            matched = [kw for kw in kws if kw in cleaned]
            if matched:
                family_hits[fname] = matched
        if family_hits:
            primary = max(family_hits.items(), key=lambda kv: len(kv[1]))[0]
            matched_desc = ", ".join(f"{k}({','.join(v)})" for k, v in family_hits.items())
        else:
            primary = "未命中关键词族"
            matched_desc = "无"
        route_primary_counts[primary] += 1
        q_lines = count_quote_lines(prose)
        quote_line_counts.append((idx, q_lines))
        p2 = extract_last_sentence_prefix2(prose)
        route_reports.append(f"版本{idx}: 主类={primary} | 引号台词段={q_lines} | 末句首二字=「{p2}」 | 命中=[{matched_desc}]")

        fb_hits = count_flashback_markers(prose)
        if len(fb_hits) > 2:
            flashback_over2_versions.append((idx, fb_hits))
            r7_warnings.append(f"[R7b_单版回溯超2处] 版本{idx} 命中 {len(fb_hits)} 处回溯标记: {fb_hits}")
        if len(fb_hits) == 0:
            zero_flashback_versions.append(idx)

        v_shells = []
        for sname, pat in R7_JUDGMENT_SHELLS.items():
            if pat.search(prose):
                judgment_shell_hits[sname] += 1
                v_shells.append(sname)
        if v_shells:
            judgment_any_versions.append((idx, v_shells))

        b_matches = R7_BELONGING_RE.findall(prose)
        if b_matches:
            belonging_versions.append((idx, b_matches))
        head_text = "\n".join([p.strip() for p in prose.splitlines() if p.strip()][:2])
        d_matches = R7_DEPARTURE_OPENER_RE.findall(head_text)
        if d_matches:
            departure_opener_versions.append((idx, d_matches))

    for rep in route_reports:
        print(" ", rep)

    if not allow_same_entry:
        for fname, cnt in route_primary_counts.items():
            if fname != "未命中关键词族" and cnt > 2:
                r7_errors.append(f"[R7a_信息到达路线集中] 「{fname}」主类命中 {cnt} 版 (>2)，必须打散信息到达路线")
        hear_see_total = route_primary_counts["听见族"] + route_primary_counts["看见族"]
        if hear_see_total > 3:
            r7_warnings.append(f"[R7a_提示] 听见族+看见族合计命中 {hear_see_total} 版 (>3)，如非原稿强依赖在场痛感，建议引入转述/自查/空场路线")
    multi_quote_versions = [i for i, q in quote_line_counts if q >= 3]
    if len(multi_quote_versions) >= 4:
        r7_errors.append(
            f"[R7a_对话结构同构] 有 {len(multi_quote_versions)} 版均包含 >=3 段引号台词（疑似多人轮流对话同构），须至少有 2 版改为单句/零台词物证/第三方转述形态"
        )

    if len(flashback_over2_versions) >= 3:
        detail = ", ".join(f"版本{i}({len(h)}处)" for i, h in flashback_over2_versions)
        r7_errors.append(f"[R7b_回溯超标] 有 {len(flashback_over2_versions)} 版旧事回溯超过 2 处: {detail}")
    if len(zero_flashback_versions) == 0:
        r7_warnings.append("[R7b_提示] 五版均含旧事回溯，如非原稿强依赖长期累积感，建议至少一版只写当下")

    repeated_shells = [(k, v) for k, v in judgment_shell_hits.items() if v >= 2]
    if repeated_shells:
        detail = ", ".join(f"{k}({v}版)" for k, v in repeated_shells)
        r7_errors.append(f"[R7c_判断句壳跨版复用] 同类判断句起头结构在多版重复出现: {detail}")
    if len(judgment_any_versions) >= 3:
        detail = ", ".join(f"版本{i}({'+'.join(s)})" for i, s in judgment_any_versions)
        r7_errors.append(f"[R7c_判断句起头同质] 有 {len(judgment_any_versions)} 版共用常见判断句壳（>=3）: {detail}")

    if len(belonging_versions) >= 3:
        detail = ", ".join(f"版本{i}({','.join(m)})" for i, m in belonging_versions)
        r7_errors.append(f"[R7d_专属物穿戴挪用过密] 专属物穿戴/挪用桥段命中 {len(belonging_versions)} 版 (>=3): {detail}")
    if len(departure_opener_versions) >= 3:
        detail = ", ".join(f"版本{i}({','.join(m)})" for i, m in departure_opener_versions)
        r7_errors.append(f"[R7d_开篇临走办局同构] 有 {len(departure_opener_versions)} 版开头共用“女配临走/出国前办聚会”由头 (>=3): {detail}")

    if r7_errors:
        for e in r7_errors:
            print("  ❌", e)
        total_errors.extend(r7_errors)
    else:
        print("  ✅ R7a~R7d 五版结构防同构硬闸全部通过")
    total_warnings.extend(r7_warnings)

    if total_warnings:
        print("\n[⚠️ 警告项]:")
        for w in total_warnings:
            print("  *", w)

    if total_errors:
        print(f"\n[⛔ 终审结论: R_GATE_REJECTED —— 共 {len(total_errors)} 项未通过，严禁交付，必须回炉重写失败项！]")
        return 1

    print("\n[✅ 终审结论: R_GATE_PASSED —— 5版导语全部通过独立机器查重与硬指标校验！]")
    return 0

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--allow-same-entry", action="store_true", help="用户显式指定同一揭秘入口时豁免 R7a 路线集中拦截")
    args = parser.parse_args()
    src = Path(args.source).read_text(encoding="utf-8")
    out = Path(args.output).read_text(encoding="utf-8")
    sys.exit(audit(src, out, allow_same_entry=args.allow_same_entry))
