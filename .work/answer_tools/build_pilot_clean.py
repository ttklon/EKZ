#!/usr/bin/env python3
"""Заново собранный пилот АДП: спокойная конспективная вёрстка без авторазметки.

Текст берётся из исходных TXT ответов. Разметка ограничена синтаксически
понятными случаями: определения, дословные цитаты, нормативные ссылки,
сроки, предписывающие слова и заранее выбранные для конкретного вопроса
опорные понятия. Случайного выделения отдельных слов нет.
"""
import importlib.util
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("legacy", ROOT / ".work/answer_tools/build_docx_legacy.py")
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)

ANSWERS = ROOT / "Административная деятельность полиции/3. Новые ответы"
QUESTION_LIST = ROOT / "Административная деятельность полиции/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по административной деятельности полиции России.txt"
OUT = ANSWERS / "Пилот АДП.docx"
PILOT = [100, 5, 56, 29]

ABBREV_END = re.compile(r"(?:^|\s)(?:ст|ч|п|подп|абз|гл|г|др|т|рис|им|ул|д|N|[А-ЯЁA-Z])\.$")
PAREN = re.compile(r"\((?:[^()]|\([^()]*\))*\)")
QUOTE = re.compile(r"«[^»]{2,220}»")
CITATION_MARKERS = ("ст.", "ч.", "п.", "подп.", "абз.", "гл.", "Закон", "Инструкц",
                    "Положен", "Кодекс", "Указ", "постановлен", "приказ", "С. ")
ARTICLE_REF = re.compile(
    r"(?<![\w])(?:(?:подп|пп|п|ч|ст)\.\s*\d+(?:[.,]\d+)*|"
    r"стат(?:ья|ье|ьи|ей)\s+\d+[а-я]?|пункт\w*\s+\d+[а-я]?)"
)
ACT_NAME = re.compile(
    r"(?<![\w])(?:"
    r"(?i:Федеральн\w+\s+(?:конституционн\w+\s+)?закон\w*)|"
    r"Конституци(?:я|и|ей|ю)\s+Российской\s+Федерации|"
    r"(?i:(?:Уголовн\w+|Гражданск\w+|Арбитражн\w+|Воздушн\w+|Водн\w+|"
    r"Лесн\w+|Земельн\w+|Жилищн\w+|Семейн\w+|Трудов\w+|"
    r"Бюджетн\w+|Налогов\w+)\s+Кодекс\w*)|"
    r"Кодекс\w*(?:\s+Российской\s+Федерации)?"
    r"(?:\s+об\s+административных\s+правонарушениях)?|"
    r"Закон\w*\s+о\s+(?:полиции|гражданстве|Правительстве|"
    r"безопасности\s+дорожного\s+движения|"
    r"порядке\s+рассмотрения\s+обращений\s+граждан|"
    r"государственном\s+контроле)|"
    r"(?i:Инструкци\w+)|"
    r"Положени\w+\s+о\s+[^,;.()]{1,140}|"
    r"Указ\w*\s+Президента\s+Российской\s+Федерации|"
    r"(?i:приказ\w*\s+МВД\s+России)|"
    r"(?i:постановлени\w+\s+(?:Правительства|Пленума|Президента))|"
    r"(?:УК|УПК|ГК|ГПК|АПК|КАС|КоАП|НК|ТК|СК|ЖК|ЗК|ВК|ВозК|БК|ЛК)\s+РФ"
    r")"
    r"(?:\s+(?:Российской\s+Федерации|РФ))?"
    r"(?:\s+от\s+\d{2}\.\d{2}\.\d{4})?(?:\s+№\s*[\w-]+)?"
    r"(?:\s+«[^»]+»)?"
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
DEFINITION_AFTER = (
    "это ", "принцип", "деятельность", "получение", "присвоение", "проверка",
    "состояние", "система", "орган", "лица", "субъект", "совокупность",
    "меры", "мера", "порядок", "решение", "запрет", "ответственность",
    "основание", "основания", "право", "обязанность", "форма", "часть",
    "результат", "действие", "бездействие", "акт", "требование",
)

# Опорные понятия подобраны по смыслу каждого вопроса. Повторно одно и то
# же понятие в пределах раздела не подсвечивается.
KEY_PATTERNS = {
    100: [
        r"Госавтоинспекци\w*",
        r"Государственн\w+\s+инспекци\w+\s+безопасности\s+дорожного\s+движения",
        r"безопасност\w+\s+дорожного\s+движения",
        r"дорожно-транспортн\w+\s+происшестви\w+",
        r"главн\w+\s+государственн\w+\s+инспектор\w*",
        r"контрол\w*\s+\(надзор\w*\)",
        r"прокурорск\w+\s+надзор\w*",
        r"регистраци\w+\s+автомототранспортн\w+\s+средств",
        r"лицензировани\w+",
        r"специальн\w+\s+звани\w+",
        r"служб\w+\s+в\s+Госавтоинспекции",
        r"розыск\w*\s+угнанных\s+и\s+похищенных",
        r"патрулировани\w+",
        r"сопровождени\w+",
        r"водительск\w+\s+удостоверени\w+",
        r"транспортн\w+\s+средств\w+",
        r"административн\w+\s+правонарушени\w+",
        r"федеральн\w+\s+орган\w+\s+исполнительной\s+власти",
        r"Президент\w*\s+Российской\s+Федерации",
        r"Министерств\w+\s+внутренних\s+дел",
    ],
    5: [
        r"соблюдени\w+\s+и\s+уважени\w+\s+прав\w*\s+и\s+свобод\w+",
        r"прав\w*\s+и\s+свобод\w+",
        r"мер\w*\s+государственного\s+принуждения",
        r"сотрудник\w*\s+полиции",
        r"частн\w+\s+жизн\w+",
        r"восстановлени\w+\s+нарушенных\s+прав",
        r"судебн\w+\s+контрол\w+",
        r"Генеральн\w+\s+прокурор\w*",
        r"прокурор\w*",
        r"обжаловани\w+",
        r"обжалованы",
        r"служебн\w+\s+удоверени\w+",
        r"пытк\w*",
        r"жестокого\s+или\s+унижающего\s+человеческое\s+достоинство\s+обращения",
        r"извинени\w+",
        r"опровержени\w+",
        r"одного\s+месяца",
        r"частн\w+\s+жизн\w+\s+гражданина",
    ],
    56: [
        r"прием\w*\s+заявлени\w+\s+и\s+сообщени\w+",
        r"регистраци\w+\s+заявлени\w+\s+и\s+сообщени\w+",
        r"разрешени\w+\s+заявлени\w+\s+и\s+сообщени\w+",
        r"заявлени\w+\s+и\s+сообщени\w+",
        r"единый\s+учет",
        r"КУСП",
        r"талон\w*-уведомлени\w+",
        r"доследственн\w+\s+проверк\w+",
        r"проверк\w+\s+сообщени\w+\s+о\s+преступлении",
        r"процессуальн\w+\s+решени\w+",
        r"возбуждени\w+\s+уголовного\s+дела",
        r"подследственност\w+",
        r"отказ\w*\s+в\s+приеме\s+заявления",
        r"уведомлени\w+\s+заявителя",
        r"заявител\w+",
        r"дежурн\w+\s+част\w+",
        r"территориальн\w+\s+орган\w+",
        r"уполномоченн\w+\s+должностн\w+\s+лиц\w+",
        r"продлени\w+\s+срока",
        r"срока\s+рассмотрения",
        r"прокурор\w*",
        r"жалоб\w+",
    ],
    29: [
        r"проверк\w+\s+документов\s*,?\s*удостоверяющих\s+личность",
        r"паспорт\w*\s+гражданина\s+Российской\s+Федерации",
        r"паспорт\w*",
        r"документ\w*\s*,?\s*удостоверяющ\w+\s+личность",
        r"удостоверени\w+\s+личности",
        r"подлинност\w+\s+и\s+действительност\w+",
        r"принадлежност\w+\s+предъявителю",
        r"данн\w+\s*,?\s*дающ\w+\s+основания",
        r"розыск\w*",
        r"задержани\w+",
        r"военн\w+\s+билет\w*",
        r"временн\w+\s+удоверени\w+",
        r"водительск\w+\s+удостоверени\w+",
        r"служебн\w+\s+удостоверени\w+",
        r"сотрудник\w*\s+полиции",
        r"административн\w+\s+правонарушени\w+",
        r"уголовн\w+\s+преступлени\w+",
        r"изъяти\w+",
        r"возврат\w+",
        r"осмотр\w+",
    ],
}


def read_titles():
    text = QUESTION_LIST.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    result, current = {}, None
    for raw in text.split("\n"):
        line = raw.strip()
        m = re.match(r"^(\d+)\.\s*(.*)$", line)
        if m:
            current = int(m.group(1))
            result[current] = m.group(2).strip()
        elif current is not None and line:
            result[current] += " " + line
    return {n: re.sub(r"\s+", " ", t).strip() for n, t in result.items()}


def read_answer(number):
    """Возвращает смысловые блоки, не склеивая исходные абзацы."""
    lines = (ANSWERS / f"{number}.txt").read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    blocks, buf = [], []

    def flush():
        if buf:
            blocks.append(("text", re.sub(r"\s+", " ", " ".join(buf)).strip()))
            buf.clear()

    for raw in lines:
        line = raw.strip()
        if not line:
            flush()
            continue
        heading = re.fullmatch(r"\*\*(.+?)\*\*", line)
        if heading:
            flush()
            blocks.append(("heading", heading.group(1).strip()))
        else:
            buf.append(line)
    flush()
    return blocks


def split_sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    result, start, depth, i = [], 0, 0, 0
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
            numeric = ch == "." and i > 0 and j < len(text) and text[i - 1].isdigit() and text[j].isdigit()
            if j < len(text) and not numeric and re.match(r"[А-ЯЁA-Z0-9«]", text[j]):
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
    result, depth = [], 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif ch == symbol and depth == 0:
            result.append(i)
    return result


def split_at(text, positions, keep):
    pieces, start = [], 0
    for pos in positions:
        end = pos + 1 if keep else pos
        pieces.append(text[start:end].strip())
        start = pos + 1
    pieces.append(text[start:].strip())
    return pieces


def split_enumeration(sentence):
    """Только явные перечисления: части отделены ; либо , после двоеточия."""
    colons = top_level_positions(sentence, ":")
    semis = top_level_positions(sentence, ";")
    if colons:
        colon = colons[0]
        stem = sentence[:colon + 1].strip()
        tail = sentence[colon + 1:].strip()
        if len(stem) <= 240 and 20 <= len(tail) <= 1400:
            local_semis = [p - colon - 1 for p in semis if p > colon]
            if len(local_semis) >= 2:
                items = split_at(tail, local_semis, keep=True)
                if len(items) >= 3 and all(len(x) >= 18 for x in items):
                    return stem, items
            commas = top_level_positions(tail, ",")
            if len(commas) >= 2:
                items = split_at(tail, commas, keep=True)
                if (
                    3 <= len(items) <= 12
                    and all(12 <= len(x) <= 240 for x in items)
                    and not any(re.search(r"[.!?]\s+[А-ЯЁA-Z]", x) for x in items)
                ):
                    return stem, items
    if len(sentence) >= 560 and len(semis) >= 2:
        items = split_at(sentence, semis, keep=True)
        if len(items) >= 3 and all(len(x) >= 35 for x in items):
            return items[0], items[1:]
    return None


def is_definition(text):
    head = text[:190]
    if " — " in head:
        before, after = head.split(" — ", 1)
        if 2 <= len(before.split()) <= 14 and after.startswith(DEFINITION_AFTER):
            return True
    if re.match(r"^(.{3,120}?)\s+представляет собой\s+", head, re.IGNORECASE):
        return True
    return False


def mark(props, start, end, name):
    for i in range(max(0, start), min(len(props), end)):
        props[i].add(name)


def inline_props(text, number, section, phrase_seen):
    props = [set() for _ in text]

    # Нормативные ссылки — курсивом, без перекрашивания и уменьшения шрифта.
    for match in PAREN.finditer(text):
        if any(token in match.group(0) for token in CITATION_MARKERS):
            mark(props, match.start(), match.end(), "italic")
    for match in ARTICLE_REF.finditer(text):
        if not all("italic" in props[i] for i in range(match.start(), match.end())):
            mark(props, match.start(), match.end(), "italic")

    # Названия актов и дословные цитаты.
    for match in QUOTE.finditer(text):
        if all("italic" in props[i] for i in range(match.start(), match.end())):
            continue
        before = text[max(0, match.start() - 150):match.start()]
        law_name = re.search(
            r"(?:Федеральн\w*\s+(?:конституционн\w*\s+)?закон\w*|Кодекс\w*|"
            r"Конституци\w*|Указ\w*|Положени\w*|Инструкци\w*|постановлен\w*|"
            r"приказ\w*|Закон\w*)[^.!?]{0,100}$",
            before,
            re.IGNORECASE,
        ) and not re.search(r"[:—]\s*$", before)
        mark(props, match.start(), match.end(), "italic" if law_name else "bold")

    # Полные названия актов вне скобок — тоже курсивная нормативная ссылка.
    for match in ACT_NAME.finditer(text):
        if not all("italic" in props[i] for i in range(match.start(), match.end())):
            mark(props, match.start(), match.end(), "italic")

    # Сроки — полужирным, но не внутри библиографической ссылки.
    for match in DEADLINE.finditer(text):
        if not all("italic" in props[i] for i in range(match.start(), match.end())):
            mark(props, match.start(), match.end(), "bold")

    # Права, обязанности и запреты — подчёркиванием вместе с короткой
    # предписывающей конструкцией, а не только одно служебное слово.
    for match in OPERATIVE.finditer(text):
        if all("italic" in props[i] for i in range(match.start(), match.end())):
            continue
        end = match.end()
        boundary = re.search(r"[;:,.]", text[end:end + 90])
        if boundary:
            end += boundary.start()
        words = list(re.finditer(r"\S+", text[match.end():end]))
        if len(words) > 7:
            end = match.end() + words[6].end()
        if end - match.start() > 85:
            end = match.end()
        mark(props, match.start(), end, "under")

    # Определения: выделяется определяемое понятие, а не начало абзаца целиком.
    definition = re.match(r"^(.{3,140}?)\s+—\s+(.{0,90})", text)
    if definition:
        before, after = definition.group(1), definition.group(2)
        if 2 <= len(before.split()) <= 16 and after.startswith(DEFINITION_AFTER):
            mark(props, 0, definition.end(1), "bold")
    represents = re.match(r"^(.{3,125}?)\s+представляет собой\s+", text, re.IGNORECASE)
    if represents:
        mark(props, 0, represents.end(1), "bold")

    # Заранее отобранные понятия, но не более трёх разных опор на абзац и
    # только первое вхождение каждой. Это смысловые, а не случайные акценты.
    used = 0
    for pattern in KEY_PATTERNS.get(number, []):
        if used >= 3:
            break
        match = re.search(r"(?<![\w])" + pattern + r"(?![\w])", text, re.IGNORECASE)
        if not match:
            continue
        if all("italic" in props[i] for i in range(match.start(), match.end())):
            continue
        mark(props, match.start(), match.end(), "bold")
        used += 1
    return props


def add_rich(par, text, number, section, phrase_seen, lead=""):
    text = legacy.typo(text)
    props = inline_props(text, number, section, phrase_seen)
    if lead:
        end = text.find(lead)
        if end >= 0:
            end += len(lead)
            mark(props, 0, end, "bold")
    start = 0
    current = set(props[0]) if props else set()
    for i in range(1, len(text) + 1):
        value = set(props[i]) if i < len(text) else None
        if value == current:
            continue
        run = par.add_run(text[start:i])
        run.bold = "bold" in current
        run.italic = "italic" in current
        run.underline = "under" in current
        start = i
        current = value if value is not None else set()


def shade(par, fill):
    ppr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def add_paragraph(doc, text, number, section, phrase_seen, kind="normal"):
    par = doc.add_paragraph()
    if kind == "key_definition":
        legacy.para_format(par.paragraph_format, before=8, after=10, left=0.35, first=0)
        par.paragraph_format.right_indent = Cm(0.35)
        legacy.border(par, ("top", "left", "bottom", "right"), size=8, space=6, color="7F7F7F")
        shade(par, "F5F5F5")
    elif kind == "definition":
        legacy.para_format(par.paragraph_format, before=5, after=8, left=0.7, first=0)
        par.paragraph_format.right_indent = Cm(0.2)
        legacy.border(par, ("left",), size=18, space=8, color="7F7F7F")
        shade(par, "F5F5F5")
    elif kind == "stem":
        legacy.para_format(par.paragraph_format, before=6, after=4, left=0.25, first=0, keep=True)
        legacy.border(par, ("bottom",), size=4, space=4, color="BFBFBF")
    else:
        legacy.para_format(par.paragraph_format, before=0, after=7, left=0, first=1.15)
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par.paragraph_format.line_spacing = 1.08
    lead = ""
    if kind == "stem":
        colon = text.find(":")
        if 8 <= colon <= 150:
            lead = text[:colon + 1]
    add_rich(par, text, number, section, phrase_seen, lead=lead)
    return par


def add_item(doc, text, number, section, phrase_seen, level=0):
    par = doc.add_paragraph()
    legacy.para_format(par.paragraph_format, before=0, after=4, left=1.25 + level * 0.75, first=-0.6)
    par.paragraph_format.tab_stops.add_tab_stop(Cm(1.25 + level * 0.75))
    par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par.paragraph_format.line_spacing = 1.05
    marker = par.add_run("–\t")
    marker.bold = True
    lead = ""
    for sep in (" — ", ":"):
        pos = text.find(sep)
        if 8 <= pos <= 58:
            lead = text[:pos + (1 if sep == ":" else 0)]
            break
    add_rich(par, text, number, section, phrase_seen, lead=lead)
    return par


def add_body(doc, number, blocks):
    phrase_seen = set()
    section = 0
    first_anchor = True

    def emit(text, kind="normal"):
        nonlocal first_anchor
        if first_anchor and kind in ("normal", "definition"):
            kind = "key_definition"
            first_anchor = False
        add_paragraph(doc, text, number, section, phrase_seen, kind=kind)

    for kind, text in blocks:
        if kind == "heading":
            section += 1
            phrase_seen = set()
            par = doc.add_paragraph(style="Heading 2")
            run = par.add_run(legacy.typo(text))
            run.bold = True
            legacy.border(par, ("bottom",), size=4, space=4, color="BFBFBF")
            continue
        sentences = split_sentences(text)
        chunk = ""
        for sentence in sentences:
            enum = split_enumeration(sentence)
            definition = is_definition(sentence)
            if enum or definition:
                if chunk:
                    emit(chunk)
                    chunk = ""
                if enum:
                    stem, items = enum
                    add_paragraph(doc, stem, number, section, phrase_seen, kind="stem")
                    for item in items:
                        add_item(doc, item, number, section, phrase_seen)
                else:
                    emit(sentence, "definition")
                continue
            if chunk and len(chunk) + 1 + len(sentence) > 520:
                emit(chunk)
                chunk = sentence
            else:
                chunk = (chunk + " " + sentence).strip()
        if chunk:
            emit(chunk)


def add_toc_entry(doc, number, title):
    par = doc.add_paragraph()
    legacy.para_format(par.paragraph_format, after=4, left=0.85, first=-0.85)
    par.paragraph_format.tab_stops.add_tab_stop(Cm(0.85))
    legacy.link_to_bookmark(par, f"{number}.\t{title}", f"q{number:03d}")


def build():
    titles = read_titles()
    doc = Document()
    legacy.prepare(doc)
    doc.core_properties.title = "Административная деятельность полиции. Пилот"
    doc.core_properties.language = "ru-RU"
    doc.core_properties.author = ""

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(title.paragraph_format, after=6, first=0)
    run = title.add_run("Административная деятельность полиции")
    run.bold = True
    run.font.size = Pt(16)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(subtitle.paragraph_format, after=18, first=0)
    run = subtitle.add_run("Пилот: вопросы 100, 5, 56, 29")
    run.italic = True
    run.font.size = Pt(12)

    toc_title = doc.add_paragraph()
    toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(toc_title.paragraph_format, after=10, first=0)
    run = toc_title.add_run("Содержание")
    run.bold = True

    for n in PILOT:
        add_toc_entry(doc, n, titles[n])

    for n in PILOT:
        doc.add_page_break()
        head = doc.add_paragraph(style="Heading 1")
        run = head.add_run(f"Вопрос {n}. {legacy.typo(titles[n])}")
        run.bold = True
        legacy.bookmark(head, f"q{n:03d}", n)
        add_body(doc, n, read_answer(n))

    doc.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
