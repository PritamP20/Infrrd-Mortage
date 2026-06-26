#!/bin/bash
# Run pipeline on all PDFs in DataSet/ and save output as labels.json per PDF
#
# Usage:
#   ./run_dataset.sh           — VLM mode (accurate, slower)
#   ./run_dataset.sh --fast    — Tesseract only (fast, less accurate)
#   ./run_dataset.sh --fast --pdf DataSet/doc_003.pdf  — single PDF, fast mode


MODE_FLAG=""
SINGLE_PDF=""

for arg in "$@"; do
    case "$arg" in
        --fast)   MODE_FLAG="--no-vlm" ;;
        --pdf)    shift; SINGLE_PDF="$1" ;;
        *)        SINGLE_PDF="$arg" ;;
    esac
done

MODE_LABEL="VLM (accurate)"
if [ -n "$MODE_FLAG" ]; then
    MODE_LABEL="Tesseract-only (fast)"
fi

echo "========================================"
echo "  DATASET BATCH RUNNER"
echo "  Mode: $MODE_LABEL"
echo "========================================"

mkdir -p Predictions

run_one() {
    local pdf="$1"
    local name
    name=$(basename "$pdf" .pdf)
    local out="Predictions/${name}_labels.json"
    echo ""
    echo "--- $name ---"
    python3 src/pipeline/run_pipeline.py --pdf "$pdf" --out "$out" $MODE_FLAG 2>&1 | grep -E "\[pipeline\]|STAGE|accuracy|complete|ERROR|WARN|documents"
    echo "    Saved -> $out"
}

if [ -n "$SINGLE_PDF" ]; then
    run_one "$SINGLE_PDF"
else
    for pdf in DataSet/doc_*.pdf; do
        run_one "$pdf"
    done
fi

echo ""
echo "========================================"
echo "  DONE — outputs saved to Predictions/*_labels.json"
echo "========================================"
