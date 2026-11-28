# Gammeludden – förslag massiva RDF + SW

Kör (kräver paketet `anbud/` från grenen `claude/project-thread-mqr7ry` i repots rot, eller `ANBUD_ROOT`):

    cd projekt/gammeludden
    python3 extract.py          # A-översiktsplaner 1:200 -> geo.pkl
    python3 export_gm.py ut     # förslag + mängdlista, stomritningar, IFC, bilder

`forslag.py` innehåller antagandena (dict `A`) och reglerna: SW på alla fasader, korridorväggar + kärnor bär,
tvärgående lgh-skiljande väggar avlastas, massiva RDF 2,4 m spänner fasad -> korridor. Se `ut/rapport.md`.
IFC ligger i projektmappen `gammeludden/forslag-rdf-sw/` (IFC går inte att pusha, LFS blockerat).
