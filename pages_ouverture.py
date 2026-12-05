"""Page Avant l'ouverture : liste de démarches à cocher ensemble."""
from datetime import date

import streamlit as st

from utils import afficher_flash, fcfa, get_client


def _basculer(item_id, cle):
    fait = bool(st.session_state[cle])
    get_client().table("launch_checklist").update(
        {"fait": fait, "date_fait": str(date.today()) if fait else None}
    ).eq("id", item_id).execute()


def _cout_texte(r):
    mn, mx = r["cout_min"], r["cout_max"]
    if mn is None and mx is None:
        texte = "Coût à vérifier"
    else:
        mn = float(mn if mn is not None else mx)
        mx = float(mx if mx is not None else mn)
        if mx == 0:
            texte = "Gratuit"
        elif mn == mx:
            texte = fcfa(mx)
        else:
            texte = f"{fcfa(mn)} à {fcfa(mx)}"
    if r["cout_note"] and r["cout_note"] != texte:
        texte += f" ({r['cout_note']})"
    return texte


def ouverture():
    sb = get_client()
    st.title("🚀 Avant l'ouverture")
    afficher_flash()
    st.caption("Cochez chaque démarche quand elle est faite. Les coûts sont des ordres "
               "de grandeur à confirmer sur place. Ce n'est pas un avis juridique.")

    rows = sb.table("launch_checklist").select("*").order("id").execute().data
    if not rows:
        st.info("La liste est vide. Lance d'abord les requêtes SQL de la liste de démarches dans Supabase.")
        return
    noms = [x["nom"] for x in sb.table("profiles").select("nom").eq("role", "admin").order("nom").execute().data]
    options = ["Pas encore choisi"] + noms + ["Les deux"]

    avant = [r for r in rows if r["priorite"] == "avant_ouverture"]
    a_faire = [r for r in avant if not r["fait"]]
    nb_faites = len(avant) - len(a_faire)
    st.progress(nb_faites / len(avant) if avant else 0.0,
                text=f"{nb_faites} sur {len(avant)} démarches faites")
    c1, c2 = st.columns(2)
    c1.metric("Coût restant, minimum", fcfa(sum(float(r["cout_min"] or 0) for r in a_faire)))
    c2.metric("Coût restant, maximum", fcfa(sum(float(r["cout_max"] or 0) for r in a_faire)))
    inconnus = sum(1 for r in a_faire if r["cout_min"] is None and r["cout_max"] is None)
    if inconnus:
        st.caption(f"{inconnus} démarches restantes n'ont pas encore de prix : le vrai total sera plus élevé.")
    st.caption("Certaines lignes (caution et loyers, extincteur, onduleur) sont aussi dans la page "
               "Matériel : ne les additionnez pas deux fois.")

    vue = st.radio("Afficher", ["À faire", "Faites", "Toutes"], horizontal=True)
    cats = []
    for r in rows:
        if r["categorie"] not in cats:
            cats.append(r["categorie"])

    for cat in cats:
        lot = [r for r in rows if r["categorie"] == cat]
        visibles = [r for r in lot if vue == "Toutes" or (vue == "Faites") == bool(r["fait"])]
        if not visibles:
            continue
        st.subheader(cat)
        st.caption(f"{sum(1 for r in lot if r['fait'])} faites sur {len(lot)}")
        for r in visibles:
            with st.container(border=True):
                cle = f"ck{r['id']}"
                st.checkbox(r["titre"], value=bool(r["fait"]), key=cle,
                            on_change=_basculer, args=(r["id"], cle))
                suite = " | Après l'ouverture" if r["priorite"] == "apres_ouverture" else ""
                st.caption(f"{_cout_texte(r)} | Où : {r['ou'] or '-'}{suite}")
                if r["fait"] and r["date_fait"]:
                    qui_fait = f" ({r['responsable']})" if r["responsable"] else ""
                    st.caption(f"Fait le {r['date_fait']}{qui_fait}")
                with st.expander("Pourquoi, notes et qui s'en occupe"):
                    st.write(r["details"] or "")
                    with st.form(f"f{r['id']}"):
                        qui = st.selectbox(
                            "Qui s'en occupe", options,
                            index=options.index(r["responsable"]) if r["responsable"] in options else 0)
                        note = st.text_area("Notes (références, numéros, dates)", value=r["note"] or "")
                        ok = st.form_submit_button("Enregistrer")
                    if ok:
                        sb.table("launch_checklist").update({
                            "responsable": None if qui == options[0] else qui,
                            "note": note or None,
                        }).eq("id", r["id"]).execute()
                        st.session_state["flash"] = "Enregistré."
                        st.rerun()
                    if st.button("Supprimer cette démarche", key=f"sp{r['id']}"):
                        sb.table("launch_checklist").delete().eq("id", r["id"]).execute()
                        st.rerun()

    with st.expander("➕ Ajouter une démarche"):
        with st.form("nv_demarche", clear_on_submit=True):
            cat = st.selectbox("Catégorie", cats)
            titre = st.text_input("Démarche")
            details = st.text_area("Pourquoi et comment")
            ou = st.text_input("Où")
            inconnu = st.checkbox("Prix inconnu pour l'instant")
            cmin = st.number_input("Coût minimum (FCFA)", min_value=0, step=1000, value=0)
            cmax = st.number_input("Coût maximum (FCFA)", min_value=0, step=1000, value=0)
            ok = st.form_submit_button("Ajouter")
        if ok:
            if not titre.strip():
                st.error("Écris le nom de la démarche.")
            else:
                sb.table("launch_checklist").insert({
                    "categorie": cat, "titre": titre.strip(), "details": details or None,
                    "ou": ou or None,
                    "cout_min": None if inconnu else cmin,
                    "cout_max": None if inconnu else max(cmin, cmax),
                }).execute()
                st.session_state["flash"] = "Démarche ajoutée."
                st.rerun()
