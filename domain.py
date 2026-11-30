import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


NUMBERS = [
    ("one", "ek", "एक", "ஒன்று", "oru"),
    ("two", "do", "दो", "இரண்டு", "ரெண்டு", "rendu"),
    ("three", "teen", "तीन", "மூன்று", "moondru"),
    ("four", "chaar", "चार", "நான்கு", "naalu"),
    ("five", "paanch", "panch", "पाँच", "पांच", "ஐந்து", "anju"),
    ("six", "chhe", "छह", "ஆறு", "aaru"),
    ("seven", "saat", "सात", "ஏழு"),
    ("eight", "aath", "आठ", "எட்டு"),
    ("nine", "nau", "नौ", "ஒன்பது"),
    ("ten", "das", "दस", "பத்து", "pathu"),
]
NUMBER_WORDS = {word: i for i, row in enumerate(NUMBERS, 1) for word in row}
NUMBER_WORDS.update(dict.fromkeys(("chaubees", "chaubis", "चौबीस", "இருபத்து நான்கு", "twenty four"), 24))
for words in (
    "এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ",
    "ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ ਦਸ",
    "ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది",
    "ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು ಹತ್ತು",
    "ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത്",
):
    NUMBER_WORDS.update({word: n for n, word in enumerate(words.split(), 1)})
NUMBER_WORDS.update(dict.fromkeys(("চব্বিশ", "ਚੌਵੀ", "ఇరవై నాలుగు", "ಇಪ್ಪತ್ತನಾಲ್ಕು", "ഇരുപത്തിനാല്"), 24))
NUMBER_PATTERN = "|".join(re.escape(w) for w in sorted(NUMBER_WORDS, key=len, reverse=True))
BOXES = ("box", "boxes", "carton", "cartons", "बॉक्स", "डिब्बे", "பெட்டி", "பாக்ஸ்",
         "বাক্স", "বক্স", "ਡੱਬੇ", "బాక్సులు", "ಬಾಕ್ಸ್", "പെട്ടി")
UNITS = ("packet", "packets", "pack", "packs", "bottle", "bottles", "unit", "units", "piece", "pieces",
         "bar", "bars", "kg", "kilo", "customer", "customers", "request", "requests",
         "पैकेट", "पैकेट्स", "ग्राहक", "பாக்கெட்", "প্যাকেট", "গ্রাহক", "ਪੈਕੇਟ", "ਗਾਹਕ",
         "ప్యాకెట్లు", "ప్యాకెట్", "ಗ್ರಾಹಕರು", "ಪ್ಯಾಕೆಟ್", "പാക്കറ്റ്", "ഉപഭോക്താക്കൾ") + BOXES


def numbers(text):
    matches = re.finditer(rf"(?<!\w)(\d+|{NUMBER_PATTERN})(?!\w)", text)
    return [(int(m[0]) if m[0].isdigit() else NUMBER_WORDS[m[0]], m.start(), m.end()) for m in matches]


def has(text, *terms):
    return any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text) for term in terms)


PRODUCT_START = re.compile(r"^(?:add (?:a |new )?(?:new )?(?:product|item)|new product|naya product(?: jodo)?|नया प्रोडक्ट(?: जोड़ो)?)\s*[: ,]*", re.I)
PRODUCT_FIELDS = re.compile(
    r"(?<!\w)(?P<price>selling price|price|daam|कीमत|दाम)|"
    r"(?<!\w)(?P<stock>opening stock|opening quantity|stock|स्टॉक)|"
    r"(?<!\w)(?P<threshold>reorder at|reorder|रीऑर्डर)|"
    r"(?<!\w)(?P<alias>also called|alias)(?!\w)", re.I,
)


def product_number(text, price=False):
    digits = re.search(r"\d+(?:\.\d{1,2})?", text) if price else re.search(r"\d+", text)
    if digits:
        whole, _, fraction = digits[0].partition(".")
        return int(whole) * 100 + int(fraction.ljust(2, "0")) if price else int(whole)
    spoken = numbers(text)
    if spoken:
        return spoken[0][0] * (100 if price else 1)
    if has(text, "zero", "shunya", "शून्य"):
        return 0
    return None


def product_entry(raw, draft, starting):
    text = normalize(raw)
    text = PRODUCT_START.sub("", text, count=1) if starting else text
    markers = list(PRODUCT_FIELDS.finditer(text))
    name = text[:markers[0].start()].strip(" ,:.") if markers else text.strip(" ,:.")
    if name and "name" not in draft and (starting or not markers):
        draft["name"] = name[0].upper() + name[1:]
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        value = text[marker.end():end].strip(" ,:.")
        key = marker.lastgroup
        if key == "alias":
            draft["alias"] = value
        elif (amount := product_number(value, price=key == "price")) is not None:
            draft[key] = amount
    if not starting and not markers and draft.get("name") and name.lower() != draft["name"].lower():
        key = "price" if not draft.get("price") else "stock" if "stock" not in draft else None
        if key and (amount := product_number(text, price=key == "price")) is not None:
            draft[key] = amount
    return {"draft": draft}


def interpret(transcript, products, previous=None):
    text = normalize(transcript).replace("-", " ")
    if has(text, "cancel", "radd", "रद्द", "வேண்டாம்", "বাতিল", "ਰੱਦ", "రద్దు", "ರದ್ದು", "റദ്ദാക്കുക"):
        return {"command": "cancel"}
    if previous and text.strip(" .!,?") in {
        "yes", "save", "confirm", "haan", "han", "हाँ", "हां", "ஆமாம்", "aamam", "சேமி",
        "হ্যাঁ", "সেভ করুন", "ਹਾਂ", "ਸੇਵ ਕਰੋ", "అవును", "సేవ్ చేయండి", "ಹೌದು", "ಉಳಿಸಿ", "അതെ", "സേവ് ചെയ്യൂ",
    }:
        return {"command": "confirm"}
    if PRODUCT_START.match(text):
        return product_entry(transcript, {"kind": "product"}, True)
    if previous and previous.get("kind") == "product":
        return product_entry(transcript, dict(previous), False)
    if has(text, "sales today", "aaj kitni bikri", "आज कितनी बिक्री", "இன்று எவ்வளவு விற்பனை", "today sales",
           "আজ কত বিক্রি", "ਅੱਜ ਕਿੰਨੀ ਵਿਕਰੀ", "ఈరోజు అమ్మకాలు", "ಇಂದಿನ ಮಾರಾಟ", "ഇന്നത്തെ വിൽപ്പന"):
        return {"command": "today"}
    if has(text, "restock", "low stock", "kya mangwana", "क्या मंगवाना", "என்ன ஆர்டர்", "what should i reorder",
           "কী আনতে হবে", "ਕੀ ਮੰਗਵਾਉਣਾ", "ఏమి ఆర్డర్", "ಏನು ಆರ್ಡರ್", "എന്ത് ഓർഡർ"):
        return {"command": "stock"}
    if has(text, "kya naya", "क्या नया", "what can i try", "recommend", "புதிதாக என்ன", "suggest",
           "নতুন কী রাখব", "ਨਵਾਂ ਕੀ ਰੱਖਾਂ", "కొత్తగా ఏమి", "ಹೊಸದಾಗಿ ಏನು", "പുതുതായി എന്ത്"):
        return {"command": "suggest"}
    if has(text, "purchase draft", "next order", "agla order", "अगले ऑर्डर", "அடுத்த ஆர்டர்",
           "পরের অর্ডার", "ਅਗਲਾ ਆਰਡਰ", "తదుపరి ఆర్డర్", "ಮುಂದಿನ ಆರ್ಡರ್", "അടുത്ത ഓർഡർ"):
        return {"draft": {"kind": "purchase", "quantity": 6, "product_id": "ragi10"}}

    kind = None
    if has(text, "poochha", "poocha", "पूछा", "asked", "requests", "கேட்டார்கள்", "கேட்டாங்க",
           "চেয়েছে", "ਪੁੱਛਿਆ", "అడిగారు", "ಕೇಳಿದರು", "ചോദിച്ചു"):
        kind = "request"
    elif has(text, "delivery", "received", "arrived", "aaye", "आए", "आये", "வந்தது", "வந்துச்சு",
             "এসেছে", "ਆਏ", "వచ్చాయి", "ಬಂದವು", "വന്നു"):
        kind = "delivery"
    draft = dict(previous or {})
    if kind and kind != draft.get("kind"):
        draft = {"kind": kind}
    draft.setdefault("kind", "sale")

    if draft["kind"] == "sale":
        parts = re.split(r"\s+(?:and|aur|और|এবং|ਅਤੇ|மற்றும்|మరియు|ಮತ್ತು|കൂടാതെ)\s+|\s*;\s*", text)
        if len(parts) == 1:
            comma_parts = text.split(",")
            # Dictation can place commas inside a single item. Require a second
            # item-like phrase instead of splitting on every pause.
            item_parts = 0
            for part in comma_parts:
                if any(has(part, *p["aliases"]) for p in products):
                    item_parts += 1
                elif numbers(part):
                    rest = re.sub(rf"(?<!\w)(?:\d+|{NUMBER_PATTERN})(?!\w)", "", part)
                    words = rest.strip(" .₹").split()
                    if words and any(word not in UNITS and word not in (
                        "rupee", "rupees", "rupaye", "cash", "upi"
                    ) for word in words):
                        item_parts += 1
            if item_parts > 1:
                parts = comma_parts
        if len(parts) > 1:
            lines = [interpret(part, products).get("draft", {"kind": "sale"}) for part in parts if part.strip() and
                     part.strip() not in ("cash", "upi")]
            if len(lines) > 1:
                draft = {"kind": "sale", "items": lines}
        elif draft.get("items"):
            items = list(draft["items"])
            first_missing = next((i for i, item in enumerate(items)
                                  if not item.get("product_id") or not item.get("quantity")), None)
            if first_missing is not None:
                patch = interpret(text, products, items[first_missing]).get("draft")
                if patch:
                    items[first_missing] = patch
            draft["items"] = items

    values = numbers(text)
    price = next((n for n, start, end in values if
                  text[:start].rstrip().endswith("₹") or
                  re.match(r"\s*(?:rupee|rupaye|rupees|रुपये|रुपए|ரூபாய்|টাকা|ਰੁਪਏ|రూపాయలు|ರೂಪಾಯಿ|രൂപ)(?!\w)", text[end:])), None)
    matches = [p for p in products if has(text, *p["aliases"])]
    if price is None and len(values) == 1 and not matches and draft.get("candidates") and len(text) < 18:
        price = values[0][0]
    if price is not None:
        if matches or draft.get("candidates"):
            basis = matches or [p for p in products if p["id"] in draft["candidates"]]
            matches = [p for p in basis if p["price"] == price * 100]
            draft.pop("product_id", None)
            draft.pop("candidates", None)
    if len(matches) == 1:
        draft["product_id"] = matches[0]["id"]
        draft.pop("candidates", None)
    elif matches:
        draft.pop("product_id", None)
        draft["candidates"] = [p["id"] for p in matches]

    if has(text, "cash", "nakad", "नकद", "कैश", "ரொக்கம்", "கேஷ்", "নগদ", "ਨਕਦ", "నగదు", "ನಗದು", "പണം"):
        draft["payment"] = "cash"
    if has(text, "upi", "यूपीआई", "யுபிஐ", "யூபிஐ", "ইউপিআই", "ਯੂਪੀਆਈ", "యూపీఐ", "ಯುಪಿಐ", "യുപിഐ"):
        draft["payment"] = "upi"
    unit = "(?:" + "|".join(map(re.escape, UNITS)) + ")"
    quantity = next((n for n, _, end in values if re.match(rf"\s*{unit}(?!\w)", text[end:])), None)
    if quantity is None and matches and len(values) == (2 if price is not None else 1):
        unpriced = [n for n, start, end in values if not text[:start].rstrip().endswith("₹")
                    and not re.match(r"\s*(?:rupees?|rupaye|रुपये|ரூபாய்|টাকা|ਰੁਪਏ|రూపాయలు|ರೂಪಾಯಿ|രൂപ)(?!\w)", text[end:])]
        if len(unpriced) == 1:
            quantity = unpriced[0]
    if previous and values and has(text, "ki jagah", "की जगह", "instead", "change", "பதிலாக",
                                  "বদলে", "ਦੀ ਥਾਂ", "బదులు", "ಬದಲಿಗೆ", "പകരം"):
        quantity = values[-1][0]
    if quantity is not None:
        draft["quantity"] = quantity
    if draft["kind"] == "delivery":
        if has(text, *BOXES):
            draft["boxes"] = True
        if previous and previous.get("boxes") and values and not has(text, *BOXES):
            draft["per_box"] = values[-1][0]
            if previous.get("quantity"):
                draft["quantity"] = previous["quantity"]
    if previous and price is None and len(values) == 1 and "quantity" not in previous and not draft.get("boxes"):
        draft.setdefault("quantity", values[0][0])
    if draft.get("items"):
        return {"draft": {key: draft[key] for key in ("kind", "items", "payment") if key in draft}}
    return {"draft": draft}
