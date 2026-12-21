import argparse, json, os, re, shutil
from pathlib import Path
from datetime import datetime
import pymupdf
import pytesseract
import cv2
import numpy as np

parser=argparse.ArgumentParser(description='ANGKASA 2023 blue ink template prototype')
parser.add_argument('pdf', nargs='?', default='ANGKASA__Sample.pdf')
parser.add_argument('--output', default='OCR_V5')
args=parser.parse_args()
if os.name=='nt' and not shutil.which('tesseract'):
    pytesseract.pytesseract.tesseract_cmd=r'C:\Program Files\Tesseract-OCR\tesseract.exe'
out=Path(args.output); out.mkdir(parents=True, exist_ok=True)
(out/'crops').mkdir(exist_ok=True)
langs=pytesseract.get_languages(config=''); lang='eng+msa' if 'msa' in langs else 'eng'
review=[]; evidence={}; pages=[]
with pymupdf.open(args.pdf) as doc:
    if doc.needs_pass or len(doc) != 3:
        raise ValueError("Expected an unencrypted three-page ANGKASA form")
    for i,p in enumerate(doc):
        if not (400 <= p.rect.width <= 700 and 600 <= p.rect.height <= 1000 and 1.35 <= p.rect.height / p.rect.width <= 1.48):
            raise ValueError("Unsupported page size or alignment")
        pix=p.get_pixmap(dpi=400,colorspace=pymupdf.csRGB,alpha=False)
        rgb=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
        hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)
        mask=cv2.inRange(hsv,np.array([90,30,30]),np.array([145,255,255]))
        img=cv2.resize(255-mask,(1024,1448),interpolation=cv2.INTER_NEAREST)
        pages.append(img); cv2.imwrite(str(out/f'Page_{i+1}_Ink.png'),img)

def crop(p, box):
    if p < 1 or p > len(pages):
        print(f"WARNING: Page {p} is missing")
        return None
    x1, y1, x2, y2 = box
    im = pages[p-1][y1:y2, x1:x2]
    if im is None or im.size == 0:
        return None
    return im

def valid(v,kind,key):
    if not v: return False
    if kind=='date':
        try: return len(v)==8 and bool(datetime.strptime(v,'%d%m%Y'))
        except ValueError: return False
    if kind=='digits':
        if 'postcode' in key: return bool(re.fullmatch(r'[0-9]{5}',v))
        if key.endswith(('telephone','mobile')): return bool(re.fullmatch(r'0[0-9]{8,10}',v))
        return v.isdigit()
    if kind=='int': return v.isdigit()
    if kind=='amount': return bool(re.fullmatch(r'[0-9]+(?:\.[0-9]{1,2})?',v))
    if kind=='email': return bool(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',v))
    return True

def field(key,p,box,kind='text',psm=7,optional=False):
    im = crop(p, box)
    if im is None or im.size == 0:
        print(f"Skipping {key}: Page {p} or crop unavailable")
        return None
    path = out / 'crops' / f'{key}.png'
    cv2.imwrite(str(path), im)
    ratio=float(np.mean(im<128)); candidates=[]
    def recognize(img,mode,language,whitelist='',variant=''):
        img=cv2.copyMakeBorder(img,24,24,24,24,cv2.BORDER_CONSTANT,value=255)
        config=f'--psm {mode}'
        if whitelist: config+=' -c tessedit_char_whitelist='+whitelist
        d=pytesseract.image_to_data(img,lang=language,config=config,output_type=pytesseract.Output.DICT,timeout=15)
        words=[(t,float(c)) for t,c in zip(d['text'],d['conf']) if t.strip() and float(c)>=0]
        raw=' '.join(t for t,c in words); score=round(float(np.mean([c for t,c in words])),1) if words else 0
        value=raw.strip()
        if kind in ('digits','date','int','amount','id','email'): value=re.sub(r'\s+','',value)
        if kind=='date': value=re.sub(r'[/.-]','',value)
        if key in ('state','mailing_state','name','short_name'): value=value.upper()
        candidates.append(dict(raw=raw,value=value,confidence=score,valid=valid(value,kind,key),variant=variant))
    if ratio>.0008:
        whitelist={'int':'0123456789','digits':'0123456789','date':'0123456789/.-','amount':'0123456789.'}.get(kind,'')
        language=lang if kind=='text' else 'eng'
        scaled=cv2.resize(im,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
        recognize(scaled,psm,language,whitelist,'baseline')
        ys,xs=np.where(im<128)
        tight=im[max(0,ys.min()-2):ys.max()+3,max(0,xs.min()-2):xs.max()+3]
        tight=cv2.resize(tight,None,fx=4,fy=4,interpolation=cv2.INTER_CUBIC)
        recognize(tight,psm,language,whitelist,'tight')
        if kind=='date' or not candidates[0]['valid'] or candidates[0]['confidence']<90 or candidates[0]['value']!=candidates[1]['value']:
            alt=cv2.erode(tight,np.ones((2,2),np.uint8))
            recognize(alt,8 if kind=='int' else psm,language,whitelist,'thicker')
            if kind=='text' and language!='eng': recognize(tight,psm,'eng','','alternate_language')
            if kind=='date': recognize(tight,7,'eng','0123456789','digits_only')
    usable=[c for c in candidates if c['valid']]
    chosen=max(usable,key=lambda c:(sum(x['value']==c['value'] for x in usable),c['confidence'])) if usable else None
    value=chosen['value'] if chosen else None
    if value is not None:
        if kind=='int': value=int(value)
        elif kind=='amount': value=float(value)
        elif kind=='date': value=datetime.strptime(value,'%d%m%Y').date().isoformat()
    if ratio>.0008 and not chosen: review.append(f'{key}: no valid OCR candidate')
    if not optional and value is None: review.append(f'{key}: missing or invalid')
    if chosen and chosen['confidence']<80: review.append(f'{key}: low OCR confidence')
    if len({c['value'] for c in candidates if c['value']})>1: review.append(f'{key}: OCR candidates disagree')
    if kind=='id' and value and re.search(r'[O0I1]',value): review.append(f'{key}: verify ambiguous characters')
    evidence[key]={'raw':candidates[0]['raw'] if candidates else '', 'confidence':chosen['confidence'] if chosen else None,'page':p,'box':box,'crop':str(path),'candidates':candidates,'selected_variant':chosen['variant'] if chosen else None}
    return value

def tick(key, p, x, y):
    box = (x-13, y-13, x+13, y+13)
    im = crop(p, box)
    # Handle missing pages or empty images
    if im is None or im.size == 0:
        print(f"Skipping checkbox {key}: Page {p} unavailable")
        return None
    ratio = float(np.mean(im < 128))
    path = out / 'crops' / f'{key}.png'
    cv2.imwrite(str(path), im)
    evidence[key] = {
        "ink_ratio": round(ratio, 4),
        "page": p,
        "box": list(box),
        "crop": str(path)
    }
    return bool(ratio > 0.025)

def ticks(prefix,p,items): return {k:tick(prefix+'_'+k,p,x,y) for k,x,y in items}
def counts(prefix,x): return {k:field(prefix+'_'+k,1,(x,y,x+65,y+22),'int') for k,y in [('male',700),('female',722),('total',744)]}
def f(k,p,b,t='text',psm=7,optional=False): return field(k,p,b,t,psm,optional)
A={'cooperative_name':f('name',1,(45,290,975,335)), 'short_name':f('short_name',1,(45,390,355,435)), 'registration_date':f('registration_date',1,(425,390,680,435),'date'), 'registration_number':f('registration_number',1,(710,390,975,435),'id'),
'status':ticks('status',1,[('active',130,470),('inactive',240,470),('dormant',395,470)]),
'cluster':ticks('cluster',1,[('large',130,506),('medium',240,506),('small',395,506),('micro',505,506)]),
'functions':ticks('function',1,[(k,x,y) for x,ys,ks in [(57,[565,587,609,631],['bank_credit','insurance','school','higher_education']),(440,[565,587,609,631,653],['transport','consumer','fisheries','agriculture','housing']),(728,[565,587,609,631],['enterprise','land','services','other'])] for k,y in zip(ks,ys)]),
'members':counts('members',45),'board_members':counts('board',340),'employees':counts('employees',710),
'category':ticks('category',1,[('primary',57,817),('secondary',350,817),('apex',728,817)]),
'other_function':f('other_function',1,(760,620,975,645),optional=True), 'secondary_primary_count':f('secondary_primary_count',1,(520,830,635,855),'int',optional=True), 'apex_primary_count':f('apex_primary_count',1,(875,850,980,870),'int',optional=True),'apex_secondary_count':f('apex_secondary_count',1,(875,870,980,890),'int',optional=True)}
B={'registered_address':f('address',1,(45,955,975,1020),psm=6),'postcode':f('postcode',1,(45,1060,185,1095),'digits'),'city':f('city',1,(220,1060,530,1095)), 'state':f('state',1,(550,1060,975,1095)), 'district':f('district',1,(45,1120,490,1155)), 'email':f('email',1,(550,1120,975,1155),'email'), 'manager':f('manager',1,(45,1180,355,1215)), 'telephone':f('telephone',1,(425,1180,675,1215),'digits'), 'mobile':f('mobile',1,(735,1180,975,1215),'digits'), 'same_mailing_address':tick('same_address',1,57,1235), 'mailing_address':f('mailing_address',1,(45,1275,975,1335),psm=6,optional=True),'mailing_postcode':f('mailing_postcode',1,(45,1380,185,1415),'digits',optional=True),'mailing_city':f('mailing_city',1,(220,1380,530,1415),optional=True),'mailing_state':f('mailing_state',1,(550,1380,975,1415),optional=True)}
C={'share_capital':f('share_capital',2,(95,145,300,185),'int'),'assets':f('assets',2,(355,145,560,185),'int'),'entry_fees':f('entry_fees',2,(645,145,840,185),'int'),'sectors':{},'target_groups':ticks('target',2,[(k,x,y) for x,ks in [(57,['women','mosque','indigenous','youth']),(241,['single_mothers','disabled','civil_servants','higher_education'] )] for k,y in zip(ks,[500,520,541,562])]+[('other',550,500)]),'other_target':f('other_target',2,(650,480,975,520),optional=True)}
for x,xx,keys in [(57,205,['finance','technology','retail','plantation']),(550,690,['tourism_health','property','agriculture','community'])]:
    for k,y in zip(keys,[247,305,363,420]):
        selected=tick('sector_'+k,2,x,y)
        C['sectors'][k]={'selected':selected,'activity':f('activity_'+k,2,(xx,y+10,480 if x==57 else 975,y+43),optional=not selected)}
def table(prefix,ys):
    rows=[]
    for i,y in enumerate(ys,1):
        boxes=[(75,y-13,490,y+15),(500,y-13,730,y+15),(740,y-13,975,y+15)]
        if not any(im is not None and np.mean(im<128)>.0008 for im in (crop(2,b) for b in boxes)): continue
        row={'row':i}
        for key,b,t in zip(['name','position','telephone'],boxes,['text','text','digits']): row[key]=f(f'{prefix}_{i}_{key}',2,b,t)
        rows.append(row)
    return rows
D={'board':table('board_row',[709,741,772,803,834,865,896,927,958,989,1020,1051,1082,1113,1144]),'audit':table('audit_row',[1253,1284,1315])}
E={'payment_reference':f('payment_reference',3,(530,250,760,280),'id'),'payment_amount':f('payment_amount',3,(135,275,320,305),'amount'),'payment_method':None}
F={'signature_area_text':f('signature_area',3,(45,530,445,560),optional=True),'name':f('declarant',3,(260,595,500,630)),'date':f('declaration_date',3,(260,635,500,670),'date'),'position':f('declaration_position',3,(260,675,500,705)),'stamp_area_text':f('stamp_area',3,(805,595,975,630),optional=True)}
G=ticks('attachment',3,[('skm_certificate',57,822),('payment_proof',57,844),('bylaws_attached',306,909),('bylaws_later',439,909),('minutes_attached',306,940),('minutes_later',439,940)])
H={'member_number':f('member_number',3,(130,1065,360,1100),'id',optional=True),'approval_date':f('approval_date',3,(605,1065,975,1100),'date',optional=True),'received_by':f('received_by',3,(45,1185,290,1225),optional=True),'checked_by':f('checked_by',3,(400,1185,650,1225),optional=True),'verified_by':f('verified_by',3,(755,1185,975,1225),optional=True)}
for k in ['members','board_members','employees']:
    c=A[k]; m,w,t=c.values()
    if not all(isinstance(v,int) for v in (m,w,t)) or m+w!=t: review.append(k+': total mismatch or missing')
    if isinstance(m,int) and isinstance(w,int) and m+w!=t:
        evidence[{'members':'members','board_members':'board','employees':'employees'}[k]+'_total']['suggested_total']=m+w
for k in ['status','cluster','category']:
    if sum(v is True for v in A[k].values())!=1: review.append(k+': expected one selection')
if A['board_members']['total']!=len(D['board']): review.append('board member count differs from extracted table')
for k in ['postcode','mailing_postcode']:
    if B[k] and len(B[k])!=5: review.append(k+': expected five digits')
for k in ['telephone','mobile']:
    if B[k] and not 9<=len(B[k])<=11: review.append(k+': verify number length')
for k in ['bylaws','minutes']:
    values = [G.get(k+s) for s in ['_attached', '_later']]
    if any(v is None for v in values):
        review.append(k + ': unable to verify - missing page')
    elif sum(values) != 1:
        review.append(k + ': verify attachment selection')
review.append('Payment method, actual attachments, signature and stamp require manual verification; no inference of authenticity.')
data={'A':A,'B':B,'C':C,'D':D,'E':E,'F':F,'G':G,'H':H,'review_flags':review,'evidence':evidence,'limitations':'Multiple OCR passes are heuristic; disagreements require review. Fixed coordinates; aligned 2023 template and blue ink only. Confidence is OCR heuristic, not calibrated accuracy.'}
(out/'ANGKASA_Structured.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps({k:v for k,v in data.items() if k!='evidence'},indent=2,ensure_ascii=False)); print(f'Output: {out.resolve()}')
