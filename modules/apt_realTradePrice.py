import os
import requests
import pandas as pd
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import time
import json
from tqdm import tqdm
from collections import defaultdict

from module.utils import Util
util = Util()

# .env 파일에서 API_KEY 불러오기

PROGRESS_FILE = "fetch_progress.json"

class RealTradeFetcher:
    def __init__(self, 
                 service_key: str,
                 api_url = "http://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"):
        self.service_key = service_key
        self.api_url = api_url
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



    # xml 파일 parsing
    def _extract_total_count(self, xml_text):
        root = ET.fromstring(xml_text)
        tag = root.find('.//totalCount')
        return int(tag.text) if tag is not None else 0

    def _parse_xml_to_df(self, xml_text):
        root = ET.fromstring(xml_text)
        rows = [{child.tag: child.text for child in item} for item in root.findall('.//item')]
        return pd.DataFrame(rows)

    # progress 관리
    def _save_progress(self, yyyymm, lawd_cd):
        with open(PROGRESS_FILE, "w") as f:
            json.dump({"yyyymm": yyyymm, "lawd_cd": lawd_cd}, f)

    def _load_progress(self):
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, "r") as f:
                return json.load(f)
        return None
    
    # FETCHING 을 위해 필요한 
    def _make_payload(self, lawd_cd, deal_ymd, page_no=1, num_of_rows=1000):
        return {"serviceKey": self.service_key, "LAWD_CD": lawd_cd, "DEAL_YMD": deal_ymd, "pageNo": str(page_no), "numOfRows": str(num_of_rows)}

    def _generate_month_range(self, start, end):
        start_date = datetime.strptime(start, "%Y%m")
        end_date = datetime.strptime(end, "%Y%m")
        result = []
        while start_date <= end_date:
            result.append(start_date.strftime("%Y%m"))
            start_date = (start_date.replace(day=1) + timedelta(days=32)).replace(day=1)
        return result

    # fetching
    def _fetch_response(self, 
                        payload,
                        MAX_RETRIES = 3,
                        RETRY_DELAY = 2  ):
        # 헤더설정
        headers = {"User-Agent": "Mozilla/5.0"}
        
        # fetch
        for attempt in range(MAX_RETRIES):
            try:
                res = requests.get(self.api_url, params=payload, headers=headers)
                res.raise_for_status()
                return res.text
            except Exception as e:
                print(f"⚠️ 요청 실패 (재시도 {attempt + 1}/{MAX_RETRIES}): {e}")
                time.sleep(RETRY_DELAY)
        raise RuntimeError("❌ 최대 재시도 횟수 초과")

    def fetch_by_month(self, yyyymm: str, lawd_cd: str) -> pd.DataFrame:
        df_all = pd.DataFrame()
        page_no = 1
        while True:
            print(f"📄 {yyyymm} {lawd_cd} 페이지 {page_no} 요청 중...")
            payload = self._make_payload(lawd_cd, yyyymm, page_no)
            xml_text = self._fetch_response(payload)
            page_df = self._parse_xml_to_df(xml_text)
            df_all = pd.concat([df_all, page_df], ignore_index=True)
            total_count = self._extract_total_count(xml_text)
            if page_no * 1000 >= total_count:
                break
            page_no += 1
        return df_all
    
    def _fetch_multi_dates(self, lawd_cd: str, months: list) -> tuple[pd.DataFrame, list]:
        df_all = pd.DataFrame()
        failed = []
        print(f"📆 {lawd_cd} 수집 중")
        # for yyyymm in tqdm(months, desc=f"📆 {lawd_cd} 수집 중", leave=False):
        for yyyymm in months :
            
            try:
                retries = 3
                for attempt in range(retries):
                    try:
                        df = self.fetch_by_month(yyyymm, lawd_cd)
                        break
                    except Exception as e:
                        if attempt < retries - 1:
                            print(f"⚠️ 요청 실패({attempt+1}/{retries}) - {lawd_cd} {yyyymm}, 3초 후 재시도...")
                            time.sleep(3)
                        else:
                            raise e

                print(f"✅ {yyyymm} | {lawd_cd} 건수: {len(df)}")
                df_all = pd.concat([df_all, df], ignore_index=True)

            except Exception as e:
                print(f"❌ 오류 발생: {e} | 실패한 항목: {lawd_cd}, {yyyymm}")
                failed.append(yyyymm)

        return df_all, failed

    def _postprocess_df(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df

        df = util.camel_to_snake_columns(df)
        df['deal_amount'] = df['deal_amount'].apply(lambda x: x.replace(',', '')).astype(int)
        df['bjd_cd'] = df['sgg_cd'].astype(str) + df['umd_cd'].astype(str)
        df['rgst_date'] = pd.to_datetime(df['rgst_date'], errors='coerce').dt.strftime('%Y-%m-%d')
        df['deal_date'] = pd.to_datetime(
            df[['deal_year', 'deal_month', 'deal_day']].astype(str).agg('-'.join, axis=1),
            format='%Y-%m-%d', errors='coerce').dt.strftime('%Y-%m-%d')
        return df


    def fetch_multi_region(self, start_yyyymm: str, end_yyyymm: str, lawd_cd_list: list, self_retry: bool = True) -> tuple[pd.DataFrame, dict]:
        all_df = pd.DataFrame()
        failed_logs = defaultdict(list)
        months = self._generate_month_range(start_yyyymm, end_yyyymm)

        # 1차 수집
        for lawd_cd in tqdm(lawd_cd_list, desc="📍 지역 단위 진행 중", leave=False):
            df, failed = self._fetch_multi_dates(lawd_cd, months)
            all_df = pd.concat([all_df, df], ignore_index=True)
            if failed:
                failed_logs[lawd_cd].extend(failed)

        # 후처리
        all_df = self._postprocess_df(all_df)

        # 재시도 로직
        if self_retry:
            retry_round = 1
            while any(failed_logs.values()):  # 실패한 항목이 남아있는 동안
                print(f"\n🔁 재시도 라운드 {retry_round} 시작")
                retry_df, failed_logs = self._fetch_retry_failed(failed_logs)
                all_df = pd.concat([all_df, retry_df], ignore_index=True)
                retry_round += 1

        return all_df, dict(failed_logs)

    
    def _fetch_retry_failed(self, failed_logs: dict) -> tuple[pd.DataFrame, dict]:
        df_retry_all = pd.DataFrame()
        new_failed_logs = defaultdict(list)

        for lawd_cd, months in tqdm(failed_logs.items(), desc="🔁 지역 단위 재시도", leave=False):
            df, failed = self._fetch_multi_dates(lawd_cd, months)
            df_retry_all = pd.concat([df_retry_all, df], ignore_index=True)
            if failed:
                new_failed_logs[lawd_cd].extend(failed)

        return df_retry_all, new_failed_logs






# TODO : XML 파일 -> JSON 변경 관리
# 혹시 xml로 수신한 res를 json 형태로 실거래가를 관리하고 싶다면 아래 코드를 참고하세요.

# from module.real_trade_price import RealTradeFetcher
# rtf = RealTradeFetcher(API_KEY)
# payload = rtf._make_payload(11110, 202505, 1)
# xml = rtf._fetch_response(payload=payload)

# import xmltodict
# dict_file = xmltodict.parse(xml)
# dict_file['response']['body']['items']['item'][0]

# TODO : progress file 관련한 내용 전면 삭제

# TODO : UTIL 함수에 대한 의존성 삭제하기

# TODO : Response 에 대해서 가공하는 부분은 따로 함수 빼기.

# TODO : Generate Month range 함수는 rent.py 와 완전히 동일 -> util 로 뺄 수 없을까. (폴더 관리를 어떻게 하는지..)

