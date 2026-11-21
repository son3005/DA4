"""Làm evaluate_v2.py biết tiêu chí v3 (Mức 1 / Mức 2) và tiêu đề theo phiên bản nhãn."""

import sys

P = r"analysis/evaluate_v2.py"
s = open(P, encoding="utf-8").read()
orig = s

# 1) signature + suy ra phiên bản tiêu chí
s = s.replace(
    """def evaluate(
    predictions_file: Optional[str] = None,
    data_dir: Optional[str] = None,
    labels_dir: Optional[str] = None,
    tag: Optional[str] = None,
):
    os.makedirs(OUT_DIR, exist_ok=True)
    suffix = f"_{tag}" if tag else \"\"""",
    """def evaluate(
    predictions_file: Optional[str] = None,
    data_dir: Optional[str] = None,
    labels_dir: Optional[str] = None,
    tag: Optional[str] = None,
    criteria: Optional[str] = None,
):
    os.makedirs(OUT_DIR, exist_ok=True)
    suffix = f"_{tag}" if tag else ""
    # Phiên bản tiêu chí: chỉ định rõ, hoặc suy ra từ labels_dir / tag
    crit = (criteria or ("v3" if ((tag or "").lower() == "v3"
                                  or (labels_dir and "labels_v3" in str(labels_dir))) else "v2")).lower()
    if crit not in ("v2", "v3"):
        raise ValueError(f"criteria không hợp lệ: {crit!r} (chọn v2/v3)")""",
)

# 2) tiêu đề + 2 dòng tiêu chí theo phiên bản
s = s.replace(
    '''    # In báo cáo bảng Markdown
    md_lines = [
        "# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH TRÊN DATASET V2",''',
    '''    # In báo cáo bảng Markdown
    if crit == "v3":
        _title = "# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH — DATASET v3 (HYBRID LABELS)"
        _dfac_crit = ("> **duration_factor (v3):** ĐẠT khi `MAE < 0.0952` VÀ `R² > 0` "
                      "(nhãn dfac của v3 trùng v2 nên mốc không đổi).")
        _delay_crit = ("> **expected_delay (v3, `pre_registered_criteria_v3.md` §3.2):** "
                       "**Mức 1 (chính)** `MAE < 10.71` và `pinball_p90 < 8.72` — baseline mạnh nhất không leaky (fold median); "
                       "**Mức 2 (tham chiếu)** `MAE < 11.70` và `pinball_p90 < 10.53` — zero predictor.")
    else:
        _title = "# BÁO CÁO ĐÁNH GIÁ 5 BASELINE & MÔ HÌNH TRÊN DATASET V2"
        _dfac_crit = "> **Tiêu chí Pre-registered duration_factor:** ĐẠT khi `MAE(v2) < 0.0952` VÀ `R²(v2) > 0`."
        _delay_crit = ("> **Tiêu chí Pre-registered expected_delay (Amendment 1 §6.1):** ĐẠT khi "
                       "`MAE(v2) < 12.40h` VÀ `pinball_p90(v2) < 11.16h` VÀ `MAE(v2) < 18.52h` "
                       "(bỏ tiêu chí MedAE < 0h bất khả thi).")

    md_lines = [
        _title,''',
)

s = s.replace(
    '        "> **Tiêu chí Pre-registered duration_factor:** ĐẠT khi `MAE(v2) < 0.0952` VÀ `R²(v2) > 0`.",',
    '        _dfac_crit,',
)
s = s.replace(
    '        "> **Tiêu chí Pre-registered expected_delay (Amendment 1 §6.1):** ĐẠT khi `MAE(v2) < 12.40h` VÀ `pinball_p90(v2) < 11.16h` VÀ `MAE(v2) < 18.52h` (bỏ tiêu chí MedAE < 0h bất khả thi).",',
    '        _delay_crit,',
)

# 3) tiêu đề mục 3 + logic chấm theo phiên bản
s = s.replace(
    '        "## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (analysis/pre_registered_criteria.md)",',
    '        ("## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria_v3.md`)"\n'
    '         if crit == "v3" else\n'
    '         "## 3. ĐỐI CHIẾU TIÊU CHÍ PRE-REGISTERED (`pre_registered_criteria.md`)"),',
)

OLD_VERDICT = '''    if has_model:
        m6 = records[-1]
        dfac_pass = (m6["dfac_mae"] < 0.0952) and (m6["dfac_r2"] > 0)
        delay_pass = (m6["delay_mae"] < 12.40) and (m6["delay_p90"] < 11.16) and (m6["delay_mae"] < 18.52)

        dfac_status = "✅ ĐẠT" if dfac_pass else "❌ CHƯA ĐẠT (mô hình chưa vượt hằng số dfac=1.0)"
        delay_status = "✅ ĐẠT" if delay_pass else "❌ CHƯA ĐẠT (mô hình chưa vượt các mốc baseline delay)"

        md_lines.append(f"- **duration_factor**: {dfac_status} (MAE: {m6['dfac_mae']:.4f} vs 0.0952, R²: {m6['dfac_r2']:.4f} vs 0)")
        md_lines.append(f"- **expected_delay**: {delay_status} (MAE: {m6['delay_mae']:.2f}h vs 12.40h, Pinball p90: {m6['delay_p90']:.2f}h vs 11.16h, MAE vs B2: {m6['delay_mae']:.2f}h vs 18.52h)")'''

NEW_VERDICT = '''    if has_model:
        m6 = records[-1]
        dfac_pass = (m6["dfac_mae"] < 0.0952) and (m6["dfac_r2"] > 0)
        dfac_status = "✅ ĐẠT" if dfac_pass else "❌ CHƯA ĐẠT (mô hình chưa vượt hằng số dfac=1.0)"
        md_lines.append(
            f"- **duration_factor**: {dfac_status} "
            f"(MAE: {m6['dfac_mae']:.4f} vs 0.0952, R²: {m6['dfac_r2']:.4f} vs 0)"
        )

        if crit == "v3":
            lvl1 = (m6["delay_mae"] < 10.71) and (m6["delay_p90"] < 8.72)
            lvl2 = (m6["delay_mae"] < 11.70) and (m6["delay_p90"] < 10.53)
            if lvl1:
                dstatus = "✅ ĐẠT MỨC 1 — vượt cả baseline mạnh nhất (fold median)"
            elif lvl2:
                dstatus = "🟡 ĐẠT MỨC 2 — vượt zero predictor nhưng chưa vượt baseline median"
            else:
                dstatus = "❌ CHƯA ĐẠT — chưa vượt nổi zero predictor"
            md_lines.append(
                f"- **expected_delay**: {dstatus} "
                f"(MAE: {m6['delay_mae']:.2f}h vs 10.71h / 11.70h; "
                f"pinball_p90: {m6['delay_p90']:.2f}h vs 8.72h / 10.53h; "
                f"R²: {m6['delay_r2']:.4f})"
            )
            md_lines.append("")
            md_lines.append("| Mốc | Yêu cầu | Kết quả | Đạt |")
            md_lines.append("|---|---|---:|:---:|")
            md_lines.append(f"| Mức 1 (chính) | MAE < 10.71h | {m6['delay_mae']:.2f}h | {'✅' if m6['delay_mae'] < 10.71 else '❌'} |")
            md_lines.append(f"| Mức 1 (chính) | pinball_p90 < 8.72h | {m6['delay_p90']:.2f}h | {'✅' if m6['delay_p90'] < 8.72 else '❌'} |")
            md_lines.append(f"| Mức 2 (tham chiếu) | MAE < 11.70h | {m6['delay_mae']:.2f}h | {'✅' if m6['delay_mae'] < 11.70 else '❌'} |")
            md_lines.append(f"| Mức 2 (tham chiếu) | pinball_p90 < 10.53h | {m6['delay_p90']:.2f}h | {'✅' if m6['delay_p90'] < 10.53 else '❌'} |")
        else:
            delay_pass = (m6["delay_mae"] < 12.40) and (m6["delay_p90"] < 11.16) and (m6["delay_mae"] < 18.52)
            delay_status = "✅ ĐẠT" if delay_pass else "❌ CHƯA ĐẠT (mô hình chưa vượt các mốc baseline delay)"
            md_lines.append(
                f"- **expected_delay**: {delay_status} "
                f"(MAE: {m6['delay_mae']:.2f}h vs 12.40h, Pinball p90: {m6['delay_p90']:.2f}h vs 11.16h, "
                f"MAE vs B2: {m6['delay_mae']:.2f}h vs 18.52h)"
            )'''

assert OLD_VERDICT in s, "không tìm thấy block verdict cũ"
s = s.replace(OLD_VERDICT, NEW_VERDICT)

# 4) CLI --criteria
s = s.replace(
    '    parser.add_argument("--tag", type=str, default=None,',
    '    parser.add_argument("--criteria", type=str, default=None, choices=["v2", "v3"],\n'
    '                        help="Phiên bản tiêu chí pre-registered (mặc định suy ra từ --labels_dir/--tag)")\n'
    '    parser.add_argument("--tag", type=str, default=None,',
)
s = s.replace(
    "evaluate(args.predictions, data_dir=args.data_dir, labels_dir=args.labels_dir, tag=args.tag)",
    "evaluate(args.predictions, data_dir=args.data_dir, labels_dir=args.labels_dir,\n"
    "             tag=args.tag, criteria=args.criteria)",
)

assert s != orig
compile(s, P, "exec")
open(P, "w", encoding="utf-8").write(s)
print("patched evaluate_v2.py OK")
