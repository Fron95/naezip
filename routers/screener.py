# screener_router.py
from fastapi import APIRouter, Request
from fastapi import Query
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from typing import List, Optional
from modules.bjd_code_fetcher import bjd_code_fetcher
from modules.supabase import SupabaseService

import numpy as np
import pandas as pd
import json

import requests

api = bjd_code_fetcher()
svc = SupabaseService()
loaded_df  =  svc.load_all('bjd_code') # 데이터호출
api.set_existing_data(loaded_df) # 데이터주입


router = APIRouter()
templates = Jinja2Templates(directory="views")  

@router.get("/screener", response_class=HTMLResponse)
def screener_page(request: Request):
    return templates.TemplateResponse("screener.html", {"request": request})


@router.get('/screener/api/get_bjd_code')
def get_bjd_code(
    request: Request,
    bjd_codes: List[str] = Query(None), ) :

    # level 1 수준의 법정동을 반환합니다.
    if not bjd_codes :
        return api.get_level1_datas()

    # level 2~3 수준의 법정동을 반환합니다.
    else :
        return api.search(bjd_codes)
    
    # TODO : 그런데 DB에 접근하는 거니까 CONTROLLER 단계가 아니라 MODEL 로 넘어가야하는 것 아닌가?

@router.get('/screener/api/screening')
def screening(
    bjd_code: Optional[List[str]] = Query(None),
    price_min: Optional[str] = Query(None),
    price_max: Optional[str] = Query(None),
    area_min: Optional[str] = Query(None),
    area_max: Optional[str] = Query(None),
    households_min: Optional[str] = Query(None),
    households_max: Optional[str] = Query(None),
    approval_date_from: Optional[str] = Query(None),
    approval_date_to: Optional[str] = Query(None),
    kind: Optional[List[str]] = Query(None),
    deal_method: Optional[List[str]] = Query(None),
):
    
    print(
           f''' 
           received payloads
            "bjd_code" :{ bjd_code},
            "price_min" :{ price_min},
            "price_max" :{ price_max},
            "area_min" :{ area_min},
            "area_max" :{ area_max},
            "households_min" :{ households_min},
            "households_max" :{ households_max},
            "approval_date_from" :{ approval_date_from},
            "approval_date_to" :{ approval_date_to},
            "kind" :{ kind},
            "deal_method" :{ deal_method},'''
    )

    
    # requests.get('/screener/api/data_screening/')

    import pandas as pd
    import json

    columns_saved = {
                'kaptCode': '단지코드',
                'kaptName': '단지명',
                'bjdCode': '법정동코드',
                'as1': '시도명',
                'as2': '시군구명',
                'as3': '읍면동명',
                'as4': '리/지번 주소',
                'kaptAddr': '지번주소',
                'kaptdaCnt': '세대수',
                'kaptDongCnt': '동수',
                'kaptTarea': '대지면적',
                'doroJuso': '도로명주소',
                'kaptUsedate': '사용승인일',
                'kaptTopFloor': '최고층',
                'subwayLine': '지하철 노선',
                'subwayStation': '지하철역',
            }

    columns_saved_dtypes = {
            "kaptCode": "string",
            "kaptName": "string",
            "bjdCode": "string",
            "as1": "string",
            "as2": "string",
            "as3": "string",
            "as4": "string",
            "kaptAddr": "string",
            "doroJuso": "string",
            "subwayLine": "string",
            "subwayStation": "string",
            # 숫자지만 결측 가능 → nullable 정수
            "kaptdaCnt": float,
            "kaptDongCnt": float,
            "kaptTarea": float,
            "kaptTopFloor": float,
            # 날짜는 문자열로 읽기(앞자리 0 보존)
            "kaptUsedate": "string",
        }

    columns_displayed = {
        'kaptName': '단지명',
        'kaptAddr': '지번주소',
        'doroJuso': '도로명주소',
        'kaptdaCnt': '세대수',
        'kaptDongCnt': '동수',
        'kaptUsedate': '사용승인일',
        'kaptTopFloor': '최고층',
        'subwayLine': '지하철 노선',
        'subwayStation': '지하철역',
    }

    sample = pd.read_csv(
        "apt_list_sample.csv",
        encoding="utf-8-sig",
        dtype = columns_saved_dtypes
    )

    sample = sample[list(columns_saved.keys())]

    # sample["kaptUsedate"] = pd.to_datetime(sample["kaptUsedate"].str.strip(), format="%Y%m%d", errors="coerce")

    columns = [{'data' : col , 'title' : col} for col in columns_displayed.keys() ]



    sending_data = {
        "columns" : columns,
        "data" : json.loads( sample.to_json(orient='records'))
    }

    

    return sending_data