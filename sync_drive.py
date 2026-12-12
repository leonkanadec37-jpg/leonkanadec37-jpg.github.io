#!/usr/bin/env python3
"""
Livi Jewelry - Автоматическая синхронизация товаров из Google Drive или локальной папки.
Включает автоматическое обнаружение дубликатов по фото (perceptual diff) и названию.

Использование:
    python sync_drive.py "https://drive.google.com/drive/folders/ID" [--commit] [--push]
    python sync_drive.py --local-folder "path/to/folder" [--commit] [--push]
"""

import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))
import re
import io
import json
import shutil
import argparse
import subprocess
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

TRANSLIT_MAP = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
    'і': 'i', 'ң': 'n', 'ғ': 'g', 'ү': 'u', 'ұ': 'u', 'қ': 'k', 'ө': 'o', 'һ': 'h'
}

EXCLUSIONS_FILE = "excluded_products.json"

def load_exclusions():
    """Список товаров, намеренно удаленных с сайта (не добавлять повторно при синхронизации)."""
    try:
        with open(EXCLUSIONS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "drive_ids": set(data.get("drive_ids", [])),
            "title_keywords": [k.lower() for k in data.get("title_keywords", [])],
        }
    except FileNotFoundError:
        return {"drive_ids": set(), "title_keywords": []}
    except Exception as e:
        print(f"[WARN] Не удалось прочитать {EXCLUSIONS_FILE}: {e}")
        return {"drive_ids": set(), "title_keywords": []}

def get_exclusion_reason(raw_title, drive_id=None):
    excl = load_exclusions()
    if drive_id and drive_id in excl["drive_ids"]:
        return f"drive_id {drive_id} в {EXCLUSIONS_FILE}"
    t = (raw_title or "").lower()
    for kw in excl["title_keywords"]:
        if kw and kw in t:
            return f"ключевое слово «{kw}» в {EXCLUSIONS_FILE}"
    return None

def slugify(text):
    text = text.lower().strip()
    result = []
    for char in text:
        if char in TRANSLIT_MAP:
            result.append(TRANSLIT_MAP[char])
        elif char.isalnum():
            result.append(char)
        elif char in (' ', '-', '_'):
            result.append('-')
    slug = ''.join(result)
    slug = re.sub(r'-+', '-', slug).strip('-')
    return slug or 'tovar'

def get_image_fingerprint(image_path):
    """32x32 grayscale fingerprint для быстрого сравнения схожести изображений"""
    try:
        with Image.open(image_path) as im:
            im = ImageOps.exif_transpose(im).convert('L').resize((32, 32), Image.Resampling.LANCZOS)
            # Избегаем getdata deprecation warning в новых Pillow
            return list(getattr(im, 'get_flattened_data', im.getdata)())
    except Exception as e:
        return None

def compute_diff(fp1, fp2):
    if not fp1 or not fp2 or len(fp1) != len(fp2):
        return 999.0
    return sum(abs(a - b) for a, b in zip(fp1, fp2)) / len(fp1)

def normalize_title(title):
    return re.sub(r'[\s\W_]+', '', title.lower())

def _save_optimized_webp(src_path, target, max_w=1440, max_h=1920, quality=82):
    """Приводит изображение к стандарту каталога (EXIF-ориентация, max 1440x1920, WebP)."""
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info):
            im = im.convert('RGBA')
        else:
            im = im.convert('RGB')

        w, h = im.size
        if w > max_w or h > max_h:
            im.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)

        im.save(target, "WEBP", quality=quality, method=6)

def get_optimized_fingerprint(src_path, max_w=1440, max_h=1920, quality=82):
    """Fingerprint после конвертации в WebP — устраняет ложные расхождения с assets/*.webp."""
    try:
        buf = io.BytesIO()
        _save_optimized_webp(src_path, buf, max_w=max_w, max_h=max_h, quality=quality)
        buf.seek(0)
        return get_image_fingerprint(buf)
    except Exception:
        return None

def optimize_image(src_path, dst_path, max_w=1440, max_h=1920, quality=82):
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    _save_optimized_webp(src_path, dst_path, max_w=max_w, max_h=max_h, quality=quality)

def format_num(n):
    return f"{n:,}".replace(',', ' ')

def log_warning(msg):
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] [WARN] {msg}\n"
    print(f"[WARN] {msg}")
    try:
        with open("sync_warnings.log", "a", encoding="utf-8") as f:
            f.write(formatted)
    except Exception as e:
        print(f"[ERROR] Не удалось записать в sync_warnings.log: {e}")

def parse_item_info(raw_title):
    raw = raw_title.strip()
    
    # Игнорируем видео и не-товары
    if 'не товар' in raw.lower() or raw.lower().endswith(('.mp4', '.mov')) or 'video' in raw.lower():
        return None

    # Убираем расширение изображения и лишний суффикс '_' (например, '_.png', '_.heif')
    raw = re.sub(r'[_\s]*(?:\.(?:jpg|jpeg|png|webp|heic|heif|mpo))?[_\s]*$', '', raw, flags=re.IGNORECASE).strip()

    note = ""
    if "под заказ" in raw.lower():
        note = " (под заказ)"
    
    clean_raw = re.sub(r'\s*\(\s*под заказ\s*\)\s*', '', raw, flags=re.IGNORECASE).strip()

    # Заменяем точки-разделители между элементами: "36000 тенге. Серьги" -> "36000 тенге, Серьги"
    s = re.sub(r'(\d+[\.\s]?\d{3})\.\s*(тг|тенге)', r'\1 \2', clean_raw, flags=re.IGNORECASE)
    s = re.sub(r'(\d+[\.\s]?\d{3}\s*(?:тг|тенге)?)\.\s+([А-ЯA-Z])', r'\1, \2', s)

    # Разбиваем по запятым
    chunks = [c.strip() for c in re.split(r'[,;]', s) if c.strip()]
    
    elements = []
    for ch in chunks:
        p_match = re.search(r'(\d+[\.\s]?\d{3})\s*(?:тг|тенге|\.)?', ch, flags=re.IGNORECASE)
        if p_match:
            price_num = int(re.sub(r'\D', '', p_match.group(1)))
            if price_num > 0:
                name = ch[:p_match.start()] + ch[p_match.end():]
                name = re.sub(r'(?:тг|тенге|\.|\-|–|—)', ' ', name, flags=re.IGNORECASE).strip()
                name = re.sub(r'^(?:и|\+)\s+', '', name, flags=re.IGNORECASE).strip()
                if name:
                    elements.append((name, price_num))

    if len(elements) == 1 and len(chunks) > 1:
        clean_name = re.sub(r'\s*\.?\s*\d+[\.\s]?\d*\s*(?:тг|тенге|\.)?.*$', '', clean_raw, flags=re.IGNORECASE).strip()
        if clean_name:
            elements = [(clean_name, elements[0][1])]

    if not elements:
        p_match = re.search(r'(\d+[\.\s]?\d{3})', raw)
        if not p_match:
            log_warning(f"Файл '{raw_title}' пропущен: отсутствует цена в названии или опечатка (не найдены цифры стоимости).")
            return None
        price_num = int(re.sub(r'\D', '', p_match.group(1)))
        if price_num <= 0:
            log_warning(f"Файл '{raw_title}' пропущен: невалидная цена {price_num} KZT.")
            return None
        clean_name = re.sub(r'\s*\.?\s*\d+[\.\s]?\d*\s*(?:тг|тенге|\.)?.*$', '', raw, flags=re.IGNORECASE).strip()
        elements.append((clean_name or raw, price_num))

    if not elements or any(p <= 0 for _, p in elements):
        log_warning(f"Файл '{raw_title}' пропущен: элементы содержат некорректную цену.")
        return None

    if len(elements) == 1:
        elem_name, elem_price = elements[0]
        if elem_name.lower().startswith('коле '):
            elem_name = 'Колье ' + elem_name[5:]
        elem_name = elem_name[0].upper() + elem_name[1:] if elem_name else ""
        elem_name = re.sub(r'\s+', ' ', elem_name).strip(' .')
        title = elem_name + note
        if title.lower().startswith('коле '):
            title = 'Колье ' + title[5:]
        display_price = elem_price
        
        t_low = title.lower()
        if 'браслет' in t_low:
            category = 'Bracelets'
        elif 'комплект' in t_low or 'гарнитур' in t_low:
            category = 'Sets'
        elif 'сотуар' in t_low or 'украшение из' in t_low:
            category = 'Lariats'
        elif 'цепь' in t_low:
            category = 'Chains'
        elif 'серьг' in t_low or 'пусет' in t_low:
            category = 'Earrings'
        elif 'кольц' in t_low or 'перстен' in t_low:
            category = 'Rings'
        else:
            category = 'Necklaces'
            
        description = f"{elem_name} — {format_num(elem_price)} тг{note}."
    else:
        total_price = sum(p for _, p in elements)
        category = 'Sets'
        
        # Очищаем названия отдельных элементов от повторов "комплект...", "сет..."
        cleaned_elements = []
        item_words = ('колье', 'браслет', 'серьги', 'пусет', 'кольцо', 'булавк', 'цепь', 'сотуар', 'чокер', 'ожерель', 'бусы', 'кулон', 'подвеск')
        for idx, (name, p) in enumerate(elements):
            # Убираем "Комплект из натуральных камней Колье" -> "Колье из натуральных камней"
            n_clean = re.sub(
                r'^(?:комплект|сет|гарнитур)\s+из\s+(.*?)\s+(колье|браслет|серьги|кольцо|булавка|цепь|сотуар|чокер)',
                r'\2 из \1',
                name,
                flags=re.IGNORECASE
            )
            # Убираем префикс "Комплект: ..." или "Комплект ..."
            n_clean = re.sub(r'^(?:комплект|сет|гарнитур)\s*:\s*', '', n_clean, flags=re.IGNORECASE)
            n_clean = re.sub(r'^(?:комплект|сет|гарнитур)\s+', '', n_clean, flags=re.IGNORECASE)
            n_clean = re.sub(r'\s+', ' ', n_clean).strip(' .:,;-')
            if idx == 0 and n_clean and not any(w in n_clean.lower() for w in item_words):
                if n_clean.lower().startswith('из '):
                    n_clean = 'Колье ' + n_clean[0].lower() + n_clean[1:]
                else:
                    n_clean = 'Колье из ' + n_clean[0].lower() + n_clean[1:]
            n_clean = n_clean[0].upper() + n_clean[1:] if n_clean else name
            cleaned_elements.append((n_clean, p))
        elements = cleaned_elements

        # Формируем естественное название без приставки "Комплект:" (Вариант 3)
        elem_names_lower = [e[0].lower() for e in elements]
        if any('клубничк' in n for n in elem_names_lower):
            title = "Колье «Клубнички» и розовый кварц с жемчугом" + note
        elif len(elements) == 2:
            first = elements[0][0]
            second = elements[1][0][0].lower() + elements[1][0][1:] if elements[1][0] else ""
            if ' и ' in first.lower():
                title = f"{first}, {second}" + note
            else:
                title = f"{first} и {second}" + note
        elif len(elements) > 2:
            first = elements[0][0]
            rest = [e[0][0].lower() + e[0][1:] if e[0] else "" for e in elements[1:]]
            title = f"{first}, {', '.join(rest)}" + note
        else:
            title = elements[0][0] + note
            
        # Защита от любых остаточных тавтологий "Комплект: Комплект", "Комплект:"
        title = re.sub(r'^(?:комплект|сет|гарнитур)\s*:\s*(?:комплект|сет|гарнитур)?\s*', '', title, flags=re.IGNORECASE)
        title = re.sub(r'^(?:комплект|сет|гарнитур)\s*:\s*', '', title, flags=re.IGNORECASE)
        title = title[0].upper() + title[1:]
        title = re.sub(r'\s+', ' ', title).strip(' .:,;-')
        
        desc_parts = []
        for name, p in elements:
            n_clean = name[0].upper() + name[1:] if name else ""
            n_clean = re.sub(r'\s+', ' ', n_clean).strip(' .:,;-')
            desc_parts.append(f"{n_clean} — {format_num(p)} тг")
        
        items_str = ", ".join(desc_parts)
        description = f"В комплекте: {items_str}. Полная стоимость комплекта — {format_num(total_price)} тг{note}. Каждое изделие можно приобрести по отдельности или полным сетом."
        display_price = total_price

    mats = detect_materials(title, description)
    return {
        'title': title,
        'category': category,
        'display_price': display_price,
        'description': description,
        'materials': mats,
        'elements': elements
    }

def detect_materials(title, description=""):
    text = (title + " " + description).lower()
    mats = []
    if 'жемчуг' in text: mats.append('Натуральный жемчуг')
    if 'малахит' in text: mats.append('Натуральный малахит')
    if 'агат' in text: mats.append('Натуральный агат')
    if 'гранат' in text: mats.append('Натуральный гранат')
    if 'аметист' in text: mats.append('Натуральный аметист')
    if 'кварц' in text: mats.append('Розовый кварц')
    if 'жадеит' in text: mats.append('Натуральный жадеит')
    if 'тигров' in text: mats.append('Тигровый глаз')
    if 'бирюз' in text: mats.append('Натуральная бирюза')
    if 'коралл' in text: mats.append('Натуральный коралл')
    if 'яшм' in text: mats.append('Яшма')
    if 'флюорит' in text: mats.append('Натуральный флюорит')
    if 'циркон' in text: mats.append('Цирконы')
    if 'гематит' in text: mats.append('Гематит')
    if 'авантюрин' in text: mats.append('Натуральный авантюрин')
    if 'чешск' in text: mats.append('Чешское стекло')
    elif 'стекл' in text: mats.append('Ювелирное стекло')
    if 'хрустал' in text: mats.append('Горный хрусталь')
    if 'амазонит' in text: mats.append('Амазонит')
    if 'лунн' in text: mats.append('Лунный камень')
    if 'лазурит' in text: mats.append('Лазурит')
    if 'позолот' in text or 'золот' in text: mats.append('Позолота')
    
    mats.append('Ювелирный сплав')
    return list(dict.fromkeys(mats))

def generate_default_sku(pid):
    num_match = re.search(r'\d+', str(pid))
    num = int(num_match.group(0)) if num_match else 1
    return f"LIVI-{num:02d}"

def generate_default_keywords(title, category, materials=None):
    t_clean = re.sub(r'\(под заказ\)', '', title, flags=re.I).strip()
    t_clean = re.sub(r'^(?:комплект|сет|гарнитур)\s*:\s*(?:комплект|сет|гарнитур)?\s*', '', t_clean, flags=re.I).strip()
    t_clean = re.sub(r'^(?:комплект|сет|гарнитур)\s*:\s*', '', t_clean, flags=re.I).strip()
    mats = materials or []
    stones = [m for m in mats if not any(w in m.lower() for w in ['сплав', 'позолота', 'фурнитура'])]
    
    kws = [
        f"{t_clean.lower()} купить",
        f"{t_clean.lower()} Астана",
        f"{t_clean.lower()} Алматы",
        f"украшения ручной работы Казахстан",
        f"авторские украшения из натуральных камней"
    ]
    if stones:
        st_name = stones[0].lower()
        kws.append(f"украшения из {st_name} купить Казахстан")
    if category == 'Sets':
        kws.append("ювелирный комплект с натуральными камнями купить")
        kws.append("авторский комплект украшений ручной работы Астана")
    elif category == 'Bracelets':
        kws.append("браслет из натуральных камней купить Алматы")
    elif category == 'Chains':
        kws.append("цепь с барочным жемчугом купить Казахстан")
    elif category == 'Lariats':
        kws.append("сотуар из натуральных камней ручной работы")
    elif category == 'Earrings':
        kws.append("серьги ручной работы купить Казахстан")
        kws.append("дизайнерские серьги из натуральных камней")
        kws.append("серьги ручной работы Астана Алматы")
    elif category == 'Rings':
        kws.append("кольцо с натуральными камнями купить")
        kws.append("авторское кольцо ручной работы Астана")
        kws.append("кольцо с натуральным камнем Алматы")
        kws.append("кольцо ручной работы Казахстан")
    else:
        kws.append("авторское колье с натуральным жемчугом Астана")

    return list(dict.fromkeys(kws))

def generate_default_specs(title, category, materials=None):
    mats = materials or ["Натуральный жемчуг", "Ювелирный сплав"]
    mats_str = ", ".join(mats)
    
    if category == 'Sets':
        type_ru = "Комплект украшений ручной работы"
        length_size = "Размеры уточняйте у мастера в WhatsApp"
        clasp = "Надежные ювелирные карабины и гипоаллергенные замки"
    elif category == 'Bracelets':
        type_ru = "Многорядный браслет из натуральных камней"
        length_size = "16–19 см (регулируемая застежка)"
        clasp = "Ювелирный карабин с удлинительной цепочкой"
    elif category == 'Chains':
        type_ru = "Фактурная цепь с авторской подвеской"
        length_size = "42–48 см (регулируемая удлинительная цепочка)"
        clasp = "Ювелирный замок-тогл или карабин"
    elif category == 'Lariats':
        type_ru = "Украшение-сотуар ручной работы"
        length_size = "80–90 см (трансформер, можно носить в 1 или 2 оборота)"
        clasp = "Разъемный замок-карабин трансформер"
    elif category == 'Earrings':
        if 'пусет' in str(title).lower():
            type_ru = "Серьги-пусеты ручной работы"
            length_size = "Миниатюрный размер (аккуратная посадка на мочке уха)"
            clasp = "Гипоаллергенные пусеты-заглушки (надежная фиксация)"
        else:
            type_ru = "Дизайнерские серьги ручной работы"
            length_size = "Комфортная длина 2.5–4.5 см (легкая удобная посадка на мочке уха)"
            clasp = "Гипоаллергенный ювелирный замок / швензы со стойким покрытием"
    elif category == 'Rings':
        type_ru = "Дизайнерское кольцо ручной работы"
        length_size = "Универсальный регулируемый размер (16–19) / комфортная посадка"
        clasp = "Анатомическая открытая или замкнутая шинка"
    else:
        type_ru = "Дизайнерское колье ручной работы"
        length_size = "40–45 см (регулируемая удлинительная цепочка)"
        clasp = "Ювелирный карабин с удлинителем"

    hardware = "Гипоаллергенный ювелирный сплав со стойким покрытием (родий / позолота)"
    packaging = "Фирменная подарочная шкатулка и бархатный мешочек Livi Jewelry"
    stones_detail = f"Отборные природные минералы ({mats_str}), авторская селекция камней"

    return {
        "type_ru": type_ru,
        "stones_detail": stones_detail,
        "hardware": hardware,
        "length_size": length_size,
        "clasp": clasp,
        "packaging": packaging
    }

def generate_rich_description(title, category, price, elements=None, base_desc=""):
    note = " (под заказ)" if "под заказ" in str(title).lower() else ""
    is_set = category == 'Sets' or (elements and len(elements) > 1)
    
    if is_set and elements and len(elements) > 1:
        desc_parts = [f"{name} — {format_num(p)} тг" for name, p in elements]
        items_str = ", ".join(desc_parts)
        total_p = sum(p for _, p in elements)
        desc = (
            f"В комплекте: {items_str}. Полная стоимость комплекта — {format_num(total_p)} тг{note}. "
            f"Каждое изделие можно приобрести по отдельности или полным сетом. "
            f"Изысканный авторский комплект ручной работы из отборных натуральных камней. "
            f"Стойкая гипоаллергенная фурнитура комфортна для чувствительной кожи и не темнеет. "
            f"Фирменная подарочная упаковка Livi Jewelry."
        )
    elif is_set:
        clean_title = re.sub(r'\(под заказ\)', '', title, flags=re.I).strip()
        desc = (
            f"Эксклюзивный авторский сет: {clean_title}. Полная стоимость — {format_num(price)} тг{note}. "
            f"Каждое изделие сета можно приобрести по отдельности или полным комплектом. "
            f"Украшения выполнены из отборных натуральных минералов и жемчуга с выразительным природным блеском. "
            f"Гипоаллергенная фурнитура со стойким родированием или позолотой не вызывает раздражения. "
            f"Подарочная шкатулка Livi Jewelry."
        )
    elif category == 'Earrings':
        clean_title = re.sub(r'\(под заказ\)', '', title, flags=re.I).strip()
        desc = (
            f"Дизайнерские серьги ручной работы: {clean_title}. Выполнены из отборных натуральных минералов "
            f"высокого качества селекции с природным сиянием и неповторимой текстурой. "
            f"Гипоаллергенные ювелирные швензы со стойким защитным покрытием не темнеют и комфортны для чувствительной кожи. "
            f"Комфортный легкий вес для ежедневной носки и быстрая бережная доставка по Казахстану. "
            f"Фирменная подарочная шкатулка и бархатный мешочек Livi Jewelry."
        )
    elif category == 'Rings':
        clean_title = re.sub(r'\(под заказ\)', '', title, flags=re.I).strip()
        desc = (
            f"Дизайнерское кольцо ручной работы: {clean_title}. Выполнено из отборных натуральных минералов "
            f"высокого качества селекции с природным сиянием и неповторимой текстурой. "
            f"Гипоаллергенный ювелирный сплав со стойким защитным покрытием не темнеет и комфортен для чувствительной кожи. "
            f"Удобная посадка на пальце и быстрая бережная доставка по Казахстану. "
            f"Фирменная подарочная шкатулка и бархатный мешочек Livi Jewelry."
        )
    else:
        clean_title = re.sub(r'\(под заказ\)', '', title, flags=re.I).strip()
        desc = (
            f"Авторское украшение ручной работы: {clean_title}. Выполнено из отборных натуральных минералов "
            f"высокого качества селекции с природным сиянием и неповторимой текстурой. "
            f"Гипоаллергенная ювелирная фурнитура со стойким защитным покрытием не темнеет и безопасна для чувствительной кожи. "
            f"Быстрая бережная доставка по Казахстану. "
            f"Фирменная подарочная шкатулка и бархатный мешочек Livi Jewelry."
        )
    return desc

def generate_default_bundle_options(title, price, elements=None):
    if elements and len(elements) > 1:
        elem_names = [e[0] for e in elements]
        total_p = sum(p for _, p in elements)
        opts = [{"name": f"Полный комплект ({' + '.join(elem_names)})", "price": total_p, "is_full": True}]
        for name, p in elements:
            opts.append({"name": name, "price": p, "is_full": False})
        return opts
    return []

def ensure_product_enriched_fields(p, elements=None):
    pid = p.get('id', 'prod_01')
    title = p.get('title', '')
    cat = p.get('category', 'Necklaces')
    price = int(p.get('price', 0))
    mats = p.get('materials', [])
    
    if not p.get('sku') or not re.match(r'^LIVI-\d{2}$', str(p.get('sku', ''))):
        p['sku'] = generate_default_sku(pid)
        
    if not p.get('seo_slug') or not re.match(r'^[a-z0-9-]+$', str(p.get('seo_slug', ''))):
        p['seo_slug'] = slugify(title)
        
    if not isinstance(p.get('search_keywords'), list) or len(p.get('search_keywords', [])) < 5:
        p['search_keywords'] = generate_default_keywords(title, cat, mats)
        
    specs = p.get('specs')
    req_specs_fields = ["type_ru", "stones_detail", "hardware", "length_size", "clasp", "packaging"]
    if not isinstance(specs, dict) or any(not specs.get(f) for f in req_specs_fields):
        default_specs = generate_default_specs(title, cat, mats)
        if isinstance(specs, dict):
            for f in req_specs_fields:
                if not specs.get(f):
                    specs[f] = default_specs[f]
            p['specs'] = specs
        else:
            p['specs'] = default_specs

    is_set = cat == 'Sets' or "комплект" in title.lower() or bool(re.search(r'\bсет\b', title, re.I))
    if is_set:
        b_opts = p.get('bundle_options')
        if not isinstance(b_opts, list) or len(b_opts) < 2:
            gen_opts = generate_default_bundle_options(title, price, elements)
            if gen_opts:
                p['bundle_options'] = gen_opts

    desc = p.get('description', '').strip()
    if len(desc) < 180 or desc.startswith(f"{title} —"):
        p['description'] = generate_rich_description(title, cat, price, elements=elements, base_desc=desc)

    return p

def update_shop_schema(products):
    """Обновляет микроразметку schema.org/ItemList и статическую сетку товаров в shop.html и index.html"""
    try:
        from generate_product_pages import sync_static_catalogs
        sync_static_catalogs(products)
    except Exception as e:
        print(f"[WARN] Ошибка синхронизации статических каталогов: {e}")

def download_drive_file(fid, dst_path):
    """Скачивает файл с Google Drive по fid напрямую через drive.usercontent"""
    url = f"https://drive.usercontent.google.com/download?id={fid}&export=download&authuser=0"
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    try:
        r = requests.get(url, headers=headers, timeout=30, stream=True)
        if r.status_code == 200:
            with open(dst_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=65536):
                    f.write(chunk)
            if os.path.exists(dst_path) and os.path.getsize(dst_path) > 1000:
                return True
    except Exception as e:
        print(f"[WARN] Прямое скачивание {fid} не удалось: {e}")
    return False

def sync_products(drive_url=None, local_folder=None, auto_commit=False, auto_push=False, diff_threshold=0.1, force=False):
    products_file = "products.json"
    if os.path.exists(products_file):
        with open(products_file, "r", encoding="utf-8") as f:
            products = json.load(f)
    else:
        products = []

    print(f"[INFO] Текущих товаров в каталоге: {len(products)}")

    # Собираем отпечатки всех существующих изображений в каталоге
    existing_fps = {}
    for p in products:
        img_p = p.get('image')
        if img_p and os.path.exists(img_p):
            fp = get_image_fingerprint(img_p)
            if fp:
                existing_fps[p['id']] = (fp, p)

    # Скачивание / чтение кандидатов
    temp_dir = "temp_sync"
    os.makedirs(temp_dir, exist_ok=True)

    candidates = []

    if drive_url:
        print(f"[INFO] Считываем каталог из Google Drive: {drive_url}")
        
        # Парсим оригинальные названия файлов и ID из HTML страницы папки Google Диска.
        # Внимание: веб-интерфейс Google Диска ограничивает SSR-таблицу ровно 50 элементами.
        # Чтобы получить все файлы (> 50), опрашиваем папку с разными сортировками
        # (по умолчанию A-Z, по дате изменения и Z-A) и дополнительно парсим массив window['_DRIVE_ivd'].
        current_drive_ids = set()
        drive_items = []
        # Извлекаем ID папки
        folder_match = re.search(r'folders/([a-zA-Z0-9_-]{25,})', drive_url) or re.search(r'id=([a-zA-Z0-9_-]{25,})', drive_url)
        folder_id = folder_match.group(1) if folder_match else None

        # Способ 1 (Основной и надежный): embeddedfolderview (отдает до 500 файлов без пагинационного урезания)
        if folder_id:
            embed_url = f"https://drive.google.com/embeddedfolderview?id={folder_id}"
            try:
                r_embed = requests.get(embed_url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}, timeout=20)
                r_embed.encoding = 'utf-8'
                if r_embed.status_code == 200:
                    soup_embed = BeautifulSoup(r_embed.text, 'html.parser')
                    for a in soup_embed.find_all('a'):
                        href = a.get('href', '')
                        file_title = a.get_text(strip=True)
                        m_file = re.match(r"https://drive\.google\.com/file/d/([-\w]{25,})/view", href)
                        if m_file:
                            fid = m_file.group(1)
                            if fid not in current_drive_ids and file_title:
                                current_drive_ids.add(fid)
                                drive_items.append((fid, file_title))
                    print(f"[INFO] Извлечено {len(drive_items)} файлов через embeddedfolderview.")
            except Exception as e:
                print(f"[WARN] Ошибка извлечения через embeddedfolderview: {e}")

        # Способ 2 (Резервный): парсинг SSR и window['_DRIVE_ivd'] с разными сортировками
        base_clean = drive_url.split('?')[0]
        sort_variants = ['', '?sort=13&direction=a', '?sort=7&direction=d', '?sort=13&direction=d']

        for sp in sort_variants:
            target_url = base_clean + sp
            try:
                r = requests.get(target_url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}, timeout=15)
                if r.status_code != 200:
                    continue

                # Вариант A: парсим JSON из window['_DRIVE_ivd']
                match = re.search(r"window\['_DRIVE_ivd'\]\s*=\s*'([^']+)'", r.text)
                if match:
                    raw_val = match.group(1)
                    decoded_str = re.sub(r'\\x([0-9a-fA-F]{2})', lambda m: chr(int(m.group(1), 16)), raw_val).replace('\\/', '/')
                    try:
                        data = json.loads(decoded_str)
                        if data and isinstance(data[0], list):
                            for it in data[0]:
                                if len(it) > 2 and it[0] and it[2]:
                                    fid = it[0]
                                    fname = it[2].strip()
                                    if fid not in current_drive_ids:
                                        current_drive_ids.add(fid)
                                        drive_items.append((fid, fname))
                    except Exception:
                        pass

                # Вариант B: парсим теги <tr> BeautifulSoup
                soup = BeautifulSoup(r.content.decode('utf-8', errors='replace'), 'html.parser')
                for tr in soup.find_all('tr', attrs={'data-id': True}):
                    fid = tr.get('data-id')
                    if not fid or fid in current_drive_ids:
                        continue
                    label = tr.get('aria-label') or ''
                    if not label:
                        for el in tr.find_all(True):
                            al = el.get('aria-label') or ''
                            if any(k in al for k in ['Image', 'Shared', 'Video']):
                                label = al
                                break
                    clean_title = label.replace(' Image Shared', '').replace(' Shared', '').strip()
                    if clean_title and fid not in current_drive_ids:
                        current_drive_ids.add(fid)
                        drive_items.append((fid, clean_title))
            except Exception as e:
                print(f"[WARN] Не удалось извлечь метаданные через web ({sp}): {e}")

        # Собираем кандидатов для проверки
        print(f"[INFO] Всего уникальных файлов обнаружено на Диске: {len(drive_items)}")
        existing_by_drive_id = {p['drive_id']: p for p in products if p.get('drive_id')}

        for fid, raw_title in drive_items:
            # Игнорируем служебные файлы (видео, баннеры, файлы с пометкой "не товар")
            if any(term in raw_title.lower() for term in ['не товар', 'видео', 'баннер', 'логотип']):
                print(f"[SKIP] Пропущен служебный файл: {raw_title}")
                continue

            # Исключенные товары (excluded_products.json): удалены с сайта намеренно, не добавляем повторно
            excl_reason = get_exclusion_reason(raw_title, fid)
            if excl_reason:
                print(f"[EXCLUDED] Пропущен исключенный товар: {raw_title} ({excl_reason})")
                continue

            # Если товар уже в каталоге, используем его локальное фото для сверки
            if fid in existing_by_drive_id:
                local_img = existing_by_drive_id[fid].get('image')
                if local_img and os.path.exists(local_img):
                    candidates.append({
                        'source_path': local_img,
                        'raw_title': raw_title,
                        'drive_id': fid
                    })
                    continue

            # Новый товар: скачиваем напрямую без ограничений
            dl_path = os.path.join(temp_dir, f"{fid}.jpg")
            print(f"[DOWNLOAD] Скачиваем новый товар с Google Диска: {raw_title} (ID: {fid})...")
            if download_drive_file(fid, dl_path):
                candidates.append({
                    'source_path': dl_path,
                    'raw_title': raw_title,
                    'drive_id': fid
                })
            else:
                print(f"[ERROR] Не удалось скачать файл {raw_title} (ID: {fid})")

    elif local_folder and os.path.exists(local_folder):
        for fn in os.listdir(local_folder):
            fp = os.path.join(local_folder, fn)
            if os.path.isfile(fp) and fn.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.mpo', '.heic')):
                excl_reason = get_exclusion_reason(os.path.splitext(fn)[0])
                if excl_reason:
                    print(f"[EXCLUDED] Пропущен исключенный товар: {fn} ({excl_reason})")
                    continue
                candidates.append({'source_path': fp, 'raw_title': os.path.splitext(fn)[0]})

    print(f"[INFO] Найдено {len(candidates)} файлов для проверки.")

    existing_ids = [int(re.sub(r'\D', '', p.get("id", "0")) or 0) for p in products]
    next_num = max(existing_ids, default=0) + 1
    added_count = 0
    updated_count = 0

    for cand in candidates:
        src = cand['source_path']
        raw_t = cand['raw_title']

        parsed_info = parse_item_info(raw_t)
        if not parsed_info:
            print(f"[IGNORE] Пропущен не-товар: {raw_t}")
            continue

        cand_fp = get_image_fingerprint(src)

        # 1. Проверка на дубликат по изображению
        is_duplicate = False
        duplicate_reason = ""
        matched_prod = None

        if cand_fp and not force:
            for pid, (efp, ep) in existing_fps.items():
                diff = compute_diff(cand_fp, efp)
                if diff < diff_threshold:  # порог различия
                    is_duplicate = True
                    matched_prod = ep
                    duplicate_reason = f"визуально совпадает с {pid} (\"{ep.get('title')}\", diff={diff:.2f})"
                    break

        if not is_duplicate and cand_fp and not force and not src.lower().endswith('.webp'):
            opt_fp = get_optimized_fingerprint(src)
            if opt_fp:
                for pid, (efp, ep) in existing_fps.items():
                    diff = compute_diff(opt_fp, efp)
                    if diff < diff_threshold:
                        is_duplicate = True
                        matched_prod = ep
                        duplicate_reason = f"визуально совпадает с {pid} (\"{ep.get('title')}\", webp_diff={diff:.2f})"
                        break

        # 2. Проверка по нормализованному названию и цене (только при отсутствии фото)
        if not is_duplicate and not force and not cand_fp:
            norm_cand = normalize_title(parsed_info['title'])
            for p in products:
                if normalize_title(p.get('title', '')) == norm_cand and p.get('price') == parsed_info['display_price']:
                    is_duplicate = True
                    matched_prod = p
                    duplicate_reason = f"название и цена совпадают с {p['id']} (\"{p.get('title')}\")"
                    break

        # 3. Проверка по drive_id
        if not is_duplicate and cand.get('drive_id'):
            for p in products:
                if p.get('drive_id') == cand.get('drive_id'):
                    is_duplicate = True
                    matched_prod = p
                    duplicate_reason = f"drive_id совпадает с {p['id']} (\"{p.get('title')}\")"
                    break

        if is_duplicate and matched_prod:
            drive_id_updated = False
            if cand.get('drive_id'):
                old_did = matched_prod.get('drive_id')
                used_by_other = any(
                    p is not matched_prod and p.get('drive_id') == cand['drive_id']
                    for p in products
                )
                if not used_by_other and (not old_did or (drive_url and old_did not in current_drive_ids)):
                    matched_prod['drive_id'] = cand['drive_id']
                    drive_id_updated = True
            
            # Актуализируем описание, цены комплекта и заголовок
            changed = drive_id_updated
            is_set = len(parsed_info.get('elements', [])) > 1 or parsed_info.get('category') == 'Sets'
            
            # Для сетов - сохраняем отредактированное чистое название, применяем категорию Sets и полную цену
            if is_set:
                curr_title = matched_prod.get('title', '').strip()
                if (not curr_title
                    or curr_title.lower().startswith(('комплект', 'сет', 'гарнитур', 'нефрита '))
                    or ' :,' in curr_title
                    or curr_title.lower().count(' и ') >= 2):
                    if curr_title != parsed_info['title']:
                        matched_prod['title'] = parsed_info['title']
                        changed = True
                if matched_prod.get('price') != parsed_info['display_price']:
                    matched_prod['price'] = parsed_info['display_price']
                    changed = True
                if matched_prod.get('category') != 'Sets':
                    matched_prod['category'] = 'Sets'
                    changed = True
                # Не затираем обогащенное описание! Только если оно короткое или заглушка
                if len(matched_prod.get('description', '')) < 180 or matched_prod.get('description', '').startswith(f"{matched_prod.get('title')} —"):
                    matched_prod['description'] = generate_rich_description(
                        matched_prod.get('title', parsed_info['title']),
                        'Sets',
                        matched_prod.get('price', parsed_info['display_price']),
                        elements=parsed_info.get('elements', [])
                    )
                    changed = True
                if not matched_prod.get('materials') or matched_prod.get('materials') == ['Ювелирный сплав']:
                    matched_prod['materials'] = parsed_info['materials']
                    changed = True
            else:
                # Одиночный товар: актуализируем цену и категорию
                if matched_prod.get('price') != parsed_info['display_price']:
                    matched_prod['price'] = parsed_info['display_price']
                    changed = True
                # Если название в каталоге содержало опечатку (например "Коле" -> "Колье")
                if matched_prod.get('title', '').startswith('Коле '):
                    matched_prod['title'] = parsed_info['title']
                    changed = True
                # Если описание было шаблоном ("— авторское украшение ручной работы...") или короткое
                if len(matched_prod.get('description', '')) < 180 or matched_prod.get('description', '').startswith(f"{matched_prod.get('title')} —") or 'авторское украшение ручной работы из натуральных камней' in matched_prod.get('description', ''):
                    matched_prod['description'] = generate_rich_description(
                        matched_prod.get('title', parsed_info['title']),
                        matched_prod.get('category', parsed_info['category']),
                        matched_prod.get('price', parsed_info['display_price']),
                        elements=parsed_info.get('elements', [])
                    )
                    changed = True
                if not matched_prod.get('materials') or matched_prod.get('materials') == ['Ювелирный сплав']:
                    matched_prod['materials'] = parsed_info['materials']
                    changed = True
            
            # Обеспечиваем целостность всех новых полей схемы (sku, seo_slug, search_keywords, specs, bundle_options)
            ensure_product_enriched_fields(matched_prod, elements=parsed_info.get('elements', []))

            if changed:
                updated_count += 1
                print(f"[SYNC/UPDATE] Обновлен товар {matched_prod['id']}: {matched_prod['title']} ({matched_prod['price']} тг)")
            else:
                print(f"[SKIP] Товар уже есть в каталоге: {raw_t} -> {duplicate_reason}")
            continue

        # Создаем новый товар
        title = parsed_info['title']
        price = parsed_info['display_price']
        cat = parsed_info['category']
        mats = parsed_info['materials']
        desc = parsed_info['description']

        new_id = f"prod_{next_num:02d}"
        next_num += 1

        slug = slugify(title)
        filename = f"{slug}-{price}.webp"
        dst_path = os.path.join("assets", filename)
        c = 1
        while os.path.exists(dst_path):
            filename = f"{slug}-{price}-{c}.webp"
            dst_path = os.path.join("assets", filename)
            c += 1

        try:
            optimize_image(src, dst_path)
        except Exception as e:
            log_warning(f"Не удалось оптимизировать изображение для {raw_t} ({src}): {e}")
            continue
        new_prod = {
            "id": new_id,
            "sku": generate_default_sku(new_id),
            "title": title,
            "seo_slug": slug,
            "category": cat,
            "price": price,
            "image": f"assets/{filename}",
            "materials": mats,
            "description": generate_rich_description(title, cat, price, elements=parsed_info.get('elements', []), base_desc=desc),
            "search_keywords": generate_default_keywords(title, cat, mats),
            "specs": generate_default_specs(title, cat, mats),
            "inStock": True,
            "featured": True
        }
        if cat == 'Sets' or len(parsed_info.get('elements', [])) > 1:
            gen_opts = generate_default_bundle_options(title, price, elements=parsed_info.get('elements', []))
            if gen_opts:
                new_prod['bundle_options'] = gen_opts

        if cand.get('drive_id'):
            new_prod['drive_id'] = cand['drive_id']

        ensure_product_enriched_fields(new_prod, elements=parsed_info.get('elements', []))

        products.append(new_prod)
        existing_fps[new_id] = (get_image_fingerprint(dst_path) or cand_fp, new_prod)
        added_count += 1
        print(f"[ADD] Добавлен товар {new_id}: {title} ({price} тг) -> assets/{filename}")

    # Двусторонняя синхронизация: мягкая архивация (Soft Archive 14 дней) товаров, удаленных с Google Диска
    archived_count = 0
    purged_count = 0
    from datetime import datetime

    if drive_url and len(current_drive_ids) > 0:
        remaining_products = []
        now = datetime.now()
        for p in products:
            p_drive_id = p.get('drive_id')
            if p_drive_id and p_drive_id not in current_drive_ids:
                # Товар отсутствует на Google Диске
                if not p.get('archived'):
                    # Первый раз: переводим в Soft Archive на 14 дней
                    p['archived'] = True
                    p['archived_at'] = now.strftime('%Y-%m-%d')
                    p['inStock'] = False
                    p['featured'] = False
                    archived_count += 1
                    print(f"[ARCHIVE] Товар {p['id']} (\"{p.get('title')}\") переведен в статус 'Продано' (soft archive на 14 дней, out_of_stock)")
                    remaining_products.append(p)
                else:
                    # Товар уже в архиве - проверяем срок 14 дней
                    arch_date_str = p.get('archived_at')
                    days_in_archive = 0
                    if arch_date_str:
                        try:
                            arch_date = datetime.strptime(arch_date_str[:10], '%Y-%m-%d')
                            days_in_archive = (now - arch_date).days
                        except Exception:
                            days_in_archive = 0

                    if days_in_archive >= 14:
                        print(f"[PURGE] Товар {p['id']} (\"{p.get('title')}\") удален окончательно (в архиве {days_in_archive} дн. >= 14).")
                        img_path = p.get('image')
                        if img_path and os.path.exists(img_path):
                            try:
                                os.remove(img_path)
                            except Exception:
                                pass
                        html_path = os.path.join("product", f"{p['id']}.html")
                        if os.path.exists(html_path):
                            try:
                                os.remove(html_path)
                            except Exception:
                                pass
                        purged_count += 1
                    else:
                        remaining_products.append(p)
            else:
                # Товар присутствует на Google Диске
                if p.get('archived'):
                    # Если товар снова загрузили на Диск - восстанавливаем из архива
                    p['archived'] = False
                    p['inStock'] = True
                    p.pop('archived_at', None)
                    print(f"[RESTORE] Товар {p['id']} (\"{p.get('title')}\") восстановлен из архива в активный каталог.")
                    updated_count += 1
                remaining_products.append(p)
        products = remaining_products

    # Сохраняем products.json при наличии любых изменений (добавления, обновления, архивации или удаления)
    if added_count > 0 or updated_count > 0 or archived_count > 0 or purged_count > 0:
        with open(products_file, "w", encoding="utf-8") as f:
            json.dump(products, f, ensure_ascii=False, indent=2)
        update_shop_schema(products)
        try:
            from generate_mobile_images import generate_mobile_images
            generate_mobile_images()
        except Exception as e:
            print("[WARN] Error generating mobile images:", e)

        try:
            from generate_product_pages import generate_all
            generate_all()
            from generate_seo_hubs import generate_seo_hubs
            generate_seo_hubs()
            from generate_kz_pages import generate_kz_pages
            generate_kz_pages()
            from generate_uz_pages import generate_uz_pages
            generate_uz_pages()
        except Exception as e:
            print(f"[WARN] Ошибка генерации статических страниц товаров: {e}")

        try:
            from generate_feed import generate_feed
            generate_feed()
        except Exception as e:
            print(f"[WARN] Ошибка обновления XML-фида: {e}")

        try:
            from generate_sitemap import generate_sitemap
            generate_sitemap()
        except Exception as e:
            print(f"[WARN] Ошибка обновления sitemap.xml: {e}")

        try:
            from generate_pinterest_assets import generate_pinterest_assets
            generate_pinterest_assets()
        except Exception as e:
            print(f"[WARN] Ошибка обновления Pinterest ассетов: {e}")

        try:
            from generate_2gis_catalog import generate as generate_2gis
            generate_2gis()
        except Exception as e:
            print(f"[WARN] Ошибка обновления каталога 2ГИС: {e}")

        try:
            from generate_kaspi_feed import generate_kaspi
            generate_kaspi()
        except Exception as e:
            print(f"[WARN] Ошибка обновления фида Kaspi: {e}")

        actions = []
        if added_count > 0:
            actions.append(f"добавлено: {added_count}")
        if updated_count > 0:
            actions.append(f"обновлено: {updated_count}")
        if archived_count > 0:
            actions.append(f"в архиве (out_of_stock): {archived_count}")
        if purged_count > 0:
            actions.append(f"удалено (>14 дней): {purged_count}")
        summary_str = ", ".join(actions)
        print(f"\n[SUCCESS] Синхронизация завершена ({summary_str}). Всего товаров: {len(products)}")

        if auto_commit or auto_push:
            try:
                targets = [products_file, "shop.html", "index.html", "feed.xml", "google_merchant_feed.xml", "pinterest_feed.xml", "2gis_feed.xml", "kaspi_feed.xml", "sitemap.xml", "assets/", "product/", "kz/", "uz/", "feeds/", "*.html"]
                subprocess.run(["git", "add", "-A"] + [t for t in targets if t.endswith("*.html") or os.path.exists(t)], check=True)
                msg = f"Автосинхронизация каталога: {summary_str}"
                subprocess.run(["git", "commit", "-m", msg], check=True)
                print(f"[OK] Git commit: {msg}")
                if auto_push:
                    subprocess.run(["git", "push"], check=True)
                    print("[OK] Git push выполнен успешно!")
            except Exception as e:
                print(f"[WARN] Ошибка git: {e}")
    else:
        print("\n[OK] Изменений нет — каталог полностью соответствует Google Диску!")

    # Удаляем временные файлы
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == "__main__":
    sys.exit("DEPRECATED: каталог ведётся через Railway Admin")
    parser = argparse.ArgumentParser(description="Синхронизация каталога Livi Jewelry с защитой от дубликатов")
    parser.add_argument("drive_url", nargs="?", default=None, help="Ссылка на папку Google Drive")
    parser.add_argument("--local-folder", default=None, help="Путь к локальной папке с фотографиями")
    parser.add_argument("--commit", action="store_true", help="Автоматически создать git commit")
    parser.add_argument("--push", action="store_true", help="Автоматически отправить в git push")
    parser.add_argument("--threshold", type=float, default=0.1, help="Порог различия фото для дубликатов (по умолчанию: 0.1)")
    parser.add_argument("--force", action="store_true", help="Принудительно добавлять все товары без отсечения по визуальной схожести")

    args = parser.parse_args()
    if not args.drive_url and not args.local_folder:
        print("Использование: python sync_drive.py <URL_диска> [--commit] [--push]")
        sys.exit(1)

    sync_products(drive_url=args.drive_url, local_folder=args.local_folder, auto_commit=args.commit, auto_push=args.push, diff_threshold=args.threshold, force=args.force)
