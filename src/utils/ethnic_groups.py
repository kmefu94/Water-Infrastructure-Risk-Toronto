"""Group census ethnic origin labels into 8 broad groups. Moved from WardTrans.ipynb."""
import re


def starts_word(term: str, text: str) -> bool:
    # match only at the start of a word, so "edo" no longer matches "macedonian"
    return re.search(r"\b" + re.escape(term), text) is not None


def origin_group(variable: str) -> str:
    v = str(variable).strip().lower()

    # Indigenous
    if any(starts_word(x, v) for x in [
        "indigenous", "first nations", "north american indian", "métis", "metis", "inuit",
        "cree", "ojib", "algonquin", "anishinaabe", "iroquois", "haudenosaunee",
        "dene", "blackfoot", "mohawk", "maliseet", "mi'kmaq", "mikmaq",
        "huron", "wendat", "innu", "montagnais", "oji-cree", "saulteaux",
        "abenaki", "atikamekw", "cherokee", "maya", "mayan", "qalipu"
    ]):
        return "indigenous"

    # South Asian
    if any(starts_word(x, v) for x in [
        "indian", "east indian", "pakistani", "punjabi", "tamil", "bengali",
        "bangladeshi", "sri lankan", "gujarati", "nepali", "goan",
        "kashmiri", "telugu", "sinhalese", "malayali", "jatt", "south asian"
    ]):
        return "south_asian"

    # East / Southeast Asian
    if any(starts_word(x, v) for x in [
        "chinese", "filipino", "vietnamese", "korean", "japanese", "thai",
        "cambodian", "khmer", "laotian", "indonesian", "malaysian", "taiwanese",
        "hong konger", "singaporean", "burmese", "mongolian", "tibetan",
        "hmong", "igorot", "ilocano", "east and southeast asian",
        "east or southeast asian", "southeast asian"
    ]):
        return "east_se_asian"

    # Black / African / Caribbean
    if any(starts_word(x, v) for x in [
        "african", "black", "jamaican", "haitian", "nigerian", "somali",
        "ethiopian", "eritrean", "ghanaian", "cameroonian", "congolese", "sudanese",
        "rwandan", "burundian", "kenyan", "ugandan", "tanzanian", "zimbabwean",
        "ivorian", "senegalese", "guinean", "beninese", "libyan", "yoruba",
        "igbo", "ibo", "akan", "ashanti", "ewe", "fulani", "wolof", "oromo",
        "amhara", "bantu", "tigrinya", "tigrian", "dinka", "harari", "edo",
        "african caribbean", "african canadian", "african american",
        "african nova scotian", "caribbean", "west indian", "barbadian",
        "grenadian", "vincentian", "vincentian/grenadinian", "st. lucian",
        "trinidadian", "tobagonian", "indo-caribbean", "indo-guyanese"
    ]):
        return "black"

    # Middle Eastern / West Asian / Arab
    if any(starts_word(x, v) for x in [
        "arab", "iranian", "persian", "lebanese", "afghan", "turkish", "turk",
        "iraqi", "palestinian", "syrian", "egyptian", "algerian", "moroccan",
        "tunisian", "yemeni", "jordanian", "israeli", "armenian", "assyrian",
        "chaldean", "kurd", "kazakh", "kyrgyz", "uzbek", "uighur", "turkmen",
        "azerbaijani", "tajik", "georgian", "hazara", "saudi", "kuwaiti",
        "west asian", "west central asian", "middle eastern",
        "west or central asian or middle eastern"
    ]):
        return "middle_eastern"

    # Latin American
    if any(starts_word(x, v) for x in [
        "mexican", "brazilian", "colombian", "peruvian", "chilean", "cuban",
        "venezuelan", "ecuadorian", "argentinian", "guatemalan", "salvadorean",
        "dominican", "nicaraguan", "honduran", "paraguayan", "uruguayan",
        "costa rican", "panamanian", "bolivian", "belizean", "puerto rican",
        "latin american", "latin, central or south american",
        "latin, central and south american", "hispanic"
    ]):
        return "latin_american"

    # European / White
    if any(starts_word(x, v) for x in [
        "canadian", "québécois", "quebecois", "french canadian", "acadian",
        "english", "irish", "scottish", "welsh", "british", "british isles",
        "northern irish", "channel islander", "cornish", "manx", "celtic",
        "french", "alsatian", "corsican", "gaspesian", "norman",
        "german", "bavarian", "dutch", "flemish", "belgian", "luxembourger",
        "swiss", "austrian", "finnish", "swedish", "norwegian", "danish",
        "icelandic", "frisian", "northern european", "western european",
        "european", "caucasian", "white",
        "italian", "sicilian", "maltese", "portuguese", "spanish", "catalan",
        "greek", "cypriot", "albanian", "macedonian", "slovenian", "croatian",
        "serbian", "bosnian", "montenegrin", "kosovar", "romanian", "hungarian",
        "czech", "slovak", "polish", "ukrainian", "russian", "lithuanian",
        "latvian", "estonian", "bulgarian", "moldovan", "byelorussian",
        "slavic", "yugoslavian", "czechoslovakian", "eastern european",
        "southern european", "roma", "gypsy", "basque", "breton",
        "newfoundlander", "nova scotian", "new brunswicker", "ontarian",
        "albertan", "saskatchewanian", "manitoban", "british columbian",
        "prince edward islander", "cape bretoner", "franco ontarian",
        "north american, n.o.s.", "other north american origins"
    ]):
        return "european"

    # Oceania
    if any(starts_word(x, v) for x in [
        "australian", "new zealander", "fijian", "hawaiian", "maori",
        "samoan", "polynesian", "pacific islands", "oceania"
    ]):
        return "other"

    return "other"
