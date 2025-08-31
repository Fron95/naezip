# module/supabase_client.py
from __future__ import annotations
from typing import Optional, Any, Dict, List, Iterable
from pathlib import Path
import os
import numpy as np
import pandas as pd
from supabase import create_client, Client

class SupabaseService:
    def __init__(self, url: Optional[str] = None, key: Optional[str] = None, auto_env: bool = True):
        # 환경변수/ .env 로드
        supabase_url, supabase_key = url, key
        if auto_env and (not supabase_url or not supabase_key):
            try:
                from dotenv import load_dotenv
                load_dotenv()
            except Exception:
                pass
            supabase_url = supabase_url or os.getenv("SUPABASE_URL")
            supabase_key = supabase_key or os.getenv("SUPABASE_KEY")
        if not supabase_url or not supabase_key:
            raise ValueError("SUPABASE_URL / SUPABASE_KEY 미설정")
        self.client: Client = create_client(supabase_url, supabase_key)

    # ---------- utils ----------
    @staticmethod
    def _clean_df(df: pd.DataFrame) -> pd.DataFrame:
        return df.replace({np.nan: None, np.inf: None, -np.inf: None})

    @staticmethod
    def _chunks(items: List[Dict[str, Any]], n: int) -> Iterable[List[Dict[str, Any]]]:
        for i in range(0, len(items), n):
            yield items[i : i + n]

    # ---------- upsert (행 단위: 리스트/집계 반환) ----------
    def upsert_rowwise(self, table: str, df: pd.DataFrame) -> Dict[str, Any]:
        """
        각 행을 개별 upsert. 네트워크 호출이 많아 느리지만, 실패 행을 정확히 수집 가능.
        반환: {"total", "ok", "fail": [{"index","error"}], "responses":[...]}
        """
        if df is None or df.empty:
            return {"total": 0, "ok": 0, "fail": [], "responses": []}

        df = self._clean_df(df)
        total = len(df)
        ok = 0
        fail: List[Dict[str, Any]] = []
        responses: List[Any] = []

        for i, row in df.iterrows():
            try:
                resp = self.client.table(table).upsert(row.to_dict()).execute()
                responses.append(resp)
                ok += 1
            except Exception as e:
                fail.append({"index": int(i), "error": str(e)})

        return {"total": total, "ok": ok, "fail": fail, "responses": responses}

    # ---------- upsert (배치: 리스트/집계 반환) ----------
    def upsert_bulk(
        self,
        table: str,
        df: pd.DataFrame,
        on_conflict: Optional[str] = None,
        chunk_size: int = 1000,
    ) -> Dict[str, Any]:
        """
        여러 행을 배치로 upsert. 빠름. 배치 단위 성공/실패를 집계.
        반환: {"total_rows","ok_rows","total_batches","ok_batches","fail_batches":[{batch,size,error}], "responses":[...]}
        """
        if df is None or df.empty:
            return {
                "total_rows": 0,
                "ok_rows": 0,
                "total_batches": 0,
                "ok_batches": 0,
                "fail_batches": [],
                "responses": [],
            }

        records = self._clean_df(df).to_dict(orient="records")
        total_rows = len(records)
        responses: List[Any] = []
        fail_batches: List[Dict[str, Any]] = []
        ok_rows = 0
        ok_batches = 0
        total_batches = 0

        for total_batches, batch in enumerate(self._chunks(records, chunk_size), start=1):
            try:
                q = self.client.table(table).upsert(batch)
                if on_conflict:
                    try:
                        q = q.on_conflict(on_conflict)
                    except Exception:
                        # 클라이언트 버전에 따라 on_conflict 미지원일 수 있음
                        pass
                resp = q.execute()
                responses.append(resp)
                ok_rows += len(batch)
                ok_batches += 1
            except Exception as e:
                fail_batches.append({"batch": total_batches, "size": len(batch), "error": str(e)})

        return {
            "total_rows": total_rows,
            "ok_rows": ok_rows,
            "total_batches": total_batches,
            "ok_batches": ok_batches,
            "fail_batches": fail_batches,
            "responses": responses,
        }

    # ---------- read ----------
    def load_all(self, table: str, page_size: int = 1000, columns: str = "*") -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        start = 0
        while True:
            resp = self.client.table(table).select(columns).range(start, start + page_size - 1).execute()
            batch = resp.data or []
            if not batch:
                break
            rows.extend(batch)
            start += page_size
        return pd.DataFrame(rows)

    # # ---------- optional helpers ----------
    # def save_csv(self, df: pd.DataFrame, path: str | Path, encoding: str = "utf-8-sig"):
    #     path = Path(path)
    #     path.parent.mkdir(parents=True, exist_ok=True)
    #     df.to_csv(path, index=False, encoding=encoding)

    # def read_csv(self, path: str | Path, dtype: Dict[str, Any] | None = None) -> pd.DataFrame:
    #     return pd.read_csv(path, dtype=dtype)
