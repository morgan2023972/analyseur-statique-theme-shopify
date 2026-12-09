"""Critères d'acceptation V1.7.1 : `comment … endcomment` dans une balise `{% liquid %}`.

Y3 et Y4 sont des tests de non-régression : ils sont verts dès le commit de tests (le comportement
actuel est déjà correct ; ils interdisent une implémentation qui casserait le vrai `{% comment %}`
non fermé ou qui prendrait le mot « comment » n'importe où pour une ouverture).
Y1 et Y2 sont rouges avant l'implémentation.
"""


def test_Y1_comment_dans_bloc_liquid_analyse(run, fx):
    res = run(fx("y1_liquid_comment"), "--json")
    data = res.json()
    assert data["non_analyses"] == [], data
    assert res.code == 0, res.stdout


def test_Y2_analyse_continue_apres_le_bloc(run, fx):
    res = run(fx("y2_liquid_comment_script"), "--json")
    data = res.json()
    assert data["non_analyses"] == [], data
    assert res.code == 1, res.stdout
    f = data["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["fichier"] == "layout/theme.liquid"
    assert f[0]["ligne"] == 11
    assert f[0]["url_ou_signature"] == "https://example.com/x.js"
    assert f[0]["statut"] == "non_conditionne"


def test_Y3_vrai_comment_non_ferme_reste_non_analyse(run, fx):
    res = run(fx("y3_comment_non_ferme"), "--json")
    assert res.code == 2, res.stdout
    data = res.json()
    assert data["non_analyses"] == [{
        "fichier": "snippets/ouvert.liquid",
        "raison": "Liquid invalide : bloc 'comment' non fermé (ligne 1)",
    }]
    assert data["trouvailles"] == []


def test_Y4_mot_comment_ailleurs_n_ouvre_rien(run, fx):
    res = run(fx("y4_assign_comment_count"), "--json")
    data = res.json()
    assert data["non_analyses"] == [], data
    assert res.code == 0, res.stdout
