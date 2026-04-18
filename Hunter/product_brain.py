"""
product_brain.py - The Wellness Shop Complete Product Intelligence
88 products, 11 categories, 400+ keywords in Hindi + English
Zero-miss detection: if a customer has a problem we can solve, we FIND them.
"""

PRODUCT_CATALOG = {
    "hair_fall_regrowth": {
        "products": [
            {"name": "18 Herbs Complete Hair Regrowth Combo", "price": 1699, "usp": "Complete solution - oil + juice + capsule combo for hair fall, dandruff & damage"},
            {"name": "18 Herbs Hair Growth Oil", "price": 499, "usp": "Ayurvedic oil with 18 herbs, controls hair fall in 4 weeks"},
            {"name": "18 Herbs Hair Growth Juice", "price": 399, "usp": "Internal nourishment, strengthens roots, reduces hair fall"},
            {"name": "Hair Strength & Revive+ Capsules", "price": 899, "usp": "Nourishes scalp, reduces hair fall, improves volume"},
            {"name": "Rosemary Hair Tailam", "price": 299, "usp": "Controls hair fall in 4 weeks, power growth for thinning hair"},
            {"name": "Rosemary Combo", "price": 699, "usp": "Oil + shampoo combo for stronger roots and longer hair"},
            {"name": "Herbal Hair Revival Duo", "price": 699, "usp": "Double power against thinning, adds density and volume"},
            {"name": "Rosemary & Methi Anti Hairfall Shampoo", "price": 399, "usp": "Strengthens roots, promotes growth, adds shine"},
            {"name": "Rosemary & Methi Anti Hairfall Conditioner", "price": 399, "usp": "Moisturizes, strengthens roots, promotes growth"},
            {"name": "Amla Neem Basil Shampoo", "price": 399, "usp": "Dandruff + hair fall control, no paraben no sulphate"},
            {"name": "Collagen Powder", "price": 1299, "usp": "Strengthens hair and nails from within"},
        ],
        "keywords_en": [
            "hair fall", "hair loss", "hair thinning", "losing hair", "bald", "balding",
            "hairline receding", "hair shedding", "hair breaking", "hair not growing",
            "thin hair", "less hair", "patchy hair", "hair falling", "postpartum hair loss",
            "weak hair", "brittle hair", "hair breakage", "split ends", "hair damage",
            "hair growth", "grow hair", "regrowth", "thick hair", "volume hair",
            "hair oil", "hair serum", "which oil for hair", "best oil for hair",
            "hair treatment", "hair fall solution", "stop hair fall",
            "hair problem", "hair issue", "my hair", "losing so much hair",
        ],
        "keywords_hi": [
            "baal jhadna", "baal girna", "baal tutna", "baal patla", "ganja", "ganje",
            "baal nahi aa rahe", "baal bahut gir rahe", "baal kam ho gaye",
            "baal tut rahe", "baal jhad rahe", "hair fall ho raha", "baal udna",
            "baalon ka jharna", "baal bahut jhadte", "baal nahi ugna", "baal nahi badhte",
            "baal kaise badhaye", "baal ghana", "baal lambe", "baal majboot",
            "baalon ke liye oil", "baalon ka ilaj", "baal jhadne ka upay",
            "baal kamzor", "baal sukhhe", "baal kharab", "baal toote hue",
        ],
    },
    "dandruff_scalp": {
        "products": [
            {"name": "Tea Tree & Neem Dandruff Defense Shampoo", "price": 399, "usp": "Gentle on hair, tough on dandruff, cleanses and nourishes"},
            {"name": "Tea Tree & Neem Dandruff Defense Conditioner", "price": 399, "usp": "Soothes scalp, smoothes hair, controls dandruff"},
            {"name": "Amla Neem Basil Shampoo", "price": 399, "usp": "Dandruff + hair fall control, natural ingredients"},
            {"name": "18 Herbs Hair Growth Oil", "price": 499, "usp": "Also helps with dandruff along with hair growth"},
        ],
        "keywords_en": [
            "dandruff", "flaky scalp", "itchy scalp", "scalp flakes", "dry scalp",
            "scalp acne", "scalp pimples", "oily scalp", "scalp irritation",
            "white flakes", "dandruff shampoo", "anti dandruff", "head itching",
            "scalp fungus", "scalp infection", "seborrheic",
        ],
        "keywords_hi": [
            "rusi", "dandruff", "sir me khujli", "scalp pe daane", "sir me rusi",
            "baalon me rusi", "khujli wale baal", "scalp problem", "sir me fungus",
            "sir me khaarish", "rusi ka ilaj", "rusi hatane ka tarika",
        ],
    },
    "premature_greying": {
        "products": [
            {"name": "Natural Hair Colour Black", "price": 399, "usp": "No ammonia, lasts 3 weeks, 100% grey coverage"},
            {"name": "Natural Hair Colour Brown", "price": 399, "usp": "Rich brown shade, safe and gentle, no ammonia"},
            {"name": "Natural Hair Colour Burgundy", "price": 399, "usp": "Vibrant burgundy, ammonia-free, strengthens hair"},
            {"name": "Instant Black Hair Colouring Shampoo + Conditioner", "price": 399, "usp": "5 minutes total coverage, no paraben, lasts 3-4 weeks"},
            {"name": "Instant Brown Hair Colouring Shampoo + Conditioner", "price": 399, "usp": "Beautiful brown in one wash, 10 min, ammonia free"},
            {"name": "Instant Burgundy Hair Colouring Shampoo + Conditioner", "price": 399, "usp": "Bold burgundy instantly, nourishing, lasts 3-4 weeks"},
            {"name": "Organic Burgundy Hair Colour", "price": 399, "usp": "Henna based, no PPD, no ammonia, hypoallergenic"},
        ],
        "keywords_en": [
            "grey hair", "gray hair", "white hair", "premature greying", "early grey",
            "silver hair", "going grey", "hair turning white", "grey at 20", "grey at 25",
            "hair colour", "hair dye", "chemical free colour", "henna colour",
            "natural hair colour", "cover grey", "hide grey", "no ammonia colour",
            "hair color shampoo", "instant hair color", "grey coverage",
            "white hair solution", "premature white", "young grey",
        ],
        "keywords_hi": [
            "safed baal", "baal safed", "baal pak gaye", "white baal", "grey baal",
            "kam umar me safed baal", "baal dhire dhire safed", "baalon ka rang",
            "hair colour chahiye", "bina chemical colour", "natural colour",
            "mehndi se colour", "henna colour", "safed baalon ka ilaj",
            "safed baal kaise chupaye", "baal kale kaise kare",
        ],
    },
    "dry_damaged_frizzy_hair": {
        "products": [
            {"name": "Keratin & Calendula Hair Mask", "price": 599, "usp": "Damage repair, frizz control, heat protection, adds shine in 4 weeks"},
            {"name": "Rosemary & Methi Anti Hairfall Conditioner", "price": 399, "usp": "Moisturizes, growth, strengthens roots"},
            {"name": "Rosemary Hair Tailam", "price": 299, "usp": "Controls hair fall, adds strength"},
            {"name": "18 Herbs Hair Growth Oil", "price": 499, "usp": "Nourishment, growth, shine"},
        ],
        "keywords_en": [
            "dry hair", "frizzy hair", "rough hair", "damaged hair", "dull hair",
            "no shine", "hair not smooth", "tangled hair", "unmanageable hair",
            "hair texture bad", "split ends", "heat damaged", "color damaged",
            "straw like hair", "lifeless hair", "coarse hair", "hair mask",
        ],
        "keywords_hi": [
            "baal rukhe", "baal sukhhe", "baal frizzy", "baal ulajh", "baal rough",
            "baalon me chamak nahi", "baal smooth nahi", "baal bejan", "baal kharab",
            "baalon me moisture nahi", "baal ghunghrale",
        ],
    },
    "hair_removal_wax": {
        "products": [
            {"name": "Turmeric Facial Wax Powder", "price": 599, "usp": "India's 1st painless & odorless wax, 5 minutes, herbal"},
            {"name": "Chocolate Facial Wax Powder", "price": 620, "usp": "Painless facial cleanup in 5 minutes, smells amazing"},
            {"name": "Rose Facial Wax Powder", "price": 620, "usp": "India's 1st painless removal powder, gentle, travel friendly"},
            {"name": "Turmeric Full Body Wax Powder", "price": 620, "usp": "10 minute painless full body, brightening"},
            {"name": "Chocolate Hair Removal Powder", "price": 620, "usp": "10 min full body, painless, mess-free"},
            {"name": "Rose Hair Removal Powder", "price": 620, "usp": "10 min pain-free body hair removal"},
            {"name": "Best Bikini Wax Herbal Powder", "price": 620, "usp": "Painless bikini cleanup in 10 min, gentle for sensitive areas"},
            {"name": "Bikini Hair Removal Spray", "price": 599, "usp": "Painless spray, no razor burns, travel friendly"},
            {"name": "Turmeric Body Hair Removal Spray", "price": 599, "usp": "Painless spray, no odor, no razor burns"},
            {"name": "Post Wax Calming Gel", "price": 499, "usp": "Aloe + vitamin E, soothes irritation, cools skin"},
            {"name": "Wax to Wow Combo", "price": 999, "usp": "Face + body wax + underarm roll on + night serum"},
            {"name": "Fresh And Glow Combo", "price": 999, "usp": "Facial wax + bikini wax + underarm roll on + night serum"},
            {"name": "4% AHA BHA Underarm Roll On", "price": 399, "usp": "Brightens underarms, controls odour, Gucci-inspired fragrance"},
        ],
        "keywords_en": [
            "wax", "waxing", "facial hair", "upper lip hair", "body hair",
            "hair removal", "painless wax", "herbal wax", "wax at home",
            "parlour wax", "sensitive skin wax", "bikini wax", "bikini area",
            "underarm hair", "leg hair", "arm hair", "facial wax", "face wax",
            "wax pain", "wax burns", "wax rash", "ingrown hair",
            "threading", "hair removal cream", "laser alternative",
            "home waxing", "diy wax", "upper lip", "chin hair",
            "dark underarms", "underarm odour", "underarm smell",
            "body hair remove", "unwanted hair", "peach fuzz", "face hair",
        ],
        "keywords_hi": [
            "wax", "waxing", "baal hatana", "chehre ke baal", "body hair hatana",
            "dard nahi hota wax", "herbal wax", "ghar pe wax", "painless wax",
            "bikini wax", "facial hair problem", "upper lip ke baal",
            "haldi wax", "chocolate wax", "wax se jalan", "wax ke baad laal",
            "underarm kaale", "underarm badbu", "chehre pe baal", "chin pe baal",
            "baal hatane ka powder", "baal hatane ka spray", "threading dard",
        ],
    },
    "skin_glow_pigmentation": {
        "products": [
            {"name": "Kumkumadi Tailam Night Serum", "price": 599, "usp": "Ayurvedic magical beauty elixir, brightening + anti-aging + hydrating"},
            {"name": "Saffron Radiance Day Cream", "price": 799, "usp": "Brightens with saffron, non-greasy, lightweight"},
            {"name": "Open Pore Minimiser Face Serum", "price": 599, "usp": "Shrinks pores, oil control, anti-blemish"},
            {"name": "Bamboo Shoot Turmeric Glass Skin Face Mask", "price": 499, "usp": "Instant healthy glow, brightens, refines pores"},
            {"name": "Collagen Skin Radiance Combo", "price": 1699, "usp": "Ultimate 1-month skin radiance, youthful glow"},
            {"name": "Collagen Skin Radiance Capsules", "price": 999, "usp": "Natural collagen production for youthful radiant skin"},
            {"name": "Collagen Skin Radiance Juice", "price": 499, "usp": "Brightens, tightens, firms aging skin"},
            {"name": "Collagen Powder", "price": 1299, "usp": "Skin elasticity, healthy glow, firm texture"},
            {"name": "Glutathione Capsules", "price": 1699, "usp": "Skin brightening supplement"},
            {"name": "Pure Rose Water", "price": 499, "usp": "Deep hydration, restores pH, natural toner"},
            {"name": "Sea Algae Hydra Face Mask", "price": 499, "usp": "Purifies, texture refining, 24h hydration"},
            {"name": "Bamboo Shoot Beetroot Glass Skin Scrub", "price": 499, "usp": "Exfoliates for smooth radiant glass-skin glow"},
            {"name": "Sea Algae Exfoliating Face Scrub", "price": 499, "usp": "Removes dead skin, instant brightening, deep hydration"},
            {"name": "Bamboo Shoot Hydrating Moisturizer", "price": 599, "usp": "Intense long-lasting hydration, plumps and nourishes"},
            {"name": "Under Eye Cream", "price": 449, "usp": "Fades dark circles in 3 weeks, smooths wrinkles in 3-5 weeks"},
            {"name": "Detan Sandalwood Saffron Soap", "price": 599, "usp": "Tan removal, exfoliation, dark spot reduction, pack of 3"},
        ],
        "keywords_en": [
            "dark spots", "pigmentation", "uneven skin", "dull skin", "no glow",
            "acne marks", "acne scars", "pimple marks", "blemishes", "tan",
            "tanning", "sunburn", "skin brightening", "fairness", "glow",
            "glowing skin", "clear skin", "radiant skin", "anti aging",
            "wrinkles", "fine lines", "collagen", "face serum", "night serum",
            "dark circles", "under eye", "puffy eyes", "open pores", "large pores",
            "oily skin", "dry skin", "skin care routine", "glass skin",
            "face mask", "face scrub", "moisturizer", "day cream", "night cream",
            "skin dull", "face dull", "no glow on face", "skin treatment",
            "hyperpigmentation", "melasma", "skin discoloration",
        ],
        "keywords_hi": [
            "daag dhabbe", "glow nahi", "chamak nahi", "skin dull", "rang saaf",
            "pigmentation hatao", "daag hatao", "nikhar chahiye", "gora hona",
            "glowing skin chahiye", "acne ke daag", "pimple ke nishan",
            "tanning hatao", "dhoop se kaala", "dark circles", "aankh ke niche",
            "wrinkles", "jhaaiyan", "budhape ke nishan", "chehre pe daag",
            "chehre ki chamak", "face pe glow", "skin saaf", "rang gora",
            "face serum", "night serum", "face pack", "face mask", "face scrub",
            "moisturizer", "sunscreen", "day cream",
        ],
    },
    "acne_pimples": {
        "products": [
            {"name": "Open Pore Minimiser Face Serum", "price": 599, "usp": "Shrinks pores, oil control, anti-blemish"},
            {"name": "Tea Tree Neem Dandruff Defense Shampoo", "price": 399, "usp": "Also good for scalp acne"},
            {"name": "Bamboo Shoot Beetroot Glass Skin Scrub", "price": 499, "usp": "Gentle exfoliation removes acne-causing buildup"},
            {"name": "Pure Rose Water", "price": 499, "usp": "Natural toner, pH balance, refreshes skin"},
        ],
        "keywords_en": [
            "acne", "pimples", "breakout", "acne prone", "oily skin",
            "cystic acne", "blackheads", "whiteheads", "pores", "zits",
            "face bumps", "skin bumps", "acne treatment", "pimple treatment",
        ],
        "keywords_hi": [
            "pimple", "muhase", "keel muhase", "daane", "acne", "oily skin",
            "muhason ka ilaj", "face pe daane", "pimple hatane ka tarika",
            "pimple ka ilaj", "muhase kaise hataye",
        ],
    },
    "pcos_pcod_women": {
        "products": [
            {"name": "PCOS PCOD Reset Kit", "price": 999, "usp": "Cycle care juice + turmeric facial wax combo, hormone balance"},
            {"name": "PCOS PCOD Cycle Care Juice", "price": 399, "usp": "Balances hormones, regulates cycles, natural relief"},
            {"name": "She Care Juice", "price": 699, "usp": "Women's health juice for overall wellness"},
            {"name": "Turmeric Facial Wax", "price": 599, "usp": "Painless facial hair removal (common PCOS symptom)"},
        ],
        "keywords_en": [
            "pcos", "pcod", "irregular periods", "period pain", "hormonal",
            "hormone imbalance", "period cramps", "menstrual", "cycle irregular",
            "facial hair pcos", "weight gain pcos", "ovary cyst", "period late",
            "period problem", "women health", "period missing", "no period",
            "heavy period", "painful period", "fertility", "conceive",
        ],
        "keywords_hi": [
            "pcos", "pcod", "period irregular", "mahawari", "mc problem",
            "hormone", "period nahi aa raha", "period dard", "period late",
            "chehre pe baal pcos", "weight badh raha pcos", "period ki problem",
            "mahawari me dard", "period nahi aata", "period zyada aana",
            "pet me dard period", "ovary me cyst",
        ],
    },
    "weight_diabetes_gut": {
        "products": [
            {"name": "Weight Loss Juice", "price": 559, "usp": "Reduces body fat, healthy weight management, promotes detox"},
            {"name": "Diabetic Care Juice", "price": 699, "usp": "Blood sugar management, Ayurvedic"},
            {"name": "Sea Buckthorn DiaWell Juice", "price": 799, "usp": "Omegas 3,6,7,9 + sugar support + glucose balance"},
            {"name": "Gut Health Juice", "price": 599, "usp": "Fix bloating, improve digestion, reset gut naturally"},
            {"name": "Gut Health Capsules", "price": 699, "usp": "Restore digestive balance, strengthen immunity, reduce bloating"},
            {"name": "Cholesto Care Juice", "price": 399, "usp": "Cholesterol balance + heart health in 8 weeks"},
        ],
        "keywords_en": [
            "weight loss", "belly fat", "fat burn", "obesity", "overweight",
            "diabetes", "sugar control", "blood sugar", "diabetic", "sugar level",
            "metabolism", "gut health", "digestion", "bloating", "constipation",
            "gas problem", "acidity", "cholesterol", "weight gain", "fat reduction",
            "tummy fat", "love handles", "diet", "weight management",
        ],
        "keywords_hi": [
            "vajan kam", "pet ki charbi", "motapa", "weight ghatana", "weight kam",
            "sugar ki bimari", "diabetes", "sugar control", "sugar level",
            "pet phulna", "digestion problem", "kabz", "gas problem",
            "acidity", "cholesterol", "pet nikla hua", "tond",
            "vajan badhna", "mota ho raha", "patla hona chahta",
        ],
    },
    "immunity_general_health": {
        "products": [
            {"name": "Sea Buckthorn Juice", "price": 699, "usp": "Ultimate vegan source of Omegas 3,6,7,9"},
            {"name": "Sea Buckthorn Capsules", "price": 1599, "usp": "Boosts immunity, metabolism & liver function"},
            {"name": "Sea Buckthorn Immune-Vitality Combo", "price": 2599, "usp": "30-day Himalayan defense & glow"},
            {"name": "Pure Shilajit Himalayan Resin", "price": 899, "usp": "77% fulvic acid, energy boost, strength, stamina"},
            {"name": "Vitamin B12 & D3 Aloe Juice", "price": 399, "usp": "Energy boost, strong immunity, bone health"},
            {"name": "Magnesium Glycinate Capsules", "price": 1099, "usp": "Nerve function, muscle relaxation, sleep quality"},
            {"name": "Thyro Care Juice", "price": 699, "usp": "23-herb Ayurvedic formula for thyroid support"},
            {"name": "Heart Care Juice", "price": 699, "usp": "Heart health support"},
            {"name": "BP Care Juice", "price": 699, "usp": "Blood pressure management"},
            {"name": "Lungs Care Juice", "price": 699, "usp": "Respiratory health support"},
            {"name": "Liver Detox Juice", "price": 699, "usp": "Reduce liver fat, natural detox"},
            {"name": "Kidney Care Juice", "price": 799, "usp": "Urinary health, stone prevention"},
            {"name": "Kidney Stone Juice", "price": 599, "usp": "Stone relief, kidney detox, pain-free urination"},
            {"name": "Joint Care Juice", "price": 799, "usp": "Joint pain, flexibility, bone strength"},
            {"name": "Lungs & Liver Detox Capsules", "price": 799, "usp": "12-herb dual detox for lungs + liver"},
        ],
        "keywords_en": [
            "immunity", "immune system", "weak immunity", "energy", "stamina",
            "fatigue", "tired", "vitamin deficiency", "b12", "vitamin d",
            "thyroid", "cholesterol", "blood pressure", "bp high", "bp low",
            "kidney", "liver", "lungs", "joint pain", "arthritis", "knee pain",
            "detox", "body cleanse", "shilajit", "sea buckthorn", "omega",
            "sleep problem", "insomnia", "muscle cramp", "magnesium",
            "kidney stone", "urine problem", "liver fatty", "heart health",
            "bone health", "calcium", "weakness", "low energy", "always tired",
        ],
        "keywords_hi": [
            "immunity badhao", "kamzori", "thakan", "energy nahi", "takat nahi",
            "vitamin ki kami", "thyroid", "cholesterol", "bp", "blood pressure",
            "kidney", "liver", "jodon ka dard", "gathiya", "ghutne me dard",
            "shilajit", "takat", "stamina", "himmat", "neend nahi aati",
            "kidney stone", "pathri", "liver kharab", "liver fatty",
            "hadiyan kamzor", "bones weak", "dil ki bimari",
            "saans ki problem", "lungs", "phephde",
        ],
    },
    "body_care_shaping": {
        "products": [
            {"name": "Plump N Lift Combo", "price": 1199, "usp": "Naturally firm and lift breast tissue, improved elasticity"},
            {"name": "Plump N Lift Capsules", "price": 999, "usp": "Fuller firmer appearance, enhances confidence naturally"},
            {"name": "Plump N Lift Tailam", "price": 399, "usp": "Breast firming oil, visible results in 6 weeks"},
            {"name": "Bum Lift Combo", "price": 1199, "usp": "Firmer smoother curves, naturally lifted"},
            {"name": "Bum Lift Capsules", "price": 999, "usp": "Firm lift, smooth curve, enhanced shape"},
            {"name": "Bum Lift Oil", "price": 499, "usp": "Natural bum lift tailam, firmer curves in 8-12 weeks"},
            {"name": "Chin Up Facial Cellulite Reduction", "price": 599, "usp": "Double chin reduction, facial contouring, skin tightening in 4 weeks"},
            {"name": "Chin Up Facial Cellulite Reduction Kit", "price": 999, "usp": "Complete kit for chin and face tightening"},
            {"name": "Sea Algae Hydra Body Wash", "price": 399, "usp": "Clinically-inspired hydration, firms, plumps, 24h hydration"},
            {"name": "Bamboo Shoot White Tea Exfoliating Body Wash", "price": 399, "usp": "Gentle exfoliation, deep hydration, detoxifies"},
            {"name": "Detan Sandalwood Saffron Soap", "price": 599, "usp": "Tan removal, exfoliation, dark spot reduction"},
        ],
        "keywords_en": [
            "breast", "breast size", "breast firming", "bust", "breast enlargement",
            "butt lift", "bum lift", "hip", "body toning", "cellulite",
            "double chin", "chin fat", "face fat", "body wash", "soap",
            "underarm dark", "underarm smell", "body odour", "body shaping",
            "sagging", "loose skin", "firm body", "tone body", "curves",
            "breast small", "flat chest", "body confidence",
        ],
        "keywords_hi": [
            "breast badhana", "breast tight", "breast size", "stan badhana",
            "bum lift", "hip badhana", "body shape", "double chin",
            "chin fat", "body tone", "underarm kaale", "underarm badbu",
            "body wash", "sabun", "sharir ka shape", "curves",
            "breast chota", "stan dhila", "body tightening",
        ],
    },
}


def get_all_keywords():
    """Get ALL keywords (for ultra-fast free pre-filtering)."""
    all_kw = set()
    for cat in PRODUCT_CATALOG.values():
        all_kw.update(kw.lower() for kw in cat["keywords_en"])
        all_kw.update(kw.lower() for kw in cat["keywords_hi"])
    return all_kw


ALL_KEYWORDS = get_all_keywords()
# Also build single-word index for partial matching
ALL_SINGLE_WORDS = set()
for kw in ALL_KEYWORDS:
    ALL_SINGLE_WORDS.update(kw.split())
# Remove common words that cause false positives
ALL_SINGLE_WORDS -= {"no", "my", "for", "the", "in", "and", "or", "a", "is", "not", "me", "i", "ke", "ka", "ki", "se", "me", "hai", "ho", "nahi", "kya", "kaise"}


def is_potentially_relevant(text, threshold=1):
    """Ultra-fast FREE keyword check. No API call."""
    text_lower = text.lower()
    
    # Check exact phrase matches first (highest confidence)
    exact_matches = sum(1 for kw in ALL_KEYWORDS if kw in text_lower)
    if exact_matches >= threshold:
        return True
    
    # Check single word matches (catches partial/misspelled)
    words = set(text_lower.split())
    word_matches = len(words & ALL_SINGLE_WORDS)
    return word_matches >= 2  # At least 2 relevant words


def find_matching_categories(text):
    """Find ALL matching problem categories for a text. Returns sorted list."""
    text_lower = text.lower()
    matches = []

    for cat_name, cat_data in PRODUCT_CATALOG.items():
        score = 0
        matched = []
        for kw in cat_data["keywords_en"] + cat_data["keywords_hi"]:
            if kw.lower() in text_lower:
                score += 1
                matched.append(kw)
        if score > 0:
            matches.append({
                "category": cat_name,
                "score": score,
                "matched_keywords": matched,
                "products": cat_data["products"],
            })

    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches


def get_best_products_for_problem(text, max_products=3):
    """Get the most relevant products for a problem. Returns product dicts."""
    matches = find_matching_categories(text)
    if not matches:
        return []
    
    top = matches[0]
    return top["products"][:max_products]


def get_product_recommendation_text(text):
    """Get a formatted recommendation string for AI prompts."""
    products = get_best_products_for_problem(text)
    if not products:
        return "No specific product match - give general wellness advice"
    
    lines = []
    for p in products:
        lines.append(f"- {p['name']} (₹{p['price']}) - {p['usp']}")
    return "\n".join(lines)