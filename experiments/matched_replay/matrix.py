ANCHORS = ("all_visible", "snap_correct", "quest8")
EXTRAS = {
    "niah_multikey_2": ("snap_blind","snap_mismatched"),
    "niah_multivalue": ("quest_frozen",),
    "niah_multikey_3": ("quest16","snap_gold","snap_random"),
    "niah_single_3": ("quest16",),
    "cwe": ("snap_blind",),
    "qa_1": ("snap_blind","quest_frozen"),
}

DEV = "Matched development"
CONFIRMATION = "Matched confirmation"
QA_RESTORATION = "Exploratory QA restoration"
MATCHED = (DEV, CONFIRMATION, QA_RESTORATION)
CELLS = ([(task, arm) for task in EXTRAS for arm in ANCHORS]
         + [(task, arm) for task, arms in EXTRAS.items() for arm in arms])
