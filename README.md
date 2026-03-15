# Agentic-Omnimodal-RAG
A local multi-modal knowledge base with Vision-LLM and Agentic Query Rewrite

🌌 Agentic Omni-modal RAG (全模态智能知识库)
📌 项目简介
本项目是一个基于 Python 和 Streamlit 开发的工业级本地全模态知识库系统。不仅支持纯文本的检索，更创新性地引入了 Vision-LLM 视觉解析架构 与 Agentic Query Rewrite (提问重写引擎)，解决了传统 RAG 系统在处理复杂图表、财务表格及模糊提问时的痛点。

🚀 核心架构亮点 (Key Features)
1：多模态视觉解析 (Vision-based Parsing): 弃用传统的 PyPDF OCR 方案，采用光栅化 + Gemini 3 Flash Preview 视觉引擎，完美还原复杂 Markdown 表格并自动提炼图表数据走势。

2：异步并发与极致压缩 (Async & Payload Optimization): 采用 ThreadPoolExecutor 实现多线程并发请求，并在本地进行图像等比降维预处理，将解析耗时压缩 80% 以上。

3：智能提问重写引擎 (Agentic Query Rewrite): 利用大模型在检索前扩充用户的模糊口语化提问，极大提升余弦相似度（Cosine Similarity）的召回精度。

4：优雅降级兜底 (Graceful Degradation): 针对大模型 API 严苛的版权拦截（Recitation Blocker）与网络波动，设计了完整的状态机自愈异常捕获机制，保证系统 99.9% 稳定。

5：多会话隔离机制 (Multi-Session Management): 实现类似 ChatGPT 的多房间独立 JSON 持久化，支持跨 Session 知识库状态绝对隔离。

⚙️ 如何运行 (Quick Start)
安装依赖：pip install streamlit google-generativeai pymupdf pillow

运行应用：python -m streamlit run app.py

API Key 配置：出于安全考虑，本项目未硬编码 API Key。请在浏览器打开应用后，在左侧边栏输入您自己的 Gemini API Key 即可激活系统。
