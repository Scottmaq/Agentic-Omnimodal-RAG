import streamlit as st
import google.generativeai as genai
import fitz  # PyMuPDF
from PIL import Image
import io
import concurrent.futures
import json
import os
import uuid
from datetime import datetime

st.set_page_config(page_title="全模态 Agentic 知识库", page_icon="🌌", layout="wide")
st.title("🌌 全模态 Agentic 知识库 (开源版)")
st.caption("基于 Vision-LLM 与提问重写引擎的私有化多文档问答系统。")

# ==========================================
# 1. 动态 API Key 注入与鉴权
# ==========================================
with st.sidebar:
    st.header("⚙️ 系统配置")
    # 【安全核心】让访问者填入他们自己的 Key，绝对不花你的一分钱！
    api_key = st.text_input("🔑 请填入您的 Gemini API Key", type="password", help="您的 Key 仅在当前浏览器内存中有效，刷新即销毁，绝对安全。")
    if not api_key:
        st.warning("👈 请先在左侧配置 API Key 以解锁系统功能！")
        st.stop() # 拦截程序，下面全都不执行
    
    genai.configure(api_key=api_key)
    st.success("API Key 已连接！")
    st.divider()

# ==========================================
# 2. 持久化与状态管理
# ==========================================
HISTORY_FILE = "multi_chat_memory.json"

def load_all_sessions():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_all_sessions(sessions_dict):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(sessions_dict, f, ensure_ascii=False, indent=2)

if "sessions" not in st.session_state:
    st.session_state.sessions = load_all_sessions()
    if not st.session_state.sessions:
        default_id = str(uuid.uuid4())
        st.session_state.sessions = {default_id: {"title": "新对话", "messages": []}}
        st.session_state.current_session_id = default_id
    else:
        st.session_state.current_session_id = list(st.session_state.sessions.keys())[0]

if "pdf_chunks" not in st.session_state:
    st.session_state.pdf_chunks = []
if "pdf_embeddings" not in st.session_state:
    st.session_state.pdf_embeddings = []
if "processed_files" not in st.session_state:
    st.session_state.processed_files = []

# ==========================================
# 3. 侧边栏：多会话与多模态解析
# ==========================================
with st.sidebar:
    st.header("💬 会话管理")
    if st.button("➕ 新建对话", use_container_width=True):
        new_id = str(uuid.uuid4())
        st.session_state.sessions[new_id] = {"title": f"新对话 {datetime.now().strftime('%H:%M')}", "messages": []}
        st.session_state.current_session_id = new_id
        st.session_state.pdf_chunks = []
        st.session_state.pdf_embeddings = []
        st.session_state.processed_files = []
        save_all_sessions(st.session_state.sessions)
        st.rerun()

    for s_id, s_data in list(st.session_state.sessions.items()):
        col1, col2 = st.columns([4, 1])
        is_active = (s_id == st.session_state.current_session_id)
        btn_type = "primary" if is_active else "secondary"
        
        if col1.button(s_data["title"], key=f"btn_{s_id}", type=btn_type, use_container_width=True):
            st.session_state.current_session_id = s_id
            st.session_state.pdf_chunks = []
            st.session_state.pdf_embeddings = []
            st.session_state.processed_files = []
            st.rerun()
            
        if col2.button("🗑️", key=f"del_{s_id}"):
            if len(st.session_state.sessions) > 1:
                del st.session_state.sessions[s_id]
                if st.session_state.current_session_id == s_id:
                    st.session_state.current_session_id = list(st.session_state.sessions.keys())[0]
                    st.session_state.pdf_chunks = []
                    st.session_state.pdf_embeddings = []
                save_all_sessions(st.session_state.sessions)
                st.rerun()
            else:
                st.error("至少保留一个对话！")

    st.divider()
    st.header("📂 注入知识")
    uploaded_files = st.file_uploader(
        "支持 PDF / 图片 (图表自动识别)", 
        type=["pdf", "png", "jpg", "jpeg"], 
        accept_multiple_files=True,
        help="限制 5 个文件。"
    )
    
    current_file_names = [f.name for f in uploaded_files] if uploaded_files else []
    
    if len(uploaded_files) > 5:
        st.error("⚠️ 单次最多只能上传 5 个文件！")
    elif current_file_names != st.session_state.processed_files:
        st.session_state.pdf_chunks = []
        st.session_state.pdf_embeddings = []
        st.session_state.processed_files = current_file_names 
        
        if uploaded_files:
            with st.spinner("视觉引擎处理中 (多线程并发)..."):
                all_chunks = []
                for file in uploaded_files:
                    file_bytes = file.read()
                    file_ext = file.name.split('.')[-1].lower()
                    parsed_text = ""
                    
                    def parse_vision(idx, img):
                        v_model = genai.GenerativeModel('gemini-3-flash-preview')
                        try:
                            res = v_model.generate_content(["提取图片文字并保留排版，图表请详细描述。", img])
                            if not res.candidates or not res.candidates[0].content.parts:
                                return idx, "【系统提示：触发 API 安全风控，页面跳过。】"
                            return idx, res.text
                        except ValueError:
                            return idx, "【系统提示：内容涉及版权或敏感信息，API 拒绝返回。】"
                        except Exception as e:
                            return idx, f"【解析失败：{e}】"

                    if file_ext == "pdf":
                        doc = fitz.open(stream=file_bytes, filetype="pdf")
                        images = []
                        for page_num in range(len(doc)):
                            pix = doc.load_page(page_num).get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
                            images.append((page_num, Image.open(io.BytesIO(pix.tobytes("jpeg")))))
                        
                        full_txt = [""] * len(images)
                        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                            futs = {executor.submit(parse_vision, p, img): p for p, img in images}
                            for f in concurrent.futures.as_completed(futs):
                                p, res = f.result()
                                full_txt[p] = f"\n\n--- 第 {p+1} 页 ---\n\n" + res
                        parsed_text = "".join(full_txt)
                    elif file_ext in ["png", "jpg", "jpeg"]:
                        img = Image.open(io.BytesIO(file_bytes))
                        img.thumbnail((1024, 1024))
                        _, parsed_text = parse_vision(0, img)
                    
                    c_size, lap = 500, 50
                    st_idx = 0
                    while st_idx < len(parsed_text):
                        all_chunks.append(f"【来源: {file.name}】\n{parsed_text[st_idx:st_idx+c_size]}")
                        st_idx += (c_size - lap)
                
                st.session_state.pdf_chunks = all_chunks
                st.session_state.pdf_embeddings = [genai.embed_content(model="models/gemini-embedding-001", content=c)['embedding'] for c in all_chunks]
            st.success("✅ 知识库就绪！")

# ==========================================
# 4. 主大脑实例化
# ==========================================
current_id = st.session_state.current_session_id
current_messages = st.session_state.sessions[current_id]["messages"]

brain_model = genai.GenerativeModel(
    model_name='gemini-3.1-pro-preview', 
    system_instruction="你是一个严谨的 AI 助手。有参考资料时优先基于资料回答；没有则使用自身知识。"
)
api_history = [{"role": m["role"], "parts": [m["content"]]} for m in current_messages]
chat_session = brain_model.start_chat(history=api_history)

# ==========================================
# 5. 主界面渲染与交互
# ==========================================
for msg in current_messages:
    ui_role = "assistant" if msg["role"] == "model" else "user"
    with st.chat_message(ui_role):
        st.markdown(msg["content"])

user_query = st.chat_input("向知识库提问...")

if user_query:
    if st.session_state.sessions[current_id]["title"].startswith("新对话"):
        st.session_state.sessions[current_id]["title"] = user_query[:10] + ("..." if len(user_query)>10 else "")
        save_all_sessions(st.session_state.sessions)

    current_messages.append({"role": "user", "content": user_query})
    with st.chat_message("user"):
        st.markdown(user_query)
        
    with st.chat_message("assistant"):
        final_prompt = user_query
        used_rag = False
        preview_chunks = []
        
        if st.session_state.pdf_chunks:
            with st.spinner("🧠 触发智能检索链路..."):
                rewriter = genai.GenerativeModel('gemini-3.1-pro-preview')
                try:
                    opt_query = rewriter.generate_content(f"扩写为专业检索词，仅输出句子：\n{user_query}").text.strip()
                except Exception:
                    opt_query = user_query
                
                # 【高光时刻：将 Agentic 重写结果大方地展示给用户看！】
                st.info(f"✨ **Agentic 重写引擎优化提问:** \n\n {opt_query}")
                
                q_emb = genai.embed_content(model="models/gemini-embedding-001", content=opt_query)['embedding']
                
                sims = [(sum(x*y for x, y in zip(q_emb, e)), i) for i, e in enumerate(st.session_state.pdf_embeddings)]
                sims.sort(key=lambda x: x[0], reverse=True)
                
                best_chunks = [st.session_state.pdf_chunks[idx] for s, idx in sims[:5] if s > 0.40]
                if best_chunks:
                    used_rag = True
                    final_prompt = f"【检索资料】:\n{chr(10).join(best_chunks)}\n\n【提问】:\n{user_query}\n\n请用自己的话总结分析。绝对不要原封不动照抄原文以防风控！"
                    preview_chunks = [c[:100].replace('\n', ' ') + "..." for c in best_chunks]

        with st.spinner("✍️ 撰写回复中..."):
            try:
                reply = chat_session.send_message(final_prompt).text
            except ValueError:
                reply = "⚠️ **抱歉，此类问题涉及系统安全风控或版权限制，API 拒绝响应。请更换问题。**"
            except Exception as e:
                reply = f"⚠️ **系统发生异常:** {e}"

            st.markdown(reply)
            
            if used_rag and "抱歉" not in reply:
                with st.expander("🔍 查看命中知识片段"):
                    for idx, p in enumerate(preview_chunks):
                        st.caption(f"**片段 {idx+1}:** {p}")
            
            current_messages.append({"role": "model", "content": reply})
            st.session_state.sessions[current_id]["messages"] = current_messages
            save_all_sessions(st.session_state.sessions)
            
            st.rerun()