import os
import re
from datetime import datetime

import streamlit as st
from google import genai

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:python|py)?\s*\n", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return cleaned.strip()


def get_api_key(sidebar_value: str) -> str:
    if sidebar_value.strip():
        return sidebar_value.strip()
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "").strip()


def generate_python_code(prompt: str, api_key: str, model_name: str) -> str:
    client = genai.Client(api_key=api_key.strip())
    response = client.models.generate_content(
        model=model_name,
        contents=(
            "你是一位 Python 工程師。請根據使用者需求輸出可直接執行的 Python 程式碼。"
            "只輸出程式碼本身，不要加 Markdown ``` 圍欄，也不要加額外解釋。\n"
            f"需求：{prompt.strip()}"
        ),
    )
    return strip_code_fences(response.text or "")


st.set_page_config(page_title="Python 程式碼產生器", layout="wide")
st.title("Python 程式碼產生器")

with st.sidebar:
    st.header("Gemini API 設定")
    default_key = ""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            default_key = str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    if not default_key:
        default_key = os.getenv("GEMINI_API_KEY", "").strip()

    api_key_input = st.text_input(
        "Gemini API Key",
        value=default_key,
        type="password",
        help="優先讀取 Secrets / 環境變數，也可在此手動覆蓋。",
    )
    model_name = st.selectbox(
        "模型",
        options=["gemini-3.5-flash-lite", "gemini-3.8-flash"],
        index=0,
    )

if "history" not in st.session_state:
    st.session_state.history = []

if "current_code" not in st.session_state:
    st.session_state.current_code = ""

if "current_prompt" not in st.session_state:
    st.session_state.current_prompt = ""

col_left, col_right = st.columns([1.2, 1])

with col_left:
    prompt = st.text_area(
        "貼上你的 Python 需求",
        value=st.session_state.current_prompt,
        height=160,
        placeholder="例如：寫一個讀取 CSV 並計算平均值的函式",
    )
    if st.button("生成 Python 程式碼", type="primary"):
        active_key = get_api_key(api_key_input)
        if not active_key:
            st.error("請先在雲端 Secrets 設定 GEMINI_API_KEY，或在左側輸入金鑰。")
        elif not prompt.strip():
            st.warning("請先輸入需求文字。")
        else:
            try:
                with st.spinner("正在呼叫 Gemini 生成程式碼..."):
                    code = generate_python_code(prompt, active_key, model_name)
                st.session_state.current_prompt = prompt.strip()
                st.session_state.current_code = code

                record = {
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "prompt": prompt.strip(),
                    "code": code,
                }
                st.session_state.history.insert(0, record)
            except Exception as exc:
                st.error(f"生成失敗：{exc}")

    if st.session_state.current_code:
        st.subheader("生成結果（含語法高亮與一鍵複製）")
        st.code(st.session_state.current_code, language="python")

        filename = st.text_input("匯出檔名", value="generated_script.py")
        safe_name = filename if filename.endswith(".py") else f"{filename}.py"
        st.download_button(
            label="匯出 .py 檔",
            data=st.session_state.current_code.encode("utf-8"),
            file_name=safe_name,
            mime="text/x-python",
        )

with col_right:
    st.subheader("本次工作階段紀錄")
    if st.button("清空紀錄"):
        st.session_state.history = []
        st.rerun()

    if not st.session_state.history:
        st.caption("目前還沒有紀錄（重新整理後會清空）。")
    else:
        for idx, item in enumerate(st.session_state.history):
            with st.expander(f"{item['time']}｜{item['prompt'][:28]}"):
                st.code(item["code"], language="python")
                if st.button("載入到編輯區", key=f"load_{idx}"):
                    st.session_state.current_prompt = item["prompt"]
                    st.session_state.current_code = item["code"]
                    st.rerun()
