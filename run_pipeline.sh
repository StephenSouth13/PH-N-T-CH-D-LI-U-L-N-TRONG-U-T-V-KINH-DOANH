#!/usr/bin/env bash
# Chạy toàn bộ pipeline từ đầu: Data -> PySpark -> Analytics -> ML -> BI export
# Dùng: bash run_pipeline.sh            (tải dữ liệu mới + xử lý)
#       SKIP_FETCH=1 bash run_pipeline.sh (dùng data/raw có sẵn)
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python}
if [ -z "${SKIP_FETCH:-}" ]; then $PY src/00_fetch_data.py; fi
$PY src/01_ingest_clean.py
$PY src/02_features.py
$PY src/03_analytics.py
$PY src/04_ml.py
$PY src/05_export_bi.py
# (tuỳ chọn) vẽ lại hình trong docs/figures và đóng gói lại workbook Tableau
if [ -n "${WITH_DOCS:-}" ]; then
  $PY src/06_figures.py; $PY src/07_architecture_diagram.py; $PY src/08_model_diagram.py
  $PY bi/tableau/build_twb.py
fi
echo "Pipeline hoàn tất. Chạy demo: streamlit run app/streamlit_app.py"
