"""Run only as an authorised Firebase admin in ANGKASA Cloud Shell."""
import argparse
import getpass
import firebase_admin
from firebase_admin import auth

parser=argparse.ArgumentParser()
parser.add_argument("--email",required=True)
parser.add_argument("--role",required=True,choices=["officer","approver","admin"])
args=parser.parse_args()
firebase_admin.initialize_app(options={"projectId":"angkasa-518407"})
try:
    user=auth.get_user_by_email(args.email)
except auth.UserNotFoundError:
    password=getpass.getpass("New test user's password (at least 12 characters): ")
    if len(password)<12 or password!=getpass.getpass("Confirm password: "): raise SystemExit("Password validation failed.")
    if input(f"Create test user {args.email} in angkasa-518407? Type YES: ")!="YES": raise SystemExit("Cancelled.")
    user=auth.create_user(email=args.email,password=password)
    del password
claims=dict(user.custom_claims or {})
if input(f"Assign {args.role} to {user.email} (current ANGKASA role: {claims.get('angkasa_role','none')})? Type YES: ")!="YES":
    raise SystemExit("Cancelled.")
claims["angkasa_role"]=args.role
auth.set_custom_user_claims(user.uid,claims)
auth.revoke_refresh_tokens(user.uid)
print("Role assigned. Sign in again to receive the updated claim.")
