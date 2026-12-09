#!/usr/bin/env python3
"""Сборка новых ответов в DOCX в стиле конспекта.

Слова, их порядок и содержание TXT-файлов не меняются. Скрипт только:
* сохраняет исходные абзацы и подзаголовки;
* превращает явные перечисления в пункты;
* настраивает абзацные отступы и красную строку;
* выделяет определения, сроки, права, обязанности и ссылки на нормы.

Использование:
  python .work/answer_tools/build_new_docx.py pilot
  python .work/answer_tools/build_new_docx.py adp
  python .work/answer_tools/build_new_docx.py pilot /tmp/pilot.docx
"""
import importlib.util
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("legacy", ROOT / ".work/answer_tools/build_docx_legacy.py")
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)

QUESTIONS = {
    "adp": ROOT / "Административная деятельность полиции/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по административной деятельности полиции России.txt",
    "up": ROOT / "Уголовное право/1. Примерный перечень вопросов/Примерный перечень вопросов для подготовки к экзамену УП.txt",
    "upp": ROOT / "Уголовно-процессуальное право/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по уголовно-процессуальному праву.txt",
    "krim": ROOT / "Криминалистика/1. Примерный перечень вопросов/Примерный перечень вопросов для подготовки к промежуточной аттестации Криминалистическая тактика.txt",
}
ANSWERS = {
    "adp": ROOT / "Административная деятельность полиции/3. Новые ответы",
    "up": ROOT / "Уголовное право/3. Новые ответы",
    "upp": ROOT / "Уголовно-процессуальное право/3. Новые ответы",
    "krim": ROOT / "Криминалистика/3. Новые ответы",
}
TITLES = {
    "adp": "Административная деятельность полиции",
    "up": "Уголовное право",
    "upp": "Уголовно-процессуальное право",
    "krim": "Криминалистика",
}

ABBREV_END = re.compile(
    r"(?:^|\s)(?:ст|ч|п|подп|абз|гл|г|др|т|рис|им|ул|д|N|[А-ЯЁA-Z])\.$"
)
DEADLINE = re.compile(
    r"(?<![\w])(?:\d+|одного|одной|двух|трех|четырех|пяти|шести|семи|восьми|девяти|десяти|"
    r"одиннадцати|двенадцати|тринадцати|четырнадцати|пятнадцати|шестнадцати|семнадцати|"
    r"восемнадцати|девятнадцати|двадцати|тридцати|сорока|пятидесяти|шестидесяти|"
    r"семидесяти|восьмидесяти|девяноста|ста|двухсот|трехсот)\s+"
    r"(?:(?:рабочих|календарных)\s+)?"
    r"(?:дн(?:я|ей)?|час(?:а|ов)?|сут(?:ки|ок)?|месяц(?:а|ев|е)?|лет|год(?:а|ов)?)(?![\w])",
    re.IGNORECASE,
)
OPERATIVE = re.compile(
    r"(?<![\w])(?:вправе|не\s+вправе|обязан(?:а|ы)?|запрещается|"
    r"не\s+допускается|должен|должны|должна|должно|подлежит|подлежат|"
    r"имеет\s+право|имеют\s+право|имеют\s+обязанность)(?![\w])",
    re.IGNORECASE,
)
PAREN = re.compile(r"\((?:[^()]|\([^()]*\))*\)")
QUOTE = re.compile(r"«[^»]{2,180}»")
ARTICLE_REF = re.compile(
    r"(?<![\w])(?:ст\.|ч\.|п\.|подп\.|стать[яеию]|част[ьи]|пункт\w*|подпункт\w*)"
    r"\s*\d+(?:[.,]\d+)*(?:\s+[А-ЯЁA-Z][^.()]{0,55})?"
)
KEY_TERM = re.compile(
    r"(?<![\w])(?:"
    r"(?P<rights>прав\w*\s+и\s+свобод\w*)|"
    r"(?P<police>полици\w*)|"
    r"(?P<employee>сотрудник\w*\s+полиции)|"
    r"(?P<applicant>заявител\w*)|"
    r"(?P<citizen>граждан\w*)|"
    r"(?P<official>должностн\w*\s+лиц\w*)|"
    r"(?P<mvd>МВД\s+России)|"
    r"(?P<kusp>КУСП)|"
    r"(?P<gibdd>Госавтоинспекци\w*)|"
    r"(?P<passport>паспорт\w*)|"
    r"(?P<statement>заявлени\w*)|"
    r"(?P<report>сообщени\w*)|"
    r"(?P<registration>регистраци\w*)|"
    r"(?P<decision>разрешени\w*)|"
    r"(?P<control>контрол\w*)|"
    r"(?P<supervision>надзор\w*)|"
    r"(?P<responsibility>ответственност\w*)|"
    r"(?P<authority>полномочи\w*)|"
    r"(?P<duty>обязанност\w*)|"
    r"(?P<document>документ\w*)|"
    r"(?P<crime>преступлени\w*)|"
    r"(?P<offense>правонарушени\w*)|"
    r"(?P<incident>происшестви\w*)|"
    r"(?P<traffic>дорожн\w*\s+движени\w*)|"
    r"(?P<safety>безопасност\w*)|"
    r"(?P<vehicle>транспортн\w*\s+средств\w*)|"
    r"(?P<order>порядок\w*)|"
    r"(?P<basis>основани\w*)|"
    r"(?P<law>федеральн\w*\s+закон\w*)|"
    r"(?P<check>провер\w*)|"
    r"(?P<review>рассмотрени\w*)"
    r")(?![\w])",
    re.IGNORECASE,
)
PROCESS_VERB = re.compile(
    r"(?<![\w])(?:"
    r"(?P<accept>принима\w+)|"
    r"(?P<register>регистрир\w+)|"
    r"(?P<consider>рассматрива\w+)|"
    r"(?P<check>провер\w+)|"
    r"(?P<send>направля\w+)|"
    r"(?P<issue>выда\w+)|"
    r"(?P<draw>составля\w+)|"
    r"(?P<carry>осуществля\w+)|"
    r"(?P<ensure>обеспечива\w+)|"
    r"(?P<conduct>проводи\w+)|"
    r"(?P<inform>информиру\w+)|"
    r"(?P<explain>разъясня\w+)|"
    r"(?P<control>контролир\w+)|"
    r"(?P<appeal>обжалу\w+)|"
    r"(?P<forbid>запреща\w+)|"
    r"(?P<deliver>доставля\w+)|"
    r"(?P<detain>задержива\w+)|"
    r"(?P<remove>изыма\w+)|"
    r"(?P<stop>останавлива\w+)|"
    r"(?P<apply>применя\w+)|"
    r"(?P<report>сообща\w+)"
    r")(?![\w])",
    re.IGNORECASE,
)
CITATION_MARKERS = (
    "ст.", "ч.", "п.", "подп.", "абз.", "гл.", "Закон", "Инструкц",
    "Положен", "Кодекс", "Указ", "постановлен", "приказ", "С. ",
)
DEFINITION_AFTER = (
    "это ", "принцип", "деятельность", "получение", "присвоение", "проверка",
    "состояние", "система", "орган", "лица", "субъект", "совокупность",
    "меры", "мера", "порядок", "решение", "запрет", "ответственность",
    "основание", "основания", "право", "обязанность", "форма", "часть",
    "результат", "действие", "бездействие", "акт", "требование",
)

# Спокойная «конспективная» палитра: синие опорные конструкции, красные сроки.
NAVY = "17365D"
BLUE = "1F4E79"
ACCENT = "2F75B5"
PALE_BLUE = "EAF2F8"
PALE_BLUE_2 = "F5F9FD"
GOLD = "9C7A00"
PALE_GOLD = "FFF6DB"
RED = "9C0006"
PALE_RED = "FCE8E6"
GRAY = "595959"
PALE_GRAY = "F3F4F6"
WHITE = "FFFFFF"


def read_questions(path):
    text = path.read_text(encoding="utf-8-sig")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    result = {}
    current = None
    for raw in text.split("\n"):
        line = raw.strip()
        m = re.match(r"^(\d+)\.\s*(.*)$", line)
        if m:
            current = int(m.group(1))
            result[current] = m.group(2).strip()
        elif current is not None:
            # Сохраняем абзацы исходника: пустая строка разделяет смысловые
            # блоки, а обычный перенос строки внутри абзаца остаётся пробелом.
            if line:
                if result[current].endswith("\n"):
                    result[current] += line
                else:
                    result[current] += " " + line
            elif not result[current].endswith("\n"):
                result[current] += "\n"
    cleaned = {}
    for n, text in result.items():
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" *\n+ *", "\n", text)
        cleaned[n] = text.strip()
    return cleaned


def source_blocks(text):
    """Строки-абзацы исходника. Двойные звёздочки — только разметка заголовков."""
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        heading = re.fullmatch(r"\*\*(.+?)\*\*", line)
        if heading:
            yield "heading", heading.group(1).strip()
        else:
            yield "text", re.sub(r"\s+", " ", line).strip()


def split_sentences(text):
    """Делит завершённые предложения вне скобок, не меняя знаки и слова."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    result = []
    start = 0
    depth = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif ch in ".!?" and depth == 0:
            j = i + 1
            while j < len(text) and text[j].isspace():
                j += 1
            # Точка внутри даты, номера статьи или десятичного числа
            # предложением не является: «31.07.2020», «19.17».
            numeric_point = (
                ch == "." and i > 0 and j < len(text)
                and text[i - 1].isdigit() and text[j].isdigit()
            )
            if j < len(text) and not numeric_point and re.match(r"[А-ЯЁA-Z0-9«]", text[j]):
                prefix = text[start:i + 1]
                if not ABBREV_END.search(prefix):
                    result.append(text[start:j].strip())
                    start = j
                    i = j - 1
        i += 1
    if start < len(text):
        result.append(text[start:].strip())
    return [s for s in result if s]


def top_level_positions(text, symbol):
    positions = []
    depth = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif ch == symbol and depth == 0:
            positions.append(i)
    return positions


def split_list_sentence(sentence):
    """Возвращает (вводную часть, пункты) только для явного перечисления."""
    semis = top_level_positions(sentence, ";")
    if not semis:
        return None
    for colon in top_level_positions(sentence, ":"):
        tail_semis = [s for s in semis if s > colon]
        if len(tail_semis) < 1 or len(sentence) - colon < 90:
            continue
        stem = sentence[:colon + 1].strip()
        if len(stem) < 18:
            continue
        tail = sentence[colon + 1:].strip()
        pieces = []
        start = 0
        depth = 0
        for i, ch in enumerate(tail):
            if ch == "(":
                depth += 1
            elif ch == ")" and depth:
                depth -= 1
            elif ch == ";" and depth == 0:
                pieces.append(tail[start:i + 1].strip())
                start = i + 1
        pieces.append(tail[start:].strip())
        pieces = [p for p in pieces if p]
        if len(pieces) >= 2:
            return stem, pieces
    return None


def split_tail(tail):
    pieces = []
    start = 0
    depth = 0
    for i, ch in enumerate(tail):
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif ch == ";" and depth == 0:
            pieces.append(tail[start:i + 1].strip())
            start = i + 1
    pieces.append(tail[start:].strip())
    return [p for p in pieces if p]


def split_inline_enumeration(sentence):
    """Перечень без двоеточия: «Полиция обязана …; …; …»."""
    if len(top_level_positions(sentence, ";")) < 2:
        return None
    patterns = (
        r"^(.*?положения о том, что)\s+(.+)$",
        r"^(.*?\b(?:вправе|обязан(?:а|ы)?|обязаны|подлежит|подлежат|"
        r"являются|составляют|входят))\s+(.+)$",
    )
    for pattern in patterns:
        match = re.match(pattern, sentence)
        if not match:
            continue
        stem, tail = match.group(1).strip(), match.group(2).strip()
        if not (15 <= len(stem) <= 240):
            continue
        pieces = split_tail(tail)
        if len(pieces) >= 3 and all(len(piece) >= 15 for piece in pieces):
            return stem, pieces
    return None


def split_enumeration(sentence):
    return split_list_sentence(sentence) or split_inline_enumeration(sentence)


def is_definition(text):
    head = text[:180]
    if " — " in head:
        before, after = head.split(" — ", 1)
        if 2 <= len(before.split()) <= 14 and after.startswith(DEFINITION_AFTER):
            return True
    match = re.match(r"^(.{3,110}?)\s+представляет собой\s+", head)
    return bool(match)


def shade_paragraph(par, fill):
    ppr = par._p.get_or_add_pPr()
    shd = ppr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        ppr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)


def shade_run(run, fill):
    rpr = run._r.get_or_add_rPr()
    shd = rpr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        rpr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)


def set_color(run, color):
    run.font.color.rgb = RGBColor.from_string(color)


def list_lead_length(text):
    """Естественная опорная часть пункта, которую полезно сделать полужирной."""
    # Короткий пункт не красим целиком: иначе страница превращается
    # в сплошное полужирное полотно. В нём работают внутренние термины,
    # а опорная часть выделяется только при наличии естественного рубежа.
    for sep in (" — ", ":", "."):
        pos = text.find(sep)
        if 8 <= pos <= 55:
            return pos + (1 if sep == "." else 0)
    return 0


def split_semicolon_block(sentence):
    """Длинное перечисление через «;» раскладывается в пункты без потери знаков."""
    if len(sentence) < 560:
        return None
    positions = top_level_positions(sentence, ";")
    if len(positions) < 2:
        return None
    pieces = []
    start = 0
    for pos in positions:
        piece = sentence[start:pos + 1].strip()
        if piece:
            pieces.append(piece)
        start = pos + 1
    tail = sentence[start:].strip()
    if tail:
        pieces.append(tail)
    if len(pieces) < 3 or any(len(piece) < 25 for piece in pieces):
        return None
    return pieces


def add_rich(par, text, lead_bold=False, stem_bold=False, list_lead=False):
    """Добавляет неизменный текст, расставляя визуальные акценты по смыслу.

    В отличие от выделения только начала абзаца здесь размечаются термины,
    нормативные ссылки, процессуальные действия, определения, сроки и
    предписывающие конструкции во всём предложении.
    """
    if not text:
        return
    props = [set() for _ in text]

    def mark(start, end, prop):
        for i in range(max(0, start), min(len(text), end)):
            props[i].add(prop)

    def mark_re(pattern, prop, skip_citation=False):
        for match in pattern.finditer(text):
            if skip_citation and all("citation" in props[i] for i in range(match.start(), match.end())):
                continue
            mark(match.start(), match.end(), prop)

    # Нормативные ссылки: и заключённые в скобки, и встречающиеся в строке.
    for match in PAREN.finditer(text):
        value = match.group(0)
        if any(token in value for token in CITATION_MARKERS):
            mark(match.start(), match.end(), "citation")
    mark_re(ARTICLE_REF, "citation")

    # Названия актов — курсивом; дословные нормативные цитаты — полужирным.
    for match in QUOTE.finditer(text):
        # Всё, что уже находится внутри нормативной ссылки, остаётся
        # курсивной ссылкой и не превращается в отдельную цитату.
        if all("citation" in props[i] for i in range(match.start(), match.end())):
            mark(match.start(), match.end(), "citation")
            continue
        before = text[max(0, match.start() - 130):match.start()]
        act_title = bool(re.search(
            r"(?:Федеральн\w*\s+(?:конституционн\w*\s+)?закон\w*|"
            r"Кодекс\w*|Конституци\w*|Указ\w*|Положени\w*|"
            r"Инструкци\w*|постановлен\w*|приказ\w*|Закон\w*)\s*$",
            before,
            re.IGNORECASE,
        ))
        mark(match.start(), match.end(), "citation" if act_title else "quote")

    mark_re(DEADLINE, "deadline", skip_citation=True)
    mark_re(OPERATIVE, "operative")
    # Повторяющийся термин не красится механически в каждом предложении:
    # в пределах одного абзаца достаточно шести разных смысловых опор.
    seen_terms = set()
    for match in KEY_TERM.finditer(text):
        if all("citation" in props[i] for i in range(match.start(), match.end())):
            continue
        key = match.group(0).lower()
        if key in seen_terms:
            continue
        if len(seen_terms) >= 6:
            break
        seen_terms.add(key)
        mark(match.start(), match.end(), "term")
    mark_re(PROCESS_VERB, "process", skip_citation=True)

    # Подлежащее определения выделяется независимо от места в ответе.
    definition_subject = re.match(r"^(.{3,145}?)\s+—\s+(.{0,80})", text)
    if definition_subject:
        before_words = definition_subject.group(1).split()
        after = definition_subject.group(2)
        if 2 <= len(before_words) <= 14 and after.startswith(DEFINITION_AFTER):
            mark(0, definition_subject.end(1), "lead")
    represents = re.match(r"^(.{3,125}?)\s+представляет собой\s+", text, re.IGNORECASE)
    if represents:
        mark(0, represents.end(1), "lead")

    # Подчёркиванием отмечаются предписывающие слова и ключевые участники.
    for match in re.finditer(
        r"(?<![\w])(?:сотрудник\w*\s+полиции|должностн\w*\s+лиц\w*|"
        r"заявител\w*|Президент\w*\s+(?:Российской\s+Федерации|РФ)|"
        r"Правительств\w*\s+(?:Российской\s+Федерации|РФ)|МВД\s+России)(?![\w])",
        text,
        re.IGNORECASE,
    ):
        if not any("citation" in props[i] for i in range(match.start(), match.end())):
            mark(match.start(), match.end(), "under")
            break

    if list_lead:
        end = list_lead_length(text)
        if end:
            mark(0, end, "lead")
    elif stem_bold:
        colon = text.find(":")
        if 10 <= colon <= 130:
            mark(0, colon + 1, "lead")
        elif colon < 0 and len(text) <= 180:
            mark(0, len(text), "lead")
    elif lead_bold:
        dash = text.find(" — ")
        paren = text.find(" (")
        commas = top_level_positions(text, ",")
        first_sentence_end = min((x for x in (text.find(". "), text.find(": ")) if x >= 0), default=-1)
        if 0 < dash <= 150:
            mark(0, dash, "lead")
        elif 25 <= paren <= 175 and (first_sentence_end < 0 or paren < first_sentence_end):
            mark(0, paren, "lead")
        elif commas and 15 <= commas[0] <= 80 and (first_sentence_end < 0 or commas[0] < first_sentence_end):
            mark(0, commas[0], "lead")
        elif 20 <= first_sentence_end <= 125:
            mark(0, first_sentence_end, "lead")

    start = 0
    current = set(props[0])
    for i in range(1, len(text) + 1):
        value = set(props[i]) if i < len(text) else None
        if value != current:
            run = par.add_run(legacy.typo(text[start:i]))
            lead = "lead" in current
            deadline = "deadline" in current
            operative = "operative" in current
            citation = "citation" in current
            term = "term" in current
            process = "process" in current
            quote = "quote" in current
            underlined = "under" in current
            run.bold = lead or deadline or term or quote
            run.italic = citation or process
            run.underline = operative or underlined
            if lead or quote:
                set_color(run, NAVY)
            elif term:
                set_color(run, "1F1F1F")
            if citation:
                set_color(run, GRAY)
                run.font.size = Pt(12)
            elif process:
                set_color(run, "3F5F6C")
            if deadline:
                set_color(run, RED)
                shade_run(run, PALE_RED)
            if operative:
                set_color(run, BLUE)
            start = i
            current = value if value is not None else set()

def is_rule(text):
    return bool(OPERATIVE.search(text[:220]))


def add_normal(doc, text, definition=False, lead_bold=False):
    par = doc.add_paragraph()
    legacy.para_format(par.paragraph_format, before=0, after=8, left=0, first=0)
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par.paragraph_format.line_spacing = 1.12
    par.paragraph_format.widow_control = True
    rule = is_rule(text)
    if definition:
        par.paragraph_format.left_indent = Cm(0.4)
        par.paragraph_format.right_indent = Cm(0.25)
        par.paragraph_format.space_before = Pt(6)
        par.paragraph_format.space_after = Pt(8)
        shade_paragraph(par, PALE_BLUE)
        legacy.border(par, "left", size=22, space=7, color=ACCENT)
        legacy.border(par, ("top", "bottom", "right"), size=4, space=5, color="C9D8E8")
    elif rule:
        par.paragraph_format.first_line_indent = Cm(1.25)
        par.paragraph_format.left_indent = Cm(0.2)
        par.paragraph_format.right_indent = Cm(0.15)
        shade_paragraph(par, PALE_GOLD)
        legacy.border(par, "left", size=16, space=6, color=GOLD)
    else:
        par.paragraph_format.first_line_indent = Cm(1.1)
    add_rich(par, text, lead_bold=lead_bold)
    return par


def add_list_stem(doc, text):
    par = doc.add_paragraph()
    legacy.para_format(par.paragraph_format, before=7, after=4, left=0.25, first=0)
    par.paragraph_format.right_indent = Cm(0.15)
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par.paragraph_format.line_spacing = 1.04
    par.paragraph_format.keep_with_next = True
    shade_paragraph(par, PALE_BLUE)
    legacy.border(par, "left", size=18, space=6, color=ACCENT)
    add_rich(par, text, stem_bold=True)
    return par


def add_list_item(doc, text, index=0):
    par = doc.add_paragraph()
    legacy.para_format(par.paragraph_format, before=0, after=4, left=1.15, first=-0.6)
    par.paragraph_format.right_indent = Cm(0.1)
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par.paragraph_format.line_spacing = 1.04
    par.paragraph_format.tab_stops.add_tab_stop(Cm(1.15))
    if index % 2 == 1:
        shade_paragraph(par, PALE_BLUE_2)
    marker = par.add_run("–\t")
    marker.bold = True
    set_color(marker, ACCENT)
    add_rich(par, text, list_lead=True)
    return par


def add_text_block(doc, text):
    sentences = split_sentences(text)
    i = 0
    first_in_block = True
    while i < len(sentences):
        parsed = split_enumeration(sentences[i])
        if parsed:
            stem, items = parsed
            add_list_stem(doc, stem)
            for index, item in enumerate(items):
                add_list_item(doc, item, index)
            i += 1
            first_in_block = False
            continue
        if is_definition(sentences[i]):
            add_normal(doc, sentences[i], definition=True, lead_bold=False)
            i += 1
            first_in_block = False
            continue
        semicolon_items = split_semicolon_block(sentences[i])
        if semicolon_items:
            add_list_stem(doc, semicolon_items[0])
            for index, item in enumerate(semicolon_items[1:]):
                add_list_item(doc, item, index)
            i += 1
            first_in_block = False
            continue
        chunk = sentences[i]
        i += 1
        while i < len(sentences) and not split_enumeration(sentences[i]) and not is_definition(sentences[i]):
            nxt = sentences[i]
            # Абзац остаётся смысловым фрагментом, а не полотном на 800–1500
            # знаков. Новая мысль, вводный оборот или превышение ориентира
            # начинают следующий абзац с красной строки.
            new_thought = re.match(
                r"^(?:Кроме того|Вместе с тем|При этом|Однако|Также|"
                r"В соответствии|Согласно|В случае|В целях|Порядок|"
                r"Основани\w*|Сотрудник\w*|Запрещается|Не допускается|"
                r"Таким образом|Следовательно|Одновременно|После|До)\b",
                nxt,
                re.IGNORECASE,
            )
            if len(chunk) + 1 + len(nxt) > 560:
                break
            if len(chunk) >= 280 and new_thought:
                break
            chunk += " " + nxt
            i += 1
        # Основной акцент теперь распределён внутри всего абзаца, поэтому
        # дополнительно красить его начало не требуется.
        add_normal(doc, chunk, definition=False, lead_bold=False)
        first_in_block = False


def add_body(doc, text):
    section_number = 0
    for kind, value in source_blocks(text):
        if kind == "heading":
            section_number += 1
            add_section_heading(doc, value, number=section_number)
        else:
            add_text_block(doc, value)


def add_section_heading(doc, text, number=None):
    par = doc.add_paragraph(style="Heading 2")
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    par.paragraph_format.left_indent = Cm(0.2)
    par.paragraph_format.right_indent = Cm(0.15)
    par.paragraph_format.space_before = Pt(12)
    par.paragraph_format.space_after = Pt(6)
    par.paragraph_format.keep_with_next = True
    shade_paragraph(par, PALE_BLUE)
    legacy.border(par, "left", size=20, space=6, color=ACCENT)
    legacy.border(par, "bottom", size=5, space=4, color="B4C6E7")
    if number is not None:
        number_run = par.add_run(f"{number}. ")
        number_run.bold = True
        set_color(number_run, ACCENT)
    title_run = par.add_run(legacy.typo(text))
    title_run.bold = True
    set_color(title_run, NAVY)
    return par


def add_question_heading(doc, number, title):
    par = doc.add_paragraph(style="Heading 1")
    par.paragraph_format.page_break_before = False
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    par.paragraph_format.left_indent = Cm(0.25)
    par.paragraph_format.right_indent = Cm(0.2)
    par.paragraph_format.space_before = Pt(0)
    par.paragraph_format.space_after = Pt(12)
    par.paragraph_format.keep_with_next = True
    shade_paragraph(par, NAVY)
    legacy.border(par, ("left", "bottom"), size=18, space=6, color=GOLD)
    number_run = par.add_run(legacy.typo(f"Вопрос {number}. "))
    number_run.bold = True
    number_run.font.size = Pt(16)
    set_color(number_run, WHITE)
    title_run = par.add_run(legacy.typo(title))
    title_run.bold = True
    title_run.font.size = Pt(15)
    set_color(title_run, WHITE)
    legacy.bookmark(par, f"q{number:03d}", number)
    return par


def add_toc_entry(doc, number, title):
    par = doc.add_paragraph()
    legacy.para_format(par.paragraph_format, after=4, left=0.85, first=-0.85)
    par.paragraph_format.tab_stops.add_tab_stop(Cm(0.85))
    legacy.link_to_bookmark(par, f"{number}.\t{title}", f"q{number:03d}")
    nodes = par._p.findall(".//" + legacy.qn("w:t"))
    if nodes:
        num, heading = nodes[-1].text.split("\t", 1)
        nodes[-1].text = num
        tab = legacy.OxmlElement("w:tab")
        nodes[-1].addnext(tab)
        text_node = legacy.OxmlElement("w:t")
        text_node.set(legacy.qn("xml:space"), "preserve")
        text_node.text = heading
        tab.addnext(text_node)
    return par


def build(code, numbers=None, out=None):
    questions = read_questions(QUESTIONS[code])
    folder = ANSWERS[code]
    if numbers is None:
        numbers = sorted(int(p.stem) for p in folder.glob("*.txt") if p.stem.isdigit())
    assert numbers, "нет ответов"
    missing = [n for n in numbers if n not in questions or not (folder / f"{n}.txt").exists()]
    assert not missing, f"нет вопросов или ответов: {missing}"

    doc = Document()
    legacy.prepare(doc)
    legacy.style_fonts(doc.styles["Title"], 18, bold=True)
    doc.core_properties.title = f"{TITLES[code]}. Ответы на вопросы"
    doc.core_properties.language = "ru-RU"
    doc.core_properties.author = ""

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.add_runs(title, TITLES[code])
    for run in title.runs:
        set_color(run, NAVY)
    legacy.border(title, "bottom", size=12, space=7, color=GOLD)
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(subtitle.paragraph_format, after=18, first=0)
    legacy.add_runs(subtitle, "//" + ("Пилотные ответы" if len(numbers) < 10 else "Ответы на вопросы") + "//")
    for run in subtitle.runs:
        set_color(run, ACCENT)

    toc_head = add_section_heading(doc, "Содержание")
    toc_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_head.paragraph_format.page_break_before = False
    for n in numbers:
        add_toc_entry(doc, n, questions[n])
    doc.add_page_break()

    for i, n in enumerate(numbers):
        if i:
            doc.add_page_break()
        add_question_heading(doc, n, questions[n])
        add_body(doc, (folder / f"{n}.txt").read_text(encoding="utf-8"))

    out = Path(out) if out else folder / f"{TITLES[code]}. Ответы на вопросы.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    output = sys.argv[2] if len(sys.argv) > 2 else None
    if mode == "pilot":
        print(build("adp", [100, 5, 56, 29], output or ROOT / "Административная деятельность полиции/3. Новые ответы/Пилот АДП.docx"))
    else:
        print(build(mode, out=output))