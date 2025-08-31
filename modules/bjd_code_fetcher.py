import math
import os
import requests
import pandas as pd
from config import BASE_DIR
import json

class bjd_code_fetcher() :
    def __init__(self, existing_data = None, api_key = None) :

        self.data = existing_data
        self.api_key = api_key or os.getenv("API_KEY")
        if not self.api_key:
            raise ValueError("API_KEY가 설정되지 않았습니다.")
        
        self._dtype_map = {
            'level': 'Int64',        # nullable int
            '법정동명': 'string',
            '법정동코드': 'string',
            '시군구': 'string',
            '시도': 'string',
            '읍면동': 'string',
            '폐지여부': 'string',
            'sido_code': 'string',
            'sgg_code': 'string',
            'umd_code': 'string',
        }

        self.columns_name_mapping = {
                '법정동명' : 'bjd_name',
                '법정동코드' : 'bjd_code',
                '시군구' : 'sgg_name',
                '시도' : 'sido_name',
                '읍면동' : 'umd_name',
                '폐지여부' : 'cancelled',
            }
        
        

    # def get_existing_data(self) :
    # """TODO : 기존에 존재하는 데이터가 있으면은 새로운 데이터를 호출하지는 않음."""
    def set_existing_data(self, exisiting_data) :
        self.data = exisiting_data

    def _get_a_page(self, page = 1, per_page = 1) :
        """공공데이터 포털에서 하나의 페이지를 불러옵니다."""
        _url = "https://api.odcloud.kr/api/15123287/v1/uddi:a3a4ea9d-2e34-4e32-a092-ef8feb8d71f1"
        params = {
            'serviceKey': self.api_key,
            'page': page,
            'perPage': per_page,
            'returnType': 'JSON'
        }
        response = requests.get(_url, params=params) # 페치
        response.raise_for_status() # 수신상태 점검
        

        return response.json()
    
    def set_api_key(self) :
        self.api_key = os.getenv('API_KEY')

    def get_total_bjd(self, per_page = 10000) :
        """공공데이터 법정동코드 전체 데이터를 불러옵니다.
        2025.08.24기준 전체 데이터갯수 (total_count) 는 약 55,000개로 6번 정도의 루프를 수행해야 합니다."""

        # get total count and calculate iteration count
        # while 구문을 활용하여 더 sample fetching 을 제거할 수도 있지만, 일단 놔두겠습니다.
        sample = self._get_a_page()
        total_count = sample['totalCount']
        iter_count = math.ceil(total_count / per_page)

        datas = []
        for page in range(1, iter_count + 1)  :
            datas += self._get_a_page(page=page, per_page=per_page)['data']
        
        return datas

    def _set_level_by_code(self, row) : 
        """레벨을 구분합니다."""
        if row.astype(str)['법정동코드'][2:5] == '000' :
            return 1
        elif row.astype(str)['법정동코드'][5:] == '00000' :
            return 2
        else :
            return 3

    def _drop_useless_lv2(self, df) : 
        """단순히 법정동이름에서 띄워쓰기의 갯수로 레벨을 판단해서는 안됩니다. 
        일부의 경우에는 시도가 아니라 구단위가 레벨2에 와야하는 경우가 있습니다.
        기존 레벨 2로 지정된 것들 중에서, 동일한 sgg_code 가 레벨3에서 단 한번도 사용되지 않은 값들을 제거합니다."""
        # level 2 법정동코드 중에서,
        # level 3 찍힌 법정동코드가 인용하지 않는 level2 는 삭제해버린다.
        lv2_indexes = df[df['level'] == 2].index
        drop_idx = []
        for idx in lv2_indexes :
            bjd_code = df.at[idx, '법정동코드']
            cond1 = (df['level'] == 3)
            cond2 = (df['법정동코드'].astype(str).str[:5] == str(bjd_code)[:5])

            screening_result = len(df.loc[cond1, ['법정동코드']].loc[cond2])

            if screening_result == 0:

                drop_idx.append(idx)

        return df.drop(drop_idx, axis=0)


    def _split_name(self, row) :
        """나중에 서칭하기 쉽도록 법정동 이름을 쪼갭니다."""
        splits = row['법정동명'].split(' ')
        lv = row['level']
        
        # 순서 정렬을 위해서 일단 None 을 먼저 만든다.
        row['시도'] = None
        row['시군구'] = None
        row['읍면동'] = None

        if lv == 1:
            row['시도'] = splits[0]

        elif lv == 2:
            row['시도'] = splits[0]
            row['시군구'] = ' '.join(splits[1:])

        else : # level == 3
            row['시도'] = splits[0]
            row['시군구'] = ' '.join(splits[1:-1])
            row['읍면동'] = splits[-1]

        return row

    def _split_code(self, df) :
        """나중에 서칭하기 쉽도록 법정동 코드를 쪼갭니다."""
        df['sido_code'] = df.astype(str)['법정동코드'].str[:2]
        df['sgg_code'] = df.astype(str)['법정동코드'].str[:5]
        df['umd_code'] = df.astype(str)['법정동코드'].str[5:]
        return df
    
    def _rename_columns(self, df) :
        """한글명칭 칼럼명이 있어서 supabase에 잘 안 올라갈 수 있으니까 영어명칭으로 변경해줍니다.
        다른 함수들과의 충돌을 방지하기 위해서 항상 마지막으로 실행합니다."""
        df = df.rename(self.columns_name_mapping, axis=1)
        return df
    
    def _set_dtypes(self, df) :        
        """supabase에 넣고 꺼낼 때 오류를 방지하기 위해서 dtype을 설정합니다. 
        다른 함수들과의 충돌을 방지하기 위해서 항상 첫번째로 실행합니다.        
        """
        # TODO : (사실 첫 번째로 실행하는 게 맞는데, 첫 번재로 실행해야한다는게 뒤늦게 생각이 들어가지고.. 코드 수정하기가 귀찮아서 마지막에 실행되는 것 그대로 두었습니다.
        df = df.astype(self._dtype_map)
        return df

    def _postprocessing(self, df) :
        df = df[df['폐지여부'] == '존재'] # 폐지된 코드 데이터 제거하기
        df = df[df['법정동코드'].astype(str).str.endswith('00')]  # 00이 아닌 것으로 끝나는 친구들은 level3 단계를 초과한다. '면/리'단위 친구들이다.
        df['level'] = df.apply(self._set_level_by_code, axis=1) # 레벨 배정하기
        df = self._drop_useless_lv2(df) # 불필요 데이터 제거하기
        df = df.apply(self._split_name, axis=1) # 이름 쪼개기
        df = self._split_code(df) # 코드 쪼개기
        df = self._set_dtypes(df) # dtype 설정하기
        df = self._rename_columns(df) # 한글칼럼명 영어로 변경하기        
        return df
    
    def save(self, df) :
        df.to_csv(
        os.path.join(BASE_DIR,'datasets','bjd_code.csv'), 
        encoding='utf-8-sig',
        index=False
        )           

        self.set_existing_data(df)    

    
    def _search_with_one_code(self, search_bjd_code : str, db : pd.DataFrame)  -> pd.DataFrame :
            # search하는 데이터를 파아하기
            lv = None
            if search_bjd_code[2:5] == '000' :
                lv = 2
                target_digits = 2
                target_column = 'sgg_name'
                parent_region_name_column = 'sido_name'
            elif search_bjd_code[5:] == '00000' :
                lv = 3
                target_digits = 5
                target_column = 'umd_name'
                parent_region_name_column = 'sgg_name'
            else :
                return pd.DataFrame()
            

            con1 = (db['level'] == lv)
            con2 = (db['bjd_code'].str[:target_digits] == search_bjd_code[:target_digits])
            selected_data = db.loc[con1 & con2, ['bjd_code', target_column]]

            selected_data = selected_data.rename({target_column : 'name'}, axis=1)
            
            return selected_data
    
    def get_level1_datas(self) :
        import json
        condition = (self.data['level'] == 1)
        selected_datas = self.data.loc[condition, ['bjd_code', 'bjd_name']]
        selected_datas = selected_datas.rename({'bjd_name' : 'name'}, axis=1)
        json_selected_datas = selected_datas.to_json(
                    orient='records',    
                    force_ascii=False
                )

        _json_data = {
            '전국' : json.loads(json_selected_datas)
            }

        return _json_data
    
    def search_bjd_name(self, search_bjd_code : str) -> str :

        db = self.data.copy()

        condition = (db['bjd_code'] == search_bjd_code)
        selected_data = db.loc[condition, 'bjd_name']
        if not selected_data.empty :
            return selected_data.values[0]
        else :
            return None


    def search(self, search_bjd_codes : list)  -> dict :
        
        db = self.data

        # validation test
        if type(search_bjd_codes) == str :
            search_bjd_codes = [search_bjd_codes]
        
        for code in search_bjd_codes :
            if len(code) < 5 :
                print('[에러]법정동코드 자릿수가 부족합니다. 문제를 살펴보세요.')
                return {}

        selected_datas : list = {}

        for search_bjd_code in search_bjd_codes :      
            print('search_bjd_code', search_bjd_code)
            
            parent_region_name : str = self.search_bjd_name(search_bjd_code)
            selected_data : pd.DataFrame = self._search_with_one_code(search_bjd_code, db)
            selected_datas[parent_region_name] = json.loads(selected_data.to_json(
                                        orient='records',    
                                        force_ascii=False))
                  
        
        
        # selected_datas = pd.concat(selected_datas)
        # json_selected_datas = selected_datas.to_json(
        #     orient='records',    
        #     force_ascii=False
        # )

        print({
            'data' : selected_datas 
            })
        return {
            'data' : selected_datas 
            }
        


    # target = search_bjd_codes[0]
    # d1 = search(target, db)
    # d1

