# ChessSheet Digitizer

将国际象棋手写记录纸（scoresheet）照片识别为 PGN，并把每一步识别结果对齐标注到原图旁边，便于核对。

## 功能

- 图片识别：通过 **OpenAI 兼容** `chat/completions` 端点识别比赛信息与着法
- 对齐标注：将每一步识别结果标注在手写记录右侧（尽量减少遮挡）
- 规则验证：基于 `python-chess` 验证合法前缀，并对“不可解析 / 歧义 / 局面中不合法”等给出原因与可选着法
- 导出：
  - 标准 PGN（仅合法前缀）
  - 完整 raw PGN（不做棋规验证，便于继续人工修正）
- 兵斜吃简写：支持 `cd` / `cd5` 这类简写；若存在歧义不会自动猜测，会提示用户确认

## 运行环境

- Python 3.10+（推荐 3.12）
- 依赖见 `requirements.txt`

## 本地运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

然后在左侧配置：

- `API Key`
- `Base URL`（OpenAI 兼容端点，例如 `https://router.shengsuanyun.com/api/v1`）
- 选择模型并上传图片

如果你的网络需要系统代理才能访问接口，可以在侧边栏勾选“使用系统代理 / Use System Proxy”。

## 部署

### 方式 A：Streamlit Community Cloud

1. 将代码推到 GitHub（至少包含 `app.py`、`requirements.txt`）
2. Streamlit Cloud 选择仓库并设置入口为 `app.py`
3. 在 Streamlit Cloud 的 **Secrets** 中配置密钥（不要把 API Key 写进仓库）

### 方式 B：自建服务器

```bash
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

再用 nginx/caddy 反向代理到 8501，并配置 HTTPS（Let's Encrypt）。

## 常见问题

- VSCode 顶部 import 处波浪线：通常是 VSCode/Pylance 使用的解释器与实际运行的解释器不一致；请在 VSCode 里选择正确的 Python Interpreter。
