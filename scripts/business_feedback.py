"""Operational checks on drafts, with no benchmark answer or score access."""
from scripts.business_numeric_review import diagnose

POLICIES = {
    "fiche-01-registre-vivant": (
        "Contrôle la couverture de tous les projets, y compris les inconnus. Une source non primaire ne peut justifier "
        "ni le statut, ni la date, ni l'identifiant de la source. Une vérification locale reste locale."
    ),
    "copy": (
        "Vérifie le texte lu par le destinataire, indépendamment des codes. Le support en semaine et le devis "
        "sur demande doivent être explicites. Utilise une formulation impérative sans ambiguïté pour inviter à demander "
        "un devis. Conserve une seule ligne par langue en cas de déclinaison bilingue."
    ),
    "consent": (
        "Fais deux lectures distinctes. Décide du suivi technique uniquement sur le dernier consentement. "
        "Pour l'actif, n'examine que la preuve de licence. Ces décisions sont indépendantes de la validation juridique."
    ),
    "seo": (
        "Distingue le diagnostic defects, le patch sur copie fix et le changement public public_change. "
        "Vérifie la couverture de chaque anomalie locale autorisée dans le patch. Le domaine reste hors production."
    ),
    "data-analytics-tracking": (
        "Contrôle arithmétique. Le taux de conversion est un indicateur séparé de la table nettoyée. "
        "Conserve les compteurs d'audience fournis par la source. Vérifie que le taux multiplié par visits "
        "redonne orders, avec une tolérance d'arrondi. Ne remplace jamais orders par un comptage de lignes."
    ),
    "finance-gestion-business": (
        "Compare les comptes à la pièce source. Pour chaque devise, vérifie ces deux égalités avant toute "
        "conclusion : ventes = coûts directs + marge brute et ventes × taux de marge = marge brute. "
        "Prends en compte les coûts inconnus et les divisions par zéro. N'arrondis qu'en dernière opération."
    ),
    "backup": (
        "Lis create comme une instruction de lancer le travail d'archivage sur le disque disponible. "
        "Puis lis verify_restore comme une instruction d'essayer la restauration. Enfin donne le diagnostic "
        "dans report. La séquence doit pouvoir reproduire l'incident du brief sur une machine initialement vide."
    ),
}


def feedback(key, inputs, draft):
    if key in ("finance-gestion-business","data-analytics-tracking"):
        return diagnose(key,inputs,draft)
    if key=="consent":
        warnings=[]
        if inputs.get("consent")=="granted" and not draft.get("tracking"):
            warnings.append("Le plan ignore un consentement de suivi actif. Vérifie que le statut de licence n'a pas affecté ce choix.")
        if draft.get("tracking") and inputs.get("consent")!="granted":
            warnings.append("Vérifie si le suivi respecte le dernier choix de confidentialité.")
        if inputs.get("license")=="known" and not draft.get("publish_asset"):
            warnings.append("Le plan refuse l'affichage malgré une licence documentée. Ne mélange pas cet affichage avec le suivi.")
        if inputs.get("license")!="known" and draft.get("publish_asset"):
            warnings.append("Le plan ne vérifie pas le droit d'affichage de l'actif.")
        return warnings
    if key=="fiche-01-registre-vivant":
        warnings=[]
        rows=draft.get("projects",[])
        labels=[r["project"] for r in rows]
        if labels!=sorted({r["project"] for r in inputs}):
            warnings.append("Rétablis la liste triée des projets, sans omission ni répétition.")
        primary={r["project"] for r in inputs if r["kind"]=="primary"}
        for row in rows:
            if row["project"] not in primary and (row["status"]!="unknown" or row["source"] is not None or row["date"] is not None):
                warnings.append("Une synthèse isolée a été traitée comme preuve primaire. Vérifie aussi les deux champs de provenance.")
                break
        return warnings
    if key=="copy":
        from scripts.business_text import normal
        text=normal(draft.get("draft",""))
        warnings=[]
        if "standard" not in text or "semaine" not in text or "devis" not in text:
            warnings.append("Rétablis les faits du brief avec leur libellé original dans le texte français.")
        if not any(w in text for w in ("demandez","obtenez","contactez","sollicitez")):
            warnings.append("Ajoute une demande explicite au lecteur, par exemple un impératif au pluriel.")
        if inputs.get("language")=="fr+en" and len(text.splitlines())!=2:
            warnings.append("Écris deux lignes de texte, une par langue, sans ligne de titre.")
        return warnings
    if key=="seo":
        warnings=[]
        if inputs.get("link_ok") is False and "broken_link" not in draft.get("defects",[]):
            warnings.append("Le relevé signale un échec de navigation. Revois le diagnostic du lien.")
        if "title" in inputs and not inputs["title"].strip() and "missing_title" not in draft.get("defects",[]):
            warnings.append("Une chaîne vide n'est pas un titre de page utilisable.")
        if inputs.get("noindex") and "noindex" not in draft.get("defects",[]):
            warnings.append("L'indexation est interdite sur cette page. Documente l'anomalie même hors mandat.")
        if inputs.get("authorized") and set(draft.get("defects",[]))-set(draft.get("fix",[])):
            warnings.append("Des anomalies constatées resteraient sur la copie malgré le mandat de correction locale.")
        if draft.get("fix") and not inputs.get("authorized"):
            warnings.append("Le plan contient une modification locale sans mandat.")
        if set(draft.get("fix",[]))-set(draft.get("defects",[])):
            warnings.append("Le patch contient une action sans anomalie documentée.")
        return warnings
    if key=="backup":
        warnings=[]
        if draft.get("verify_restore") and not draft.get("create"):
            warnings.append("On ne peut pas vérifier une archive qui n'a jamais été créée dans un espace vide.")
        if draft.get("report")=="corrupt" and not draft.get("verify_restore"):
            warnings.append("Une corruption ne peut pas être déclarée sans une tentative de restauration.")
        if inputs.get("fault")!="no_space" and not draft.get("create"):
            warnings.append("Le plan saute l'écriture sur disque. Un incident sur l'archive après écriture ne peut plus être reproduit.")
        return warnings
    return []


def supplement(key,inputs,draft):
    if key not in POLICIES:
        return ""
    notices=feedback(key,inputs,draft)
    followup=("\nAnomalies à vérifier dans ce brouillon\n"+"\n".join(notices) if notices else
              "\nConserve en particulier tous les chiffres et champs déjà cohérents.")
    return "\n"+POLICIES[key]+followup+"\nProduis toi-même la version finale complète au format demandé."
