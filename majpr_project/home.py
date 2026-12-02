from fastapi import FastAPI, Form, Cookie, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates 
from typing import Annotated
from datetime import datetime,timedelta,UTC
import base64,json,hmac,hashlib
import token_creation_and_validation as jwt
import secrets
import smtplib
import redis
import json
import typsense_search as t
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from database import SessionLocal
app=FastAPI()
templates=Jinja2Templates(directory="/home/debian14/major_project")
@app.post("/register_c")
async def register_c():
    f=open('/home/debian14/major_project/register_c.html','r')
    return HTMLResponse(f.read())

@app.post("/register_v")
async def register_v():
    f=open('/home/debian14/major_project/register_v.html','r')
    return HTMLResponse(f.read())
    
@app.post("/login")
async def login():
    f=open('/home/debian14/major_project/login.html','r')
    return HTMLResponse(f.read())

@app.get("/")
async def root():
    f=open('/home/debian14/major_project/home.html','r')
    return HTMLResponse(f.read())
    
    
@app.post("/send_OTP_login")
async def sendotplogin(email:Annotated[str,Form()],password:Annotated[str,Form()]):
    #code to check if the email is in the database
    with SessionLocal() as db:
        q=text("select * from customer where customer.email="+email)
        q1=text("select * from vendor where vendor.email="+email)
        qresult=db.execute(q)
        q1result=db.execute(q1)
        email_check=0
        for i in qresult:
            email_check+=1
        for i in q1result:
            email_check+1
        if email_check<1:
            f=open('home/debian14/major_project/no_account.html','r')
            return HTMLResponse(f.read())
    #code to send an OTP to that email
    otp="".join(secrets.choice("0123456789") for i in range(6))
    mail=MIMEMultipart()
    mail["From"]="singhsavi333@gmail.com"
    mail["To"]=email
    mail["Subject"]="Your one time password"
    mail.attach(MIMEText(f"Your OTP for registering is: {otp}","plain"))
    smtpserver=smtplib.SMTP("smtp.gmail.com",587)
    smtpserver.starttls()
    smtpserver.login(mail["From"],"olej xwui swyc ayes")
    smtpserver.sendmail(mail["From"],mail["To"],mail.as_string())
    smtpserver.quit()
    
    #code to retain the OTP for five minutes in redis
    r=redis.Redis(host="localhost", port=6379,db=0,decode_responses=True)
    r.set(otp,json.dumps({"email":email,"password":password}),ex=300)
    f=open('/home/debian14/major_project/verify_OTP.html','r')
    response=HTMLResponse(f.read())
    response.set_cookie(key="email",value=email,path="/verify_OTP",httponly=True,samesite="lax")
    return response
    
@app.post("/send_OTP_register_customer")
async def sendotpregister_c(email:Annotated[str,Form()],password:Annotated[str,Form()]):
    with SessionLocal() as db:
        q=text("select * from customer where customer.email="+email)
        q1=text("select * from vendor where vendor.email="+email)
        qresult=db.execute(q)
        q1result=db.execute(q1)
        email_check=0
        for i in qresult:
            email_check+=1
        for i in q1result:
            email_check+1
        if email_check>0:
            f=open('home/debian14/major_project/already_exists.html','r')
            return HTMLResponse(f.read())
    otp="".join(secrets.choice("0123456789") for i in range(6))
    mail=MIMEMultipart()
    mail["From"]="singhsavi333@gmail.com"
    mail["To"]=email
    mail["Subject"]="Your one time password"
    mail.attach(MIMEText(f"Your OTP for registering is: {otp}","plain"))
    smtpserver=smtplib.SMTP("smtp.gmail.com",587)
    smtpserver.starttls()
    smtpserver.login(mail["From"],"olej xwui swyc ayes")
    smtpserver.sendmail(mail["From"],mail["To"],mail.as_string())

    smtpserver.quit()
    r=redis.Redis(host="localhost", port=6379,db=0,decode_responses=True)
    r.set(otp,json.dumps({"email":email,"password":password}),ex=300)
    f=open('/home/debian14/major_project/verify_OTP.html','r')
    response=HTMLResponse(f.read())
    response.set_cookie(key="email",value=email,path="/verify_OTP",httponly=True,samesite="lax")
    return response

@app.post("/verify_OTP")
async def verify_OTP(email:Annotated[str,Cookie()],otp:Annotated[int,Form()]):
    r=redis.Redis(host="localhost", port=6379,db=0,decode_responses=True)
    if r.get(otp)==None:
        return {"error":"OTP expired or not found"}
    user=json.loads(r.get(otp))
    if user["email"]!=email:
        return {"error":"Invalid OTP, the email entered does not match"}
    response=RedirectResponse(url="/v1",status_code=303)
    expiry=datetime.now(UTC)+timedelta(minutes=60)
    token=jwt.create_jwt({"sub":email,"exp":int(expiry.timestamp())})
    response.set_cookie(key="auth_token",value=token,path="/v1",httponly=True,samesite="lax")
    return response


@app.post("/v1/search")
async def searchv(auth_token:Annotated[str,Cookie()],request:Request,query:Annotated[str,Form()]):
    try:
        jwt.verify_jwt(auth_token)
    except ValueError:
        return {"error":"auth token has been expired or tampered with"}
    search_parameters={"q":query,"query_by":"name,product_type,features,variant_skus"}
    search_results=t.client.collections["products"].documents.search(search_parameters)
    
    search_results=t.client.collections["products"].documents.search(search_parameters)
    fea=""
    found_results=search_results["hits"]
    page=templates.TemplateResponse(name="product_list.html",request=request,context={"found_results":found_results,"fea":fea})
    return page
    
    
@app.post("/search")
async def search(request:Request,query:Annotated[str,Form()]):
    search_parameters={"q":query,"query_by":"name,product_type,features,variant_skus"}
    search_results=t.client.collections["products"].documents.search(search_parameters)
    
    search_results=t.client.collections["products"].documents.search(search_parameters)
    fea=""
    found_results=search_results["hits"]
    page=templates.TemplateResponse(name="product_list.html",request=request,context={"found_results":found_results,"fea":fea})
    return page
    

@app.get("/v1")
async def rootv():
    f=open('/home/debian14/major_project/homev1.html','r')
    return HTMLResponse(f.read())
