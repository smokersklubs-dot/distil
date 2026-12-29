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
