"""Liste GObject déclarée (P1-METADATA-05) : vraie sonde, vrais typelibs dans WSL. Aucun constructeur ni méthode de l'espace de noms n'est appelé."""
import pytest

import obsidia_application_model_discovery_v1 as D


def test_les_quatre_par_defaut_restent_lisibles():
    for n in ("GLib", "GObject", "Gio", "GModule"):
        r = D.discover_wsl_gobject_namespace(n)
        assert r["status"] == "GI_TYPELIB_METADATA_READ" and r["members_invoked"] is False


def test_un_espace_non_declare_est_refuse():
    with pytest.raises(ValueError, match="GI_NAMESPACE_NOT_ALLOWLISTED"):
        D.discover_wsl_gobject_namespace("Gtk")


def test_un_espace_declare_est_lu_et_le_dit():
    r = D.discover_wsl_gobject_namespace("Pango", declared=("Pango",))
    assert r["types"] and r["allowance"] == "DECLARED_BY_CALLER"


def test_declarer_l_un_n_ouvre_pas_l_autre():
    with pytest.raises(ValueError, match="GI_NAMESPACE_NOT_ALLOWLISTED"):
        D.discover_wsl_gobject_namespace("Gtk", declared=("Pango",))


@pytest.mark.parametrize("faux", [["Gtk"], ("*",), ("Gtk;id",), (1,)])
def test_declaration_malformee_refusee(faux):
    with pytest.raises(ValueError, match="GI_DECLARED_NAMESPACES_INVALID"):
        D.discover_wsl_gobject_namespace("Gtk", declared=faux)


def test_le_catalogue_liste_les_noms_sans_les_charger():
    r = D.discover_wsl_gobject_catalog()
    lus = {x["namespace"] for x in r["records"] if x["status"] == "PROFILE_INSPECTED"}
    assert lus <= {"GLib", "GModule", "GObject", "Gio"} and lus and r["namespaces_considered"] > len(lus)
    assert all("NOT_ALLOWLISTED" in x["reason"] for x in r["records"] if x["namespace"] not in lus)
