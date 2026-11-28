# Underlag – exempelprojekt

Här laddar du upp bygghandlingar från tidigare (eller pågående) projekt så att agenten
får riktiga exempel att lära sig av. Ett projekt = en mapp.

```
underlag/exempel/
  <projektnamn>/
    info.md                  ← kort beskrivning (kopiera från _mall/info.md)
    ritningar/
      arkitekt/              ← planer, sektioner, fasader (A-ritningar)
      konstruktion/          ← K-ritningar: stomplaner, bjälklag, väggar, detaljer
    beskrivningar/           ← konstruktionsbeskrivning, teknisk beskrivning, rambeskrivning, AF-del
    facit/                   ← valfritt: det vi faktiskt räknade/byggde
```

Döp projektmappen med gemener och bindestreck, t.ex. `brf-solsidan-uppsala`.
Undvik å, ä, ö och mellanslag i mapp- och filnamn (`plan-plan-2.pdf` hellre än `Plan Plan 2.pdf`).

## Så laddar du upp via GitHub (webben)

1. Gå till repot på github.com och öppna mappen `underlag/exempel/`.
2. Klicka **Add file → Upload files**.
3. Dra in dina filer. För att skapa en ny projektmapp: dra in en hel mapp från datorn,
   så följer mappstrukturen med. (Du kan också skapa en mapp via **Add file → Create new file**
   och skriva `mitt-projekt/info.md` som filnamn.)
4. Skriv en kort rad under **Commit changes**, t.ex. "Underlag Brf Solsidan".
5. Klicka **Commit changes**.

**Begränsningar på webben:** max 25 MB per fil och max 100 filer per uppladdning.
Dela upp i flera omgångar om det är många filer. Är en enskild fil större än 25 MB,
se avsnittet om stora filer nedan.

## Vad ska med?

**Viktigast**
- Konstruktionsritningar (K): stomplaner, bjälklagsplaner, väggelevationer, sektioner, typdetaljer
- Konstruktionsbeskrivning / teknisk beskrivning för stommen
- Arkitektritningar (A): planer, sektioner, fasader

**Bra att ha**
- Rambeskrivning, mängdförteckning, förfrågningsunderlag (AF)
- IFC- eller DWG-filer om kunden skickat sådana

**Facit (valfritt men mycket värdefullt)** – lägg i `facit/`
- Färdig Tekla-modell (export som IFC är enklast att läsa, `.tekla`/modellmapp går också)
- Vårt anbud / kalkyl med mängder (Excel eller PDF)
- Elementförteckning eller produktionslistor

Med facit kan vi jämföra det agenten räknar fram med det som faktiskt blev rätt.

## Stora filer (över 25 MB)

Webbuppladdningen klarar inte filer över 25 MB. Alternativ:
- Dela upp PDF:en (t.ex. en fil per ritning) eller komprimera den.
- Ladda upp med GitHub Desktop. Repot är förberett för **Git LFS** (se `.gitattributes`),
  som hanterar stora DWG-, IFC- och Tekla-filer (PDF lagras som vanliga filer, så dela hellre upp stora PDF:er). Via Git/GitHub Desktop är gränsen 100 MB per vanlig fil. GitHub Desktop sätter upp LFS automatiskt.
  Gratiskontot har 1 GB LFS-lagring, så håll det till de filer som verkligen behövs.

## Sekretess

Repot ska vara **privat**. Ladda bara upp handlingar ni har rätt att använda internt,
och ta gärna bort personuppgifter (namn, telefonnummer) om det går enkelt.
