"""P1-QUALIFICATION-02, lot 3 : quotas entre organisations, identités et processus ; écoute réseau chiffrée ou refusée. Certificats de laboratoire éphémères, boucle locale seulement."""
import datetime as dt
import sys
import threading
import time

import pytest
from test_p1_functional01_service_v1 import A, M, B, Banc, L, S, api, b  # noqa: F401

ADA, LIN = "principal:alpha:ada", "principal:alpha:lin"


def _refus(code, f):
    with pytest.raises(S.Refus) as x:
        f()
    assert x.value.code == code, x.value.code


def test_un_demandeur_anonyme_ne_prive_pas_les_autres_de_defis(b):
    for _ in range(120):
        b.s.defi(source="203.0.113.7")
    _refus("QUOTA_DEPASSE:defis_par_source", lambda: b.s.defi(source="203.0.113.7"))
    assert b.s.defi(source="203.0.113.8")["defi"] and b.s.defi()["defi"]


def test_le_nombre_de_sessions_vaut_pour_tous_les_processus(b, tmp_path):
    b.s.fixer_quotas(A, sessions=2)
    lab = L.Laboratoire(b.s)
    lab.session(A, "actor:ada"), lab.session(A, "actor:ada")
    autre = S.Service(b.s.dossier, magasin=b.s.magasin.chemin, horloge=b.s.horloge)
    _refus("QUOTA_DEPASSE:sessions", lambda: autre.ouvrir_session(lab.preuve(A, "actor:ada", autre.defi()["defi"])))


def test_une_session_fermee_rend_sa_place(b):
    b.s.fixer_quotas(A, sessions=1)
    lab = L.Laboratoire(b.s)
    s = lab.session(A, "actor:ada")
    b.s.fermer_session(s)
    assert lab.session(A, "actor:ada")


def test_ouvrir_et_fermer_en_boucle_est_borne(b):
    b.s.fixer_quotas(A, ouvertures_par_minute=3)
    lab = L.Laboratoire(b.s)
    for _ in range(3):
        b.s.fermer_session(lab.session(A, "actor:ada"))
    _refus("QUOTA_DEPASSE:ouvertures_par_minute", lambda: lab.session(A, "actor:ada"))


def test_une_identite_ne_consomme_pas_tout_le_quota_de_l_organisation(b):
    b.s.fixer_quotas(A, requetes_par_minute=60, requetes_par_minute_par_identite=20)    # la préparation du banc compte aussi dans la minute
    lab = L.Laboratoire(b.s)
    ada = b.s.appelant(lab.session(A, "actor:ada"))
    refus = []
    for _ in range(100):
        try:
            b.s.appeler(ada, "preuves.journal")
        except S.Refus as x:
            refus.append(x.code)
    assert len(refus) >= 80 and set(refus) == {"QUOTA_DEPASSE:requetes_par_minute_par_identite"}
    assert b("lin", "preuves.journal")                       # une autre identité de la même organisation n'est pas privée


def test_un_journal_plein_arrete_les_actions_sans_rien_effacer(b):
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    avant = b("ada", "preuves.journal")
    b.s.fixer_quotas(A, journal_entrees=1)
    for _ in range(5):
        _refus("QUOTA_DEPASSE:journal", lambda: b("ada", "mission.suspendre", mission_ref=M, raison="essai"))
    apres = b("ada", "preuves.journal")
    assert [x["sha"] for x in apres[:len(avant)]] == [x["sha"] for x in avant]                  # rien d'effacé
    assert sum(x["resultat"] == "REFUS:QUOTA_DEPASSE:journal" for x in apres) == 1              # tracé, sans remplir le journal
    b.s.fixer_quotas(A, journal_entrees=10_000)
    assert b("ada", "mission.suspendre", mission_ref=M, raison="essai")


# ═════════ écoute réseau ═════════
def _certificats(dossier, debut=-1, fin=30):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    import ipaddress
    cle = ec.generate_private_key(ec.SECP256R1())
    nom = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "laboratoire")])
    j = dt.datetime.now(dt.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(nom).issuer_name(nom).public_key(cle.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(j + dt.timedelta(days=debut)).not_valid_after(j + dt.timedelta(days=fin))
         .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
         .add_extension(x509.BasicConstraints(ca=True, path_length=None), True).sign(cle, hashes.SHA256()))
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "c.pem").write_bytes(c.public_bytes(serialization.Encoding.PEM))
    (dossier / "k.pem").write_bytes(cle.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return str(dossier / "c.pem"), str(dossier / "k.pem")


def _lancer(monkeypatch, *args):
    """Appelle le lanceur réel sans jamais écouter : retourne ce qu'il aurait donné à uvicorn."""
    from p1_governance_console.backend import server
    vu = {}
    monkeypatch.setattr(server.uvicorn, "run", lambda app, **k: vu.update(k))
    monkeypatch.setattr(sys, "argv", ["serveur", *args])
    server.main()
    return vu


def test_hors_de_ce_poste_le_chiffrement_est_exige(monkeypatch, tmp_path):
    cert, cle = _certificats(tmp_path / "ok")
    perime = _certificats(tmp_path / "perime", -10, -1)
    futur = _certificats(tmp_path / "futur", 1, 10)
    distant = ("--host", "203.0.113.1", "--clients-seulement")
    for args in ((), ("--tls-cert", cert), ("--tls-cert", perime[0], "--tls-cle", perime[1]), ("--tls-cert", futur[0], "--tls-cle", futur[1]),
                 ("--tls-cert", cert, "--tls-cle", perime[1]), ("--tls-cert", str(tmp_path / "absent"), "--tls-cle", cle)):
        with pytest.raises(SystemExit) as x:
            _lancer(monkeypatch, *distant, *args)
        assert x.value.code == 2, args
    vu = _lancer(monkeypatch, *distant, "--tls-cert", cert, "--tls-cle", cle)
    assert vu["ssl_certfile"] == cert and vu["ssl_keyfile"] == cle
    assert "ssl_certfile" not in _lancer(monkeypatch, "--clients-seulement")        # ce poste : inchangé


def test_liaison_chiffree_reelle_sur_la_boucle_locale(tmp_path):
    import httpx, ssl, uvicorn
    from p1_governance_console.backend.api import create_app
    cert, cle = _certificats(tmp_path / "ok")
    autre = _certificats(tmp_path / "autre")[0]
    srv = uvicorn.Server(uvicorn.Config(create_app(clients_only=True), host="127.0.0.1", port=0, ssl_certfile=cert, ssl_keyfile=cle, log_level="error"))
    fil = threading.Thread(target=srv.run, daemon=True)
    fil.start()
    try:
        for _ in range(200):
            if srv.started:
                break
            time.sleep(0.05)
        port = srv.servers[0].sockets[0].getsockname()[1]
        url = f"https://127.0.0.1:{port}/api/p1/client/inconnu"
        assert httpx.get(url, verify=ssl.create_default_context(cafile=cert), trust_env=False).status_code == 404
        with pytest.raises(httpx.ConnectError):                                          # certificat non reconnu
            httpx.get(url, verify=ssl.create_default_context(cafile=autre), trust_env=False)
        with pytest.raises(httpx.HTTPError):                                             # en clair : refusé
            httpx.get(url.replace("https", "http"), trust_env=False)
    finally:
        srv.should_exit = True
        fil.join(10)
