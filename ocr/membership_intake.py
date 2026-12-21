"""ANGKASA V5/V6 bridge. Returns suggestions only, never approval or attachment evidence."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

FUNCTIONS = {
    "bank_credit": "Banking & Credit", "insurance": "Insurance",
    "school": "Education (School Cooperative)", "higher_education": "IPT (Universities, Schools, Polytechnics and IKM)",
    "transport": "Transportation", "consumer": "Consumer", "fisheries": "Fishery",
    "agriculture": "Agriculture", "housing": "Housing", "enterprise": "Company",
    "land": "Land", "services": "Services", "other": "Others",
}
SECTORS = dict(zip(
    ("finance", "technology", "retail", "plantation", "tourism_health", "property", "agriculture", "community"),
    ("Financial Services", "Innovation and Technology", "Retail and Wholesale", "Plantation",
     "Tourism, Personal Care and Health", "Real Estate Development", "Agriculture and Agricultural Industry", "Community Development")))
GROUPS = {"women":"WANITA", "mosque":"KARIAH MASJID", "indigenous":"ORANG ASLI", "youth":"BELIA",
          "single_mothers":"IBU TUNGGAL", "disabled":"ORANG KELAINAN UPAYA (OKU)"}
STATES = ["WP Kuala Lumpur","WP Putrajaya","WP Labuan","Selangor","Johor","Kedah","Kelantan","Melaka","Negeri Sembilan",
          "Pahang Zone 1","Pahang","Penang","Perak","Perlis","Sabah","Sarawak","Terengganu"]
ROLES = {"PENGERUSI":"Chairman / Pengerusi", "TIMBALAN PENGERUSI":"Deputy Chairman / Timbalan Pengerusi",
         "SETIAUSAHA":"Secretary / Setiausaha","BENDAHARI":"Treasurer / Bendahari",
         "ANGGOTA":"Board Member / Anggota","AHLI":"Board Member / Anggota",
         "PENGERUSI JAD":"JAD Chairman","AHLI JAD":"JAD Member"}

def propose(data):
    a,b,c,d,e,f,g,h = (data[k] for k in "ABCDEFGH")
    flags = list(data.get("review_flags", []))
    result = {"source":"OCR","functions":[],"sectors":[],"activities":[],"groups":[],"board":[],
              "declaration":False,"documents":{},"status":"","category":"","cluster":"","paymentMethod":"","cooperativeType":""}
    def assign(section, mapping):
        for key,target in mapping.items():
            value=section.get(key)
            if value is not None and isinstance(value,(str,int,float,bool)):
                result[target]=value
    def one(key,mapping):
        selected=[mapping[k] for k,v in a[key].items() if v is True and k in mapping]
        if len(selected)==1: result[key]=selected[0]
        else: flags.append(f"{key}: select manually")
    assign(a,{"cooperative_name":"name","short_name":"short","registration_date":"regdate","registration_number":"reg"})
    one("status",{"active":"Active","inactive":"Not Active","dormant":"Dormant"})
    one("category",{"primary":"Basic Cooperative","secondary":"Medium Cooperative","apex":"Top Cooperative"})
    one("cluster",{"large":"Besar / Large","medium":"Sederhana / Medium","small":"Kecil / Small","micro":"Mikro / Micro"})
    if result["category"]=="Medium Cooperative": assign(a,{"secondary_primary_count":"basicCount"})
    if result["category"]=="Top Cooperative": assign(a,{"apex_primary_count":"basicCount","apex_secondary_count":"mediumCount"})
    for source,prefix in (("members","m"),("board_members","b"),("employees","e")):
        assign(a[source],{"male":prefix+"m","female":prefix+"f"})
    result["functions"]=[FUNCTIONS[k] for k,v in a["functions"].items() if v is True and k in FUNCTIONS]
    assign(b,{"registered_address":"address","postcode":"postcode","city":"city","district":"district","email":"email","manager":"manager",
              "telephone":"phone","mobile":"mobile","same_mailing_address":"same","mailing_address":"mailaddress","mailing_postcode":"mailpostcode","mailing_city":"mailcity"})
    for key,target in (("state","state"),("mailing_state","mailstate")):
        raw=b.get(key)
        if raw:
            match=next((s for s in STATES if s.casefold()==raw.strip().casefold()),None)
            if match: result[target]=match
            else: flags.append(f"{key}: choose the matching state/zone manually")
    if result.get("same") is True:
        for src,tgt in (("address","mailaddress"),("postcode","mailpostcode"),("city","mailcity"),("state","mailstate")):
            if src in result: result[tgt]=result[src]
    assign(c,{"share_capital":"shares","assets":"assets","entry_fees":"entryfees"})
    for k,v in c["sectors"].items():
        if v.get("selected") is True and k in SECTORS: result["sectors"].append(SECTORS[k])
        if v.get("activity"): flags.append(f"activity {k}: map the extracted free text to the approved activity master")
    for k,v in c["target_groups"].items():
        if v is True:
            if k in GROUPS: result["groups"].append(GROUPS[k])
            else: flags.append(f"target group {k}: select an approved target group manually")
    for kind,rows in d.items():
        for row in rows:
            if not row.get("name"):
                flags.append(f"{kind} row {row.get('row')}: enter member name manually")
                continue
            role=ROLES.get((row.get("position") or "").strip().upper(),"")
            if kind=="audit" and role not in ("JAD Chairman","JAD Member"): role=""
            if not role: flags.append(f"{kind} row {row.get('row')}: verify designation")
            result["board"].append({"name":row["name"],"role":role,"phone":row.get("telephone") or ""})
    assign(e,{"payment_reference":"paymentReference","payment_amount":"paymentAmount"})
    assign(f,{"name":"signer","date":"signDate"})
    role=ROLES.get((f.get("position") or "").strip().upper())
    if role: result["signerRole"]=role
    flags.append("Review every field against the original; payment, declaration, office approval and attachment authenticity are never inferred.")
    # OCR confidence is heuristic; no crop files, paths or raw document text leave the worker.
    evidence={key:{k:v for k,v in value.items() if k in ("confidence","page","box","ink_ratio","selected_variant")}
              for key,value in data.get("evidence",{}).items()}
    return {"fields":result,"reviewFlags":list(dict.fromkeys(flags)),"evidence":evidence,"requiresReview":True}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("pdf",type=Path)
    ap.add_argument("--result",required=True,type=Path)
    args=ap.parse_args()
    import pymupdf
    with pymupdf.open(args.pdf) as doc:
        if doc.needs_pass or len(doc)!=3:
            raise ValueError("Expected an unencrypted three-page PDF")
        for page in doc:
            w,h=page.rect.width,page.rect.height
            if not (400<=w<=700 and 600<=h<=1000 and 1.35<=h/w<=1.48):
                raise ValueError("Unsupported page size or alignment")
    with TemporaryDirectory(prefix="angkasa_extract_") as tmp:
        subprocess.run([sys.executable,str(Path(__file__).with_name("document_ai_v6.py")),str(args.pdf),"--output",tmp],
                       check=True,timeout=280,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        data=json.loads((Path(tmp)/"Document_Result.json").read_text(encoding="utf-8"))
        if data.get("status")!="STRUCTURED_EXTRACTION_COMPLETED":
            raise ValueError("Template recognition failed; use manual entry.")
        args.result.write_text(json.dumps(propose(data["structured_data"]),ensure_ascii=False),encoding="utf-8")

if __name__=="__main__":
    main()
