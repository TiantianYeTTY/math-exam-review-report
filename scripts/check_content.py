# Designed by TiantianYe
# -*- coding: utf-8 -*-
r"""【内容源自动质检】check_content.py review_content.md [images_dir]
       或【交付 docx 审计】check_content.py --docx 报告.docx
md 模式覆盖交付前质检清单的前半部分（Stage 4 手工项之外的自动化部分）：
  1. $ 配对：逐行 $ 数量为偶数
  2. 禁用字面 grep = 0（错误档案 #7 的字面表）
  3. TXX 残留 = 0（学生可见文本）
  4. 条目顺序：每个条目内第一张图片行必须位于第一行 **答案 之前（错误档案 #18）
  5. 引用的 images/xxx.png 文件真实存在
  6. 独立 --- 横线行 = 0
  7. 条目编号连续性：同一小节内 **（N）** 必须从 1 连续递增，重复/跳号/乱序即违例（错误档案 #21）
  8. 图先于题拦截：条目内第一张图片行之前必须存在题干文本行——任何情况下题目在图前，
     包括无答案/解析的条目（如 5.4 同模式真题题图集，错误档案 #22）
  9. 多小问分段：同一段落（含引用块聚段）内出现 ≥2 个 (N) 小问标记 = 窝行违例
     （2026-10-22 九年级定稿新增，硬规则 #21，错误档案 #31）
  10. 变式"易错"分段：凡"易错[：:]"不出现在行首 = 未独立成段违例
     （2026-10-22 九年级定稿新增，硬规则 #22，错误档案 #32）
  11. 文档开头骨架（2026-11-15 新增，硬规则 #24，错误档案 #34）：首个非空行必须是
     H1 文档大标题（禁止直接以"第X部分"开头）；前 8 行内必须有副标题行（含"基于 N 份"
     + "逐题分析"）与引言句（"本资料基于"开头）；各级标题编号与名称之间禁止半角空格
     （定稿用全角「　」）
  12. 第一部分知识体系总览审计（2026-12-14 新增，硬规则 #32 收紧版，错误档案 #46/#53）：
     只允许知识点清单 + 关键公式 + 考试方法句。拦截三类：①统计数量词
     （"\d+道[，。；、）]"、"题量"、"份试卷"、"覆盖率"）；②表述黑名单（语言基础/高发区/
     打通/主线/前置关系/三件套/核心判别工具/负系数变向/超前考查/个别学校）；③引号方向
     （后引号 ” 多于前引号 “ = 双后引号连用违例，如 ”xxx”）
docx 模式（--docx）审计已生成的 Word：
  A. 图片尺寸 ≤ 上限（限高 IMG_MAX_H_CM 默认 5cm，宽度兜底 IMG_MAX_W_CM 默认 16cm，错误档案 #24）
  B. 每个条目头段之前有空段落（题目间换行 1 行，小节首条跳过，错误档案 #23）
  C. 图文同段且图在文字之前（pandoc implicit_figures 并段事故，错误档案 #22）
  D. 文档骨架：首段=Heading 1 文档大标题（不得以"第X部分"开头）、前 4 个非空段含
     副标题/引言、Heading 段编号与名称间无半角空格（2026-11-15 新增，硬规则 #24）
  E. 第一部分知识体系总览审计（2026-12-14 新增，硬规则 #32 收紧版）：同 md 第 12 项——
     统计数量词 / 表述黑名单 / 引号方向，按"第一部分…第二部分"标题段界定范围
返回码：0 = 全部通过；1 = 存在违例（逐条打印条目名与行号）
"""
import io, os, re, sys

FORBIDDEN = ['版本：V', 'LaTeX 排版', '原始题图', '配套文件：逐题数据库', '附完整原题',
             '逐条附原题', '题干完整可引', '含题图', '无需回查原卷', '以下给出']
ENTRY_RE = re.compile(r'^\*\*（\d+）|^#### ')          # 3.2/3.3 条目头、变式头
IMG_RE = re.compile(r'^!\[.*\]\(([^)]+)\)')
ANS_RE = re.compile(r'\*\*答案[：:]')

# 第一部分知识体系总览审计（硬规则 #32 收紧版，2026-12-14 八年级定稿）
PART1_BAN = ['语言基础', '高发区', '打通', '主线', '前置关系', '三件套',
             '核心判别工具', '负系数变向', '超前考查', '个别学校']
PART1_STAT_RE = re.compile(r'\d+\s*道[，。；、）]|题量|份试卷|覆盖率|共\s*\d+\s*道')

def part1_span(lines_or_texts):
    """返回第一部分正文在序列中的 (start, end) 下标（不含两端标题行）。
    文本元素为 str 或含 .text 属性的对象均可；md 标题行先剥掉 # 标记再匹配，
    按"第一部分/第二部分"开头的标题界定。"""
    a = b = None
    for i, item in enumerate(lines_or_texts):
        t = item if isinstance(item, str) else (getattr(item, 'text', '') or '')
        t = re.sub(r'^#{1,6}\s*', '', t.strip())
        if re.match(r'^第[一二三四五六七八]+部分', t):
            if t.startswith('第一部分'):
                a = i
            elif a is not None and b is None:
                b = i
                break
    if a is None:
        return None
    return (a + 1, b if b is not None else len(lines_or_texts))

def part1_audit(text, where):
    """对一段文本做第一部分违例扫描，返回违例描述列表。"""
    out = []
    for w in PART1_BAN:
        if w in text:
            out.append(f'{where} 第一部分黑名单表述 "{w}"（硬规则 #32 收紧版）: {text[:50]}')
    m = PART1_STAT_RE.search(text)
    if m:
        out.append(f'{where} 第一部分统计数量词 "{m.group()}"（硬规则 #32）: {text[:50]}')
    if text.count('\u201d') > text.count('\u201c'):
        out.append(f'{where} 第一部分引号方向错误（后引号多于前引号，如 ”xxx” 连用）: {text[:50]}')
    return out

def check_md(md_path):
    lines = io.open(md_path, encoding='utf-8').read().split('\n')
    problems = []

    # 1) $ 配对
    for i, ln in enumerate(lines, 1):
        if ln.count('$') % 2:
            problems.append(f'[L{i}] $ 配对异常: {ln[:60]}')

    # 2) 禁用字面
    joined = '\n'.join(lines)
    for w in FORBIDDEN:
        if w in joined:
            for i, ln in enumerate(lines, 1):
                if w in ln:
                    problems.append(f'[L{i}] 禁用字面 "{w}"')
                    break

    # 3) TXX 残留（排除图片路径 Txx/media）
    for i, ln in enumerate(lines, 1):
        s = re.sub(r'\(T\w+/media/[^)]*\)', '', ln)
        if re.search(r'\bT\d{2}\b', s):
            problems.append(f'[L{i}] TXX 残留: {ln[:60]}')

    # 4) 条目内图片行先于答案行 + 图先于题 + 5) 图片文件存在
    md_dir = os.path.dirname(os.path.abspath(md_path))
    entry = '(文件开头)'
    first_answer = None
    has_question = False      # 距上一张图以来是否出现过题干（题干引用块或条目头）
    for i, ln in enumerate(lines, 1):
        # 条目/章节边界：3.2/3.3 条目头、变式头、各级 md 标题、加粗小节头（**压轴一…**、**同型题图集**…；答案行不重置）
        if ENTRY_RE.match(ln) or (re.match(r'^\*\*', ln) and not ANS_RE.search(ln)):
            entry = ln.strip()[:50]
            first_answer = None
            # 编号条目头（**（N）…**，按模板含题目简述）与典型原题头算题干；
            # 其他加粗行（小节头/变式头/解析引导）重置题干标记
            if re.match(r'^\*\*（\d+）', ln) or ln.startswith('**典型原题'):
                has_question = True
            else:
                has_question = False
        elif re.match(r'^#{1,6} ', ln):
            entry = ln.strip()[:50]
            first_answer = None
            has_question = False   # 章节标题不是题干：标题→图之间必须有条目头/题干引用块
        if ln.startswith('>'):
            has_question = True    # 题干引用块
        if ANS_RE.search(ln) and first_answer is None:
            first_answer = i
        m = IMG_RE.match(ln.strip())
        if m:
            img = m.group(1)
            if not has_question:
                problems.append(f'[L{i}] 条目「{entry}」图片前无题干（题干引用块或条目头必须在图前，图先于题）')
            else:
                has_question = False   # 每张图都要有自己的题干，下一张图重新检查
            if first_answer is not None:
                problems.append(f'[L{i}] 条目「{entry}」图片出现在答案行(L{first_answer})之后')
            if img.startswith('images/'):
                p = os.path.join(md_dir, img)
                if not os.path.exists(p):
                    problems.append(f'[L{i}] 图片不存在: {img}')

    # 6) 独立横线行
    for i, ln in enumerate(lines, 1):
        if re.match(r'^-{3,}\s*$', ln):
            problems.append(f'[L{i}] 独立 --- 横线行')

    # 7) 条目编号连续性：**（N）** 在同一小节内必须 1,2,3,… 连续（错误档案 #21）
    prev_n = None
    run_line = None
    for i, ln in enumerate(lines, 1):
        m = re.match(r'^\*\*（(\d+)）', ln)
        if m:
            n = int(m.group(1))
            if prev_n is not None and n != prev_n + 1:
                problems.append(f'[L{i}] 条目编号不连续：前一「（{prev_n}）」(L{run_line})，此处「（{n}）」')
            if prev_n is None:
                run_line = i
            prev_n = n
        elif re.match(r'^#{1,6} ', ln) or (re.match(r'^\*\*', ln) and not ANS_RE.search(ln)):
            # 小节边界（标题/非答案加粗行）重置编号序列
            prev_n = None
            run_line = None

    # 9) 多小问分段（错误档案 #31，硬规则 #21）：同一段落内出现多个 (N) 小问标记 = 窝行。
    #    md 段落判定：普通行逐行即段；引用块按相邻 `>` 行聚段（`>` 空行分段）。
    #    阈值：引用块（题干）≥2 个 (N) 即违例；普通段（解析等）≥3 个才违例——
    #    "解析：(1)…(2)…"两问短解析在九年级定稿中允许连排（错误档案 #31 正确做法列），
    #    答案行（**答案：(1)…；(2)…**）按用户定稿豁免（紧凑计数是合法形态）。
    SUBQ_RE = re.compile(r'\(\d+\)')
    para_buf, para_start, para_is_quote = [], None, False

    def flush_para(end_i):
        if not para_buf:
            return
        joined = ' '.join(para_buf)
        n_sub = len(SUBQ_RE.findall(joined))
        limit = 2 if para_is_quote else 3
        if n_sub >= limit:
            problems.append(f'[L{para_start}] 小问窝行（同段出现 {n_sub} 个 (N) 标记，须按硬规则 #21 每问独立成段）: '
                            + joined[:120])

    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith('>'):
            body = s[1:].strip()
            if para_start is None:
                para_start, para_buf, para_is_quote = i, [], True
            if body == '':
                flush_para(i)          # `>` 空行 = 引用段结束
                para_start, para_buf, para_is_quote = None, [], False
            else:
                para_buf.append(body)
        else:
            flush_para(i)
            para_start, para_buf, para_is_quote = None, [], False
            if s and not s.startswith(('|', '#', '![', '*', '---', '- ')) and not ANS_RE.search(s):
                # 普通正文段：排除表格/标题/图片/图注/列表行/答案行
                if len(SUBQ_RE.findall(s)) >= 3:
                    problems.append(f'[L{i}] 小问窝行（同段出现多个 (N) 标记，须按硬规则 #21 每问独立成段）: {s[:120]}')
    flush_para(len(lines))

    # 10) 变式"易错"分段（错误档案 #32，硬规则 #22）：易错：… 必须独立成段
    #    （行首允许 **易错： / *易错： 等强调标记；表格行不含"易错[：:]"天然放行）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if re.search(r'易错[：:]', s) and not re.match(r'^(?:\*\*|\*)?易错[：:]', s):
            problems.append(f'[L{i}] "易错"未独立成段（硬规则 #22，须换行另起一段）: {s[:80]}')

    # 11) 文档开头骨架（2026-11-15 新增，硬规则 #24，错误档案 #34）：
    #    首个非空行 = H1 文档大标题；前 8 行内 = 副标题行 + 引言句；标题禁半角空格分隔。
    first_nonempty = next((l for l in lines if l.strip()), '')
    if not first_nonempty.startswith('# '):
        problems.append('文档缺 H1 大标题（首行应为「# {年级}{考型}考点梳理报告」，'
                        '不得直接以部分标题或正文开头）')
    elif re.match(r'^#\s*第[一二三四五六七八]部分', first_nonempty):
        problems.append(f'首行是部分标题而非文档大标题: {first_nonempty[:50]}')
    head8 = '\n'.join(lines[:8])
    if not re.search(r'基于\s*\d+\s*份.*逐题分析', head8):
        problems.append('文档开头缺副标题行（应为「（基于 N 份……试卷逐题分析 · 共 M 题）」）')
    if not any(l.startswith('本资料基于') for l in lines[:8]):
        problems.append('文档开头缺引言句（应为「本资料基于 …… 聚焦四个问题：考什么、怎么考、怎么错、怎么练。」）')
    for i, ln in enumerate(lines, 1):
        if re.match(r'^#{1,6} 第[一二三四五六七八]部分 ', ln) or re.match(r'^#{1,6} \d+\.\d+ ', ln):
            problems.append(f'[L{i}] 标题用半角空格分隔编号（定稿为全角「　」）: {ln[:50]}')

    # 12) 第一部分知识体系总览审计（硬规则 #32 收紧版，错误档案 #46/#53）：
    #     逐行扫统计数量词、黑名单表述、引号方向（范围 = "第一部分…"标题行至"第二部分…"标题行）
    span = part1_span(lines)
    if span is None:
        problems.append('未找到"第一部分"标题行（第一部分知识体系总览缺失？）')
    else:
        for i in range(span[0], span[1]):
            problems.extend(part1_audit(lines[i], f'[L{i+1}]'))

    if problems:
        print(f'共 {len(problems)} 处违例：')
        for p in problems:
            print(' ', p)
        sys.exit(1)
    print('全部通过：$ 配对 / 禁用字面 / TXX / 图片-答案顺序 / 图前有题干 / 图片存在 / 横线 / 编号连续 / 小问分段 / 易错分段 / 文档骨架 / 第一部分审计')

def check_docx(docx_path):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Cm
    problems = []
    doc = Document(docx_path)

    # D) 文档骨架审计（2026-11-15 新增，硬规则 #24，错误档案 #34）：
    #    首段=Heading 1 文档大标题（不得以"第X部分"开头）；前 4 个非空段含副标题/引言；
    #    Heading 段编号与名称间无半角空格。
    texts = [(p.text or '').strip() for p in doc.paragraphs]
    idxs = [i for i, t in enumerate(texts) if t]
    if not idxs:
        problems.append('文档无正文段落，缺文档大标题')
    else:
        first_idx = idxs[0]
        st = doc.paragraphs[first_idx].style
        sname = st.name if st is not None else ''
        first = texts[first_idx]
        if not sname.startswith('Heading'):
            problems.append(f'文档首段不是标题样式（{sname}），缺文档大标题: {first[:40]}')
        elif re.match(r'^第[一二三四五六七八]部分', first):
            problems.append(f'文档首段直接是部分标题，缺文档大标题: {first[:40]}')
        head4 = ' '.join(texts[i] for i in idxs[:4])
        if '逐题分析' not in head4 or '基于' not in head4:
            problems.append('文档开头缺副标题行（应为「（基于 N 份……试卷逐题分析 · 共 M 题）」）')
        if not any(texts[i].startswith('本资料基于') for i in idxs[:4]):
            problems.append('文档开头缺引言句（应为「本资料基于 …… 聚焦四个问题：考什么、怎么考、怎么错、怎么练。」）')
    for p in doc.paragraphs:
        st = p.style.name if p.style is not None else ''
        t = (p.text or '').strip()
        if st.startswith('Heading') or st == 'Title':
            if re.match(r'^第[一二三四五六七八]部分 ', t) or re.match(r'^\d+\.\d+ ', t):
                problems.append(f'标题用半角空格分隔编号（定稿为全角「　」）: {t[:40]}')

    # A) 图片尺寸上限（错误档案 #24；限高为主默认 5cm，宽度仅防溢出兜底 16cm）
    max_w = Cm(float(os.environ.get('IMG_MAX_W_CM', '16')))
    max_h = Cm(float(os.environ.get('IMG_MAX_H_CM', '5')))
    for k, sh in enumerate(doc.inline_shapes, 1):
        w, h = sh.width or 0, sh.height or 0
        if w > max_w or h > max_h:
            problems.append(f'图片#{k} 尺寸超上限: {w/360000:.1f}x{h/360000:.1f}cm（上限 {max_w.cm:.0f}x{max_h.cm:.0f}cm）')

    # 条目头判定（与 style_docx.py 保持一致）
    head_re = re.compile(r'^（\d+）|^典型原题')
    def is_entry_head(p):
        if p.style is None or p.style.name in ('Block Text', 'Quote'):
            return False
        txt = p.text.strip()
        if not txt:
            return False
        first = next((r for r in p.runs if r.text.strip()), None)
        if first is None or not first.bold:
            return False
        return bool(head_re.match(txt)) or ('——代表题：' in txt or '——代表题:' in txt)

    # B) 条目头前空段（错误档案 #23）+ C) 图文同段且图在前（错误档案 #22）
    new_section = True
    paras = list(doc.paragraphs)
    for idx, p in enumerate(paras):
        sname = p.style.name if p.style is not None else ''
        if sname.startswith('Heading') or sname == 'Title':
            new_section = True
            continue
        drawing = p._p.find('.//' + qn('w:drawing'))
        if drawing is not None:
            # C) 图文同段（题图必须独立成段），并注明图在前/图在后（八年级 5.4 并段事故，错误档案 #22）
            if p.text.strip():
                first_run = next((r for r in p.runs if r.text.strip()), None)
                if first_run is not None:
                    dr_el = drawing.getparent() if drawing.getparent().tag == qn('w:r') else drawing
                    pos = '图在前' if list(p._p.iter()).index(dr_el) < list(p._p.iter()).index(first_run._element) else '图在后'
                    problems.append(f'段{idx}「{p.text.strip()[:30]}…」图文同段（{pos}）——题图必须独立成段，题目与图分开放')
            new_section = False if not is_entry_head(p) else new_section
            continue
        if is_entry_head(p):
            if not new_section:
                prev = paras[idx - 1] if idx else None
                if prev is None or prev.text.strip():
                    problems.append(f'条目「{p.text.strip()[:30]}…」前缺空段落（题目间必须换行 1 行）')
            new_section = False

    # E) 第一部分知识体系总览审计（2026-12-14 新增，硬规则 #32 收紧版，错误档案 #46/#53）：
    #    范围按"第一部分…/第二部分…"开头的段落界定，逐段扫统计数量词、黑名单表述、引号方向
    span = part1_span([p.text or '' for p in doc.paragraphs])
    if span is None:
        problems.append('未找到"第一部分"标题段（第一部分知识体系总览缺失？）')
    else:
        for k in range(span[0], span[1]):
            problems.extend(part1_audit(doc.paragraphs[k].text or '', f'段{k}'))

    if problems:
        print(f'docx 审计共 {len(problems)} 处违例：')
        for p in problems:
            print(' ', p)
        sys.exit(1)
    print('docx 审计全部通过：图片尺寸上限 / 条目间空行 / 图文并段 / 文档骨架 / 第一部分审计')

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    if sys.argv[1] == '--docx':
        if len(sys.argv) < 3:
            print(__doc__)
            sys.exit(2)
        check_docx(sys.argv[2])
    else:
        check_md(sys.argv[1])
