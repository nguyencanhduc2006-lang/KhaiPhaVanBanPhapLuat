"""Buoc 1: lay danh sach link van ban tu sitemap cua vbpl.vn (khong goi /api/)."""
import argparse
import csv
import gzip
import random
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Data" / "raw" / "vbpl_crawl"
SITEMAP = "https://vbpl.vn/sitemap.xml"
DELAY = 1.0  # giây nghỉ giữa hai lần gọi, không nên giảm

# Lọc sơ bộ theo đường dẫn (tiêu đề không dấu). Bổ sung thêm nếu thiếu.
KEYWORDS = """doanh-nghiep kinh-doanh dau-tu thue hai-quan ke-toan kiem-toan
lao-dong bao-hiem dat-dai xay-dung bat-dong-san moi-truong thuong-mai xuat-khau
nhap-khau canh-tranh ngan-hang chung-khoan so-huu-tri-tue an-ninh-mang du-lieu
giao-dich-dien-tu hop-dong pha-san xu-phat hop-tac-xa""".split()

session = requests.Session()
# Sửa email thành email thật của nhóm
session.headers["User-Agent"] = "SinhVien-KhaiThacDuLieu/1.0 (nguyencanhduc2006@gmail.com)"


def fetch(url, tries=4):
    """Tải một trang của vbpl.vn; tự thử lại, dừng hẳn nếu bị từ chối."""
    if not url.startswith("https://vbpl.vn/") or "/api/" in url:
        raise ValueError(f"Không được phép tải: {url}")
    for attempt in range(tries):
        time.sleep(DELAY + random.random() * 0.5)
        try:
            r = session.get(url, timeout=30)
        except requests.RequestException as err:
            print("Lỗi mạng:", err)
        else:
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return None
            if r.status_code == 403:
                sys.exit("Máy chủ trả 403 (từ chối). Dừng lại, không cố vượt chặn.")
            print("HTTP", r.status_code, url)
        time.sleep(5 * 2 ** attempt)
    return None


def read_sitemap(url, only):
    data = fetch(url)
    if data is None:
        print("Không đọc được sitemap:", url)
        return
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    root = ET.fromstring(data)
    is_index = root.tag.endswith("sitemapindex")
    for node in root:
        fields = {c.tag.split("}")[-1]: (c.text or "").strip() for c in node}
        loc = fields.get("loc", "")
        if is_index:
            print("Sitemap con:", loc)
            if only in loc:
                yield from read_sitemap(loc, only)
        elif "/van-ban/chi-tiet/" in loc:
            yield loc, fields.get("lastmod", "")


def is_relevant(url):
    slug = url.split("/chi-tiet/")[-1].rsplit("--", 1)[0]
    return any(f"-{k}-" in f"-{slug}-" for k in KEYWORDS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=15000)
    ap.add_argument("--only", default="", help="chỉ đọc sitemap con có chuỗi này")
    ap.add_argument("--all", action="store_true", help="không lọc từ khóa")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    rows = {}
    for url, lastmod in read_sitemap(SITEMAP, args.only):
        if args.all or is_relevant(url):
            doc_id = url.rstrip("/").rsplit("--", 1)[-1]
            rows[doc_id] = (doc_id, url, lastmod)
            if len(rows) >= args.limit:
                break

    if not rows:
        sys.exit("Không lấy được link nào; giữ nguyên links.csv cũ.")
    with open(OUT / "links.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["doc_id", "url", "lastmod"])
        w.writerows(rows.values())
    print(f"Đã ghi {len(rows)} link vào {OUT / 'links.csv'}")


if __name__ == "__main__":
    main()