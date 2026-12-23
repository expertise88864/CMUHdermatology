# 畫面預覽與速度量測

改畫面時用這裡的工具看結果、比速度，**不必啟動正式程式**。視窗完全透明、滑鼠穿透、
不搶焦點；資料全是假的；不連網、不註冊熱鍵、設定檔寫在暫存資料夾。

```powershell
$env:UI_ROOT = (Get-Location).Path; $env:UI_OUT = "$env:TEMP\ui"; mkdir $env:UI_OUT -Force
python tools/ui_preview/main_shots.py      # 主程式每個分頁；UI_SIZE=1024x728 看小螢幕；UI_NOW=13:50 看今天「結束看診／看診中」
python tools/ui_preview/sched_shots.py     # 排班程式
$env:UI_WHICH = "consult"; python tools/ui_preview/other_shots.py   # clock / coord / float / splash
python tools/ui_preview/perf.py            # 啟動、切分頁、重畫月曆的毫秒數
```

速度要在電腦沒有其他工作時量三次。設定頁的截圖會帶出程式內建的醫師姓名，不要公開。
