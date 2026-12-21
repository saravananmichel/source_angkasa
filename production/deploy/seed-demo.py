"""Explicit, DEV-only synthetic membership fixtures. No actual PDF data or evidence."""
import argparse
import base64
import collections
import datetime as dt
import gzip
import json
import pathlib
import random
import re
import subprocess
import uuid

PROJECT = "angkasa-518407"
REGION = "asia-southeast1"
EMAIL = "demo@demo.com"
MARKER = "ANGKASA_SYNTHETIC_DEMO_V1"
ROOT = pathlib.Path(__file__).resolve().parents[1]
MASTER = {}
for code, name, _typ in re.findall(
    r"SELECT id,'([^']+)','([^']+)' FROM angkasa.lookup_type WHERE code='([^']+)'",
    (ROOT / "db/002_lookup_seed.sql").read_text()
):
    MASTER[code] = name
def label(typ, n):
    return MASTER[f"{typ}_{n:03}"]

# All combinations refer to the existing master catalogue, not new lookup rows.
SECTORS = [
    ("Kewangan", 1, [1,14,31,37,46], [1,12], [28,46,48,52]),
    ("Teknologi", 2, [20,21,26,34,36,42], [6,10], [3,11,52,67]),
    ("Peruncitan", 3, [6,22,29,30,53,63], [4,6], [28,39,44,67]),
    ("Perladangan", 4, [67,69], [8,11], [33,35,36,43]),
    ("Pelancongan", 5, [2,5,7,10,12,23,55,56], [6,4], [28,46,52,67]),
    ("Hartanah", 6, [4,32,35,48,49,64,65], [7,11], [40,41,42,52]),
    ("Pertanian", 7, [39,53,67,69], [8,4], [30,36,45,67]),
    ("Komuniti", 8, [17,18,24,25,27,51,57,59,60,61], [6,4,9], [3,8,20,28,68]),
]
CITIES = [
    ("Kuala Lumpur","50000"),("Putrajaya","62000"),("Labuan","87000"),
    ("Shah Alam","40000"),("Johor Bahru","80000"),("Alor Setar","05000"),
    ("Kota Bharu","15000"),("Melaka","75000"),("Seremban","70000"),
    ("Kuantan","25000"),("Temerloh","28000"),("George Town","10000"),
    ("Ipoh","30000"),("Kangar","01000"),("Kota Kinabalu","88000"),
    ("Kuching","93000"),("Kuala Terengganu","20000"),
]
def generate(count):
    rng = random.Random(518407)
    today = dt.date.today()
    records = []
    for i in range(1, count+1):
        n = f"{i:04}"
        sector_name, sector, activities, functions, groups = SECTORS[(i-1)%8]
        state_i = (i-1)%17+1
        city, postcode = CITIES[state_i-1]
        state = label("state_zone", state_i)
        category = 1 if i%10<7 else 2 if i%10<9 else 3
        school = sector == 8 and category == 1 and i%3 == 0
        kind = "School" if school else "Adult"
        category_label = label("category", category)
        cluster = (i-1)%4+1
        size = [rng.randint(900,3200),rng.randint(400,899),rng.randint(100,399),rng.randint(25,99)][cluster-1]
        male = int(size*rng.uniform(.35,.65))
        board_count = rng.randint(5,9)
        board_male = rng.randint(2,board_count-1)
        employees = rng.randint(2,25)
        staff_male = rng.randint(0,employees)
        shares = size*rng.choice([100,200,500])
        assets = shares*rng.randint(2,7)
        age = i%180
        date = today-dt.timedelta(days=age)
        regdate = date-dt.timedelta(days=rng.randint(120,3000))
        status = ["Approved"]*11+["Pending approval"]*5+["Draft"]*3+["Rejected"]
        workflow = status[(i*7)%20]
        source = "OCR" if i%5 in (0,2) else "Online"
        address = f"Unit {i}, Jalan Contoh Demo, {city} (FIKSYEN)"
        roles = [label("designation", k) for k in range(1,5)]
        board = [
            {"name":f"Ahli Demo {n}-{j+1}","role":roles[j] if j<4 else label("designation",5),
             "identity":"","phone":"","email":f"board-{n}-{j+1}@example.invalid",
             "appointment":regdate.strftime("%Y-%m"),"education":rng.choice(["Diploma","Degree","Secondary"])}
            for j in range(board_count)
        ]
        board.extend({"name":f"Audit Demo {n}-{j}","role":label("designation",5+j),
                      "identity":"","phone":"","email":f"audit-{n}-{j}@example.invalid",
                      "appointment":regdate.strftime("%Y-%m"),"education":"Diploma"} for j in (1,2))
        payment = ([30,50,100] if school else [100,200,300])[category-1]
        payload = {
            "name":f"[DEMO] Koperasi {sector_name} {city} {n} Berhad",
            "short":f"DEMO-{n}","reg":f"ANG-DEMO-SEED-{n}","regdate":regdate.isoformat(),
            "status":"Active" if i%13 else "Dormant","category":category_label,"cluster":label("cluster",cluster),
            "basicCount":rng.randint(5,35) if category>1 else 0,
            "mediumCount":rng.randint(2,10) if category==3 else 0,
            "mm":male,"mf":size-male,"bm":board_male,"bf":board_count-board_male,
            "em":staff_male,"ef":employees-staff_male,
            "address":address,"postcode":postcode,"city":city,"state":state,"district":city,
            "email":f"cooperative-{n}@example.invalid","phone":"","mobile":"","manager":f"Pengurus Demo {n}",
            "same":True,"mailaddress":address,"mailpostcode":postcode,"mailcity":city,"mailstate":state,
            "shares":shares,"assets":assets,"entryfees":size*rng.choice([5,10,20]),
            "sectors":[label("sector",sector)],
            "functions":[label("function",9)] if school else [label("function",x) for x in functions],
            "activities":[label("activity",x) for x in rng.sample(activities,min(len(activities),2+(i%2)))],
            "groups":[label("target_group",58)] if school else [label("target_group",x) for x in rng.sample(groups,2)],
            "board":board,"cooperativeType":kind,"paymentMethod":["Cash","Cheque","Online Transfer","QR Payment"][i%4],
            "paymentReference":f"DEMO-NOT-A-PAYMENT-{n}" if workflow!="Draft" else "",
            "paymentAmount":payment if workflow!="Draft" else 0,
            "paymentDate":date.isoformat() if workflow!="Draft" else "",
            "signer":board[0]["name"],"signerRole":roles[0],"signDate":date.isoformat(),
            "declaration":workflow!="Draft","source":source,"synthetic":MARKER
        }
        records.append({"payload":payload,"workflow":workflow,"date":date.isoformat()})
    return records

def sql_for(rows):
    compact = json.dumps(rows, ensure_ascii=False, separators=(",",":"))
    assert "$fixture$" not in compact
    return (ROOT / "deploy/seed-demo.sql").read_text().replace("__FIXTURE_JSON__",compact)

def run(count):
    import firebase_admin
    from firebase_admin import auth
    firebase_admin.initialize_app(options={"projectId":PROJECT})
    demo=auth.get_user_by_email(EMAIL)
    if demo.disabled or (demo.custom_claims or {}).get("angkasa_role")!="officer":
        raise SystemExit("Demo account must be enabled with officer role.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", demo.uid):
        raise SystemExit("Unexpected Firebase UID; stop.")
    rows=generate(count)
    encoded=base64.b64encode(gzip.compress(sql_for(rows).encode())).decode()
    parts=[encoded[i:i+24000] for i in range(0,len(encoded),24000)]
    data_env=",".join(f"SEED_PART_{i}={part}" for i,part in enumerate(parts))
    data_args=" ".join(f' "$SEED_PART_{i}"' for i in range(len(parts)))
    g=["gcloud",f"--project={PROJECT}","--quiet"]
    image=subprocess.check_output(g+["run","jobs","describe","angkasa-migrate-dev",
        f"--region={REGION}","--format=value(spec.template.spec.template.spec.containers[0].image)"],text=True).strip()
    if not image.startswith(f"{REGION}-docker.pkg.dev/{PROJECT}/angkasa/angkasa-migrate-dev"):
        raise SystemExit("Unexpected existing migration image; stop.")
    if input(f"Insert up to {count} synthetic applications for {EMAIL} in angkasa_dev only? Type YES: ")!="YES":
        raise SystemExit("Cancelled.")
    job=f"angkasa-seed-dev-{uuid.uuid4().hex[:8]}"
    # Existing migration image provides psql/gzip. Override entrypoint only on this temporary job.
    command='set -euo pipefail; printf %s'+data_args+' | base64 -d | gzip -d | psql -X -v ON_ERROR_STOP=1 -v demo_owner="$DEMO_OWNER"'
    # Gen2 jobs require at least 512 MiB with always-allocated CPU.
    def checked(stage, args):
        if subprocess.run(g+args).returncode:
            raise SystemExit(f"DEV seed job {job}: {stage} failed. See the gcloud error above; inspect the job if it exists.")
    checked("deploy", ["run","jobs","deploy",job,f"--region={REGION}",f"--image={image}",
        f"--service-account=angkasa-dev-migrate@{PROJECT}.iam.gserviceaccount.com",
        f"--set-cloudsql-instances={PROJECT}:{REGION}:angkasa-db-dev",
        f"--set-env-vars=PGHOST=/cloudsql/{PROJECT}:{REGION}:angkasa-db-dev,PGDATABASE=angkasa_dev,PGUSER=postgres,PGCONNECT_TIMEOUT=20,DEMO_OWNER={demo.uid},{data_env}",
        "--set-secrets=PGPASSWORD=angkasa-dev-db-admin-pw:latest","--command=/bin/bash",
        "--args=^~^-c~"+command,"--tasks=1","--max-retries=0","--task-timeout=180s","--cpu=1","--memory=512Mi"])
    checked("execute", ["run","jobs","execute",job,f"--region={REGION}","--wait"])
    checked("cleanup", ["run","jobs","delete",job,f"--region={REGION}"])
    print(f"DEV seed complete. Sign in as {EMAIL} and refresh the dashboard.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--count",type=int,default=150,choices=range(100,201),metavar="100-200")
    parser.add_argument("--execute",action="store_true")
    args=parser.parse_args()
    rows=generate(args.count)
    print("Synthetic workflow:",dict(collections.Counter(r["workflow"] for r in rows)))
    print("Synthetic channels:",dict(collections.Counter(r["payload"]["source"] for r in rows)))
    if args.execute: run(args.count)
    else: print("Preview only; use --execute to seed DEV.")

if __name__=="__main__":
    main()
