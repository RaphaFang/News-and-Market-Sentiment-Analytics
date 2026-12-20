import json
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from lxml import etree

ROOT = Path(__file__).resolve().parent
MAIN = ROOT.parent
DATA = ROOT / "DATA"
CAND = DATA / "candidates"
RAW_CAND = CAND / "raw"
RAW = DATA / "raw"

MIN_CHARS = 200000
FALLBACK_CHARS = 150000
PER_YEAR = 80000
CHECK_PER_YEAR = 12
YEARS = {
    "A": ["2021", "2022", "2023", "2024", "2025", "2026"],
    "B": ["2020", "2021", "2022", "2023", "2024"],
}
PARENT_FIELDS = ["profit_loss", "equity", "total_assets"]

SKIP = set(pd.read_parquet(MAIN / "DATA" / "sample_100.parquet")["filing_id"])


def pool(kind):
    d = pd.read_parquet(MAIN / "DATA" / "CLEAN" / f"type_{kind.lower()}.parquet")
    d = d[~d["filing_id"].isin(SKIP)].copy()
    d["year"] = d["end"].str[:4]
    if kind == "A":
        d = d[d["esef_xml_url"].isna()]
    return d


def head_sizes():
    session = requests.Session()
    session.mount("http://", requests.adapters.HTTPAdapter(pool_maxsize=24))

    def size(url):
        try:
            return int(session.head(url, timeout=30).headers.get("Content-Length", -1))
        except Exception:
            return -2

    CAND.mkdir(parents=True, exist_ok=True)
    for kind in ["B", "A"]:
        d = pool(kind)
        for year in YEARS[kind]:
            out = CAND / f"xml_sizes_{kind}_{year}.csv"
            if out.exists():
                continue
            x = d[d["year"] == year]
            if len(x) > PER_YEAR:
                ifrs = x[x["documents"].str.contains("IFRS_EXTENSION")]
                x = pd.concat(
                    [x.sample(PER_YEAR, random_state=822), ifrs]
                ).drop_duplicates("filing_id")
            t0 = time.time()
            with ThreadPoolExecutor(24) as ex:
                sizes = list(ex.map(size, x["xml_url"]))
            x = x.assign(type=kind, xml_gz_bytes=sizes)
            x.to_csv(out, index=False)
            print(
                time.strftime("%H:%M:%S"),
                kind,
                year,
                len(x),
                "HEAD in",
                round(time.time() - t0),
                "s, largest KB:",
                list((x["xml_gz_bytes"].nlargest(5) / 1000).round(1)),
                flush=True,
            )


def notebook_functions(name):
    nb = json.loads((MAIN / "notebooks" / name).read_text(encoding="utf-8"))
    ns = {}
    for i in [1, 7, 9, 11]:
        exec("".join(nb["cells"][i]["source"]), ns)
    return ns


def download(url, path):
    if path.exists():
        return
    r = requests.get(url, timeout=600)
    r.raise_for_status()
    path.write_bytes(r.content)


def check(kind, row, fa, fb):
    sid = row["filing_id"].split(":")[-1]
    out = {
        "filing_id": row["filing_id"],
        "sid": sid,
        "type": kind,
        "year": row["year"],
        "xml_gz_bytes": row["xml_gz_bytes"],
    }
    try:
        download(row["xml_url"], RAW_CAND / f"{sid}.xml")
        if kind == "A":
            download(row["xhtml_url"], RAW_CAND / f"{sid}.xhtml")
            root = etree.parse(str(RAW_CAND / f"{sid}.xhtml"), fa["PARSER"]).getroot()
            facts = fa["xhtml_facts"](root)
            end = fa["current_end"](facts)
            truth = fa["numeric_truth"](facts, end, False)
            text = fa["visible_text"](RAW_CAND / f"{sid}.xhtml")
            out["main_bytes"] = (RAW_CAND / f"{sid}.xhtml").stat().st_size
            out["scanned"] = False
        else:
            download(row["pdf_url"], RAW_CAND / f"{sid}.pdf")
            facts = fb["xml_facts"](RAW_CAND / f"{sid}.xml")
            end = fb["current_end"](facts)
            truth = fb["numeric_truth"](facts, end, False)
            text, removed, low_text, n_pages = fb["pdf_text"](RAW_CAND / f"{sid}.pdf")
            out["main_bytes"] = (RAW_CAND / f"{sid}.pdf").stat().st_size
            out["scanned"] = len(low_text) >= n_pages / 2
        values = truth.set_index("field")["value"]
        out["chars"] = len(text)
        out["parent_values"] = all(pd.notna(values.get(f)) for f in PARENT_FIELDS)
        out["error"] = None
    except Exception as e:
        out["error"] = type(e).__name__ + ": " + str(e)[:200]
    return out


def pick(kind):
    RAW_CAND.mkdir(parents=True, exist_ok=True)
    fa = notebook_functions("02_preprocess_xhtml.ipynb")
    fb = notebook_functions("03_preprocess_pdf.ipynb")
    log = CAND / f"checked_{kind}.csv"
    done = (
        pd.read_csv(log, dtype={"sid": str, "year": str})
        if log.exists()
        else pd.DataFrame()
    )
    rows = done.to_dict("records")
    for year in YEARS[kind]:
        sizes = pd.read_csv(CAND / f"xml_sizes_{kind}_{year}.csv", dtype=str)
        sizes["xml_gz_bytes"] = sizes["xml_gz_bytes"].astype(int)
        sizes = sizes.sort_values("xml_gz_bytes", ascending=False).head(
            CHECK_PER_YEAR
        )
        for _, row in sizes.iterrows():
            if any(r["filing_id"] == row["filing_id"] for r in rows):
                continue
            if any(
                r["type"] == kind
                and str(r["year"]) == year
                and pd.isna(r.get("error"))
                and str(r.get("parent_values")) == "True"
                and str(r.get("scanned")) == "False"
                and r["chars"] >= MIN_CHARS
                for r in rows
            ):
                break
            t0 = time.time()
            r = check(kind, row, fa, fb)
            rows.append(r)
            pd.DataFrame(rows).to_csv(log, index=False)
            print(
                time.strftime("%H:%M:%S"),
                kind,
                year,
                r["sid"],
                r.get("chars"),
                "parent" if r.get("parent_values") else "no parent",
                "scanned" if r.get("scanned") else "",
                r["error"] or "",
                round(time.time() - t0),
                "s",
                flush=True,
            )


def choose():
    rows = pd.concat([pd.read_csv(CAND / f"checked_{k}.csv", dtype={"sid": str, "year": str}) for k in ["A", "B"]])
    pool_all = pd.concat([pool("A").assign(type="A"), pool("B").assign(type="B")])
    ok = rows[
        rows["error"].isna()
        & (rows["parent_values"].astype(str) == "True")
        & (rows["scanned"].astype(str) == "False")
    ].merge(pool_all[["filing_id", "cvr"]], on="filing_id")
    picked = {"A": [], "B": []}
    used = set()
    for kind in ["A", "B"]:
        k = ok[ok["type"] == kind].sort_values("chars", ascending=False)
        for year in YEARS[kind]:
            y = k[(k["year"] == year) & (k["chars"] >= MIN_CHARS) & ~k["cvr"].isin(used)]
            if len(y):
                picked[kind].append(y.iloc[0]["filing_id"])
                used.add(y.iloc[0]["cvr"])
    for kind in ["A", "B"]:
        k = ok[ok["type"] == kind].sort_values("chars", ascending=False)
        for limit in [MIN_CHARS, FALLBACK_CHARS]:
            rest = k[~k["filing_id"].isin(picked[kind]) & (k["chars"] >= limit)]
            for _, r in rest.iterrows():
                if len(picked[kind]) >= 5:
                    break
                if r["cvr"] in used:
                    continue
                picked[kind].append(r["filing_id"])
                used.add(r["cvr"])
    chosen = picked["A"] + picked["B"]
    sample = pool_all[pool_all["filing_id"].isin(chosen)].copy()
    sample = sample.merge(rows[["filing_id", "main_bytes", "chars"]], on="filing_id")
    sample["year"] = sample["year"].astype(int)
    sample["esef"] = False
    sample["file_bytes"] = sample["main_bytes"].astype(float)
    sample["size_group"] = "long"
    cols = [
        "filing_id",
        "cvr",
        "type",
        "year",
        "start",
        "end",
        "days",
        "published",
        "restated",
        "esef",
        "file_bytes",
        "size_group",
        "documents",
        "xhtml_url",
        "xml_url",
        "pdf_url",
        "esef_xml_url",
    ]
    sample = sample.sort_values(["type", "year"])
    RAW.mkdir(parents=True, exist_ok=True)
    keep = {fid.split(":")[-1] for fid in sample["filing_id"]}
    for path in RAW.glob("*"):
        if path.name.split(".")[0] not in keep:
            shutil.move(str(path), str(RAW_CAND / path.name))
    for fid in sample["filing_id"]:
        sid = fid.split(":")[-1]
        for path in RAW_CAND.glob(f"{sid}.*"):
            shutil.move(str(path), str(RAW / path.name))
    sample[cols].to_parquet(DATA / "sample_long.parquet", index=False)
    sample[cols].to_csv(DATA / "sample_long.csv", index=False)
    print(sample[["filing_id", "type", "year", "chars"]].to_string(index=False))


def extra(kind, year, n):
    fa = notebook_functions("02_preprocess_xhtml.ipynb")
    fb = notebook_functions("03_preprocess_pdf.ipynb")
    log = CAND / f"checked_{kind}.csv"
    rows = pd.read_csv(log, dtype={"sid": str, "year": str}).to_dict("records")
    sizes = pd.read_csv(CAND / f"xml_sizes_{kind}_{year}.csv", dtype=str)
    sizes["xml_gz_bytes"] = sizes["xml_gz_bytes"].astype(int)
    found = 0
    for _, row in sizes.sort_values("xml_gz_bytes", ascending=False).head(CHECK_PER_YEAR).iterrows():
        if found >= n:
            break
        if any(r["filing_id"] == row["filing_id"] for r in rows):
            continue
        r = check(kind, row, fa, fb)
        rows.append(r)
        pd.DataFrame(rows).to_csv(log, index=False)
        print(time.strftime("%H:%M:%S"), kind, year, r["sid"], r.get("chars"), r.get("parent_values"), r["error"] or "", flush=True)
        if pd.isna(r["error"]) and r["parent_values"] and r["chars"] >= MIN_CHARS:
            found += 1


if __name__ == "__main__":
    if sys.argv[1] == "pick":
        pick(sys.argv[2])
    elif sys.argv[1] == "extra":
        extra(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else:
        {"head": head_sizes, "choose": choose}[sys.argv[1]]()
