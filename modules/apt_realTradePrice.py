import os
import requests
import pandas as pd
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import time
import json
from tqdm import tqdm
from collections import defaultdict
import dotenv
import xmltodict


dotenv.load_dotenv()
service_key = os.getenv('API_KEY')


class RealTradePriceFetcher :
    def __init__(self, 
                 service_key: str,
                 base_url = "http://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"):
        
        self.service_key = service_key
        self.base_url = base_url
        self.success_table = pd.DataFrame()
        self.base_dir = os.path.join('datasets', 'realTradePrice')
        self.result_field_map = {
            "sgg_cd": "법정동시군구코드", "umd_cd": "법정동읍면동코드",
            "landcd": "법정동지번코드", "bonbun": "법정동본번코드",
            "bubun": "법정동부번코드", "roadnm": "도로명",
            "roadnmsgg_cd": "도로명시군구코드", "roadnmcd": "도로명코드",
            "roadnmseq": "도로명일련번호코드", "roadnmbcd": "도로명지상지하코드",
            "roadnmbonbun": "도로명건물본번호코드", "roadnmbubun": "도로명건물부번호코드",
            "umdnm": "법정동", "aptname": "아파트", "aptNm": "단지명",
            "jibun": "지번", "excluusear": "전용면적", "excluUseAr": "전용면적",
            "resultCode": "결과코드", "resultMsg": "결과메세지",
            "numOfRows": "한 페이지 결과 수", "pageNo": "페이지 번호", "totalCount": "전체 결과 수",
            "dealYear": "계약년도", "dealMonth": "계약월", "dealDay": "계약일",
            "dealAmount": "거래금액", "floor": "층", "buildYear": "건축년도",
            "aptSeq": "단지 일련번호", "cdealType": "해제여부", "cdealDay": "해제사유발생일",
            "dealingGbn": "거래유형", "estateAgentSggNm": "중개사소재지",
            "rgstDate": "등기일자", "aptDong": "아파트 동명",
            "slerGbn": "매도자", "buyerGbn": "매수자",
            "landLeaseholdGbn": "토지임대부 아파트 여부"
        }

    
    def _generate_month_range(self, start, end):
        """
        start와 end를 넣으면은 조회할 달(월)들을 반환합니다.
        """
        start_date = datetime.strptime(start, "%Y%m")
        end_date = datetime.strptime(end, "%Y%m")
        result = []
        while start_date <= end_date:
            result.append(start_date.strftime("%Y%m"))
            start_date = (start_date.replace(day=1) + timedelta(days=32)).replace(day=1)
        return result
    
    def _make_payload(self, sgg_code, deal_ymd, page_no=1, num_of_rows=1000):
        return {
            "serviceKey": self.service_key, 
            "LAWD_CD": sgg_code, 
            "DEAL_YMD": deal_ymd, 
            "pageNo": str(page_no), 
            "numOfRows": str(num_of_rows)}
    
    # 유틸: 리스트 보장
    def _as_list(self, x):
        if x is None: return []
        return x if isinstance(x, list) else [x]

    
    # 단일 code, 단일 날짜(페이지네이션 완전 수집)
    def _fetch_single_code_single_date(self, sgg_code, yyyymm, num_of_rows=1000):
        page = 1
        out = []
        try:
            while True:
                payload = self._make_payload(
                    sgg_code=sgg_code, deal_ymd=yyyymm,
                    page_no=page, num_of_rows=num_of_rows
                )
                res = requests.get(self.base_url, params=payload, timeout=15)
                d = xmltodict.parse(res.text)

                body = d.get('response', {}).get('body', {})
                total_count = int(body.get('totalCount', 0) or 0)

                if total_count <= 0:
                    self._check_fetch_success_or_not(True, sgg_code, yyyymm)
                    return []

                item = body.get('items', {}).get('item')
                rows = self._as_list(item)
                if rows:
                    out.extend(rows)

                # 종료 조건: 전량 수집되었거나, 이번 페이지가 꽉 차지 않음
                if (not rows or len(rows) < num_of_rows):
                    break

                page += 1

            self._check_fetch_success_or_not(True, sgg_code, yyyymm)
            return out

        except Exception:
            self._check_fetch_success_or_not(False, sgg_code, yyyymm)
            return []


    
    # fetch : 단일 code, 복수 날짜
    def _fetch_single_code_multi_date(self, sgg_code, start, end,) :
        yyyymms = self._generate_month_range(start, end)
        results = []
        for yyyymm in yyyymms :
            results.extend(self._fetch_single_code_single_date(sgg_code, yyyymm))
        return results
    
    # fetch : 복수 code, 복수 날짜
    def _fetch_multi_code_multi_date(self, sgg_codes, start, end) -> list : 
        """
        구성 : 제너레이터
        기능 : fetch (복수 code, 복수 날짜)
        사용법 : 
        result = api._fetch_multi_code_multi_date(sample_sgg_code, sample_start, sample_end,)
        data = next(result))
        """
        if not isinstance(sgg_codes, list):
            raise ValueError("only list dtype is available.")        
        
        for sgg_code in sgg_codes:
            yield self._fetch_single_code_multi_date(sgg_code, start, end)

    def _processing(self, data) :

        return
    
    def _check_fetch_success_or_not(self, isSuccess, sgg_code, yyyymm) :
        self.success_table.at[sgg_code, yyyymm] = isSuccess
        self.success_table = self.success_table.copy()  # 메모리 블록 정리
        self.success_table.to_csv('checker.csv', encoding='utf-8-sig', index='ignore')


    def fetch(self, sgg_codes, start, end, save=True):
        def _save_list2Json(data: list, sgg_code, start, end):
            dir_ = os.path.join('datasets', 'realTradePrice')
            os.makedirs(dir_, exist_ok=True)
            path = os.path.join(dir_, f"{sgg_code}_{start}_{end}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)

        for sgg in tqdm(sgg_codes, total=len(sgg_codes), desc="📍 sgg 처리", dynamic_ncols=True):
            try:
                data = self._fetch_single_code_multi_date(sgg, start, end)
                if save:
                    _save_list2Json(data, sgg, start, end)
            except Exception as e:
                tqdm.write(f"[ERROR] {sgg}: {e}")

# 꼭 들어가야 하는 내용 : 1) 역대최고가 2) 해당월 avg, max, min, vol 3) recovery

  