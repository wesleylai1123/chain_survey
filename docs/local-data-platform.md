# 本機數據研究平台

平台在瀏覽器完成「選數據 → 探索關係 → 保存假說 → 時序驗證 → 策略回測 → 匯出與重開」。資料與執行紀錄保存在本機，服務只接受本機同來源請求。

## 啟動

需要 Python 3.11 以上。Windows 在 chain_survey 目錄執行：

```powershell
.\run-platform.ps1
```

macOS / Linux：

```bash
bash run-platform.sh
```

啟動器沿用 `.venv`；首次建立時允許使用已有的系統套件，缺少必要套件才安裝 `requirements-platform.txt`。要隔離系統套件，可先自行執行 `python -m venv .venv`。原有 `run.ps1` / `run.sh` 與桌面功能仍保留。

完整流程需要包含 `scripts/run_research_workflow.py` 的新版 invest_backtest，以及原 market-temperature-dashboard。預設尋找相鄰 checkout；路徑不同時明確指定：

```powershell
.\run-platform.ps1 --port 8765 --engine-repo "C:\Projects\invest_backtest" --market-repo "C:\Projects\market-temperature-dashboard"
```

網站會顯示實際網址。若指定埠已被占用，服務改用可用的本機埠。指定 `--engine-python` 可讓回測專案使用另一個 Python；預設沿用網站的 Python。兩個專案的 `contracts/research-workflow/v1` 檔案必須逐位元相同。

`--no-browser` 不自動開啟瀏覽器。預設 SQLite 為 `~/.chain-survey/catalog.sqlite3`，包含舊 CSV 及新研究資料；`--catalog-file PATH` 或 `CHAIN_SURVEY_CATALOG` 可改位置。同目錄的 `research-runs` 保存實際請求、引擎結果及日誌。備份時一起保存 SQLite、research-runs；已保存來源快照與執行價格 JSON 在 SQLite 中，不依賴上傳檔案原位置。

## 第一次操作

1. **數據中心**：目前包含 21 條官方／來源支持的歷史序列：產業、公司營收／財報、0050、00981A、USD/TWD、兩檔 ETF NAV 及兩條獨立含息參考指數。CSV 匯入會加入同一個目錄。
2. **關係探索**：選 X / Y、期間、頻率、聚合與轉換。可查看疊圖、散點、滾動、日曆領先落後、多序列矩陣與精確配對樣本。矩陣每格有獨立樣本數／區間，不保證各格相同。
3. **假說驗證**：填研究名稱、機制、預期方向、事先宣告的候選期差、訓練與保留邊界。保存後固定來源、設定與雜湊。執行驗證會使用實際 invest_backtest CLI；候選僅依訓練選擇，逐段驗證會排除跨越起點的標籤。沒有足夠資料時保留未知。
4. **策略回測**：匯入完整價格 JSON，設定固定門檻、long/cash 規則、頻率、訊號有效期及成本；保存為新版本再執行。改動表單後不會把舊結果當成新版本結果。圖表顯示成本前／後權益、買入持有及回撤，另有成交與費用明細。
5. **研究紀錄**：開啟舊版本、還原探索設定、另存版本或下載完整 JSON／中文 Markdown。來源變更時仍使用保存的快照，並提示目錄不同。

想先熟悉操作，可到研究紀錄按「載入操作範例 · TEST ONLY」，保存後依序驗證與回測。示範包含固定的合成序列與價格，所有結果由引擎實算；合成來源會傳遞到回測與報告的 TEST ONLY 標記，即使價格檔未標記合成也一樣。它不能作為投資有效性的證據。

## 資料可用時間與保留期間

研究版本保存來源原值、原始發布欄位及取得時間。新 CSV 記錄匯入取得時間，其歷史發布版本保持未知；使用者填入歷史 release 欄位不會自動升級為歷史 PIT 認證。舊 CSV 缺少取得或版本證據時也維持未知。一般描述比較仍能操作，正式工作流使用 `max(published_at, acquired_at)` 的保守時間界線。

已取得歷史快照不表示當年已保存過該版本。未知／代理／取得時版本或反向領先關係只供描述。第一版尚未提供任意外部資料供應商的歷史 vintage 認證匯入流程。

最終保留期間要明確揭露才顯示統計；揭露會在工作送出前記錄，即使工作失敗也保留。若回測價格期間跨入保留區段，同樣會標記資料已揭露。共享來源、互換 X/Y 或重新命名相同觀測不能重置揭露狀態。平台無法知道使用者在外部是否已看過原資料，因此「尚未在此流程揭露」不等於保證使用者從未看過。

推論需明確確認近似定態、弱依賴假設，至少 50 個期間和 10 個區塊。使用成對循環區塊重抽樣 CI、獨立 X/Y 區塊重抽樣的獨立性虛無檢驗，以及有效 p 值子集合的 BY 校正；未檢驗候選另計，不能宣稱已受完整家族控制。這些都不構成因果、理論成立機率或未來獲利保證。

## 回測價格 JSON

網站可下載一份刻意未達回測資格的格式範本。下面是欄位結構；只有符合來源事實時才能宣告調整或日曆完整：

```json
{
  "prices": [
    {"date": "2024-01-02", "open": 100, "close": 101},
    {"date": "2024-01-03", "open": 102, "close": 103}
  ],
  "price_metadata": {
    "instrument": "YOUR_INSTRUMENT",
    "currency": "TWD",
    "source": "可查核的供應者、來源網址或資料版本",
    "price_basis": "split_dividend_adjusted",
    "corporate_actions_complete": true,
    "calendar_verified": true,
    "test_only": false
  }
}
```

價格日期須遞增、唯一、ISO 工作日，open/close 有限且為正。首版最多 20,000 筆價格，只接受已明確調整分割與配息的相容開盤／收盤序列。來源宣告不等於平台已獨立驗證，使用者必須查核其基礎；原始價格或缺少調整／日曆資訊會阻擋績效回測。X 訊號只能來自已保存研究，價格檔不能覆寫訊號。

預設台北時間 13:30 收盤決策，下一個所提供的合格交易日開盤成交；無放空、無槓桿、可分數股、零現金利息。固定門檻、佣金、滑價、賣出稅與換匯費在研究中保存，預設值不是依標的自動查核的法定稅費。期末持倉按收盤計價，不預扣未來平倉成本。未知無風險利率時 Sharpe / Sortino 保持未知。買入持有採相同期間與成本慣例。

目前 0050／00981A 官方快照未認證完整公司行動與總報酬，不能直接用來取得可信 ETF 績效。NAV 和獨立含息參考指數可作描述研究，不能取代 ETF 自身總報酬。部分財報只有 4 季資料，推論和樣本外驗證可能不足；這是正常的阻擋或未知狀態。

## 市場資料、工作限制與復原

「讀取本機市場快照」使用市場專案的原有 exporter，不會暗中抓取新資料。畫面列出每個來源時間及供應者 stale 狀態；讀取時間不是資料更新時間。目前只有單一市場快照，未宣稱具備完整歷史 regime 分組資料。

背景工作一次執行一項，最多四項進行中／排隊；CLI 有 120 秒上限。研究最多 9 個期差、30,000 組候選配對；引擎驗證的折數 × 總樣本工作預算為 5,000,000，超過時需增加每折樣本數或縮小期間。推論總 `n × iterations` 預算為 2,000,000，超過時保留描述結果與原因。退化重抽樣最多嘗試 iterations 的 10 倍。

中斷重開會把未完成工作標成 interrupted；關閉前可取消的排隊工作標成 cancelled。失敗、阻擋與成功分開保存，不會把上一次成功檔案當成本次輸出。缺少 peer 時仍可描述分析、保存／查看研究，驗證和回測會指出缺口。

## 驗證方式

```text
python -m unittest discover -s tests -p test_research_projects.py -q
python -m unittest discover -s tests -p test_platform_service.py -q
python -m unittest discover -s tests -p test_series_research.py -q
python -m unittest discover -s tests -p test_research_web.py -q
node scripts/platform_web_smoke.mjs
```

瀏覽器測試預設網址為 `http://127.0.0.1:8780`，可用 `CHAIN_SURVEY_PREVIEW` 更改；需要 Playwright 與 Chromium，可用 `CHAIN_SURVEY_BROWSER` 指定 Chrome／Edge。測試以真實 peer CLI 執行 TEST ONLY 範例，檢查保存、驗證、回測、重開、版本過期、匯出與窄視窗。引擎 repo 的 `tests/test_research_workflow.py` 另驗算時序、區塊方法、下一開盤、成本與未來資料隔離。
