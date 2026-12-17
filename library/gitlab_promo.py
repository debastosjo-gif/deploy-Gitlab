#!/usr/bin/python
"""Import d'une promotion via l'API locale du GitLab du lab depuis un texte CSV."""
 
import csv
import io
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
 
from ansible.module_utils.basic import AnsibleModule
 
 
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None
 
 
def parse_people(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    if reader.fieldnames != ["nom", "identifiant", "password", "email"]:
        raise ValueError(
            "En-tête attendu : nom,identifiant,password,email (CSV UTF-8 à virgules)."
        )
    people, usernames, emails = [], set(), set()
    for row in reader:
        n = reader.line_num
        if None in row or None in row.values():
            raise ValueError(f"Ligne {n} : quatre colonnes sont requises.")
        name, username, password, email = (row[k.strip()] for k in reader.fieldnames)
        if (
            not name
            or not password
            or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,254}", username)
        ):
            raise ValueError(f"Ligne {n} : nom/password vide ou identifiant invalide.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError(f"Ligne {n} : adresse e-mail invalide.")
        if username.casefold() in usernames or email.casefold() in emails:
            raise ValueError(f"Ligne {n} : doublon dans la promotion.")
        usernames.add(username.casefold())
        emails.add(email.casefold())
        people.append(
            {"name": name, "username": username, "password": password, "email": email}
        )
    if not people:
        raise ValueError("Le CSV est vide.")
    return people
 
 
def main():
    m = AnsibleModule(
        argument_spec={
            "csv_text": {"type": "str", "required": True, "no_log": True},
            "token": {"type": "str", "required": True, "no_log": True},
            "port": {"type": "int", "default": 8929},
            "group": {"type": "str", "default": "afpa"},
            "send_email": {"type": "bool", "default": True},
        },
        supports_check_mode=True,
    )
    p = m.params
    changed = False
    opener = build_opener(ProxyHandler({}), NoRedirect())
 
    def api(path, body=None, missing_ok=False):
        nonlocal changed
        req = Request(
            f"http://127.0.0.1:{p['port']}/api/v4/{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"PRIVATE-TOKEN": p["token"], "Content-Type": "application/json"},
        )
        try:
            with opener.open(req, timeout=30) as resp:
                if body is not None:
                    changed = True
                return json.load(resp)
        except HTTPError as exc:
            if missing_ok and exc.code == 404:
                return None
            raise ValueError(
                f"GitLab HTTP {exc.code} sur {req.get_method()} {path.split('?')[0]}."
            ) from exc
 
    try:
        if not p["token"]:
            raise ValueError("Définir GITLAB_ADMIN_TOKEN (administrateur, portée api).")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,254}", p["group"]):
            raise ValueError("Indiquer le chemin court du groupe de premier niveau.")
 
        people = parse_people(p["csv_text"])
 
        if not api("user").get("is_admin"):
            raise ValueError("Un jeton administrateur GitLab est requis.")
        group = api("groups/" + quote(p["group"], safe=""), missing_ok=True)
        gid = group["id"] if group else None
        plan = []
        for person in people:
            found = api("users?" + urlencode({"username": person["username"]}))
            uid = None
            if found:
                user = api(f"users/{found[0]['id']}")
                if (
                    user["username"].casefold() != person["username"].casefold()
                    or user["email"].casefold() != person["email"].casefold()
                    or user.get("is_admin")
                    or user.get("bot")
                    or user.get("state") != "active"
                ):
                    raise ValueError(
                        f"Identité ou état incompatible pour {person['username']}."
                    )
                uid = user["id"]
            else:
                matches = api("users?" + urlencode({"search": person["email"]}))
                if any(
                    (u.get("email") or "").casefold() == person["email"].casefold()
                    for u in matches
                ):
                    raise ValueError(
                        f"Adresse déjà utilisée pour {person['username']}."
                    )
            member = (
                api(f"groups/{gid}/members/all/{uid}", missing_ok=True)
                if gid and uid
                else None
            )
            if member and (member["access_level"] < 30 or member.get("expires_at")):
                raise ValueError(
                    f"Accès existant à examiner pour {person['username']} (rôle ou expiration)."
                )
            plan.append((person, uid, member))
 
        summary = {
            "groupe_a_creer": int(group is None),
            "comptes_a_creer": sum(u is None for _, u, _ in plan),
            "adhesions_a_creer": sum(a is None for _, _, a in plan),
            "lignes": len(plan),
        }
 
        if not m.check_mode:
            if group is None:
                gid = api(
                    "groups",
                    {"name": p["group"], "path": p["group"], "visibility": "private"},
                )["id"]
            for person, uid, member in plan:
                if uid is None:
                    settings = {"skip_confirmation": True}
                    uid = api("users", dict(person, admin=False, **settings))["id"]
                if member is None:
                    api(f"groups/{gid}/members", {"user_id": uid, "access_level": 30})
 
        m.exit_json(
            changed=changed
            or (
                m.check_mode
                and any(
                    summary[k]
                    for k in ("groupe_a_creer", "comptes_a_creer", "adhesions_a_creer")
                )
            ),
            summary=summary,
        )
    except (ValueError, KeyError, URLError, OSError, csv.Error) as exc:
        m.fail_json(msg=str(exc), changed=changed)
 
 
if __name__ == "__main__":
    main()