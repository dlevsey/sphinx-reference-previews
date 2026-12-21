"""The sphinx-reference-previews command: tools that write the files the previews read."""

import argparse
import sys
from pathlib import Path

from . import __version__

PROGRAM = "sphinx-reference-previews"


def run_save(args):
    try:
        from . import save
    except ImportError as error:
        if error.name not in ("bs4", "soupsieve"):
            raise
        print(f'{PROGRAM} save needs Beautiful Soup: pip install "sphinx-reference-previews[save]"',
              file=sys.stderr)
        return 2
    try:
        sites = save.load_sites(args.sites) if args.sites else {}
        if not args.manifest.exists() and not args.urls:
            raise ValueError(f"{args.manifest} does not exist; give the addresses of the pages "
                             "to save, and it will be made")
        failures = save.refresh(args.manifest, sites=sites, add=args.urls)
    except (OSError, ValueError) as error:
        print(f"{PROGRAM} save: {error}", file=sys.stderr)
        return 2
    return 1 if failures else 0


def run_dotnet(args):
    from . import dotnet
    try:
        dotnet.run(args.site, args.projects, args.framework, args.xml_dirs)
    except (OSError, ValueError) as error:
        print(f"{PROGRAM} dotnet: {error}", file=sys.stderr)
        return 2
    return 0


def parsers():
    """The program's parser, and the parser of each command by its name."""
    main_parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description="Write the files that sphinx-reference-previews reads for links to other sites.")
    main_parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = main_parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    save = commands.add_parser(
        "save", help="save copies of pages on other sites, for the previews of links to them",
        description="Save a trimmed copy of each page that MANIFEST lists, and of each URL given, "
                    "beside MANIFEST. A page that cannot be read keeps its last saved copy, and "
                    "the command then exits with status 1.")
    save.add_argument("manifest", type=Path, metavar="MANIFEST",
                      help="the JSON file that lists the saved pages, inside a folder of "
                           "html_static_path (the file reference_preview_external_manifest names)")
    save.add_argument("urls", nargs="*", metavar="URL", help="https:// pages to add to MANIFEST")
    save.add_argument("--sites", type=Path, metavar="FILE",
                      help="a JSON file of site rules: which part of each site's pages to keep, "
                           "and the credit its licence asks for")
    save.set_defaults(run=run_save)

    dotnet = commands.add_parser(
        "dotnet", help="make previews of links to the .NET API reference, from documentation XML",
        description="Read the pages of a built site, find the links to "
                    "https://learn.microsoft.com/en-us/dotnet/api/..., and save a preview for each "
                    "from the documentation XML of the .NET SDK and of NuGet packages, into "
                    "SITE/_static/dotnet-previews. Set reference_preview_runtime_manifest = "
                    '"dotnet-previews/manifest.json" in conf.py, and run this after each build. '
                    "When it finds no documentation XML, it writes nothing and exits with status 2.")
    dotnet.add_argument("site", type=Path, metavar="SITE", help="the built HTML site: the folder with _static in it")
    dotnet.add_argument("--project", dest="projects", type=Path, action="append", default=[], metavar="PATH",
                        help="a C# project (its .csproj file or its folder) whose NuGet packages are read; "
                             "give it again for more projects")
    dotnet.add_argument("--framework", metavar="TFM",
                        help="the target framework to read the files of, such as net8.0 (default: the "
                             "<TargetFramework> of the first project, or else the newest one installed)")
    dotnet.add_argument("--xml-dir", dest="xml_dirs", type=Path, action="append", default=[], metavar="DIR",
                        help="a folder of documentation XML files to read first; give it again for more")
    dotnet.set_defaults(run=run_dotnet)
    return main_parser, commands.choices


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    main_parser, commands = parsers()
    if argv and argv[0] in commands:
        # A command's options may come before, between or after its addresses, as in
        # "save MANIFEST --sites FILE URL"; parse_args would stop at the first option.
        args = commands[argv[0]].parse_intermixed_args(argv[1:])
    else:
        args = main_parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
