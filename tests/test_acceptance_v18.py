"""Critères d'acceptation V1.8 : commentaires d'une balise `{% liquid %}` masqués, ligne d'erreur exacte.

Les trois tests sont rouges avant l'implémentation. Aucun test ne suppose un ordre que le critère
ne fixe pas : Z2 attend exactement une trouvaille.
"""

PIXEL = "https://connect.facebook.net/en_US/fbevents.js"


def test_Z1_contenu_du_comment_liquid_masque(run, fx):
    res = run(fx("z1_liquid_comment_masque"), "--json")
    data = res.json()
    assert data["non_analyses"] == [], data
    assert data["trouvailles"] == [], data
    assert res.code == 0, res.stdout


def test_Z2_vrai_script_apres_le_bloc_signale_a_la_ligne_exacte(run, fx):
    res = run(fx("z2_script_apres_comment"), "--json")
    data = res.json()
    assert data["non_analyses"] == [], data
    assert res.code == 1, res.stdout
    f = data["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["fichier"] == "layout/theme.liquid"
    assert f[0]["ligne"] == 10
    assert f[0]["traceur"] == "Meta Pixel"
    assert f[0]["url_ou_signature"] == PIXEL
    assert f[0]["statut"] == "non_conditionne"


def test_Z3_comment_non_ferme_donne_la_ligne_du_comment(run, fx):
    res = run(fx("z3_comment_ligne4"), "--json")
    assert res.code == 2, res.stdout
    data = res.json()
    assert data["non_analyses"] == [{
        "fichier": "layout/theme.liquid",
        "raison": "Liquid invalide : bloc 'comment' non fermé (ligne 4)",
    }]
    assert data["trouvailles"] == []
