"""Lam sach, tach Dieu/Khoan va tim cap van ban cu - moi."""
import re
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "Data" / "raw"
CRAWL = RAW / "vbpl_crawl"
OUT = ROOT / "Data" / "processed"

DIEU = re.compile(r"^Điều\s+(\d+[a-zđ]?)\s*[\.:]")
KHOAN = re.compile(r"^(\d+)\.\s")
HEADING = re.compile(r"^(Chương|CHƯƠNG|Mục|MỤC|Phần|PHẦN)\s+[IVXLC\d]+|^Nơi nhận")


def split_text(text, track_quotes=True):
    """Trả về danh sách (phan, dieu, khoan, noi_dung)."""
    rows, current, depth, part = [], None, 0, 1
    for line in text.split("\n"):
        line = line.strip()
        quoted = track_quotes and (depth > 0 or line.startswith("“"))
        depth = max(0, depth + line.count("“") - line.count("”"))
        dieu = None if quoted else DIEU.match(line)
        khoan = None if quoted else KHOAN.match(line)
        if dieu:
            if dieu[1] == "1" and rows:
                part += 1  # phụ lục, quy chế kèm theo đánh số lại từ Điều 1
            current = [part, dieu[1], "0", line]
            rows.append(current)
        elif not quoted and HEADING.match(line):
            current = None
        elif khoan and current:
            current = [part, current[1], khoan[1], line]
            rows.append(current)
        elif current and line:
            current[3] += "\n" + line
    if track_quotes and depth > 0:  # ngoặc kép không đóng: tách lại, bỏ qua ngoặc
        return split_text(text, track_quotes=False)
    return rows


def clean(text):
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"\A(?:\s*html\s*\n)+", "", text).strip()


def main():
    source = CRAWL / "documents_all.csv"
    if not source.exists():
        source = CRAWL / "documents_raw.csv"
    d = pd.read_csv(source, dtype=str, keep_default_na=False)
    print("Đọc", source.name, ":", len(d), "dòng")

    d = d[d.has_text == "1"].drop_duplicates("doc_id").copy()
    d["text"] = d.text.map(clean)
    d = d.drop_duplicates(["so_ky_hieu", "ngay_ban_hanh", "text"])
    in_title = d.title.str.lower().str.contains(
        "doanh nghiệp|kinh doanh|thuế|lao động|đầu tư|thương mại|kế toán|hải quan")
    in_text = d.text.str.lower().str.count("doanh nghiệp") >= 3
    d["is_enterprise"] = (in_title | in_text).astype(int)

    rows = []
    for doc_id, text in zip(d.doc_id, d.text):
        for i, (part, dieu, khoan, content) in enumerate(split_text(text)):
            rows.append((f"{doc_id}#{i}", doc_id, part, dieu, khoan, content))
    p = pd.DataFrame(rows, columns=[
        "provision_id", "doc_id", "phan", "dieu", "khoan", "text"])

    OUT.mkdir(parents=True, exist_ok=True)
    d.drop(columns="text").to_csv(OUT / "documents_clean.csv", index=False,
                                  encoding="utf-8-sig")
    p.to_csv(OUT / "provisions.csv", index=False, encoding="utf-8")
    print("Văn bản sạch:", len(d))
    print("Liên quan doanh nghiệp:", int(d.is_enterprise.sum()))
    print("Văn bản tách được Điều:", p.doc_id.nunique())
    print("Số dòng Điều/Khoản:", len(p))

    r = pd.read_parquet(RAW / "relationships.parquet").astype(str)
    label = r.relationship.str.normalize("NFC").str.lower()
    r = r[label.str.contains("sửa đổi|bổ sung|thay thế|bãi bỏ|hết hiệu lực")]
    have = set(p.doc_id)
    ent = set(d[d.is_enterprise == 1].doc_id)
    r = r[r.doc_id.isin(have) & r.other_doc_id.isin(have)
          & (r.doc_id.isin(ent) | r.other_doc_id.isin(ent))]
    r.to_csv(OUT / "pairs.csv", index=False, encoding="utf-8-sig")
    print("\nCặp có đủ hai phía:", len(r))
    print(r.relationship.value_counts().to_string())


if __name__ == "__main__":
    main()