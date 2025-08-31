
# https://www.data.go.kr/data/15058453/openapi.do#/

# apt_list.py
# 아파트 단지 목록 수집기

import requests
import pandas as pd
import json
from tqdm import tqdm
import time



class AptListFetcher:
    """이 클래스에는 2가지 api 호출 기능이 포함되어 있습니다.
    1. 공동주택단지목록조회 : 단순히 전국의 공동주택 단지 목록을 조회합니다.
    2. 공동주택 기본정봄 목록조회 : 공동주택의 기본적인 정보를 수집합니다.
    
    1 번의 경우, 그냥 호출만 하면은 리스트 전체가 불러와지고
    2 번의 경우, 개별 kaptCode로 호출을 해야하기 때문에, 1번을 선행하고 나서 2번을 수행해야 합니다.

    self.fetch_all() 으로 모든 아파트 리스트를 조회합니다.
    self.supplement_apt_details() 으로 상세정보를 조회할 수 있습니다.

    이 클래스에는 실패시 몇 차례 재시도하는 코드도 포함되어 있습니다.
    
    아파트는 자주 지어지는 것은 아닌 관계로, 이 클래스는 자주 호출할 것이 아님을 염두에 두어, 코드가 다소 불완전 할 수 있습니다.
    """
    def __init__(self, service_key = None):
        self.service_key = service_key
        self.base_url = "http://apis.data.go.kr/1613000/AptListService3/getTotalAptList3"
        self.headers = {
            "accept": "*/*",
            "User-Agent": "Mozilla/5.0"
        }
        self.num_of_rows = 1000
        self.columns_supplemented = {
            "kaptCode": "단지코드",
            "kaptName_x": "단지명 (원본)",
            "bjdCode_x": "법정동코드 (원본)",
            "as1": "시도명",
            "as2": "시군구명",
            "as3": "읍면동명",
            "as4": "리/지번 주소",
            "kaptName_y": "단지명",
            "kaptAddr": "지번주소",
            "codeSaleNm": "분양구분",
            "codeHeatNm": "난방방식",
            "kaptTarea": "대지면적",
            "kaptDongCnt": "동수",
            "kaptdaCnt": "세대수",
            "kaptBcompany": "시공사",
            "kaptAcompany": "건축사",
            "kaptTel": "전화번호",
            "kaptUrl": "홈페이지",
            "codeAptNm": "건물유형",
            "doroJuso": "도로명주소",
            "codeMgrNm": "관리방식",
            "codeHallNm": "복도유형",
            "kaptUsedate": "사용승인일",
            "kaptFax": "팩스번호",
            "hoCnt": "총호수",
            "kaptMarea": "연면적",
            "kaptMparea60": "60㎡ 이하 세대수",
            "kaptMparea85": "85㎡ 이하 세대수",
            "kaptMparea135": "135㎡ 이하 세대수",
            "kaptMparea136": "135㎡ 초과 세대수",
            "privArea": "전용면적합계",
            "bjdCode_y": "법정동코드",
            "kaptTopFloor": "최고층",
            "ktownFlrNo": "지상층수",
            "kaptBaseFloor": "지하층수",
            "kaptdEcntp": "전기방식 구분코드",
            "zipcode": "우편번호",
            "codeMgr": "관리방식 코드",
            "kaptMgrCnt": "관리인원 수",
            "kaptCcompany": "관리업체",
            "codeSec": "보안방식",
            "kaptdScnt": "경비원 수",
            "kaptdSecCom": "보안업체명",
            "codeClean": "청소방식",
            "kaptdClcnt": "청소원 수",
            "codeGarbage": "음식물 처리방식",
            "codeDisinf": "방역방식",
            "kaptdDcnt": "방역 인원수",
            "disposalType": "폐기물처리 방식",
            "codeStr": "구조형식",
            "kaptdEcapa": "정격용량",
            "codeEcon": "계약형태",
            "codeEmgr": "전기관리자 형태",
            "codeFalarm": "화재경보",
            "codeWsupply": "급수방식",
            "codeElev": "승강기 관리방식",
            "kaptdEcnt": "승강기 수",
            "kaptdPcnt": "주차면수(지상)",
            "kaptdPcntu": "주차면수(지하)",
            "codeNet": "통신망 구축여부",
            "kaptdCccnt": "CCTV 대수",
            "welfareFacility": "복지시설",
            "kaptdWtimebus": "버스 접근시간",
            "subwayLine": "지하철 노선",
            "subwayStation": "지하철역",
            "kaptdWtimesub": "지하철 접근시간",
            "convenientFacility": "편의시설",
            "educationFacility": "교육시설",
            "groundElChargerCnt": "지상 전기차충전기",
            "undergroundElChargerCnt": "지하 전기차충전기",
        }

        self.columns_saved = {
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

        self.columns_saved_dtypes = {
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
                "kaptdaCnt": "float64",
                "kaptDongCnt": "float64",
                "kaptTarea": "float64",
                "kaptTopFloor": "float64",
                # 날짜는 문자열로 읽기(앞자리 0 보존)
                "kaptUsedate": "string",
            }

        self.columns_displayed = {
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

    def _fetch_page(self, page_no: int) -> dict:
        params = {
            "serviceKey": self.service_key,
            "pageNo": page_no,
            "numOfRows": self.num_of_rows
        }
        response = requests.get(self.base_url, headers=self.headers, params=params)
        response.raise_for_status()
        # print(response.text)
        return response.json()


    def fetch_all(self) -> pd.DataFrame:
        all_items = []
        page_no = 1
        max_retries = 3
        delay = 2  # 초 단위 대기

        while True:
            success = False
            for attempt in range(1, max_retries + 1):
                try:
                    json_data = self._fetch_page(page_no)
                    body = json_data.get("response", {}).get("body", {})
                    items = body.get("items", [])
                    total_count = int(body.get("totalCount", 0))

                    if not items:
                        print(f"📭 빈 페이지: {page_no}")
                        success = True  # 빈 페이지도 수신은 된 것
                        break

                    all_items.extend(items)
                    print(f"✅ 수집 완료: 페이지 {page_no}, 누적 {len(all_items)} / {total_count}")
                    success = True
                    break

                except Exception as e:
                    print(f"⚠️ 오류 발생 (페이지 {page_no}, 시도 {attempt}): {e}")
                    time.sleep(delay)

            if not success:
                print(f"🚫 페이지 {page_no} 수집 실패. 다음 페이지로 넘어갑니다.")
                page_no += 1
                continue

            if len(all_items) >= total_count:
                break

            page_no += 1

        df = pd.DataFrame(all_items, dtype=str)

        return df


    def _safe_get_json(self, url, params, headers):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=5)
            response.raise_for_status()
            data = json.loads(response.text)

            # 응답 코드 확인
            if data.get("response", {}).get("header", {}).get("resultCode") != "00":
                print(f"❌ API 응답 실패: {data['response']['header']}")
                return None

            # item 유무 확인
            item = data.get("response", {}).get("body", {}).get("item")
            if not item:
                print("📭 데이터 없음")
                return None

            return item

        except requests.exceptions.RequestException as e:
            print(f"🚫 요청 실패: {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"🚫 JSON 파싱 실패: {e}")
            return None
        except Exception as e:
            print(f"⚠️ 예외 발생: {e}")
            return None


    def _fetch_apt_bass_info(self, kapt_code):
        url = "http://apis.data.go.kr/1613000/AptBasisInfoServiceV3/getAphusBassInfoV3"
        params = {
            "serviceKey": "O+z++/7WsTlgQHwrTdX0rFnzvpSMUJqU4oztN9kqransZtmk1jI94+y6Ja3YwFTeZIJsAlhE5/QVtXimSDpjmw==",
            "kaptCode": kapt_code
        }
        headers = { "accept": "*/*" }
        return self._safe_get_json(url, params, headers)


    def _fetch_apt_detail_info(self, kapt_code):
        url = "http://apis.data.go.kr/1613000/AptBasisInfoServiceV3/getAphusDtlInfoV3"
        params = {
            "serviceKey": "O+z++/7WsTlgQHwrTdX0rFnzvpSMUJqU4oztN9kqransZtmk1jI94+y6Ja3YwFTeZIJsAlhE5/QVtXimSDpjmw==",
            "kaptCode": kapt_code
        }
        headers = { "accept": "*/*" }
        return self._safe_get_json(url, params, headers)


    def _fetch_apt_info_all(self, kapt_code):
        bass = self._fetch_apt_bass_info(kapt_code)
        detail = self._fetch_apt_detail_info(kapt_code)

        if not bass and not detail:
            print(f"❌ {kapt_code} : 기본정보/상세정보 모두 없음")
            return None
        elif bass and detail:
            return {**bass, **detail}
        elif bass:
            print(f"⚠️ {kapt_code} : 상세정보 누락")
            return bass
        else:
            print(f"⚠️ {kapt_code} : 기본정보 누락")
            return detail
        
    

    def _generator(self, function, data, batch_size=10, desc="📦 상세정보 수집"):
        batch = []
        pbar = tqdm(total=len(data), desc=desc, unit="건")

        for code in data:
            try:
                result = function(code)
                if result:
                    result['kaptCode'] = str(code)
                    batch.append(result)
            except Exception as e:
                tqdm.write(f"⚠️ {code} 오류: {e}")
            finally:
                pbar.update(1)

            if len(batch) >= batch_size:
                yield batch
                batch = []

        if batch:
            yield batch
        pbar.close()


    def supplement_apt_details(self, df_apts, batch_size=10):
        # 코드 목록 준비
        codes = df_apts['kaptCode'].dropna().astype(str).unique().tolist()

        # in-place 업데이트를 위한 인덱스 세팅
        df_apts['kaptCode'] = df_apts['kaptCode'].astype(str)
        df_apts.set_index('kaptCode', inplace=True)

        for batch in self._generator(self._fetch_apt_info_all, codes, batch_size):
            df_b = pd.DataFrame(batch)
            if df_b.empty:
                continue
            df_b.set_index('kaptCode', inplace=True)

            # 새 컬럼 자동 확장
            for c in df_b.columns:
                if c not in df_apts.columns:
                    df_apts[c] = pd.NA

            # 최신값으로 갱신(비-NaN만 덮어씀)
            df_apts.update(df_b)

        df_apts.reset_index(inplace=True)
        return df_apts


    def _fullfill_omitted_value(self, df_apts):
        """상세 정보 누락된 항목에 대해 재시도 수집"""
        df_result = df_apts.copy()

        # 누락된 정보만 필터링 (예시: kaptName이 없는 경우)
        retry_targets = df_result[df_result['kaptAddr'].isna()]['kaptCode'].unique()

        if len(retry_targets) == 0:
            print("✅ 모든 아파트 정보가 이미 완전합니다.")
            return df_result

        print(f"🔁 {len(retry_targets)}건 재시도 진행 중...")
        for kapt_code in tqdm(retry_targets, desc="♻️ 누락 정보 재요청"):
            data = self._fetch_apt_info_all(kapt_code)
            if data:
                for key, value in data.items():
                    df_result.loc[df_result['kaptCode'] == kapt_code, key] = value

        return df_result






        
