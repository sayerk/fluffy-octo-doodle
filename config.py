"""
Configuration: drug lists, disease area mappings, biosimilar dates, dosing schedules.
All drug name searches are case-insensitive substrings applied to VMP_PRODUCT_NAME.
"""

# ---------------------------------------------------------------------------
# Drug search terms → ingredient name
# Each entry: (ingredient_name, [search_terms])
# Search terms are matched case-insensitively against VMP_PRODUCT_NAME
# ---------------------------------------------------------------------------
DRUG_SEARCH_MAP = [
    # Oncology — checkpoint inhibitors
    ("pembrolizumab",       ["pembrolizumab"]),
    ("nivolumab",           ["nivolumab"]),
    ("atezolizumab",        ["atezolizumab"]),
    ("durvalumab",          ["durvalumab"]),
    ("ipilimumab",          ["ipilimumab"]),
    ("cemiplimab",          ["cemiplimab"]),
    # Oncology — anti-HER2
    ("trastuzumab",         ["trastuzumab"]),          # covers all biosimilars
    ("pertuzumab",          ["pertuzumab"]),
    ("trastuzumab deruxtecan", ["trastuzumab deruxtecan", "fam-trastuzumab", "enhertu"]),
    ("trastuzumab emtansine",  ["trastuzumab emtansine", "ado-trastuzumab", "kadcyla"]),
    # Oncology — anti-CD20
    ("rituximab",           ["rituximab"]),
    ("obinutuzumab",        ["obinutuzumab"]),
    # Oncology — other
    ("bevacizumab",         ["bevacizumab"]),
    ("cetuximab",           ["cetuximab"]),
    ("daratumumab",         ["daratumumab"]),
    ("ramucirumab",         ["ramucirumab"]),
    # Autoimmune — anti-TNF
    ("adalimumab",          ["adalimumab"]),
    ("infliximab",          ["infliximab"]),
    ("golimumab",           ["golimumab"]),
    ("certolizumab pegol",  ["certolizumab"]),
    # Autoimmune — interleukin inhibitors
    ("ustekinumab",         ["ustekinumab"]),
    ("secukinumab",         ["secukinumab"]),
    ("ixekizumab",          ["ixekizumab"]),
    ("risankizumab",        ["risankizumab"]),
    ("guselkumab",          ["guselkumab"]),
    ("bimekizumab",         ["bimekizumab"]),
    ("vedolizumab",         ["vedolizumab"]),
    ("tocilizumab",         ["tocilizumab"]),
    ("sarilumab",           ["sarilumab"]),
    ("dupilumab",           ["dupilumab"]),
    ("mepolizumab",         ["mepolizumab"]),
    ("benralizumab",        ["benralizumab"]),
    ("omalizumab",          ["omalizumab"]),
    ("tezepelumab",         ["tezepelumab"]),
    # Neurology
    ("ocrelizumab",         ["ocrelizumab"]),
    ("ofatumumab",          ["ofatumumab"]),
    ("natalizumab",         ["natalizumab"]),
    # Ophthalmology
    ("aflibercept",         ["aflibercept"]),
    ("ranibizumab",         ["ranibizumab"]),
    ("brolucizumab",        ["brolucizumab"]),
    ("faricimab",           ["faricimab"]),
    # Other
    ("denosumab",           ["denosumab"]),
    ("erenumab",            ["erenumab"]),
    ("fremanezumab",        ["fremanezumab"]),
    ("galcanezumab",        ["galcanezumab"]),
    ("nirsevimab",          ["nirsevimab"]),
    ("palivizumab",         ["palivizumab"]),
]

# ---------------------------------------------------------------------------
# Ingredient → primary disease area
# ---------------------------------------------------------------------------
DISEASE_AREA_MAP = {
    "pembrolizumab":           "Oncology (IO)",
    "nivolumab":               "Oncology (IO)",
    "atezolizumab":            "Oncology (IO)",
    "durvalumab":              "Oncology (IO)",
    "ipilimumab":              "Oncology (IO)",
    "cemiplimab":              "Oncology (IO)",
    "trastuzumab":             "Oncology (HER2)",
    "pertuzumab":              "Oncology (HER2)",
    "trastuzumab deruxtecan":  "Oncology (HER2)",
    "trastuzumab emtansine":   "Oncology (HER2)",
    "rituximab":               "Oncology (CD20)",
    "obinutuzumab":            "Oncology (CD20)",
    "bevacizumab":             "Oncology (other)",
    "cetuximab":               "Oncology (other)",
    "daratumumab":             "Oncology (other)",
    "ramucirumab":             "Oncology (other)",
    "adalimumab":              "RA / Autoimmune",
    "infliximab":              "IBD / Autoimmune",
    "golimumab":               "RA / Autoimmune",
    "certolizumab pegol":      "RA / Autoimmune",
    "ustekinumab":             "Psoriasis / Derm",
    "secukinumab":             "Psoriasis / Derm",
    "ixekizumab":              "Psoriasis / Derm",
    "risankizumab":            "Psoriasis / Derm",
    "guselkumab":              "Psoriasis / Derm",
    "bimekizumab":             "Psoriasis / Derm",
    "vedolizumab":             "IBD / Autoimmune",
    "tocilizumab":             "RA / Autoimmune",
    "sarilumab":               "RA / Autoimmune",
    "dupilumab":               "Respiratory / Atopic",
    "mepolizumab":             "Respiratory / Atopic",
    "benralizumab":            "Respiratory / Atopic",
    "omalizumab":              "Respiratory / Atopic",
    "tezepelumab":             "Respiratory / Atopic",
    "ocrelizumab":             "Neurology (MS)",
    "ofatumumab":              "Neurology (MS)",
    "natalizumab":             "Neurology (MS)",
    "aflibercept":             "Ophthalmology",
    "ranibizumab":             "Ophthalmology",
    "brolucizumab":            "Ophthalmology",
    "faricimab":               "Ophthalmology",
    "denosumab":               "Osteoporosis / Bone",
    "erenumab":                "Migraine",
    "fremanezumab":            "Migraine",
    "galcanezumab":            "Migraine",
    "nirsevimab":              "Other",
    "palivizumab":             "Other",
}

# ---------------------------------------------------------------------------
# Common brand / biosimilar names per ingredient (for labelling)
# ---------------------------------------------------------------------------
BRAND_NAMES = {
    "pembrolizumab":           "Keytruda",
    "nivolumab":               "Opdivo",
    "atezolizumab":            "Tecentriq",
    "durvalumab":              "Imfinzi",
    "ipilimumab":              "Yervoy",
    "cemiplimab":              "Libtayo",
    "trastuzumab":             "Herceptin/biosimilars",
    "pertuzumab":              "Perjeta",
    "trastuzumab deruxtecan":  "Enhertu",
    "trastuzumab emtansine":   "Kadcyla",
    "rituximab":               "MabThera/biosimilars",
    "obinutuzumab":            "Gazyvaro",
    "bevacizumab":             "Avastin/biosimilars",
    "cetuximab":               "Erbitux",
    "daratumumab":             "Darzalex",
    "ramucirumab":             "Cyramza",
    "adalimumab":              "Humira/biosimilars",
    "infliximab":              "Remicade/biosimilars",
    "golimumab":               "Simponi",
    "certolizumab pegol":      "Cimzia",
    "ustekinumab":             "Stelara/biosimilars",
    "secukinumab":             "Cosentyx",
    "ixekizumab":              "Taltz",
    "risankizumab":            "Skyrizi",
    "guselkumab":              "Tremfya",
    "bimekizumab":             "Bimzelx",
    "vedolizumab":             "Entyvio",
    "tocilizumab":             "RoActemra/biosimilars",
    "sarilumab":               "Kevzara",
    "dupilumab":               "Dupixent",
    "mepolizumab":             "Nucala",
    "benralizumab":            "Fasenra",
    "omalizumab":              "Xolair/biosimilars",
    "tezepelumab":             "Tezspire",
    "ocrelizumab":             "Ocrevus",
    "ofatumumab":              "Kesimpta",
    "natalizumab":             "Tysabri",
    "aflibercept":             "Eylea",
    "ranibizumab":             "Lucentis/biosimilars",
    "brolucizumab":            "Beovu",
    "faricimab":               "Vabysmo",
    "denosumab":               "Prolia/Xgeva",
    "erenumab":                "Aimovig",
    "fremanezumab":            "Ajovy",
    "galcanezumab":            "Emgality",
    "nirsevimab":              "Beyfortus",
    "palivizumab":             "Synagis",
}

# ---------------------------------------------------------------------------
# Approximate biosimilar entry dates in England (YYYY-MM)
# ---------------------------------------------------------------------------
BIOSIMILAR_ENTRY_DATES = {
    "infliximab":     "2015-02",
    "rituximab":      "2017-06",
    "trastuzumab":    "2018-11",
    "adalimumab":     "2018-10",
    "bevacizumab":    "2020-09",
    "ustekinumab":    "2024-01",
    "tocilizumab":    "2023-03",
    "ranibizumab":    "2022-03",
    "omalizumab":     "2024-07",
}

# ---------------------------------------------------------------------------
# Drugs with biosimilar competition available (Y/N for output tables)
# ---------------------------------------------------------------------------
BIOSIMILAR_AVAILABLE = {
    drug: (drug in BIOSIMILAR_ENTRY_DATES)
    for drug in DISEASE_AREA_MAP
}

# ---------------------------------------------------------------------------
# VMP unit normalization: MICROLITRE → ML (÷1000), else keep as-is.
# Applied before aggregation so all liquid quantities end up in millilitres.
# ---------------------------------------------------------------------------
MICROLITRE_DRUGS = {
    "aflibercept",
    "ranibizumab",   # most biosimilar intravitreal products still in ML but normalise safely
    "brolucizumab",
    "faricimab",
}

# ---------------------------------------------------------------------------
# Approximate VMP units consumed per patient per year (after normalization)
# Units: ML/year for most drugs, VIALS/year for VIAL-reported drugs (e.g.
# trastuzumab deruxtecan, trastuzumab emtansine).
#
# Calculation basis:
#   VMP_units/yr = standard_dose_size(ml or vials) × doses_per_year
#
# Note: these are approximations; actual usage varies by indication/weight.
# Ophthalmic drugs are per-eye; most patients are unilateral.
# ---------------------------------------------------------------------------
VMP_UNITS_PER_PATIENT_YEAR = {
    # Checkpoint inhibitors
    "pembrolizumab":           138,  # 200mg Q3W: 8ml × 17.3
    "nivolumab":               312,  # 240mg Q4W: 24ml × 13
    "atezolizumab":            346,  # 1200mg Q3W: 20ml × 17.3
    "durvalumab":              195,  # 1500mg Q8W: 30ml × 6.5
    "ipilimumab":              160,  # 200mg × 4 doses: ~40ml × 4
    "cemiplimab":              121,  # 350mg Q3W: 7ml × 17.3
    # HER2
    "trastuzumab":             100,  # mix SC 5ml Q3W (87) and IV ~120ml; blended
    "pertuzumab":              242,  # 840mg Q3W: 14ml × 17.3
    "trastuzumab deruxtecan":   68,  # ~4 vials/dose Q3W × 17 (VIAL unit)
    "trastuzumab emtansine":    43,  # ~2.5 vials/dose Q3W × 17 (VIAL unit)
    # CD20
    "rituximab":               380,  # NHL: ~63ml/dose × 6 doses
    "obinutuzumab":            320,  # CLL: 40ml/dose × 8 doses yr1
    # Other onco
    "bevacizumab":             250,  # 400mg Q2W: 16ml × 26 ÷ 1.7 blended
    "cetuximab":              2000,  # 500mg/m² Q2W: ~85ml × 26 (high volume)
    "daratumumab":             180,  # SC 1800mg/15ml Q4W: 15ml × 12
    "ramucirumab":             291,  # 560mg Q2W: 11.2ml × 26
    # Anti-TNF
    "adalimumab":               21,  # 40mg/0.8ml Q2W: 0.8ml × 26
    "infliximab":              228,  # 350mg Q8W: 35ml × 6.5
    "golimumab":                65,  # 200mg IV Q8W: 10ml × 6.5 (approx)
    "certolizumab pegol":       26,  # 200mg/1ml Q2W: 1ml × 26
    # IL inhibitors
    "ustekinumab":               9,  # SC 90mg/1ml Q12W × 4.3 + IV induction
    "secukinumab":              26,  # 300mg Q4W: 2ml × 13
    "ixekizumab":               13,  # 80mg/1ml Q4W: 1ml × 13
    "risankizumab":              4,  # 150mg/1ml Q12W: 1ml × 4.3
    "guselkumab":                7,  # 100mg/1ml Q8W: 1ml × 6.5
    "bimekizumab":              13,  # 320mg/2ml Q8W: 2ml × 6.5
    "vedolizumab":              65,  # 300mg Q8W: ~10ml concentrate × 6.5
    "tocilizumab":              80,  # mix SC (23) and IV (208): blended
    "sarilumab":                30,  # 200mg/1.14ml Q2W: 1.14ml × 26
    "dupilumab":                52,  # 300mg/2ml Q2W: 2ml × 26
    "mepolizumab":              12,  # 100mg/1ml monthly: 1ml × 12
    "benralizumab":              8,  # 30mg/1ml Q8W: 1ml × 8
    "omalizumab":               20,  # ~1ml Q2W–Q4W: ~20ml/yr (weight-dependent)
    "tezepelumab":              25,  # 210mg/1.91ml Q4W: 1.91ml × 13
    # Neurology
    "ocrelizumab":             120,  # 600mg Q6M: 60ml × 2
    "ofatumumab":                5,  # 20mg/0.4ml monthly SC: 0.4ml × 12
    "natalizumab":             195,  # 300mg/15ml Q4W: 15ml × 13
    # Ophthalmology (volumes in ML after unit normalization; ~0.05–0.09ml per injection)
    "aflibercept":            0.36,  # 2mg/50μL: 0.05ml × 8, or 3.6mg/90μL: 0.09ml × 8
    "ranibizumab":            0.40,  # 0.5mg/50μL: 0.05ml × 8
    "brolucizumab":           0.50,  # 6mg/200μL: 0.2ml × 6 (but mix of formulations; use high dose)
    "faricimab":              1.40,  # 6mg/50μL: ~0.05ml Q4W × 6, or 21mg/175μL: 0.175ml × 8
    # Other
    "denosumab":               1.8,  # SC 1ml Q6M (Prolia) = 2ml/yr; Xgeva 1.7ml Q4W = 22ml/yr; blended ~2
    "erenumab":               12,   # 70mg/1ml monthly: 1ml × 12
    "fremanezumab":           12,   # 225mg/1.5ml monthly: 1.5ml × 12 or 675mg Q3M
    "galcanezumab":           12,   # 120mg/1ml monthly: 1ml × 12
    "nirsevimab":              1,   # single dose seasonal
    "palivizumab":             5,   # 5 monthly doses per RSV season
}

# Keep legacy name for backwards compatibility
ITEMS_PER_PATIENT_YEAR = {
    # Checkpoint inhibitors — Q3W (17 doses/yr) or Q6W (8.7 doses/yr); use 17
    "pembrolizumab":           17,
    "nivolumab":               17,   # Q4W = 13; Q2W = 26; use 17 as midpoint
    "atezolizumab":            17,
    "durvalumab":              8,    # Q4W maintenance
    "ipilimumab":              4,    # 4-dose induction only
    "cemiplimab":              17,
    # HER2
    "trastuzumab":             17,   # Q3W; 18 cycles standard
    "pertuzumab":              17,
    "trastuzumab deruxtecan":  17,
    "trastuzumab emtansine":   17,
    # CD20
    "rituximab":               8,    # 2 courses × 4 infusions typical
    "obinutuzumab":            6,
    # Other onco
    "bevacizumab":             17,   # Q3W with chemo
    "cetuximab":               26,   # weekly
    "daratumumab":             24,   # weekly loading then Q4W maintenance
    "ramucirumab":             17,
    # Anti-TNF
    "adalimumab":              26,   # Q2W
    "infliximab":              6,    # 0,2,6wk induction + Q8W = ~6/yr
    "golimumab":               12,   # monthly IV
    "certolizumab pegol":      17,   # loading × 3, then Q2W or Q4W
    # IL inhibitors
    "ustekinumab":             6,    # induction + Q12W
    "secukinumab":             13,   # monthly after loading
    "ixekizumab":              13,
    "risankizumab":            4,    # Q12W
    "guselkumab":              6,    # 0,4wk then Q8W ≈ 6
    "bimekizumab":             8,    # Q4W or Q8W
    "vedolizumab":             8,    # 0,2,6wk induction + Q8W ≈ 8
    "tocilizumab":             13,   # monthly SC or Q4W IV
    "sarilumab":               26,   # Q2W SC
    "dupilumab":               26,   # Q2W SC
    "mepolizumab":             12,   # monthly SC
    "benralizumab":            8,    # Q4W × 3 then Q8W
    "omalizumab":              17,   # Q2W–Q4W; 17 as midpoint
    "tezepelumab":             12,   # monthly SC
    # Neurology
    "ocrelizumab":             2,    # Q6M
    "ofatumumab":              13,   # monthly after loading
    "natalizumab":             13,   # Q4W
    # Ophthalmology — per eye; most bilateral patients rare for wet AMD
    "aflibercept":             8,    # pro-re-nata after loading; ~8/yr
    "ranibizumab":             8,
    "brolucizumab":            6,
    "faricimab":               6,
    # Other
    "denosumab":               2,    # Q6M (Prolia); Xgeva Q4W = 13 — blended 3
    "erenumab":                12,
    "fremanezumab":            12,   # or quarterly = 4; use monthly 12
    "galcanezumab":            12,
    "nirsevimab":              1,    # single dose seasonal
    "palivizumab":             5,    # 5 monthly doses per RSV season
}

# ---------------------------------------------------------------------------
# NHSBSA CKAN API endpoint
# ---------------------------------------------------------------------------
NHSBSA_CKAN_API = "https://opendata.nhsbsa.net/api/3/action"
SCMD_DATASET_ID  = "secondary-care-medicines-data-indicative-price"

# Output directories
DATA_DIR    = "data"
CACHE_DIR   = "data/raw"
OUTPUT_DIR  = "outputs"
