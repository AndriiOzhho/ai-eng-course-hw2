"""One-off download of HW2 candidate sources into hw2/corpus_raw (private, outside repo/).

Usage: python -I fetch_corpus_raw.py <out_dir>
Files are saved byte-for-byte; manifest.csv records url, date, sha256, size, licence.
Skips files that already exist (safe to re-run).
"""
import csv, hashlib, re, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = "Mozilla/5.0 (research script)"
OUT = Path(sys.argv[1])
LEG = "https://www.legislation.gov.uk/ukpga/"
HAN = "https://api.parliament.uk/historic-hansard/"
WIKI = "https://en.wikipedia.org/wiki/"

ACTS = {  # id -> (path, title)
    "1857_matrimonial_causes": ("Vict/20-21/85", "Matrimonial Causes Act 1857"),
    "1861_offences_against_person": ("Vict/24-25/100", "Offences Against the Person Act 1861"),
    "1885_criminal_law_amendment": ("Vict/48-49/69", "Criminal Law Amendment Act 1885"),
    "1898_vagrancy": ("Vict/61-62/39", "Vagrancy Act 1898"),
    "1912_criminal_law_amendment": ("Geo5/2-3/20", "Criminal Law Amendment Act 1912"),
    "1919_sex_disqualification_removal": ("Geo5/9-10/71", "Sex Disqualification (Removal) Act 1919"),
    "1922_criminal_law_amendment": ("Geo5/12-13/56", "Criminal Law Amendment Act 1922"),
    "1923_matrimonial_causes": ("Geo5/13-14/19", "Matrimonial Causes Act 1923"),
    "1967_sexual_offences": ("1967/60", "Sexual Offences Act 1967"),
}
HANSARD = [
    "lords/1921/may/12/criminal-law-amendment-bill-hl",
    "lords/1921/aug/09/criminal-law-amendment-bill-hl",
    "lords/1921/aug/11/criminal-law-amendment-bill-hl",
    "lords/1921/aug/15/criminal-law-amendment-bill-hl",
    "lords/1921/aug/15/criminal-law-amendment-bill-hl-1",
    "lords/1921/aug/15/commons-amendment-2",
    "commons/1921/apr/12/criminal-law-amendment-bill",
    "commons/1921/jun/15/criminal-law-amendment-bill",
    "commons/1922/feb/08/criminal-law-amendment-bill",
    "commons/1922/jul/05/criminal-law-amendment-bill",
    "commons/1922/jul/25/criminal-law-amendment-bill",
    "commons/1922/aug/01/criminal-law-amendment-bill",
]
OTHER = [  # (folder, id, url, title, licence)
    ("tna", "queer_classified_adverts_1920s", "https://www.nationalarchives.gov.uk/explore-the-collection/stories/queer-classified-adverts-and-love-letters-in-the-1920s/", "Queer classified adverts and love letters in the 1920s", "OGL v3"),
    ("tna", "history_of_lgbtq_rights", "https://www.nationalarchives.gov.uk/education/resources/the-history-of-lgbtq-rights-in-britain/", "The history of LGBTQ rights in Britain (education resource)", "OGL v3"),
    ("gutenberg", "carpenter_intermediate_sex_53763", "https://gutenberg.pglaf.org/cache/epub/53763/pg53763-images.html", "Edward Carpenter, The Intermediate Sex (PG #53763)", "public domain (PG licence)"),
    ("gutenberg", "carpenter_loves_coming_of_age_63081", "https://gutenberg.pglaf.org/cache/epub/63081/pg63081-images.html", "Edward Carpenter, Love's Coming-of-Age (PG #63081)", "public domain (PG licence)"),
] + [("wikipedia", t.lower(), WIKI + t, t.replace("_", " ") + " (Wikipedia)", "CC BY-SA 4.0") for t in [
    "Labouchere_Amendment", "Criminal_Law_Amendment_Act_1885", "Vagrancy_Act_1898",
    "Sexual_Offences_Act_1967", "Surplus_women", "Edward_Carpenter", "Personal_advertisement"]]


STUB = b"only available to download and view as PDF"


def get(url):
    # curl uses the Windows certificate store; Python's bundled store rejects Wikipedia's chain here.
    import subprocess
    p = subprocess.run(["curl", "-s", "-L", "--max-time", "90", "-A", UA, "-w", "\n%{http_code}", url],
                       capture_output=True, check=True)
    data, _, code = p.stdout.rpartition(b"\n")
    return int(code), "", data


rows = []


def save(folder, fid, ext, url, title, licence, note=""):
    path = OUT / folder / f"{fid}.{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    status = "exists"
    if not path.exists():
        try:
            code, ctype, data = get(url)
            if code != 200 or not data:
                raise RuntimeError(f"HTTP {code}, {len(data)} bytes")
            if STUB in data:
                rows.append(dict(folder=folder, id=fid, file="", url=url, title=title, licence=licence,
                                 status="skipped: HTML stub, text only in PDF", bytes="", sha256="",
                                 retrieved_at="", note=note))
                print("stub", url)
                time.sleep(1.5)
                return data
            path.write_bytes(data)
            status = "ok"
        except Exception as e:  # record and continue
            rows.append(dict(folder=folder, id=fid, file="", url=url, title=title, licence=licence,
                             status=f"FAILED: {e}", bytes="", sha256="", retrieved_at="", note=note))
            print("FAILED", url, e)
            return None
        time.sleep(1.5)
    data = path.read_bytes()
    rows.append(dict(folder=folder, id=fid, file=str(path.relative_to(OUT)).replace("\\", "/"), url=url,
                     title=title, licence=licence, status=status, bytes=len(data),
                     sha256=hashlib.sha256(data).hexdigest(),
                     retrieved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), note=note))
    print(status, path.name, len(data))
    return data


for fid, (p, title) in ACTS.items():
    enacted = save("legislation", f"{fid}__enacted", "html", f"{LEG}{p}/enacted/data.htm", title + " (as enacted)", "OGL v3")
    save("legislation", f"{fid}__latest", "html", f"{LEG}{p}/data.htm", title + " (latest revised)", "OGL v3",
         "revised version; may differ from enacted (version trap)")
    pdfs = sorted(set(re.findall(rb'href="(/ukpga/[^"]*/pdfs/[^"]+\.pdf)"', enacted or b"")))
    if not pdfs:
        _, _, page = get(f"{LEG}{p}/enacted")
        pdfs = sorted(set(re.findall(rb'href="(/ukpga/[^"]*/pdfs/[^"]+\.pdf)"', page)))
    for i, href in enumerate(pdfs):
        save("legislation", f"{fid}__original{'' if i == 0 else i}", "pdf", "https://www.legislation.gov.uk" + href.decode(),
             title + " (original print PDF)", "OGL v3", "scanned print with OCR text layer")

for p in HANSARD:
    save("hansard", p.replace("/", "_"), "html", HAN + p, "Hansard " + p, "Open Parliament Licence v3")

for folder, fid, url, title, lic in OTHER:
    save(folder, fid, "html", url, title, lic)

with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("rows", len(rows), "failed", sum(r["status"].startswith("FAILED") for r in rows))
