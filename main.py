######################## 
# FastAPI import               
#### 1) fastapi 
#### 2) static 폴더 마운트 
#### 3) jinja2 
########################
from fastapi import FastAPI, Request
app = FastAPI()
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory="static"), name="static")
from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory="views")  




######################## 
# PACKAGES import               #
########################

import pandas as pd
import os 
from dotenv import load_dotenv
load_dotenv()



######################## 
# Router import               #
########################




######################## 
# routing              #
########################
from routers.screener import router as screener_router



@app.get('/')
def root(request : Request):
    return templates.TemplateResponse("home.html", 
                                      {"request" : request}
        )


@app.get('/ppommoddorro')
def root(request : Request):
    return templates.TemplateResponse("ppommoddorro.html", 
                                      {"request" : request}
        )


app.include_router(screener_router)



