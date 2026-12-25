"""X Cars Mart: FastAPI/SQLite demonstration marketplace. See README before deployment."""
import os,sys,re,time,io,secrets,hashlib,sqlite3,uuid
from datetime import datetime,timezone
from pathlib import Path
from contextlib import contextmanager
from typing import Optional
from fastapi import FastAPI,Request,UploadFile,File,Form,HTTPException
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image,UnidentifiedImageError

ROOT=Path(__file__).resolve().parent
DATA=Path(os.getenv('XCM_DATA_DIR',ROOT/'data'));DATA.mkdir(parents=True,exist_ok=True)
UPLOADS=Path(os.getenv('XCM_UPLOAD_DIR',ROOT/'uploads'));UPLOADS.mkdir(parents=True,exist_ok=True)
DB=DATA/'marketplace.sqlite3'
SECURE=os.getenv('XCM_HTTPS','0')=='1'
COOKIE='xcm_session';MAX=5*1024*1024
app=FastAPI(title='X Cars Mart')
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')

def now():return datetime.now(timezone.utc).isoformat()
@contextmanager
def db():
 c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');
 try:yield c;c.commit()
 finally:c.close()
def init():
 with db() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,name TEXT NOT NULL,phone TEXT NOT NULL,password TEXT NOT NULL,role TEXT DEFAULT 'user',created TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS sessions(id_hash TEXT PRIMARY KEY,user_id INTEGER,csrf TEXT NOT NULL,expires INTEGER NOT NULL,FOREIGN KEY(user_id) REFERENCES users(id));
  CREATE TABLE IF NOT EXISTS cars(id INTEGER PRIMARY KEY,owner_id INTEGER,brand TEXT NOT NULL,model TEXT NOT NULL,year INTEGER NOT NULL,price INTEGER NOT NULL,km INTEGER NOT NULL,fuel TEXT NOT NULL,transmission TEXT NOT NULL,ownership TEXT NOT NULL,city TEXT NOT NULL,description TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',demo INTEGER NOT NULL DEFAULT 0,created TEXT NOT NULL,FOREIGN KEY(owner_id) REFERENCES users(id));
  CREATE TABLE IF NOT EXISTS images(id INTEGER PRIMARY KEY,car_id INTEGER NOT NULL,name TEXT NOT NULL,FOREIGN KEY(car_id) REFERENCES cars(id) ON DELETE CASCADE);
  CREATE TABLE IF NOT EXISTS enquiries(id INTEGER PRIMARY KEY,car_id INTEGER NOT NULL,from_user INTEGER NOT NULL,message TEXT NOT NULL,created TEXT NOT NULL,FOREIGN KEY(car_id) REFERENCES cars(id) ON DELETE CASCADE,FOREIGN KEY(from_user) REFERENCES users(id));
  CREATE INDEX IF NOT EXISTS idx_cars_status ON cars(status);CREATE INDEX IF NOT EXISTS idx_cars_owner ON cars(owner_id);''')
  if c.execute('SELECT count(*) FROM cars').fetchone()[0]==0:
   demos=[('Hyundai','Creta SX',2020,1290000,62000,'Petrol','Manual','First','Hyderabad','Illustrative sample only. Not an actual car available for purchase.','demo1.jpg'),('Maruti Suzuki','Swift VXI',2019,575000,48000,'Petrol','Manual','Second','Vijayawada','Illustrative sample only. Not an actual car available for purchase.','demo2.jpg'),('Honda','City ZX',2018,980000,71000,'Petrol','Automatic','First','Hyderabad','Illustrative sample only. Not an actual car available for purchase.','demo3.jpg'),('Kia','Seltos HTK',2021,1350000,56000,'Diesel','Manual','First','Guntur','Illustrative sample only. Not an actual car available for purchase.','demo4.jpg')]
   for x in demos:
    cur=c.execute('INSERT INTO cars(owner_id,brand,model,year,price,km,fuel,transmission,ownership,city,description,status,demo,created) VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,1,?)',(*x[:10],'demo',now()))
    c.execute('INSERT INTO images(car_id,name) VALUES(?,?)',(cur.lastrowid,x[10]))
init()

def password_hash(p):
 salt=secrets.token_bytes(16);return salt.hex()+':'+hashlib.scrypt(p.encode(),salt=salt,n=2**14,r=8,p=1).hex()
def password_ok(p,record):
 try:
  salt,h=record.split(':');return secrets.compare_digest(bytes.fromhex(h),hashlib.scrypt(p.encode(),salt=bytes.fromhex(salt),n=2**14,r=8,p=1))
 except Exception:return False

def issue(c,user_id=None):
 key=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(24)
 c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(hashlib.sha256(key.encode()).hexdigest(),user_id,csrf,int(time.time())+7*86400));return key,csrf

def context(req):
 token=req.cookies.get(COOKIE,'');digest=hashlib.sha256(token.encode()).hexdigest()
 with db() as c:
  rec=c.execute('SELECT s.id_hash,s.csrf,s.user_id,s.expires,u.email,u.name,u.phone,u.role FROM sessions s LEFT JOIN users u ON s.user_id=u.id WHERE s.id_hash=?',(digest,)).fetchone()
  if rec and rec['expires']>int(time.time()):return dict(rec)
 return None

def need_csrf(req):
 s=context(req)
 if not s or not secrets.compare_digest(req.headers.get('x-csrf-token',''),s['csrf']):raise HTTPException(403,'Session expired or missing security token. Reload this page.')
 return s

def auth(req,admin=False):
 s=need_csrf(req)
 if not s['user_id']:raise HTTPException(401,'Please sign in first.')
 if admin and s['role']!='admin':raise HTTPException(403,'Administrator access required.')
 return s

def cookie(resp,key):resp.set_cookie(COOKIE,key,max_age=7*86400,httponly=True,samesite='lax',secure=SECURE,path='/')
def require(cond,msg,status=400):
 if not cond:raise HTTPException(status,msg)
def record(car,c,details=False,viewer=None):
 d=dict(car);d['images']=[('/static/assets/'+r['name'] if d['demo'] else '/api/photo/'+str(r['id'])) for r in c.execute('SELECT id,name FROM images WHERE car_id=? ORDER BY id',(d['id'],))];d.pop('owner_id',None)
 if details and not d['demo']:
  owner=c.execute('SELECT name FROM users WHERE id=?',(car['owner_id'],)).fetchone();d['seller_name']=owner['name'] if owner else 'Seller'
 if details and viewer and (viewer['role']=='admin' or viewer['user_id']==car['owner_id']):
  owner=c.execute('SELECT name,email,phone FROM users WHERE id=?',(car['owner_id'],)).fetchone();d['seller_contact']=dict(owner) if owner else None
 return d

@app.middleware('http')
async def headers(request,call_next):
 res=await call_next(request)
 res.headers['X-Content-Type-Options']='nosniff';res.headers['Referrer-Policy']='strict-origin-when-cross-origin';res.headers['X-Frame-Options']='DENY';res.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
 res.headers['Cache-Control']='no-store' if request.url.path.startswith('/api/') else 'public, max-age=3600'
 return res

@app.get('/')
def home():return FileResponse(ROOT/'static'/'index.html')
@app.get('/api/bootstrap')
def bootstrap(req:Request):
 s=context(req)
 if s: return {'csrf':s['csrf'],'user':{'id':s['user_id'],'name':s['name'],'role':s['role'],'email':s['email']} if s['user_id'] else None}
 with db() as c:key,csrf=issue(c)
 r=JSONResponse({'csrf':csrf,'user':None});cookie(r,key);return r

@app.post('/api/register')
async def register(req:Request):
 s=need_csrf(req);j=await req.json();name=str(j.get('name','')).strip()[:90];email=str(j.get('email','')).lower().strip();phone=re.sub(r'\D','',str(j.get('phone','')));pwd=str(j.get('password',''))
 require(len(name)>=2 and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) and 10<=len(phone)<=13 and len(pwd)>=10,'Enter a name, email, valid phone and password of at least 10 characters.')
 with db() as c:
  try:cur=c.execute('INSERT INTO users(email,name,phone,password,role,created) VALUES(?,?,?,?,?,?)',(email,name,phone,password_hash(pwd),'user',now()))
  except sqlite3.IntegrityError:raise HTTPException(409,'This email is already registered.')
  c.execute('DELETE FROM sessions WHERE id_hash=?',(s['id_hash'],));key,csrf=issue(c,cur.lastrowid)
 r=JSONResponse({'ok':True,'csrf':csrf,'user':{'id':cur.lastrowid,'name':name,'email':email,'role':'user'}});cookie(r,key);return r

@app.post('/api/login')
async def login(req:Request):
 s=need_csrf(req);j=await req.json();email=str(j.get('email','')).lower().strip();pwd=str(j.get('password',''))
 with db() as c:
  u=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
  if not u or not password_ok(pwd,u['password']):raise HTTPException(401,'Incorrect email or password.')
  c.execute('DELETE FROM sessions WHERE id_hash=?',(s['id_hash'],));key,csrf=issue(c,u['id'])
 r=JSONResponse({'ok':True,'csrf':csrf,'user':{'id':u['id'],'name':u['name'],'email':u['email'],'role':u['role']}});cookie(r,key);return r
@app.post('/api/logout')
def logout(req:Request):
 s=need_csrf(req)
 with db() as c:
  c.execute('DELETE FROM sessions WHERE id_hash=?',(s['id_hash'],));key,csrf=issue(c)
 r=JSONResponse({'ok':True,'csrf':csrf,'user':None});cookie(r,key);return r

@app.get('/api/cars')
def cars(brand:str='',model:str='',budget:int=0,city:str='',sort:str='newest'):
 require(sort in ('newest','oldest','price_asc','price_desc'),'Invalid sort')
 sql="SELECT * FROM cars WHERE status IN ('approved','demo')";args=[]
 for col,value in [('brand',brand),('model',model),('city',city)]:
  if value:sql+=f' AND {col} LIKE ?';args.append('%'+value[:70]+'%')
 if budget>0:sql+=' AND price<=?';args.append(budget)
 order={'newest':'created DESC, id DESC','oldest':'created ASC, id ASC','price_asc':'price ASC','price_desc':'price DESC'}[sort]
 with db() as c:return {'cars':[record(row,c) for row in c.execute(sql+' ORDER BY '+order+' LIMIT 100',args)]}

@app.get('/api/cars/{cid}')
def car_detail(cid:int,req:Request):
 s=context(req)
 with db() as c:
  row=c.execute('SELECT * FROM cars WHERE id=?',(cid,)).fetchone()
  if not row:raise HTTPException(404,'Car not found')
  if row['status'] not in ('approved','demo') and (not s or (s['role']!='admin' and s['user_id']!=row['owner_id'])):raise HTTPException(404,'Car not found')
  return record(row,c,True,s)

@app.get('/api/photo/{pid}')
def photo(pid:int,req:Request):
 s=context(req)
 with db() as c:
  row=c.execute('SELECT i.name,c.status,c.owner_id FROM images i JOIN cars c ON i.car_id=c.id WHERE i.id=?',(pid,)).fetchone()
  if not row or (row['status']!='approved' and not(s and (s['role']=='admin' or s['user_id']==row['owner_id']))):raise HTTPException(404,'Image not found')
  fp=UPLOADS/row['name'];require(fp.exists(),'Image not found',404)
  return FileResponse(fp,media_type='image/webp',headers={'Cache-Control':'private, no-store'})

@app.post('/api/cars')
async def add_car(req:Request,seller_name:str=Form(''),phone:str=Form(''),brand:str=Form(...),model:str=Form(...),year:int=Form(...),price:int=Form(...),km:int=Form(...),fuel:str=Form(...),transmission:str=Form(...),ownership:str=Form(...),city:str=Form(...),description:str=Form(''),photos:list[UploadFile]=File(default=[])):
 s=auth(req);max_year=datetime.now().year+1
 require(2<=len(brand.strip())<=60 and 1<=len(model.strip())<=90 and 1980<=year<=max_year and 1000<=price<=100000000 and 0<=km<=1000000,'Check model, year, price and kilometres.')
 require(fuel in ('Petrol','Diesel','CNG','Electric','Hybrid') and transmission in ('Manual','Automatic') and ownership in ('First','Second','Third','Fourth+'),'Select valid specifications.')
 require(2<=len(city.strip())<=90 and len(description)<=1800,'Enter location and a description under 1800 characters.')
 require(1<=len(photos)<=5,'Upload 1 to 5 vehicle photos.')
 saved=[]
 try:
  for f in photos:
   raw=await f.read(MAX+1);require(len(raw)<=MAX,'Each photo must be below 5 MB.')
   try:
    im=Image.open(io.BytesIO(raw));im.verify();im=Image.open(io.BytesIO(raw));require(im.format in ('JPEG','PNG','WEBP'),'Use JPG, PNG or WebP photos.');require(im.width*im.height<=18000000,'Image is too large.');im.thumbnail((1600,1200));im=im.convert('RGB')
   except (UnidentifiedImageError,OSError,ValueError):raise HTTPException(400,'Invalid image file.')
   name=uuid.uuid4().hex+'.webp';im.save(UPLOADS/name,'WEBP',quality=82);saved.append(name)
  with db() as c:
   cur=c.execute('INSERT INTO cars(owner_id,brand,model,year,price,km,fuel,transmission,ownership,city,description,status,demo,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,"pending",0,?)',(s['user_id'],brand.strip(),model.strip(),year,price,km,fuel,transmission,ownership,city.strip(),description.strip(),now()))
   for n in saved:c.execute('INSERT INTO images(car_id,name) VALUES(?,?)',(cur.lastrowid,n))
   # optional user contact update with seller consent; never include in public car API
   if seller_name.strip() and phone.strip():
    clean=re.sub(r'\D','',phone)
    require(10<=len(clean)<=13 and len(seller_name.strip())>=2,'Invalid seller contact details.')
    c.execute('UPDATE users SET name=?,phone=? WHERE id=?',(seller_name.strip()[:90],clean,s['user_id']))
   return {'ok':True,'id':cur.lastrowid,'message':'Submitted for administrator review. The listing is not public yet.'}
 except Exception:
  for n in saved:(UPLOADS/n).unlink(missing_ok=True)
  raise

@app.get('/api/my-cars')
def my_cars(req:Request):
 s=context(req);require(s and s['user_id'],'Sign in to see your listings.',401)
 with db() as c:return {'cars':[record(x,c) for x in c.execute('SELECT * FROM cars WHERE owner_id=? ORDER BY id DESC',(s['user_id'],))]}

@app.post('/api/enquiries')
async def enquire(req:Request):
 s=auth(req);j=await req.json();cid=int(j.get('car_id',0));message=str(j.get('message','')).strip()
 require(5<=len(message)<=1000,'Write a message of 5 to 1000 characters.')
 with db() as c:
  car=c.execute('SELECT status,owner_id FROM cars WHERE id=?',(cid,)).fetchone();require(car and car['status']=='approved','Enquiries are only available on real approved listings.',404)
  require(car['owner_id']!=s['user_id'],'You cannot enquire about your own listing.')
  c.execute('INSERT INTO enquiries(car_id,from_user,message,created) VALUES(?,?,?,?)',(cid,s['user_id'],message,now()))
 return {'ok':True,'message':'Enquiry saved privately for the seller and marketplace administrator.'}
@app.get('/api/my-enquiries')
def my_enquiries(req:Request):
 s=auth(req)
 with db() as c:
  rows=c.execute('SELECT e.id,e.message,e.created,u.name AS buyer_name,c.brand,c.model,c.id AS car_id FROM enquiries e JOIN cars c ON c.id=e.car_id JOIN users u ON u.id=e.from_user WHERE c.owner_id=? ORDER BY e.id DESC LIMIT 100',(s['user_id'],)).fetchall()
  return {'enquiries':[dict(x) for x in rows]}

@app.get('/api/admin')
def admin(req:Request):
 s=context(req);require(s and s['role']=='admin','Administrator access required.',403)
 with db() as c:
  cars=[record(x,c,True,s) for x in c.execute('SELECT * FROM cars ORDER BY id DESC LIMIT 300')]
  users=[dict(x) for x in c.execute('SELECT id,name,email,phone,role,created FROM users ORDER BY id DESC LIMIT 300')]
  enquiries=[dict(x) for x in c.execute('SELECT e.id,e.message,e.created,c.brand,c.model,u.name AS buyer,u.email AS buyer_email,own.email AS seller_email FROM enquiries e JOIN cars c ON c.id=e.car_id JOIN users u ON u.id=e.from_user JOIN users own ON own.id=c.owner_id ORDER BY e.id DESC LIMIT 300')]
  counts={x['status']:x['n'] for x in c.execute('SELECT status,count(*) AS n FROM cars GROUP BY status')}
  return {'counts':counts,'cars':cars,'users':users,'enquiries':enquiries}
@app.post('/api/admin/cars/{cid}/status')
async def moderate(cid:int,req:Request):
 auth(req,True);j=await req.json();status=str(j.get('status',''))
 require(status in ('approved','rejected'),'Choose approved or rejected.')
 with db() as c:
  row=c.execute('SELECT demo FROM cars WHERE id=?',(cid,)).fetchone();require(row and not row['demo'],'Cannot moderate demo listing.',404)
  c.execute('UPDATE cars SET status=? WHERE id=?',(status,cid))
 return {'ok':True}
@app.delete('/api/admin/cars/{cid}')
def remove(cid:int,req:Request):
 auth(req,True)
 with db() as c:
  row=c.execute('SELECT demo FROM cars WHERE id=?',(cid,)).fetchone();require(row and not row['demo'],'Cannot remove demo listing.',404)
  files=[x['name'] for x in c.execute('SELECT name FROM images WHERE car_id=?',(cid,))]
  c.execute('DELETE FROM enquiries WHERE car_id=?',(cid,));c.execute('DELETE FROM cars WHERE id=?',(cid,))
 for n in files:(UPLOADS/n).unlink(missing_ok=True)
 return {'ok':True}

if __name__=='__main__':
 if len(sys.argv)>=2 and sys.argv[1]=='create-admin':
  import getpass
  email=input('Admin email: ').strip().lower();name=input('Admin name: ').strip();phone=input('Phone: ').strip();pw=getpass.getpass('Strong admin password (12+ chars): ')
  if len(pw)<12 or not name or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email):sys.exit('Invalid admin credentials')
  with db() as c:
   try:c.execute('INSERT INTO users(email,name,phone,password,role,created) VALUES(?,?,?,?,?,?)',(email,name,phone,password_hash(pw),'admin',now()))
   except sqlite3.IntegrityError:sys.exit('Email already registered. Cannot overwrite account.')
  print('Administrator created. No password is stored in source code.')
 else:
  import uvicorn
  uvicorn.run(app,host='127.0.0.1',port=int(os.getenv('PORT','8000')))
