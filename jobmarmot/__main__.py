"""
Command line of JobMarmot. Without argument, the window opens.

    jobmarmot                 open the window
    jobmarmot register        let the extension of the browser reach the application
    jobmarmot unregister      undo it
    jobmarmot extension       open the shipped extension with Firefox
    jobmarmot status          show the link with the browser and the storage
    jobmarmot sync            bring the extension's records into the workbook
    jobmarmot pdf 2026-12     generate the document of a month
    jobmarmot jobroom 2026-12 prepare a month for the extension on job-room.ch
    jobmarmot update          say whether a newer version was published
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, browsers, config, firefox, i18n
from .i18n import tr
from .storage import StoreError, open_store


def _workbook(args: argparse.Namespace) -> Path:
    """The workbook of ``--xlsx``, else the one chosen in the window."""
    path = args.xlsx or config.load_config().get("xlsx")
    if not path:
        raise SystemExit(tr("Indiquez le fichier Excel avec --xlsx."))
    return Path(path)


def _status() -> int:
    """Print the link with the browser and the state of the store."""
    print(
        tr("Navigateur:"),
        tr("relié") if browsers.is_registered() else tr("non relié (jobmarmot register)"),
    )
    try:
        with open_store() as store:
            print(tr("Stockage:"), store.label, "·", len(store.list()), tr("annonce(s)"))
    except StoreError as exc:
        print("Stockage: inaccessible.", exc)
        return 1
    return 0


def _sync(args: argparse.Namespace) -> int:
    """Run one synchronisation and print its report."""
    from . import sync  # imports openpyxl
    letters_dir = config.load_config().get("letters_dir")
    with open_store() as store:
        report = sync.sync_store(_workbook(args), store, Path(letters_dir) if letters_dir else None)
    print(*report.messages, report.summary(), sep="\n")
    return 0


def _pdf(args: argparse.Namespace) -> int:
    """Generate the forms of one month and print their paths."""
    from . import documents, workbook  # import openpyxl and pypdf
    path = _workbook(args)
    apps, params = workbook.load_workbook_data(path)
    cfg = config.load_config()
    out = Path(args.out or cfg.get("outdir") or path.parent / "PDF")
    key = args.document or cfg.get("document", "orp:fr")
    document = next((d for d in documents.available() if d.key == key), None)
    if document is None:
        raise ValueError(tr("Document inconnu: {key}. Possibles: ").format(key=key)
                         + ", ".join(d.key for d in documents.available()))
    if args.no_avs:
        params["avs"] = ""
    files = documents.generate(document, apps, params, args.month, out, not args.no_annex,
                               args.signed, [path.parent], args.editable)
    print(*files, sep="\n")
    return 0


def _jobroom(args: argparse.Namespace) -> int:
    """Prepare one month for the Job-Room."""
    from . import jobroom, workbook  # imports openpyxl
    apps, _ = workbook.load_workbook_data(_workbook(args))
    print(jobroom.prepare(apps, args.month), tr("postulation(s) prête(s) pour Job-Room."))
    return 0


def _update() -> int:
    """Compare the version with the latest release; installs nothing."""
    from . import update
    try:
        release = update.latest()
    except update.UpdateError as exc:
        raise ValueError(str(exc)) from exc
    print(
        tr("Version installée: {version}. Dernière version: {latest}.").format(
            version=__version__, latest=release.version
        )
    )
    if update.is_newer(release):
        print(release.page)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Parameters
    ----------
    argv : list of str, optional
        Arguments; those of the process when None.

    Returns
    -------
    int
        Exit status, 0 when all went well.
    """
    i18n.use(i18n.preferred(config.load_config()))
    parser = argparse.ArgumentParser(prog="jobmarmot", description=tr("Suivi des postulations "
                                     "et formulaire ORP 716.007 f."))
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("register", help=tr("relier l'extension du navigateur à l'application"))
    sub.add_parser("unregister", help=tr("supprimer ce lien"))
    sub.add_parser("extension", help=tr("installer l'extension dans Firefox"))
    sub.add_parser("status", help=tr("état du lien et du stockage"))
    p = sub.add_parser("sync", help=tr("reporter les annonces de l'extension dans l'Excel"))
    p.add_argument("--xlsx", help=tr("fichier Excel (par défaut celui de la fenêtre)"))
    p = sub.add_parser("pdf", help=tr("générer le document d'un mois"))
    p.add_argument("month", help=tr("mois, p. ex. 2026-12"))
    p.add_argument("--xlsx", help=tr("fichier Excel (par défaut celui de la fenêtre)"))
    p.add_argument("--out", help=tr("dossier des PDF"))
    p.add_argument("--no-annex", action="store_true", help=tr("sans les descriptions des postes"))
    p.add_argument("--document", help=tr("p. ex. orp:fr, list:de ou « custom:Mon formulaire » "
                   "(par défaut celui de la fenêtre)"))
    p.add_argument("--signed", action="store_true", help=tr("avec la signature enregistrée"))
    p.add_argument("--no-avs", action="store_true", help=tr("sans le No AVS"))
    p.add_argument("--editable", action="store_true",
                   help=tr("garder les champs du formulaire modifiables"))
    p = sub.add_parser("jobroom", help=tr("préparer un mois pour Job-Room"))
    p.add_argument("month", help=tr("mois, p. ex. 2026-12"))
    p.add_argument("--xlsx", help=tr("fichier Excel (par défaut celui de la fenêtre)"))
    sub.add_parser("update", help=tr("chercher une nouvelle version"))
    args = parser.parse_args(argv)

    if args.cmd is None:
        from .gui import main as open_window  # needs tkinter, absent on some servers
        return open_window()
    try:
        if args.cmd == "register":
            browsers.register()
            print(tr("Le navigateur est relié."))
        elif args.cmd == "unregister":
            browsers.unregister()
        elif args.cmd == "extension":
            firefox.open_extension()
        elif args.cmd == "status":
            return _status()
        elif args.cmd == "sync":
            return _sync(args)
        elif args.cmd == "jobroom":
            return _jobroom(args)
        elif args.cmd == "update":
            return _update()
        else:
            return _pdf(args)
    except (OSError, StoreError, ValueError) as exc:
        print(tr("Erreur: {error}").format(error=exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
