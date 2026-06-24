# 电商数据信息分析系统

E-commerce Data Analysis &amp; Price Intelligence

基于 FastAPI 构建的电商比价爬虫系统。支持同时爬取多个电商平台的商品数据，通过标题相似度算法进行跨平台比价匹配，并提供可视化查询页面。

## 功能

- **多平台爬虫** — 同时爬取当当网和豆瓣图书数据
- **智能比价** — 基于 Jaccard 相似度（n-gram）自动匹配同款商品
- **可视化页面** — 搜索、比价结果、数据统计一目了然
- **JSON API** — 提供 `/api/search` 接口，方便二次开发
- **SQLite 存储** — 数据本地持久化，无需额外数据库

## 技术栈

| 组件 | 选型 |
|---|---|
| 框架 | FastAPI + Uvicorn |
| 模板 | Jinja2 |
| 爬虫 | Requests + BeautifulSoup + lxml |
| 匹配算法 | Jaccard 相似度（bigram） |
| 存储 | SQLite |

## 快速开始

### 环境要求

- Python 3.10+
- pip

### 安装

```bash
# 克隆仓库
git clone https://github.com/<你的用户名>/<仓库名>.git
cd <仓库名>

# 安装依赖
pip install -r requirements.txt
```

### 运行

```bash
python app.py
```

服务启动后，在浏览器访问 `http://localhost:8081`

### 使用

1. 在首页搜索框输入关键词（如 "Python编程"、"三体"）
2. 系统自动爬取当当网和豆瓣的搜索结果
3. 自动进行跨平台比价匹配，展示同款商品在不同平台的价格差异
4. 可通过 `/products` 查看所有已采集的商品

## 项目结构

```
├── app.py                  # FastAPI 应用入口和路由
├── config.py               # 全局配置（请求头、爬虫参数）
├── requirements.txt        # Python 依赖清单
├── mmatch.py               # 商品匹配算法模块
├── crawlers/
│   ├── douban.py           # 豆瓣图书爬虫
│   └── dangdang.py         # 当当网爬虫
├── db/
│   └── repository.py       # SQLite 数据库操作层
├── templates/              # Jinja2 页面模板
│   ├── base.html
│   ├── index.html
│   ├── result.html
│   └── products.html
└── static/                 # 静态资源目录
```

## 许可

[MIT](LICENSE)
