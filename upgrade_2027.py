#!/usr/bin/env python3
"""2026-2027 Tidy Byte Tools website upgrade generator.
Preserves all 70 guides, all 71+ tool pages, Hugging Face cards, and every existing URL.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

REPO = Path("/workspace/site-2027-work/repo")
BASE = "https://tidybytetools.com"
CSP = "upgrade-insecure-requests; object-src 'none'; base-uri 'self'; connect-src 'self' https://api.tidybytetools.com"

SPECULATION_RULES = """<script type="speculationrules">
{"prefetch":[{"urls":["/tools/","/pricing/","/guides/","/try/","/api/"],"eagerness":"moderate"}]}
</script>"""

LANGS = [
    ("en", "EN", "English", "/"),
    ("es", "ES", "Español", "/es/"),
    ("pt-BR", "PT", "Português", "/pt/"),
    ("de", "DE", "Deutsch", "/de/"),
    ("fr", "FR", "Français", "/fr/"),
    ("ja", "JA", "日本語", "/ja/"),
    ("zh-CN", "中文", "中文", "/zh/"),
]

COPY = {
    "en": {
        "title": "Tidy Byte Tools — Developer Tools, AI Coding Kits & Cloud Scrapers",
        "desc": "Production AI coding kits, n8n workflows, 54 Apify cloud scrapers, 42 MIT GitHub repos, and 19 free REST/MCP developer APIs. Try live without signing up.",
        "kicker": "54 Apify actors · 19 free APIs · 42 MIT repos · 0 tracking cookies",
        "h1": "Developer tools, AI coding kits & cloud scrapers that do one job well.",
        "lede": "Instant-download coding & n8n kits on Payhip, pay-per-use cloud scrapers on Apify, and open-source CLI/MCP tools you can inspect and run locally.",
        "cta_kits": "Browse flagship kits",
        "cta_demos": "Try live API demos",
        "cta_catalog": "Full catalog (74 tools)",
        "nav": {"tools": "Tools", "pricing": "Pricing", "demos": "Demos", "guides": "Guides", "api": "API", "audit": "AI Audit"},
        "sec_flag_eye": "Flagship products",
        "sec_flag_h2": "Proven kits & top cloud scrapers",
        "sec_flag_sub": "Our highest-value production bundles and most-used Apify actors, backed by real runs and reproducible tests.",
        "sec_demo_eye": "Interactive playground",
        "sec_demo_h2": "Try 4 live APIs right now — no signup",
        "sec_demo_sub": "Calls api.tidybytetools.com directly from your browser (50 free calls/day per IP, CORS enabled). Need bulk scale? Use our Apify actors.",
        "sec_trust_eye": "Open & verifiable",
        "sec_trust_h2": "Real numbers, public benchmarks & SHA-256 checksums",
        "sec_faq_h2": "Frequently asked questions",
        "audit_title": "AI Visibility Checker",
        "audit_desc": "Check whether ChatGPT, Claude, and Perplexity can read and cite your website. Instant free score and top 3 fixes—no signup.",
        "audit_cta": "Check a URL free",
        "sec_out_eye": "Real product output",
        "sec_out_h2": "Inspect what the tools actually produce",
        "sec_out_sub": "Actual CLI output, real n8n workflow nodes, and live AI crawler checks—not mockups.",
        "bundle_desc": "Both flagship kits in one instant ZIP download ($78 value). One-time payment.",
        "bundle_b1": "16 AI coding rules + 12 workflows (Claude Code, Cursor, Windsurf, Codex, Aider)",
        "bundle_b2": "6 n8n JSON workflows (15–25 functional nodes each, n8n v1.60+)",
        "bundle_b3": "One-command compiler + built-in kit test (node test-kit.mjs)",
        "kit_b1": "16 Markdown engineering rules",
        "kit_b2": "12 written agent workflows",
        "kit_b3": "One-command compiler for 5 AI tools (Node 18+, offline)",
        "n8n_pill": "Payhip · n8n JSON",
        "faq_kits": "(rules, workflows, compiler)",
        "faq1_q": "How do Payhip kits, Apify actors, and free GitHub tools differ?",
        "faq1_a": "<strong>Payhip kits ($39–$59)</strong> are one-time instant ZIP downloads (rules, workflows, compiler) you own forever. <strong>Apify actors</strong> run in the cloud on pay-per-use pricing with zero failed-item charges. <strong>GitHub lite tools</strong> are free, MIT-licensed local CLIs and MCP servers.",
    },
    "es": {
        "title": "Tidy Byte Tools — Herramientas para desarrolladores, kits IA y scrapers",
        "desc": "Kits de código IA, flujos n8n, 54 actores en Apify, 42 repositorios MIT y 19 APIs gratuitas REST/MCP. Pruébalas en vivo sin registrarte.",
        "kicker": "54 actores Apify · 19 APIs gratis · 42 repos MIT · 0 cookies",
        "h1": "Herramientas de desarrollo, kits IA y scrapers que hacen un solo trabajo bien.",
        "lede": "Kits listos para usar en Payhip, scrapers en la nube por uso en Apify y herramientas CLI/MCP de código abierto.",
        "cta_kits": "Ver kits destacados",
        "cta_demos": "Probar APIs en vivo",
        "cta_catalog": "Catálogo completo (74)",
        "nav": {"tools": "Herramientas", "pricing": "Precios", "demos": "Demos", "guides": "Guías", "api": "API", "audit": "Auditoría IA"},
        "sec_flag_eye": "Productos principales",
        "sec_flag_h2": "Kits probados y mejores scrapers",
        "sec_flag_sub": "Nuestros paquetes de mayor valor y actores de Apify más usados.",
        "sec_demo_eye": "Pruebas interactivas",
        "sec_demo_h2": "Prueba 4 APIs en vivo sin cuenta",
        "sec_demo_sub": "Llama a api.tidybytetools.com directo desde tu navegador (50 llamadas gratis al día por IP).",
        "sec_trust_eye": "Abierto y verificable",
        "sec_trust_h2": "Datos reales, benchmarks públicos y checksums SHA-256",
        "sec_faq_h2": "Preguntas frecuentes",
        "audit_title": "Verificador de Visibilidad IA",
        "audit_desc": "Comprueba si ChatGPT, Claude y Perplexity pueden leer y citar tu web. Puntuación gratis y las 3 mejoras principales al instante.",
        "audit_cta": "Probar URL gratis",
        "sec_out_eye": "Resultados reales",
        "sec_out_h2": "Mira lo que producen realmente las herramientas",
        "sec_out_sub": "Salida CLI real, nodos reales de n8n y comprobaciones en vivo de rastreadores IA.",
        "bundle_desc": "Ambos kits principales en una descarga ZIP instantánea (valor de $78). Pago único.",
        "bundle_b1": "16 reglas de programación con IA + 12 flujos de trabajo (Claude Code, Cursor, Windsurf, Codex, Aider)",
        "bundle_b2": "6 flujos de trabajo n8n en JSON (15–25 nodos funcionales cada uno, n8n v1.60+)",
        "bundle_b3": "Compilador de un solo comando + prueba integrada del kit (node test-kit.mjs)",
        "kit_b1": "16 reglas de ingeniería en Markdown",
        "kit_b2": "12 flujos de trabajo escritos para agentes",
        "kit_b3": "Compilador de un solo comando para 5 herramientas de IA (Node 18+, sin conexión)",
        "n8n_pill": "Payhip · JSON de n8n",
        "faq_kits": "(reglas, flujos de trabajo, compilador)",
        "faq1_q": "¿En qué se diferencian los kits de Payhip, los actores de Apify y las herramientas gratuitas de GitHub?",
        "faq1_a": "Los <strong>kits de Payhip ($39–$59)</strong> son descargas ZIP instantáneas de pago único (reglas, flujos de trabajo, compilador) que son tuyas para siempre. Los <strong>actores de Apify</strong> se ejecutan en la nube con pago por uso y no cobran los elementos fallidos. Las <strong>herramientas lite de GitHub</strong> son CLI y servidores MCP locales, gratuitos y con licencia MIT.",
    },
    "pt-BR": {
        "title": "Tidy Byte Tools — Ferramentas dev, kits de IA e scrapers na nuvem",
        "desc": "Kits de código IA, fluxos n8n, 54 actors no Apify, 42 repositórios MIT e 19 APIs REST/MCP gratuitas. Teste ao vivo sem cadastro.",
        "kicker": "54 actors Apify · 19 APIs grátis · 42 repos MIT · 0 cookies",
        "h1": "Ferramentas dev, kits de IA e scrapers que fazem uma tarefa bem feita.",
        "lede": "Kits com download imediato no Payhip, scrapers por uso no Apify e ferramentas CLI/MCP de código aberto.",
        "cta_kits": "Ver kits principais",
        "cta_demos": "Testar APIs ao vivo",
        "cta_catalog": "Catálogo completo (74)",
        "nav": {"tools": "Ferramentas", "pricing": "Preços", "demos": "Demos", "guides": "Guias", "api": "API", "audit": "Auditoria IA"},
        "sec_flag_eye": "Produtos principais",
        "sec_flag_h2": "Kits comprovados e principais scrapers",
        "sec_flag_sub": "Nossos pacotes de produção e actors mais executados no Apify.",
        "sec_demo_eye": "Playground interativo",
        "sec_demo_h2": "Teste 4 APIs ao vivo — sem cadastro",
        "sec_demo_sub": "Chama api.tidybytetools.com direto do navegador (50 chamadas grátis/dia por IP).",
        "sec_trust_eye": "Aberto e verificável",
        "sec_trust_h2": "Números reais, benchmarks públicos e checksums SHA-256",
        "sec_faq_h2": "Perguntas frequentes",
        "audit_title": "Verificador de Visibilidade IA",
        "audit_desc": "Veja se ChatGPT, Claude e Perplexity conseguem ler e citar seu site. Nota grátis e as 3 principais correções na hora.",
        "audit_cta": "Testar URL grátis",
        "sec_out_eye": "Saída real",
        "sec_out_h2": "Veja o que as ferramentas realmente geram",
        "sec_out_sub": "Saída real de CLI, nós reais de n8n e checagens ao vivo de bots de IA.",
        "bundle_desc": "Os dois kits principais em um download ZIP instantâneo (valor de $78). Pagamento único.",
        "bundle_b1": "16 regras de programação com IA + 12 fluxos de trabalho (Claude Code, Cursor, Windsurf, Codex, Aider)",
        "bundle_b2": "6 fluxos de trabalho n8n em JSON (15–25 nós funcionais cada, n8n v1.60+)",
        "bundle_b3": "Compilador de um comando + teste integrado do kit (node test-kit.mjs)",
        "kit_b1": "16 regras de engenharia em Markdown",
        "kit_b2": "12 fluxos de trabalho escritos para agentes",
        "kit_b3": "Compilador de um comando para 5 ferramentas de IA (Node 18+, offline)",
        "n8n_pill": "Payhip · JSON do n8n",
        "faq_kits": "(regras, fluxos de trabalho, compilador)",
        "faq1_q": "Qual é a diferença entre os kits da Payhip, os actors do Apify e as ferramentas gratuitas do GitHub?",
        "faq1_a": "Os <strong>kits da Payhip ($39–$59)</strong> são downloads ZIP instantâneos de pagamento único (regras, fluxos de trabalho, compilador) que são seus para sempre. Os <strong>actors do Apify</strong> rodam na nuvem com pagamento por uso e não cobram itens com falha. As <strong>ferramentas lite do GitHub</strong> são CLIs e servidores MCP locais, gratuitos e com licença MIT.",
    },
    "de": {
        "title": "Tidy Byte Tools — Entwickler-Tools, KI-Coding-Kits & Cloud-Scraper",
        "desc": "Produktive KI-Coding-Kits, n8n-Workflows, 54 Apify-Scraper, 42 MIT-Repos und 19 kostenlose REST/MCP-APIs. Sofort ohne Anmeldung testen.",
        "kicker": "54 Apify-Actors · 19 freie APIs · 42 MIT-Repos · 0 Cookies",
        "h1": "Entwickler-Tools, KI-Coding-Kits & Cloud-Scraper für genau eine Aufgabe.",
        "lede": "Sofort-Download-Kits auf Payhip, Pay-per-Use-Scraper auf Apify und Open-Source-CLI/MCP-Tools.",
        "cta_kits": "Top-Kits ansehen",
        "cta_demos": "Live-APIs testen",
        "cta_catalog": "Alle Tools (74)",
        "nav": {"tools": "Tools", "pricing": "Preise", "demos": "Demos", "guides": "Guides", "api": "API", "audit": "KI-Audit"},
        "sec_flag_eye": "Flaggschiff-Produkte",
        "sec_flag_h2": "Bewährte Kits & Top-Cloud-Scraper",
        "sec_flag_sub": "Unsere stärksten Produktionspakete und meistgenutzten Apify-Actors.",
        "sec_demo_eye": "Interaktiver Playground",
        "sec_demo_h2": "4 Live-APIs sofort testen — ohne Login",
        "sec_demo_sub": "Ruft api.tidybytetools.com direkt im Browser auf (50 freie Aufrufe/Tag pro IP).",
        "sec_trust_eye": "Offen & prüfbar",
        "sec_trust_h2": "Echte Zahlen, öffentliche Benchmarks & SHA-256-Prüfsummen",
        "sec_faq_h2": "Häufige Fragen",
        "audit_title": "KI-Sichtbarkeits-Check",
        "audit_desc": "Prüfe, ob ChatGPT, Claude und Perplexity deine Website lesen können. Kostenloser Score und die Top-3-Fixes sofort.",
        "audit_cta": "URL kostenlos prüfen",
        "sec_out_eye": "Echte Ausgaben",
        "sec_out_h2": "Sieh dir echte Ergebnisse der Tools an",
        "sec_out_sub": "Echte CLI-Ausgaben, reale n8n-Workflow-Knoten und Live-Checks für 9 KI-Crawler.",
        "bundle_desc": "Beide Top-Kits in einem sofortigen ZIP-Download (Wert: $78). Einmalige Zahlung.",
        "bundle_b1": "16 KI-Coding-Regeln + 12 Workflows (Claude Code, Cursor, Windsurf, Codex, Aider)",
        "bundle_b2": "6 n8n-Workflows als JSON (je 15–25 funktionale Nodes, n8n v1.60+)",
        "bundle_b3": "Ein-Befehl-Compiler + integrierter Kit-Test (node test-kit.mjs)",
        "kit_b1": "16 Engineering-Regeln in Markdown",
        "kit_b2": "12 ausgeschriebene Agenten-Workflows",
        "kit_b3": "Ein-Befehl-Compiler für 5 KI-Tools (Node 18+, offline)",
        "n8n_pill": "Payhip · n8n-JSON",
        "faq_kits": "(Regeln, Workflows, Compiler)",
        "faq1_q": "Worin unterscheiden sich Payhip-Kits, Apify-Actors und kostenlose GitHub-Tools?",
        "faq1_a": "<strong>Payhip-Kits ($39–$59)</strong> sind sofortige ZIP-Downloads zum Einmalpreis (Regeln, Workflows, Compiler), die Ihnen dauerhaft gehören. <strong>Apify-Actors</strong> laufen in der Cloud mit nutzungsabhängiger Abrechnung, fehlgeschlagene Elemente werden nicht berechnet. <strong>GitHub-Lite-Tools</strong> sind kostenlose, MIT-lizenzierte lokale CLIs und MCP-Server.",
    },
    "fr": {
        "title": "Tidy Byte Tools — Outils dev, kits IA & scrapers cloud",
        "desc": "Kits de code IA, workflows n8n, 54 acteurs Apify, 42 dépôts MIT et 19 API REST/MCP gratuites. Essayez en direct sans inscription.",
        "kicker": "54 acteurs Apify · 19 API gratuites · 42 dépôts MIT · 0 cookie",
        "h1": "Outils dev, kits IA et scrapers cloud qui font une seule tâche bien.",
        "lede": "Kits prêts à l'emploi sur Payhip, scrapers à l'usage sur Apify et outils CLI/MCP open source.",
        "cta_kits": "Voir les kits phares",
        "cta_demos": "Tester les API en direct",
        "cta_catalog": "Catalogue complet (74)",
        "nav": {"tools": "Outils", "pricing": "Tarifs", "demos": "Démos", "guides": "Guides", "api": "API", "audit": "Audit IA"},
        "sec_flag_eye": "Produits phares",
        "sec_flag_h2": "Kits éprouvés et meilleurs scrapers",
        "sec_flag_sub": "Nos packs de production et acteurs Apify les plus utilisés.",
        "sec_demo_eye": "Bac à sable interactif",
        "sec_demo_h2": "Testez 4 API en direct — sans compte",
        "sec_demo_sub": "Appelle api.tidybytetools.com depuis votre navigateur (50 appels gratuits/jour par IP).",
        "sec_trust_eye": "Ouvert et vérifiable",
        "sec_trust_h2": "Chiffres réels, benchmarks publics et sommes SHA-256",
        "sec_faq_h2": "Questions fréquentes",
        "audit_title": "Vérificateur de Visibilité IA",
        "audit_desc": "Vérifiez si ChatGPT, Claude et Perplexity peuvent lire votre site. Score gratuit et top 3 correctifs instantanément.",
        "audit_cta": "Tester une URL gratuitement",
        "sec_out_eye": "Résultats réels",
        "sec_out_h2": "Voyez ce que les outils produisent réellement",
        "sec_out_sub": "Sortie CLI réelle, vrais nœuds n8n et vérifications en direct sur 9 robots IA.",
        "bundle_desc": "Les deux kits phares dans un téléchargement ZIP instantané (valeur : 78 $). Paiement unique.",
        "bundle_b1": "16 règles de code IA + 12 workflows (Claude Code, Cursor, Windsurf, Codex, Aider)",
        "bundle_b2": "6 workflows n8n en JSON (15 à 25 nœuds fonctionnels chacun, n8n v1.60+)",
        "bundle_b3": "Compilateur en une commande + test intégré du kit (node test-kit.mjs)",
        "kit_b1": "16 règles d'ingénierie en Markdown",
        "kit_b2": "12 workflows d'agent rédigés",
        "kit_b3": "Compilateur en une commande pour 5 outils d'IA (Node 18+, hors ligne)",
        "n8n_pill": "Payhip · JSON n8n",
        "faq_kits": "(règles, workflows, compilateur)",
        "faq1_q": "Quelle est la différence entre les kits Payhip, les acteurs Apify et les outils GitHub gratuits ?",
        "faq1_a": "Les <strong>kits Payhip (39–59 $)</strong> sont des téléchargements ZIP instantanés en paiement unique (règles, workflows, compilateur) qui vous appartiennent pour toujours. Les <strong>acteurs Apify</strong> s'exécutent dans le cloud avec une tarification à l'usage, et les éléments en échec ne sont pas facturés. Les <strong>outils lite GitHub</strong> sont des CLI et serveurs MCP locaux, gratuits et sous licence MIT.",
    },
    "ja": {
        "title": "Tidy Byte Tools — 開発者ツール・AIコーディングキット・クラウドスクレイパー",
        "desc": "AIコーディングキット、n8nワークフロー、54のApifyアクター、42のMITリポジトリ、19の無料REST/MCP API。登録不要でライブ試用。",
        "kicker": "Apify 54ツール · 無料API 19種 · MITリポジトリ 42件 · Cookie不使用",
        "h1": "ひとつの仕事を確実にこなす開発者ツール、AIキット、クラウドスクレイパー。",
        "lede": "Payhipの即ダウンロードキット、従量課金のApifyスクレイパー、ローカルで動くMITオープンソースCLI/MCPツール。",
        "cta_kits": "主力キットを見る",
        "cta_demos": "ライブAPIを試す",
        "cta_catalog": "全ツール一覧 (74)",
        "nav": {"tools": "ツール", "pricing": "料金", "demos": "デモ", "guides": "ガイド", "api": "API", "audit": "AI診断"},
        "sec_flag_eye": "主力製品",
        "sec_flag_h2": "実績あるキット＆人気クラウドスクレイパー",
        "sec_flag_sub": "本番向けバンドルとApifyで最も実行されているアクター。",
        "sec_demo_eye": "インタラクティブ体験",
        "sec_demo_h2": "登録不要で4つのライブAPIを試す",
        "sec_demo_sub": "ブラウザからapi.tidybytetools.comを直接呼び出します（1日50回まで無料）。",
        "sec_trust_eye": "公開＆検証可能",
        "sec_trust_h2": "実データ・再現可能なベンチマーク・SHA-256チェックサム",
        "sec_faq_h2": "よくある質問",
        "audit_title": "AI可視性チェッカー",
        "audit_desc": "ChatGPT・Claude・Perplexityがサイトを読み取れるか即時診断。無料スコアと上位3つの改善点を表示します。",
        "audit_cta": "URLを無料チェック",
        "sec_out_eye": "実際の出力例",
        "sec_out_h2": "ツールの実際の出力を確認する",
        "sec_out_sub": "実際のCLI出力、n8nワークフロー構成、9種のAIクローラー検証結果。",
        "bundle_desc": "主力キット2つを1つのZIPで即時ダウンロード（$78相当）。買い切りの一回払いです。",
        "bundle_b1": "AIコーディングルール16個 + ワークフロー12個（Claude Code、Cursor、Windsurf、Codex、Aider）",
        "bundle_b2": "n8n JSONワークフロー6本（各15〜25個の機能ノード、n8n v1.60以降）",
        "bundle_b3": "ワンコマンドコンパイラ + キット内蔵テスト（node test-kit.mjs）",
        "kit_b1": "Markdown形式のエンジニアリングルール16個",
        "kit_b2": "文章で書かれたエージェント用ワークフロー12個",
        "kit_b3": "5つのAIツール向けワンコマンドコンパイラ（Node 18+、オフライン動作）",
        "n8n_pill": "Payhip · n8n JSON",
        "faq_kits": "（ルール、ワークフロー、コンパイラ）",
        "faq1_q": "Payhipのキット、Apifyアクター、無料のGitHubツールはどう違いますか？",
        "faq1_a": "<strong>Payhipのキット（$39〜$59）</strong>は買い切りの即時ZIPダウンロード（ルール、ワークフロー、コンパイラ）で、ずっと自分のものとして使えます。<strong>Apifyアクター</strong>はクラウドで従量課金で動作し、失敗した項目には課金されません。<strong>GitHubのライトツール</strong>は無料でMITライセンスのローカルCLIおよびMCPサーバーです。",
    },
    "zh-CN": {
        "title": "Tidy Byte Tools — 开发者工具、AI 编程套件与云端爬虫",
        "desc": "AI 编程套件、n8n 工作流、54 个 Apify 云端爬虫、42 个 MIT 开源仓库和 19 个免费 REST/MCP API，无需注册即可在线试用。",
        "kicker": "54 个 Apify 工具 · 19 个免费 API · 42 个 MIT 仓库 · 零追踪 Cookie",
        "h1": "专注做好一件事的开发者工具、AI 编程套件与云端爬虫。",
        "lede": "Payhip 即买即用套件、Apify 按量付费云端爬虫，以及可本地运行的 MIT 开源 CLI/MCP 工具。",
        "cta_kits": "查看旗舰套件",
        "cta_demos": "在线试用 API",
        "cta_catalog": "完整目录 (74)",
        "nav": {"tools": "工具", "pricing": "价格", "demos": "演示", "guides": "指南", "api": "API", "audit": "AI诊断"},
        "sec_flag_eye": "旗舰产品",
        "sec_flag_h2": "热门生产套件与高使用率爬虫",
        "sec_flag_sub": "最具性价比的组合套件与运行次数最高的 Apify 工具。",
        "sec_demo_eye": "交互式演练场",
        "sec_demo_h2": "免注册在线试用 4 个实时 API",
        "sec_demo_sub": "直接从浏览器调用 api.tidybytetools.com（每 IP 每天免费 50 次，支持 CORS）。",
        "sec_trust_eye": "开放且可验证",
        "sec_trust_h2": "真实数据、公开基准测试与 SHA-256 校验和",
        "sec_faq_h2": "常见问题",
        "audit_title": "AI 可见性检测器",
        "audit_desc": "检查 ChatGPT、Claude 和 Perplexity 是否能抓取并引用你的网站。免费评分和前 3 项修复建议，无需注册。",
        "audit_cta": "免费检测网址",
        "sec_out_eye": "真实输出",
        "sec_out_h2": "查看工具实际生成的结果",
        "sec_out_sub": "真实 CLI 输出、n8n 工作流节点图以及 9 个 AI 爬虫实时检测。",
        "bundle_desc": "两个旗舰套件合并为一个 ZIP 即时下载（价值 $78）。一次性付款。",
        "bundle_b1": "16 条 AI 编程规则 + 12 个工作流（Claude Code、Cursor、Windsurf、Codex、Aider）",
        "bundle_b2": "6 个 n8n JSON 工作流（每个含 15–25 个功能节点，适用于 n8n v1.60+）",
        "bundle_b3": "一条命令编译器 + 内置套件测试（node test-kit.mjs）",
        "kit_b1": "16 条 Markdown 工程规则",
        "kit_b2": "12 个书面智能体工作流",
        "kit_b3": "一条命令为 5 个 AI 工具生成配置的编译器（Node 18+，可离线运行）",
        "n8n_pill": "Payhip · n8n JSON",
        "faq_kits": "（规则、工作流、编译器）",
        "faq1_q": "Payhip 套件、Apify 工具和免费 GitHub 工具有什么区别？",
        "faq1_a": "<strong>Payhip 套件（$39–$59）</strong>是一次性付费的即时 ZIP 下载（规则、工作流、编译器），永久归你所有。<strong>Apify 工具</strong>在云端按用量计费运行，失败的条目不收费。<strong>GitHub 轻量工具</strong>是免费、MIT 许可的本地 CLI 和 MCP 服务器。",
    },
}

def e(s: str) -> str:
    return html.escape(s, quote=True)

def header_html(lang: str = "en", current: str = "home") -> str:
    c = COPY[lang]["nav"]
    cur_short = next(short for code, short, _, _ in LANGS if code == lang)
    lang_links = "\n".join(
        f'          <a href="{href}"{" aria-current=\"page\"" if code == lang else ""}>{e(label)}</a>'
        for code, _, label, href in LANGS
    )
    demos_href = "#demos" if current == "home" else "/#demos"
    def ac(name: str) -> str:
        return ' aria-current="page"' if current == name else ""
    return f'''<header class="hdr-27">
  <div class="hdr-27-inner">
    <a class="hdr-27-brand" href="/">
      <img src="/assets/img/mark.svg" alt="" width="26" height="26" decoding="async">
      <span>Tidy Byte Tools</span>
    </a>
    <nav class="hdr-27-nav" aria-label="Primary">
      <a href="/tools/"{ac("tools")}>{e(c["tools"])}</a>
      <a href="/pricing/"{ac("pricing")}>{e(c["pricing"])}</a>
      <a href="{demos_href}">{e(c["demos"])}</a>
      <a href="/guides/"{ac("guides")}>{e(c["guides"])}</a>
      <a href="/api/"{ac("api")}>{e(c["api"])}</a>
      <a class="nav-audit" href="https://audit.tidybytetools.com/">{e(c["audit"])}</a>
    </nav>
    <div class="hdr-27-right">
      <details class="lang-drop">
        <summary aria-label="{e(cur_short)} — Language">{e(cur_short)} ▾</summary>
        <div class="lang-drop-panel">
{lang_links}
        </div>
      </details>
      <a class="hdr-27-cta" href="https://github.com/tidybytetools">GitHub</a>
      <details class="mob-menu">
        <summary aria-label="Menu">☰</summary>
        <nav class="mob-menu-panel" aria-label="Mobile menu">
          <a href="/tools/">{e(c["tools"])}</a>
          <a href="/pricing/">{e(c["pricing"])}</a>
          <a href="{demos_href}">{e(c["demos"])}</a>
          <a href="/guides/">{e(c["guides"])}</a>
          <a href="/api/">{e(c["api"])}</a>
          <a href="https://audit.tidybytetools.com/">{e(c["audit"])}</a>
          <a href="/try/">Browser tools</a>
          <a href="https://github.com/tidybytetools">GitHub</a>
        </nav>
      </details>
    </div>
  </div>
</header>'''

def footer_html() -> str:
    return '''<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <h2>Tools</h2>
      <ul>
        <li><a href="/tools/">All tools (74)</a></li>
        <li><a href="/pricing/">Pricing</a></li>
        <li><a href="/try/">Try in your browser</a></li>
        <li><a href="/free/">Free downloads</a></li>
        <li><a href="/guides/">Guides &amp; benchmarks</a></li>
        <li><a href="/api/">REST &amp; MCP API</a></li>
        <li><a href="/connect/">For AI agents</a></li>
      </ul>
    </div>
    <div>
      <h2>Shops &amp; code</h2>
      <ul>
        <li><a href="https://store.tidybytetools.com/">Payhip Store ($39–$59 kits)</a></li>
        <li><a href="https://apify.com/tidybytetools">Apify Store (54 cloud actors)</a></li>
        <li><a href="https://github.com/tidybytetools">GitHub (42 MIT repos)</a></li>
        <li><a href="https://huggingface.co/tidybytetools">Hugging Face (7 free browser tools)</a></li>
        <li><a href="https://tidybyte.gumroad.com/">Gumroad</a></li>
      </ul>
    </div>
    <div>
      <h2>Trust</h2>
      <ul>
        <li><a href="/how-we-test/">How we test</a></li>
        <li><a href="/benchmarks/">Benchmarks</a></li>
        <li><a href="/trust/">Trust &amp; security</a></li>
        <li><a href="/privacy/">Privacy (0 cookies)</a></li>
        <li><a href="/terms/">Terms</a></li>
        <li><a href="/refund/">Refunds</a></li>
        <li><a href="/contact/">Contact (support@tidybytetools.com)</a></li>
      </ul>
    </div>
    <div>
      <h2>Machine-readable</h2>
      <ul>
        <li><a href="/llms.txt">llms.txt</a></li>
        <li><a href="/llms-full.txt">llms-full.txt</a></li>
        <li><a href="/tools.json">tools.json</a></li>
        <li><a href="/openapi.json">openapi.json</a></li>
        <li><a href="/checksums.txt">Checksums (SHA-256)</a></li>
        <li><a href="/feed.xml">RSS feed</a></li>
        <li><a href="/sitemap.xml">Sitemap</a></li>
      </ul>
    </div>
  </div>
  <section class="newsletter" aria-label="Newsletter">
    <div class="wrap">
      <h2>Get new free templates and tools by email</h2>
      <p>About one short email a week with a new free file or benchmark. No spam. Unsubscribe any time. <a href="/free/">See every free download</a>.</p>
      <form action="https://app.kit.com/forms/10272016/subscriptions" method="post">
        <label for="kit-email" class="sr-only">Email</label>
        <input id="kit-email" type="email" name="email_address" placeholder="you@example.com" autocomplete="email" required>
        <button type="submit">Join free</button>
      </form>
    </div>
  </section>
  <div class="wrap legal">
    <p>© 2026 Tidy Byte Tools. This site does not use tracking cookies. Contact: <a href="mailto:support@tidybytetools.com">support@tidybytetools.com</a></p>
    <p class="footer-dir-badges"><a href="https://fazier.com" target="_blank" rel="noopener noreferrer"><img src="https://fazier.com/api/v1/public/badges/launch_badges.svg?badge_type=featured&amp;theme=light" alt="Fazier featured badge" width="182" height="43" loading="lazy" decoding="async"></a> <a href="https://appnavi.dev/en/apps/tidy-byte-tools/" rel="noopener noreferrer"><img src="https://appnavi.dev/badge/en-light.svg" alt="APP NAVI badge" width="190" height="44" loading="lazy" decoding="async"></a></p>
  </div>
</footer>'''

def json_ld_home() -> str:
    data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{BASE}/#org",
                "name": "Tidy Byte Tools",
                "url": BASE,
                "logo": f"{BASE}/assets/img/logo-512.png",
                "email": "support@tidybytetools.com",
                "sameAs": [
                    "https://github.com/tidybytetools",
                    "https://apify.com/tidybytetools",
                    "https://store.tidybytetools.com/",
                    "https://huggingface.co/tidybytetools",
                ],
            },
            {
                "@type": "WebSite",
                "@id": f"{BASE}/#website",
                "url": BASE,
                "name": "Tidy Byte Tools",
                "publisher": {"@id": f"{BASE}/#org"},
            },
            {
                "@type": "ItemList",
                "name": "Tidy Byte Tools Flagship Products",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "item": {
                            "@type": "Product",
                            "name": "Complete Developer & AI Automation Bundle",
                            "description": "Multi-Agent AI Coding Kit (16 rules, 12 workflows) plus 6 production n8n workflows in one instant ZIP download.",
                            "url": "https://store.tidybytetools.com/b/8Ut4e",
                            "brand": {"@type": "Brand", "name": "Tidy Byte Tools"},
                            "offers": {
                                "@type": "Offer",
                                "price": "59.00",
                                "priceCurrency": "USD",
                                "availability": "https://schema.org/InStock",
                                "url": "https://store.tidybytetools.com/b/8Ut4e",
                            },
                        },
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "item": {
                            "@type": "Product",
                            "name": "Multi-Agent AI Coding Kit",
                            "description": "16 engineering rules and 12 workflows synced across Claude Code, Cursor, Windsurf, Codex, and Aider.",
                            "url": "https://store.tidybytetools.com/b/fhjGp",
                            "brand": {"@type": "Brand", "name": "Tidy Byte Tools"},
                            "offers": {
                                "@type": "Offer",
                                "price": "39.00",
                                "priceCurrency": "USD",
                                "availability": "https://schema.org/InStock",
                                "url": "https://store.tidybytetools.com/b/fhjGp",
                            },
                        },
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "item": {
                            "@type": "Product",
                            "name": "6 Production n8n Workflows",
                            "description": "n8n JSON workflows for B2B lead enrichment, PDF-to-RAG chunking, site monitoring, competitor tracking, invoice audits, and CRM cleanup.",
                            "url": "https://store.tidybytetools.com/b/MbRrP",
                            "brand": {"@type": "Brand", "name": "Tidy Byte Tools"},
                            "offers": {
                                "@type": "Offer",
                                "price": "39.00",
                                "priceCurrency": "USD",
                                "availability": "https://schema.org/InStock",
                                "url": "https://store.tidybytetools.com/b/MbRrP",
                            },
                        },
                    },
                    {
                        "@type": "ListItem",
                        "position": 4,
                        "item": {
                            "@type": "SoftwareApplication",
                            "name": "PDF Text Extractor & PDF to Markdown (Apify Actor)",
                            "applicationCategory": "DeveloperApplication",
                            "operatingSystem": "Cloud",
                            "url": "https://apify.com/tidybytetools/doc-to-markdown",
                            "offers": {
                                "@type": "Offer",
                                "price": "0.004",
                                "priceCurrency": "USD",
                                "availability": "https://schema.org/InStock",
                                "url": "https://apify.com/tidybytetools/doc-to-markdown",
                            },
                        },
                    },
                    {
                        "@type": "ListItem",
                        "position": 5,
                        "item": {
                            "@type": "SoftwareApplication",
                            "name": "JSON to CSV Converter & Flattener (Apify Actor)",
                            "applicationCategory": "DeveloperApplication",
                            "operatingSystem": "Cloud",
                            "url": "https://apify.com/tidybytetools/json-to-csv-flattener",
                            "offers": {
                                "@type": "Offer",
                                "price": "0.002",
                                "priceCurrency": "USD",
                                "availability": "https://schema.org/InStock",
                                "url": "https://apify.com/tidybytetools/json-to-csv-flattener",
                            },
                        },
                    },
                    {
                        "@type": "ListItem",
                        "position": 6,
                        "item": {
                            "@type": "SoftwareApplication",
                            "name": "Image Compressor & Converter (Apify Actor)",
                            "applicationCategory": "DeveloperApplication",
                            "operatingSystem": "Cloud",
                            "url": "https://apify.com/tidybytetools/image-converter-compressor",
                            "offers": {
                                "@type": "Offer",
                                "price": "0.002",
                                "priceCurrency": "USD",
                                "availability": "https://schema.org/InStock",
                                "url": "https://apify.com/tidybytetools/image-converter-compressor",
                            },
                        },
                    },
                ],
            },
        ],
    }
    return '<script type="application/ld+json">' + json.dumps(data, separators=(",", ":")) + "</script>"

def build_home(lang: str) -> str:
    c = COPY[lang]
    path = next(href for code, _, _, href in LANGS if code == lang)
    canon = BASE + path
    hreflangs = "\n".join(
        f'  <link rel="alternate" hreflang="{code}" href="{BASE}{href}">'
        for code, _, _, href in LANGS
    ) + f'\n  <link rel="alternate" hreflang="x-default" href="{BASE}/">'

    return f'''<!DOCTYPE html>
<html lang="{e(lang)}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(c["title"])}</title>
  <meta name="description" content="{e(c["desc"])}">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="{CSP}">
  <meta name="appnavi-verification" content="t3UDjH5QJeyBL81mSR58KVzHp3aUK3t1">
  <link rel="canonical" href="{canon}">
  <link rel="alternate" type="text/plain" title="LLM-readable tool catalog" href="/llms.txt">
{hreflangs}
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="icon" type="image/svg+xml" href="/assets/img/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="preload" href="/assets/fonts/geist-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="/assets/fonts/geist-mono-latin.woff2" as="font" type="font/woff2" crossorigin>
  <meta name="theme-color" content="#F6FAF8" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#070C0A" media="(prefers-color-scheme: dark)">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Tidy Byte Tools">
  <meta property="og:title" content="{e(c["title"])}">
  <meta property="og:description" content="{e(c["desc"])}">
  <meta property="og:url" content="{canon}">
  <meta property="og:image" content="{BASE}/assets/img/og.png">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="stylesheet" href="/assets/css/site.css">
  {SPECULATION_RULES}
  {json_ld_home()}
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
{header_html(lang, "home")}

<main id="main">
  <section class="hero-27">
    <div class="hero-27-wrap">
      <div class="hero-27-split">
        <div class="hero-27-copy">
          <p class="hero-27-kicker"><span class="hero-27-dot" aria-hidden="true"></span>{e(c["kicker"])}</p>
          <h1>{e(c["h1"]).replace("that do one job well.", '<span class="hero-27-em">that do one job well.</span>')}</h1>
          <p class="hero-27-lede">{e(c["lede"])}</p>
          <div class="hero-27-actions">
            <a class="btn-27 btn-27-primary" href="#flagships">{e(c["cta_kits"])}</a>
            <a class="btn-27 btn-27-accent" href="#demos">{e(c["cta_demos"])}</a>
            <a class="btn-27 btn-27-ghost" href="/tools/">{e(c["cta_catalog"])}</a>
          </div>
          <div class="proof-strip" aria-label="Verified catalog stats">
            <div class="proof-item"><span class="proof-num">54</span><span class="proof-lbl">Public Apify cloud actors</span></div>
            <div class="proof-item"><span class="proof-num">1,669+</span><span class="proof-lbl">Completed Apify runs</span></div>
            <div class="proof-item"><span class="proof-num">42</span><span class="proof-lbl">Original MIT GitHub repos</span></div>
            <div class="proof-item"><span class="proof-num">19</span><span class="proof-lbl">Free REST &amp; MCP API tools</span></div>
            <div class="proof-item"><span class="proof-num">70</span><span class="proof-lbl">Guides &amp; open benchmarks</span></div>
          </div>
        </div>

        <div class="hero-stage" aria-label="Live product output previews">
          <div class="term-frame">
            <div class="term-bar">
              <span class="term-dots" aria-hidden="true"><i></i><i></i><i></i></span>
              <span>agent-kit-sync.mjs · Node 18+</span>
            </div>
            <pre class="term-body"><span class="t-prompt">$</span> <span class="t-cmd">node cli/agent-kit-sync.mjs --verify</span>
<span class="t-ok">Verified kit: 5 stacks, 16 rules, 12 skills, 0 errors.</span>

<span class="t-prompt">$</span> <span class="t-cmd">node cli/agent-kit-sync.mjs --stack nextjs-supabase-ts</span>
<span class="t-cyan">Compiled "nextjs-supabase-ts": 12 rules, 9 skills -&gt; 25 files.</span>
<span class="t-dim">  + CLAUDE.md, AGENTS.md, .windsurfrules, .aider.conf.yml
  + .cursor/rules/*.mdc (12) · .claude/skills/* (9)</span></pre>
          </div>

          <a class="hero-audit-mini" href="https://audit.tidybytetools.com/">
            <div class="audit-ring" aria-hidden="true"><span>98</span></div>
            <div class="hero-audit-mini-text">
              <span class="hero-audit-mini-title">{e(c["audit_title"])} · Free</span>
              <span class="hero-audit-mini-sub">Free score and top 3 fixes across 9 AI crawlers</span>
            </div>
            <span class="hero-audit-mini-go">{e(c["audit_cta"])} →</span>
          </a>
        </div>
      </div>
    </div>
  </section>

  <section id="flagships" class="sec-27 reveal-27" aria-labelledby="h-flagships">
    <div class="wrap">
      <div class="sec-27-head">
        <div>
          <p class="sec-27-eyebrow">{e(c["sec_flag_eye"])}</p>
          <h2 id="h-flagships">{e(c["sec_flag_h2"])}</h2>
          <p class="sec-27-sub">{e(c["sec_flag_sub"])}</p>
        </div>
        <a class="btn-27 btn-27-ghost" href="/tools/">{e(c["cta_catalog"])} →</a>
      </div>

      <div class="flagship-grid">
        <article class="flagship-card is-featured bento-7">
          <div>
            <div class="fc-top">
              <span class="fc-pill is-accent">Best value · Save $19</span>
              <span class="fc-price">$59</span>
            </div>
            <h3>Complete Developer &amp; AI Automation Bundle</h3>
            <p>{e(c["bundle_desc"])}</p>
            <ul class="fc-bullets">
              <li>{e(c["bundle_b1"])}</li>
              <li>{e(c["bundle_b2"])}</li>
              <li>{e(c["bundle_b3"])}</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-accent" href="https://store.tidybytetools.com/b/8Ut4e">Get bundle ($59)</a>
            <a class="btn-27 btn-27-ghost" href="/pricing/">Compare</a>
          </div>
        </article>

        <article class="flagship-card is-audit bento-5">
          <div>
            <div class="fc-top">
              <span class="fc-pill is-free">New · Live Web Tool</span>
              <span class="fc-price">Free</span>
            </div>
            <h3>{e(c["audit_title"])}</h3>
            <p>{e(c["audit_desc"])}</p>
            <ul class="fc-bullets">
              <li>Checks 9 AI crawlers (GPTBot, ClaudeBot, PerplexityBot &amp; more)</li>
              <li>Validates llms.txt, JSON-LD schema &amp; technical SEO</li>
              <li>Free score and top 3 fixes—instant, zero signup</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-accent" href="https://audit.tidybytetools.com/">{e(c["audit_cta"])}</a>
          </div>
        </article>

        <article class="flagship-card bento-6">
          <div>
            <div class="fc-top">
              <span class="fc-pill">Payhip · Instant ZIP</span>
              <span class="fc-price">$39</span>
            </div>
            <h3>Multi-Agent AI Coding Kit</h3>
            <p>Stop repeating rules across editors. Sync one engineering rulebook into CLAUDE.md, Cursor .mdc, Windsurf, Codex &amp; Aider.</p>
            <ul class="fc-bullets">
              <li>{e(c["kit_b1"])}</li>
              <li>{e(c["kit_b2"])}</li>
              <li>{e(c["kit_b3"])}</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-primary" href="https://store.tidybytetools.com/b/fhjGp">Get kit ($39)</a>
            <a class="btn-27 btn-27-ghost" href="https://github.com/tidybytetools/agent-rules-lite">Free lite CLI</a>
          </div>
        </article>

        <article class="flagship-card bento-6">
          <div>
            <div class="fc-top">
              <span class="fc-pill">{e(c["n8n_pill"])}</span>
              <span class="fc-price">$39</span>
            </div>
            <h3>6 Production n8n Workflows</h3>
            <p>Sticky-noted, import-ready n8n automation packs for B2B ops—no fragile toy demos.</p>
            <ul class="fc-bullets">
              <li>B2B lead enrichment, RAG PDF chunking &amp; site monitoring</li>
              <li>Competitor tracking, AP invoice math audits &amp; CRM cleanup</li>
              <li>Includes sample payloads, Sheet CSVs &amp; PDF setup guide</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-primary" href="https://store.tidybytetools.com/b/MbRrP">Get workflows ($39)</a>
            <a class="btn-27 btn-27-ghost" href="/guides/n8n-web-to-markdown-and-pdf-table-pipeline/">Read guide</a>
          </div>
        </article>

        <article class="flagship-card bento-4">
          <div>
            <div class="fc-top">
              <span class="fc-pill">Apify Cloud · 69 runs</span>
              <span class="fc-price">Pay-per-use</span>
            </div>
            <h3>PDF Text Extractor &amp; PDF to Markdown</h3>
            <p>Convert PDFs, Word files, and web pages into clean, heading-preserved Markdown for RAG pipelines—with OCR for scans.</p>
            <ul class="fc-bullets">
              <li>Failed items are never charged</li>
              <li>Works via REST API, n8n, or Apify MCP</li>
              <li>Open-source local twin available under MIT</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-primary" href="https://apify.com/tidybytetools/doc-to-markdown">Run on Apify</a>
            <a class="btn-27 btn-27-ghost" href="/tools/doc2md-lite/">Details</a>
          </div>
        </article>

        <article class="flagship-card bento-4">
          <div>
            <div class="fc-top">
              <span class="fc-pill">Apify Cloud · 66 runs</span>
              <span class="fc-price">Pay-per-use</span>
            </div>
            <h3>JSON to CSV Converter &amp; Flattener</h3>
            <p>Flatten deeply nested API JSON arrays into clean spreadsheet-ready CSV with filtering and deduplication.</p>
            <ul class="fc-bullets">
              <li>Handles nested arrays &amp; mixed schemas cleanly</li>
              <li>Zero setup—call from n8n, Make, or Python</li>
              <li>Pay only for converted records</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-primary" href="https://apify.com/tidybytetools/json-to-csv-flattener">Run on Apify</a>
            <a class="btn-27 btn-27-ghost" href="/tools/json-to-csv/">Details</a>
          </div>
        </article>

        <article class="flagship-card bento-4">
          <div>
            <div class="fc-top">
              <span class="fc-pill">Apify Cloud · 61 runs</span>
              <span class="fc-price">Pay-per-use</span>
            </div>
            <h3>Image Compressor &amp; Converter</h3>
            <p>Batch-convert and compress image URLs into WebP, JPEG, or PNG with resize presets for web performance.</p>
            <ul class="fc-bullets">
              <li>Bulk URL ingestion with predictable event pricing</li>
              <li>Preserves aspect ratios &amp; strips bloat metadata</li>
              <li>Direct key-value store &amp; webhook output</li>
            </ul>
          </div>
          <div class="fc-actions">
            <a class="btn-27 btn-27-primary" href="https://apify.com/tidybytetools/image-converter-compressor">Run on Apify</a>
            <a class="btn-27 btn-27-ghost" href="/tools/image-converter-compressor/">Details</a>
          </div>
        </article>
      </div>

      <div class="more-strip">
        <span><strong>More popular tools:</strong> Broken Link Checker (47 runs) · CSV Cleaner (40 runs) · HTML Table Extractor (40 runs)</span>
        <span class="more-strip-links">
          <a href="/tools/">Search all 74 tools</a>
          <a href="https://huggingface.co/tidybytetools">7 free browser tools on Hugging Face</a>
          <a href="/try/">Local browser tools</a>
        </span>
      </div>
    </div>
  </section>

  <section id="outputs" class="sec-27 sec-27-alt reveal-27" aria-labelledby="h-outputs">
    <div class="wrap">
      <div class="sec-27-head">
        <div>
          <p class="sec-27-eyebrow">{e(c["sec_out_eye"])}</p>
          <h2 id="h-outputs">{e(c["sec_out_h2"])}</h2>
          <p class="sec-27-sub">{e(c["sec_out_sub"])}</p>
        </div>
      </div>

      <div class="output-grid">
        <article class="output-card">
          <div class="output-visual">
            <div class="term-bar">
              <span class="term-dots" aria-hidden="true"><i></i><i></i><i></i></span>
              <span>node test-kit.mjs</span>
            </div>
            <pre class="term-body"><span class="t-ok">PASS [1/4]:</span> 5 stacks, 16 rules, 12 skills
<span class="t-ok">PASS [2/4]:</span> 4 MCP client JSON configs
<span class="t-ok">PASS [3/4]:</span> Compiled all 5 native formats
<span class="t-dim">  CLAUDE.md · AGENTS.md · .windsurfrules
  .cursor/rules/*.mdc · .aider.conf.yml</span>
<span class="t-cyan">PASS [4/4]:</span> 0 errors · offline Node 18+</pre>
          </div>
          <div class="output-meta">
            <h3>Multi-Agent AI Coding Kit</h3>
            <p>One source of truth compiles cleanly to all 5 AI coding editors with a built-in verification script.</p>
            <a href="https://store.tidybytetools.com/b/fhjGp">Inspect kit ($39) →</a>
          </div>
        </article>

        <article class="output-card">
          <div class="output-visual">
            <div class="term-bar">
              <span class="term-dots" aria-hidden="true"><i></i><i></i><i></i></span>
              <span>01-b2b-lead-enrichment.json · 19 nodes</span>
            </div>
            <svg class="wf-svg" viewBox="0 0 360 150" role="img" aria-label="n8n workflow node graph: Lead Batch to Normalize to Apify Tech Stack to Dedupe to Sheets and Slack">
              <defs>
                <linearGradient id="wfG" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stop-color="#3ddc97"/>
                  <stop offset="100%" stop-color="#67e8f9"/>
                </linearGradient>
              </defs>
              <path class="wf-flow" d="M88 44 H126 M218 44 H254 M218 44 C236 44 236 106 254 106 M88 106 H126" fill="none" stroke="url(#wfG)" stroke-width="2"/>
              <rect x="10" y="24" width="78" height="40" rx="9" fill="#13211b" stroke="#3ddc97" stroke-width="1.2"/>
              <text x="49" y="41" text-anchor="middle" fill="#e8f1ec" font-family="monospace" font-size="9" font-weight="700">Lead Batch</text>
              <text x="49" y="54" text-anchor="middle" fill="#8ea59a" font-family="monospace" font-size="8">Webhook</text>

              <rect x="10" y="86" width="78" height="40" rx="9" fill="#13211b" stroke="rgba(255,255,255,0.22)" stroke-width="1"/>
              <text x="49" y="103" text-anchor="middle" fill="#e8f1ec" font-family="monospace" font-size="9" font-weight="700">Daily Cron</text>
              <text x="49" y="116" text-anchor="middle" fill="#8ea59a" font-family="monospace" font-size="8">Schedule</text>

              <rect x="126" y="24" width="92" height="40" rx="9" fill="#13211b" stroke="#67e8f9" stroke-width="1.2"/>
              <text x="172" y="41" text-anchor="middle" fill="#e8f1ec" font-family="monospace" font-size="9" font-weight="700">Apify Enrich</text>
              <text x="172" y="54" text-anchor="middle" fill="#67e8f9" font-family="monospace" font-size="8">Tech + Dedupe</text>

              <rect x="126" y="86" width="92" height="40" rx="9" fill="#13211b" stroke="rgba(255,255,255,0.22)" stroke-width="1"/>
              <text x="172" y="103" text-anchor="middle" fill="#e8f1ec" font-family="monospace" font-size="9" font-weight="700">Normalize</text>
              <text x="172" y="116" text-anchor="middle" fill="#8ea59a" font-family="monospace" font-size="8">Validate JSON</text>

              <rect x="254" y="24" width="96" height="40" rx="9" fill="#13211b" stroke="#3ddc97" stroke-width="1.2"/>
              <text x="302" y="41" text-anchor="middle" fill="#e8f1ec" font-family="monospace" font-size="9" font-weight="700">Google Sheets</text>
              <text x="302" y="54" text-anchor="middle" fill="#3ddc97" font-family="monospace" font-size="8">Append Clean</text>

              <rect x="254" y="86" width="96" height="40" rx="9" fill="#13211b" stroke="#fbbf24" stroke-width="1.2"/>
              <text x="302" y="103" text-anchor="middle" fill="#e8f1ec" font-family="monospace" font-size="9" font-weight="700">Slack Alert</text>
              <text x="302" y="116" text-anchor="middle" fill="#fbbf24" font-family="monospace" font-size="8">High-Fit Lead</text>
            </svg>
          </div>
          <div class="output-meta">
            <h3>6 Production n8n Workflows</h3>
            <p>15–25 functional nodes per workflow with sticky-note setup guides, sample payloads, and Sheet CSVs.</p>
            <a href="https://store.tidybytetools.com/b/MbRrP">Inspect workflows ($39) →</a>
          </div>
        </article>

        <article class="output-card">
          <div class="output-visual">
            <div class="term-bar">
              <span class="term-dots" aria-hidden="true"><i></i><i></i><i></i></span>
              <span>audit.tidybytetools.com</span>
            </div>
            <div class="grader-box">
              <div class="grader-top">
                <span class="t-cmd">tidybytetools.com</span>
                <span class="grader-score">98 / 100 · A</span>
              </div>
              <div class="grader-row"><span>AI Crawlers</span><div class="grader-track"><div class="grader-fill" style="width:100%"></div></div><span class="t-ok">25/25</span></div>
              <div class="grader-row"><span>llms.txt</span><div class="grader-track"><div class="grader-fill" style="width:100%"></div></div><span class="t-ok">15/15</span></div>
              <div class="grader-row"><span>Schema LD</span><div class="grader-track"><div class="grader-fill" style="width:100%"></div></div><span class="t-ok">20/20</span></div>
              <div class="grader-row"><span>Citability</span><div class="grader-track"><div class="grader-fill" style="width:95%"></div></div><span class="t-cyan">19/20</span></div>
              <div class="grader-row"><span>Tech SEO</span><div class="grader-track"><div class="grader-fill" style="width:95%"></div></div><span class="t-cyan">19/20</span></div>
            </div>
          </div>
          <div class="output-meta">
            <h3>{e(c["audit_title"])}</h3>
            <p>Paste any URL for an instant free score and top 3 fixes across 9 AI bots and 19 live checks.</p>
            <a href="https://audit.tidybytetools.com/">{e(c["audit_cta"])} →</a>
          </div>
        </article>
      </div>
    </div>
  </section>

  <section id="demos" class="sec-27 reveal-27" aria-labelledby="h-demos">
    <div class="wrap">
      <div class="sec-27-head">
        <div>
          <p class="sec-27-eyebrow">{e(c["sec_demo_eye"])}</p>
          <h2 id="h-demos">{e(c["sec_demo_h2"])}</h2>
          <p class="sec-27-sub">{e(c["sec_demo_sub"])}</p>
        </div>
        <a class="btn-27 btn-27-ghost" href="/api/">All 19 API endpoints →</a>
      </div>

      <div id="demo-studio" class="demo-studio">
        <div class="demo-tabs" role="tablist" aria-label="Live API demos">
          <button type="button" class="demo-tab" role="tab" aria-selected="true" aria-controls="panel-json" id="tab-json">JSON Repair</button>
          <button type="button" class="demo-tab" role="tab" aria-selected="false" aria-controls="panel-diff" id="tab-diff" tabindex="-1">Text Diff</button>
          <button type="button" class="demo-tab" role="tab" aria-selected="false" aria-controls="panel-md" id="tab-md" tabindex="-1">Markdown RAG Chunker</button>
          <button type="button" class="demo-tab" role="tab" aria-selected="false" aria-controls="panel-cron" id="tab-cron" tabindex="-1">Cron Parser</button>
        </div>

        <div id="panel-json" class="demo-panel" role="tabpanel" aria-labelledby="tab-json" data-endpoint="/v1/json-repair">
          <div class="demo-grid">
            <form>
              <div class="demo-field">
                <label for="in-json">Malformed JSON (LLM output, trailing commas, unquoted keys)</label>
                <textarea id="in-json" name="text" rows="6">{{model: "gpt-4o", items: ["pdf", "csv",], ok: true,}}</textarea>
              </div>
              <div class="demo-controls">
                <button type="submit" class="btn-27 btn-27-accent" data-demo-run>POST /v1/json-repair</button>
                <a class="btn-27 btn-27-ghost" href="/guides/json-repair-tools-compared/">See 7-lib benchmark</a>
              </div>
            </form>
            <div class="demo-out-box">
              <div class="demo-out-bar"><span data-demo-meta>Ready · 50 free calls/IP/day</span><button type="button" class="demo-copy" data-demo-copy>Copy</button></div>
              <pre class="demo-out-pre" data-demo-out>{{"wasValid": false, "repaired": true, "text": "{{\\"model\\":\\"gpt-4o\\",\\"items\\":[\\"pdf\\",\\"csv\\"],\\"ok\\":true}}"}}</pre>
            </div>
          </div>
        </div>

        <div id="panel-diff" class="demo-panel" role="tabpanel" aria-labelledby="tab-diff" data-endpoint="/v1/text-diff" hidden>
          <div class="demo-grid">
            <form>
              <div class="demo-field">
                <label for="in-diff-a">Original text (a)</label>
                <textarea id="in-diff-a" name="a" rows="3">timeout: 30s
retries: 2
region: us-east</textarea>
              </div>
              <div class="demo-field">
                <label for="in-diff-b">Updated text (b)</label>
                <textarea id="in-diff-b" name="b" rows="3">timeout: 15s
retries: 4
region: us-east</textarea>
              </div>
              <div class="demo-controls">
                <button type="submit" class="btn-27 btn-27-accent" data-demo-run>POST /v1/text-diff</button>
              </div>
            </form>
            <div class="demo-out-box">
              <div class="demo-out-bar"><span data-demo-meta>Ready · 50 free calls/IP/day</span><button type="button" class="demo-copy" data-demo-copy>Copy</button></div>
              <pre class="demo-out-pre" data-demo-out>--- a
+++ b
-timeout: 30s
-retries: 2
+timeout: 15s
+retries: 4
 region: us-east</pre>
            </div>
          </div>
        </div>

        <div id="panel-md" class="demo-panel" role="tabpanel" aria-labelledby="tab-md" data-endpoint="/v1/md-chunk" hidden>
          <div class="demo-grid">
            <form>
              <div class="demo-field">
                <label for="in-md">Markdown document</label>
                <textarea id="in-md" name="text" rows="5"># Deployment Guide
Always pin container digests before shipping.
## Rollback
Keep the previous artifact ready for 60-second rollback.</textarea>
              </div>
              <div class="demo-field">
                <label for="in-md-tok">Max tokens per chunk</label>
                <input id="in-md-tok" name="max_tokens" type="number" min="20" max="2000" value="60">
              </div>
              <div class="demo-controls">
                <button type="submit" class="btn-27 btn-27-accent" data-demo-run>POST /v1/md-chunk</button>
                <a class="btn-27 btn-27-ghost" href="/guides/markdown-chunking-for-rag-compared/">See RAG benchmark</a>
              </div>
            </form>
            <div class="demo-out-box">
              <div class="demo-out-bar"><span data-demo-meta>Ready · 50 free calls/IP/day</span><button type="button" class="demo-copy" data-demo-copy>Copy</button></div>
              <pre class="demo-out-pre" data-demo-out>Click "POST /v1/md-chunk" to split by heading path with token budgets.</pre>
            </div>
          </div>
        </div>

        <div id="panel-cron" class="demo-panel" role="tabpanel" aria-labelledby="tab-cron" data-endpoint="/v1/cron-parse" hidden>
          <div class="demo-grid">
            <form>
              <div class="demo-field">
                <label for="in-cron">5-field Cron expression</label>
                <input id="in-cron" name="expression" type="text" value="0 9 * * 1-5">
              </div>
              <div class="demo-controls">
                <button type="submit" class="btn-27 btn-27-accent" data-demo-run>POST /v1/cron-parse</button>
              </div>
            </form>
            <div class="demo-out-box">
              <div class="demo-out-bar"><span data-demo-meta>Ready · 50 free calls/IP/day</span><button type="button" class="demo-copy" data-demo-copy>Copy</button></div>
              <pre class="demo-out-pre" data-demo-out>Click "POST /v1/cron-parse" for plain-English schedule + next UTC run timestamps.</pre>
            </div>
          </div>
        </div>

        <noscript>
          <p class="demo-panel">JavaScript is off. You can call all 19 endpoints directly with <code>curl</code>—see <a href="/api/">the API docs</a> or <a href="/openapi.json">openapi.json</a>.</p>
        </noscript>
      </div>
    </div>
  </section>

  <section id="trust" class="sec-27 sec-27-alt reveal-27" aria-labelledby="h-trust">
    <div class="wrap">
      <div class="sec-27-head">
        <div>
          <p class="sec-27-eyebrow">{e(c["sec_trust_eye"])}</p>
          <h2 id="h-trust">{e(c["sec_trust_h2"])}</h2>
          <p class="sec-27-sub">Every claim on this site maps to a public repository, a live API endpoint, or a reproducible benchmark script.</p>
        </div>
      </div>

      <div class="trust-27-grid">
        <article class="trust-card">
          <h3>How we test every release</h3>
          <p>We run automated smoke tests on real inputs, check install sizes, and publish both wins and losses against popular libraries like Docling, MarkItDown, and LangChain.</p>
          <a href="/how-we-test/">Read our testing standard →</a>
        </article>
        <article class="trust-card">
          <h3>Public SHA-256 manifests</h3>
          <p>All 18 machine-readable files (<code>llms.txt</code>, <code>tools.json</code>, <code>openapi.json</code>, MCP cards, and governance specs) are hashed in <code>checksums.txt</code> on every commit.</p>
          <a href="/checksums.txt">Verify checksums.txt →</a>
        </article>
        <article class="trust-card">
          <h3>Open-source MIT repos</h3>
          <p>Inspect the code before you buy or deploy: <code>agent-rules-lite</code>, <code>agent-safety-lite</code>, <code>agent-skills</code>, and <code>benchmarks</code> are MIT-licensed on GitHub.</p>
          <a href="https://github.com/tidybytetools">Browse all 42 repos →</a>
        </article>
        <article class="trust-card">
          <h3>Built for AI agents too</h3>
          <p>Point Claude Code, Cursor, or any MCP client at <code>api.tidybytetools.com/mcp</code> or read our structured catalog at <code>/llms.txt</code> and <code>/.well-known/ai-catalog.json</code>.</p>
          <a href="/connect/">Connect an AI agent →</a>
        </article>
      </div>
    </div>
  </section>

  <section id="faq" class="sec-27 sec-27-alt" aria-labelledby="h-faq">
    <div class="wrap">
      <div class="sec-27-head">
        <div>
          <p class="sec-27-eyebrow">FAQ</p>
          <h2 id="h-faq">{e(c["sec_faq_h2"])}</h2>
        </div>
      </div>
      <div class="faq-27">
        <details open>
          <summary>{e(c["faq1_q"])}</summary>
          <p>{c["faq1_a"]}</p>
        </details>
        <details>
          <summary>Do I need an account to try the API demos?</summary>
          <p>No. <code>api.tidybytetools.com</code> allows 50 anonymous calls per IP per UTC day across all 19 tools, and you can mint a free key via <code>POST /keys</code> for 200 calls/day.</p>
        </details>
        <details>
          <summary>Where did the $1–$3 templates and smaller tools go?</summary>
          <p>Every single tool and template is still live and searchable on our <a href="/tools/">full catalog page</a>, and every old URL continues to work with zero broken links.</p>
        </details>
        <details>
          <summary>Does this site use cookies or ad trackers?</summary>
          <p>No. This site sets zero tracking cookies and loads zero third-party analytics scripts.</p>
        </details>
        <details>
          <summary>How do I get support or report a bug?</summary>
          <p>Email <a href="mailto:support@tidybytetools.com">support@tidybytetools.com</a> or open an issue on the matching repository at <a href="https://github.com/tidybytetools">github.com/tidybytetools</a>.</p>
        </details>
      </div>
    </div>
  </section>
</main>

{footer_html()}
<script defer src="/assets/js/demos-2027.js"></script>
</body>
</html>
'''

# 1. Write EN + 6 translated homepages
for code, _, _, href in LANGS:
    out_file = REPO / ("index.html" if href == "/" else href.strip("/") + "/index.html")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    html_out = build_home(code)
    out_file.write_text(html_out, encoding="utf-8")
    print(f"Wrote {out_file.relative_to(REPO)} ({len(html_out)} bytes)")

# 2. Upgrade /tools/index.html
tools_path = REPO / "tools/index.html"
t_html = tools_path.read_text(encoding="utf-8")
t_html = re.sub(r'<header class="(?:site-header|hdr-27)">.*?</header>', header_html("en", "tools"), t_html, count=1, flags=re.S)
t_html = t_html.replace('<meta name="theme-color" content="#F4F7F5" media="(prefers-color-scheme: light)">', '<meta name="theme-color" content="#F6FAF8" media="(prefers-color-scheme: light)">')
t_html = t_html.replace('<meta name="theme-color" content="#0D1512" media="(prefers-color-scheme: dark)">', '<meta name="theme-color" content="#070C0A" media="(prefers-color-scheme: dark)">')
t_html = re.sub(r'<script defer src="https://static\.cloudflareinsights\.com/beacon\.min\.js"[^>]*></script>\s*', "", t_html)
if "speculationrules" not in t_html:
    t_html = t_html.replace("</head>", f"  {SPECULATION_RULES}\n</head>", 1)
t_html = re.sub(
    r'<meta http-equiv="Content-Security-Policy" content="[^"]+">',
    f'<meta http-equiv="Content-Security-Policy" content="{CSP}">',
    t_html,
    count=1,
)
if 'data-filter="kits"' not in t_html:
    t_html = t_html.replace(
        '<button type="button" class="chip is-active" data-filter="all" aria-pressed="true">All</button>',
        '<button type="button" class="chip is-active" data-filter="all" aria-pressed="true">All</button><button type="button" class="chip" data-filter="kits" aria-pressed="false">Flagship kits ($39–$59)</button>',
        1,
    )
if "store.tidybytetools.com/b/8Ut4e" not in t_html:
    payhip_cards = '''<article class="card" data-tool-card data-category="kits" data-search="complete developer ai automation bundle payhip 59 claude cursor n8n workflows coding kit">
      <div class="card-top"><span class="badge">Payhip · Best Value</span><span class="price">$59 (Save $19)</span></div>
      <h3><a href="https://store.tidybytetools.com/b/8Ut4e">Complete Developer &amp; AI Automation Bundle</a></h3>
      <p>Multi-Agent AI Coding Kit (16 rules, 12 workflows) + 6 Production n8n Workflows in one instant ZIP download.</p>
      <div class="card-actions"><a class="btn btn-primary" href="https://store.tidybytetools.com/b/8Ut4e">Get bundle ($59)</a></div>
    </article>
    <article class="card" data-tool-card data-category="kits" data-search="multi-agent ai coding kit payhip 39 claude code cursor windsurf codex aider rules workflows">
      <div class="card-top"><span class="badge">Payhip · Instant ZIP</span><span class="price">$39</span></div>
      <h3><a href="https://store.tidybytetools.com/b/fhjGp">Multi-Agent AI Coding Kit</a></h3>
      <p>16 engineering rules &amp; 12 repeatable workflows synced across Claude Code, Cursor, Windsurf, Codex &amp; Aider.</p>
      <div class="card-actions"><a class="btn btn-primary" href="https://store.tidybytetools.com/b/fhjGp">Get kit ($39)</a></div>
    </article>
    <article class="card" data-tool-card data-category="kits" data-search="6 production n8n workflows payhip 39 b2b lead enrichment rag pdf site monitoring invoices crm">
      <div class="card-top"><span class="badge">Payhip · n8n JSON</span><span class="price">$39</span></div>
      <h3><a href="https://store.tidybytetools.com/b/MbRrP">6 Production n8n Workflows</a></h3>
      <p>6 sticky-noted n8n JSON workflows for B2B lead enrichment, PDF-to-RAG chunking, site monitoring, and invoice audits.</p>
      <div class="card-actions"><a class="btn btn-primary" href="https://store.tidybytetools.com/b/MbRrP">Get workflows ($39)</a></div>
    </article>'''
    t_html = t_html.replace('<div class="grid">', '<div class="grid">\n    ' + payhip_cards + '\n', 1)

if 'data-search="ai visibility checker' not in t_html:
    audit_card = '''<article class="card" data-tool-card data-category="ai" data-search="ai visibility checker audit chatgpt claude perplexity bots llms.txt seo free score top 3 fixes">
      <div class="card-top"><span class="badge">Web Tool · Free</span><span class="price">Free</span></div>
      <h3><a href="https://audit.tidybytetools.com/">AI Visibility Checker</a></h3>
      <p>Check whether ChatGPT, Claude, and Perplexity can read your site. Instant free score and top 3 fixes—no signup.</p>
      <div class="card-actions"><a class="btn btn-primary" href="https://audit.tidybytetools.com/">Check a URL free</a></div>
    </article>'''
    t_html = t_html.replace('<div class="grid">', '<div class="grid">\n    ' + audit_card + '\n', 1)

t_html = t_html.replace('<img src="https://fazier.com/', '<img loading="lazy" decoding="async" src="https://fazier.com/')
t_html = t_html.replace('<img src="https://appnavi.dev/', '<img loading="lazy" decoding="async" src="https://appnavi.dev/')
tools_path.write_text(t_html, encoding="utf-8")
print(f"Upgraded tools/index.html ({len(t_html)} bytes)")

# 3. Remove broken Cloudflare Insights beacon & add speculation rules on key top-level pages
for rel in ["pricing/index.html", "guides/index.html", "try/index.html", "api/index.html", "about/index.html"]:
    p = REPO / rel
    if not p.exists():
        continue
    s = p.read_text(encoding="utf-8")
    s2 = re.sub(r'<script defer src="https://static\.cloudflareinsights\.com/beacon\.min\.js"[^>]*></script>\s*', "", s)
    if "speculationrules" not in s2:
        s2 = s2.replace("</head>", f"  {SPECULATION_RULES}\n</head>", 1)
    if s2 != s:
        p.write_text(s2, encoding="utf-8")
        print(f"Cleaned beacon & added speculation rules on {rel}")

# 4. Wire hand-added guides & Hugging Face cards + disable broken CF beacon in build.py
build_py_path = REPO / "build.py"
bp = build_py_path.read_text(encoding="utf-8")
if "def add_beacon(html_text: str) -> str:" in bp and "# Disabled 2026-12-30" not in bp:
    bp = bp.replace(
        'def add_beacon(html_text: str) -> str:\n    """Append the Cloudflare Web Analytics beacon to every HTML page for the custom domain."""',
        'def add_beacon(html_text: str) -> str:\n    """Disabled 2026-12-30: CF Insights CORS error on DNS-only Pages; site is 100% beacon-free."""\n    return html_text',
        1,
    )
if "def load_hand_added_guides" not in bp:
    helper = '''
HUGGINGFACE_CARDS = [
    {"name": "7 Free Browser Tools on Hugging Face", "url": "https://huggingface.co/tidybytetools", "category": "ai"},
]

def load_hand_added_guides(existing_slugs: set[str]) -> list[dict]:
    """Scan live guides/*/index.html so rebuilds never drop hand-added guides."""
    found = []
    gdir = OUT / "guides"
    if not gdir.is_dir():
        return found
    for sub in sorted(gdir.iterdir()):
        idx = sub / "index.html"
        if not sub.is_dir() or not idx.is_file() or sub.name in existing_slugs:
            continue
        txt = idx.read_text(encoding="utf-8", errors="ignore")
        tm = re.search(r"<title>(.*?)</title>", txt, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', txt)
        found.append({
            "slug": sub.name,
            "title": html.unescape(tm.group(1)).replace(" — Tidy Byte Tools", "").strip() if tm else sub.name,
            "description": html.unescape(dm.group(1)).strip() if dm else "",
            "hand_added": True,
        })
    return found
'''
    bp = bp.replace("def build_site() -> list[dict]:", helper + "\ndef build_site() -> list[dict]:", 1)
    bp = bp.replace(
        "guides = load_search_pages(SEARCH_PAGES_DIR) + load_guides(GUIDES_DIR)",
        "guides = load_search_pages(SEARCH_PAGES_DIR) + load_guides(GUIDES_DIR)\n    guides += load_hand_added_guides({g['slug'] for g in guides if 'slug' in g})",
        1,
    )
build_py_path.write_text(bp, encoding="utf-8")
print("Updated build.py (wired hand-added guides + Hugging Face cards + disabled broken CF beacon)")
