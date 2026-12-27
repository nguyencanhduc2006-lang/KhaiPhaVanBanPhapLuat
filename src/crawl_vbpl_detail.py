"""Buoc 2: tai tung trang van ban, luu HTML goc va trich metadata + toan van."""
import argparse
import csv
import gzip
import json
import re
import unicodedata
from datetime import datetime

from bs4 import BeautifulSoup

from crawl_vbpl_list import OUT, fetch

FIELDS = ["doc_id", "url", "so_ky_hieu", "title", "loai_van_ban", "ngay_ban_hanh",
          "ngay_hieu_luc", "co_quan", "hieu_luc", "nganh", "linh_vuc",
          "has_text", "text", "crawled_at"]
BLOCKS = ["p", "div", "tr", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6"]
PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
csv.field_size_limit(10 ** 9)


def read_flight(html):
    """Ghép dữ liệu mà Next.js nhúng trong các thẻ script của trang."""
    return "".join(json.loads(part) for part in PUSH.findall(html))


def read_doc(flight):
    """Lấy khối initialDoc (metadata của văn bản)."""
    key = '"initialDoc":'
    start = flight.find(key)
    if start < 0:
        return {}
    doc, _ = json.JSONDecoder().raw_decode(flight, start + len(key))
    return doc or {}


def read_content(flight, value):
    """Toàn văn nằm ngay trong trường, hoặc ở khối riêng dạng $26."""
    if not value or not re.fullmatch(r"\$[0-9a-f]+", value):
        return value or ""
    head = value[1:] + r":T([0-9a-f]+),"
    m = re.search(r"(?<![0-9a-f])" + head, flight) or re.search(head, flight)
    if not m:
        return ""
    size = int(m.group(1), 16)  # độ dài tính theo byte UTF-8
    rest = flight[m.end():m.end() + size].encode("utf-8")
    return rest[:size].decode("utf-8", "ignore")


def html_to_text(content):
    """Đổi HTML thành văn bản, mỗi đoạn một dòng."""
    soup = BeautifulSoup(content, "html.parser")
    for tag in soup(["style", "script", "meta", "title"]):
        tag.decompose()
    for node in soup.find_all(string=True):
        node.replace_with(re.sub(r"\s+", " ", node))
    for tag in soup.find_all("br"):
        tag.replace_with("\n")
    for tag in soup.find_all(["td", "th"]):
        tag.append(" ")
    for tag in soup.find_all(BLOCKS):
        tag.append("\n")
    lines = (" ".join(line.split()) for line in soup.get_text().split("\n"))
    return unicodedata.normalize("NFC", "\n".join(x for x in lines if x))


def names(items):
    return "; ".join(str(i.get("name", "")) for i in items or [])


def parse(html):
    flight = read_flight(html)
    doc = read_doc(flight)
    if not doc:
        raise ValueError("không thấy initialDoc")
    content = (doc.get("documentContent") or {}).get("content")
    text = html_to_text(read_content(flight, content))
    return {
        "so_ky_hieu": doc.get("docNum", ""),
        "title": doc.get("title", ""),
        "loai_van_ban": (doc.get("docType") or {}).get("name", ""),
        "ngay_ban_hanh": (doc.get("issueDate") or "")[:10],
        "ngay_hieu_luc": (doc.get("effFrom") or "")[:10],
        "co_quan": doc.get("agencyName", ""),
        "hieu_luc": (doc.get("effStatus") or {}).get("name", ""),
        "nganh": names(doc.get("documentMajors")),
        "linh_vuc": names(doc.get("documentFields")),
        "has_text": int(len(text) > 200),
        "text": text,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="0 = tất cả")
    ap.add_argument("--shard", type=int, default=0, help="số thứ tự máy, từ 0")
    ap.add_argument("--of", type=int, default=1, help="tổng số máy chia nhau")
    ap.add_argument("--reparse", action="store_true",
                    help="đọc lại HTML đã lưu, không tải mạng")
    args = ap.parse_args()

    html_dir = OUT / "html"
    html_dir.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / "documents_raw.csv"

    with open(OUT / "links.csv", encoding="utf-8") as f:
        links = list(csv.DictReader(f))[args.shard::args.of]
    if args.limit:
        links = links[:args.limit]

    done = set()
    if out_csv.exists() and not args.reparse:
        with open(out_csv, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDS:
                raise SystemExit("documents_raw.csv cũ khác cột: hãy đổi tên file đó trước.")
            done = {r["doc_id"] for r in reader}

    mode = "w" if args.reparse else "a"
    new_file = args.reparse or not out_csv.exists()
    saved = with_text = 0
    with open(out_csv, mode, newline="", encoding="utf-8") as fo, \
         open(OUT / "crawl_log.csv", "a", newline="", encoding="utf-8") as fl:
        writer = csv.DictWriter(fo, fieldnames=FIELDS)
        log = csv.writer(fl)
        if new_file:
            writer.writeheader()
        for row in links:
            doc_id, url = row["doc_id"], row["url"]
            if doc_id in done:
                continue
            path = html_dir / (re.sub(r"[^A-Za-z0-9_-]", "_", doc_id) + ".html.gz")
            now = datetime.now().isoformat(timespec="seconds")
            try:
                if path.exists():
                    html = gzip.decompress(path.read_bytes()).decode("utf-8", "replace")
                elif args.reparse:
                    continue
                else:
                    content = fetch(url)
                    if content is None:
                        log.writerow([now, doc_id, url, "khong_tai_duoc"])
                        continue
                    tmp = path.with_suffix(".tmp")
                    tmp.write_bytes(gzip.compress(content))
                    tmp.replace(path)
                    html = content.decode("utf-8", "replace")
                data = parse(html)
            except Exception as err:  # một trang lỗi không làm dừng cả đợt
                log.writerow([now, doc_id, url, f"loi: {err}"])
                continue
            writer.writerow({"doc_id": doc_id, "url": url, "crawled_at": now, **data})
            log.writerow([now, doc_id, url, "ok" if data["has_text"] else "thieu_toan_van"])
            saved += 1
            with_text += data["has_text"]
            if saved % 20 == 0:
                fo.flush()
                fl.flush()
                print(f"Đã xử lý {saved}, có toàn văn {with_text}")
    print(f"Xong. Thêm {saved} văn bản, {with_text} có toàn văn.")


if __name__ == "__main__":
    main()