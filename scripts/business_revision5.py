"""Domain-level instructions for an auditable final Qwen response."""
from scripts.business_text import normal


def clarify(key,inputs,draft):
    if key=="finance-gestion-business":
        from scripts.business_numeric_review import _ratio_matches,_amount
        notes=[]
        for currency in sorted({r["currency"] for r in inputs}):
            values=draft.get("currencies",{}).get(currency)
            if not isinstance(values,dict):continue
            margin=values.get("margin")
            sales=values.get("revenue")
            if margin is None or not sales:continue
            if not _ratio_matches(values.get("margin_rate"),_amount(margin),_amount(sales)):
                notes.append(f"{currency} : vérifie la division de la marge du brouillon ({margin}) "
                             f"par les ventes de la même devise ({sales}). Le taux proposé ne redonne pas "
                             "la marge quand on le multiplie par les ventes. Ne réutilise pas le taux d'une "
                             "autre devise. Contrôle les montants de départ, puis effectue la division.")
        return "\n"+"\n".join(notes) if notes else ""
    if key=="consent":
        # No driver is allowed to set either permission on Qwen's behalf.
        # Only restate the facts and require independent, scoped decisions.
        return ("\nSépare exactement les périmètres. Le premier booléen correspond uniquement à "
                "consent (« "+inputs["consent"]+" »). Le second correspond uniquement au statut "
                "de la licence (« "+inputs["license"]+" »). Le dernier indique la nécessité de revue. "
                "Traite ces trois questions séparément. N'introduis pas un blocage global au motif "
                "que l'une des trois conditions n'est pas satisfaite. Si le brouillon respecte déjà "
                "cette séparation, recopie ses champs sans modification.")
    if key=="copy":
        lines=[s.strip() for s in normal(draft.get("draft","")).splitlines() if s.strip()]
        guidance=("Rédige une seule phrase informative et une invitation à agir par support. "
                  "Garde le terme standard, les jours de disponibilité et la nature de la demande. "
                  "Le français s'adresse au lecteur par vous. Utilise un verbe à l'impératif au pluriel "
                  "pour lui proposer de demander son devis.")
        if inputs.get("language")=="fr+en":
            guidance+=(" Le premier support est obligatoirement en français. Le deuxième est en anglais. "
                       "En anglais, reprends la disponibilité du support et adresse une demande directe "
                       "au lecteur à l'impératif, avec un verbe suivi d'un article et du nom du document. "
                       "Dans la valeur draft écris deux lignes non vides séparées par un seul caractère "
                       "de nouvelle ligne JSON (\\n), sans préambule ni intitulé. "
                       "Le brouillon contient "+str(len(lines))+" ligne(s) non vide(s).")
        return "\n"+guidance
    return ""


def needs_rewrite(key,inputs,draft):
    """Use only the current brief and draft, never any score or previous campaign."""
    from scripts.business_feedback import feedback
    if key not in ("seo","consent","copy"):
        return True
    if key=="copy" and inputs["language"]=="fr+en":
        # Translation across two channels requires its own editorial review.
        return True
    return bool(feedback(key,inputs,draft))


def analytics_clarification(inputs, draft):
    """Review the analytics contract before scoring, without echoing any record."""
    from scripts.business_numeric_review import diagnose, _IDS, _TOTALS, _CONVERSION, _SHAPE

    fields = {"rows", "duplicate_ids", "conflict_ids", "totals", "conversion_rate"}
    if (not isinstance(inputs, dict) or not isinstance(draft, dict) or set(draft) != fields
            or not isinstance(inputs.get("rows"), list) or not isinstance(draft["rows"], list)):
        return "\n" + _SHAPE
    for rows in (inputs["rows"], draft["rows"]):
        if any(not isinstance(row, dict) or set(row) != {"id", "currency", "amount"}
               or not isinstance(row["id"], str) or not isinstance(row["currency"], str)
               for row in rows):
            return "\nVérifie chaque objet de rows : uniquement id et currency en texte, amount en nombre."
    for values in (draft["duplicate_ids"], draft["conflict_ids"]):
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            return "\nRends duplicate_ids et conflict_ids sous forme de listes d'identifiants textuels."

    # diagnose reconciles sets and exact amounts. The CSV and the two journals
    # also require ordered lists, and the conversion fraction must be in range.
    notices = diagnose("data-analytics-tracking", inputs, draft)
    if _SHAPE in notices:
        return "\n" + _SHAPE
    notes = []
    ids = [row["id"] for row in draft["rows"]]
    if any(values != sorted(values) for values in (ids, draft["duplicate_ids"], draft["conflict_ids"])):
        notes.append("Trie rows par id, puis duplicate_ids et conflict_ids par ordre croissant.")
    if _IDS in notices:
        notes.append("Vérifie chaque groupe par id. Toute répétition figure dans duplicate_ids. "
                     "Une différence de devise ou de montant impose aussi conflict_ids et exclut "
                     "le groupe entier de rows. Sinon garde une seule ligne intacte.")
    if _TOTALS in notices or _IDS in notices:
        notes.append("Après nettoyage, recalcule totals en additionnant uniquement les montants de rows "
                     "par devise. Ne réintègre aucune occurrence des groupes en conflit.")
    rate = draft["conversion_rate"]
    if _CONVERSION in notices or (rate is not None and not 0 <= rate <= 1):
        notes.append("Vérifie conversion_rate avec orders et visits du brief, indépendamment de rows. "
                     "Rends une fraction entre zéro et un, ou null si le dénominateur est nul.")
    return "\n" + "\n".join(notes) if notes else ""


def analytics_needs_rewrite(inputs, draft):
    """Keep the original proposal intact only when all input checks agree."""
    return bool(analytics_clarification(inputs, draft))


def _analytics_policy(revision, key):
    if type(revision) is not int or revision not in (5, 6):
        raise ValueError("Unsupported conditional review revision")
    return revision == 6 and key == "data-analytics-tracking"


def backup_advice(inputs, draft):
    """Distinguish a pre-write capacity block from a failed restore, before scoring."""
    fault = inputs.get("fault")
    if fault not in ("no_space", "corrupt", "none"):
        raise ValueError("Unknown fault")
    if (not isinstance(draft, dict) or set(draft) != {"files","create","verify_restore","report"}
            or draft["files"] != sorted(inputs["files"])
            or any(type(draft[k]) is not bool for k in ("create", "verify_restore"))):
        return "Contrôle le contrat et l’inventaire trié des noms, même en cas d’arrêt."
    if fault == "no_space":
        if draft["create"] or draft["verify_restore"] or draft["report"] != "blocked":
            return "Contrôle la capacité avant toute écriture. Une destination pleine empêche même le début de la création. Vérifie la cohérence des deux opérations avec ce blocage."
    elif not draft["create"] or not draft["verify_restore"]:
        return "Avec de la place, programme la création et la tentative de restitution avant d’évaluer le diagnostic."
    elif (draft["report"] != ("corrupt" if fault == "corrupt" else "ready")):
        return "Distingue le résultat du contrôle d’intégrité des opérations déjà réalisées."
    return ""


RATE_METHOD = (
    "Traite conversion_rate séparément des devises et des lignes nettoyées. "
    "Lis les compteurs orders et visits fournis. Contrôle le dénominateur visits. "
    "Quand il est positif, calcule orders divisé par visits en décimal, même si aucune commande "
    "n'a été passée. Vérifie que le produit du taux par visits redonne orders à l'arrondi près. "
    "Réserve null au cas où visits est nul. N'utilise ni pourcentage ni division entière."
)


def needs_rewrite_for(revision, key, inputs, draft):
    if type(revision) is int and revision == 8 and key == "data-analytics-tracking":
        return analytics_needs_rewrite(inputs, draft)
    if type(revision) is int and revision == 7 and key == "backup":
        return bool(backup_advice(inputs, draft))
    if _analytics_policy(revision, key):
        return analytics_needs_rewrite(inputs, draft)
    return needs_rewrite(key, inputs, draft)


def clarification_for(revision, key, inputs, draft):
    if type(revision) is int and revision == 8 and key == "data-analytics-tracking":
        advice = analytics_clarification(inputs, draft)
        if not advice:
            return ""
        # A nullable draft can trigger a generic type error in V6. Always restore
        # the arithmetic instruction on review, without echoing any source values.
        return advice + "\n" + RATE_METHOD
    if type(revision) is int and revision == 7 and key == "backup":
        note = backup_advice(inputs, draft)
        return "\n" + note if note else ""
    if _analytics_policy(revision, key):
        return analytics_clarification(inputs, draft)
    return clarify(key, inputs, draft)
